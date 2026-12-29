import traceback
from datetime import datetime

from config.database import get_connection
from config.aktivitas import catat, catat_mandiri


STATUS_BELUM = "0"
STATUS_SUDAH = "1"
STATUS_IGNORE = "2"

STATUS_VALID = "1"
STATUS_CHANGED = "2"
STATUS_DELETED = "3"

_ID_KUNCI = 40404

# Barang biasa yang pembeliannya dihitung dalam dus.
SATUAN_BARANG = {
    "PCS",
    "DUS",
    "BOX",
    "KRAT",
    "KARTON",
    "KARUNG",
}


class RekonsiliasiError(Exception):
    pass


def _barang_dus(satuan):
    return str(satuan or "").strip().upper() in SATUAN_BARANG


def _ambil_master(cur, kode):
    cur.execute(
        """
        SELECT "qtyPerBox", "Satuan"
        FROM master_barang
        WHERE "kodeBarang" = %s
        """,
        (kode,)
    )

    hasil = cur.fetchone()

    if not hasil:
        raise RekonsiliasiError(
            f"Barang dengan kode {kode} tidak ditemukan di Master Barang."
        )

    return hasil[0], hasil[1]


def _ambil_transaksi_menunggu(cur, batas, kunci=False):
    """
    Mengambil transaksi yang belum direkonsiliasi.

    ctid digunakan untuk memastikan hanya baris transaksi
    yang benar-benar dibaca yang diperbarui statusnya.
    """

    sql = """
        SELECT
            p.ctid::text,
            p."kodeBarang",
            p."Qty",
            m."qtyPerBox",
            m."Satuan"
        FROM transaksi_pembelian p
        JOIN master_barang m
            ON m."kodeBarang" = p."kodeBarang"
        WHERE
            p."stUpdStk" = '0'
            AND COALESCE(p."stTransaksi", '1') <> '3'
            AND p."Tanggal" <= %s
        ORDER BY p."Tanggal", p."kodeBarang"
    """

    if kunci:
        sql += " FOR UPDATE OF p"

    cur.execute(sql, (batas,))

    return cur.fetchall()


def _agregasi(rows):
    """
    Barang biasa:
        Pembelian disimpan sebagai jumlah dus.

    Barang non-dus:
        Jumlah disimpan sebagai satuan lepas pada kolom PCS.
    """

    hasil = {}

    for ctid, kode, qty, qty_per_box, satuan in rows:
        jumlah = int(qty or 0)

        if jumlah < 0:
            raise RekonsiliasiError(
                f"Jumlah pembelian barang {kode} tidak boleh negatif."
            )

        if kode not in hasil:
            hasil[kode] = {
                "jumlah_transaksi": 0,
                "jumlah_pcs": 0,
                "jumlah_dus": 0,
                "satuan": satuan or "PCS",
                "kapasitas": int(qty_per_box or 0),
                "barang_dus": _barang_dus(satuan)
            }

        data = hasil[kode]
        data["jumlah_transaksi"] += 1

        if data["barang_dus"]:
            if data["kapasitas"] <= 0:
                raise RekonsiliasiError(
                    f"Qty per box tidak valid untuk barang {kode}."
                )

            data["jumlah_dus"] += jumlah

        else:
            data["jumlah_pcs"] += jumlah

    return hasil


def pratinjau(batas=None):
    """
    Menampilkan transaksi yang menunggu rekonsiliasi.
    Barang biasa ditampilkan dalam dus.
    Barang non-dus mengikuti satuan Master Barang.
    """

    if batas is None:
        batas = datetime.now()

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            rows = _ambil_transaksi_menunggu(cur, batas)
            agregat = _agregasi(rows)

            rincian = []

            for kode, data in sorted(agregat.items()):
                if data["barang_dus"]:
                    jumlah = data["jumlah_dus"]
                    satuan = "DUS"
                else:
                    jumlah = data["jumlah_pcs"]
                    satuan = data["satuan"]

                rincian.append((
                    kode,
                    data["jumlah_transaksi"],
                    jumlah,
                    satuan
                ))

            return {
                "batas": batas,
                "transaksi": len(rows),
                "barang": len(agregat),
                "rincian": rincian
            }

    finally:
        conn.close()


def _catat_log(
    cur,
    batas,
    pemicu,
    jumlah_transaksi,
    jumlah_barang,
    status,
    keterangan
):
    cur.execute(
        """
        INSERT INTO rekonsiliasi_log (
            "Waktu",
            "BatasWaktu",
            "Pemicu",
            "JumlahTransaksi",
            "JumlahBarang",
            "Status",
            "Keterangan"
        )
        VALUES (NOW(), %s, %s, %s, %s, %s, %s)
        """,
        (
            batas,
            pemicu,
            jumlah_transaksi,
            jumlah_barang,
            status,
            str(keterangan or "")[:250]
        )
    )


def _catat_gagal(pemicu, batas, pesan):
    """
    Pencatatan kegagalan menggunakan koneksi terpisah
    karena transaksi utama sudah di-rollback.
    """

    try:
        conn = get_connection()

        try:
            with conn.cursor() as cur:
                _catat_log(
                    cur,
                    batas,
                    pemicu,
                    0,
                    0,
                    "Gagal",
                    str(pesan)[:250]
                )

            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    except Exception:
        pass

    try:
        catat_mandiri(
            "rekonsiliasi",
            "gagal",
            batas.strftime("%Y-%m-%d %H:%M"),
            "gagal",
            str(pesan)[:250],
            sesudah={"pemicu": pemicu}
        )
    except Exception:
        pass


def jalankan(pemicu="manual"):
    """
    Memproses seluruh pembelian yang:
    - Belum diperbarui ke Stock WH.
    - Tidak berstatus Deleted.
    - Tanggal transaksi tidak melewati batas rekonsiliasi.

    Pembelian barang biasa masuk ke stockPembelianDus.
    Barang non-dus masuk ke stockPembelianPCS.

    Seluruh perubahan dilakukan dalam satu transaksi database.
    """

    batas = datetime.now()
    conn = get_connection()

    try:
        with conn.cursor() as cur:

            # Mencegah dua proses rekonsiliasi berjalan bersamaan.
            cur.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                (_ID_KUNCI,)
            )

            # Ambil dan kunci baris transaksi yang akan diproses.
            rows = _ambil_transaksi_menunggu(
                cur,
                batas,
                kunci=True
            )

            if not rows:
                _catat_log(
                    cur,
                    batas,
                    pemicu,
                    0,
                    0,
                    "Berhasil",
                    "Tidak ada transaksi yang menunggu rekonsiliasi."
                )

                catat(
                    cur,
                    "rekonsiliasi",
                    "jalankan",
                    batas.strftime("%Y-%m-%d %H:%M"),
                    "berhasil",
                    "Tidak ada transaksi yang menunggu rekonsiliasi.",
                    sesudah={"pemicu": pemicu}
                )

                conn.commit()

                return {
                    "transaksi": 0,
                    "barang": 0,
                    "rincian": []
                }

            agregat = _agregasi(rows)

            # Tandai hanya baris transaksi yang benar-benar dibaca.
            jumlah_diperbarui = 0

            for ctid, kode, qty, qty_per_box, satuan in rows:
                cur.execute(
                    """
                    UPDATE transaksi_pembelian
                    SET "stUpdStk" = '1'
                    WHERE
                        ctid = %s::tid
                        AND "stUpdStk" = '0'
                        AND COALESCE("stTransaksi", '1') <> '3'
                    RETURNING "kodeBarang"
                    """,
                    (ctid,)
                )

                if cur.fetchone() is None:
                    raise RekonsiliasiError(
                        f"Transaksi pembelian barang {kode} "
                        "gagal diperbarui statusnya."
                    )

                jumlah_diperbarui += 1

            if jumlah_diperbarui != len(rows):
                raise RekonsiliasiError(
                    "Jumlah transaksi yang diperbarui tidak sesuai "
                    "dengan jumlah transaksi yang dibaca."
                )

            rincian_hasil = []

            for kode, data in sorted(agregat.items()):

                pembelian_pcs = data["jumlah_pcs"]
                pembelian_dus = data["jumlah_dus"]

                # Menggunakan kunci yang sama dengan proses Buka Dus.
                cur.execute(
                    """
                    SELECT pg_advisory_xact_lock(hashtext(%s))
                    """,
                    (kode,)
                )

                # Ambil stok terakhir setelah kunci diperoleh.
                cur.execute(
                    """
                    SELECT
                        "stockAkhirPCS",
                        "stockAkhirDus"
                    FROM stock_wh
                    WHERE "kodeBarang" = %s
                    ORDER BY "Tanggal" DESC
                    LIMIT 1
                    FOR UPDATE
                    """,
                    (kode,)
                )

                hasil_stok = cur.fetchone()

                sebelum_pcs = (
                    int(hasil_stok[0] or 0)
                    if hasil_stok else 0
                )

                sebelum_dus = (
                    int(hasil_stok[1] or 0)
                    if hasil_stok else 0
                )

                # Pembelian menambah dus atau satuan lepas.
                akhir_pcs = sebelum_pcs + pembelian_pcs
                akhir_dus = sebelum_dus + pembelian_dus

                # Simpan catatan stok baru.
                cur.execute(
                    """
                    INSERT INTO stock_wh (
                        "kodeBarang",
                        "Tanggal",
                        "stockSebelumPCS",
                        "stockSebelumDus",
                        "stockPembelianPCS",
                        "stockPembelianDus",
                        "stockPenjualanPCS",
                        "stockPenjualanDus",
                        "stockBukaDus",
                        "stockAkhirPCS",
                        "stockAkhirDus"
                    )
                    VALUES (
                        %s,
                        clock_timestamp(),
                        %s,
                        %s,
                        %s,
                        %s,
                        0,
                        0,
                        0,
                        %s,
                        %s
                    )
                    """,
                    (
                        kode,
                        sebelum_pcs,
                        sebelum_dus,
                        pembelian_pcs,
                        pembelian_dus,
                        akhir_pcs,
                        akhir_dus
                    )
                )

                rincian_hasil.append((
                    kode,
                    f"{sebelum_pcs}/{sebelum_dus}",
                    f"{pembelian_pcs}/{pembelian_dus}",
                    f"{akhir_pcs}/{akhir_dus}"
                ))

            jumlah_transaksi = len(rows)
            jumlah_barang = len(agregat)

            keterangan = (
                f"Rekonsiliasi berhasil: {jumlah_transaksi} transaksi "
                f"dari {jumlah_barang} barang."
            )

            _catat_log(
                cur,
                batas,
                pemicu,
                jumlah_transaksi,
                jumlah_barang,
                "Berhasil",
                keterangan
            )

            catat(
                cur,
                "rekonsiliasi",
                "jalankan",
                batas.strftime("%Y-%m-%d %H:%M"),
                "berhasil",
                keterangan,
                sesudah={
                    "pemicu": pemicu,
                    "transaksi": jumlah_transaksi,
                    "barang": jumlah_barang
                }
            )

        conn.commit()

        return {
            "transaksi": jumlah_transaksi,
            "barang": jumlah_barang,
            "rincian": rincian_hasil
        }

    except Exception as e:
        conn.rollback()

        pesan = str(e)

        _catat_gagal(
            pemicu,
            batas,
            pesan
        )

        raise

    finally:
        conn.close()


def riwayat(batas_baris=20):
    """
    Mengambil riwayat rekonsiliasi terbaru.
    """

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    "Waktu",
                    "Pemicu",
                    "JumlahTransaksi",
                    "JumlahBarang",
                    "Status",
                    "Keterangan"
                FROM rekonsiliasi_log
                ORDER BY "Waktu" DESC
                LIMIT %s
                """,
                (batas_baris,)
            )

            rows = cur.fetchall()

            hasil = []

            for waktu, pemicu, transaksi, barang, status, keterangan in rows:
                hasil.append((
                    waktu.strftime("%d-%m-%Y %H:%M:%S")
                    if waktu else "-",
                    pemicu,
                    transaksi,
                    barang,
                    status,
                    keterangan or "-"
                ))

            return hasil

    finally:
        conn.close()