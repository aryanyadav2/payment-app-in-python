# premiumpay_quartzcode_migrated.py
# Quartz Code — PremiumPay (demo, local simulation) — schema-migration safe
import customtkinter as ctk
from tkinter import messagebox
import sqlite3
import datetime
import random
import locale
import os

# Appearance
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

DB = os.path.join(os.path.dirname(__file__), "payments.db")


# -------------------------
# Database / migration helpers
# -------------------------
def table_exists(conn, name):
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
    return cur.fetchone() is not None


def columns_of(conn, table):
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    return [row[1] for row in cur.fetchall()]  # second field is name


def safe_create_tables(conn):
    cur = conn.cursor()
    # create cards table if missing
    if not table_exists(conn, "cards"):
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY,
                label TEXT,
                number TEXT,
                exp TEXT
            )
            """
        )
    else:
        # ensure minimum columns exist for cards
        cols = columns_of(conn, "cards")
        if "label" not in cols:
            cur.execute("ALTER TABLE cards ADD COLUMN label TEXT")
        if "number" not in cols:
            cur.execute("ALTER TABLE cards ADD COLUMN number TEXT")
        if "exp" not in cols:
            cur.execute("ALTER TABLE cards ADD COLUMN exp TEXT")

    # create txns table if missing
    if not table_exists(conn, "txns"):
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS txns (
                id INTEGER PRIMARY KEY,
                to_name TEXT,
                to_acc TEXT,
                amount REAL,
                method TEXT,
                status TEXT,
                created TEXT
            )
            """
        )
    else:
        # migrate/ensure expected columns
        cols = columns_of(conn, "txns")
        # Add missing to_acc column if absent
        if "to_acc" not in cols:
            cur.execute("ALTER TABLE txns ADD COLUMN to_acc TEXT")
            # if there is a column with a similar name, copy values
            if "to_upi" in cols:
                cur.execute("UPDATE txns SET to_acc = to_upi WHERE (to_acc IS NULL OR to_acc = '') AND (to_upi IS NOT NULL AND to_upi != '')")
            elif "to_account" in cols:
                cur.execute("UPDATE txns SET to_acc = to_account WHERE (to_acc IS NULL OR to_acc = '') AND (to_account IS NOT NULL AND to_account != '')")
        # ensure other columns exist; add them if missing (safe add)
        for required in ("to_name", "amount", "method", "status", "created"):
            if required not in cols:
                cur.execute(f"ALTER TABLE txns ADD COLUMN {required} TEXT")
    conn.commit()


def init_db():
    conn = sqlite3.connect(DB)
    safe_create_tables(conn)
    conn.close()


def add_txn(name, acc, amount, method, status):
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    # keep using to_acc column (consistent)
    cur.execute(
        "INSERT INTO txns (to_name,to_acc,amount,method,status,created) VALUES (?,?,?,?,?,?)",
        (name, acc, amount, method, status, now()),
    )
    conn.commit()
    conn.close()


def list_txns():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    # query using columns we guarantee exist (migrated above)
    cur.execute(
        "SELECT id,to_name,to_acc,amount,method,status,created FROM txns ORDER BY id DESC"
    )
    rows = cur.fetchall()
    conn.close()
    return rows


def add_card(label, number, exp):
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute("INSERT INTO cards (label,number,exp) VALUES (?,?,?)", (label, number, exp))
    conn.commit()
    conn.close()


def list_cards():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    cur.execute("SELECT id,label,number,exp FROM cards ORDER BY id DESC")
    rows = cur.fetchall()
    conn.close()
    return rows


# -------------------------
# Misc helpers
# -------------------------
def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def mask_card(num):
    n = str(num)
    if len(n) <= 8:
        return n
    return f"{n[:4]} {'*' * (len(n) - 8)} {n[-4:]}"


# -------------------------
# Main App
# -------------------------
class PremiumPay(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Quartz Code — PremiumPay (Demo)")
        self.geometry("1000x640")
        self.minsize(880, 600)

        # currency setup
        self.curr_sym_map = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£"}
        self.currencies = list(self.curr_sym_map.keys())
        self.curr_var = ctk.StringVar(value="INR")
        self.curr_sym = self.curr_sym_map[self.curr_var.get()]

        # grid layout
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=230, corner_radius=12)
        self.sidebar.grid(row=0, column=0, sticky="ns", padx=18, pady=18)
        self.sidebar.grid_rowconfigure(9, weight=1)

        ctk.CTkLabel(
            self.sidebar, text="Quartz Code", font=ctk.CTkFont(size=20, weight="bold")
        ).grid(row=0, column=0, pady=(12, 2))
        ctk.CTkLabel(
            self.sidebar, text="PremiumPay — Secure · International", font=ctk.CTkFont(size=10)
        ).grid(row=1, column=0)

        # Sidebar buttons
        self.btns = {}
        items = [("dashboard", "Dashboard"), ("send", "Send"), ("cards", "Cards"), ("history", "History"), ("settings", "Settings")]
        for i, (key, label) in enumerate(items, start=2):
            self.btns[key] = ctk.CTkButton(self.sidebar, text=label, width=190, command=getattr(self, f"show_{key}"))
            self.btns[key].grid(row=i, column=0, padx=12, pady=8)

        # Header frame
        header = ctk.CTkFrame(self, height=74)
        header.grid(row=0, column=1, sticky="new", padx=(0, 18), pady=(18, 0))
        header.grid_columnconfigure(0, weight=1)
        self.lbl_user = ctk.CTkLabel(header, text="Welcome — Quartz Code", font=ctk.CTkFont(size=14, weight="bold"))
        self.lbl_user.grid(row=0, column=0, sticky="w", padx=14, pady=16)

        # Content area
        self.content = ctk.CTkFrame(self, corner_radius=12)
        self.content.grid(row=0, column=1, sticky="nsew", padx=(0, 18), pady=(88, 18))
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)

        # Pages
        self.pages = {}
        self.pages["dashboard"] = self.page_dashboard(self.content)
        self.pages["send"] = self.page_send(self.content)
        self.pages["cards"] = self.page_cards(self.content)
        self.pages["history"] = self.page_history(self.content)
        self.pages["settings"] = self.page_settings(self.content)

        self.show_dashboard()

    # -------------------------
    # Page switching
    # -------------------------
    def hide_all(self):
        for p in self.pages.values():
            p.grid_forget()

    def show_dashboard(self):
        self.hide_all()
        p = self.pages["dashboard"]
        self.update_dashboard()
        p.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)

    def show_send(self):
        self.hide_all()
        p = self.pages["send"]
        p.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)

    def show_cards(self):
        self.hide_all()
        p = self.pages["cards"]
        self.update_cards()
        p.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)

    def show_history(self):
        self.hide_all()
        p = self.pages["history"]
        self.update_history()
        p.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)

    def show_settings(self):
        self.hide_all()
        p = self.pages["settings"]
        p.grid(row=0, column=0, sticky="nsew", padx=18, pady=18)

    # -------------------------
    # Dashboard
    # -------------------------
    def page_dashboard(self, parent):
        f = ctk.CTkFrame(parent)
        ctk.CTkLabel(f, text="Dashboard", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", pady=(6, 12))

        stats = ctk.CTkFrame(f)
        stats.grid(row=1, column=0, sticky="we")
        stats.grid_columnconfigure((0, 1, 2), weight=1)

        # create stat frames and labels inside each frame (avoid mixing pack/grid on same parent)
        items = [("0", "Transactions"), ("0.00", "Total"), ("—", "Recent")]
        self.s_tx = None
        self.s_tot = None
        self.s_recent = None
        for i, (initial, title) in enumerate(items):
            fr = ctk.CTkFrame(stats, corner_radius=8)
            fr.grid(row=0, column=i, padx=8, pady=8, sticky="nsew")
            ctk.CTkLabel(fr, text=title, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=12, pady=(12, 4))
            lbl = ctk.CTkLabel(fr, text=initial, font=ctk.CTkFont(size=20 if i != 2 else 12, weight="bold" if i != 2 else "normal"))
            lbl.pack(anchor="w", padx=12, pady=(0, 12))
            if i == 0:
                self.s_tx = lbl
            elif i == 1:
                self.s_tot = lbl
            else:
                self.s_recent = lbl

        # quick actions
        ctk.CTkLabel(f, text="Quick actions", font=ctk.CTkFont(size=12, weight="bold")).grid(row=2, column=0, sticky="w", pady=(12, 6))
        act = ctk.CTkFrame(f)
        act.grid(row=3, column=0, sticky="we")
        ctk.CTkButton(act, text="Send Payment", width=160, command=self.show_send).grid(row=0, column=0, padx=6, pady=6)
        ctk.CTkButton(act, text="Add Card", width=160, command=self.show_cards).grid(row=0, column=1, padx=6, pady=6)

        return f

    def update_dashboard(self):
        txns = list_txns()
        count = len(txns)
        total = sum(float(t[3]) for t in txns) if txns else 0.0
        recent = f"{txns[0][1]} · {self.curr_sym}{float(txns[0][3]):.2f}" if txns else "—"
        if self.s_tx:
            self.s_tx.configure(text=str(count))
        if self.s_tot:
            self.s_tot.configure(text=f"{self.curr_sym}{total:.2f}")
        if self.s_recent:
            self.s_recent.configure(text=recent)

    # -------------------------
    # Send page
    # -------------------------
    def page_send(self, parent):
        f = ctk.CTkFrame(parent)
        ctk.CTkLabel(f, text="Send Payment", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", pady=(6, 12))

        frm = ctk.CTkFrame(f)
        frm.grid(row=1, column=0, sticky="nw")

        ctk.CTkLabel(frm, text="Payee name").grid(row=0, column=0, sticky="w")
        self.e_name = ctk.CTkEntry(frm, width=420)
        self.e_name.grid(row=1, column=0, pady=(6, 8))

        ctk.CTkLabel(frm, text="UPI / Account / IBAN").grid(row=2, column=0, sticky="w")
        self.e_acc = ctk.CTkEntry(frm, width=420)
        self.e_acc.grid(row=3, column=0, pady=(6, 8))

        amtrow = ctk.CTkFrame(frm)
        amtrow.grid(row=4, column=0, sticky="w", pady=(6, 8))

        ctk.CTkOptionMenu(amtrow, values=self.currencies, variable=self.curr_var, command=self.on_currency_change, width=110).grid(row=0, column=0, padx=(0, 8))
        ctk.CTkLabel(amtrow, text="Amount").grid(row=0, column=1, sticky="w")
        self.e_amt = ctk.CTkEntry(amtrow, width=200)
        self.e_amt.grid(row=1, column=1, pady=(6, 0))

        ctk.CTkLabel(frm, text="Method").grid(row=5, column=0, sticky="w", pady=(8, 0))
        self.method_var = ctk.StringVar(value="Card")
        ctk.CTkOptionMenu(frm, values=["Card", "UPI", "Bank Transfer"], variable=self.method_var, width=160).grid(row=6, column=0, pady=(6, 8), sticky="w")

        self.progress = ctk.CTkProgressBar(frm, width=420)
        self.progress.grid(row=7, column=0, pady=(8, 8))
        ctk.CTkButton(frm, text="Send", width=150, command=self.process_payment).grid(row=8, column=0, pady=(6, 6), sticky="w")
        ctk.CTkLabel(frm, text="Demo only — no real network calls", font=ctk.CTkFont(size=10)).grid(row=9, column=0, pady=(12, 0), sticky="w")

        return f

    def on_currency_change(self, choice):
        self.curr_sym = self.curr_sym_map.get(choice, "")
        self.update_dashboard()
        self.update_history()

    def process_payment(self):
        name = self.e_name.get().strip()
        acc = self.e_acc.get().strip()
        amt = self.e_amt.get().strip()
        method = self.method_var.get()
        try:
            amt_f = float(amt)
            assert amt_f > 0
        except Exception:
            messagebox.showerror("Invalid", "Enter a valid amount.")
            return
        if not name or not acc:
            messagebox.showerror("Invalid", "Enter payee name and account.")
            return

        # simulate processing
        self.progress.set(0.0)
        self.update()
        for i in range(1, 11):
            self.progress.set(i / 10)
            self.update()
            self.after(40)

        status = "Success" if random.random() > 0.04 else "Failed"
        add_txn(name, acc, amt_f, method, status)
        self.update_dashboard()
        self.update_history()
        messagebox.showinfo("Result", f"Payment {status} · {self.curr_sym}{amt_f:.2f}")

        # clear fields
        self.e_amt.delete(0, "end")
        self.e_name.delete(0, "end")
        self.e_acc.delete(0, "end")
        self.progress.set(0.0)

    # -------------------------
    # Cards page
    # -------------------------
    def page_cards(self, parent):
        f = ctk.CTkFrame(parent)
        ctk.CTkLabel(f, text="Cards", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", pady=(6, 12))

        self.cards_container = ctk.CTkFrame(f)
        self.cards_container.grid(row=1, column=0, sticky="nsew")

        add = ctk.CTkFrame(f)
        add.grid(row=2, column=0, sticky="we", pady=(12, 0))
        ctk.CTkLabel(add, text="Label").grid(row=0, column=0, sticky="w")
        self.c_label = ctk.CTkEntry(add, width=160)
        self.c_label.grid(row=1, column=0, padx=(0, 12))
        ctk.CTkLabel(add, text="Number").grid(row=0, column=1, sticky="w")
        self.c_number = ctk.CTkEntry(add, width=240)
        self.c_number.grid(row=1, column=1, padx=(0, 12))
        ctk.CTkLabel(add, text="Exp (MM/YY)").grid(row=0, column=2, sticky="w")
        self.c_exp = ctk.CTkEntry(add, width=120)
        self.c_exp.grid(row=1, column=2, padx=(0, 12))
        ctk.CTkButton(add, text="Add Card", command=self.action_add_card, width=120).grid(row=1, column=3)

        return f

    def update_cards(self):
        for w in self.cards_container.winfo_children():
            w.destroy()
        rows = list_cards()
        if not rows:
            ctk.CTkLabel(self.cards_container, text="No cards saved.").pack(pady=12)
            return
        for r in rows:
            fr = ctk.CTkFrame(self.cards_container, corner_radius=8)
            fr.pack(fill="x", padx=6, pady=6)
            lbl = ctk.CTkLabel(fr, text=f"{r[1]} · {mask_card(r[2])} · {r[3]}", anchor="w")
            lbl.pack(side="left", padx=12, pady=12)

    def action_add_card(self):
        lab = self.c_label.get().strip() or "Card"
        num = self.c_number.get().strip().replace(" ", "")
        exp = self.c_exp.get().strip()
        if not num.isdigit() or len(num) < 12:
            messagebox.showerror("Invalid", "Enter a valid card number.")
            return
        add_card(lab, num, exp)
        self.c_label.delete(0, "end")
        self.c_number.delete(0, "end")
        self.c_exp.delete(0, "end")
        self.update_cards()
        messagebox.showinfo("Saved", "Card added locally.")

    # -------------------------
    # History page
    # -------------------------
    def page_history(self, parent):
        f = ctk.CTkFrame(parent)
        ctk.CTkLabel(f, text="Transaction History", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", pady=(6, 12))
        self.tx_container = ctk.CTkFrame(f)
        self.tx_container.grid(row=1, column=0, sticky="nsew")
        return f

    def update_history(self):
        for w in self.tx_container.winfo_children():
            w.destroy()
        rows = list_txns()
        if not rows:
            ctk.CTkLabel(self.tx_container, text="No transactions yet.").pack(pady=12)
            return
        for r in rows:
            fr = ctk.CTkFrame(self.tx_container, corner_radius=8)
            fr.pack(fill="x", padx=6, pady=6)
            left = ctk.CTkLabel(fr, text=f"{r[1]} · {r[2]}")
            left.pack(side="left", padx=12, pady=12)
            right = ctk.CTkLabel(fr, text=f"{self.curr_sym}{float(r[3]):.2f} · {r[5]}\n{r[6]}")
            right.pack(side="right", padx=12, pady=12)

    # -------------------------
    # Settings
    # -------------------------
    def page_settings(self, parent):
        f = ctk.CTkFrame(parent)
        ctk.CTkLabel(f, text="Settings", font=ctk.CTkFont(size=18, weight="bold")).grid(row=0, column=0, sticky="w", pady=(6, 12))
        cont = ctk.CTkFrame(f)
        cont.grid(row=1, column=0, sticky="nw")
        ctk.CTkLabel(cont, text="Appearance").grid(row=0, column=0, sticky="w")
        self.ap_var = ctk.StringVar(value=ctk.get_appearance_mode())
        ctk.CTkOptionMenu(cont, values=["Dark", "Light"], variable=self.ap_var, command=lambda v: ctk.set_appearance_mode(v.lower())).grid(row=1, column=0, pady=(6, 12), sticky="w")

        # Credits
        ctk.CTkLabel(cont, text="Credits", font=ctk.CTkFont(size=12, weight="bold")).grid(row=2, column=0, sticky="w", pady=(8, 0))
        ctk.CTkLabel(cont, text="Built by Quartz Code — demo app", justify="left").grid(row=3, column=0, pady=(6, 0), sticky="w")
        return f


if __name__ == "__main__":
    init_db()
    app = PremiumPay()

    # choose sensible default currency by locale
    try:
        loc = locale.getdefaultlocale()[0] or ""
        if "US" in loc:
            app.curr_var.set("USD")
        elif "GB" in loc:
            app.curr_var.set("GBP")
        elif "FR" in loc or "DE" in loc or "ES" in loc:
            app.curr_var.set("EUR")
        else:
            app.curr_var.set("INR")
    except Exception:
        app.curr_var.set("INR")
    app.curr_sym = app.curr_sym_map[app.curr_var.get()]
    app.mainloop()
