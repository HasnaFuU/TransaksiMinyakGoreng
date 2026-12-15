
from config.database import get_connection


def _ambil_dict(cur):
    kolom = [d[0] for d in cur.description]
    return [dict(zip(kolom, row)) for row in cur.fetchall()]


def _normalisasi(nama):
    return (
        str(nama or "")
        .lower()
        .replace("_", "")
        .replace(" ", "")
        .replace("/", "")
    )


def _ambil_nilai(data, *nama):
    peta = {
        _normalisasi(k): v
        for k, v in data.items()
    }

    for kandidat in nama:
        kunci = _normalisasi(kandidat)
        if kunci in peta:
            return peta[kunci]

    return None


def daftar():
    conn = get_connection()

    try:
        with conn.cursor() as cur:
            # Ambil data barang
            cur.execute('SELECT * FROM master_barang')
            barang = _ambil_dict(cur)

            # Ambil data harga
            cur.execute('SELECT * FROM master_harga')
            harga = _ambil_dict(cur)

            peta_harga = {
                str(row.get("kodeBarang")): row
                for row in harga
            }

            hasil = []

            for item in barang:
                kode = _ambil_nilai(item, "kodeBarang")

                if kode is None:
                    continue

                h = peta_harga.get(str(kode), {})

                hasil.append({
                    "kodeBarang": kode,
                    "merek": _ambil_nilai(
                        item, "merekBarang", "Merek"
                    ),
                    "pembuat": _ambil_nilai(
                        item, "pembuat", "Pembuat"
                    ),
                    "ukuran": _ambil_nilai(
                        item, "ukuran", "Ukuran"
                    ),
                    "qtyPerBox": _ambil_nilai(
                        item, "qtyPerBox", "Qty/Box"
                    ),
                    "satuan": _ambil_nilai(
                        item, "satuan", "Satuan"
                    ),
                    "TanggalBerlaku": h.get("TanggalBerlaku"),
                    "Status": h.get("Status"),
                    "HargaAVG": h.get("HargaMvAvg", 0),
                    "HargaJual": h.get("HargaJual", 0),
                })

            return hasil

    finally:
        conn.close()


def ambil(kode_barang):
    for item in daftar():
        if str(item["kodeBarang"]) == str(kode_barang):
            return item

    return None


def simpan(data):
    kode = str(data.get("kodeBarang", "")).strip()
    tanggal = data.get("TanggalBerlaku") or None
    status = str(data.get("Status", "Active")).strip()

    if not kode:
        raise ValueError("Kode barang harus dipilih.")

    if status not in ("Active", "Inactive"):
        raise ValueError("Status harus Active atau Inactive.")

    try:
        harga_jual = float(
            str(data.get("HargaJual", "0")).replace(",", "")
        )
    except ValueError:
        raise ValueError("Harga jual harus berupa angka.")

    if harga_jual < 0:
        raise ValueError("Harga jual tidak boleh negatif.")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            # Pastikan kode barang tersedia
            cur.execute(
                'SELECT 1 FROM master_barang WHERE "kodeBarang" = %s',
                (kode,)
            )

            if not cur.fetchone():
                raise ValueError("Kode barang tidak ditemukan.")

            # Simpan atau perbarui Master Harga
            cur.execute("""
                INSERT INTO master_harga (
                    "kodeBarang",
                    "TanggalBerlaku",
                    "Status",
                    "HargaJual",
                    "TanggalUpdate"
                )
                VALUES (%s, %s, %s, %s, NOW())

                ON CONFLICT ("kodeBarang")
                DO UPDATE SET
                    "TanggalBerlaku" = EXCLUDED."TanggalBerlaku",
                    "Status" = EXCLUDED."Status",
                    "HargaJual" = EXCLUDED."HargaJual",
                    "TanggalUpdate" = NOW()
            """, (
                kode,
                tanggal,
                status,
                harga_jual
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
