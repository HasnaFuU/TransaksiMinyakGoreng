import os
import sys
from contextlib import closing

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


# Urutan kolom = urutan di tabel list:
KOLOM = [
    "kodeBarang",
    "merekBarang",
    "Pembuat",
    "Ukuran",
    "Qty",
    "Harga",
    "Tanggal",
    "namaPenjual",
    "stUpdStk",
    "stTransaksi",
    "Keterangan",
]

# ------------------------------------------------------------------
# KODE STATUS yang disimpan di database
# ------------------------------------------------------------------
# stUpdStk (CHAR(1)): status rekonsiliasi
STATUS_BELUM = "0"
STATUS_SUDAH = "1"
STATUS_IGNORE = "2"
STATUS_AWAL = STATUS_BELUM       # transaksi baru otomatis 0

# stTransaksi (CHAR(2)): status transaksi
STATUS_VALID = "1"
STATUS_CHANGED = "2"
STATUS_DELETED = "3"

NAMA_UPDATE_STOK = {
    STATUS_BELUM: "Belum",
    STATUS_SUDAH: "Sudah",
    STATUS_IGNORE: "Ignore",
}
NAMA_TRANSAKSI = {
    STATUS_VALID: "Valid",
    STATUS_CHANGED: "Changed",
    STATUS_DELETED: "Deleted",
}

# Nama status untuk riwayat aktivitas
_RIWAYAT_STATUS = {
    STATUS_VALID: "valid",
    STATUS_CHANGED: "changed",
    STATUS_DELETED: "deleted",
}

_cache_kolom = {}


class KodeBarangTidakAda(Exception):
    """Kode barang belum ada di master_barang (melanggar foreign key)."""


class TransaksiTidakAda(Exception):
    """Transaksi tidak ditemukan (atau sudah dihapus)."""


class SudahDirekonsiliasi(Exception):
    """Transaksi sudah direkonsiliasi (stoknya sudah terhitung), tidak bisa
    diubah atau dihapus langsung."""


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
            f"Jalankan db/{tabel}.sql dulu."
        )

    hilang = [k for k in daftar if k.lower() not in ada]
    if hilang:
        petunjuk = ""
        if "id" in hilang and tabel == "transaksi_pembelian":
            petunjuk = " Jalankan db/migrasi_status_dan_riwayat.sql dulu."
        raise RuntimeError(
            f"Kolom berikut tidak ada di tabel {tabel}: "
            + ", ".join(hilang)
            + ". Kolom yang ada: "
            + ", ".join(sorted(ada.values()))
            + "."
            + petunjuk
        )

    hasil = [ada[k.lower()] for k in daftar]
    _cache_kolom[kunci] = hasil
    return hasil


def _ids(nama_nama):
    return sql.SQL(", ").join(sql.Identifier(n) for n in nama_nama)


def _peta(conn):
    """{nama logis: nama kolom asli di database}, termasuk kolom id."""
    daftar = KOLOM + ["id"]
    kol = _nama_kolom_asli(conn, "transaksi_pembelian", daftar)
    return dict(zip(daftar, kol))


def _bersih(nama, nilai):
    """Kolom CHAR berisi spasi di belakang; buang supaya mudah dibandingkan."""
    if nama in ("stUpdStk", "stTransaksi") and nilai is not None:
        return str(nilai).strip()
    return nilai


def _format_baris(row):
    """Ubah 1 baris dari database jadi tampilan tabel (urutan KOLOM)."""
    hasil = []
    for nama, nilai in zip(KOLOM, row):
        if nilai is None:
            nilai = ""
        elif nama == "Tanggal":
            # Tampilkan tanggalnya saja (lebar kolom Tanggal di tabel hanya
            # cukup untuk tanggal). Jam tetap tersimpan di database.
            nilai = nilai.strftime("%Y-%m-%d")
        elif nama == "stUpdStk":
            nilai = str(nilai).strip()
            nilai = NAMA_UPDATE_STOK.get(nilai, nilai)
        elif nama == "stTransaksi":
            nilai = str(nilai).strip()
            nilai = NAMA_TRANSAKSI.get(nilai, nilai)
        hasil.append(nilai)
    return tuple(hasil)


def _bukan_deleted(p):
    """Syarat SQL: transaksi yang tidak berstatus Deleted."""
    return sql.SQL("COALESCE({trx}, '1') <> %s").format(
        trx=sql.Identifier(p["stTransaksi"])
    )


# ------------------------------------------------------------------
# Membaca
# ------------------------------------------------------------------
def hitung_total():
    """Jumlah transaksi (yang tidak Deleted)."""
    with closing(get_connection()) as conn:
        p = _peta(conn)
        query = sql.SQL("SELECT COUNT(*) FROM transaksi_pembelian WHERE {w}").format(
            w=_bukan_deleted(p)
        )
        with conn.cursor() as cur:
            cur.execute(query, (STATUS_DELETED,))
            return cur.fetchone()[0]


def ambil_halaman(halaman, batas, dengan_id=False):
    """Data untuk 1 halaman, terbaru di atas, tanpa yang Deleted.
    dengan_id=True: tiap baris ditambah id di elemen terakhir."""
    with closing(get_connection()) as conn:
        p = _peta(conn)
        kolom = [p[k] for k in KOLOM] + [p["id"]]

        query = sql.SQL(
            "SELECT {kolom} FROM transaksi_pembelian WHERE {w} "
            "ORDER BY {tgl} DESC, {id} DESC LIMIT %s OFFSET %s"
        ).format(
            kolom=_ids(kolom),
            w=_bukan_deleted(p),
            tgl=sql.Identifier(p["Tanggal"]),
            id=sql.Identifier(p["id"]),
        )
        with conn.cursor() as cur:
            cur.execute(query, (STATUS_DELETED, batas, (halaman - 1) * batas))
            rows = cur.fetchall()

    return [
        _format_baris(r[:-1]) + ((r[-1],) if dengan_id else ())
        for r in rows
    ]


def cari(kode="", tanggal=None, batas=3, dengan_id=False):
    """Cari berdasarkan sebagian kode barang dan/atau tanggal (objek date),
    tanpa yang Deleted."""
    with closing(get_connection()) as conn:
        p = _peta(conn)
        kolom = [p[k] for k in KOLOM] + [p["id"]]
        tgl = sql.Identifier(p["Tanggal"])
        kode_id = sql.Identifier(p["kodeBarang"])

        syarat = [_bukan_deleted(p)]
        param = [STATUS_DELETED]
        if kode:
            syarat.append(sql.SQL("{} ILIKE %s").format(kode_id))
            param.append(f"%{kode}%")
        if tanggal:
            syarat.append(sql.SQL("{}::date = %s").format(tgl))
            param.append(tanggal)

        query = sql.SQL(
            "SELECT {kolom} FROM transaksi_pembelian WHERE {w} "
            "ORDER BY {tgl} DESC, {id} DESC LIMIT %s"
        ).format(
            kolom=_ids(kolom),
            w=sql.SQL(" AND ").join(syarat),
            tgl=tgl,
            id=sql.Identifier(p["id"]),
        )
        param.append(batas)

        with conn.cursor() as cur:
            cur.execute(query, param)
            rows = cur.fetchall()

    return [
        _format_baris(r[:-1]) + ((r[-1],) if dengan_id else ())
        for r in rows
    ]


def _baca_baris(cur, p, id_transaksi, kunci_baris=False):
    """Baca 1 baris sebagai dict (kunci = KOLOM + 'id'); None kalau tidak ada.
    kunci_baris=True mengunci baris (FOR UPDATE) selama transaksi berjalan."""
    kolom = [p[k] for k in KOLOM] + [p["id"]]
    query = sql.SQL(
        "SELECT {kolom} FROM transaksi_pembelian WHERE {id} = %s{kunci}"
    ).format(
        kolom=_ids(kolom),
        id=sql.Identifier(p["id"]),
        kunci=sql.SQL(" FOR UPDATE" if kunci_baris else ""),
    )
    cur.execute(query, (id_transaksi,))
    row = cur.fetchone()
    if row is None:
        return None
    return {nama: _bersih(nama, nilai) for nama, nilai in zip(KOLOM + ["id"], row)}


def ambil_satu(id_transaksi):
    """Isi 1 transaksi (nilai asli) sebagai dict, untuk mengisi form Edit.
    Mengembalikan None kalau tidak ada atau sudah Deleted."""
    with closing(get_connection()) as conn:
        p = _peta(conn)
        with conn.cursor() as cur:
            baris = _baca_baris(cur, p, id_transaksi)
    if baris is None or baris["stTransaksi"] == STATUS_DELETED:
        return None
    return baris


# ------------------------------------------------------------------
# Menulis (semuanya tercatat di riwayat aktivitas, satu transaksi database)
# ------------------------------------------------------------------
def tambah(data):
    """Simpan 1 transaksi baru. `data` = dict dengan kunci seperti KOLOM,
    Tanggal berupa datetime, Qty dan Harga berupa int.
    Mengembalikan id transaksi baru."""
    nilai = [data[k] for k in KOLOM]

    try:
        with closing(get_connection()) as conn:
            p = _peta(conn)
            query = sql.SQL(
                "INSERT INTO transaksi_pembelian ({kolom}) VALUES ({isi}) "
                "RETURNING {id}"
            ).format(
                kolom=_ids([p[k] for k in KOLOM]),
                isi=sql.SQL(", ").join(sql.Placeholder() * len(KOLOM)),
                id=sql.Identifier(p["id"]),
            )
            with conn:   # commit otomatis kalau tidak ada error
                with conn.cursor() as cur:
                    cur.execute(query, nilai)
                    baru = cur.fetchone()[0]
                    catat(
                        cur, "transaksi_pembelian", "tambah",
                        f"#{baru} {data['kodeBarang']}",
                        _RIWAYAT_STATUS.get(str(data["stTransaksi"]).strip(), "valid"),
                        f"Pembelian {data['kodeBarang']} qty {data['Qty']}",
                        sesudah={**data, "id": baru},
                    )
    except errors.ForeignKeyViolation:
        raise KodeBarangTidakAda(data["kodeBarang"])
    return baru


def _pastikan_boleh_diubah(baris, id_transaksi):
    if baris is None or baris["stTransaksi"] == STATUS_DELETED:
        raise TransaksiTidakAda(id_transaksi)
    if baris["stUpdStk"] != STATUS_BELUM:
        raise SudahDirekonsiliasi(id_transaksi)


def ubah(id_transaksi, data):
    """Ubah 1 transaksi yang belum direkonsiliasi. Statusnya jadi Changed (2).
    `data` = dict seperti untuk tambah(); status di `data` diabaikan."""
    ubah_kolom = [k for k in KOLOM if k not in ("stUpdStk", "stTransaksi")]

    try:
        with closing(get_connection()) as conn:
            p = _peta(conn)
            with conn:
                with conn.cursor() as cur:
                    sebelum = _baca_baris(cur, p, id_transaksi, kunci_baris=True)
                    _pastikan_boleh_diubah(sebelum, id_transaksi)

                    set_sql = sql.SQL(", ").join(
                        sql.SQL("{} = %s").format(sql.Identifier(p[k]))
                        for k in ubah_kolom + ["stTransaksi"]
                    )
                    query = sql.SQL(
                        "UPDATE transaksi_pembelian SET {set} WHERE {id} = %s"
                    ).format(set=set_sql, id=sql.Identifier(p["id"]))
                    cur.execute(
                        query,
                        [data[k] for k in ubah_kolom] + [STATUS_CHANGED, id_transaksi],
                    )

                    sesudah = {k: data[k] for k in ubah_kolom}
                    sesudah.update({
                        "stUpdStk": sebelum["stUpdStk"],
                        "stTransaksi": STATUS_CHANGED,
                        "id": id_transaksi,
                    })
                    catat(
                        cur, "transaksi_pembelian", "ubah",
                        f"#{id_transaksi} {data['kodeBarang']}", "changed",
                        f"Transaksi #{id_transaksi} diubah",
                        sebelum=sebelum, sesudah=sesudah,
                    )
    except errors.ForeignKeyViolation:
        raise KodeBarangTidakAda(data["kodeBarang"])


def hapus(id_transaksi):
    """Hapus (soft delete) 1 transaksi yang belum direkonsiliasi:
    stTransaksi jadi Deleted (3) dan stUpdStk jadi Ignore (2)."""
    with closing(get_connection()) as conn:
        p = _peta(conn)
        with conn:
            with conn.cursor() as cur:
                sebelum = _baca_baris(cur, p, id_transaksi, kunci_baris=True)
                _pastikan_boleh_diubah(sebelum, id_transaksi)

                query = sql.SQL(
                    "UPDATE transaksi_pembelian SET {trx} = %s, {upd} = %s "
                    "WHERE {id} = %s"
                ).format(
                    trx=sql.Identifier(p["stTransaksi"]),
                    upd=sql.Identifier(p["stUpdStk"]),
                    id=sql.Identifier(p["id"]),
                )
                cur.execute(query, (STATUS_DELETED, STATUS_IGNORE, id_transaksi))

                catat(
                    cur, "transaksi_pembelian", "hapus",
                    f"#{id_transaksi} {sebelum['kodeBarang']}", "deleted",
                    f"Transaksi #{id_transaksi} dihapus (status Deleted, diabaikan)",
                    sebelum=sebelum,
                    sesudah={"stTransaksi": STATUS_DELETED,
                             "stUpdStk": STATUS_IGNORE},
                )


# ------------------------------------------------------------------
# Master barang (untuk isi otomatis di form)
# ------------------------------------------------------------------
def ambil_master():
    """Daftar barang dari master_barang untuk isi otomatis di form:
    list of (kodeBarang, merekBarang, pembuat, ukuran)."""
    daftar = ["kodeBarang", "merekBarang", "pembuat", "ukuran"]
    with closing(get_connection()) as conn:
        kol = _nama_kolom_asli(conn, "master_barang", daftar)
        query = sql.SQL("SELECT {kolom} FROM master_barang ORDER BY {urut}").format(
            kolom=_ids(kol), urut=sql.Identifier(kol[0])
        )
        with conn.cursor() as cur:
            cur.execute(query)
            rows = cur.fetchall()

    return [tuple("" if v is None else v for v in r) for r in rows]