from database import Database
from .audit_service import AuditService

class AssignmentService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def current_assignments(self, branch_filter=None, search=None, emp_id=None, model_name=None, serial_tag=None, start_date=None, end_date=None, limit=None, offset=0):
        cur = self.db.cursor()
        query = """
            SELECT A.id, I.model_name, I.serial_tag, E.name, A.assigned_at, A.assign_by, A.headset, A.headset_adapter, A.mouse, E.dept, E.working_from, I.remarks, B.name AS branch
            FROM Assignments A
            JOIN Items I ON I.asset_no = A.item_asset_no AND I.branch_id = A.branch_id
            JOIN Employees E ON E.id = A.employee_id
            JOIN Branches B ON B.id = A.branch_id
            WHERE A.returned_at IS NULL
        """
        params = []
        conditions = []

        if branch_filter:
            conditions.append("A.branch_id = ?")
            params.append(branch_filter)

        if search:
            like = f"%{search}%"
            conditions.append("(I.model_name LIKE ? OR I.serial_tag LIKE ? OR E.name LIKE ? OR E.dept LIKE ? OR I.remarks LIKE ? OR I.asset_no LIKE ?)")
            params.extend([like] * 6)
        if emp_id:
            conditions.append("E.id = ?")
            params.append(emp_id)
        if model_name:
            conditions.append("I.model_name LIKE ?")
            params.append(f"%{model_name}%")
        if serial_tag:
            conditions.append("I.serial_tag LIKE ?")
            params.append(f"%{serial_tag}%")
        if start_date:
            conditions.append("A.assigned_at >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("A.assigned_at <= ?")
            params.append(end_date)

        if conditions:
            query += " AND " + " AND ".join(conditions)
        query += " ORDER BY A.assigned_at DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_current_count(self, branch_filter=None, search=None, emp_id=None, model_name=None, serial_tag=None, start_date=None, end_date=None):
        cur = self.db.cursor()
        query = """
            SELECT COUNT(*)
            FROM Assignments A
            JOIN Items I ON I.asset_no = A.item_asset_no AND I.branch_id = A.branch_id
            JOIN Employees E ON E.id = A.employee_id
            WHERE A.returned_at IS NULL
        """
        params = []
        conditions = []

        if branch_filter:
            conditions.append("A.branch_id = ?")
            params.append(branch_filter)

        if search:
            like = f"%{search}%"
            conditions.append("(I.model_name LIKE ? OR I.serial_tag LIKE ? OR E.name LIKE ? OR E.dept LIKE ? OR I.remarks LIKE ? OR I.asset_no LIKE ?)")
            params.extend([like] * 6)
        if emp_id:
            conditions.append("E.id = ?")
            params.append(emp_id)
        if model_name:
            conditions.append("I.model_name LIKE ?")
            params.append(f"%{model_name}%")
        if serial_tag:
            conditions.append("I.serial_tag LIKE ?")
            params.append(f"%{serial_tag}%")
        if start_date:
            conditions.append("A.assigned_at >= ?")
            params.append(start_date)
        if end_date:
            conditions.append("A.assigned_at <= ?")
            params.append(end_date)

        if conditions:
            query += " AND " + " AND ".join(conditions)
        cur.execute(query, tuple(params))
        return cur.fetchone()[0]

    def history(self, branch_filter=None, limit=200):
        cur = self.db.cursor()
        query = """
            SELECT TOP (?) A.id, I.model_name, I.serial_tag, E.name, A.assigned_at, A.returned_at, A.assign_by, A.headset, A.headset_adapter, A.mouse, E.dept, E.working_from, I.remarks, B.name AS branch
            FROM Assignments A
            JOIN Items I ON I.asset_no = A.item_asset_no AND I.branch_id = A.branch_id
            JOIN Employees E ON E.id = A.employee_id
            JOIN Branches B ON B.id = A.branch_id
        """
        params = [limit]
        if branch_filter:
            query += " WHERE A.branch_id = ?"
            params.insert(0, branch_filter)
        query += " ORDER BY A.assigned_at DESC"
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def assign(self, item_asset_no, employee_id, assign_by=None, headset=None, headset_adapter=None, mouse=None, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT branch_id FROM Employees WHERE id=?", (employee_id,))
        emp_branch = cur.fetchone()
        if not emp_branch:
            raise ValueError("Employee not found")
        emp_branch = emp_branch[0]
        cur.execute("SELECT branch_id FROM Items WHERE asset_no=? AND branch_id=?", (item_asset_no, emp_branch))
        item_branch = cur.fetchone()
        if not item_branch:
            raise ValueError("Item not found in this branch")
        try:
            cur.execute("INSERT INTO Assignments(item_asset_no, employee_id, assign_by, headset, headset_adapter, mouse, branch_id) VALUES(?,?,?,?,?,?,?)",
                        (item_asset_no, employee_id, assign_by, headset, headset_adapter, mouse, emp_branch))
            cur.execute("UPDATE Items SET status='assigned' WHERE asset_no=? AND branch_id=?", (item_asset_no, emp_branch))
            self.db.commit()
            self.audit.log("assign", "Item", item_asset_no, user_id,
                           f"to employee={employee_id},assign_by={assign_by},headset={headset},adapter={headset_adapter},mouse={mouse},branch_id={emp_branch}")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to assign item: {str(e)}")

    def return_item(self, assignment_id, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT item_asset_no, branch_id FROM Assignments WHERE id=? AND returned_at IS NULL", (assignment_id,))
        row = cur.fetchone()
        if not row:
            raise ValueError("Assignment not found or already returned")
        item_asset_no, branch_id = row
        try:
            cur.execute("UPDATE Assignments SET returned_at=SYSUTCDATETIME() WHERE id=?", (assignment_id,))
            cur.execute("UPDATE Items SET status='available' WHERE asset_no=? AND branch_id=?", (item_asset_no, branch_id))
            self.db.commit()
            self.audit.log("return", "Item", item_asset_no, user_id, f"assignment={assignment_id}")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to return item: {str(e)}")