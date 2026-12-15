
CREATE TABLE IF NOT EXISTS master_harga (
    "kodeBarang" VARCHAR(20) PRIMARY KEY,
    "HargaMvAvg" NUMERIC(18,2) NOT NULL DEFAULT 0,
    "Satuan" VARCHAR(20),
    "TanggalUpdate" TIMESTAMP NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_master_harga_barang
        FOREIGN KEY ("kodeBarang")
        REFERENCES master_barang ("kodeBarang")
);

-- Kolom tambahan untuk Master Harga
ALTER TABLE master_harga
ADD COLUMN IF NOT EXISTS "TanggalBerlaku" DATE DEFAULT CURRENT_DATE;

ALTER TABLE master_harga
ADD COLUMN IF NOT EXISTS "Status" VARCHAR(10) NOT NULL DEFAULT 'Active';

ALTER TABLE master_harga
ADD COLUMN IF NOT EXISTS "HargaJual" NUMERIC(18,2) NOT NULL DEFAULT 0;
