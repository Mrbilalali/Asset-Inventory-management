import tkinter as tk
from tkinter import ttk, messagebox

from services.branch_service import BranchService

class BranchesTab(ttk.Frame):
    def __init__(self, master, branch_svc: BranchService, current_user):
        super().__init__(master)
        self.branch_svc = branch_svc
        self.current_user = current_user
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
        ttk.Button(top, text="Delete", command=self.delete_branch).pack(side="left")

        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.tree = ttk.Treeview(frame, columns=("id", "name"), show="headings")
        self.tree.heading("id", text="ID", command=lambda: self.sort_column("id", False))
        self.tree.column("id", width=60, anchor="w")
        self.tree.heading("name", text="NAME", command=lambda: self.sort_column("name", False))
        self.tree.column("name", width=200, anchor="w")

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

    def refresh(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        rows = self.branch_svc.list()
        for idx, r in enumerate(rows):
            tag = 'evenrow' if idx % 2 == 0 else 'oddrow'
            self.tree.insert("", "end", values=(r[0], r[1]), tags=(tag,))

    def _selected_id(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Select", "Please select a row", parent=self)
            return None
        return int(self.tree.item(sel[0], "values")[0])

    def add_dialog(self):
        dlg = tk.Toplevel(self)
        dlg.title("Add Branch")
        dlg.geometry("300x150")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        ttk.Label(f, text="Name", font=("Segoe UI", 10)).grid(row=0, column=0, sticky="e", padx=10, pady=10)
        e_name = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_name.grid(row=0, column=1, padx=10, pady=10)
        e_name.focus()
        def save():
            name = e_name.get().strip()
            if not name:
                messagebox.showerror("Error", "Name required", parent=dlg)
                return
            try:
                self.branch_svc.create(name, user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=1, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def edit_dialog(self):
        branch_id = self._selected_id()
        if not branch_id:
            return
        vals = None
        for iid in self.tree.get_children():
            if int(self.tree.item(iid, "values")[0]) == branch_id:
                vals = self.tree.item(iid, "values")
                break
        if not vals:
            return
        _, name = vals
        dlg = tk.Toplevel(self)
        dlg.title("Edit Branch")
        dlg.geometry("300x150")
        dlg.configure(bg="#f0f0f0")
        dlg.transient(self)
        dlg.grab_set()
        f = ttk.Frame(dlg)
        f.pack(padx=20, pady=20, fill="both")
        ttk.Label(f, text="Name", font=("Segoe UI", 10)).grid(row=0, column=0, sticky="e", padx=10, pady=10)
        e_name = ttk.Entry(f, width=30, font=("Segoe UI", 9))
        e_name.grid(row=0, column=1, padx=10, pady=10)
        e_name.insert(0, name)
        e_name.focus()
        def save():
            new_name = e_name.get().strip()
            if not new_name:
                messagebox.showerror("Error", "Name required", parent=dlg)
                return
            try:
                self.branch_svc.update(branch_id, new_name, user_id=self.current_user["id"])
                dlg.destroy()
                self.refresh()
            except ValueError as e:
                messagebox.showerror("Error", str(e), parent=dlg)
        btn_save = ttk.Button(f, text="Save", command=save)
        btn_save.grid(row=1, column=0, columnspan=2, pady=10)
        f.bind("<Return>", lambda e: save())
        f.bind("<Escape>", lambda e: dlg.destroy())

    def delete_branch(self):
        branch_id = self._selected_id()
        if not branch_id:
            return
        branch_name = next((self.tree.item(iid, "values")[1] for iid in self.tree.get_children()
                            if int(self.tree.item(iid, "values")[0]) == branch_id), "Branch")
        if not messagebox.askyesno("Confirm", f"Delete branch '{branch_name}'?", parent=self):
            return
        try:
            self.branch_svc.delete(branch_id, user_id=self.current_user["id"])
            self.refresh()
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self)