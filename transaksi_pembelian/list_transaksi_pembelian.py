import math
import tkinter as tk
from tkinter import ttk, messagebox
import transaksi_pembelian as tp
from form_transaksi_pembelian import FormTransaksiPembelian

# Agar tampilan tajam di layar Windows dengan scaling (125%, 150%, dst.)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


class ListPembelianBarang:
    def __init__(self, root):
        self.root = root
        self.root.title("Transaksi Pembelian Barang")
        self.root.configure(bg="#F3F5F9")

        self.batas_row = 10
        self.halaman = 1
        self.total_halaman = 1

        self.atur_ukuran_jendela()
        self.setup_style()
        self.create_interface()
        self.muat_data()

    def atur_ukuran_jendela(self):
        """Ukuran jendela menyesuaikan layar, di-center di tengah."""
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        w = min(1250, sw - 80)
        h = min(700, sh - 120)   # sisakan ruang untuk taskbar & title bar
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(1000, w), min(500, h))

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        # STYLE TABEL
        style.configure(
            "Treeview",
            background="#FFFFFF",
            foreground="#263445",
            rowheight=32,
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
            text="TRANSAKSI PEMBELIAN",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # KONTEN UTAMA
        content = tk.Frame(self.root, bg="#F3F5F9")
        content.pack(fill="both", expand=True, padx=30, pady=(15, 15))

        # JUDUL HALAMAN
        title_frame = tk.Frame(content, bg="#F3F5F9")
        title_frame.pack(fill="x", pady=(0, 10))

        tk.Label(
            title_frame,
            text="Pembelian Barang",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 18, "bold")
        ).pack(anchor="w")

        tk.Label(
            title_frame,
            text="Daftar seluruh transaksi pembelian barang",
            bg="#F3F5F9",
            fg="#718096",
            font=("Segoe UI", 10)
        ).pack(anchor="w", pady=(2, 0))

        # FOOTER  (di-pack SEBELUM panel tabel supaya selalu dapat ruang)
        footer = tk.Frame(content, bg="#F3F5F9", height=50)
        footer.pack(fill="x", side="bottom", pady=(12, 0))
        footer.pack_propagate(False)

        # TOMBOL KELUAR
        tk.Button(
            footer,
            text="Keluar",
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#475569",
            activebackground="#E8EDF3",
            relief="flat",
            cursor="hand2",
            width=12,
            pady=8,
            command=self.root.destroy
        ).pack(side="left", pady=5)

        # NAVIGASI HALAMAN
        navigation = tk.Frame(footer, bg="#F3F5F9")
        navigation.pack(side="left", padx=30)

        tk.Button(
            navigation,
            text="‹",
            font=("Segoe UI", 12),
            bg="#FFFFFF",
            fg="#34445A",
            relief="flat",
            width=4,
            cursor="hand2",
            command=self.previous_page
        ).pack(side="left", padx=3)

        self.label_page = tk.Label(
            navigation,
            text="Halaman 1",
            bg="#F3F5F9",
            fg="#475569",
            font=("Segoe UI", 10)
        )
        self.label_page.pack(side="left", padx=10)

        tk.Button(
            navigation,
            text="›",
            font=("Segoe UI", 12),
            bg="#FFFFFF",
            fg="#34445A",
            relief="flat",
            width=4,
            cursor="hand2",
            command=self.next_page
        ).pack(side="left", padx=3)

        # TOMBOL TAMBAH  (command ada DI DALAM kurung tk.Button)
        tk.Button(
            footer,
            text="+  Tambah Pembelian",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            padx=18,
            pady=8,
            command=self.form_transaksi_pembelian
        ).pack(side="right", pady=5)

        # PANEL TABEL (di-pack setelah footer, mengisi sisa ruang)
        table_card = tk.Frame(
            content,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightthickness=1
        )
        table_card.pack(fill="both", expand=True)

        # HEADER PANEL
        table_header = tk.Frame(table_card, bg="#FFFFFF")
        table_header.pack(fill="x", padx=20, pady=10)

        tk.Label(
            table_header,
            text="Data Pembelian",
            bg="#FFFFFF",
            fg="#263445",
            font=("Segoe UI", 12, "bold")
        ).pack(side="left")

        tk.Label(
            table_header,
            text=f"Maksimal {self.batas_row} baris tampilan",
            bg="#FFFFFF",
            fg="#718096",
            font=("Segoe UI", 9)
        ).pack(side="right")

        # GARIS PEMISAH
        tk.Frame(table_card, bg="#E8EDF3", height=1).pack(fill="x")

        # AREA TABEL
        table_frame = tk.Frame(table_card, bg="#FFFFFF")
        table_frame.pack(fill="both", expand=True, padx=15, pady=12)

        columns = (
            "kodeBarang",
            "Merek",
            "Pembuat",
            "Ukuran",
            "Qty",
            "Harga",
            "Tanggal",
            "NamaPenjual",
            "stUpdStk",
            "stTransaksi",
            "Keterangan"
        )

        headings = {
            "kodeBarang": "Kode Barang",
            "Merek": "Merek",
            "Pembuat": "Pembuat",
            "Ukuran": "Ukuran",
            "Qty": "Qty",
            "Harga": "Harga",
            "Tanggal": "Tanggal",
            "NamaPenjual": "Nama Penjual",
            "stUpdStk": "Stat Update Stok",
            "stTransaksi": "Stat Transaksi",
            "Keterangan": "Keterangan"
        }

        widths = {
            "kodeBarang": 100,
            "Merek": 100,
            "Pembuat": 110,
            "Ukuran": 75,
            "Qty": 65,
            "Harga": 100,
            "Tanggal": 100,
            "NamaPenjual": 120,
            "stUpdStk": 110,
            "stTransaksi": 100,
            "Keterangan": 120
        }

        # tinggi sebenarnya mengikuti ruang yang tersedia
        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=5
        )

        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(
                col,
                width=widths[col],
                minwidth=70,
                anchor="center"
            )

        # TABEL TANPA SCROLLBAR
        self.table.pack(fill="both", expand=True)

    # ------------------------------------------------------------
    # METHOD-METHOD LAIN (di luar setup_style & create_interface)
    # ------------------------------------------------------------
    def muat_data(self):
        """Ambil 1 halaman data dari PostgreSQL dan tampilkan di tabel."""
        try:
            total = tp.hitung_total()
            self.total_halaman = max(1, math.ceil(total / self.batas_row))
            self.halaman = min(self.halaman, self.total_halaman)
            rows = tp.ambil_halaman(self.halaman, self.batas_row)
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Data transaksi_pembelian tidak bisa diambil dari PostgreSQL.\n"
                "Periksa config/database.py, pastikan PostgreSQL berjalan, dan "
                "tabel sudah dibuat dari db/master_barang.sql lalu "
                "db/transaksi_pembelian.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert("", "end", values=row)

        self.label_page.config(text=f"Halaman {self.halaman}")

    def form_transaksi_pembelian(self):
        FormTransaksiPembelian(self.root, on_simpan=self.setelah_simpan)

    def setelah_simpan(self):
        # data baru tampil di halaman pertama (terbaru di atas)
        self.halaman = 1
        self.muat_data()

    def previous_page(self):
        if self.halaman > 1:
            self.halaman -= 1
            self.muat_data()

    def next_page(self):
        if self.halaman < self.total_halaman:
            self.halaman += 1
            self.muat_data()


if __name__ == "__main__":
    root = tk.Tk()
    app = ListPembelianBarang(root)
    root.mainloop()