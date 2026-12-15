CREATE TABLE IF NOT EXISTS riwayat_aktivitas (
	id SERIAL PRIMARY KEY,
	waktu TIMESTAMP NOT NULL DEFAULT NOW(),
	modul VARCHAR(30) NOT NULL,        -- master_barang, transaksi_pembelian, stock_wh, rekonsiliasi
	aksi VARCHAR(20) NOT NULL,         -- tambah, ubah, hapus, proses, gagal
	kunci VARCHAR(60),                 -- penanda data, misal "#12 MG-001"
	status VARCHAR(20),                -- valid, changed, deleted, ok, gagal
	keterangan VARCHAR(250),
	sebelum JSONB,                     -- isi data sebelum perubahan/penghapusan
	sesudah JSONB,                     -- isi data sesudah perubahan
	pengguna VARCHAR(50)               -- nama pengguna Windows yang menjalankan
);

CREATE INDEX IF NOT EXISTS ix_riwayat_aktivitas_waktu
	ON riwayat_aktivitas (waktu DESC);
CREATE INDEX IF NOT EXISTS ix_riwayat_aktivitas_modul_kunci
	ON riwayat_aktivitas (modul, kunci);

ALTER TABLE transaksi_pembelian
	ADD COLUMN IF NOT EXISTS id SERIAL PRIMARY KEY;

UPDATE transaksi_pembelian SET "stTransaksi" = '1' WHERE "stTransaksi" = 'AK';
UPDATE transaksi_pembelian SET "stTransaksi" = '3', "stUpdStk" = '2' WHERE "stTransaksi" = 'BT';

ALTER TABLE transaksi_pembelian ALTER COLUMN "stTransaksi" SET DEFAULT '1';
ALTER TABLE transaksi_pembelian ALTER COLUMN "stUpdStk" SET DEFAULT '0';
