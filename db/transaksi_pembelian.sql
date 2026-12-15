CREATE TABLE transaksi_pembelian(
	"kodeBarang" VARCHAR(20),
	"Tanggal" TIMESTAMP,
	"merekBarang" VARCHAR(100),
	"Pembuat" VARCHAR(100),
	"Ukuran" VARCHAR(25),
	"Qty" INT,
	"Harga" INT,
	"namaPenjual" VARCHAR(50),
	"stUpdStk" CHAR(1),
	"stTransaksi" CHAR(2),
	"Keterangan" VARCHAR(250),

	CONSTRAINT fk_kode_barang
		FOREIGN KEY ("kodeBarang")
		REFERENCES master_barang ("kodeBarang")
);