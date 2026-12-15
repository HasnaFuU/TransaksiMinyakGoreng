
import os
import sys
import traceback
from datetime import datetime

FOLDER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, FOLDER)

import rekonsiliasi as rk  # noqa: E402

LOG_FILE = os.path.join(FOLDER, "rekonsiliasi.log")


def tulis_log(baris):
    stempel = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{stempel}] {baris}\n")


def main():
    tulis_log("Mulai rekonsiliasi (jadwal)")
    try:
        hasil = rk.jalankan(pemicu="jadwal")
    except Exception as e:
        tulis_log(f"GAGAL: {e}")
        tulis_log(traceback.format_exc().strip())
        return 1

    tulis_log(f"OK: {hasil['transaksi']} transaksi, {hasil['barang']} barang")
    for kode, sebelum, beli, akhir in hasil["rincian"]:
        tulis_log(f"    {kode}: sebelum {sebelum} + pembelian {beli} = akhir {akhir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())