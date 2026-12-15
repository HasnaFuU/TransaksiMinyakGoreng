
import os
import sys
from contextlib import closing
from datetime import datetime

from psycopg2 import errors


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


def konversi_input(teks, qty_per_box):
    """
    Format input: pcs/dus.
    Contoh:
        4/20 = 4 pcs + 20 dus
        0/5  = 0 pcs + 5 dus
        3/0  = 3 pcs + 0 dus

    Hasil disimpan sebagai total pcs.
    """
    teks = str(teks).strip().replace(" ", "")

    if not teks:
        return 0

    if qty_per_box is None or int(qty_per_box) <= 0:
        raise ValueError("Qty per dus pada Master Barang harus lebih dari 0.")

    try:
        if "/" in teks:
            bagian = teks.split("/")

            if len(bagian) != 2:
                raise ValueError

            pcs = int(bagian[0])
            dus = int(bagian[1])
        else:
            # Jika hanya angka, dianggap pcs.
            pcs = int(teks)
            dus = 0

        if pcs < 0 or dus < 0:
            raise ValueError

        # Normalisasi: pcs tidak boleh melebihi kapasitas satu dus.
        total_pcs = (dus * int(qty_per_box)) + pcs

        return total_pcs

    except ValueError:
        raise ValueError(
            "Format stok harus berupa angka pcs/dus. Contoh: 4/20."
        )


def format_stok(total_pcs, qty_per_box):
    """Ubah total pcs menjadi tampilan sisa pcs/jumlah dus."""
    total_pcs = int(total_pcs or 0)
    qty_per_box = int(qty_per_box or 0)

    if qty_per_box <= 0:
        return "0/0"

    dus = total_pcs // qty_per_box
    pcs = total_pcs % qty_per_box

    return f"{pcs}/{dus}"


def ambil_master():
    """Mengambil barang dan kapasitas pcs per dus dari Master Barang."""
    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    "kodeBarang",
                    "merekBarang",
                    "pembuat",
                    "ukuran",
                    "qtyPerBox"
                FROM master_barang
                ORDER BY "merekBarang"
            """)

            rows = cur.fetchall()

    return [
        {
            "kodeBarang": r[0],
            "merekBarang": r[1],
            "pembuat": r[2],
            "ukuran": r[3],
            "qtyPerBox": int(r[4] or 0),
        }
        for r in rows
    ]


def ambil_stok_terkini():
    """
    Mengambil catatan stok terbaru untuk setiap kode barang.
    Nilai stok di database adalah total pcs.
    """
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
                    s."stockSebelum",
                    s."stockPembelian",
                    s."stockPenjualan",
                    s."stockAkhir"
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
        qty_per_box = int(r[4] or 0)

        hasil.append({
            "kodeBarang": r[0],
            "merekBarang": r[1],
            "pembuat": r[2],
            "ukuran": r[3],
            "qtyPerBox": qty_per_box,
            "Tanggal": r[5],
            "stockSebelum": format_stok(r[6], qty_per_box),
            "stockPembelian": format_stok(r[7], qty_per_box),
            "stockPenjualan": format_stok(r[8], qty_per_box),
            "stockAkhir": format_stok(r[9], qty_per_box),
        })

    return hasil


def stok_akhir_terakhir(kode_barang):
    """Mengambil total pcs stok terakhir suatu barang."""
    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT "stockAkhir"
                FROM stock_wh
                WHERE "kodeBarang" = %s
                ORDER BY "Tanggal" DESC
                LIMIT 1
            """, (kode_barang,))

            row = cur.fetchone()

    return int(row[0]) if row else 0


def tambah(data):
    """
    Menambahkan catatan stok baru.

    Semua nilai stockSebelum, stockPembelian,
    stockPenjualan, dan stockAkhir disimpan dalam total pcs.
    """
    kode = data["kodeBarang"]

    try:
        with closing(get_connection()) as conn:
            with conn:
                with conn.cursor() as cur:

                    # Ambil stok terakhir dan kunci data barang
                    cur.execute("""
                        SELECT "stockAkhir"
                        FROM stock_wh
                        WHERE "kodeBarang" = %s
                        ORDER BY "Tanggal" DESC
                        LIMIT 1
                        FOR UPDATE
                    """, (kode,))

                    row = cur.fetchone()
                    sebelum = int(row[0]) if row else 0

                    pembelian = int(data["stockPembelian"])
                    penjualan = int(data["stockPenjualan"])

                    akhir = sebelum + pembelian - penjualan

                    if akhir < 0:
                        raise StokTidakCukup(
                            "Stok tidak mencukupi untuk jumlah penjualan tersebut."
                        )

                    sekarang = datetime.now()

                    cur.execute("""
                        INSERT INTO stock_wh (
                            "kodeBarang",
                            "Tanggal",
                            "stockSebelum",
                            "stockPembelian",
                            "stockPenjualan",
                            "stockAkhir"
                        )
                        VALUES (%s, %s, %s, %s, %s, %s)
                    """, (
                        kode,
                        sekarang,
                        sebelum,
                        pembelian,
                        penjualan,
                        akhir
                    ))

                    catat(
                        cur,
                        "stock_wh",
                        "tambah",
                        kode,
                        "valid",
                        f"Perubahan stok barang {kode}",
                        sesudah={
                            "kodeBarang": kode,
                            "stockSebelum": sebelum,
                            "stockPembelian": pembelian,
                            "stockPenjualan": penjualan,
                            "stockAkhir": akhir,
                        },
                    )

    except errors.ForeignKeyViolation:
        raise KodeBarangTidakAda(kode)

    return True