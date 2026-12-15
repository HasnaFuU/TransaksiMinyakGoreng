import json
import tkinter as tk
from tkinter import ttk, messagebox
import riwayat_aktivitas as ra

# Agar tampilan tajam di layar Windows dengan scaling (125%, 150%, dst.)
try:
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass


class RiwayatAktivitasPage:
    SEMUA = "Semua modul"
    BATAS = 200   # jumlah riwayat terbaru yang ditampilkan

    def __init__(self, root):
        self.root = root
        self.root.title("Riwayat Aktivitas")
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

        w = min(1150, sw - 80)
        h = min(620, sh - 120)
        x = (sw - w) // 2
        y = max((sh - h) // 2 - 20, 0)

        self.root.geometry(f"{w}x{h}+{x}+{y}")
        self.root.minsize(min(900, w), min(460, h))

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

        style.configure(
            "Modern.TEntry",
            padding=6,
            fieldbackground="#FFFFFF",
            foreground="#263445",
            bordercolor="#D9E1EC",
            lightcolor="#D9E1EC",
            darkcolor="#D9E1EC"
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

    def kartu(self, expand=False):
        k = tk.Frame(
            self.root,
            bg="#FFFFFF",
            highlightbackground="#E2E8F0",
            highlightcolor="#E2E8F0",
            highlightthickness=1
        )
        if expand:
            k.pack(fill="both", expand=True, padx=30, pady=(0, 4))
        else:
            k.pack(fill="x", padx=30, pady=(0, 10))
        return k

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
            text="RIWAYAT AKTIVITAS",
            bg="#172B4D",
            fg="#B9C9DF",
            font=("Segoe UI", 10)
        ).pack(side="right", padx=30)

        # JUDUL (di tengah)
        tk.Label(
            self.root,
            text="RIWAYAT AKTIVITAS",
            bg="#F3F5F9",
            fg="#172B4D",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=(14, 2))

        tk.Label(
            self.root,
            text="Semua penambahan, perubahan, dan penghapusan data tercatat di sini, "
                 "termasuk data yang sudah dihapus. Klik dua kali untuk melihat isinya.",
            bg="#F3F5F9",
            fg="#718096",
            font=("Segoe UI", 9)
        ).pack(pady=(0, 8))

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

        self.btn_detail = tk.Button(
            button_frame,
            text="Lihat Detail",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=15,
            pady=8,
            command=self.lihat_detail
        )
        self.btn_detail.pack(side="left", padx=10)

        # ----- FILTER -----
        filter_kartu = self.kartu()
        filter_area = tk.Frame(filter_kartu, bg="#FFFFFF")
        filter_area.pack(fill="x", padx=18, pady=10)

        tk.Label(
            filter_area, text="Modul", bg="#FFFFFF", fg="#475569",
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=0, padx=(8, 6), sticky="w")

        self.filter_modul = ttk.Combobox(
            filter_area,
            values=[self.SEMUA] + ra.DAFTAR_MODUL,
            state="readonly",
            style="Modern.TCombobox",
            font=("Segoe UI", 10),
            width=22
        )
        self.filter_modul.set(self.SEMUA)
        self.filter_modul.grid(row=0, column=1, padx=(0, 20))

        tk.Label(
            filter_area, text="Kunci / Kode", bg="#FFFFFF", fg="#475569",
            font=("Segoe UI", 10, "bold")
        ).grid(row=0, column=2, padx=(8, 6), sticky="w")

        self.filter_kunci = ttk.Entry(
            filter_area, style="Modern.TEntry", font=("Segoe UI", 10), width=22
        )
        self.filter_kunci.grid(row=0, column=3, padx=(0, 20))
        self.filter_kunci.bind("<Return>", lambda e: self.muat_data())

        self.btn_cari = tk.Button(
            filter_area,
            text="Cari",
            font=("Segoe UI", 10, "bold"),
            bg="#2563EB",
            fg="#FFFFFF",
            activebackground="#1D4ED8",
            activeforeground="#FFFFFF",
            relief="flat",
            cursor="hand2",
            width=12,
            pady=6,
            command=self.muat_data
        )
        self.btn_cari.grid(row=0, column=4, padx=10)

        self.label_info = tk.Label(
            filter_area, text="", bg="#FFFFFF", fg="#718096",
            font=("Segoe UI", 9)
        )
        self.label_info.grid(row=0, column=5, padx=10, sticky="e")
        filter_area.grid_columnconfigure(5, weight=1)

        # ----- TABEL RIWAYAT (kartu putih, mengisi sisa ruang) -----
        table_card = self.kartu(expand=True)
        table_frame = tk.Frame(table_card, bg="#FFFFFF")
        table_frame.pack(fill="both", expand=True, padx=12, pady=12)

        columns = ("waktu", "modul", "aksi", "kunci", "status", "keterangan", "pengguna")
        headings = {
            "waktu": "Waktu", "modul": "Modul", "aksi": "Aksi", "kunci": "Kunci",
            "status": "Status", "keterangan": "Keterangan", "pengguna": "Pengguna"
        }
        widths = {
            "waktu": 150, "modul": 140, "aksi": 70, "kunci": 130,
            "status": 80, "keterangan": 330, "pengguna": 100
        }

        self.table = ttk.Treeview(table_frame, columns=columns, show="headings")
        for col in columns:
            self.table.heading(col, text=headings[col])
            self.table.column(col, width=widths[col], minwidth=60, anchor="center")

        # Warna status: yang dihapus / berubah / gagal mudah terlihat
        self.table.tag_configure("deleted", foreground="#B91C1C")
        self.table.tag_configure("gagal", foreground="#B91C1C")
        self.table.tag_configure("changed", foreground="#B45309")

        scrollbar = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)
        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.table.bind("<Double-1>", lambda e: self.lihat_detail())

    # ----------------------------------------------------------------
    # Data
    # ----------------------------------------------------------------
    def muat_data(self):
        modul = self.filter_modul.get()
        modul = None if modul == self.SEMUA else modul
        kunci = self.filter_kunci.get().strip()

        try:
            rows = ra.ambil_riwayat(modul, kunci, self.BATAS)
        except Exception as e:
            messagebox.showerror(
                "Gagal Mengambil Data",
                "Riwayat aktivitas tidak bisa diambil dari PostgreSQL.\n"
                "Periksa config/database.py, pastikan PostgreSQL berjalan, dan "
                "tabel riwayat_aktivitas sudah dibuat dari "
                "db/migrasi_status_dan_riwayat.sql.\n\n"
                f"{e}",
                parent=self.root
            )
            return

        self.table.delete(*self.table.get_children())
        for id_riwayat, waktu, mod, aksi, k, status, ket, pengguna in rows:
            tag = status if status in ("deleted", "changed", "gagal") else ""
            self.table.insert(
                "", "end", iid=str(id_riwayat),
                values=(waktu, mod, aksi, k, status, ket, pengguna),
                tags=(tag,) if tag else ()
            )

        self.label_info.config(text=f"{len(rows)} catatan terbaru")

    # ----------------------------------------------------------------
    # Detail
    # ----------------------------------------------------------------
    @staticmethod
    def _teks_json(data):
        if data is None:
            return "(tidak ada)"
        return json.dumps(data, indent=2, ensure_ascii=False)

    def lihat_detail(self):
        pilihan = self.table.selection()
        if not pilihan:
            messagebox.showinfo(
                "Detail", "Pilih satu catatan di tabel dulu.", parent=self.root
            )
            return

        id_riwayat = int(pilihan[0])
        try:
            sebelum, sesudah = ra.ambil_detail(id_riwayat)
        except Exception as e:
            messagebox.showerror("Gagal Mengambil Detail", str(e), parent=self.root)
            return

        nilai = self.table.item(pilihan[0], "values")

        win = tk.Toplevel(self.root)
        win.title(f"Detail Aktivitas #{id_riwayat}")
        win.configure(bg="#F3F5F9")
        win.transient(self.root)

        sw = win.winfo_screenwidth()
        sh = win.winfo_screenheight()
        w, h = min(820, sw - 80), min(520, sh - 120)
        win.geometry(f"{w}x{h}+{(sw - w) // 2}+{max((sh - h) // 2 - 20, 0)}")
        win.minsize(min(600, w), min(360, h))

        tk.Label(
            win,
            text=f"{nilai[1]}  ·  {nilai[2]}  ·  {nilai[3]}  ·  status {nilai[4]}",
            bg="#F3F5F9", fg="#172B4D", font=("Segoe UI", 12, "bold")
        ).pack(pady=(14, 2))
        tk.Label(
            win, text=f"{nilai[0]}  oleh {nilai[6]}",
            bg="#F3F5F9", fg="#718096", font=("Segoe UI", 9)
        ).pack(pady=(0, 8))

        tk.Button(
            win, text="Tutup", font=("Segoe UI", 10), bg="#FFFFFF", fg="#475569",
            activebackground="#E8EDF3", relief="flat", cursor="hand2",
            width=15, pady=8, command=win.destroy
        ).pack(side="bottom", pady=(8, 15))

        panel = tk.Frame(win, bg="#F3F5F9")
        panel.pack(fill="both", expand=True, padx=20)
        panel.grid_columnconfigure(0, weight=1, uniform="k")
        panel.grid_columnconfigure(1, weight=1, uniform="k")
        panel.grid_rowconfigure(1, weight=1)

        for kolom, (judul, data) in enumerate(
            (("Sebelum", sebelum), ("Sesudah", sesudah))
        ):
            tk.Label(
                panel, text=judul, bg="#F3F5F9", fg="#263445",
                font=("Segoe UI", 10, "bold")
            ).grid(row=0, column=kolom, sticky="w", padx=6)

            kotak = tk.Frame(
                panel, bg="#FFFFFF", highlightbackground="#E2E8F0",
                highlightcolor="#E2E8F0", highlightthickness=1
            )
            kotak.grid(row=1, column=kolom, sticky="nsew", padx=6, pady=(2, 6))

            teks = tk.Text(
                kotak, font=("Consolas", 10), bg="#FFFFFF", fg="#263445",
                relief="flat", wrap="word", padx=10, pady=8
            )
            bar = ttk.Scrollbar(kotak, orient="vertical", command=teks.yview)
            teks.configure(yscrollcommand=bar.set)
            bar.pack(side="right", fill="y")
            teks.pack(side="left", fill="both", expand=True)
            teks.insert("1.0", self._teks_json(data))
            teks.configure(state="disabled")

        win.bind("<Escape>", lambda e: win.destroy())
        self.detail_terakhir = win


# MENJALANKAN HALAMAN
if __name__ == "__main__":
    root = tk.Tk()
    app = RiwayatAktivitasPage(root)
    root.mainloop()