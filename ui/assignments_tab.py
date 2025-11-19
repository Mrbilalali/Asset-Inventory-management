import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv

from services.inventory_service import InventoryService
from services.employee_service import EmployeeService
from services.assignment_service import AssignmentService
from database import Database

class AssignmentsTab(ttk.Frame):
    def __init__(self, master, inv_svc: InventoryService, emp_svc: EmployeeService, asg_svc: AssignmentService, current_user, db: Database):
        super().__init__(master)
        self.inv_svc = inv_svc
        self.emp_svc = emp_svc
        self.asg_svc = asg_svc
        self.current_user = current_user
        self.db = db
        self.is_superadmin = self.current_user["role"] == "superadmin"
        self.current_page = 0
        self.limit = 30
        self.search = None
        self.emp_id = None
        self.model_name = None
        self.serial_tag = None
        self.start_date = None
        self.end_date = None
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
        ttk.Label(top, text="Search").pack(side="left")
        self.ent_search = ttk.Entry(top, width=30)
        self.ent_search.pack(side="left", padx=10)
        self.ent_search.bind("<Return>", lambda e: self.refresh())
        ttk.Button(top, text="Find", command=self.refresh).pack(side="left")
        ttk.Button(top, text="Advanced Filter", command=self.advanced_filter_dialog).pack(side="left", padx=10)
        ttk.Button(top, text="Assign", command=self.assign_dialog).pack(side="left", padx=10)
        ttk.Button(top, text="Return", command=self.return_selected).pack(side="left")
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

        columns = ("id", "model_name", "serial_tag", "employee", "assigned_at", "assign_by",
                   "headset", "adapter", "mouse", "campaign", "working_from", "remarks")
        if self.is_superadmin:
            columns += ("branch",)
        self.tree = ttk.Treeview(frame, columns=columns,
                                 show="headings")
        for c, w in [("id", 80), ("model_name", 180), ("serial_tag", 150), ("employee", 160), ("assigned_at", 160),
                     ("assign_by", 120), ("headset", 120), ("adapter", 120), ("mouse", 100), ("campaign", 120),
                     ("working_from", 100), ("remarks", 200)]:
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
                if isinstance(btn, ttk.Button) and btn["text"] in ("Assign", "Return", "Advanced Filter"):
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
        self.search = self.ent_search.get().strip() or None
        branch_filter = self.current_user["branch_id"] if self.current_user["branch_id"] else None
        limit = self.limit
        offset = self.current_page * limit
        for i in self.tree.get_children():
            self.tree.delete(i)
        rows = self.asg_svc.current_assignments(branch_filter=branch_filter, search=self.search, emp_id=self.emp_id, model_name=self.model_name, serial_tag=self.serial_tag, start_date=self.start_date, end_date=self.end_date, limit=limit, offset=offset)
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            values = (r[0], r[1] or '', r[2] or '', r[3] or '', r[4], r[5] or '',
                      r[6] or '', r[7] or '', r[8] or '', r[9] or '', r[10] or '', r[11] or '')
            if self.is_superadmin:
                values += (r[12] or '',)
            self.tree.insert("", "end", values=values, tags=(tag,))
        total = self.asg_svc.get_current_count(branch_filter=branch_filter, search=self.search, emp_id=self.emp_id, model_name=self.model_name, serial_tag=self.serial_tag, start_date=self.start_date, end_date=self.end_date)
        self.total_pages = (total // limit) + (1 if total % limit else 0) if total > 0 else 1
        self.lbl_page['text'] = f"Page {self.current_page + 1} of {self.total_pages}"
        self.btn_prev.state(["!disabled"] if self.current_page > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if self.current_page < self.total_pages - 1 else ["disabled"])

    def _selected_assignment_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return None
        return int(self.tree.item(sel[0], "values")[0])

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not file_path:
            return
        headers = ["ID", "Model Name", "Serial Tag", "Employee", "Assigned At", "Assign By", "Headset",
                   "Headset Adapter", "Mouse", "Campaign", "Working From", "Remarks"]
        if self.is_superadmin:
            headers += ["Branch"]
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in self.tree.get_children():
                writer.writerow(self.tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)

    def assign_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        branch_filter = self.current_user["branch_id"] if self.current_user["branch_id"] else None
        items = self.inv_svc.available_items(branch_filter=branch_filter)
        if not items:
            messagebox.showinfo("No items", "No available items to assign.", parent=self)
            return
        emps = self.emp_svc.list(branch_filter=branch_filter)
        if not emps:
            messagebox.showinfo("No employees", "Please add employees first.", parent=self)
            return
        dlg = tk.Toplevel(self)
        dlg.title("Assign Item")
        dlg.geometry("500x400")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        ttk.Label(f, text="Item", font=("Segoe UI", 10)).grid(row=0, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Employee", font=("Segoe UI", 10)).grid(row=1, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Assign By", font=("Segoe UI", 10)).grid(row=2, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Headset", font=("Segoe UI", 10)).grid(row=3, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Headset Adapter", font=("Segoe UI", 10)).grid(row=4, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Mouse", font=("Segoe UI", 10)).grid(row=5, column=0, sticky="e", padx=10, pady=10)
        cb_item = ttk.Combobox(f, state="readonly", width=50, font=("Segoe UI", 9),
                               values=[f"{i[0]} - {i[1]} ({i[2] or ''}) SN:{i[3] or ''}" for i in items])
        cb_emp = ttk.Combobox(f, state="readonly", width=50, font=("Segoe UI", 9),
                              values=[f"{e[0]} - {e[2]} ({e[1] or ''})" for e in emps])
        e_assign = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_headset = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_adapter = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_mouse = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        cb_item.grid(row=0, column=1, padx=10, pady=10)
        cb_emp.grid(row=1, column=1, padx=10, pady=10)
        e_assign.grid(row=2, column=1, padx=10, pady=10)
        e_headset.grid(row=3, column=1, padx=10, pady=10)
        e_adapter.grid(row=4, column=1, padx=10, pady=10)
        e_mouse.grid(row=5, column=1, padx=10, pady=10)
        e_assign.insert(0, self.current_user["username"])
        cb_item.focus()
        def save():
            if not cb_item.get() or not cb_emp.get():
                messagebox.showerror("Error", "Select both item and employee", parent=dlg)
                return
            item_asset_no = cb_item.get().split(" - ")[0]
            emp_id = int(cb_emp.get().split(" - ")[0])
            try:
                self.asg_svc.assign(item_asset_no, emp_id, e_assign.get().strip() or None,
                                    e_headset.get().strip() or None, e_adapter.get().strip() or None,
                                    e_mouse.get().strip() or None, user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Assign", command=save)
        btn_save.grid(row=6, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def return_selected(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        aid = self._selected_assignment_id()
        if not aid:
            return
        model_name = next((self.tree.item(iid, "values")[1] for iid in self.tree.get_children()
                          if int(self.tree.item(iid, "values")[0]) == aid), "Item")
        if not messagebox.askyesno("Confirm", f"Return item '{model_name}'?", parent=self):
            return
        try:
            self.asg_svc.return_item(aid, user_id=self.current_user["id"])
            self.refresh()
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)

    def advanced_filter_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        dlg = tk.Toplevel(self)
        dlg.title("Advanced Filter")
        dlg.geometry("400x400")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")

        ttk.Label(f, text="Employee ID", font=("Segoe UI", 10)).grid(row=0, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Model Name", font=("Segoe UI", 10)).grid(row=1, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Serial Tag", font=("Segoe UI", 10)).grid(row=2, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="Start Date (YYYY-MM-DD)", font=("Segoe UI", 10)).grid(row=3, column=0, sticky="e", padx=10, pady=10)
        ttk.Label(f, text="End Date (YYYY-MM-DD)", font=("Segoe UI", 10)).grid(row=4, column=0, sticky="e", padx=10, pady=10)

        e_emp_id = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_model_name = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_serial_tag = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_start_date = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_end_date = ttk.Entry(f, width=30, font=("Segoe UI", 9))

        e_emp_id.grid(row=0, column=1, padx=10, pady=10)
        e_model_name.grid(row=1, column=1, padx=10, pady=10)
        e_serial_tag.grid(row=2, column=1, padx=10, pady=10)
        e_start_date.grid(row=3, column=1, padx=10, pady=10)
        e_end_date.grid(row=4, column=1, padx=10, pady=10)

        def apply_filter():
            self.emp_id = int(e_emp_id.get().strip()) if e_emp_id.get().strip().isdigit() else None
            self.model_name = e_model_name.get().strip() or None
            self.serial_tag = e_serial_tag.get().strip() or None
            self.start_date = e_start_date.get().strip() if e_start_date.get().strip() and len(e_start_date.get().strip().split('-')) == 3 else None
            self.end_date = e_end_date.get().strip() if e_end_date.get().strip() and len(e_end_date.get().strip().split('-')) == 3 else None
            self.search = None
            self.current_page = 0
            dlg.destroy()
            self.refresh()

        btn_apply = ttk.Button(f, text="Apply", command=apply_filter)
        btn_apply.grid(row=5, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: apply_filter())
        f.bind("<Escape>", lambda e: dlg.destroy())