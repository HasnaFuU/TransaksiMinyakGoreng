import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime

import transaksi_pembelian as tp


def parse_tanggal(teks):
    """Terima 2026-12-07, 2026-12-07 14:30, 07-12-2026, atau 07/12/2026."""
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(teks, fmt)
        except ValueError:
            pass
    return None


class FormTransaksiPembelian:
    """Form transaksi pembelian (dibuka sebagai jendela baru dari halaman list).

    Letak: judul -> Input Data -> Filter -> Daftar Transaksi -> tombol aksi.
    Warna, font, dan nama field mengikuti halaman list.

    parent   : jendela utama (self.root dari halaman list)
    on_simpan: fungsi tanpa argumen, dipanggil setelah data tersimpan
               (dipakai halaman list untuk memuat ulang tabel)
    """

    # (label, key, tipe, pilihan combobox)
    FIELDS = [
        ("Tanggal", "tanggal", "entry", None),
        ("Kode Barang", "kodeBarang", "entry", None),
        ("Merek", "merek", "entry", None),
        ("Pembuat", "pembuat", "entry", None),
        ("Ukuran", "ukuran", "entry", None),
        ("Qty", "qty", "entry", None),
        ("Harga", "harga", "entry", None),
        ("Nama Penjual", "namaPenjual", "entry", None),
        ("Stat Update Stok", "stUpdStk", "status", None),
        ("Stat Transaksi", "stTransaksi", "status", None),
        ("Keterangan", "keterangan", "entry", None),
    ]

    # Batas panjang sesuai tipe kolom di tabel transaksi_pembelian
    BATAS_KARAKTER = {
        "merek": 100,
        "pembuat": 100,
        "ukuran": 25,
        "namaPenjual": 50,
        "keterangan": 250,
    }
    INT_MAKS = 2147483647     # batas tipe INT di PostgreSQL
    BATAS_DAFTAR = 20         # jumlah transaksi yang dimuat di "Daftar Transaksi"
    BATAS_CARI = 50           # jumlah maksimal hasil pencarian

    JUDUL_TAMBAH = "Form Transaksi Pembelian Barang"

    def __init__(self, parent, on_simpan=None):
        self.parent = parent
        self.on_simpan = on_simpan
        self.master_barang = {}   # kode -> (merek, pembuat, ukuran)
        self.edit_id = None       # id transaksi yang sedang diedit (None = mode tambah)

        self.root = tk.Toplevel(parent)
        self.root.title("Transaksi Pembelian Barang")
        self.root.configure(bg="#F3F5F9")
        self.root.transient(parent)
        self.root.grab_set()   # halaman list terkunci selama form terbuka

        self.setup_style()
        self.create_interface()
        self.atur_ukuran_jendela()   # setelah isi dibuat, supaya tinggi mengikuti isi

        self.muat_master()
        self.isi_default()
        self.tampilkan_terbaru()

        self.root.bind("<Escape>", lambda e: self.root.destroy())

    def atur_ukuran_jendela(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()

        # Tinggi mengikuti isi form (supaya "Daftar Transaksi" tampil 3 baris),
        # dibatasi tinggi layar.
        self.root.update_idletasks()
        butuh = self.root.winfo_reqheight()

        w = min(1150, sw - 60)
        h = min(max(680, butuh), sh - 120)
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(900, w), min(520, h))

    def setup_style(self):
        style = ttk.Style()
        style.theme_use("clam")

        # TABEL (sama dengan halaman list)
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

        # INPUT
        style.configure(
            "Modern.TEntry",
            padding=6,
            fieldbackground="#FFFFFF",
            foreground="#263445",
            bordercolor="#D9E1EC",
            lightcolor="#D9E1EC",
            darkcolor="#D9E1EC"
        )
        style.map(
            "Modern.TEntry",
            fieldbackground=[("readonly", "#EEF2F7")]
        )
        style.configure(
            "Modern.TCombobox",
            padding=5,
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

    # ----------------------------------------------------------------
    # Pembantu: kartu putih dengan judul (pengganti LabelFrame, tema list)
    # ----------------------------------------------------------------
    def buat_kartu(self, parent, judul, expand=False):
        kartu = tk.Frame(
            parent,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightcolor="#E2E8F0",
            highlightthickness=1
        )
        if expand:
            kartu.pack(fill="both", expand=True, pady=(0, 10))
        else:
            kartu.pack(fill="x", pady=(0, 10))

        tk.Label(
            kartu,
            text=judul,
            bg="#FFFFFF",
            fg="#263445",
            font=("Segoe UI", 11, "bold")
        ).pack(anchor="w", padx=18, pady=(10, 8))

        tk.Frame(kartu, bg="#E8EDF3", height=1).pack(fill="x")

        isi = tk.Frame(kartu, bg="#FFFFFF")
        isi.pack(fill="both", expand=True, padx=18, pady=10)
        return isi

    def tombol_putih(self, parent, teks, command, width=12):
        return tk.Button(
            parent,
            text=teks,
            font=("Segoe UI", 10),
            bg="#FFFFFF",
            fg="#475569",
            activebackground="#E8EDF3",
            relief="flat",
            cursor="hand2",
            width=width,
            pady=8,
            command=command
        )

    def tombol_biru(self, parent, teks, command, width=12):
        return tk.Button(
            parent,
            text=teks,
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=width,
            pady=8,
            command=command
        )

    def create_interface(self):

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
        ).pack(side="left", padx=30, pady=8)

        tk.Label(
            header,
            text="TRANSAKSI PEMBELIAN",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # KONTEN
        content = tk.Frame(self.root, bg="#F3F5F9")
        content.pack(fill="both", expand=True, padx=30, pady=(12, 10))

        # JUDUL
        self.judul = tk.Label(
            content,
            text=self.JUDUL_TAMBAH,
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 18, "bold")
        )
        self.judul.pack(anchor="w", pady=(0, 8))

        # TOMBOL AKSI (di-pack DULU dengan side="bottom" supaya selalu muncul)
        action_frame = tk.Frame(content, bg="#F3F5F9")
        action_frame.pack(side="bottom", pady=(4, 0))

        self.btn_simpan = self.tombol_biru(action_frame, "Simpan", self.save_data)
        self.btn_simpan.pack(side="left", padx=7)
        self.tombol_putih(action_frame, "Edit", self.edit_data).pack(side="left", padx=7)
        self.tombol_putih(action_frame, "Delete", self.delete_data).pack(side="left", padx=7)
        self.btn_batal = self.tombol_putih(action_frame, "Batal", self.batal_atau_tutup)
        self.btn_batal.pack(side="left", padx=7)

        # ----- INPUT DATA PEMBELIAN (3 field per baris, label di kiri) -----
        input_area = self.buat_kartu(content, "Input Data Pembelian")

        self.entries = {}

        for index, (label, key, tipe, pilihan) in enumerate(self.FIELDS):
            row = index // 3
            col = (index % 3) * 2

            tk.Label(
                input_area,
                text=label,
                bg="#FFFFFF",
                fg="#475569",
                font=("Segoe UI", 10, "bold")
            ).grid(row=row, column=col, padx=(8, 6), pady=6, sticky="w")

            if tipe == "status":
                # Status otomatis (tidak dipilih manual):
                #   Stat Update Stok = "Belum"  -> berubah saat rekonsiliasi
                #   Stat Transaksi   = "Valid"  -> berubah saat transaksi diubah / dihapus
                widget = ttk.Entry(
                    input_area,
                    style="Modern.TEntry",
                    font=("Segoe UI", 10),
                    width=20
                )
                widget.insert(0, {"stUpdStk": "Belum", "stTransaksi": "Valid"}[key])
                widget.configure(state="readonly")
            elif tipe == "combo":
                widget = ttk.Combobox(
                    input_area,
                    values=pilihan,
                    state="readonly",
                    style="Modern.TCombobox",
                    font=("Segoe UI", 10),
                    width=18
                )
            else:
                widget = ttk.Entry(
                    input_area,
                    style="Modern.TEntry",
                    font=("Segoe UI", 10),
                    width=20
                )

            widget.grid(row=row, column=col + 1, padx=(0, 12), pady=6, sticky="ew")
            self.entries[key] = widget

        # Setelah Kode Barang diisi, Merek / Pembuat / Ukuran terisi otomatis
        self.entries["kodeBarang"].bind("<FocusOut>", self.isi_otomatis)

        # kolom entry ikut melebar
        for c in (1, 3, 5):
            input_area.grid_columnconfigure(c, weight=1)

        # ----- FILTER DATA UNTUK EDIT / DELETE -----
        filter_area = self.buat_kartu(content, "Filter Data untuk Edit / Delete")

        tk.Label(
            filter_area,
            text="Kode Barang",
            bg="#FFFFFF",
            fg="#475569",
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=0, padx=(8, 6), pady=4, sticky="w")

        self.filter_kode = ttk.Entry(
            filter_area, style="Modern.TEntry", font=("Segoe UI", 10), width=22
        )
        self.filter_kode.grid(row=0, column=1, padx=(0, 20), pady=4)

        tk.Label(
            filter_area,
            text="Tanggal",
            bg="#FFFFFF",
            fg="#475569",
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=2, padx=(8, 6), pady=4, sticky="w")

        self.filter_tanggal = ttk.Entry(
            filter_area, style="Modern.TEntry", font=("Segoe UI", 10), width=22
        )
        self.filter_tanggal.grid(row=0, column=3, padx=(0, 20), pady=4)

        self.btn_cari = self.tombol_biru(filter_area, "Cari", self.search_data)
        self.btn_cari.grid(row=0, column=4, padx=10, pady=4)

        # ----- DAFTAR TRANSAKSI (mengisi sisa ruang) -----
        table_area = self.buat_kartu(content, "Daftar Transaksi", expand=True)

        columns = (
            "kodeBarang", "Merek", "Pembuat", "Ukuran", "Qty", "Harga",
            "Tanggal", "NamaPenjual", "stUpdStk", "stTransaksi", "Keterangan"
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
            "kodeBarang": 100, "Merek": 100, "Pembuat": 110, "Ukuran": 75,
            "Qty": 65, "Harga": 100, "Tanggal": 100, "NamaPenjual": 120,
            "stUpdStk": 110, "stTransaksi": 100, "Keterangan": 120
        }

        self.table = ttk.Treeview(
            table_area,
            columns=columns,
            show="headings",
            height=3
        )

        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], minwidth=70, anchor="center")

        scrollbar = ttk.Scrollbar(
            table_area, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)

        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ----------------------------------------------------------------
    # Data
    # ----------------------------------------------------------------
    def muat_master(self):
        """Ambil daftar barang dari master_barang (untuk isi otomatis)."""
        try:
            daftar = tp.ambil_master()
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Master Barang",
                "Daftar barang tidak bisa diambil dari PostgreSQL, jadi "
                "Merek / Pembuat / Ukuran tidak terisi otomatis.\n\n"
                f"{e}",
                parent=self.root
            )
            return
        self.master_barang = {k: (m, p, u) for k, m, p, u in daftar}

    def isi_otomatis(self, event=None):
        """Isi Merek, Pembuat, Ukuran dari master barang (hanya yang masih kosong)."""
        kode = self.entries["kodeBarang"].get().strip()
        data = self.master_barang.get(kode)
        if not data:
            return
        for key, nilai in zip(("merek", "pembuat", "ukuran"), data):
            if not self.entries[key].get().strip():
                self.entries[key].insert(0, nilai)

    def isi_default(self):
        """Kosongkan semua isian; Tanggal diisi hari ini."""
        for widget in self.entries.values():
            if isinstance(widget, ttk.Combobox):
                widget.set("")
            else:
                widget.delete(0, "end")
        self.entries["tanggal"].insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.set_status(tp.STATUS_AWAL, tp.STATUS_VALID)

    def set_status(self, kode_update, kode_transaksi):
        """Tampilkan status di dua kolom status (hanya tampilan, tidak bisa diketik)."""
        teks = {
            "stUpdStk": tp.NAMA_UPDATE_STOK.get(kode_update, kode_update),
            "stTransaksi": tp.NAMA_TRANSAKSI.get(kode_transaksi, kode_transaksi),
        }
        for key, nilai in teks.items():
            entry = self.entries[key]
            entry.configure(state="normal")
            entry.delete(0, "end")
            entry.insert(0, nilai)
            entry.configure(state="readonly")

    def isi_tabel(self, rows):
        """rows dari tp.ambil_halaman / tp.cari dengan dengan_id=True:
        id transaksi ada di elemen terakhir dan dipakai sebagai id baris."""
        self.table.delete(*self.table.get_children())
        for row in rows:
            self.table.insert("", "end", iid=str(row[-1]), values=row[:-1])

    def tampilkan_terbaru(self):
        try:
            rows = tp.ambil_halaman(1, self.BATAS_DAFTAR, dengan_id=True)
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Data transaksi_pembelian tidak bisa diambil dari PostgreSQL.\n"
                "Pastikan tabel sudah dibuat dari db/transaksi_pembelian.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return
        self.isi_tabel(rows)

    # ----------------------------------------------------------------
    # Aksi
    # ----------------------------------------------------------------
    def peringatan(self, pesan, key=None):
        messagebox.showwarning("Peringatan", pesan, parent=self.root)
        if key and key in self.entries:
            self.entries[key].focus_set()

    def search_data(self):
        kode = self.filter_kode.get().strip()
        teks = self.filter_tanggal.get().strip()

        tanggal = None
        if teks:
            dt = parse_tanggal(teks)
            if dt is None:
                messagebox.showwarning(
                    "Peringatan",
                    "Format tanggal filter tidak dikenali.\n"
                    "Contoh: 2026-12-07 atau 07-12-2026.",
                    parent=self.root
                )
                self.filter_tanggal.focus_set()
                return
            tanggal = dt.date()

        if not kode and not tanggal:
            self.tampilkan_terbaru()
            return

        try:
            rows = tp.cari(kode, tanggal, self.BATAS_CARI, dengan_id=True)
        except Exception as e:
            messagebox.showerror("Gagal Mencari", str(e), parent=self.root)
            return

        self.isi_tabel(rows)

        if not rows:
            messagebox.showinfo(
                "Filter", "Tidak ada transaksi yang cocok.", parent=self.root
            )

    def save_data(self):
        e = {key: w.get().strip() for key, w in self.entries.items()}
        label = {key: teks for teks, key, _, _ in self.FIELDS}

        # Kode barang wajib
        if not e["kodeBarang"]:
            self.peringatan("Kode Barang harus diisi.", "kodeBarang")
            return

        # Tanggal
        tanggal = parse_tanggal(e["tanggal"])
        if tanggal is None:
            self.peringatan(
                "Format Tanggal tidak dikenali. "
                "Contoh: 2026-12-07 atau 07-12-2026.", "tanggal"
            )
            return

        # Panjang teks sesuai VARCHAR di tabel
        for key, maks in self.BATAS_KARAKTER.items():
            if len(e[key]) > maks:
                self.peringatan(
                    f"{label[key]} maksimal {maks} karakter "
                    f"(sekarang {len(e[key])}).", key
                )
                return

        # Qty dan Harga: angka bulat (kolom INT)
        angka = {}
        for key in ("qty", "harga"):
            try:
                angka[key] = int(e[key])
            except ValueError:
                self.peringatan(f"{label[key]} harus berupa angka bulat.", key)
                return
            if not 0 <= angka[key] <= self.INT_MAKS:
                self.peringatan(
                    f"{label[key]} harus antara 0 sampai {self.INT_MAKS}.", key
                )
                return
        if angka["qty"] < 1:
            self.peringatan("Qty minimal 1.", "qty")
            return

        data = {
            "kodeBarang": e["kodeBarang"],
            "merekBarang": e["merek"],
            "Pembuat": e["pembuat"],
            "Ukuran": e["ukuran"],
            "Qty": angka["qty"],
            "Harga": angka["harga"],
            "Tanggal": tanggal,
            "namaPenjual": e["namaPenjual"],
            "stUpdStk": tp.STATUS_AWAL,
            "stTransaksi": tp.STATUS_VALID,
            "Keterangan": e["keterangan"],
        }

        try:
            if self.edit_id is None:
                tp.tambah(data)
                pesan = "Transaksi berhasil disimpan."
            else:
                tp.ubah(self.edit_id, data)
                pesan = "Transaksi berhasil diperbarui (status Changed)."
        except tp.KodeBarangTidakAda:
            self.peringatan(
                f"Kode Barang '{data['kodeBarang']}' belum ada di master barang. "
                "Tambahkan dulu di halaman Master Barang.",
                "kodeBarang"
            )
            return
        except tp.SudahDirekonsiliasi:
            self.tolak_sudah_direkonsiliasi("diubah")
            self.keluar_mode_edit()
            self.tampilkan_terbaru()
            return
        except tp.TransaksiTidakAda:
            messagebox.showwarning(
                "Peringatan",
                "Transaksi ini tidak ditemukan atau sudah dihapus.",
                parent=self.root
            )
            self.keluar_mode_edit()
            self.tampilkan_terbaru()
            return
        except Exception as ex:
            messagebox.showerror(
                "Gagal Menyimpan",
                f"Data tidak bisa disimpan ke database.\n\n{ex}",
                parent=self.root
            )
            return

        messagebox.showinfo("Berhasil", pesan, parent=self.root)

        # siap untuk input berikutnya, daftar diperbarui, list di belakang ikut diperbarui
        self.keluar_mode_edit()
        self.filter_kode.delete(0, "end")
        self.filter_tanggal.delete(0, "end")
        self.tampilkan_terbaru()

        if self.on_simpan:
            self.on_simpan()

    # ----------------------------------------------------------------
    # Edit dan Delete (pada baris yang dipilih di Daftar Transaksi)
    # ----------------------------------------------------------------
    def id_terpilih(self, aksi):
        """id transaksi yang dipilih di Daftar Transaksi (None + pesan kalau kosong)."""
        pilihan = self.table.selection()
        if not pilihan:
            messagebox.showinfo(
                aksi,
                "Pilih satu transaksi di Daftar Transaksi dulu "
                "(gunakan Filter untuk mencarinya).",
                parent=self.root
            )
            return None
        return int(pilihan[0])

    def tolak_sudah_direkonsiliasi(self, aksi):
        messagebox.showwarning(
            "Sudah Direkonsiliasi",
            f"Transaksi ini sudah direkonsiliasi (stoknya sudah dihitung di "
            f"Stock Warehouse), jadi belum bisa {aksi} dari sini.\n\n"
            "Hanya transaksi berstatus Stat Update Stok \"Belum\" yang bisa "
            "diubah atau dihapus.",
            parent=self.root
        )

    def isi_entry(self, key, teks):
        entry = self.entries[key]
        entry.delete(0, "end")
        entry.insert(0, "" if teks is None else str(teks))

    def edit_data(self):
        id_transaksi = self.id_terpilih("Edit")
        if id_transaksi is None:
            return

        try:
            baris = tp.ambil_satu(id_transaksi)
        except Exception as ex:
            messagebox.showerror("Gagal Mengambil Data", str(ex), parent=self.root)
            return

        if baris is None:
            messagebox.showwarning(
                "Peringatan",
                "Transaksi ini tidak ditemukan atau sudah dihapus.",
                parent=self.root
            )
            self.tampilkan_terbaru()
            return

        if baris["stUpdStk"] != tp.STATUS_BELUM:
            self.tolak_sudah_direkonsiliasi("diubah")
            return

        # isi form dengan data yang dipilih
        tanggal = baris["Tanggal"]
        if (tanggal.hour, tanggal.minute, tanggal.second) == (0, 0, 0):
            teks_tanggal = tanggal.strftime("%Y-%m-%d")
        else:
            teks_tanggal = tanggal.strftime("%Y-%m-%d %H:%M")

        self.isi_entry("tanggal", teks_tanggal)
        self.isi_entry("kodeBarang", baris["kodeBarang"])
        self.isi_entry("merek", baris["merekBarang"])
        self.isi_entry("pembuat", baris["Pembuat"])
        self.isi_entry("ukuran", baris["Ukuran"])
        self.isi_entry("qty", baris["Qty"])
        self.isi_entry("harga", baris["Harga"])
        self.isi_entry("namaPenjual", baris["namaPenjual"])
        self.isi_entry("keterangan", baris["Keterangan"])
        self.set_status(baris["stUpdStk"], baris["stTransaksi"])

        # masuk mode edit
        self.edit_id = id_transaksi
        self.judul.config(text=f"Edit Transaksi Pembelian (ID {id_transaksi})")
        self.btn_simpan.config(text="Simpan Perubahan", width=16)
        self.btn_batal.config(text="Batal Edit")
        self.entries["qty"].focus_set()

    def keluar_mode_edit(self):
        """Kembali ke mode tambah dan kosongkan isian."""
        self.edit_id = None
        self.judul.config(text=self.JUDUL_TAMBAH)
        self.btn_simpan.config(text="Simpan", width=12)
        self.btn_batal.config(text="Batal")
        self.isi_default()

    def batal_atau_tutup(self):
        """Saat mengedit: batalkan edit. Selain itu: tutup form."""
        if self.edit_id is not None:
            self.keluar_mode_edit()
        else:
            self.root.destroy()

    def delete_data(self):
        id_transaksi = self.id_terpilih("Delete")
        if id_transaksi is None:
            return

        nilai = self.table.item(str(id_transaksi), "values")
        # urutan kolom tabel: kodeBarang, Merek, Pembuat, Ukuran, Qty, Harga, Tanggal, ...
        jawab = messagebox.askyesno(
            "Hapus Transaksi",
            f"Hapus transaksi {nilai[0]} (Qty {nilai[4]}, tanggal {nilai[6]})?\n\n"
            "Data tidak dibuang dari database. Statusnya menjadi Deleted dan "
            "diabaikan oleh rekonsiliasi, sedangkan riwayatnya tetap tercatat.",
            parent=self.root
        )
        if not jawab:
            return

        try:
            tp.hapus(id_transaksi)
        except tp.SudahDirekonsiliasi:
            self.tolak_sudah_direkonsiliasi("dihapus")
            return
        except tp.TransaksiTidakAda:
            messagebox.showwarning(
                "Peringatan",
                "Transaksi ini tidak ditemukan atau sudah dihapus.",
                parent=self.root
            )
            self.tampilkan_terbaru()
            return
        except Exception as ex:
            messagebox.showerror(
                "Gagal Menghapus",
                f"Transaksi tidak bisa dihapus.\n\n{ex}",
                parent=self.root
            )
            return

        messagebox.showinfo(
            "Berhasil", "Transaksi dihapus (status Deleted).", parent=self.root
        )

        # kalau transaksi yang dihapus sedang diedit, keluar dari mode edit
        if self.edit_id == id_transaksi:
            self.keluar_mode_edit()

        self.tampilkan_terbaru()
        if self.on_simpan:
            self.on_simpan()