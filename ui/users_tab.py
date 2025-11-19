import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import csv

from services.auth_service import AuthService
from database import Database

class UsersTab(ttk.Frame):
    def __init__(self, master, auth_svc: AuthService, current_user, db: Database):
        super().__init__(master)
        self.auth_svc = auth_svc
        self.current_user = current_user
        self.db = db
        self.is_superadmin = self.current_user["role"] == "superadmin"
        self.current_page = 0
        self.limit = 30
        self.create_widgets()
        self.refresh()

    def create_widgets(self):
        style = ttk.Style()
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=25, background="#ffffff", foreground="#333333", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#e0e0e0", foreground="#333333")
        style.map("Treeview", background=[("selected", "#0078d4")], foreground=[("selected", "white")])
        style.map("Treeview.Heading", background=[("active", "#d0d0d0")])
        style.configure("TButton", font=("Segoe UI", 9), padding=6, background="#0078d4", foreground="white")
        style.map("TButton", background=[("active", "#005a9e")])
        style.configure("TLabel", font=("Segoe UI", 10), background="#f0f0f0", foreground="#333333")
        style.configure("TEntry", font=("Segoe UI", 9), fieldbackground="#ffffff")
        style.configure("TCombobox", font=("Segoe UI", 9), fieldbackground="#ffffff")

        style.configure("evenrow", background="#f9f9f9")
        style.configure("oddrow", background="#ffffff")

        top = ttk.Frame(self)
        top.pack(fill="x", padx=10, pady=10)
        ttk.Button(top, text="Add", command=self.add_dialog).pack(side="left")
        ttk.Button(top, text="Edit", command=self.edit_dialog).pack(side="left", padx=10)
        ttk.Button(top, text="Delete", command=self.delete_user).pack(side="left")
        ttk.Button(top, text="Reset Password", command=self.reset_password).pack(side="left", padx=10)
        ttk.Button(top, text="Export CSV", command=self.export_csv).pack(side="left", padx=10)

        ttk.Label(top, text="Items per page:").pack(side="left", padx=10)
        self.cb_limit = ttk.Combobox(top, width=5, values=["30", "50", "100"], state="readonly")
        self.cb_limit.set("30")
        self.cb_limit.pack(side="left")
        self.cb_limit.bind("<<ComboboxSelected>>", lambda e: self._change_limit())

        self.btn_prev = ttk.Button(top, text="Prev", command=self._prev_page)
        self.btn_prev.pack(side="left", padx=5)
        self.lbl_page = ttk.Label(top, text="Page 1 of 1")
        self.lbl_page.pack(side="left", padx=5)
        self.btn_next = ttk.Button(top, text="Next", command=self._next_page)
        self.btn_next.pack(side="left")

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.tree = ttk.Treeview(frame, columns=("id", "username", "role", "active", "branch"), show="headings")
        for c, w in [("id", 60), ("username", 180), ("role", 120), ("active", 70), ("branch", 100)]:
            self.tree.heading(c, text=c.upper(), command=lambda _c=c: self.sort_column(_c, False))
            self.tree.column(c, width=w, anchor="w")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

    def sort_column(self, col, reverse):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        items.sort(reverse=reverse)
        for index, (_, k) in enumerate(items):
            self.tree.move(k, '', index)
        self.tree.heading(col, command=lambda: self.sort_column(col, not reverse))

    def _change_limit(self):
        self.limit = int(self.cb_limit.get())
        self.current_page = 0
        self.refresh()

    def _prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self.refresh()

    def _next_page(self):
        if self.current_page < self.total_pages - 1:
            self.current_page += 1
            self.refresh()

    def refresh(self):
        branch_filter = self.current_user["branch_id"] if self.current_user["branch_id"] else None
        limit = self.limit
        offset = self.current_page * limit
        for i in self.tree.get_children():
            self.tree.delete(i)
        rows = self.auth_svc.list_users(branch_filter=branch_filter, limit=limit, offset=offset)
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            self.tree.insert("", "end", values=(r[0], r[1], r[2], "Yes" if r[3] else "No", r[4]), tags=(tag,))
        total = self.auth_svc.get_users_count(branch_filter=branch_filter)
        self.total_pages = (total // limit) + (1 if total % limit else 0) if total > 0 else 1
        self.lbl_page['text'] = f"Page {self.current_page + 1} of {self.total_pages}"
        self.btn_prev.state(["!disabled"] if self.current_page > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if self.current_page < self.total_pages - 1 else ["disabled"])

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return None
        return int(self.tree.item(sel[0], "values")[0])

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not file_path:
            return
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Username", "Role", "Active", "Branch"])
            for item in self.tree.get_children():
                writer.writerow(self.tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)

    def add_dialog(self):
        branches = self.db.list_branches()
        dlg = tk.Toplevel(self)
        dlg.title("Add User")
        dlg.geometry("400x400")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Username", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e_username = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_username.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Password", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e_password = ttk.Entry(f, width=30, font=("Segoe UI", 9), show="*")
        e_password.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Role", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        roles = ["admin", "moderator", "viewer"]
        cb_role = ttk.Combobox(f, width=27, values=roles, state="readonly", font=("Segoe UI", 9))
        cb_role.grid(row=row, column=1, padx=10, pady=10)
        cb_role.set("viewer")
        row += 1
        ttk.Label(f, text="Active", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_active = ttk.Combobox(f, width=27, values=["Yes", "No"], state="readonly", font=("Segoe UI", 9))
        cb_active.grid(row=row, column=1, padx=10, pady=10)
        cb_active.set("Yes")
        row += 1
        ttk.Label(f, text="Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_branch = ttk.Combobox(f, width=27, values=["Global"] + [b[1] for b in branches], state="readonly", font=("Segoe UI", 9))
        cb_branch.grid(row=row, column=1, padx=10, pady=10)
        cb_branch.set("Global")
        row += 1
        e_username.focus()
        def save():
            username = e_username.get().strip()
            password = e_password.get().strip()
            role = cb_role.get()
            active = cb_active.get() == "Yes"
            if not username or not password:
                messagebox.showerror("Error", "Username and Password required", parent=dlg)
                return
            if cb_branch.get() == "Global":
                branch_id_save = None
            else:
                idx = cb_branch.current() - 1
                branch_id_save = branches[idx][0] if idx >= 0 else None
            try:
                self.auth_svc.create_user(username, password, role, branch_id=branch_id_save, is_active=active)
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=row, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def edit_dialog(self):
        user_id = self._selected_id()
        if not user_id:
            return
        vals = None
        for iid in self.tree.get_children():
            if int(self.tree.item(iid, "values")[0]) == user_id:
                vals = self.tree.item(iid, "values")
                break
        if not vals:
            return
        _, username, role, active_str, branch = vals
        active = active_str == "Yes"
        dlg = tk.Toplevel(self)
        dlg.title("Edit User")
        dlg.geometry("400x350")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Username", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e_username = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_username.grid(row=row, column=1, padx=10, pady=10)
        e_username.insert(0, username)
        e_username.configure(state="disabled")
        row += 1
        ttk.Label(f, text="Role", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        roles = ["admin", "moderator", "viewer"]
        cb_role = ttk.Combobox(f, width=27, values=roles, state="readonly", font=("Segoe UI", 9))
        cb_role.grid(row=row, column=1, padx=10, pady=10)
        cb_role.set(role)
        row += 1
        ttk.Label(f, text="Active", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_active = ttk.Combobox(f, width=27, values=["Yes", "No"], state="readonly", font=("Segoe UI", 9))
        cb_active.grid(row=row, column=1, padx=10, pady=10)
        cb_active.set("Yes" if active else "No")
        row += 1
        ttk.Label(f, text="Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        lbl_branch = ttk.Label(f, text=branch, font=("Segoe UI", 9))
        lbl_branch.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        row += 1
        cb_role.focus()
        def save():
            new_role = cb_role.get()
            new_active = cb_active.get() == "Yes"
            try:
                self.auth_svc.update_user(user_id, role_name=new_role, is_active=new_active)
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=row, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def delete_user(self):
        user_id = self._selected_id()
        if not user_id:
            return
        username = next((self.tree.item(iid, "values")[1] for iid in self.tree.get_children()
                         if int(self.tree.item(iid, "values")[0]) == user_id), "User")
        if not messagebox.askyesno("Confirm", f"Delete user '{username}'?", parent=self):
            return
        try:
            self.auth_svc.delete_user(user_id)
            self.refresh()
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def reset_password(self):
        user_id = self._selected_id()
        if not user_id:
            return
        username = next((self.tree.item(iid, "values")[1] for iid in self.tree.get_children()
                         if int(self.tree.item(iid, "values")[0]) == user_id), "User")
        new_pass = simpledialog.askstring("Reset Password", f"Enter new password for {username}:", show="*", parent=self)
        if not new_pass:
            return
        try:
            self.auth_svc.set_password(user_id, new_pass)
            messagebox.showinfo("Success", "Password reset.", parent=self)
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)