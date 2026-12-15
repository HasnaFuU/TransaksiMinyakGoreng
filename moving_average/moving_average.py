
from decimal import Decimal, ROUND_HALF_UP


def _decimal(nilai):
    return Decimal(str(nilai or 0))


def _bulat(nilai):
    return nilai.quantize(
        Decimal("1"),
        rounding=ROUND_HALF_UP
    )


def hitung(
    stock_baru,
    harga_beli,
    stock_mvavg,
    mvavg_sebelumnya
):
    """
    Semua jumlah stok menggunakan satuan pembelian.
    Contoh barang biasa: DUS.
    Harga menggunakan harga per satuan pembelian.
    """

    stock_baru = _decimal(stock_baru)
    harga_beli = _decimal(harga_beli)
    stock_mvavg = _decimal(stock_mvavg)
    mvavg_sebelumnya = _decimal(mvavg_sebelumnya)

    total_beli = stock_baru * harga_beli

    harga_stock_mvavg = (
        stock_mvavg * mvavg_sebelumnya
    )

    total_stock = stock_baru + stock_mvavg

    if total_stock <= 0:
        raise ValueError("Total stok tidak boleh nol.")

    mvavg_baru = (
        total_beli + harga_stock_mvavg
    ) / total_stock

    return {
        "StockBaru": stock_baru,
        "HargaBeli": harga_beli,
        "TotalBeli": _bulat(total_beli),
        "StockMvAvg": stock_mvavg,
        "HargaStockMvAvg": _bulat(harga_stock_mvavg),
        "MvAvg": _bulat(mvavg_baru),
    }


def proses_pembelian(
    cur,
    kode_barang,
    tanggal,
    qty_pembelian,
    total_pembelian,
    stock_sebelum_pcs,
):
    """
    Dipanggil ketika rekonsiliasi memproses pembelian.

    stock_sebelum_pcs:
        Stok sebelum pembelian dalam total PCS.

    qty_pembelian:
        Jumlah pembelian dalam satuan pembelian.
        Untuk barang biasa: DUS.

    total_pembelian:
        Total nilai pembelian seluruh transaksi barang tersebut.
    """

    qty_pembelian = _decimal(qty_pembelian)
    total_pembelian = _decimal(total_pembelian)
    stock_sebelum_pcs = _decimal(stock_sebelum_pcs)

    if qty_pembelian <= 0:
        return None

    # Ambil faktor konversi dan satuan dari Master Barang.
    cur.execute(
        """
        SELECT "qtyPerBox", "satuan"
        FROM master_barang
        WHERE "kodeBarang" = %s
        """,
        (kode_barang,)
    )

    master = cur.fetchone()

    if not master:
        raise ValueError(
            f"Barang {kode_barang} tidak ditemukan di Master Barang."
        )

    qty_per_box = _decimal(master[0])
    satuan = str(master[1] or "").strip()

    if qty_per_box <= 0:
        raise ValueError(
            f"qtyPerBox barang {kode_barang} tidak valid."
        )

    # Stok lama disimpan Stock WH dalam PCS.
    # Konversikan ke satuan pembelian.
    stock_mvavg = stock_sebelum_pcs / qty_per_box

    # Harga rata-rata sebelumnya dari Master Harga.
    cur.execute(
        """
        SELECT "HargaMvAvg"
        FROM master_harga
        WHERE "kodeBarang" = %s
        FOR UPDATE
        """,
        (kode_barang,)
    )

    harga_lama = cur.fetchone()

    mvavg_sebelumnya = (
        _decimal(harga_lama[0])
        if harga_lama
        else Decimal("0")
    )

    # Harga beli rata-rata apabila terdapat beberapa
    # transaksi pembelian dengan harga berbeda.
    harga_beli = total_pembelian / qty_pembelian

    hasil = hitung(
        stock_baru=qty_pembelian,
        harga_beli=harga_beli,
        stock_mvavg=stock_mvavg,
        mvavg_sebelumnya=mvavg_sebelumnya,
    )

    # Curr sebelumnya menjadi Prev.
    cur.execute(
        """
        UPDATE moving_average
        SET "Status" = 'Prev'
        WHERE "kodeBarang" = %s
          AND "Status" = 'Curr'
        """,
        (kode_barang,)
    )

    # Simpan riwayat Moving Average baru.
    cur.execute(
        """
        INSERT INTO moving_average (
            "kodeBarang",
            "Tanggal",
            "Status",
            "StockBaru",
            "HargaBeli",
            "TotalBeli",
            "StockMvAvg",
            "HargaStockMvAvg",
            "MvAvg",
            "Satuan"
        )
        VALUES (%s, %s, 'Curr', %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            kode_barang,
            tanggal,
            hasil["StockBaru"],
            hasil["HargaBeli"],
            hasil["TotalBeli"],
            hasil["StockMvAvg"],
            hasil["HargaStockMvAvg"],
            hasil["MvAvg"],
            satuan,
        )
    )

    # Perbarui Master Harga.
    cur.execute(
        """
        INSERT INTO master_harga (
            "kodeBarang",
            "HargaMvAvg",
            "Satuan",
            "TanggalUpdate"
        )
        VALUES (%s, %s, %s, NOW())
        ON CONFLICT ("kodeBarang")
        DO UPDATE SET
            "HargaMvAvg" = EXCLUDED."HargaMvAvg",
            "Satuan" = EXCLUDED."Satuan",
            "TanggalUpdate" = NOW()
        """,
        (
            kode_barang,
            hasil["MvAvg"],
            satuan,
        )
    )

    return hasil


def riwayat(kode_barang=None):
    from config.database import get_connection

    conn = get_connection()

    try:
        with conn.cursor() as cur:
            if kode_barang:
                cur.execute(
                    """
                    SELECT
                        "Tanggal",
                        "kodeBarang",
                        "StockBaru",
                        "HargaBeli",
                        "TotalBeli",
                        "StockMvAvg",
                        "HargaStockMvAvg",
                        "MvAvg",
                        "Status",
                        "Satuan"
                    FROM moving_average
                    WHERE "kodeBarang" = %s
                    ORDER BY "Tanggal", id
                    """,
                    (kode_barang,)
                )
            else:
                cur.execute(
                    """
                    SELECT
                        "Tanggal",
                        "kodeBarang",
                        "StockBaru",
                        "HargaBeli",
                        "TotalBeli",
                        "StockMvAvg",
                        "HargaStockMvAvg",
                        "MvAvg",
                        "Status",
                        "Satuan"
                    FROM moving_average
                    ORDER BY "Tanggal" DESC, id DESC
                    """
                )

            return cur.fetchall()

    finally:
        conn.close()