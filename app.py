
from flask import Flask, render_template, request, redirect, url_for, flash
from master_barang import master_barang as db

app = Flask(__name__)
app.secret_key = "ganti-dengan-secret-key-rahasia"


@app.route("/")
def beranda():
    return render_template("index.html")


# ==============================
# LIST MASTER BARANG
# ==============================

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


# ==============================
# TAMBAH MASTER BARANG
# ==============================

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


# ==============================
# EDIT MASTER BARANG
# ==============================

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


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
