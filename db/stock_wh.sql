ALTER TABLE stock_wh
    ADD COLUMN IF NOT EXISTS "stockSebelumPCS" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockSebelumDus" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockPembelianDus" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockPenjualanPCS" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockPenjualanDus" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockBukaDus" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockAkhirPCS" INT NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS "stockAkhirDus" INT NOT NULL DEFAULT 0;

-- Pindahkan data stok lama ke struktur PCS dan dus.
UPDATE stock_wh s
SET
    "stockSebelumPCS" = MOD(s."stockSebelum", GREATEST(m."qtyPerBox", 1)),
    "stockSebelumDus" = s."stockSebelum" / GREATEST(m."qtyPerBox", 1),

    "stockPembelianDus" = s."stockPembelian" / GREATEST(m."qtyPerBox", 1),

    "stockPenjualanPCS" = MOD(s."stockPenjualan", GREATEST(m."qtyPerBox", 1)),
    "stockPenjualanDus" = s."stockPenjualan" / GREATEST(m."qtyPerBox", 1),

    "stockAkhirPCS" = MOD(s."stockAkhir", GREATEST(m."qtyPerBox", 1)),
    "stockAkhirDus" = s."stockAkhir" / GREATEST(m."qtyPerBox", 1)
FROM master_barang m
WHERE s."kodeBarang" = m."kodeBarang";