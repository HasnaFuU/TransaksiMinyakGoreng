import os
import sys
from contextlib import closing
from datetime import datetime

from psycopg2 import sql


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

from config.database import get_connection              # noqa: E402
from config.aktivitas import catat, catat_mandiri       # noqa: E402


# ------------------------------------------------------------------
# Kode status (harus sama dengan transaksi_pembelian.py)
# ------------------------------------------------------------------
STATUS_BELUM = "0"       # stUpdStk: belum direkonsiliasi
STATUS_SUDAH = "1"       # stUpdStk: sudah direkonsiliasi
STATUS_DELETED = "3"     # stTransaksi: dihapus, diabaikan

# Kunci untuk mencegah dua rekonsiliasi berjalan bersamaan
# (misalnya tombol manual ditekan saat jadwal jam 04:00 sedang berjalan)
_ID_KUNCI = 40404

KOL_PEMBELIAN = ["kodeBarang", "Tanggal", "Qty", "stUpdStk", "stTransaksi"]
KOL_STOCK = ["kodeBarang", "Tanggal", "stockSebelum", "stockPembelian",
             "stockPenjualan", "stockAkhir"]
KOL_LOG = ["Waktu", "BatasWaktu", "Pemicu", "JumlahTransaksi",
           "JumlahBarang", "Status", "Keterangan"]

_cache_kolom = {}


def _nama_kolom_asli(conn, tabel, daftar):
    """Nama kolom sebenarnya di tabel (huruf besar-kecil persis database),
    sesuai urutan `daftar`."""
    kunci = (tabel, tuple(daftar))
    if kunci in _cache_kolom:
        return _cache_kolom[kunci]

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
            f"Jalankan db/{tabel}.sql (atau db/rekonsiliasi.sql) dulu."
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
    _cache_kolom[kunci] = hasil
    return hasil


def _ids(nama_nama):
    return sql.SQL(", ").join(sql.Identifier(n) for n in nama_nama)


def _kolom_pembelian(conn):
    kol = _nama_kolom_asli(conn, "transaksi_pembelian", KOL_PEMBELIAN)
    return dict(zip(KOL_PEMBELIAN, kol))


def _syarat_menunggu(k):
    """Syarat SQL transaksi yang menunggu rekonsiliasi: stUpdStk 0, bukan
    Deleted, tanggal sudah lewat."""
    return sql.SQL(
        "{st} = %s AND COALESCE({trx}, '1') <> %s AND {tgl} <= %s"
    ).format(
        st=sql.Identifier(k["stUpdStk"]),
        trx=sql.Identifier(k["stTransaksi"]),
        tgl=sql.Identifier(k["Tanggal"]),
    )


def _agregasi(rows):
    """rows: (kodeBarang, Qty) -> ({kode: [jumlah, totalQty]}, jumlah transaksi)"""
    rincian = {}
    transaksi = 0
    for kode, qty in rows:
        item = rincian.setdefault(kode, [0, 0])
        item[0] += 1
        item[1] += qty or 0
        transaksi += 1
    return rincian, transaksi


# ------------------------------------------------------------------
# Pratinjau
# ------------------------------------------------------------------
def pratinjau(batas=None):
    """Apa yang AKAN diproses (tanpa mengubah apa pun).

    Mengembalikan dict:
      rincian   : list of (kodeBarang, jumlahTransaksi, totalQty), urut kode
      transaksi : jumlah transaksi yang akan diproses
    """
    batas = batas or datetime.now()

    with closing(get_connection()) as conn:
        k = _kolom_pembelian(conn)
        query = sql.SQL(
            "SELECT {kode}, {qty} FROM transaksi_pembelian WHERE {w}"
        ).format(
            kode=sql.Identifier(k["kodeBarang"]),
            qty=sql.Identifier(k["Qty"]),
            w=_syarat_menunggu(k),
        )
        with conn.cursor() as cur:
            cur.execute(query, (STATUS_BELUM, STATUS_DELETED, batas))
            rows = cur.fetchall()

    rincian, transaksi = _agregasi(rows)
    return {
        "rincian": [(kode, j, q) for kode, (j, q) in sorted(rincian.items())],
        "transaksi": transaksi,
    }


# ------------------------------------------------------------------
# Proses
# ------------------------------------------------------------------
def jalankan(pemicu="manual"):
    """Jalankan rekonsiliasi.

    pemicu: 'manual' (tombol di halaman) atau 'jadwal' (Task Scheduler).

    Mengembalikan dict:
      transaksi : jumlah transaksi yang ditambahkan ke stok
      barang    : jumlah barang yang stoknya berubah
      rincian   : list of (kodeBarang, stockSebelum, stockPembelian, stockAkhir)
    Kalau gagal, semua perubahan dibatalkan dan error dilempar ulang.
    """
    batas = datetime.now()

    try:
        with closing(get_connection()) as conn:
            with conn:   # satu transaksi: commit kalau sukses, rollback kalau error
                with conn.cursor() as cur:
                    # Hanya satu rekonsiliasi pada satu waktu
                    cur.execute("SELECT pg_advisory_xact_lock(%s)", (_ID_KUNCI,))

                    # 1) tandai transaksi stUpdStk 0 -> 1 sekaligus ambil datanya
                    k = _kolom_pembelian(conn)
                    update = sql.SQL(
                        "UPDATE transaksi_pembelian SET {st} = %s "
                        "WHERE {w} RETURNING {kode}, {qty}"
                    ).format(
                        st=sql.Identifier(k["stUpdStk"]),
                        w=_syarat_menunggu(k),
                        kode=sql.Identifier(k["kodeBarang"]),
                        qty=sql.Identifier(k["Qty"]),
                    )
                    cur.execute(
                        update,
                        (STATUS_SUDAH, STATUS_BELUM, STATUS_DELETED, batas),
                    )
                    rows = cur.fetchall()

                    agregat, transaksi = _agregasi(rows)

                    # 2) tambah catatan stok baru per barang
                    rincian = []
                    kol_stock = _nama_kolom_asli(conn, "stock_wh", KOL_STOCK)
                    s = dict(zip(KOL_STOCK, kol_stock))

                    q_terakhir = sql.SQL(
                        "SELECT {akhir} FROM stock_wh WHERE {kode} = %s "
                        "ORDER BY {tgl} DESC LIMIT 1"
                    ).format(
                        akhir=sql.Identifier(s["stockAkhir"]),
                        kode=sql.Identifier(s["kodeBarang"]),
                        tgl=sql.Identifier(s["Tanggal"]),
                    )
                    q_insert = sql.SQL(
                        "INSERT INTO stock_wh ({kolom}) VALUES ({isi})"
                    ).format(
                        kolom=_ids(kol_stock),
                        isi=sql.SQL(", ").join(sql.Placeholder() * len(kol_stock)),
                    )

                    for kode, (_jumlah, total_qty) in sorted(agregat.items()):
                        cur.execute(q_terakhir, (kode,))
                        baris = cur.fetchone()
                        sebelum = baris[0] if baris and baris[0] is not None else 0
                        akhir = sebelum + total_qty - 0   # penjualan belum ada

                        nilai = {
                            "kodeBarang": kode,
                            "Tanggal": datetime.now(),
                            "stockSebelum": sebelum,
                            "stockPembelian": total_qty,
                            "stockPenjualan": 0,
                            "stockAkhir": akhir,
                        }
                        cur.execute(q_insert, [nilai[c] for c in KOL_STOCK])
                        rincian.append((kode, sebelum, total_qty, akhir))

                    # 3) catat prosesnya (ikut dalam transaksi yang sama)
                    _catat_log(conn, cur, batas, pemicu, transaksi,
                               len(rincian), "OK", "")
                    catat(
                        cur, "rekonsiliasi", "proses",
                        batas.strftime("%Y-%m-%d %H:%M"), "ok",
                        f"{transaksi} transaksi, {len(rincian)} barang ({pemicu})",
                        sesudah={
                            "pemicu": pemicu,
                            "transaksi": transaksi,
                            "rincian": [
                                {"kodeBarang": kd, "stockSebelum": sb,
                                 "stockPembelian": pb, "stockAkhir": ak}
                                for kd, sb, pb, ak in rincian
                            ],
                        },
                    )

    except Exception as e:
        _catat_gagal(pemicu, batas, str(e))
        raise

    return {
        "transaksi": transaksi,
        "barang": len(rincian),
        "rincian": rincian,
    }


def _catat_log(conn, cur, batas, pemicu, jumlah_transaksi, jumlah_barang,
               status, ket):
    kol = _nama_kolom_asli(conn, "rekonsiliasi_log", KOL_LOG)
    query = sql.SQL("INSERT INTO rekonsiliasi_log ({kolom}) VALUES ({isi})").format(
        kolom=_ids(kol),
        isi=sql.SQL(", ").join(sql.Placeholder() * len(kol)),
    )
    cur.execute(
        query,
        [datetime.now(), batas, pemicu, jumlah_transaksi, jumlah_barang,
         status, (ket or "")[:250]],
    )


def _catat_gagal(pemicu, batas, pesan):
    """Catat kegagalan (terpisah dari transaksi yang dibatalkan).
    Kalau ini pun gagal (misalnya database mati), diabaikan."""
    try:
        with closing(get_connection()) as conn:
            with conn:
                with conn.cursor() as cur:
                    _catat_log(conn, cur, batas, pemicu, 0, 0, "GAGAL", pesan)
    except Exception:
        pass

    catat_mandiri(
        "rekonsiliasi", "gagal", batas.strftime("%Y-%m-%d %H:%M"), "gagal",
        pesan[:250], sesudah={"pemicu": pemicu},
    )


# Riwayat
def riwayat(batas_baris=20):
    """Riwayat proses terbaru: list of
    (waktu 'YYYY-MM-DD HH:MM', pemicu, jumlahTransaksi, jumlahBarang, status, keterangan)"""
    with closing(get_connection()) as conn:
        kol = _nama_kolom_asli(conn, "rekonsiliasi_log", KOL_LOG)
        k = dict(zip(KOL_LOG, kol))
        query = sql.SQL(
            "SELECT {waktu}, {pemicu}, {jt}, {jb}, {status}, {ket} "
            "FROM rekonsiliasi_log ORDER BY {waktu} DESC LIMIT %s"
        ).format(
            waktu=sql.Identifier(k["Waktu"]),
            pemicu=sql.Identifier(k["Pemicu"]),
            jt=sql.Identifier(k["JumlahTransaksi"]),
            jb=sql.Identifier(k["JumlahBarang"]),
            status=sql.Identifier(k["Status"]),
            ket=sql.Identifier(k["Keterangan"]),
        )
        with conn.cursor() as cur:
            cur.execute(query, (batas_baris,))
            rows = cur.fetchall()

    hasil = []
    for waktu, pemicu, jt, jb, status, ket in rows:
        hasil.append((waktu.strftime("%Y-%m-%d %H:%M"), pemicu, jt, jb,
                      status, ket or ""))
    return hasil