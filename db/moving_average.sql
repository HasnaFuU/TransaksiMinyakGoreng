CREATE TABLE IF NOT EXISTS moving_average (
    id SERIAL PRIMARY KEY,
    "kodeBarang" VARCHAR(20) NOT NULL,
    "Tanggal" TIMESTAMP NOT NULL DEFAULT NOW(),
    "Status" VARCHAR(5) NOT NULL DEFAULT 'Curr',

    "StockBaru" NUMERIC(18,4) NOT NULL DEFAULT 0,
    "HargaBeli" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "TotalBeli" NUMERIC(18,2) NOT NULL DEFAULT 0,

    "StockMvAvg" NUMERIC(18,4) NOT NULL DEFAULT 0,
    "HargaStockMvAvg" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "MvAvg" NUMERIC(18,2) NOT NULL DEFAULT 0,

    "Satuan" VARCHAR(20),

    CONSTRAINT fk_moving_average_barang
        FOREIGN KEY ("kodeBarang")
        REFERENCES master_barang ("kodeBarang"),

    CONSTRAINT ck_moving_average_status
        CHECK ("Status" IN ('Curr', 'Prev'))
);

-- Satu data Curr untuk setiap barang
CREATE UNIQUE INDEX IF NOT EXISTS uq_moving_average_curr
ON moving_average ("kodeBarang")
WHERE "Status" = 'Curr';


-- Master Harga menyimpan harga rata-rata terbaru
CREATE TABLE IF NOT EXISTS master_harga (
    "kodeBarang" VARCHAR(20) PRIMARY KEY,
    "HargaMvAvg" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "Satuan" VARCHAR(20),
    "TanggalUpdate" TIMESTAMP NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_master_harga_barang
        FOREIGN KEY ("kodeBarang")
        REFERENCES master_barang ("kodeBarang")
);
