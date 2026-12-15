import tkinter as tk
from tkinter import ttk, messagebox
import master_barang as db


class MasterBarangForm:
    """Form input master barang (dibuka sebagai jendela baru dari halaman list).

    parent   : jendela utama (self.root dari halaman list)
    on_simpan: fungsi tanpa argumen, dipanggil setelah data tersimpan
               (dipakai halaman list untuk memuat ulang tabel)
    """

    # (label tampilan, kunci data)
    FIELDS = [
        ("Kode Barang", "kodeBarang"),
        ("Merek Barang", "merekBarang"),
        ("Pembuat", "Pembuat"),
        ("Ukuran", "Ukuran"),
        ("Qty Per Box", "qtyPerBox"),
        ("Satuan", "Satuan"),
        ("Keterangan", "Keterangan"),
    ]

    # Batas panjang sesuai tipe kolom di tabel master_barang (VARCHAR)
    BATAS_KARAKTER = {
        "kodeBarang": 20,
        "merekBarang": 100,
        "Pembuat": 100,
        "Ukuran": 25,
        "Satuan": 25,
        "Keterangan": 250,
    }

    # qtyPerBox bertipe SMALLINT di tabel
    QTY_MAKS = 32767

    def __init__(self, parent, on_simpan=None):
        self.parent = parent
        self.on_simpan = on_simpan

        self.root = tk.Toplevel(parent)
        self.root.title("Form Input Master Barang")
        self.root.configure(bg="#F3F5F9")
        self.root.resizable(False, False)
        self.root.transient(parent)
        self.root.grab_set()   # halaman list terkunci selama form terbuka

        self.fields = {}

        self.atur_ukuran_jendela()
        self.setup_style()
        self.create_form()

        self.fields["kodeBarang"].focus_set()
        self.root.bind("<Escape>", lambda e: self.root.destroy())

    def atur_ukuran_jendela(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        w = min(520, sw - 60)
        h = min(560, sh - 120)
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        style.configure(
            "Modern.TEntry",
            padding=7,
            fieldbackground="#FFFFFF",
            foreground="#263445",
            bordercolor="#D9E1EC",
            lightcolor="#D9E1EC",
            darkcolor="#D9E1EC"
        )

    def create_form(self):

        # HEADER (sama dengan halaman list)
        header = tk.Frame(self.root, bg="#172B4D", height=46)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="PUTU MAHMUD",
            bg="#172B4D",
            fg="white",
            font=("Segoe UI", 14, "bold")
        ).pack(side="left", padx=25, pady=8)

        tk.Label(
            header,
            text="MASTER BARANG",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=25)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="FORM INPUT MASTER BARANG",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 15, "bold")
        ).pack(pady=(18, 12))

        # AREA TOMBOL (di-pack DULU dengan side="bottom" supaya selalu muncul)
        button_frame = tk.Frame(self.root, bg="#F3F5F9")
        button_frame.pack(side="bottom", pady=(8, 20))

        tk.Button(
            button_frame,
            text="Simpan",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.save
        ).pack(side="left", padx=10)

        tk.Button(
            button_frame,
            text="Batal",
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#475569",
            activebackground="#E8EDF3",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.root.destroy
        ).pack(side="left", padx=10)

        # AREA INPUT (kartu putih)
        card = tk.Frame(
            self.root,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightcolor="#E2E8F0",
            highlightthickness=1
        )
        card.pack(padx=30, fill="x")

        form_frame = tk.Frame(card, bg="#FFFFFF")
        form_frame.pack(fill="x", padx=25, pady=18)
        form_frame.grid_columnconfigure(1, weight=1)

        for row, (label, key) in enumerate(self.FIELDS):
            tk.Label(
                form_frame,
                text=label,
                bg="#FFFFFF",
                fg="#475569",
                font=("Segoe UI", 10, "bold"),
                width=14,
                anchor="w"
            ).grid(row=row, column=0, pady=7, sticky="w")

            entry = ttk.Entry(
                form_frame,
                style="Modern.TEntry",
                font=("Segoe UI", 10),
                width=32
            )
            entry.grid(row=row, column=1, pady=7, sticky="ew")

            self.fields[key] = entry

    def peringatan(self, pesan, key):
        messagebox.showwarning("Peringatan", pesan, parent=self.root)
        self.fields[key].focus_set()

    def save(self):
        data = {
            key: entry.get().strip()
            for key, entry in self.fields.items()
        }

        # Validasi kode barang
        if not data["kodeBarang"]:
            self.peringatan("Kode Barang harus diisi.", "kodeBarang")
            return

        # Validasi panjang teks (sesuai VARCHAR di tabel)
        for label, key in self.FIELDS:
            maks = self.BATAS_KARAKTER.get(key)
            if maks and len(data[key]) > maks:
                self.peringatan(
                    f"{label} maksimal {maks} karakter "
                    f"(sekarang {len(data[key])}).",
                    key
                )
                return

        # Validasi qtyPerBox (kolom SMALLINT)
        if data["qtyPerBox"]:
            try:
                data["qtyPerBox"] = int(data["qtyPerBox"])
            except ValueError:
                self.peringatan(
                    "Qty Per Box harus berupa angka.", "qtyPerBox"
                )
                return

            if not 0 <= data["qtyPerBox"] <= self.QTY_MAKS:
                self.peringatan(
                    f"Qty Per Box harus antara 0 sampai {self.QTY_MAKS}.",
                    "qtyPerBox"
                )
                return

        # Simpan ke PostgreSQL
        try:
            db.tambah(data)
        except db.KodeBarangSudahAda:
            self.peringatan(
                f"Kode Barang '{data['kodeBarang']}' sudah ada.",
                "kodeBarang"
            )
            return
        except Exception as e:
            messagebox.showerror(
                "Gagal Menyimpan",
                f"Data tidak bisa disimpan ke database.\n\n{e}",
                parent=self.root
            )
            return

        messagebox.showinfo(
            "Berhasil",
            "Data berhasil disimpan.",
            parent=self.root
        )

        if self.on_simpan:
            self.on_simpan()   # muat ulang tabel di halaman list

        self.root.destroy()