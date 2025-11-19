from database import Database
from .audit_service import AuditService
import pyodbc
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class StockService:
    def __init__(self, db: Database, audit: AuditService):
        self.db = db
        self.audit = audit

    def list_instock(self, branch_filter=None, search=None, limit=10, offset=0):
        cur = self.db.cursor()
        query = "SELECT id, model_name, category, serial_tag, description, remarks, status, purchase_date, request_status, branch_id FROM StockPurchases WHERE status = 'instock'"
        params = []
        if branch_filter:
            query += " AND branch_id = ?"
            params.append(branch_filter)
        if search:
            like = f"%{search}%"
            query += " AND (model_name LIKE ? OR category LIKE ? OR serial_tag LIKE ? OR description LIKE ? OR remarks LIKE ?)"
            params.extend([like] * 5)
        query += " ORDER BY purchase_date DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def list_transferred(self, branch_filter=None, search=None, limit=10, offset=0):
        cur = self.db.cursor()
        query = "SELECT id, model_name, category, serial_tag, description, remarks, status, purchase_date, request_status, branch_id FROM StockPurchases WHERE status = 'transferred'"
        params = []
        if branch_filter:
            query += " AND branch_id = ?"
            params.append(branch_filter)
        if search:
            like = f"%{search}%"
            query += " AND (model_name LIKE ? OR category LIKE ? OR serial_tag LIKE ? OR description LIKE ? OR remarks LIKE ?)"
            params.extend([like] * 5)
        query += " ORDER BY purchase_date DESC"
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params += [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_count(self, branch_filter=None, search=None):
        cur = self.db.cursor()
        query = "SELECT COUNT(*) FROM StockPurchases WHERE status = 'instock'"
        params = []
        if branch_filter:
            query += " AND branch_id = ?"
            params.append(branch_filter)
        if search:
            like = f"%{search}%"
            query += " AND (model_name LIKE ? OR category LIKE ? OR serial_tag LIKE ? OR description LIKE ? OR remarks LIKE ?)"
            params.extend([like] * 5)
        cur.execute(query, tuple(params))
        return cur.fetchone()[0]

    def get_count_transferred(self, branch_filter=None, search=None):
        cur = self.db.cursor()
        query = "SELECT COUNT(*) FROM StockPurchases WHERE status = 'transferred'"
        params = []
        if branch_filter:
            query += " AND branch_id = ?"
            params.append(branch_filter)
        if search:
            like = f"%{search}%"
            query += " AND (model_name LIKE ? OR category LIKE ? OR serial_tag LIKE ? OR description LIKE ? OR remarks LIKE ?)"
            params.extend([like] * 5)
        cur.execute(query, tuple(params))
        return cur.fetchone()[0]

    def purchase(self, model_name, category=None, serial_tag=None, description=None, remarks=None, branch_id=None, user_id=None):
        if not model_name or not branch_id:
            raise ValueError("Model name and branch are required")
        cur = self.db.cursor()
        try:
            cur.execute(
                "INSERT INTO StockPurchases (model_name, category, serial_tag, description, remarks, branch_id, purchase_date) VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)",
                (model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, remarks if remarks else None, branch_id)
            )
            purchase_id = cur.execute("SELECT @@IDENTITY").fetchone()[0]
            self.db.commit()
            asset_no = f"SP-{purchase_id}"
            cur.execute(
                "INSERT INTO Items (asset_no, model_name, category, serial_tag, description, remarks, branch_id, stock_purchase_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (asset_no, model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, remarks if remarks else None, branch_id, purchase_id)
            )
            self.db.commit()
            self.audit.log("purchase", "Stock", str(purchase_id), user_id, f"model_name={model_name},branch_id={branch_id}")
        except pyodbc.IntegrityError as e:
            self.db.rollback()
            if e.args[0] == '23000':
                raise ValueError(f"Serial Tag '{serial_tag}' already exists") from e
            raise ValueError(f"Database error: {str(e)}") from e
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to purchase stock: {str(e)}") from e

    def request_dispatch(self, purchase_id, source_branch_id, dest_branch_id, user_id=None):
        cur = self.db.cursor()
        logger.debug(f"Requesting dispatch for purchase_id={purchase_id}, source_branch_id={source_branch_id}, dest_branch_id={dest_branch_id}")
        try:
            cur.execute("SELECT model_name, category, serial_tag, description, remarks, status FROM StockPurchases WHERE id = ? AND branch_id = ?", (purchase_id, source_branch_id))
            row = cur.fetchone()
            if not row:
                raise ValueError("Stock item not found in source branch")
            model_name, category, serial_tag, description, remarks, status = row
            if status != 'instock':
                raise ValueError(f"Stock item is not in 'instock' status, current status: {status}")
            cur.execute("UPDATE StockPurchases SET request_status = 'pending', destination_branch_id = ? WHERE id = ? AND branch_id = ?",
                        (dest_branch_id, purchase_id, source_branch_id))
            if cur.rowcount == 0:
                raise ValueError("Failed to request dispatch (item may be in use or already requested)")
            self.db.commit()
            self.audit.log("request_dispatch", "Stock", str(purchase_id), user_id, f"source_branch={source_branch_id},dest_branch={dest_branch_id}")
            logger.info(f"Dispatch requested for purchase_id={purchase_id}")
        except pyodbc.Error as e:
            self.db.rollback()
            logger.error(f"Database error in request_dispatch: {str(e)}")
            raise ValueError(f"Database error: {str(e)}") from e
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to request dispatch: {str(e)}")
            raise ValueError(f"Failed to request dispatch: {str(e)}") from e

    def approve_dispatch(self, purchase_id, approver_branch_id, user_id=None, dest_branch_id=None):
        cur = self.db.cursor()
        try:
            logger.debug(f"Approving dispatch for purchase_id={purchase_id}, approver_branch_id={approver_branch_id}, user_id={user_id}, dest_branch_id={dest_branch_id}")
            cur.execute("SELECT model_name, category, serial_tag, description, remarks, destination_branch_id, status FROM StockPurchases WHERE id = ? AND request_status = 'pending' AND destination_branch_id = ?",
                        (purchase_id, approver_branch_id))
            row = cur.fetchone()
            logger.debug(f"Query result for purchase_id={purchase_id}: {row}")
            if not row:
                raise ValueError("No pending dispatch request found")
            model_name, category, serial_tag, description, remarks, db_dest_branch_id, status = row
            if status != 'instock':
                raise ValueError(f"Stock item is not in 'instock' status, current status: {status}")
            if dest_branch_id and db_dest_branch_id != dest_branch_id:
                raise ValueError(f"Destination branch mismatch: expected {db_dest_branch_id}, got {dest_branch_id}")
            cur.execute("UPDATE StockPurchases SET status = 'transferred', request_status = 'approved', branch_id = ? WHERE id = ?",
                        (approver_branch_id, purchase_id))
            cur.execute("UPDATE Items SET branch_id = ? WHERE stock_purchase_id = ?",
                        (approver_branch_id, purchase_id))
            self.db.commit()
            self.audit.log("approve_dispatch", "Stock", str(purchase_id), user_id, f"dest_branch={approver_branch_id}")
            logger.info(f"Dispatch approved for purchase_id={purchase_id}")
        except pyodbc.Error as e:
            self.db.rollback()
            logger.error(f"Database error in approve_dispatch: {str(e)}")
            raise ValueError(f"Database error: {str(e)}") from e
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to approve dispatch: {str(e)}")
            raise ValueError(f"Failed to approve dispatch: {str(e)}") from e

    def reject_dispatch(self, purchase_id, approver_branch_id, user_id=None):
        cur = self.db.cursor()
        try:
            logger.debug(f"Rejecting dispatch for purchase_id={purchase_id}, approver_branch_id={approver_branch_id}, user_id={user_id}")
            cur.execute("SELECT 1 FROM StockPurchases WHERE id = ? AND request_status = 'pending' AND destination_branch_id = ?",
                        (purchase_id, approver_branch_id))
            if not cur.fetchone():
                raise ValueError("No pending dispatch request found")
            cur.execute("UPDATE StockPurchases SET request_status = NULL, destination_branch_id = NULL WHERE id = ?",
                        (purchase_id,))
            self.db.commit()
            self.audit.log("reject_dispatch", "Stock", str(purchase_id), user_id, f"rejected by branch={approver_branch_id}")
            logger.info(f"Dispatch rejected for purchase_id={purchase_id}")
        except pyodbc.Error as e:
            self.db.rollback()
            logger.error(f"Database error in reject_dispatch: {str(e)}")
            raise ValueError(f"Database error: {str(e)}") from e
        except Exception as e:
            self.db.rollback()
            logger.error(f"Failed to reject dispatch: {str(e)}")
            raise ValueError(f"Failed to reject dispatch: {str(e)}") from e

    def update(self, purchase_id, model_name, category, serial_tag, description, remarks, branch_id, user_id=None):
        cur = self.db.cursor()
        try:
            cur.execute(
                "UPDATE StockPurchases SET model_name = ?, category = ?, serial_tag = ?, description = ?, remarks = ?, branch_id = ? WHERE id = ?",
                (model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, remarks if remarks else None, branch_id, purchase_id)
            )
            if cur.rowcount == 0:
                raise ValueError("Stock item not found")
            self.db.commit()
            asset_no = f"SP-{purchase_id}"
            cur.execute(
                "UPDATE Items SET model_name = ?, category = ?, serial_tag = ?, description = ?, remarks = ?, branch_id = ? WHERE asset_no = ?",
                (model_name, category if category else None, serial_tag if serial_tag else None, description if description else None, remarks if remarks else None, branch_id, asset_no)
            )
            self.db.commit()
            self.audit.log("update", "Stock", str(purchase_id), user_id, f"model_name={model_name},branch_id={branch_id}")
        except pyodbc.IntegrityError as e:
            self.db.rollback()
            if e.args[0] == '23000':
                raise ValueError(f"Serial Tag '{serial_tag}' already exists") from e
            raise ValueError(f"Database error: {str(e)}") from e
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to update stock: {str(e)}") from e

    def delete(self, purchase_id, branch_id, user_id=None):
        cur = self.db.cursor()
        try:
            cur.execute("DELETE FROM StockPurchases WHERE id = ? AND branch_id = ?", (purchase_id, branch_id))
            if cur.rowcount == 0:
                raise ValueError("Stock item not found or no permission")
            asset_no = f"SP-{purchase_id}"
            cur.execute("DELETE FROM Items WHERE asset_no = ? AND branch_id = ?", (asset_no, branch_id))
            self.db.commit()
            self.audit.log("delete", "Stock", str(purchase_id), user_id, f"branch_id={branch_id}")
        except Exception as e:
            self.db.rollback()
            raise ValueError(f"Failed to delete stock: {str(e)}") from e