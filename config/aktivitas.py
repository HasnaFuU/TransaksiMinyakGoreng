import getpass
import json
from contextlib import closing

from psycopg2 import errors
from psycopg2.extras import Json

from config.database import get_connection

# Daftar modul yang tercatat (dipakai untuk pilihan filter di halaman riwayat)
DAFTAR_MODUL = [
    "master_barang",
    "transaksi_pembelian",
    "stock_wh",
    "rekonsiliasi",
]


def _dump(obj):
    return json.dumps(obj, default=str, ensure_ascii=False)


def _json(obj):
    return None if obj is None else Json(obj, dumps=_dump)


def nama_pengguna():
    """Nama pengguna Windows yang sedang menjalankan aplikasi."""
    try:
        return getpass.getuser()[:50]
    except Exception:
        return "-"


def catat(cur, modul, aksi, kunci, status, keterangan="",
          sebelum=None, sesudah=None):
    """Tambah 1 catatan riwayat memakai cursor `cur` (satu transaksi dengan
    perubahan datanya).

    modul     : master_barang / transaksi_pembelian / stock_wh / rekonsiliasi
    aksi      : tambah / ubah / hapus / proses / gagal
    kunci     : penanda data, misal "#12 MG-001"
    status    : valid / changed / deleted / ok / gagal
    sebelum   : dict isi data sebelum perubahan (untuk ubah dan hapus)
    sesudah   : dict isi data sesudah perubahan
    """
    try:
        cur.execute(
            """
            INSERT INTO riwayat_aktivitas
                (modul, aksi, kunci, status, keterangan, sebelum, sesudah, pengguna)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (modul, aksi, (kunci or "")[:60], status, (keterangan or "")[:250],
             _json(sebelum), _json(sesudah), nama_pengguna()),
        )
    except errors.UndefinedTable:
        raise RuntimeError(
            "Tabel riwayat_aktivitas belum dibuat. "
            "Jalankan db/migrasi_status_dan_riwayat.sql di PostgreSQL dulu."
        )


def catat_mandiri(modul, aksi, kunci, status, keterangan="",
                  sebelum=None, sesudah=None):
    """Catat di transaksi sendiri (untuk kegagalan, saat transaksi utamanya
    sudah dibatalkan). Kalau pencatatan ini pun gagal, diabaikan."""
    try:
        with closing(get_connection()) as conn:
            with conn:
                with conn.cursor() as cur:
                    catat(cur, modul, aksi, kunci, status, keterangan,
                          sebelum, sesudah)
    except Exception:
        pass


# ------------------------------------------------------------------
# Membaca riwayat (untuk halaman Riwayat Aktivitas)
# ------------------------------------------------------------------
def ambil_riwayat(modul=None, kunci="", batas=200):
    """Riwayat terbaru di atas.

    Mengembalikan list of
    (id, waktu 'YYYY-MM-DD HH:MM:SS', modul, aksi, kunci, status, keterangan, pengguna)
    """
    syarat, param = [], []
    if modul:
        syarat.append("modul = %s")
        param.append(modul)
    if kunci:
        syarat.append("kunci ILIKE %s")
        param.append(f"%{kunci}%")
    where = (" WHERE " + " AND ".join(syarat)) if syarat else ""

    param.append(batas)
    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, waktu, modul, aksi, kunci, status, keterangan, pengguna "
                f"FROM riwayat_aktivitas{where} ORDER BY waktu DESC, id DESC LIMIT %s",
                param,
            )
            rows = cur.fetchall()

    return [
        (i, w.strftime("%Y-%m-%d %H:%M:%S"), m, a, k or "", s or "", ket or "", p or "")
        for i, w, m, a, k, s, ket, p in rows
    ]


def ambil_detail(id_riwayat):
    """(sebelum, sesudah) sebagai dict (atau None) untuk satu catatan riwayat."""
    with closing(get_connection()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT sebelum, sesudah FROM riwayat_aktivitas WHERE id = %s",
                (id_riwayat,),
            )
            row = cur.fetchone()
    return (row[0], row[1]) if row else (None, None)