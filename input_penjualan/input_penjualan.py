
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from config.database import get_connection


def _desimal(nilai):
    try:
        return Decimal(str(nilai or 0))
    except (InvalidOperation, ValueError):
        return Decimal("0")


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


def _ambil_barang(cur, kode):
    cur.execute(
        'SELECT * FROM master_barang WHERE "kodeBarang" = %s',
        (kode,)
    )

    baris = cur.fetchone()

    if not baris:
        return None

    kolom = [d[0] for d in cur.description]
    barang = dict(zip(kolom, baris))

    return {
        "kodeBarang": kode,
        "merekBarang": _ambil_nilai(
            barang, "merekBarang", "Merek"
        ) or "",
        "pembuat": _ambil_nilai(
            barang, "pembuat", "Pembuat"
        ) or "",
        "ukuran": _ambil_nilai(
            barang, "ukuran", "Ukuran"
        ) or "",
        "satuan": _ambil_nilai(
            barang, "satuan", "Satuan"
        ) or "",
        "qtyPerBox": _desimal(
            _ambil_nilai(barang, "qtyPerBox", "Qty/Box")
        ),
    }


def cari_barang(kode):
    kode = str(kode or "").strip()

    if not kode:
        return None

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            barang = _ambil_barang(cur, kode)

            if not barang:
                return None

            cur.execute("""
                SELECT "HargaJual"
                FROM master_harga
                WHERE "kodeBarang" = %s
            """, (kode,))

            harga = cur.fetchone()

            barang["HargaSatuan"] = float(
                _desimal(harga[0]) if harga else Decimal("0")
            )

            return barang

    finally:
        conn.close()


def simpan_transaksi(data):
    daftar_barang = data.get("items", [])
    uang_cash = _desimal(data.get("uangCash"))

    if not daftar_barang:
        raise ValueError("Belum ada barang yang dimasukkan.")

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            detail = []
            kebutuhan_stok = {}
            total_belanja = Decimal("0")

            # Ambil ulang data barang dan harga dari database
            for item in daftar_barang:
                kode = str(item.get("kodeBarang", "")).strip()
                jumlah = _desimal(item.get("jumlah"))

                if not kode:
                    continue

                if jumlah <= 0 or jumlah != jumlah.to_integral_value():
                    raise ValueError(
                        "Jumlah barang harus berupa bilangan bulat positif."
                    )

                barang = _ambil_barang(cur, kode)

                if not barang:
                    raise ValueError(
                        f"Barang dengan barcode {kode} tidak ditemukan."
                    )

                qty_per_box = barang["qtyPerBox"]

                if qty_per_box <= 0:
                    raise ValueError(
                        f"Qty/Box barang {kode} tidak valid."
                    )

                cur.execute("""
                    SELECT "HargaJual"
                    FROM master_harga
                    WHERE "kodeBarang" = %s
                """, (kode,))

                hasil_harga = cur.fetchone()

                if not hasil_harga:
                    raise ValueError(
                        f"Harga jual barang {kode} belum tersedia."
                    )

                harga = _desimal(hasil_harga[0])

                if harga <= 0:
                    raise ValueError(
                        f"Harga jual barang {kode} belum diisi."
                    )

                total = (
                    jumlah * harga
                ).quantize(
                    Decimal("1"),
                    rounding=ROUND_HALF_UP
                )

                total_belanja += total

                detail.append({
                    "kodeBarang": kode,
                    "merekBarang": barang["merekBarang"],
                    "pembuat": barang["pembuat"],
                    "ukuran": barang["ukuran"],
                    "satuan": barang["satuan"],
                    "jumlah": jumlah,
                    "harga": harga,
                    "total": total,
                })

                # Stock WH menyimpan stok dalam PCS.
                # Qty/Box mengubah jumlah jual menjadi jumlah PCS.
                jumlah_pcs = int(jumlah * qty_per_box)

                kebutuhan_stok[kode] = (
                    kebutuhan_stok.get(kode, 0) + jumlah_pcs
                )

            if not detail:
                raise ValueError("Tidak ada barang yang valid.")

            total_belanja = total_belanja.quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP
            )

            if uang_cash < total_belanja:
                raise ValueError(
                    "Uang cash kurang dari total belanja."
                )

            kembali = uang_cash - total_belanja

            # Periksa stok dan kunci baris stok terakhir
            stok_sebelum = {}

            for kode, jumlah_pcs in kebutuhan_stok.items():
                cur.execute("""
                    SELECT "stockAkhir"
                    FROM stock_wh
                    WHERE "kodeBarang" = %s
                    ORDER BY "Tanggal" DESC
                    LIMIT 1
                    FOR UPDATE
                """, (kode,))

                hasil_stok = cur.fetchone()

                tersedia = int(hasil_stok[0]) if hasil_stok else 0

                if tersedia < jumlah_pcs:
                    raise ValueError(
                        f"Stok barang {kode} tidak cukup. "
                        f"Stok tersedia: {tersedia} PCS."
                    )

                stok_sebelum[kode] = tersedia

            # Simpan transaksi utama
            cur.execute("""
                INSERT INTO penjualan (
                    "TotalBelanja",
                    "UangCash",
                    "Kembali"
                )
                VALUES (%s, %s, %s)
                RETURNING id
            """, (
                total_belanja,
                uang_cash,
                kembali
            ))

            penjualan_id = cur.fetchone()[0]

            # Simpan setiap barang yang dibeli
            for item in detail:
                cur.execute("""
                    INSERT INTO detail_penjualan (
                        "penjualan_id",
                        "kodeBarang",
                        "merekBarang",
                        "pembuat",
                        "ukuran",
                        "satuan",
                        "Jumlah",
                        "HargaSatuan",
                        "Total"
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, (
                    penjualan_id,
                    item["kodeBarang"],
                    item["merekBarang"],
                    item["pembuat"],
                    item["ukuran"],
                    item["satuan"],
                    item["jumlah"],
                    item["harga"],
                    item["total"]
                ))

            # Kurangi Stock WH
            for kode, jumlah_pcs in kebutuhan_stok.items():
                sebelum = stok_sebelum[kode]
                akhir = sebelum - jumlah_pcs

                cur.execute("""
                    INSERT INTO stock_wh (
                        "kodeBarang",
                        "Tanggal",
                        "stockSebelum",
                        "stockPembelian",
                        "stockPenjualan",
                        "stockAkhir"
                    )
                    VALUES (
                        %s, NOW(), %s, 0, %s, %s
                    )
                """, (
                    kode,
                    sebelum,
                    jumlah_pcs,
                    akhir
                ))

        conn.commit()

        return {
            "id": penjualan_id,
            "totalBelanja": float(total_belanja),
            "uangCash": float(uang_cash),
            "kembali": float(kembali),
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()