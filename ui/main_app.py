import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import pandas as pd
import openpyxl

from database import Database
from services.auth_service import AuthService
from services.inventory_service import InventoryService
from services.employee_service import EmployeeService
from services.assignment_service import AssignmentService
from services.audit_service import AuditService
from services.branch_service import BranchService
from services.stock_service import StockService
from .login_dialog import LoginDialog
from .inventory_tab import InventoryTab
from .employees_tab import EmployeesTab
from .assignments_tab import AssignmentsTab
from .audit_tab import AuditTab
from .users_tab import UsersTab
from .branches_tab import BranchesTab
from .stock_tab import StockTab

class MainApp(tk.Tk):
    def __init__(self, db: Database, auth: AuthService, inv: InventoryService, emp: EmployeeService,
                 asg: AssignmentService, aud: AuditService):
        super().__init__()
        self.title("TCPL Inventory System")
        self.geometry("1200x700")
        self.configure(bg="#f0f0f0")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TButton", font=("Segoe UI", 9), padding=6, background="#0078d4", foreground="white")
        style.map("TButton", background=[("active", "#005a9e")])
        style.configure("TLabel", font=("Segoe UI", 10), background="#f0f0f0", foreground="#333333")
        style.configure("TEntry", font=("Segoe UI", 9), fieldbackground="#ffffff")
        style.configure("TCombobox", font=("Segoe UI", 9), fieldbackground="#ffffff")
        style.configure("TFrame", background="#f0f0f0")
        self.db = db
        self.auth = auth
        self.inv_svc = inv
        self.emp_svc = emp
        self.asg_svc = asg
        self.audit_svc = aud
        self.branch_svc = BranchService(db, aud)
        self.stock_svc = StockService(db, aud)
        self.current_user = None
        self.tab_inv = None
        self.tab_emp = None
        self.tab_asg = None
        self.tab_aud = None
        self.tab_users = None
        self.tab_branches = None
        self.tab_stock = None
        self._login_flow()
        if self.current_user:
            self._create_widgets()

    def _login_flow(self):
        dlg = LoginDialog(self, self.auth)
        if not dlg.user:
            self.destroy()
            return
        self.current_user = dlg.user
        self.audit_svc.log(
            "login", "User", str(self.current_user["id"]), self.current_user["id"],
            f"user={self.current_user['username']}"
        )

    def _create_widgets(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=10, pady=10)
        ttk.Label(bar, text=f"Logged in: {self.current_user['username']} ({self.current_user['role']}) - Branch: {self.current_user['branch_name']}",
                  font=("Segoe UI", 10, "bold")).pack(side="left", padx=10)
        ttk.Button(bar, text="Import Excel", command=self._import_excel).pack(side="right", padx=8)
        ttk.Button(bar, text="Change Password", command=self._change_password).pack(side="right", padx=8)
        ttk.Button(bar, text="Logout", command=self._logout).pack(side="right")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=10, pady=10)

        self.tab_inv = InventoryTab(nb, self.inv_svc, self.audit_svc, self.current_user, self.db, self.stock_svc)  # Added db and stock_svc
        nb.add(self.tab_inv, text="Inventory")

        self.tab_asg = AssignmentsTab(nb, self.inv_svc, self.emp_svc, self.asg_svc, self.current_user, self.db)
        nb.add(self.tab_asg, text="Assignments")

        self.tab_emp = EmployeesTab(nb, self.emp_svc, self.current_user, self.db)
        nb.add(self.tab_emp, text="Employees")

        self.tab_stock = StockTab(nb, self.stock_svc, self.audit_svc, self.current_user, self.db)
        nb.add(self.tab_stock, text="Stock Purchasing")

        if self.current_user["role"] == "superadmin":
            self.tab_users = UsersTab(nb, self.auth, self.current_user, self.db)
            nb.add(self.tab_users, text="Users")

            self.tab_branches = BranchesTab(nb, self.branch_svc, self.current_user)
            nb.add(self.tab_branches, text="Branches")

        self.tab_aud = AuditTab(nb, self.audit_svc)
        nb.add(self.tab_aud, text="Audit Log")

    def _change_password(self):
        new = simpledialog.askstring("Change Password", "Enter new password:", show="*", parent=self)
        if not new:
            return
        try:
            self.auth.set_password(self.current_user["id"], new)
            messagebox.showinfo("Success", "Password updated.", parent=self)
            self.audit_svc.log("change_password", "User", str(self.current_user["id"]), self.current_user["id"], "Password updated")
        except Exception as e:
            messagebox.showerror("Error", str(e), parent=self)

    def _logout(self):
        if messagebox.askyesno("Confirm", "Log out?", parent=self):
            self.audit_svc.log("logout", "User", str(self.current_user["id"]), self.current_user["id"],
                               f"user={self.current_user['username']}")
            self.destroy()

    def _import_excel(self):
        file = filedialog.askopenfilename(filetypes=[("Excel files", "*.xlsx")])
        if not file:
            return
        try:
            df = pd.read_excel(file, sheet_name="Assigned Equipment")
            df = df.dropna(subset=['Laptop Serial #'], thresh=1)
            df['S/No'] = df['S/No'].astype(str)
            df = df[~df['S/No'].str.contains(
                'Assigned|In Stock|Faulty|Repairing|TOTAL|Dead|Move|Headsets|Mouse|Battery|Charger|Adapter|shadowing|Floor|Shadowing|LP|Total|Employee Id',
                na=False, regex=True)]
            imported = 0
            cur = self.db.cursor()
            branches = {name: bid for bid, name in self.db.list_branches()}
            for _, row in df.iterrows():
                serial = row['Laptop Serial #'] if pd.notna(row['Laptop Serial #']) else None
                if not serial:
                    continue
                asset_no = str(row['S/No']) if pd.notna(row['S/No']) else None
                if not asset_no:
                    continue
                model = row['Laptop Model/Charger'] if pd.notna(row['Laptop Model/Charger']) else 'Unknown'
                status = row['Status'].lower().replace(' ', '_').replace('to_mgmt', '') if pd.notna(row['Status']) else 'available'
                if status not in ['available', 'assigned', 'retired', 'repairing', 'in_stock', 'faulty', 'dead']:
                    status = 'available'
                remarks = row['Remarks '] if pd.notna(row['Remarks ']) else None
                branch_name = row.get('Branch', 'Karachi')  # Assume column for branch if present
                branch_id = branches.get(branch_name)
                if not branch_id:
                    continue  # Skip if branch not found
                cur.execute("SELECT asset_no FROM Items WHERE asset_no = ? AND branch_id = ?", (asset_no, branch_id))
                item_row = cur.fetchone()
                item_asset_no = asset_no if item_row else self.inv_svc.create(
                    asset_no, model, 'Laptop', serial, remarks=remarks, branch_id=branch_id, user_id=self.current_user["id"])
                if item_row:
                    self.inv_svc.update(asset_no, model, 'Laptop', serial, status, remarks, branch_id, self.current_user["id"])

                emp_id_str = str(int(row['Employee Id'])) if pd.notna(row['Employee Id']) else None
                name = row['Name'] if pd.notna(row['Name']) else None
                campaign = row['Campaign'] if pd.notna(row['Campaign']) else None
                working_from = row['Working From'] if pd.notna(row['Working From']) else 'OFFICE'
                if name:
                    cur.execute("SELECT id FROM Employees WHERE employee_id = ? OR name = ?", (emp_id_str, name))
                    emp_row = cur.fetchone()
                    emp_id = emp_row[0] if emp_row else self.emp_svc.create(
                        name, None, campaign, emp_id_str, working_from, branch_id=branch_id, user_id=self.current_user["id"])
                    if emp_row:
                        self.emp_svc.update(emp_id, name, None, campaign, emp_id_str, working_from, True,
                                            user_id=self.current_user["id"])

                    if status == 'assigned':
                        cur.execute("SELECT id FROM Assignments WHERE item_asset_no = ? AND branch_id = ? AND returned_at IS NULL", (asset_no, branch_id))
                        if not cur.fetchone():
                            assign_by = row['Assign by '] if pd.notna(row['Assign by ']) else self.current_user['username']
                            headset = row['Headset'] if pd.notna(row['Headset']) else None
                            adapter = row['Headset adapter'] if pd.notna(row['Headset adapter']) else None
                            mouse = row['Mouse '] if pd.notna(row['Mouse ']) else None
                            self.asg_svc.assign(asset_no, emp_id, assign_by, headset, adapter, mouse,
                                                self.current_user["id"])
                            imported += 1
            messagebox.showinfo("Import Complete", f"Imported/Updated {imported} assignments successfully.")
            if self.tab_inv:
                self.tab_inv.refresh()
            if self.tab_emp:
                self.tab_emp.refresh()
            if self.tab_asg:
                self.tab_asg.refresh()
            if self.tab_aud:
                self.tab_aud.refresh()
            if self.tab_users:
                self.tab_users.refresh()
        except Exception as e:
            messagebox.showerror("Import Error", str(e))