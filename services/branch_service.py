from database import Database
from .audit_service import AuditService
import pyodbc

class BranchService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def list(self):
        cur = self.db.cursor()
        cur.execute("SELECT id, name FROM Branches ORDER BY name")
        return cur.fetchall()

    def create(self, name, user_id=None):
        cur = self.db.cursor()
        try:
            cur.execute("INSERT INTO Branches(name) OUTPUT INSERTED.id VALUES(?)", (name,))
            bid = cur.fetchone()[0]
            self.db.commit()
            self.audit.log("create", "Branch", str(bid), user_id, f"name={name}")
            return bid
        except pyodbc.IntegrityError:
            self.db.rollback()
            raise ValueError("Branch name already exists")

    def update(self, branch_id, name, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT name FROM Branches WHERE id=?", (branch_id,))
        old = cur.fetchone()[0]
        try:
            cur.execute("UPDATE Branches SET name=? WHERE id=?", (name, branch_id))
            self.db.commit()
            details = f"old: {old}; new: {name}"
            self.audit.log("update", "Branch", str(branch_id), user_id, details)
        except pyodbc.IntegrityError:
            self.db.rollback()
            raise ValueError("Branch name already exists")

    def delete(self, branch_id, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT COUNT(*) FROM Employees WHERE branch_id=?", (branch_id,))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete branch with employees")
        cur.execute("SELECT COUNT(*) FROM Items WHERE branch_id=?", (branch_id,))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete branch with items")
        cur.execute("SELECT COUNT(*) FROM Assignments WHERE branch_id=?", (branch_id,))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete branch with assignments")
        cur.execute("SELECT COUNT(*) FROM Users WHERE branch_id=?", (branch_id,))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete branch with users")
        cur.execute("DELETE FROM Branches WHERE id=?", (branch_id,))
        self.db.commit()
        self.audit.log("delete", "Branch", str(branch_id), user_id, None)