import tkinter as tk
from tkinter import messagebox
from services.branch_service import BranchService

from config import DB_CONFIG
from database import Database
from schema import bootstrap
from services.audit_service import AuditService
from services.auth_service import AuthService
from services.employee_service import EmployeeService
from services.inventory_service import InventoryService
from services.assignment_service import AssignmentService
from ui.main_app import MainApp
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))


def main():
    db = Database(DB_CONFIG)
    try:
        bootstrap(db)
        audit = AuditService(db)
        auth = AuthService(db)
        emp = EmployeeService(db, audit)
        inv = InventoryService(db, audit)
        asg = AssignmentService(db, audit)
        app = MainApp(db, auth, inv, emp, asg, audit)
        app.mainloop()
    except Exception as e:
        messagebox.showerror("Startup Error", f"Application failed to start: {str(e)}")
    finally:
        db.close()

if __name__ == "__main__":
    main()