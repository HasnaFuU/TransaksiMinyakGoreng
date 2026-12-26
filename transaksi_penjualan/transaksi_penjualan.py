
from config.database import get_connection


def daftar():
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    d.id AS "id",
                    d."kodeBarang" AS "kodeBarang",
                    d."merekBarang" AS "merekBarang",
                    d."pembuat" AS "pembuat",
                    d."ukuran" AS "ukuran",
                    d."satuan" AS "satuan",
                    p."Tanggal" AS "Tanggal",
                    d."Jumlah" AS "Jumlah",
                    d."HargaSatuan" AS "HargaSatuan",
                    d."Total" AS "Total"
                FROM detail_penjualan d
                JOIN penjualan p
                    ON p.id = d."penjualan_id"
                ORDER BY p."Tanggal" DESC, p.id DESC, d.id ASC
            """)

            kolom = [d[0] for d in cur.description]

            return [
                dict(zip(kolom, row))
                for row in cur.fetchall()
            ]

    finally:
        conn.close()
