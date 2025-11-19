from tkinter import ttk, messagebox, filedialog
import csv

from services.audit_service import AuditService

class AuditTab(ttk.Frame):
    def __init__(self, master, audit: AuditService):
        super().__init__(master)
        self.audit = audit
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
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="left")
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

        self.tree = ttk.Treeview(frame, columns=("id", "action", "entity", "entity_id", "details", "user_id", "created_at"),
                                 show="headings")
        for c, w in [("id", 70), ("action", 100), ("entity", 100), ("entity_id", 80), ("details", 300),
                     ("user_id", 80), ("created_at", 160)]:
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
        limit = self.limit
        offset = self.current_page * limit
        for i in self.tree.get_children():
            self.tree.delete(i)
        rows = self.audit.list(limit=limit, offset=offset)
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            self.tree.insert("", "end", values=(r[0], r[1], r[2], r[3] or '', r[4] or '', r[5] or '', r[6]), tags=(tag,))
        total = self.audit.get_count()
        self.total_pages = (total // limit) + (1 if total % limit else 0) if total > 0 else 1
        self.lbl_page['text'] = f"Page {self.current_page + 1} of {self.total_pages}"
        self.btn_prev.state(["!disabled"] if self.current_page > 0 else ["disabled"])
        self.btn_next.state(["!disabled"] if self.current_page < self.total_pages - 1 else ["disabled"])

    def export_csv(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not file_path:
            return
        with open(file_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["ID", "Action", "Entity", "Entity ID", "Details", "User ID", "Created At"])
            for item in self.tree.get_children():
                writer.writerow(self.tree.item(item, "values"))
        messagebox.showinfo("Success", "Data exported to CSV", parent=self)