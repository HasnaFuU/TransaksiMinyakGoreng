import tkinter as tk
from tkinter import ttk, messagebox
import master_barang as db
from form_master_barang import MasterBarangForm

# Agar tampilan tajam di layar Windows dengan scaling (125%, 150%, dst.)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


class MasterBarangList:
    def __init__(self, root):
        self.root = root
        self.root.title("List Master Barang")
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

        w = min(1100, sw - 80)
        h = min(560, sh - 120)
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(900, w), min(420, h))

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
            text="MASTER BARANG",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="MASTER BARANG",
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

        # TABEL MASTER BARANG (kartu putih, mengisi sisa ruang)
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
            "merekBarang",
            "Pembuat",
            "Ukuran",
            "qtyPerBox",
            "Satuan",
            "Keterangan",
            "Edit"
        )

        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings"
        )

        headings = {
            "kodeBarang": "Kode Barang",
            "merekBarang": "Merek Barang",
            "Pembuat": "Pembuat",
            "Ukuran": "Ukuran",
            "qtyPerBox": "Qty Per Box",
            "Satuan": "Satuan",
            "Keterangan": "Keterangan",
            "Edit": "Edit"
        }

        widths = {
            "kodeBarang": 110,
            "merekBarang": 120,
            "Pembuat": 120,
            "Ukuran": 80,
            "qtyPerBox": 90,
            "Satuan": 90,
            "Keterangan": 220,
            "Edit": 60
        }

        for column in columns:
            self.table.heading(column, text=headings[column])
            self.table.column(
                column,
                width=widths[column],
                minwidth=50,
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
        MasterBarangForm(self.root, on_simpan=self.muat_data)

    def muat_data(self):
        """Ambil data dari PostgreSQL dan tampilkan di tabel."""
        try:
            rows = db.ambil_semua()
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Data master_barang tidak bisa diambil dari PostgreSQL.\n"
                "Periksa database.py (nama database, user, password), "
                "pastikan PostgreSQL berjalan, dan tabel master_barang "
                "sudah dibuat dari db/master_barang.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert("", "end", values=row + ("",))  # kolom Edit kosong


# MENJALANKAN HALAMAN LIST
if __name__ == "__main__":
    root = tk.Tk()
    app = MasterBarangList(root)
    root.mainloop()