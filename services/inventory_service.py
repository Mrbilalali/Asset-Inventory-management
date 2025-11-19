from database import Database
from .audit_service import AuditService
import pyodbc
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class InventoryService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def list(self, branch_filter=None, search=None, limit=None, offset=0):
        cur = self.db.cursor()
        query = """
            SELECT I.id, I.asset_no, I.model_name, I.category, I.serial_tag, I.description, I.remarks, B.name AS branch
            FROM Items I 
            JOIN Branches B ON B.id = I.branch_id
            WHERE I.branch_id = COALESCE(?, I.branch_id)
        """
        params = [branch_filter if branch_filter is not None else 0]
        conditions = []
        if search:
            like = f"%{search}%"
            conditions.append("(I.asset_no LIKE ? OR I.model_name LIKE ? OR I.category LIKE ? OR I.serial_tag LIKE ? OR I.description LIKE ? OR I.remarks LIKE ?)")
            params.extend([like] * 6)
        if conditions:
            query += " AND " + " AND ".join(conditions)
        query += " ORDER BY TRY_CAST(SUBSTRING(I.asset_no, 4, LEN(I.asset_no)) AS INT)"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        logger.debug(f"Executing query: {query} with params {params}")
        try:
            cur.execute(query, tuple(params))
            rows = cur.fetchall()
            if branch_filter is None:
                return [(r[0], f"{r[7]} - {r[1]}", r[2], r[3], r[4], r[5] if r[5] else '', r[6] if r[6] else '', r[7]) for r in rows]
            else:
                return [(r[0], r[1], r[2], r[3], r[4], r[5] if r[5] else '', r[6] if r[6] else '', r[7]) for r in rows]
        except pyodbc.Error as e:
            logger.error(f"Query failed: {str(e)}")
            raise

    def get_count(self, branch_filter=None, search=None):
        cur = self.db.cursor()
        query = """
            SELECT COUNT(*) 
            FROM Items I 
            JOIN Branches B ON B.id = I.branch_id
            WHERE I.branch_id = COALESCE(?, I.branch_id)
        """
        params = [branch_filter if branch_filter is not None else 0]
        conditions = []
        if search:
            like = f"%{search}%"
            conditions.append("(I.asset_no LIKE ? OR I.model_name LIKE ? OR I.category LIKE ? OR I.serial_tag LIKE ? OR I.description LIKE ? OR I.remarks LIKE ?)")
            params.extend([like] * 6)
        if conditions:
            query += " AND " + " AND ".join(conditions)
        try:
            cur.execute(query, tuple(params))
            return cur.fetchone()[0]
        except pyodbc.Error as e:
            logger.error(f"Count query failed: {str(e)}")
            raise

    def create(self, asset_no, model_name, category=None, serial_tag=None, description=None, remarks=None, branch_id=None, user_id=None, stock_purchase_id=None):
        if not asset_no:
            raise ValueError("Asset No is required")
        if branch_id is None:
            raise ValueError("Branch is required")
        cur = self.db.cursor()
        try:
            cur.execute("INSERT INTO Items (asset_no, model_name, category, serial_tag, description, remarks, branch_id, stock_purchase_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (asset_no, model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, remarks if remarks else None, branch_id, stock_purchase_id if stock_purchase_id else None))
            self.db.commit()
            self.audit.log("create", "Item", asset_no, user_id,
                           f"asset_no={asset_no},model_name={model_name},category={category},serial_tag={serial_tag},description={description},remarks={remarks},branch_id={branch_id},stock_purchase_id={stock_purchase_id}")
            return asset_no
        except pyodbc.IntegrityError as e:
            self.db.rollback()
            if 'PRIMARY KEY' in str(e) or 'UQ_Items_AssetNo_Branch' in str(e):
                raise ValueError("Asset No already exists in this branch")
            elif 'UNIQUE' in str(e):
                raise ValueError("Serial Tag already exists")
            raise ValueError("Asset No or Serial Tag already exists")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to create item: {str(e)}")

    def update(self, asset_no, model_name, category, serial_tag, description, status, remarks, branch_id, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT model_name, category, serial_tag, description, status, remarks FROM Items WHERE asset_no=? AND branch_id=?", (asset_no, branch_id))
        old = cur.fetchone()
        if not old:
            raise ValueError("Item not found in this branch")
        try:
            cur.execute("UPDATE Items SET model_name=?, category=?, serial_tag=?, description=?, status=?, remarks=? WHERE asset_no=? AND branch_id=?", 
                        (model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, status, remarks if remarks else None, asset_no, branch_id))
            self.db.commit()
            details = f"old: model_name={old[0]},category={old[1]},serial_tag={old[2]},description={old[3]},status={old[4]},remarks={old[5]}; " \
                      f"new: model_name={model_name},category={category},serial_tag={serial_tag},description={description},status={status},remarks={remarks}"
            self.audit.log("update", "Item", asset_no, user_id, details)
        except pyodbc.IntegrityError:
            self.db.rollback()
            raise ValueError("Serial Tag already exists")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to update item: {str(e)}")

    def delete(self, asset_no, branch_id, user_id=None):
        cur = self.db.cursor()
        cur.execute("SELECT COUNT(*) FROM Assignments WHERE item_asset_no=? AND branch_id=? AND returned_at IS NULL", (asset_no, branch_id))
        if cur.fetchone()[0] > 0:
            raise ValueError("Cannot delete item with active assignment")
        cur.execute("DELETE FROM Items WHERE asset_no=? AND branch_id=?", (asset_no, branch_id))
        self.db.commit()
        self.audit.log("delete", "Item", asset_no, user_id, None)

    def available_items(self, branch_filter=None):
        cur = self.db.cursor()
        query = """
            SELECT I.asset_no, I.model_name, I.category, I.serial_tag, I.description, B.name AS branch
            FROM Items I JOIN Branches B ON B.id = I.branch_id
            WHERE NOT EXISTS (
                SELECT 1 FROM Assignments A WHERE A.item_asset_no = I.asset_no AND A.branch_id = I.branch_id AND A.returned_at IS NULL
            ) AND I.status NOT IN ('retired', 'repairing', 'faulty', 'dead')
            AND I.branch_id = COALESCE(?, I.branch_id)
        """
        params = [branch_filter if branch_filter is not None else 0]
        query += " ORDER BY TRY_CAST(SUBSTRING(I.asset_no, 4, LEN(I.asset_no)) AS INT)"
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_unique_categories(self, branch_id=None):
        cur = self.db.cursor()
        query = "SELECT DISTINCT category FROM Items WHERE category IS NOT NULL"
        params = []
        if branch_id:
            query += " AND branch_id = ?"
            params.append(branch_id)
        cur.execute(query, params)
        return [row[0] for row in cur.fetchall()]

    def update_category(self, old_category, new_category, branch_id=None):
        cur = self.db.cursor()
        query = "UPDATE Items SET category = ? WHERE category = ?"
        params = [new_category, old_category]
        if branch_id:
            query += " AND branch_id = ?"
            params.append(branch_id)
        cur.execute(query, params)
        self.db.commit()
        self.audit.log("update", "Category", old_category, None, f"Updated to {new_category}")

    def delete_category(self, category, branch_id=None):
        cur = self.db.cursor()
        query = "UPDATE Items SET category = NULL WHERE category = ?"
        params = [category]
        if branch_id:
            query += " AND branch_id = ?"
            params.append(branch_id)
        cur.execute(query, params)
        self.db.commit()
        self.audit.log("delete", "Category", category, None, None)

    def add_category(self, new_category, branch_id=None):
        if not new_category:
            raise ValueError("Category name is required")
        cur = self.db.cursor()
        query = "SELECT 1 FROM Items WHERE category = ?"
        params = [new_category]
        if branch_id:
            query += " AND branch_id = ?"
            params.append(branch_id)
        cur.execute(query, params)
        if not cur.fetchone():
            try:
                cur.execute("INSERT INTO Items (asset_no, model_name, category, serial_tag, description, remarks, branch_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (f"TEMP_{new_category}", "Temporary Item", new_category, None, "Auto-generated for category", "Auto-generated", branch_id or 1))
                self.db.commit()
            except pyodbc.IntegrityError:
                self.db.rollback()  # Ignore if duplicate, category is already in use
        self.audit.log("create", "Category", new_category, None, f"Added new category")