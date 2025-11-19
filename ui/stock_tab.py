import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import csv
import pandas as pd

from services.stock_service import StockService
from services.audit_service import AuditService
from database import Database
from services.inventory_service import InventoryService

class StockTab(ttk.Frame):
    def __init__(self, master, stock_svc: StockService, audit: AuditService, current_user, db: Database):
        super().__init__(master)
        self.stock_svc = stock_svc
        self.audit = audit
        self.current_user = current_user
        self.db = db
        self.inv_svc = InventoryService(db, audit)
        self.is_superadmin = self.current_user["role"] == "superadmin"
        self.current_page = {"instock": 0, "transferred": 0}
        self.limit = 30
        self.create_widgets()
        self.refresh("instock")

    def create_widgets(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=30, background="#ffffff", foreground="#333333", fieldbackground="#ffffff")
        style.configure("Treeview.Heading", font=("Segoe UI", 11, "bold"), background="#e0e0e0", foreground="#333333")
        style.map("Treeview", background=[("selected", "#0078d4")], foreground=[("selected", "white")])
        style.map("Treeview.Heading", background=[("active", "#d0d0d0")])
        style.configure("TButton", font=("Segoe UI", 10), padding=8, background="#0078d4", foreground="white")
        style.map("TButton", background=[("active", "#005a9e")])
        style.configure("TLabel", font=("Segoe UI", 10), background="#f0f0f0", foreground="#333333")
        style.configure("TEntry", font=("Segoe UI", 10), fieldbackground="#ffffff")
        style.configure("TCombobox", font=("Segoe UI", 10), fieldbackground="#ffffff")

        style.configure("evenrow", background="#f9f9f9")
        style.configure("oddrow", background="#ffffff")

        self.notebook = ttk.Notebook(self)
        self.instock_frame = ttk.Frame(self.notebook)
        self.transferred_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.instock_frame, text="Instock")
        self.notebook.add(self.transferred_frame, text="Transferred")
        self.notebook.pack(fill="both", expand=True)

        top_frame_instock = ttk.Frame(self.instock_frame)
        top_frame_instock.pack(fill="x", padx=15, pady=15)
        ttk.Label(top_frame_instock, text="Search").pack(side="left")
        self.ent_search_instock = ttk.Entry(top_frame_instock, width=35)
        self.ent_search_instock.pack(side="left", padx=10)
        self.ent_search_instock.bind("<Return>", lambda e: self.refresh("instock"))
        ttk.Button(top_frame_instock, text="Find", command=lambda: self.refresh("instock")).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Add Stock", command=self.add_stock_initial_dialog).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Edit", command=self.edit_dialog).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Delete Selected", command=self.delete_selected_items).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Select All", command=self.select_all_items).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Export CSV", command=lambda: self.export_csv("instock")).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Manage Categories", command=self.manage_categories_dialog).pack(side="left", padx=5)
        ttk.Button(top_frame_instock, text="Request Dispatch", command=self.stock_dispatch_dialog).pack(side="left", padx=5)

        pagination_frame_instock = ttk.Frame(top_frame_instock)
        pagination_frame_instock.pack(side="right", padx=10)
        ttk.Label(pagination_frame_instock, text="Items per page:").pack(side="left", padx=5)
        self.cb_limit_instock = ttk.Combobox(pagination_frame_instock, width=5, values=["30", "50", "100"], state="readonly")
        self.cb_limit_instock.set("30")
        self.cb_limit_instock.pack(side="left", padx=5)
        self.cb_limit_instock.bind("<<ComboboxSelected>>", lambda e: self._change_limit("instock"))
        self.btn_prev_instock = ttk.Button(pagination_frame_instock, text="Prev", command=lambda: self._prev_page("instock"))
        self.btn_prev_instock.pack(side="left", padx=5)
        self.lbl_page_instock = ttk.Label(pagination_frame_instock, text="Page 1 of 1")
        self.lbl_page_instock.pack(side="left", padx=5)
        self.btn_next_instock = ttk.Button(pagination_frame_instock, text="Next", command=lambda: self._next_page("instock"))
        self.btn_next_instock.pack(side="left", padx=5)

        main_frame_instock = ttk.Frame(self.instock_frame)
        main_frame_instock.pack(fill="both", expand=True, padx=15, pady=15)
        columns = ("id", "model_name", "category", "serial_tag", "description", "remarks", "purchase_date", "status", "request_status")
        if self.is_superadmin:
            columns += ("branch",)
        self.tree_instock = ttk.Treeview(main_frame_instock, columns=columns, show="headings", selectmode="extended")
        for c, w in [("id", 60), ("model_name", 180), ("category", 120), ("serial_tag", 150), ("description", 200), ("remarks", 150), ("purchase_date", 160), ("status", 100), ("request_status", 120)]:
            self.tree_instock.heading(c, text=c.upper(), command=lambda _c=c: self.sort_column(self.tree_instock, _c, False))
            self.tree_instock.column(c, width=w, anchor="w")
        if self.is_superadmin:
            self.tree_instock.heading("branch", text="BRANCH", command=lambda: self.sort_column(self.tree_instock, "branch", False))
            self.tree_instock.column("branch", width=100, anchor="w")
        vsb = ttk.Scrollbar(main_frame_instock, orient="vertical", command=self.tree_instock.yview)
        hsb = ttk.Scrollbar(main_frame_instock, orient="horizontal", command=self.tree_instock.xview)
        self.tree_instock.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree_instock.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        main_frame_instock.rowconfigure(0, weight=1)
        main_frame_instock.columnconfigure(0, weight=1)

        top_frame_transferred = ttk.Frame(self.transferred_frame)
        top_frame_transferred.pack(fill="x", padx=15, pady=15)
        ttk.Label(top_frame_transferred, text="Search").pack(side="left")
        self.ent_search_transferred = ttk.Entry(top_frame_transferred, width=35)
        self.ent_search_transferred.pack(side="left", padx=10)
        self.ent_search_transferred.bind("<Return>", lambda e: self.refresh("transferred"))
        ttk.Button(top_frame_transferred, text="Find", command=lambda: self.refresh("transferred")).pack(side="left", padx=5)
        ttk.Button(top_frame_transferred, text="Export CSV", command=lambda: self.export_csv("transferred")).pack(side="left", padx=5)

        pagination_frame_transferred = ttk.Frame(top_frame_transferred)
        pagination_frame_transferred.pack(side="right", padx=10)
        ttk.Label(pagination_frame_transferred, text="Items per page:").pack(side="left", padx=5)
        self.cb_limit_transferred = ttk.Combobox(pagination_frame_transferred, width=5, values=["30", "50", "100"], state="readonly")
        self.cb_limit_transferred.set("30")
        self.cb_limit_transferred.pack(side="left", padx=5)
        self.cb_limit_transferred.bind("<<ComboboxSelected>>", lambda e: self._change_limit("transferred"))
        self.btn_prev_transferred = ttk.Button(pagination_frame_transferred, text="Prev", command=lambda: self._prev_page("transferred"))
        self.btn_prev_transferred.pack(side="left", padx=5)
        self.lbl_page_transferred = ttk.Label(pagination_frame_transferred, text="Page 1 of 1")
        self.lbl_page_transferred.pack(side="left", padx=5)
        self.btn_next_transferred = ttk.Button(pagination_frame_transferred, text="Next", command=lambda: self._next_page("transferred"))
        self.btn_next_transferred.pack(side="left", padx=5)

        main_frame_transferred = ttk.Frame(self.transferred_frame)
        main_frame_transferred.pack(fill="both", expand=True, padx=15, pady=15)
        self.tree_transferred = ttk.Treeview(main_frame_transferred, columns=columns, show="headings", selectmode="extended")
        for c, w in [("id", 60), ("model_name", 180), ("category", 120), ("serial_tag", 150), ("description", 200), ("remarks", 150), ("purchase_date", 160), ("status", 100), ("request_status", 120)]:
            self.tree_transferred.heading(c, text=c.upper(), command=lambda _c=c: self.sort_column(self.tree_transferred, _c, False))
            self.tree_transferred.column(c, width=w, anchor="w")
        if self.is_superadmin:
            self.tree_transferred.heading("branch", text="BRANCH", command=lambda: self.sort_column(self.tree_transferred, "branch", False))
            self.tree_transferred.column("branch", width=100, anchor="w")
        vsb = ttk.Scrollbar(main_frame_transferred, orient="vertical", command=self.tree_transferred.yview)
        hsb = ttk.Scrollbar(main_frame_transferred, orient="horizontal", command=self.tree_transferred.xview)
        self.tree_transferred.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree_transferred.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        main_frame_transferred.rowconfigure(0, weight=1)
        main_frame_transferred.columnconfigure(0, weight=1)

        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            for btn in top_frame_instock.winfo_children():
                if isinstance(btn, ttk.Button) and btn["text"] in ("Add Stock", "Edit", "Delete Selected", "Export CSV", "Manage Categories", "Request Dispatch"):
                    btn.state(["disabled"])

    def sort_column(self, tree, col, reverse):
        items = [(tree.set(k, col), k) for k in tree.get_children("")]
        items.sort(reverse=reverse)
        for index, (_, k) in enumerate(items):
            tree.move(k, '', index)
        tree.heading(col, command=lambda: self.sort_column(tree, col, not reverse))

    def _change_limit(self, tab):
        if tab == "instock":
            self.limit = int(self.cb_limit_instock.get())
            self.current_page["instock"] = 0
            self.refresh("instock")
        else:
            self.limit = int(self.cb_limit_transferred.get())
            self.current_page["transferred"] = 0
            self.refresh("transferred")

    def _prev_page(self, tab):
        if self.current_page[tab] > 0:
            self.current_page[tab] -= 1
            self.refresh(tab)

    def _next_page(self, tab):
        if tab == "instock" and self.current_page["instock"] < self.total_pages["instock"] - 1:
            self.current_page["instock"] += 1
            self.refresh("instock")
        elif tab == "transferred" and self.current_page["transferred"] < self.total_pages["transferred"] - 1:
            self.current_page["transferred"] += 1
            self.refresh("transferred")

    def refresh(self, tab):
        search = self.ent_search_instock.get().strip() if tab == "instock" else self.ent_search_transferred.get().strip()
        branch_filter = self.current_user["branch_id"] if self.current_user["branch_id"] else None
        limit = self.limit
        offset = self.current_page[tab] * limit
        tree = self.tree_instock if tab == "instock" else self.tree_transferred
        for i in tree.get_children():
            tree.delete(i)
        query = """
            SELECT s.id, s.model_name, s.category, s.serial_tag, s.description, s.remarks, s.purchase_date, s.status, s.request_status, b.name AS branch
            FROM StockPurchases s JOIN Branches b ON b.id = s.branch_id
            WHERE s.status = ?
        """
        params = ['instock'] if tab == "instock" else ['transferred']
        if branch_filter:
            query += " AND s.branch_id = ?"
            params.append(branch_filter)
        if search:
            like = f"%{search}%"
            query += " AND (s.model_name LIKE ? OR s.category LIKE ? OR s.serial_tag LIKE ? OR s.description LIKE ? OR s.remarks LIKE ?)"
            params.extend([like] * 5)
        query += " ORDER BY s.purchase_date DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur = self.db.cursor()
        cur.execute(query, tuple(params))
        rows = cur.fetchall()
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            values = (r[0], r[1] or '', r[2] or '', r[3] or '', r[4] or '', r[5] or '', r[6] or '', r[7] or '', r[8] or '', r[9] or '')
            tree.insert("", "end", values=values, tags=(tag,))
        total = self.stock_svc.get_count(branch_filter, search if search else None) if tab == "instock" else self.stock_svc.get_count_transferred(branch_filter, search if search else None)
        self.total_pages = {"instock": (total // limit) + (1 if total % limit else 0) if total > 0 else 1, "transferred": (total // limit) + (1 if total % limit else 0) if total > 0 else 1}
        if tab == "instock":
            self.lbl_page_instock['text'] = f"Page {self.current_page['instock'] + 1} of {self.total_pages['instock']}"
            self.btn_prev_instock.state(["!disabled"] if self.current_page["instock"] > 0 else ["disabled"])
            self.btn_next_instock.state(["!disabled"] if self.current_page["instock"] < self.total_pages["instock"] - 1 else ["disabled"])
        else:
            self.lbl_page_transferred['text'] = f"Page {self.current_page['transferred'] + 1} of {self.total_pages['transferred']}"
            self.btn_prev_transferred.state(["!disabled"] if self.current_page["transferred"] > 0 else ["disabled"])
            self.btn_next_transferred.state(["!disabled"] if self.current_page["transferred"] < self.total_pages["transferred"] - 1 else ["disabled"])

    def _selected_id(self, tab):
        tree = self.tree_instock if tab == "instock" else self.tree_transferred
        sel = tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return None
        return int(tree.item(sel[0], "values")[0])

    def export_csv(self, tab):
        tree = self.tree_instock if tab == "instock" else self.tree_transferred
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not file_path:
            return
        headers = ["ID", "MODEL NAME", "CATEGORY", "SERIAL TAG", "DESCRIPTION", "REMARKS", "PURCHASE DATE", "STATUS", "REQUEST STATUS"]
        if self.is_superadmin:
            headers += ["BRANCH"]
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in tree.get_children():
                writer.writerow(tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)

    def add_stock_initial_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        categories = self.inv_svc.get_unique_categories(self.current_user["branch_id"] if not self.is_superadmin else None)
        dlg = tk.Toplevel(self)
        dlg.title("Select Category")
        dlg.geometry("400x150")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()

        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Category", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_category = ttk.Combobox(f, width=27, values=categories, state="readonly", font=("Segoe UI", 10))
        cb_category.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        ttk.Label(f, text="Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        lbl_branch = ttk.Label(f, text="Warehouse", font=("Segoe UI", 10))
        lbl_branch.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        row += 1
        def next_step():
            category = cb_category.get().strip() or None
            if not category:
                messagebox.showerror("Error", "Select a category", parent=dlg)
                return
            dlg.destroy()
            self.add_stock_bulk_dialog(category, 1)  # Hardcode Warehouse ID 1
        ttk.Button(f, text="Next", command=next_step, style="TButton").grid(row=row, column=0, columnspan=2, pady=15)

        dlg.bind("<Escape>", lambda e: dlg.destroy())
        dlg.bind("<Return>", lambda e: next_step())

    def add_stock_bulk_dialog(self, selected_category, selected_branch_id):
        dlg = tk.Toplevel(self)
        dlg.title("Add Stock Details")
        dlg.geometry("1000x700")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()

        main_frame = ttk.Frame(dlg, padding="15")
        main_frame.pack(fill="both", expand=True)

        header_frame = ttk.Frame(main_frame)
        header_frame.pack(fill="x", pady=10)
        ttk.Label(header_frame, text="Enter or paste stock details below. Use 'Add Row' to include more items. Columns: Model Name, Serial Tag, Description, Remarks. Serial Tag must be unique across all branches (case-insensitive).", wraplength=950, font=("Segoe UI", 11, "bold"), foreground="#333333").pack()

        tree_frame = ttk.Frame(main_frame)
        tree_frame.pack(fill="both", expand=True, padx=5, pady=5)

        columns = ["Model Name", "Serial Tag", "Description", "Remarks"]
        self.bulk_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=20)
        for col, width in [("Model Name", 250), ("Serial Tag", 200), ("Description", 300), ("Remarks", 250)]:
            self.bulk_tree.heading(col, text=col)
            self.bulk_tree.column(col, width=width, anchor="w")

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.bulk_tree.yview)
        self.bulk_tree.configure(yscrollcommand=vsb.set)

        hsb = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.bulk_tree.xview)
        self.bulk_tree.configure(xscrollcommand=hsb.set)

        self.bulk_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.configure("Treeview", borderwidth=1, relief="solid")

        self.bulk_items = []
        for _ in range(5):
            item_id = self.bulk_tree.insert("", "end", values=["", "", "", ""], tags=("editable",))
            self.bulk_items.append(item_id)

        self.bulk_tree.bind("<Double-1>", self.edit_cell)
        self.bulk_tree.tag_configure("editable", background="#ffffff")

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x", pady=10)
        ttk.Button(btn_frame, text="Add Row", command=self.add_row, style="TButton").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Paste from Clipboard", command=self.paste_from_clipboard, style="TButton").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Save All", command=lambda: self.save_bulk_stock(dlg, selected_category, selected_branch_id), style="TButton").pack(side="right", padx=5)
        ttk.Button(btn_frame, text="Cancel", command=dlg.destroy, style="TButton").pack(side="right", padx=5)

        status_frame = ttk.Frame(main_frame)
        status_frame.pack(fill="x", pady=5)
        self.status_label = ttk.Label(status_frame, text="Ready", font=("Segoe UI", 9), foreground="#666666")
        self.status_label.pack(side="left", padx=5)

        dlg.bind("<Escape>", lambda e: dlg.destroy())

    def add_row(self):
        if len(self.bulk_items) < 50:
            item_id = self.bulk_tree.insert("", "end", values=["", "", "", ""], tags=("editable",))
            self.bulk_items.append(item_id)
            self.status_label.config(text=f"Added row. Total rows: {len(self.bulk_items)}")
        else:
            messagebox.showwarning("Limit Reached", "Maximum 50 rows allowed.", parent=self.winfo_toplevel())

    def edit_cell(self, event):
        item = self.bulk_tree.identify_row(event.y)
        if not item or item not in self.bulk_items:
            return
        column = self.bulk_tree.identify_column(event.x)
        if not column:
            return
        column_index = int(column[1]) - 1
        bbox = self.bulk_tree.bbox(item, column)
        if not bbox:
            return
        current_value = self.bulk_tree.set(item, column_index)
        entry = ttk.Entry(self.bulk_tree)
        entry.place(x=bbox[0], y=bbox[1], width=bbox[2], height=bbox[3])
        entry.insert(0, current_value)
        entry.focus()
        def save_edit(event=None):
            new_value = entry.get().strip().upper()
            self.bulk_tree.set(item, column_index, new_value)
            entry.destroy()
            self.status_label.config(text="Cell edited successfully.")
        entry.bind("<Return>", save_edit)
        entry.bind("<FocusOut>", save_edit)
        entry.bind("<Escape>", lambda e: entry.destroy())

    def paste_from_clipboard(self):
        try:
            data = pd.read_clipboard(sep="\t", header=None)
            for idx, row in enumerate(data.itertuples(index=False)):
                if idx >= len(self.bulk_items):
                    self.add_row()
                    if idx >= 50:
                        break
                values = [str(val).strip().upper() if pd.notna(val) else "" for val in row[:4]]
                self.bulk_tree.set(self.bulk_items[idx], column=0, value=values[0] if len(values) > 0 else "")
                self.bulk_tree.set(self.bulk_items[idx], column=1, value=values[1] if len(values) > 1 else "")
                self.bulk_tree.set(self.bulk_items[idx], column=2, value=values[2] if len(values) > 2 else "")
                self.bulk_tree.set(self.bulk_items[idx], column=3, value=values[3] if len(values) > 3 else "")
            self.status_label.config(text=f"Pasted {min(len(data), 50)} rows successfully.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to paste from clipboard: {str(e)}", parent=self.winfo_toplevel())
            self.status_label.config(text="Paste failed. Check clipboard format.")

    def save_bulk_stock(self, dlg, selected_category, selected_branch_id):
        data = []
        for item in self.bulk_items:
            values = self.bulk_tree.item(item, "values")
            if any(values):
                model_name, serial_tag, description, remarks = [v.strip().upper() if v else None for v in values]
                if not model_name:
                    messagebox.showerror("Error", "Model Name is required for all entries", parent=dlg)
                    return
                data.append((model_name, selected_category, serial_tag, description, remarks, selected_branch_id))
        
        if not data:
            messagebox.showwarning("Warning", "No data to save", parent=dlg)
            return

        cur = self.db.cursor()
        cur.execute("SELECT UPPER(serial_tag) FROM StockPurchases WHERE branch_id = ?", (selected_branch_id,))
        existing_serials = {row[0] for row in cur.fetchall() if row[0]}
        errors = []
        serials = [item[2] for item in data if item[2]]
        if len(serials) != len(set(serials)):
            duplicates = [s for s in set(serials) if serials.count(s) > 1]
            errors.extend([f"Duplicate serial tag within input: {d}" for d in duplicates])
        for serial in serials:
            if serial in existing_serials:
                errors.append(f"Serial tag '{serial}' already exists in branch ID {selected_branch_id}")
        if errors:
            messagebox.showerror("Duplicate Serials", "\n".join(errors), parent=dlg)
            return

        errors = []
        for model_name, category, serial_tag, description, remarks, branch_id in data:
            try:
                self.stock_svc.purchase(model_name, category, serial_tag, description, remarks, branch_id, self.current_user["id"])
                self.audit.log_action("stock_purchase", f"Added stock: {model_name}, Serial: {serial_tag}", self.current_user["id"])
            except ValueError as e:
                errors.append(f"{model_name}: {str(e)}")
        if errors:
            messagebox.showerror("Errors", "\n".join(errors), parent=dlg)
        else:
            messagebox.showinfo("Success", "Stock added successfully", parent=dlg)
            self.status_label.config(text="Stock saved successfully.")
        dlg.destroy()
        self.refresh("instock")

    def edit_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        purchase_id = self._selected_id("instock")
        if not purchase_id:
            return
        vals = None
        for iid in self.tree_instock.get_children():
            if self.tree_instock.item(iid, "values")[0] == str(purchase_id):
                vals = self.tree_instock.item(iid, "values")
                break
        if not vals:
            return
        branches = self.db.list_branches()
        categories = self.inv_svc.get_unique_categories(self.current_user["branch_id"] if not self.is_superadmin else None)
        if self.is_superadmin:
            purchase_id_val, model_name, category, serial_tag, description, remarks, purchase_date, status, request_status, branch = vals
        else:
            purchase_id_val, model_name, category, serial_tag, description, remarks, purchase_date, status, request_status = vals
            branch = self.current_user["branch_name"]
        dlg = tk.Toplevel(self)
        dlg.title("Edit Item")
        dlg.geometry("400x500")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="ID", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e0 = ttk.Entry(f, width=30, font=("Segoe UI", 10))
        e0.grid(row=row, column=1, padx=10, pady=10)
        e0.insert(0, purchase_id)
        e0.configure(state="disabled")
        row += 1
        ttk.Label(f, text="Model Name", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e1 = ttk.Entry(f, width=30, font=("Segoe UI", 10))
        e1.grid(row=row, column=1, padx=10, pady=10)
        e1.insert(0, model_name)
        row += 1
        ttk.Label(f, text="Category", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_category = ttk.Combobox(f, width=27, values=categories, font=("Segoe UI", 10))
        cb_category.grid(row=row, column=1, padx=10, pady=10)
        cb_category.set(category or '')
        row += 1
        ttk.Label(f, text="Serial Tag", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e2 = ttk.Entry(f, width=30, font=("Segoe UI", 10))
        e2.grid(row=row, column=1, padx=10, pady=10)
        e2.insert(0, serial_tag or '')
        row += 1
        ttk.Label(f, text="Description", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e3 = ttk.Entry(f, width=30, font=("Segoe UI", 10))
        e3.grid(row=row, column=1, padx=10, pady=10)
        e3.insert(0, description or '')
        row += 1
        ttk.Label(f, text="Remarks", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        e5 = ttk.Entry(f, width=30, font=("Segoe UI", 10))
        e5.grid(row=row, column=1, padx=10, pady=10)
        e5.insert(0, remarks or '')
        row += 1
        ttk.Label(f, text="Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        lbl_branch = ttk.Label(f, text=branch, font=("Segoe UI", 10))
        lbl_branch.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        row += 1
        e1.focus()
        def save():
            model_name = e1.get().strip().upper()
            category = cb_category.get().strip() or None
            serial_tag = e2.get().strip().upper() or None
            description = e3.get().strip() or None
            remarks = e5.get().strip() or None
            if not model_name:
                messagebox.showerror("Error", "Model Name is required", parent=dlg)
                return
            branch_id = self.current_user["branch_id"] if not self.is_superadmin else next((b[0] for b in branches if b[1] == branch), None)
            if serial_tag:
                cur = self.db.cursor()
                cur.execute("SELECT id FROM StockPurchases WHERE UPPER(serial_tag) = ? AND id != ? AND branch_id = ?", (serial_tag, purchase_id, branch_id))
                if cur.fetchone():
                    messagebox.showerror("Error", f"Serial tag '{serial_tag}' already exists in this branch (Case-insensitive match)", parent=dlg)
                    return
            try:
                self.stock_svc.update(purchase_id, model_name, category, serial_tag, description, remarks, branch_id, user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh("instock")
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save, style="TButton")
        btn_save.grid(row=row, column=0, columnspan=2, pady=15)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def delete_selected_items(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        selected = self.tree_instock.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select items to delete", parent=self)
            return
        if not messagebox.askyesno("Confirm", f"Delete {len(selected)} selected items?", parent=self):
            return
        errors = []
        for item in selected:
            purchase_id = int(self.tree_instock.item(item, "values")[0])
            branch_id = None
            if self.is_superadmin:
                branch = self.tree_instock.item(item, "values")[-1]
                branch_id = next((b[0] for b in self.db.list_branches() if b[1] == branch), None)
                if not branch_id:
                    errors.append(f"Item ID {purchase_id}: Branch '{branch}' not found")
                    continue
            else:
                branch_id = self.current_user["branch_id"]
            try:
                self.stock_svc.delete(purchase_id, branch_id, user_id=self.current_user["id"])
            except ValueError as e:
                errors.append(f"Item ID {purchase_id}: {str(e)}")
        if errors:
            messagebox.showerror("Errors", "\n".join(errors), parent=self)
        self.refresh("instock")

    def select_all_items(self):
        self.tree_instock.selection_set(self.tree_instock.get_children())

    def manage_categories_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        categories = self.inv_svc.get_unique_categories(self.current_user["branch_id"] if not self.is_superadmin else None)
        dlg = tk.Toplevel(self)
        dlg.title("Manage Categories")
        dlg.geometry("450x500")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()

        main_frame = ttk.Frame(dlg, padding="20")
        main_frame.pack(fill="both", expand=True)

        add_frame = ttk.LabelFrame(main_frame, text="Add New Category", padding="10")
        add_frame.pack(fill="x", pady=10)
        ttk.Label(add_frame, text="Category Name:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        e_new = ttk.Entry(add_frame, width=30, font=("Segoe UI", 10))
        e_new.grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(add_frame, text="Add", command=lambda: self.add_category(e_new.get().strip(), dlg, self.current_user["branch_id"] if not self.is_superadmin else None), style="TButton").grid(row=1, column=0, columnspan=2, pady=5)

        list_frame = ttk.LabelFrame(main_frame, text="Existing Categories", padding="10")
        list_frame.pack(fill="both", expand=True, pady=10)
        self.category_tree = ttk.Treeview(list_frame, columns=("category",), show="headings", height=10)
        self.category_tree.heading("category", text="Category")
        self.category_tree.column("category", width=350, anchor="w")
        self.category_tree.pack(fill="both", expand=True)
        scrollbar = ttk.Scrollbar(list_frame, orient="vertical", command=self.category_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.category_tree.configure(yscrollcommand=scrollbar.set)

        for cat in categories:
            self.category_tree.insert("", "end", values=(cat,))

        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill="x", pady=10)
        ttk.Button(btn_frame, text="Edit", command=lambda: self.edit_selected_category(dlg), style="TButton").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Delete", command=lambda: self.delete_selected_category(dlg), style="TButton").pack(side="left", padx=5)
        ttk.Button(btn_frame, text="Close", command=dlg.destroy, style="TButton").pack(side="right", padx=5)

        dlg.bind("<Escape>", lambda e: dlg.destroy())

    def add_category(self, new_name, dlg, branch_id=None):
        if not new_name:
            messagebox.showerror("Error", "Enter a category name", parent=dlg)
            return
        try:
            self.inv_svc.add_category(new_name, branch_id)
            messagebox.showinfo("Success", f"Category '{new_name}' added", parent=dlg)
            dlg.destroy()
            self.refresh("instock")
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=dlg)

    def edit_selected_category(self, dlg):
        sel = self.category_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a category", parent=dlg)
            return
        old_name = self.category_tree.item(sel[0], "values")[0]
        new_name = simpledialog.askstring("Edit Category", "Enter new name:", initialvalue=old_name, parent=dlg)
        if new_name and new_name != old_name:
            branch_id = self.current_user["branch_id"] if not self.is_superadmin else None
            self.inv_svc.update_category(old_name, new_name, branch_id)
            messagebox.showinfo("Success", f"Category updated to '{new_name}'", parent=dlg)
            dlg.destroy()
            self.refresh("instock")

    def delete_selected_category(self, dlg):
        sel = self.category_tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a category", parent=dlg)
            return
        name = self.category_tree.item(sel[0], "values")[0]
        if messagebox.askyesno("Confirm", f"Delete category '{name}'?", parent=dlg):
            branch_id = self.current_user["branch_id"] if not self.is_superadmin else None
            self.inv_svc.delete_category(name, branch_id)
            messagebox.showinfo("Success", f"Category '{name}' deleted", parent=dlg)
            dlg.destroy()
            self.refresh("instock")

    def stock_dispatch_dialog(self):
        if self.current_user["role"] not in ["superadmin", "admin", "moderator"]:
            return
        selected = self.tree_instock.selection()
        if not selected:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return
        purchase_id = int(self.tree_instock.item(selected[0], "values")[0])
        source_branch_id = self.current_user["branch_id"] if not self.is_superadmin else next((b[0] for b in self.db.list_branches() if b[1] == self.tree_instock.item(selected[0], "values")[-1]), None)
        if not source_branch_id:
            messagebox.showerror("Error", "Source branch not found", parent=self)
            return
        branches = self.db.list_branches()
        dlg = tk.Toplevel(self)
        dlg.title("Request Stock Dispatch")
        dlg.geometry("400x300")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        row = 0
        ttk.Label(f, text="Select Destination Branch", font=("Segoe UI", 10)).grid(row=row, column=0, sticky="e", padx=10, pady=10)
        cb_branch = ttk.Combobox(f, width=27, values=[b[1] for b in branches if b[0] != source_branch_id], state="readonly", font=("Segoe UI", 10))
        cb_branch.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        def save():
            if cb_branch.current() == -1:
                messagebox.showerror("Error", "Select a destination branch", parent=dlg)
                return
            dest_branch_id = next((b[0] for b in branches if b[1] == cb_branch.get()), None)
            try:
                self.stock_svc.request_dispatch(purchase_id, source_branch_id, dest_branch_id, self.current_user["id"])
                messagebox.showinfo("Success", "Dispatch request sent for approval", parent=dlg)
                dlg.destroy()
                self.refresh("instock")
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Request Dispatch", command=save, style="TButton")
        btn_save.grid(row=row, column=0, columnspan=2, pady=15)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    # def approve_dispatch_dialog(self):
    #     # Disabled: Use InventoryTab's approve_dispatch_dialog for bulk approvals
    #     pass