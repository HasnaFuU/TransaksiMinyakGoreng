CREATE TABLE master_barang (
    kodeBarang VARCHAR(20) PRIMARY KEY,
    merekBarang VARCHAR(100),
    pembuat VARCHAR(100),
    ukuran VARCHAR(25),
    qtyPerBox SMALLINT,
    satuan VARCHAR(25),
    keterangan VARCHAR(250)
);