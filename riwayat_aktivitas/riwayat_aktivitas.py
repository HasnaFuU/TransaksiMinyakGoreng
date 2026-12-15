import os
import sys

def _daftarkan_folder_proyek():
    folder = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.isdir(os.path.join(folder, "config")):
            if folder not in sys.path:
                sys.path.insert(0, folder)
            return
        induk = os.path.dirname(folder)
        if induk == folder:
            return
        folder = induk


_daftarkan_folder_proyek()

from config.aktivitas import ambil_riwayat, ambil_detail, DAFTAR_MODUL  # noqa: E402,F401