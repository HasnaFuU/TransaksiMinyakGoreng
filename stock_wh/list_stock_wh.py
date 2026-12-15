import tkinter as tk
from tkinter import ttk, messagebox
from form_stock_wh import StockWHForm
import stock_wh as sw

# Agar tampilan tajam di layar Windows dengan scaling (125%, 150%, dst.)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


class StockWHList:
    def __init__(self, root):
        self.root = root
        self.root.title("Stock Warehouse")
        self.root.configure(bg="#F3F5F9")
        self.root.resizable(True, True)

        self.atur_ukuran_jendela()
        self.setup_style()
        self.create_interface()
        self.muat_data()

    def atur_ukuran_jendela(self):
        """Ukuran jendela menyesuaikan layar, di-center di tengah."""
        sw_ = self.root.winfo_screenwidth()
        sh_ = self.root.winfo_screenheight()

        w = min(1000, sw_ - 80)
        h = min(560, sh_ - 120)
        x = (sw_ - w) // 2
        y = max((sh_ - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(800, w), min(420, h))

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
            text="STOCK WAREHOUSE",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="STOCK WAREHOUSE",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(14, 8))

        # TOMBOL (di-pack DULU dengan side="bottom" supaya selalu muncul)
        button_frame = tk.Frame(self.root, bg="#F3F5F9")
        button_frame.pack(side="bottom", pady=(8, 15))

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

        self.btn_tambah = tk.Button(
            button_frame,
            text="Tambah",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.buka_form_tambah
        )
        self.btn_tambah.pack(side="left", padx=10)

        # TABEL STOCK (kartu putih, mengisi sisa ruang)
        table_card = tk.Frame(
            self.root,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightcolor="#E2E8F0",
            highlightthickness=1
        )
        table_card.pack(fill="both", expand=True, padx=30, pady=(0, 4))

        table_frame = tk.Frame(table_card, bg="#FFFFFF")
        table_frame.pack(fill="both", expand=True, padx=12, pady=12)

        columns = (
            "kodeBarang",
            "stockSebelum",
            "stockPembelian",
            "stockPenjualan",
            "stockAkhir"
        )

        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings"
        )

        headings = {
            "kodeBarang": "Kode Barang",
            "stockSebelum": "Stock Sebelum",
            "stockPembelian": "Stock Pembelian",
            "stockPenjualan": "Stock Penjualan",
            "stockAkhir": "Stock Akhir"
        }

        widths = {
            "kodeBarang": 160,
            "stockSebelum": 140,
            "stockPembelian": 150,
            "stockPenjualan": 150,
            "stockAkhir": 140
        }

        for column in columns:
            self.table.heading(column, text=headings[column])
            self.table.column(
                column,
                width=widths[column],
                minwidth=80,
                anchor="center"
            )

        # SCROLLBAR
        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=self.table.yview
        )

        self.table.configure(yscrollcommand=scrollbar.set)

        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def buka_form_tambah(self):
        StockWHForm(self.root, on_simpan=self.muat_data)

    def muat_data(self):
        """Ambil stok terkini tiap barang dari PostgreSQL dan tampilkan."""
        try:
            rows = sw.ambil_stok_terkini()
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Data stock_wh tidak bisa diambil dari PostgreSQL.\n"
                "Periksa config/database.py, pastikan PostgreSQL berjalan, dan "
                "tabel sudah dibuat dari db/master_barang.sql lalu "
                "db/stock_wh.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert("", "end", values=row)


# MENJALANKAN HALAMAN LIST
if __name__ == "__main__":
    root = tk.Tk()
    app = StockWHList(root)
    root.mainloop()