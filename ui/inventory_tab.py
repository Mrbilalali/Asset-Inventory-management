import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import csv
import pyodbc

from services.inventory_service import InventoryService
from services.stock_service import StockService
from services.audit_service import AuditService
from database import Database
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class InventoryTab(ttk.Frame):
    def __init__(self, master, inv_svc: InventoryService, audit: AuditService, current_user, db: Database, stock_svc: StockService = None):
        super().__init__(master)
        self.inv_svc = inv_svc
        self.stock_svc = stock_svc
        self.audit = audit
        self.current_user = current_user
        self.db = db
        self.is_superadmin = self.current_user["role"] == "superadmin"
        self.current_page = 0
        self.limit = 30
        self.create_widgets()
        self.refresh()

    def create_widgets(self):
        style = ttk.Style()
        style.theme_use("clam")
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

        top = ttk.Frame(self, style="TFrame")
        top.pack(fill="x", padx=10, pady=10)
        ttk.Label(top, text="Search").pack(side="left")
        self.ent_search = ttk.Entry(top, width=30)
        self.ent_search.pack(side="left", padx=10)
        self.ent_search.bind("<Return>", lambda e: self.refresh())
        ttk.Button(top, text="Find", command=self.refresh).pack(side="left")
        ttk.Button(top, text="Export CSV", command=self.export_csv).pack(side="left", padx=10)
        if self.is_superadmin or self.current_user["role"] == "admin":
            if self.stock_svc:
                ttk.Button(top, text="Request Dispatch", command=self.request_dispatch_dialog).pack(side="left", padx=5)
                ttk.Button(top, text="Approve Pending", command=self.approve_dispatch_dialog).pack(side="left", padx=5)
            else:
                logger.warning("stock_svc is None, Approve Pending button disabled")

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

        columns = ("id", "asset_no", "model_name", "category", "serial_tag", "description", "remarks", "branch")
        self.tree = ttk.Treeview(frame, columns=columns, show="headings")
        for c, w, t in [("id", 50, "ID"), ("asset_no", 100, "ASSET NO"), ("model_name", 180, "MODEL NAME"),
                        ("category", 120, "CATEGORY"), ("serial_tag", 150, "SERIAL TAG"), ("description", 200, "DESCRIPTION"),
                        ("remarks", 200, "REMARKS"), ("branch", 100, "BRANCH")]:
            self.tree.heading(c, text=t, command=lambda _c=c: self.sort_column(_c, False))
            self.tree.column(c, width=w, anchor="w")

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
                if isinstance(btn, ttk.Button) and btn["text"] in ("Export CSV", "Request Dispatch", "Approve Pending"):
                    btn.state(["disabled"])

    def sort_column(self, col, reverse):
        items = [(self.tree.set(k, col), k) for k in self.tree.get_children("")]
        if col == "asset_no":
            try:
                items.sort(key=lambda x: int(x[0].replace("SP-", "")), reverse=reverse)
            except ValueError:
                items.sort(reverse=reverse)
        elif col == "id":
            try:
                items.sort(key=lambda x: int(x[0]), reverse=reverse)
            except ValueError:
                items.sort(reverse=reverse)
        else:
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
        search = self.ent_search.get().strip()
        branch_filter = self.current_user["branch_id"] if self.current_user["branch_id"] else None
        limit = self.limit
        offset = self.current_page * limit
        for i in self.tree.get_children():
            self.tree.delete(i)
        rows = self.inv_svc.list(branch_filter=branch_filter, search=search if search else None, limit=limit, offset=offset)
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            values = (r[0], r[1], r[2], r[3], r[4], r[5] if r[5] else '', r[6] if r[6] else '', r[7] if r[7] else '')
            self.tree.insert("", "end", values=values, tags=(tag,))
        total = self.inv_svc.get_count(branch_filter=branch_filter, search=search if search else None)
        self.total_pages = (total // limit) + (1 if total % limit else 0) if total > 0 else 1
        self.lbl_page['text'] = f"Page {self.current_page + 1} of {self.total_pages}"
        self.btn_prev.state(["!disabled"] if self.current_page > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if self.current_page < self.total_pages - 1 else ["disabled"])

    def _selected_asset_no(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return None
        return self.tree.item(sel[0], "values")[1]  # Return asset_no

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not file_path:
            return
        headers = ["ID", "Asset No", "Model Name", "Category", "Serial Tag", "Description", "Remarks", "Branch"]
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in self.tree.get_children():
                writer.writerow(self.tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)

    def request_dispatch_dialog(self):
        if not self.stock_svc or self.current_user["role"] not in ["superadmin", "admin"]:
            logger.debug(f"Request dispatch blocked: stock_svc={self.stock_svc}, role={self.current_user['role']}")
            return
        asset_no = self._selected_asset_no()
        if not asset_no:
            return
        branches = self.db.list_branches()
        current_branch_id = self.current_user["branch_id"]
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
        cb_branch = ttk.Combobox(f, width=27, values=[b[1] for b in branches if b[0] != current_branch_id], state="readonly", font=("Segoe UI", 10))
        cb_branch.grid(row=row, column=1, padx=10, pady=10)
        row += 1
        def save():
            if cb_branch.current() == -1:
                messagebox.showerror("Error", "Select a destination branch", parent=dlg)
                return
            dest_branch_id = next((b[0] for b in branches if b[1] == cb_branch.get()), None)
            cur = self.db.cursor()
            logger.debug(f"Querying Items for asset_no={asset_no}, branch_id={current_branch_id}")
            cur.execute("SELECT stock_purchase_id, branch_id FROM Items WHERE asset_no = ? AND branch_id = ?", (asset_no, current_branch_id))
            row = cur.fetchone()
            if not row:
                messagebox.showerror("Error", f"Item not found in current branch (branch_id={current_branch_id}) for asset_no={asset_no}", parent=dlg)
                return
            stock_purchase_id, item_branch_id = row
            if not stock_purchase_id:
                messagebox.showerror("Error", f"Item (asset_no={asset_no}) has no linked stock_purchase_id. Please link it to a StockPurchase record.", parent=dlg)
                return
            logger.debug(f"Request dispatch: asset_no={asset_no}, stock_purchase_id={stock_purchase_id}, current_branch_id={current_branch_id}, item_branch_id={item_branch_id}, dest_branch_id={dest_branch_id}")
            if item_branch_id != current_branch_id:
                messagebox.showerror("Error", f"Item branch_id ({item_branch_id}) does not match current branch_id ({current_branch_id})", parent=dlg)
                return
            cur.execute("SELECT status FROM StockPurchases WHERE id = ? AND branch_id = ?", (stock_purchase_id, current_branch_id))
            stock_row = cur.fetchone()
            if not stock_row or stock_row[0] != 'instock':
                messagebox.showerror("Error", f"Item with stock_purchase_id={stock_purchase_id} is not available for dispatch (status={stock_row[0] if stock_row else 'not found'})", parent=dlg)
                return
            try:
                self.stock_svc.request_dispatch(stock_purchase_id, current_branch_id, dest_branch_id, self.current_user["id"])
                messagebox.showinfo("Success", "Dispatch request sent for approval", parent=dlg)
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Request Dispatch", command=save, style="TButton")
        btn_save.grid(row=row, column=0, columnspan=2, pady=15)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def approve_dispatch_dialog(self):
        if not self.stock_svc:
            logger.error("Cannot open approve dialog: stock_svc is None")
            messagebox.showerror("Error", "Stock service is unavailable", parent=self)
            return
        if self.current_user["role"] not in ["superadmin", "admin"]:
            logger.error(f"Cannot open approve dialog: user role {self.current_user['role']} lacks permission")
            messagebox.showerror("Error", "You do not have permission to approve dispatches", parent=self)
            return
        branch_id = self.current_user.get("branch_id")
        if not branch_id:
            logger.error("No branch_id found in current_user")
            messagebox.showerror("Error", "User branch ID is missing", parent=self)
            return
        cur = self.db.cursor()
        try:
            logger.debug(f"Fetching pending dispatches for branch_id={branch_id}")
            cur.execute("SELECT sp.id, sp.model_name, sp.serial_tag, sp.branch_id, sp.destination_branch_id, b.name AS dest_branch "
                        "FROM StockPurchases sp "
                        "JOIN Branches b ON b.id = sp.destination_branch_id "
                        "WHERE sp.request_status = 'pending' AND sp.destination_branch_id = ?",
                        (branch_id,))
            pending = cur.fetchall()
            logger.debug(f"Found {len(pending)} pending dispatches for branch {branch_id}: {pending}")
            pending_dict = {p[0]: p[3] for p in pending}  # p[0] = id, p[3] = sp.branch_id (source_branch_id)
            if not pending:
                messagebox.showinfo("No Pending", "No pending dispatch requests for your branch.", parent=self)
                return
            dlg = tk.Toplevel(self)
            dlg.title("Approve Pending Dispatches")
            dlg.geometry("600x400")
            dlg.configure(bg="#f0f0f0")
            dlg.transient(self)
            dlg.grab_set()
            f = ttk.Frame(dlg)
            f.pack(padx=20, pady=20, fill="both")
            row = 0
            ttk.Label(f, text=f"Pending dispatch requests for {self.current_user.get('branch_name', 'your branch')}:",
                      font=("Segoe UI", 10, "bold")).grid(row=row, column=0, columnspan=2, pady=10)
            row += 1
            columns = ("id", "model_name", "serial_tag", "dest_branch")
            self.pending_tree = ttk.Treeview(f, columns=columns, show="headings", height=10, selectmode="extended")
            for c, w in [("id", 50), ("model_name", 180), ("serial_tag", 150), ("dest_branch", 150)]:
                self.pending_tree.heading(c, text=c.upper())
                self.pending_tree.column(c, width=w, anchor="w")
            self.pending_tree.grid(row=row, column=0, columnspan=2, sticky="nsew")
            for p_id, m_name, s_tag, source_id, dest_id, dest_name in pending:
                self.pending_tree.insert("", "end", values=(p_id, m_name or '', s_tag or '', dest_name or ''))
            row += 1

            def approve_selected():
                selected = self.pending_tree.selection()
                if not selected:
                    messagebox.showwarning("Select", "Please select at least one item to approve", parent=dlg)
                    return
                for item in selected:
                    p_id = int(self.pending_tree.item(item, "values")[0])
                    source_id = pending_dict[p_id]
                    try:
                        logger.debug(f"Approving dispatch for stock_purchase_id={p_id}, source_id={source_id}, branch_id={self.current_user['branch_id']}")
                        self.stock_svc.approve_dispatch(p_id, source_id, self.current_user["id"], dest_branch_id=self.current_user["branch_id"])
                        logger.info(f"Approved dispatch for stock_purchase_id: {p_id}")
                    except ValueError as e:
                        logger.error(f"Failed to approve {p_id}: {str(e)}")
                        messagebox.showerror("Error", f"Failed to approve {p_id}: {str(e)}", parent=dlg)
                messagebox.showinfo("Success", "Selected dispatches approved. The items should now appear in your inventory.", parent=dlg)
                dlg.destroy()
                self.refresh()

            def reject_selected():
                selected = self.pending_tree.selection()
                if not selected:
                    messagebox.showwarning("Select", "Please select at least one item to reject", parent=dlg)
                    return
                for item in selected:
                    p_id = int(self.pending_tree.item(item, "values")[0])
                    source_id = pending_dict[p_id]
                    try:
                        logger.debug(f"Rejecting dispatch for stock_purchase_id={p_id}, source_id={source_id}, branch_id={self.current_user['branch_id']}")
                        self.stock_svc.reject_dispatch(p_id, source_id, self.current_user["id"])
                        logger.info(f"Rejected dispatch for stock_purchase_id: {p_id}")
                    except ValueError as e:
                        logger.error(f"Failed to reject {p_id}: {str(e)}")
                        messagebox.showerror("Error", f"Failed to reject {p_id}: {str(e)}", parent=dlg)
                messagebox.showinfo("Success", "Selected dispatches rejected", parent=dlg)
                dlg.destroy()
                self.refresh()

            ttk.Button(f, text="Approve Selected", command=approve_selected, style="TButton").grid(row=row, column=0, padx=5, pady=10)
            ttk.Button(f, text="Reject Selected", command=reject_selected, style="TButton").grid(row=row, column=1, padx=5, pady=10)
            f.bind("<Escape>", lambda e: dlg.destroy())
        except pyodbc.Error as e:
            logger.error(f"Database error fetching pending dispatches for branch_id={branch_id}: {str(e)}")
            messagebox.showerror("Database Error", f"Failed to fetch pending dispatches: {str(e)}", parent=self)
        except Exception as e:
            logger.error(f"Unexpected error in approve dialog for branch_id={branch_id}: {str(e)}")
            messagebox.showerror("Error", f"Unexpected error: {str(e)}", parent=self)