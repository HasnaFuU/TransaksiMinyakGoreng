import tkinter as tk
from tkinter import messagebox

def login():
    username = entry_username.get()
    password = entry_password.get()

    if username == "admin" and password == "admin123":
        messagebox.showinfo("Berhasil", "Login berhasil!")
    else:
        messagebox.showerror("Gagal", "Username atau password salah!")

window = tk.Tk()
window.title("Login Toko Grosir PutuMahmud")
window.geometry("350x250")

tk.Label(window, text="LOGIN TOKO GROSIR", font=("Arial", 15, "bold")).pack(pady=15)

tk.Label(window, text="Username").pack()
entry_username = tk.Entry(window)
entry_username.pack()

tk.Label(window, text="Password").pack()
entry_password = tk.Entry(window, show="*")
entry_password.pack()

tk.Button(window, text="LOGIN", command=login).pack(pady=20)

window.mainloop()