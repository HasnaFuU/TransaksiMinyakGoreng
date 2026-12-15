import os
import sys
from contextlib import closing

from psycopg2 import errors, sql


def _daftarkan_folder_proyek():
    """Cari folder induk yang berisi folder "config", lalu daftarkan ke Python
    supaya "from config.database import ..." bisa ditemukan, di folder mana
    pun file ini diletakkan (folder utama atau subfolder)."""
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

from config.database import get_connection  # noqa: E402
from config.aktivitas import catat          # noqa: E402


# Urutan kolom = urutan di tabel list:
# kodeBarang, merekBarang, Pembuat, Ukuran, qtyPerBox, Satuan, Keterangan
KOLOM = [
    "kodeBarang",
    "merekBarang",
    "pembuat",
    "ukuran",
    "qtyPerBox",
    "satuan",
    "keterangan",
]

_cache_kolom = None


class KodeBarangSudahAda(Exception):
    """Dilempar saat kode barang yang diinput sudah ada di database."""


def _nama_kolom_asli(conn):
    """Baca nama kolom sebenarnya di tabel master_barang.

    Mengembalikan list nama kolom (sesuai urutan KOLOM) dengan huruf
    besar-kecil persis seperti di database.
    """
    global _cache_kolom
    if _cache_kolom:
        return _cache_kolom

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = 'master_barang'
              AND table_schema = ANY (current_schemas(false))
            """
        )
        ada = {nama.lower(): nama for (nama,) in cur.fetchall()}

    if not ada:
        raise RuntimeError(
            "Tabel master_barang tidak ditemukan di database. "
            "Jalankan db/master_barang.sql dulu."
        )

    hilang = [k for k in KOLOM if k.lower() not in ada]
    if hilang:
        raise RuntimeError(
            "Kolom berikut tidak ada di tabel master_barang: "
            + ", ".join(hilang)
            + ". Kolom yang ada: "
            + ", ".join(sorted(ada.values()))
        )

    _cache_kolom = [ada[k.lower()] for k in KOLOM]
    return _cache_kolom


def ambil_semua():
    """Mengembalikan semua data sebagai list of tuple, urut kode barang."""
    with closing(get_connection()) as conn:
        kolom = _nama_kolom_asli(conn)

        query = sql.SQL("SELECT {kolom} FROM master_barang ORDER BY {urut}").format(
            kolom=sql.SQL(", ").join(sql.Identifier(k) for k in kolom),
            urut=sql.Identifier(kolom[0]),
        )

        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    # None (kosong di database) ditampilkan sebagai teks kosong
    return [tuple("" if v is None else v for v in row) for row in rows]


def tambah(data):
    """Menyimpan 1 data baru. `data` berupa dict dari form:
    kodeBarang, merekBarang, Pembuat, Ukuran, qtyPerBox, Satuan, Keterangan
    """
    qty = data["qtyPerBox"]
    nilai = (
        data["kodeBarang"],
        data["merekBarang"],
        data["Pembuat"],
        data["Ukuran"],
        qty if qty != "" else None,   # kosong -> NULL
        data["Satuan"],
        data["Keterangan"],
    )

    try:
        with closing(get_connection()) as conn:
            kolom = _nama_kolom_asli(conn)

            query = sql.SQL(
                "INSERT INTO master_barang ({kolom}) VALUES ({isi})"
            ).format(
                kolom=sql.SQL(", ").join(sql.Identifier(k) for k in kolom),
                isi=sql.SQL(", ").join(sql.Placeholder() * len(kolom)),
            )

            with conn:   # commit otomatis kalau tidak ada error
                with conn.cursor() as cur:
                    cur.execute(query, nilai)
                    catat(
                        cur, "master_barang", "tambah", data["kodeBarang"],
                        "valid", f"Barang baru: {data['merekBarang']}".strip(": "),
                        sesudah=data,
                    )
    except errors.UniqueViolation:
        raise KodeBarangSudahAda(data["kodeBarang"])
def ambil_satu(kode):
    """Mengambil satu data barang berdasarkan kode barang."""
    with closing(get_connection()) as conn:
        kolom = _nama_kolom_asli(conn)

        query = sql.SQL(
            "SELECT {kolom} FROM master_barang WHERE {kode} = %s"
        ).format(
            kolom=sql.SQL(", ").join(
                sql.Identifier(k) for k in kolom
            ),
            kode=sql.Identifier(kolom[0]),
        )

        with conn.cursor() as cur:
            cur.execute(query, (kode,))
            row = cur.fetchone()

    if row is None:
        return None

    return tuple("" if v is None else v for v in row)
def ubah(kode_lama, data):
    """Memperbarui data barang berdasarkan kode barang lama."""
    qty = data["qtyPerBox"]

    nilai = (
        data["kodeBarang"],
        data["merekBarang"],
        data["Pembuat"],
        data["Ukuran"],
        qty if qty != "" else None,
        data["Satuan"],
        data["Keterangan"],
        kode_lama,
    )

    try:
        with closing(get_connection()) as conn:
            kolom = _nama_kolom_asli(conn)

            query = sql.SQL(
                """
                UPDATE master_barang
                SET {set_kolom}
                WHERE {kode} = %s
                """
            ).format(
                set_kolom=sql.SQL(", ").join(
                    sql.SQL("{} = %s").format(sql.Identifier(k))
                    for k in kolom
                ),
                kode=sql.Identifier(kolom[0]),
            )

            with conn:
                with conn.cursor() as cur:
                    cur.execute(query, nilai)

                    berhasil = cur.rowcount > 0

                    if berhasil:
                        catat(
                            cur,
                            "master_barang",
                            "edit",
                            data["kodeBarang"],
                            "valid",
                            f"Perubahan barang: {data['merekBarang']}",
                            sesudah=data,
                        )

            return berhasil

    except errors.UniqueViolation:
        raise KodeBarangSudahAda(data["kodeBarang"])