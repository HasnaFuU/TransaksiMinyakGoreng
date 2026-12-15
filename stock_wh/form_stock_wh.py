import tkinter as tk
from tkinter import ttk, messagebox
import stock_wh as sw


class StockWHForm:
    """Form input stock warehouse (dibuka sebagai jendela baru dari halaman list).

    parent   : jendela utama (self.root dari halaman list)
    on_simpan: fungsi tanpa argumen, dipanggil setelah data tersimpan
               (dipakai halaman list untuk memuat ulang tabel)
    """

    # (label tampilan, kunci data)
    FIELDS = [
        ("Kode Barang", "kodeBarang"),
        ("Stock Sebelum", "stockSebelum"),
        ("Stock Pembelian", "stockPembelian"),
        ("Stock Penjualan", "stockPenjualan"),
        ("Stock Akhir", "stockAkhir"),
    ]

    INT_MAKS = 2147483647   # batas tipe INT di PostgreSQL

    def __init__(self, parent, on_simpan=None):
        self.parent = parent
        self.on_simpan = on_simpan

        self.root = tk.Toplevel(parent)
        self.root.title("Form Input Stock Warehouse")
        self.root.configure(bg="#F3F5F9")
        self.root.resizable(False, False)
        self.root.transient(parent)
        self.root.grab_set()   # halaman list terkunci selama form terbuka

        self.fields = {}

        self.atur_ukuran_jendela()
        self.setup_style()
        self.create_form()
        self.muat_kode_master()
        self.isi_default()

        self.fields["kodeBarang"].focus_set()
        self.root.bind("<Escape>", lambda e: self.root.destroy())

    def atur_ukuran_jendela(self):
        sw_ = self.root.winfo_screenwidth()
        sh_ = self.root.winfo_screenheight()

        w = min(520, sw_ - 60)
        h = min(500, sh_ - 120)
        x = (sw_ - w) // 2
        y = max((sh_ - h) // 2 - 20, 0)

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
        # Stock Akhir (otomatis, tidak bisa diketik) berlatar abu muda
        style.map(
            "Modern.TEntry",
            fieldbackground=[("readonly", "#EEF2F7")]
        )

        style.configure(
            "Modern.TCombobox",
            padding=6,
            fieldbackground="#FFFFFF",
            foreground="#263445",
            bordercolor="#D9E1EC"
        )
        style.map(
            "Modern.TCombobox",
            fieldbackground=[("readonly", "#FFFFFF")],
            selectbackground=[("readonly", "#FFFFFF")],
            selectforeground=[("readonly", "#263445")]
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
            text="STOCK WAREHOUSE",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=25)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="FORM INPUT STOCK WAREHOUSE",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 15, "bold")
        ).pack(pady=(18, 12))

        # AREA TOMBOL (di-pack DULU dengan side="bottom" supaya selalu muncul)
        button_frame = tk.Frame(self.root, bg="#F3F5F9")
        button_frame.pack(side="bottom", pady=(8, 20))

        self.btn_simpan = tk.Button(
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
        )
        self.btn_simpan.pack(side="left", padx=10)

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
        form_frame.pack(fill="x", padx=25, pady=(18, 8))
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

            if key == "kodeBarang":
                widget = ttk.Combobox(
                    form_frame,
                    state="readonly",
                    style="Modern.TCombobox",
                    font=("Segoe UI", 10),
                    width=30
                )
                widget.bind("<<ComboboxSelected>>", self.kode_dipilih)
            else:
                widget = ttk.Entry(
                    form_frame,
                    style="Modern.TEntry",
                    font=("Segoe UI", 10),
                    width=32
                )
                if key == "stockAkhir":
                    widget.configure(state="readonly")
                else:
                    widget.bind("<KeyRelease>", self.hitung_akhir)

            widget.grid(row=row, column=1, pady=7, sticky="ew")
            self.fields[key] = widget

        # Catatan kecil di dalam kartu
        tk.Label(
            card,
            text="Stock Akhir dihitung otomatis: Sebelum + Pembelian - Penjualan.\n"
                 "Tanggal dicatat otomatis oleh sistem.",
            bg="#FFFFFF",
            fg="#718096",
            font=("Segoe UI", 9),
            justify="left"
        ).pack(anchor="w", padx=25, pady=(0, 14))

    # ----------------------------------------------------------------
    # Data
    # ----------------------------------------------------------------
    def muat_kode_master(self):
        """Isi pilihan Kode Barang dari tabel master_barang."""
        try:
            daftar = sw.ambil_kode_master()
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Master Barang",
                "Daftar kode barang tidak bisa diambil dari PostgreSQL.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.fields["kodeBarang"]["values"] = daftar

        if not daftar:
            messagebox.showwarning(
                "Master Barang Kosong",
                "Belum ada data di master barang. Tambahkan dulu lewat "
                "halaman Master Barang, karena kode barang harus ada di sana.",
                parent=self.root
            )

    def isi_default(self):
        for key in ("stockSebelum", "stockPembelian", "stockPenjualan"):
            self.fields[key].delete(0, "end")
            self.fields[key].insert(0, "0")
        self.hitung_akhir()

    def kode_dipilih(self, event=None):
        """Stock Sebelum diisi dari stock akhir terbaru barang itu (0 kalau baru)."""
        kode = self.fields["kodeBarang"].get()
        try:
            terakhir = sw.stok_akhir_terakhir(kode)
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Stok",
                f"Stok terakhir barang ini tidak bisa dibaca.\n\n{e}",
                parent=self.root
            )
            return

        entry = self.fields["stockSebelum"]
        entry.delete(0, "end")
        entry.insert(0, str(terakhir))
        self.hitung_akhir()

    # ----------------------------------------------------------------
    # Hitung
    # ----------------------------------------------------------------
    @staticmethod
    def ke_int(teks):
        """'' dianggap 0. Mengembalikan None kalau bukan angka bulat."""
        teks = teks.strip()
        if teks == "":
            return 0
        try:
            return int(teks)
        except ValueError:
            return None

    def hitung_akhir(self, event=None):
        """Perbarui kolom Stock Akhir = Sebelum + Pembelian - Penjualan."""
        sebelum = self.ke_int(self.fields["stockSebelum"].get())
        pembelian = self.ke_int(self.fields["stockPembelian"].get())
        penjualan = self.ke_int(self.fields["stockPenjualan"].get())

        if None in (sebelum, pembelian, penjualan):
            hasil = ""
        else:
            hasil = str(sebelum + pembelian - penjualan)

        akhir = self.fields["stockAkhir"]
        akhir.configure(state="normal")
        akhir.delete(0, "end")
        akhir.insert(0, hasil)
        akhir.configure(state="readonly")

    # ----------------------------------------------------------------
    # Simpan
    # ----------------------------------------------------------------
    def peringatan(self, pesan, key):
        messagebox.showwarning("Peringatan", pesan, parent=self.root)
        self.fields[key].focus_set()

    def save(self):
        kode = self.fields["kodeBarang"].get().strip()

        if not kode:
            self.peringatan("Pilih Kode Barang terlebih dahulu.", "kodeBarang")
            return

        label = {key: teks for teks, key in self.FIELDS}
        angka = {}
        for key in ("stockSebelum", "stockPembelian", "stockPenjualan"):
            nilai = self.ke_int(self.fields[key].get())
            if nilai is None:
                self.peringatan(f"{label[key]} harus berupa angka bulat.", key)
                return
            if not 0 <= nilai <= self.INT_MAKS:
                self.peringatan(
                    f"{label[key]} harus antara 0 sampai {self.INT_MAKS}.", key
                )
                return
            angka[key] = nilai

        akhir = (
            angka["stockSebelum"] + angka["stockPembelian"] - angka["stockPenjualan"]
        )
        if akhir < 0:
            self.peringatan(
                "Stock Akhir tidak boleh negatif: Stock Penjualan "
                f"({angka['stockPenjualan']}) lebih besar dari Stock Sebelum + "
                f"Pembelian ({angka['stockSebelum'] + angka['stockPembelian']}).",
                "stockPenjualan"
            )
            return
        if akhir > self.INT_MAKS:
            self.peringatan("Stock Akhir melebihi batas angka yang bisa disimpan.",
                            "stockPembelian")
            return

        data = {
            "kodeBarang": kode,
            "stockSebelum": angka["stockSebelum"],
            "stockPembelian": angka["stockPembelian"],
            "stockPenjualan": angka["stockPenjualan"],
            "stockAkhir": akhir,
        }

        try:
            sw.tambah(data)
        except sw.KodeBarangTidakAda:
            self.peringatan(
                f"Kode Barang '{kode}' belum ada di master barang.", "kodeBarang"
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
            "Berhasil", "Stock berhasil disimpan.", parent=self.root
        )

        if self.on_simpan:
            self.on_simpan()   # muat ulang tabel di halaman list

        self.root.destroy()