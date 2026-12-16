-- Header transaksi: satu baris untuk satu pelanggan
CREATE TABLE IF NOT EXISTS penjualan (
    id SERIAL PRIMARY KEY,
    "Tanggal" TIMESTAMP NOT NULL DEFAULT NOW(),
    "TotalBelanja" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "UangCash" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "Kembali" NUMERIC(18,2) NOT NULL DEFAULT 0
);

-- Detail transaksi: satu baris untuk setiap barang yang dibeli
CREATE TABLE IF NOT EXISTS detail_penjualan (
    id SERIAL PRIMARY KEY,
    "penjualan_id" INT NOT NULL,
    "kodeBarang" VARCHAR(20) NOT NULL,
    "merekBarang" VARCHAR(100),
    "pembuat" VARCHAR(100),
    "ukuran" VARCHAR(25),
    "satuan" VARCHAR(20),
    "Jumlah" NUMERIC(18,4) NOT NULL DEFAULT 0,
    "HargaSatuan" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "Total" NUMERIC(18,2) NOT NULL DEFAULT 0,

    CONSTRAINT fk_detail_penjualan_header
        FOREIGN KEY ("penjualan_id")
        REFERENCES penjualan (id)
        ON DELETE CASCADE,

    CONSTRAINT fk_detail_penjualan_barang
        FOREIGN KEY ("kodeBarang")
        REFERENCES master_barang ("kodeBarang")
);