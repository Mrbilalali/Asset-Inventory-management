from database import Database
from .audit_service import AuditService
import pyodbc

class EmployeeService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def list(self, branch_filter=None, limit=None, offset=0):
        cur = self.db.cursor()
        query = """
            SELECT E.id, E.employee_id, E.name, E.email, E.dept, E.working_from, E.is_active, B.name as branch
            FROM Employees E JOIN Branches B ON B.id = E.branch_id
        """
        params = []
        if branch_filter:
            query += " WHERE E.branch_id = ?"
            params.append(branch_filter)
        query += " ORDER BY E.id DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_count(self, branch_filter=None):
        cur = self.db.cursor()
        query = "SELECT COUNT(*) FROM Employees E"
        params = []
        if branch_filter:
            query += " WHERE E.branch_id = ?"
            params.append(branch_filter)
        cur.execute(query, tuple(params))
        return cur.fetchone()[0]

    def create(self, name, email=None, dept=None, employee_id=None, working_from='OFFICE', branch_id=None, user_id=None):
        if branch_id is None:
            raise ValueError("Branch is required")
        cur = self.db.cursor()
        try:
            cur.execute("INSERT INTO Employees(name, email, dept, employee_id, working_from, branch_id) OUTPUT INSERTED.id VALUES(?,?,?,?,?,?)",
                        (name, email, dept, employee_id, working_from, branch_id))
            eid = cur.fetchone()[0]
            self.db.commit()
            if eid is not None:
                self.audit.log("create", "Employee", str(eid), user_id,
                               f"name={name},employee_id={employee_id},dept={dept},working_from={working_from},branch_id={branch_id}")
            else:
                raise ValueError("Failed to retrieve employee ID after insert")
            return eid
        except pyodbc.IntegrityError:
            self.db.rollback()
            raise ValueError("Employee ID already exists")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to create employee: {str(e)}")

    def update(self, emp_id, name, email, dept, employee_id, working_from, is_active=True, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT name, email, dept, employee_id, working_from, is_active, branch_id FROM Employees WHERE id=?", (emp_id,))
        old = cur.fetchone()
        try:
            cur.execute("UPDATE Employees SET name=?, email=?, dept=?, employee_id=?, working_from=?, is_active=? WHERE id=?",
                        (name, email, dept, employee_id, working_from, 1 if is_active else 0, emp_id))
            self.db.commit()
            details = f"old: name={old[0]},email={old[1]},dept={old[2]},employee_id={old[3]},working_from={old[4]},active={old[5]}; " \
                      f"new: name={name},email={email},dept={dept},employee_id={employee_id},working_from={working_from},active={is_active}"
            self.audit.log("update", "Employee", str(emp_id), user_id, details)
        except pyodbc.IntegrityError:
            self.db.rollback()
            raise ValueError("Employee ID already exists")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to update employee: {str(e)}")

    def delete(self, emp_id, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT COUNT(*) FROM Assignments WHERE employee_id=? AND returned_at IS NULL", (emp_id,))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete employee with active assignments")
        cur.execute("DELETE FROM Employees WHERE id=?", (emp_id,))
        self.db.commit()
        self.audit.log("delete", "Employee", str(emp_id), user_id, None)