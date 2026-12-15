
CREATE TABLE IF NOT EXISTS stock_wh (
    "kodeBarang" VARCHAR(20) NOT NULL,
    "Tanggal" TIMESTAMP NOT NULL DEFAULT NOW(),
    "stockSebelum" INT NOT NULL DEFAULT 0,
    "stockPembelian" INT NOT NULL DEFAULT 0,
    "stockPenjualan" INT NOT NULL DEFAULT 0,
    "stockAkhir" INT NOT NULL DEFAULT 0,

    CONSTRAINT pk_stock_wh
        PRIMARY KEY ("kodeBarang", "Tanggal"),

    CONSTRAINT fk_stock_wh_kode_barang
        FOREIGN KEY ("kodeBarang")
        REFERENCES master_barang ("kodeBarang")
);
