from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from datetime import datetime

from input_penjualan import input_penjualan as ip
from transaksi_penjualan import transaksi_penjualan as tj
from master_harga import master_harga as mh
from moving_average import moving_average as ma
from rekonsiliasi import rekonsiliasi as rk
from master_barang import master_barang as db
from transaksi_pembelian import transaksi_pembelian as tp

app = Flask(__name__)
app.secret_key = "ganti-dengan-secret-key-rahasia"


@app.route("/")
def beranda():
    return render_template("index.html")

# LIST MASTER BARANG
@app.route("/master-barang")
def halaman_master_barang():
    try:
        data = db.ambil_semua()

        return render_template(
            "master_barang/list.html",
            data=data
        )

    except Exception as e:
        return render_template(
            "master_barang/list.html",
            data=[],
            error=f"Gagal mengambil data: {e}"
        )

# TAMBAH MASTER BARANG
@app.route("/master-barang/tambah", methods=["GET", "POST"])
def tambah_master_barang():

    if request.method == "POST":
        data = {
            "kodeBarang": request.form.get("kodeBarang", "").strip(),
            "merekBarang": request.form.get("merekBarang", "").strip(),
            "Pembuat": request.form.get("pembuat", "").strip(),
            "Ukuran": request.form.get("ukuran", "").strip(),
            "qtyPerBox": request.form.get("qtyPerBox", "").strip(),
            "Satuan": request.form.get("satuan", "").strip(),
            "Keterangan": request.form.get("keterangan", "").strip(),
        }

        try:
            db.tambah(data)
            flash("Barang berhasil ditambahkan.", "success")
            return redirect(url_for("halaman_master_barang"))

        except db.KodeBarangSudahAda:
            flash("Kode barang sudah digunakan.", "error")

        except Exception as e:
            flash(f"Gagal menambahkan barang: {e}", "error")

        return render_template(
            "master_barang/form.html",
            mode="tambah",
            data=data
        )

    return render_template(
        "master_barang/form.html",
        mode="tambah",
        data={}
    )

# EDIT MASTER BARANG
@app.route("/master-barang/edit/<kode_lama>", methods=["GET", "POST"])
def edit_master_barang(kode_lama):

    if request.method == "POST":
        data = {
            "kodeBarang": request.form.get("kodeBarang", "").strip(),
            "merekBarang": request.form.get("merekBarang", "").strip(),
            "Pembuat": request.form.get("pembuat", "").strip(),
            "Ukuran": request.form.get("ukuran", "").strip(),
            "qtyPerBox": request.form.get("qtyPerBox", "").strip(),
            "Satuan": request.form.get("satuan", "").strip(),
            "Keterangan": request.form.get("keterangan", "").strip(),
        }

        try:
            berhasil = db.ubah(kode_lama, data)

            if berhasil:
                flash("Barang berhasil diperbarui.", "success")
                return redirect(url_for("halaman_master_barang"))

            flash("Data barang tidak ditemukan.", "error")

        except db.KodeBarangSudahAda:
            flash("Kode barang sudah digunakan oleh barang lain.", "error")

        except Exception as e:
            flash(f"Gagal memperbarui barang: {e}", "error")

        return render_template(
            "master_barang/form.html",
            mode="edit",
            data=data,
            kode_lama=kode_lama
        )

    try:
        row = db.ambil_satu(kode_lama)

        if row is None:
            return "Data barang tidak ditemukan.", 404

        data = {
            "kodeBarang": row[0],
            "merekBarang": row[1],
            "pembuat": row[2],
            "ukuran": row[3],
            "qtyPerBox": row[4],
            "satuan": row[5],
            "keterangan": row[6],
        }

        return render_template(
            "master_barang/form.html",
            mode="edit",
            data=data,
            kode_lama=kode_lama
        )

    except Exception as e:
        return f"Gagal mengambil data barang: {e}", 500

# TRANSAKSI PEMBELIAN
@app.route("/transaksi-pembelian")
@app.route("/transaksi-pembelian/halaman/<int:halaman>")
def halaman_transaksi_pembelian(halaman=1):
    batas = 10

    try:
        total = tp.hitung_total()
        total_halaman = max(1, (total + batas - 1) // batas)

        if halaman < 1 or halaman > total_halaman:
            return redirect(url_for(
                "halaman_transaksi_pembelian",
                halaman=1
            ))

        data = tp.ambil_halaman(
            halaman,
            batas,
            dengan_id=True
        )

        return render_template(
            "transaksi_pembelian/list.html",
            data=data,
            halaman=halaman,
            total_halaman=total_halaman,
            pesan=request.args.get("pesan")
        )

    except Exception as e:
        return f"Gagal mengambil data transaksi pembelian: {e}", 500


def data_master_barang():
    daftar = tp.ambil_master()

    # Bentuk data: kodeBarang -> merek, pembuat, ukuran
    return {
        str(row[0]): {
            "merek": row[1],
            "pembuat": row[2],
            "ukuran": row[3]
        }
        for row in daftar
    }


@app.route("/transaksi-pembelian/tambah", methods=["GET", "POST"])
def tambah_transaksi_pembelian():
    if request.method == "POST":
        try:
            tanggal = datetime.strptime(
                request.form["Tanggal"],
                "%Y-%m-%d"
            )

            data = {
                "kodeBarang": request.form["kodeBarang"].strip(),
                "merekBarang": request.form["Merek"].strip(),
                "Pembuat": request.form["Pembuat"].strip(),
                "Ukuran": request.form["Ukuran"].strip(),
                "Qty": int(request.form["Qty"]),
                "Harga": int(request.form["Harga"]),
                "Tanggal": tanggal,
                "namaPenjual": request.form["namaPenjual"].strip(),
                "stUpdStk": tp.STATUS_AWAL,
                "stTransaksi": tp.STATUS_VALID,
                "Keterangan": request.form.get("Keterangan", "").strip()
            }

            tp.tambah(data)

            return redirect(url_for(
                "halaman_transaksi_pembelian",
                pesan="Transaksi pembelian berhasil disimpan."
            ))

        except tp.KodeBarangTidakAda:
            error = "Kode barang tidak ditemukan di Master Barang."
        except ValueError:
            error = "Qty, harga, atau tanggal tidak valid."
        except Exception as e:
            error = f"Gagal menyimpan transaksi: {e}"

        data_form = request.form.to_dict()

        return render_template(
            "transaksi_pembelian/form.html",
            mode="tambah",
            data=data_form,
            tanggal_form=data_form.get("Tanggal", ""),
            master_barang=data_master_barang(),
            error=error
        )

    return render_template(
        "transaksi_pembelian/form.html",
        mode="tambah",
        data={},
        tanggal_form=datetime.now().strftime("%Y-%m-%d"),
        master_barang=data_master_barang(),
        error=None
    )


@app.route("/transaksi-pembelian/edit/<int:id_transaksi>", methods=["GET", "POST"])
def edit_transaksi_pembelian(id_transaksi):
    transaksi = tp.ambil_satu(id_transaksi)

    if transaksi is None:
        return "Transaksi tidak ditemukan.", 404

    if request.method == "POST":
        try:
            tanggal = datetime.strptime(
                request.form["Tanggal"],
                "%Y-%m-%d"
            )

            data = {
                "kodeBarang": request.form["kodeBarang"].strip(),
                "merekBarang": request.form["Merek"].strip(),
                "Pembuat": request.form["Pembuat"].strip(),
                "Ukuran": request.form["Ukuran"].strip(),
                "Qty": int(request.form["Qty"]),
                "Harga": int(request.form["Harga"]),
                "Tanggal": tanggal,
                "namaPenjual": request.form["namaPenjual"].strip(),
                "stUpdStk": transaksi["stUpdStk"],
                "stTransaksi": transaksi["stTransaksi"],
                "Keterangan": request.form.get("Keterangan", "").strip()
            }

            tp.ubah(id_transaksi, data)

            return redirect(url_for(
                "halaman_transaksi_pembelian",
                pesan="Transaksi pembelian berhasil diperbarui."
            ))

        except tp.KodeBarangTidakAda:
            error = "Kode barang tidak ditemukan di Master Barang."
        except tp.SudahDirekonsiliasi:
            error = "Transaksi sudah direkonsiliasi sehingga tidak dapat diubah."
        except tp.TransaksiTidakAda:
            error = "Transaksi tidak ditemukan atau sudah dihapus."
        except ValueError:
            error = "Qty, harga, atau tanggal tidak valid."
        except Exception as e:
            error = f"Gagal memperbarui transaksi: {e}"

        data_form = request.form.to_dict()
        data_form["id"] = id_transaksi

        return render_template(
            "transaksi_pembelian/form.html",
            mode="edit",
            data=data_form,
            tanggal_form=data_form.get("Tanggal", ""),
            master_barang=data_master_barang(),
            error=error
        )

    tanggal = transaksi["Tanggal"]
    tanggal_form = tanggal.strftime("%Y-%m-%d") if tanggal else ""

    return render_template(
        "transaksi_pembelian/form.html",
        mode="edit",
        data=transaksi,
        tanggal_form=tanggal_form,
        master_barang=data_master_barang(),
        error=None
    )


@app.route("/transaksi-pembelian/hapus/<int:id_transaksi>", methods=["POST"])
def hapus_transaksi_pembelian(id_transaksi):
    try:
        tp.hapus(id_transaksi)
        pesan = "Transaksi berhasil dihapus."
    except tp.SudahDirekonsiliasi:
        pesan = "Transaksi sudah direkonsiliasi sehingga tidak dapat dihapus."
    except tp.TransaksiTidakAda:
        pesan = "Transaksi tidak ditemukan."
    except Exception as e:
        pesan = f"Gagal menghapus transaksi: {e}"

    return redirect(url_for(
        "halaman_transaksi_pembelian",
        pesan=pesan
    ))

# STOCK WAREHOUSE
@app.route("/stock-wh")
def list_stock_wh():
    try:
        data = sw.ambil_stok_terkini()
        return render_template(
            "stock_wh/list.html",
            data=data
        )
    except Exception as e:
        flash(f"Gagal mengambil data stok: {e}")
        return render_template(
            "stock_wh/list.html",
            data=[]
        )


@app.route("/stock-wh/tambah", methods=["GET", "POST"])
def form_stock_wh():

    try:
        master = sw.ambil_master()
    except Exception as e:
        flash(f"Gagal mengambil Master Barang: {e}")
        master = []

    if request.method == "POST":
        kode = request.form.get("kodeBarang", "").strip()

        barang = next(
            (item for item in master if item["kodeBarang"] == kode),
            None
        )

        if not barang:
            flash("Kode barang tidak ditemukan di Master Barang.")
            return redirect(url_for("form_stock_wh"))

        kapasitas = barang["qtyPerBox"]

        if kapasitas <= 0:
            flash("Qty per dus barang ini belum diatur dengan benar.")
            return redirect(url_for("form_stock_wh"))

        try:
            pembelian = sw.konversi_input(
                request.form.get("stockPembelian", "0/0"),
                kapasitas
            )

            penjualan = sw.konversi_input(
                request.form.get("stockPenjualan", "0/0"),
                kapasitas
            )

            sw.tambah({
                "kodeBarang": kode,
                "stockPembelian": pembelian,
                "stockPenjualan": penjualan
            })

            flash("Stok berhasil disimpan.")
            return redirect(url_for("list_stock_wh"))

        except sw.StokTidakCukup as e:
            flash(str(e))

        except ValueError as e:
            flash(str(e))

        except sw.KodeBarangTidakAda:
            flash("Kode barang tidak ditemukan.")

        except Exception as e:
            flash(f"Gagal menyimpan stok: {e}")

        return redirect(url_for("form_stock_wh"))

    return render_template(
        "stock_wh/form.html",
        master=master,
        pilihan="",
        stok_sebelum="0/0"
    )


@app.route("/stock-wh/stok-terakhir/<kode>")
def api_stok_terakhir(kode):
    try:
        barang = next(
            (
                item for item in sw.ambil_master()
                if item["kodeBarang"] == kode
            ),
            None
        )

        if not barang:
            return jsonify({"error": "Barang tidak ditemukan."}), 404

        kapasitas = barang["qtyPerBox"]

        if kapasitas <= 0:
            return jsonify({"error": "Qty per dus tidak valid."}), 400

        total_pcs = sw.stok_akhir_terakhir(kode)

        return jsonify({
            "stok": sw.format_stok(total_pcs, kapasitas)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# rekonsiliasi
@app.route("/rekonsiliasi")
def list_rekonsiliasi():
    try:
        pratinjau = rk.pratinjau()
        riwayat = rk.riwayat(20)

        return render_template(
            "rekonsiliasi/list.html",
            pratinjau=pratinjau,
            riwayat=riwayat
        )

    except Exception as e:
        flash(f"Gagal mengambil data rekonsiliasi: {e}")

        return render_template(
            "rekonsiliasi/list.html",
            pratinjau={
                "batas": datetime.now(),
                "transaksi": 0,
                "barang": 0,
                "rincian": []
            },
            riwayat=[]
        )


@app.route("/rekonsiliasi/proses", methods=["POST"])
def proses_rekonsiliasi():
    try:
        hasil = rk.jalankan(pemicu="manual")

        flash(
            f"Rekonsiliasi berhasil. "
            f"{hasil['transaksi']} transaksi dari "
            f"{hasil['barang']} barang telah diperbarui."
        )

    except Exception as e:
        flash(f"Rekonsiliasi gagal: {e}")

    return redirect(url_for("list_rekonsiliasi"))

#MOVING AVERAGE
@app.route("/moving-average")
def list_moving_average():
    kode = request.args.get("kode", "").strip()

    if kode:
        data = ma.riwayat(kode)
    else:
        data = ma.riwayat()

    return render_template(
        "moving_average/list.html",
        data=data,
        kode=kode
    )

#MASTER HARGA
@app.route("/master-harga")
def list_master_harga():
    data = mh.daftar()

    return render_template(
        "master_harga/list.html",
        data=data
    )


@app.route("/master-harga/form", methods=["GET", "POST"])
@app.route("/master-harga/form/<kode>", methods=["GET", "POST"])
def form_master_harga(kode=None):
    item = mh.ambil(kode) if kode else None

    if kode and not item:
        flash("Data barang tidak ditemukan.", "error")
        return redirect(url_for("list_master_harga"))

    if request.method == "POST":
        try:
            mh.simpan(request.form)
            flash("Master Harga berhasil disimpan.", "success")
            return redirect(url_for("list_master_harga"))

        except Exception as e:
            flash(str(e), "error")

    barang_list = mh.daftar() if not item else []

    return render_template(
        "master_harga/form.html",
        item=item,
        barang_list=barang_list
    )

#TRANSAKSI PENJUALAN
@app.route("/transaksi-penjualan")
def list_transaksi_penjualan():
    data = tj.daftar()

    return render_template(
        "transaksi_penjualan/list.html",
        data=data
    )

#INPUT PENJUALAN
@app.route("/input-penjualan")
def halaman_input_penjualan():
    hari_tanggal = datetime.now().strftime("%d %b %Y")

    return render_template(
        "input_penjualan/form.html",
        hari_tanggal=hari_tanggal
    )


@app.route("/api/barang-penjualan/<path:kode>")
def api_barang_penjualan(kode):
    try:
        barang = ip.cari_barang(kode)

        if not barang:
            return jsonify({
                "error": "Barcode tidak ditemukan di Master Barang."
            }), 404

        return jsonify(barang)

    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/input-penjualan/simpan", methods=["POST"])
def simpan_input_penjualan():
    try:
        data = request.get_json(silent=True) or {}

        hasil = ip.simpan_transaksi(data)

        return jsonify({
            "pesan": "Transaksi berhasil disimpan.",
            **hasil
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
