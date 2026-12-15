import os
import sys
from contextlib import closing
from datetime import datetime

from psycopg2 import errors, sql


def _daftarkan_folder_proyek():
    """Cari folder induk yang berisi folder "config", lalu daftarkan ke Python
    supaya "from config.database import ..." bisa ditemukan, di folder mana
    pun file ini diletakkan."""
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


# Urutan kolom di tabel stock_wh
KOLOM = [
    "kodeBarang",
    "Tanggal",
    "stockSebelum",
    "stockPembelian",
    "stockPenjualan",
    "stockAkhir",
]

# Kolom yang ditampilkan di layar (Tanggal hanya ada di database)
KOLOM_TAMPIL = [k for k in KOLOM if k != "Tanggal"]

_cache_kolom = {}


class KodeBarangTidakAda(Exception):
    """Kode barang belum ada di master_barang (melanggar foreign key)."""


def _nama_kolom_asli(conn, tabel, daftar):
    """Nama kolom sebenarnya di tabel (huruf besar-kecil persis database),
    sesuai urutan `daftar`."""
    if tabel in _cache_kolom:
        return _cache_kolom[tabel]

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = %s
              AND table_schema = ANY (current_schemas(false))
            """,
            (tabel,),
        )
        ada = {nama.lower(): nama for (nama,) in cur.fetchall()}

    if not ada:
        raise RuntimeError(
            f"Tabel {tabel} tidak ditemukan di database. "
            f"Jalankan db/{tabel}.sql dulu."
        )

    hilang = [k for k in daftar if k.lower() not in ada]
    if hilang:
        raise RuntimeError(
            f"Kolom berikut tidak ada di tabel {tabel}: "
            + ", ".join(hilang)
            + ". Kolom yang ada: "
            + ", ".join(sorted(ada.values()))
        )

    hasil = [ada[k.lower()] for k in daftar]
    _cache_kolom[tabel] = hasil
    return hasil


def _ids(nama_nama):
    return sql.SQL(", ").join(sql.Identifier(n) for n in nama_nama)


def _kolom_stock(conn):
    return _nama_kolom_asli(conn, "stock_wh", KOLOM)


def ambil_stok_terkini():
    """Stok terkini tiap barang (baris dengan Tanggal paling baru),
    diurutkan menurut kode barang.

    Mengembalikan list of tuple sesuai KOLOM_TAMPIL:
    kodeBarang, stockSebelum, stockPembelian, stockPenjualan, stockAkhir
    """
    with closing(get_connection()) as conn:
        kol = _kolom_stock(conn)
        kode = sql.Identifier(kol[KOLOM.index("kodeBarang")])
        tgl = sql.Identifier(kol[KOLOM.index("Tanggal")])
        tampil = [kol[KOLOM.index(k)] for k in KOLOM_TAMPIL]

        query = sql.SQL(
            "SELECT DISTINCT ON ({kode}) {kolom} FROM stock_wh "
            "ORDER BY {kode}, {tgl} DESC"
        ).format(kode=kode, kolom=_ids(tampil), tgl=tgl)

        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    return [tuple("" if v is None else v for v in r) for r in rows]


def stok_akhir_terakhir(kode_barang):
    """stockAkhir terbaru untuk satu barang; 0 kalau belum pernah dicatat."""
    with closing(get_connection()) as conn:
        kol = _kolom_stock(conn)
        kode = sql.Identifier(kol[KOLOM.index("kodeBarang")])
        tgl = sql.Identifier(kol[KOLOM.index("Tanggal")])
        akhir = sql.Identifier(kol[KOLOM.index("stockAkhir")])

        query = sql.SQL(
            "SELECT {akhir} FROM stock_wh WHERE {kode} = %s "
            "ORDER BY {tgl} DESC LIMIT 1"
        ).format(akhir=akhir, kode=kode, tgl=tgl)

        with conn.cursor() as cur:
            cur.execute(query, (kode_barang,))
            row = cur.fetchone()

    return row[0] if row and row[0] is not None else 0


def ambil_kode_master():
    """Daftar kode barang dari master_barang (untuk pilihan di form)."""
    with closing(get_connection()) as conn:
        kol = _nama_kolom_asli(conn, "master_barang", ["kodeBarang"])
        query = sql.SQL("SELECT {k} FROM master_barang ORDER BY {k}").format(
            k=sql.Identifier(kol[0])
        )
        with conn.cursor() as cur:
            cur.execute(query)
            return [r[0] for r in cur.fetchall()]


def tambah(data):
    """Simpan 1 catatan stok. `data` = dict dengan kunci kodeBarang,
    stockSebelum, stockPembelian, stockPenjualan, stockAkhir (angka int).
    Tanggal diisi otomatis dengan waktu sekarang."""
    data = dict(data)
    data["Tanggal"] = datetime.now()
    nilai = [data[k] for k in KOLOM]

    try:
        with closing(get_connection()) as conn:
            kol = _kolom_stock(conn)
            query = sql.SQL(
                "INSERT INTO stock_wh ({kolom}) VALUES ({isi})"
            ).format(
                kolom=_ids(kol),
                isi=sql.SQL(", ").join(sql.Placeholder() * len(kol)),
            )
            with conn:   # commit otomatis kalau tidak ada error
                with conn.cursor() as cur:
                    cur.execute(query, nilai)
                    catat(
                        cur, "stock_wh", "tambah", data["kodeBarang"], "valid",
                        f"Stok {data['kodeBarang']}: "
                        f"{data['stockSebelum']} + {data['stockPembelian']} "
                        f"- {data['stockPenjualan']} = {data['stockAkhir']}",
                        sesudah=data,
                    )
    except errors.ForeignKeyViolation:
        raise KodeBarangTidakAda(data["kodeBarang"])