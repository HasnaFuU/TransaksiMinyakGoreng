CREATE TABLE rekonsiliasi_log (
	id SERIAL PRIMARY KEY,
	"Waktu" TIMESTAMP NOT NULL DEFAULT NOW(),
	"BatasWaktu" TIMESTAMP,
	"Pemicu" VARCHAR(10) NOT NULL,          -- 'manual' atau 'jadwal'
	"JumlahTransaksi" INT NOT NULL DEFAULT 0,
	"JumlahBarang" INT NOT NULL DEFAULT 0,
	"Status" VARCHAR(10) NOT NULL,          -- 'OK' atau 'GAGAL'
	"Keterangan" VARCHAR(250)
);

ALTER TABLE transaksi_pembelian
	ALTER COLUMN "stUpdStk" SET DEFAULT '0';