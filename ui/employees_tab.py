import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv

from services.employee_service import EmployeeService
from database import Database

class EmployeesTab(ttk.Frame):
    def __init__(self, master, emp_svc: EmployeeService, current_user, db: Database):
        super().__init__(master)
        self.emp_svc = emp_svc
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
        ttk.Button(top, text="Delete", command=self.delete_emp).pack(side="left")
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

        columns = ("id", "employee_id", "name", "email", "dept", "working_from", "active")
        if self.is_superadmin:
            columns += ("branch",)
        self.tree = ttk.Treeview(frame, columns=columns, show="headings")
        for c, w in [("id", 60), ("employee_id", 100), ("name", 180), ("email", 200), ("dept", 120),
                     ("working_from", 100), ("active", 70)]:
            self.tree.heading(c, text=c.upper(), command=lambda _c=c: self.sort_column(_c, False))
            self.tree.column(c, width=w, anchor="w")
        if self.is_superadmin:
            self.tree.heading("branch", text="BRANCH", command=lambda: self.sort_column("branch", False))
            self.tree.column("branch", width=100, anchor="w")

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            for btn in top.winfo_children():
                if isinstance(btn, ttk.Button) and btn["text"] in ("Add", "Edit", "Delete"):
                    btn.state(["disabled"])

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
        rows = self.emp_svc.list(branch_filter=branch_filter, limit=limit, offset=offset)
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            values = (r[0], r[1] or '', r[2] or '', r[3] or '', r[4] or '',
                                                r[5] or 'OFFICE', "Yes" if r[6] else "No")
            if self.is_superadmin:
                values += (r[7] or '',)
            self.tree.insert("", "end", values=values, tags=(tag,))
        total = self.emp_svc.get_count(branch_filter=branch_filter)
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
        headers = ["ID", "Employee ID", "Name", "Email", "Department", "Working From", "Active"]
        if self.is_superadmin:
            headers += ["Branch"]
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in self.tree.get_children():
                writer.writerow(self.tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)

    def add_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        branches = self.db.list_branches()
        dlg = tk.Toplevel(self)
        dlg.title("Add Employee")
        dlg.geometry("400x400")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Employee ID", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e1 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e1.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Name", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e2 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e2.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Email", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e3 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e3.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Dept", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e4 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e4.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Working From", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_wf = ttk.Combobox(f, width=27, values=["OFFICE", "HOME"], state="readonly", font=("Segoe UI", 9))
        cb_wf.grid(row=row, column=1, padx=10, pady=10)
        cb_wf.set("OFFICE")
        row += 1
        branch_id = self.current_user["branch_id"]
        cb_branch = None
        if self.is_superadmin:
            ttk.Label(f, text="Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
            cb_branch = ttk.Combobox(f, width=27, values=[b[1] for b in branches], state="readonly", font=("Segoe UI", 9))
            cb_branch.grid(row=row, column=1, padx=10, pady=10)
            row += 1
        e2.focus()
        def save():
            name = e2.get().strip()
            if not name:
                messagebox.showerror("Error", "Name required", parent=dlg)
                return
            if self.is_superadmin:
                if cb_branch.current() == -1:
                    messagebox.showerror("Error", "Select Branch", parent=dlg)
                    return
                branch_id_save = branches[cb_branch.current()][0]
            else:
                branch_id_save = branch_id
            try:
                self.emp_svc.create(name, e3.get().strip() or None, e4.get().strip() or None,
                                    e1.get().strip() or None, cb_wf.get(), branch_id=branch_id_save, user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=row, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def edit_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        emp_id = self._selected_id()
        if not emp_id:
            return
        vals = None
        for iid in self.tree.get_children():
            if int(self.tree.item(iid, "values")[0]) == emp_id:
                vals = self.tree.item(iid, "values")
                break
        if not vals:
            return
        if self.is_superadmin:
            _, employee_id, name, email, dept, working_from, active, branch = vals
        else:
            _, employee_id, name, email, dept, working_from, active = vals
            branch = self.current_user["branch_name"]
        active = active == "Yes"
        dlg = tk.Toplevel(self)
        dlg.title("Edit Employee")
        dlg.geometry("400x450")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Employee ID", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e1 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e1.grid(row=row, column=1, padx=10, pady=10)
        e1.insert(0, employee_id or '')
        row += 1
        ttk.Label(f, text="Name", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e2 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e2.grid(row=row, column=1, padx=10, pady=10)
        e2.insert(0, name or '')
        row += 1
        ttk.Label(f, text="Email", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e3 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e3.grid(row=row, column=1, padx=10, pady=10)
        e3.insert(0, email or '')
        row += 1
        ttk.Label(f, text="Dept", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e4 = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e4.grid(row=row, column=1, padx=10, pady=10)
        e4.insert(0, dept or '')
        row += 1
        ttk.Label(f, text="Working From", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_wf = ttk.Combobox(f, width=27, values=["OFFICE", "HOME"], state="readonly", font=("Segoe UI", 9))
        cb_wf.grid(row=row, column=1, padx=10, pady=10)
        cb_wf.set(working_from or 'OFFICE')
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
        e2.focus()
        def save():
            name = e2.get().strip()
            if not name:
                messagebox.showerror("Error", "Name required", parent=dlg)
                return
            try:
                self.emp_svc.update(emp_id, name, e3.get().strip() or None, e4.get().strip() or None,
                                    e1.get().strip() or None, cb_wf.get(), is_active=(cb_active.get() == "Yes"),
                                    user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=row, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def delete_emp(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        emp_id = self._selected_id()
        if not emp_id:
            return
        emp_name = next((self.tree.item(iid, "values")[2] for iid in self.tree.get_children()
                         if int(self.tree.item(iid, "values")[0]) == emp_id), "Employee")
        if not messagebox.askyesno("Confirm", f"Delete employee '{emp_name}'?", parent=self):
            return
        try:
            self.emp_svc.delete(emp_id, user_id=self.current_user["id"])
            self.refresh()
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)