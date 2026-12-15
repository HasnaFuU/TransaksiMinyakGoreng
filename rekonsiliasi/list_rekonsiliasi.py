import tkinter as tk
from tkinter import ttk, messagebox
import rekonsiliasi as rk

# Agar tampilan tajam di layar Windows dengan scaling (125%, 150%, dst.)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


class RekonsiliasiPage:
    def __init__(self, root):
        self.root = root
        self.root.title("Rekonsiliasi")
        self.root.configure(bg="#F3F5F9")
        self.root.resizable(True, True)

        self.atur_ukuran_jendela()
        self.setup_style()
        self.create_interface()
        self.muat_data()

    def atur_ukuran_jendela(self):
        """Ukuran jendela menyesuaikan layar, di-center di tengah."""
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        w = min(1000, sw - 80)
        h = min(640, sh - 120)
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(800, w), min(480, h))

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Treeview",
            background="#FFFFFF",
            foreground="#263445",
            rowheight=30,
            fieldbackground="#FFFFFF",
            font=("Segoe UI", 10),
            borderwidth=0
        )

        style.configure(
            "Treeview.Heading",
            background="#EAF0F7",
            foreground="#34445A",
            font=("Segoe UI", 10, "bold"),
            relief="flat",
            padding=8
        )

        style.map(
            "Treeview",
            background=[("selected", "#DCEBFF")],
            foreground=[("selected", "#173D70")]
        )

        style.map(
            "Treeview.Heading",
            background=[("active", "#DCE5F0")]
        )

    # ----------------------------------------------------------------
    # Pembantu
    # ----------------------------------------------------------------
    def buat_kartu(self, judul):
        """Kartu putih dengan judul; mengembalikan (frame isi, label info kanan)."""
        kartu = tk.Frame(
            self.root,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightcolor="#E2E8F0",
            highlightthickness=1
        )
        kartu.pack(fill="both", expand=True, padx=30, pady=(0, 10))

        judul_frame = tk.Frame(kartu, bg="#FFFFFF")
        judul_frame.pack(fill="x", padx=18, pady=(8, 6))

        tk.Label(
            judul_frame,
            text=judul,
            bg="#FFFFFF",
            fg="#263445",
            font=("Segoe UI", 11, "bold")
        ).pack(side="left")

        info = tk.Label(
            judul_frame,
            text="",
            bg="#FFFFFF",
            fg="#718096",
            font=("Segoe UI", 9)
        )
        info.pack(side="right")

        tk.Frame(kartu, bg="#E8EDF3", height=1).pack(fill="x")

        isi = tk.Frame(kartu, bg="#FFFFFF")
        isi.pack(fill="both", expand=True, padx=12, pady=10)
        return isi, info

    def buat_tabel(self, parent, kolom, judul, lebar):
        tabel = ttk.Treeview(parent, columns=kolom, show="headings", height=4)
        for k in kolom:
            tabel.heading(k, text=judul[k])
            tabel.column(k, width=lebar[k], minwidth=60, anchor="center")

        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=tabel.yview)
        tabel.configure(yscrollcommand=scrollbar.set)
        tabel.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        return tabel

    def create_interface(self):

        # HEADER
        header = tk.Frame(self.root, bg="#172B4D", height=46)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="PUTU MAHMUD",
            bg="#172B4D",
            fg="white",
            font=("Segoe UI", 14, "bold")
        ).pack(side="left", padx=30, pady=8)

        tk.Label(
            header,
            text="REKONSILIASI",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="REKONSILIASI",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(14, 2))

        tk.Label(
            self.root,
            text="Berjalan otomatis setiap hari jam 04:00. "
                 "Tombol di bawah untuk menjalankannya sekarang.",
            bg="#F3F5F9",
            fg="#718096",
            font=("Segoe UI", 9)
        ).pack(pady=(0, 8))

        # TOMBOL (di-pack DULU dengan side="bottom" supaya selalu muncul)
        button_frame = tk.Frame(self.root, bg="#F3F5F9")
        button_frame.pack(side="bottom", pady=(4, 15))

        self.btn_keluar = tk.Button(
            button_frame,
            text="Keluar",
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#475569",
            activebackground="#E8EDF3",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.root.destroy
        )
        self.btn_keluar.pack(side="left", padx=10)

        self.btn_segarkan = tk.Button(
            button_frame,
            text="Segarkan",
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#475569",
            activebackground="#E8EDF3",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.muat_data
        )
        self.btn_segarkan.pack(side="left", padx=10)

        self.btn_proses = tk.Button(
            button_frame,
            text="Proses Rekonsiliasi",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=20,
            pady=8,
            command=self.proses
        )
        self.btn_proses.pack(side="left", padx=10)

        # ----- MENUNGGU REKONSILIASI -----
        isi1, self.info_menunggu = self.buat_kartu("Menunggu Rekonsiliasi")
        self.tabel_menunggu = self.buat_tabel(
            isi1,
            ("kodeBarang", "jumlahTransaksi", "totalQty"),
            {"kodeBarang": "Kode Barang",
             "jumlahTransaksi": "Jumlah Transaksi",
             "totalQty": "Total Qty Masuk"},
            {"kodeBarang": 200, "jumlahTransaksi": 200, "totalQty": 200}
        )

        # ----- RIWAYAT -----
        isi2, self.info_riwayat = self.buat_kartu("Riwayat Rekonsiliasi")
        self.tabel_riwayat = self.buat_tabel(
            isi2,
            ("waktu", "pemicu", "transaksi", "barang", "status", "keterangan"),
            {"waktu": "Waktu", "pemicu": "Pemicu", "transaksi": "Transaksi",
             "barang": "Barang", "status": "Status", "keterangan": "Keterangan"},
            {"waktu": 150, "pemicu": 80, "transaksi": 90, "barang": 80,
             "status": 80, "keterangan": 300}
        )

    # ----------------------------------------------------------------
    # Data
    # ----------------------------------------------------------------
    def muat_data(self):
        """Isi daftar yang menunggu dan riwayat dari PostgreSQL."""
        try:
            hasil = rk.pratinjau()
            riwayat = rk.riwayat(20)
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Data rekonsiliasi tidak bisa diambil dari PostgreSQL.\n"
                "Periksa config/database.py, pastikan PostgreSQL berjalan, dan "
                "tabel rekonsiliasi_log sudah dibuat dari db/rekonsiliasi.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.hasil_pratinjau = hasil

        self.tabel_menunggu.delete(*self.tabel_menunggu.get_children())
        for baris in hasil["rincian"]:
            self.tabel_menunggu.insert("", "end", values=baris)

        self.info_menunggu.config(text=f"{hasil['transaksi']} transaksi menunggu")

        self.tabel_riwayat.delete(*self.tabel_riwayat.get_children())
        for baris in riwayat:
            self.tabel_riwayat.insert("", "end", values=baris)
        self.info_riwayat.config(text=f"{len(riwayat)} proses terakhir")

    # ----------------------------------------------------------------
    # Proses
    # ----------------------------------------------------------------
    def proses(self):
        try:
            hasil = rk.pratinjau()
        except Exception as e:
            messagebox.showerror("Gagal", str(e), parent=self.root)
            return

        if hasil["transaksi"] == 0:
            messagebox.showinfo(
                "Rekonsiliasi",
                "Tidak ada transaksi yang menunggu rekonsiliasi.",
                parent=self.root
            )
            return

        jawab = messagebox.askyesno(
            "Proses Rekonsiliasi",
            f"{hasil['transaksi']} transaksi dari {len(hasil['rincian'])} barang "
            "akan ditambahkan ke stok, dan statusnya berubah dari 0 menjadi 1.\n\n"
            "Lanjutkan?",
            parent=self.root
        )
        if not jawab:
            return

        try:
            selesai = rk.jalankan(pemicu="manual")
        except Exception as e:
            messagebox.showerror(
                "Rekonsiliasi Gagal",
                "Proses dibatalkan dan tidak ada data yang berubah.\n\n"
                f"{e}",
                parent=self.root
            )
            self.muat_data()
            return

        messagebox.showinfo(
            "Berhasil",
            f"Rekonsiliasi selesai: {selesai['transaksi']} transaksi, "
            f"{selesai['barang']} barang diperbarui di Stock Warehouse.",
            parent=self.root
        )
        self.muat_data()


if __name__ == "__main__":
    root = tk.Tk()
    app = RekonsiliasiPage(root)
    root.mainloop()