
import traceback
from datetime import datetime

from psycopg2 import sql

from config.database import get_connection
from config.aktivitas import catat, catat_mandiri


STATUS_BELUM = "0"
STATUS_SUDAH = "1"
STATUS_IGNORE = "2"

STATUS_VALID = "1"
STATUS_CHANGED = "2"
STATUS_DELETED = "3"

_ID_KUNCI = 40404

# Satuan yang menunjukkan barang biasa.
# Barang-barang ini dibeli dalam DUS dan dikonversi ke PCS.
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


def _konversi_qty(qty, qty_per_box, satuan):
    """
    Barang biasa:
        Qty pembelian dalam DUS dikonversi ke PCS.

    Gas:
        Qty tetap mengikuti satuan Master Barang,
        misalnya TABUNG.
    """
    qty = int(qty or 0)
    satuan = str(satuan or "").strip().upper()

    if satuan not in SATUAN_BARANG:
        return qty

    kapasitas = int(qty_per_box or 0)

    if kapasitas <= 0:
        raise RekonsiliasiError(
            "Qty per box tidak valid untuk barang dengan satuan "
            f"{satuan or 'PCS'}."
        )

    return qty * kapasitas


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


def _syarat_menunggu():
    return """
        "stUpdStk" = '0'
        AND COALESCE("stTransaksi", '1') <> '3'
        AND "Tanggal" <= %s
    """


def _ambil_transaksi_menunggu(cur, batas):
    cur.execute(
        f"""
        SELECT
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
        """,
        (batas,)
    )

    return cur.fetchall()


def _agregasi(rows):
    """
    Mengelompokkan transaksi berdasarkan kode barang.

    Format rows:
    (kodeBarang, Qty, qtyPerBox, Satuan)

    Hasil:
    {
        kodeBarang: {
            "jumlah_transaksi": int,
            "jumlah": int,
            "satuan": str
        }
    }
    """
    hasil = {}

    for kode, qty, qty_per_box, satuan in rows:
        jumlah = _konversi_qty(
            qty,
            qty_per_box,
            satuan
        )

        if kode not in hasil:
            hasil[kode] = {
                "jumlah_transaksi": 0,
                "jumlah": 0,
                "satuan": satuan or "PCS"
            }

        hasil[kode]["jumlah_transaksi"] += 1
        hasil[kode]["jumlah"] += jumlah

    return hasil


def pratinjau(batas=None):
    """
    Menampilkan transaksi yang menunggu rekonsiliasi.

    Jumlah barang biasa ditampilkan dalam PCS.
    Jumlah gas ditampilkan sesuai satuan Master Barang.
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
                rincian.append((
                    kode,
                    data["jumlah_transaksi"],
                    data["jumlah"],
                    data["satuan"]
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
    Pencatatan kegagalan dilakukan pada koneksi terpisah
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

            # Ambil transaksi yang memenuhi syarat.
            rows = _ambil_transaksi_menunggu(cur, batas)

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

            # Tandai transaksi yang diproses sebagai sudah update stok.
            cur.execute(
                f"""
                UPDATE transaksi_pembelian
                SET "stUpdStk" = '1'
                WHERE {_syarat_menunggu()}
                RETURNING "kodeBarang"
                """,
                (batas,)
            )

            transaksi_diperbarui = cur.fetchall()

            if len(transaksi_diperbarui) != len(rows):
                raise RekonsiliasiError(
                    "Jumlah transaksi yang diperbarui tidak sesuai "
                    "dengan jumlah transaksi yang dibaca."
                )

            rincian_hasil = []

            for kode, data in sorted(agregat.items()):
                pembelian = data["jumlah"]

                # Ambil stok akhir terakhir barang tersebut.
                cur.execute(
                    """
                    SELECT "stockAkhir"
                    FROM stock_wh
                    WHERE "kodeBarang" = %s
                    ORDER BY "Tanggal" DESC
                    LIMIT 1
                    """,
                    (kode,)
                )

                hasil_stok = cur.fetchone()

                sebelum = (
                    int(hasil_stok[0])
                    if hasil_stok
                    else 0
                )

                akhir = sebelum + pembelian

                # Tambahkan catatan stok baru.
                cur.execute(
                    """
                    INSERT INTO stock_wh (
                        "kodeBarang",
                        "Tanggal",
                        "stockSebelum",
                        "stockPembelian",
                        "stockPenjualan",
                        "stockAkhir"
                    )
                    VALUES (
                        %s,
                        NOW(),
                        %s,
                        %s,
                        0,
                        %s
                    )
                    """,
                    (
                        kode,
                        sebelum,
                        pembelian,
                        akhir
                    )
                )

                rincian_hasil.append((
                    kode,
                    sebelum,
                    pembelian,
                    akhir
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
