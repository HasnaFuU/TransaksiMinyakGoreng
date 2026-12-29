import os
import sys
from contextlib import closing


def _daftarkan_folder_proyek():
    folder = os.path.dirname(os.path.abspath(__file__))

    while True:
        if os.path.isdir(os.path.join(folder, "config")):
            if folder not in sys.path:
                sys.path.insert(0, folder)
            return

        induk = os.path.dirname(folder)
        if induk == folder:
            return

        folder = induk


_daftarkan_folder_proyek()

from config.database import get_connection
from config.aktivitas import catat


class KodeBarangTidakAda(Exception):
    pass


class StokTidakCukup(Exception):
    pass


def format_stok(pcs, dus):
    return f"{int(pcs or 0)}/{int(dus or 0)}"


def ambil_stok_terkini():
    """Menampilkan catatan stok terbaru setiap barang."""

    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT DISTINCT ON (s."kodeBarang")
                    s."kodeBarang",
                    m."merekBarang",
                    m."pembuat",
                    m."ukuran",
                    m."qtyPerBox",
                    s."Tanggal",
                    s."stockSebelumPCS",
                    s."stockSebelumDus",
                    s."stockPembelianPCS",
                    s."stockPembelianDus",
                    s."stockPenjualanPCS",
                    s."stockPenjualanDus",
                    s."stockAkhirPCS",
                    s."stockAkhirDus"
                FROM stock_wh s
                JOIN master_barang m
                    ON m."kodeBarang" = s."kodeBarang"
                ORDER BY
                    s."kodeBarang",
                    s."Tanggal" DESC
            """)

            rows = cur.fetchall()

    hasil = []

    for r in rows:
        hasil.append({
            "kodeBarang": r[0],
            "merekBarang": r[1],
            "pembuat": r[2],
            "ukuran": r[3],
            "qtyPerBox": int(r[4] or 0),
            "Tanggal": r[5],
            "stockSebelum": format_stok(r[6], r[7]),
            "stockPembelian": format_stok(r[8], r[9]),
            "stockPenjualan": format_stok(r[10], r[11]),
            "stockAkhir": format_stok(r[12], r[13]),

            # Jumlah dus tersedia untuk batas input Buka Dus di HTML
            "stockDus": int(r[13] or 0)
        })

    return hasil


def stok_akhir_terakhir(kode_barang):
    """Mengambil posisi stok PCS dan dus terakhir."""

    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    "stockAkhirPCS",
                    "stockAkhirDus"
                FROM stock_wh
                WHERE "kodeBarang" = %s
                ORDER BY "Tanggal" DESC
                LIMIT 1
            """, (kode_barang,))

            row = cur.fetchone()

    if not row:
        return {"pcs": 0, "dus": 0}

    return {
        "pcs": int(row[0] or 0),
        "dus": int(row[1] or 0)
    }


def buka_dus(kode_barang, jumlah_dus=1):
    """
    Membuka dus menjadi PCS.
    Tidak menambah atau mengurangi total persediaan.
    """

    kode_barang = str(kode_barang).strip()
    jumlah_dus = int(jumlah_dus)

    if jumlah_dus <= 0:
        raise ValueError("Jumlah dus harus lebih dari 0.")

    with closing(get_connection()) as conn:
        with conn:
            with conn.cursor() as cur:

                # Mengunci proses untuk barang yang sedang diproses
                cur.execute("""
                    SELECT pg_advisory_xact_lock(hashtext(%s))
                """, (kode_barang,))

                # Mengambil kapasitas isi setiap dus dari Master Barang
                cur.execute("""
                    SELECT "qtyPerBox"
                    FROM master_barang
                    WHERE "kodeBarang" = %s
                """, (kode_barang,))

                master = cur.fetchone()

                if not master:
                    raise KodeBarangTidakAda(kode_barang)

                qty_per_box = int(master[0] or 0)

                if qty_per_box <= 0:
                    raise ValueError(
                        "Kapasitas dus pada Master Barang tidak valid."
                    )

                # Mengambil stok terakhir
                cur.execute("""
                    SELECT
                        "stockAkhirPCS",
                        "stockAkhirDus"
                    FROM stock_wh
                    WHERE "kodeBarang" = %s
                    ORDER BY "Tanggal" DESC
                    LIMIT 1
                """, (kode_barang,))

                row = cur.fetchone()

                sebelum_pcs = int(row[0] or 0) if row else 0
                sebelum_dus = int(row[1] or 0) if row else 0

                # Memastikan jumlah dus yang dibuka tersedia
                if jumlah_dus > sebelum_dus:
                    raise StokTidakCukup(
                        "Jumlah dus yang ingin dibuka melebihi stok dus."
                    )

                # Mengonversi dus menjadi PCS
                akhir_pcs = sebelum_pcs + (jumlah_dus * qty_per_box)
                akhir_dus = sebelum_dus - jumlah_dus

                # Menyimpan perubahan stok sebagai catatan baru
                cur.execute("""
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
                        %s, NOW(), %s, %s,
                        0, 0, 0, 0, %s, %s, %s
                    )
                """, (
                    kode_barang,
                    sebelum_pcs,
                    sebelum_dus,
                    jumlah_dus,
                    akhir_pcs,
                    akhir_dus
                ))

                # Mencatat aktivitas pembukaan dus
                catat(
                    cur,
                    "stock_wh",
                    "buka_dus",
                    kode_barang,
                    "valid",
                    f"Membuka {jumlah_dus} dus menjadi "
                    f"{jumlah_dus * qty_per_box} PCS.",
                    sesudah={
                        "stockAkhirPCS": akhir_pcs,
                        "stockAkhirDus": akhir_dus
                    }
                )

    return {
        "pcs": akhir_pcs,
        "dus": akhir_dus
    }