from database import Database

class AuditService:
    def __init__(self, db: Database):
        self.db = db

    def log(self, action, entity, entity_id, user_id, details=None):
        cur = self.db.cursor()
        cur.execute("""
            INSERT INTO AuditLog(action, entity, entity_id, details, user_id)
            VALUES (?, ?, ?, ?, ?)
        """, (action, entity, entity_id, details, user_id))
        self.db.commit()

    def log_action(self, action_type, description, user_id, entity="stock", entity_id=None):
        """
        Wrapper for compatibility with code that expects log_action().
        Saves the action into AuditLog with description in 'details'.
        """
        self.log(action=action_type, entity=entity, entity_id=entity_id,
                 user_id=user_id, details=description)

    def list(self, limit=None, offset=0):
        cur = self.db.cursor()
        query = """
            SELECT id, action, entity, entity_id, details, user_id, created_at
            FROM AuditLog
            ORDER BY created_at DESC
        """
        params = []
        if limit is not None:
            query += " OFFSET ? ROWS FETCH NEXT ? ROWS ONLY"
            params = [offset, limit]
        cur.execute(query, tuple(params))
        return cur.fetchall()

    def get_count(self):
        cur = self.db.cursor()
        cur.execute("SELECT COUNT(*) FROM AuditLog")
        return cur.fetchone()[0]
