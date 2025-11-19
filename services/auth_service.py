from database import Database
from utils import sha256_hex
import pyodbc

class AuthService:
    def __init__(self, db: Database):
        self.db = db

    def login(self, username, password):
        cur = self.db.cursor()
        cur.execute("""
            SELECT U.id, U.username, U.password_hash, R.name as role, U.is_active, U.branch_id, COALESCE(B.name, 'Global') as branch_name
            FROM Users U
            JOIN Roles R ON R.id = U.role_id
            LEFT JOIN Branches B ON B.id = U.branch_id
            WHERE U.username = ?
        """, (username,))
        row = cur.fetchone()
        if not row:
            return None, "User not found"
        uid, uname, phash, role, active, branch_id, branch_name = row
        if not active:
            return None, "User is inactive"
        if sha256_hex(password) != phash:
            return None, "Invalid password"
        return {"id": uid, "username": uname, "role": role, "branch_id": branch_id, "branch_name": branch_name}, None

    def list_users(self, branch_filter=None, limit=None, offset=0):
        cur = self.db.cursor()
        query = """
            SELECT U.id, U.username, R.name as role, U.is_active, COALESCE(B.name, 'Global') as branch
            FROM Users U JOIN Roles R ON R.id=U.role_id LEFT JOIN Branches B ON B.id=U.branch_id
        """
        params = []
        if branch_filter is not None:
            query += " WHERE U.branch_id = ? OR U.branch_id IS NULL" if branch_filter is None else " WHERE U.branch_id = ?"
            params.append(branch_filter)
        query += " ORDER BY U.id DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_users_count(self, branch_filter=None):
        cur = self.db.cursor()
        query = "SELECT COUNT(*) FROM Users U"
        params = []
        if branch_filter is not None:
            query += " WHERE U.branch_id = ? OR U.branch_id IS NULL" if branch_filter is None else " WHERE U.branch_id = ?"
            params.append(branch_filter)
        cur.execute(query, tuple(params))
        return cur.fetchone()[0]

    def create_user(self, username, password, role_name="viewer", branch_id=None, is_active=True):
        cur = self.db.cursor()
        try:
            cur.execute("SELECT id FROM Roles WHERE name=?", (role_name,))
            r = cur.fetchone()
            if not r:
                raise ValueError("Role not found")
            role_id = r[0]
            cur.execute("INSERT INTO Users(username,password_hash,role_id,branch_id,is_active) VALUES(?,?,?,?,?)",
                        (username, sha256_hex(password), role_id, branch_id, 1 if is_active else 0))
            self.db.commit()
        except pyodbc.IntegrityError:
            raise ValueError("Username already exists")

    def update_user(self, user_id, role_name=None, branch_id=None, is_active=None):
        cur = self.db.cursor()
        updates = []
        params = []
        if role_name:
            cur.execute("SELECT id FROM Roles WHERE name=?", (role_name,))
            r = cur.fetchone()
            if not r:
                raise ValueError("Role not found")
            role_id = r[0]
            updates.append("role_id=?")
            params.append(role_id)
        if branch_id is not None:
            updates.append("branch_id=?")
            params.append(branch_id)
        if is_active is not None:
            updates.append("is_active=?")
            params.append(1 if is_active else 0)
        if not updates:
            return
        params.append(user_id)
        cur.execute(f"UPDATE Users SET {', '.join(updates)} WHERE id=?", tuple(params))
        self.db.commit()

    def set_password(self, user_id, new_password):
        cur = self.db.cursor()
        cur.execute("UPDATE Users SET password_hash=? WHERE id=?", (sha256_hex(new_password), user_id))
        self.db.commit()

    def delete_user(self, user_id):
        cur = self.db.cursor()
        cur.execute("DELETE FROM Users WHERE id=?", (user_id,))
        self.db.commit()