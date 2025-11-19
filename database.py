import pyodbc
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

class Database:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.conn = None

    def connect(self):
        if self.conn:
            try:
                self.conn.cursor().execute("SELECT 1")
                return
            except pyodbc.Error as e:
                logger.error(f"Connection test failed: {str(e)}")
                self.conn = None

        conn_str = (
            f"DRIVER={{{self.cfg['driver']}}};"
            f"SERVER={self.cfg['server']};"
            f"DATABASE={self.cfg['database']};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        try:
            self.conn = pyodbc.connect(conn_str, autocommit=False)
            logger.debug("Database connection established successfully.")
        except pyodbc.Error as e:
            logger.error(f"Failed to connect to database: {str(e)}")
            raise ConnectionError(f"Database connection failed: {str(e)}")

    def cursor(self):
        self.connect()
        try:
            return self.conn.cursor()
        except pyodbc.Error as e:
            logger.error(f"Failed to get cursor: {str(e)}")
            raise

    def commit(self):
        if self.conn:
            try:
                self.conn.commit()
                logger.debug("Transaction committed successfully.")
            except pyodbc.Error as e:
                logger.error(f"Commit failed: {str(e)}")
                raise

    def rollback(self):
        if self.conn:
            try:
                self.conn.rollback()
                logger.debug("Transaction rolled back successfully.")
            except pyodbc.Error as e:
                logger.error(f"Rollback failed: {str(e)}")
                raise

    def close(self):
        if self.conn:
            try:
                self.conn.close()
                self.conn = None
                logger.debug("Database connection closed.")
            except pyodbc.Error as e:
                logger.error(f"Failed to close connection: {str(e)}")
                raise

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.rollback()
        else:
            self.commit()
        self.close()

    def list_branches(self):
        cur = self.cursor()
        try:
            cur.execute("SELECT id, name FROM Branches ORDER BY name")
            return cur.fetchall()
        except pyodbc.Error as e:
            logger.error(f"Failed to list branches: {str(e)}")
            raise
