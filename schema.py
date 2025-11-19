from database import Database
from utils import sha256_hex
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

SCHEMA_SQL = [
    # Branches
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Branches]') AND type in (N'U'))
    BEGIN
        CREATE TABLE Branches (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(100) UNIQUE NOT NULL
        );
    END
    """,

    # Roles
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Roles]') AND type in (N'U'))
    BEGIN
        CREATE TABLE Roles (
            id INT IDENTITY(1,1) PRIMARY KEY,
            name NVARCHAR(50) UNIQUE NOT NULL
        );
    END
    """,

    # Users
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Users]') AND type in (N'U'))
    BEGIN
        CREATE TABLE Users (
            id INT IDENTITY(1,1) PRIMARY KEY,
            username NVARCHAR(50) UNIQUE NOT NULL,
            password_hash NVARCHAR(64) NOT NULL,
            role_id INT NOT NULL FOREIGN KEY REFERENCES Roles(id),
            branch_id INT NULL FOREIGN KEY REFERENCES Branches(id),
            is_active BIT NOT NULL DEFAULT 1
        );
    END
    """,

    # Employees
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Employees]') AND type in (N'U'))
    BEGIN
        CREATE TABLE Employees (
            id INT IDENTITY(1,1) PRIMARY KEY,
            employee_id NVARCHAR(50) UNIQUE NULL,
            name NVARCHAR(100) NOT NULL,
            email NVARCHAR(150) NULL,
            dept NVARCHAR(100) NULL,
            working_from NVARCHAR(50) DEFAULT 'OFFICE',
            branch_id INT NOT NULL FOREIGN KEY REFERENCES Branches(id),
            is_active BIT NOT NULL DEFAULT 1
        );
    END
    """,

    # Items
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND type in (N'U'))
    BEGIN
        DROP TABLE IF EXISTS Items;
        CREATE TABLE Items (
            id INT IDENTITY(1,1) PRIMARY KEY,
            asset_no NVARCHAR(50) NOT NULL,
            model_name NVARCHAR(150) NOT NULL,
            category NVARCHAR(100) NULL,
            serial_tag NVARCHAR(100) NULL,
            description NVARCHAR(MAX) NULL,
            remarks NVARCHAR(4000) NULL,
            status NVARCHAR(30) NOT NULL DEFAULT 'available',
            branch_id INT NOT NULL FOREIGN KEY REFERENCES Branches(id),
            stock_purchase_id INT NULL FOREIGN KEY REFERENCES StockPurchases(id),
            CONSTRAINT UQ_Items_AssetNo_Branch UNIQUE (asset_no, branch_id)
        );
    END
    ELSE
    BEGIN
        -- Migration for existing data
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'id')
        BEGIN
            ALTER TABLE Items ADD id INT IDENTITY(1,1);
            ALTER TABLE Items ADD CONSTRAINT PK_Items PRIMARY KEY (id);
        END
        IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'name')
        BEGIN
            EXEC sp_rename 'Items.name', 'model_name', 'COLUMN';
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'model_name')
        BEGIN
            ALTER TABLE Items ADD model_name NVARCHAR(150) NOT NULL DEFAULT 'Unknown';
        END
        IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'serial')
        BEGIN
            EXEC sp_rename 'Items.serial', 'serial_tag', 'COLUMN';
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'serial_tag')
        BEGIN
            ALTER TABLE Items ADD serial_tag NVARCHAR(100) NULL;
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'stock_purchase_id')
        BEGIN
            ALTER TABLE Items ADD stock_purchase_id INT NULL;
            ALTER TABLE Items ADD CONSTRAINT FK_Items_StockPurchases FOREIGN KEY (stock_purchase_id) REFERENCES StockPurchases(id);
        END
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'[dbo].[Items]') AND name = 'UQ_Items_AssetNo_Branch')
        BEGIN
            ALTER TABLE Items ADD CONSTRAINT UQ_Items_AssetNo_Branch UNIQUE (asset_no, branch_id);
        END
    END
    """,

    # Assignments
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[Assignments]') AND type in (N'U'))
    BEGIN
        CREATE TABLE Assignments (
            id INT IDENTITY(1,1) PRIMARY KEY,
            item_asset_no NVARCHAR(50) NOT NULL,
            employee_id INT NOT NULL FOREIGN KEY REFERENCES Employees(id),
            assigned_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            returned_at DATETIME2 NULL,
            branch_id INT NOT NULL FOREIGN KEY REFERENCES Branches(id),
            assign_by NVARCHAR(100) NULL,
            headset NVARCHAR(100) NULL,
            headset_adapter NVARCHAR(100) NULL,
            mouse NVARCHAR(100) NULL,
            FOREIGN KEY (item_asset_no, branch_id) REFERENCES Items(asset_no, branch_id)
        );
        CREATE INDEX IX_Assignments_Item_Open ON Assignments(item_asset_no, branch_id) WHERE returned_at IS NULL;
    END
    """,

    # Audit Log
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[AuditLog]') AND type in (N'U'))
    BEGIN
        CREATE TABLE AuditLog (
            id INT IDENTITY(1,1) PRIMARY KEY,
            action NVARCHAR(50) NOT NULL,
            entity NVARCHAR(50) NOT NULL,
            entity_id NVARCHAR(50) NULL,
            details NVARCHAR(4000) NULL,
            user_id INT NULL,
            created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
        );
        CREATE INDEX IX_AuditLog_CreatedAt ON AuditLog(created_at DESC);
    END
    """,

    # Stock Purchases
    """
    IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND type in (N'U'))
    BEGIN
        DROP TABLE IF EXISTS StockPurchases;
        CREATE TABLE StockPurchases (
            id INT IDENTITY(1,1) PRIMARY KEY,
            model_name NVARCHAR(150) NOT NULL,
            category NVARCHAR(100) NULL,
            serial_tag NVARCHAR(100) NULL,
            description NVARCHAR(MAX) NULL,
            remarks NVARCHAR(4000) NULL,
            status NVARCHAR(30) NOT NULL DEFAULT 'instock',
            purchase_date DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
            branch_id INT NOT NULL FOREIGN KEY REFERENCES Branches(id),
            request_status NVARCHAR(30) NULL DEFAULT NULL, -- NULL for instock, 'pending' for request, 'approved' or 'rejected' for processed
            destination_branch_id INT NULL FOREIGN KEY REFERENCES Branches(id)
        );
    END
    ELSE
    BEGIN
        -- Migration for existing data
        IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'item_name')
        BEGIN
            EXEC sp_rename 'StockPurchases.item_name', 'model_name', 'COLUMN';
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'model_name')
        BEGIN
            ALTER TABLE StockPurchases ADD model_name NVARCHAR(150) NOT NULL DEFAULT 'Unknown';
        END
        IF EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'serial')
        BEGIN
            EXEC sp_rename 'StockPurchases.serial', 'serial_tag', 'COLUMN';
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'serial_tag')
        BEGIN
            ALTER TABLE StockPurchases ADD serial_tag NVARCHAR(100) NULL;
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'description')
        BEGIN
            ALTER TABLE StockPurchases ADD description NVARCHAR(MAX) NULL;
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'status')
        BEGIN
            ALTER TABLE StockPurchases ADD status NVARCHAR(30) NOT NULL DEFAULT 'instock';
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'request_status')
        BEGIN
            ALTER TABLE StockPurchases ADD request_status NVARCHAR(30) NULL DEFAULT NULL;
        END
        IF NOT EXISTS (SELECT 1 FROM sys.columns WHERE object_id = OBJECT_ID(N'[dbo].[StockPurchases]') AND name = 'destination_branch_id')
        BEGIN
            ALTER TABLE StockPurchases ADD destination_branch_id INT NULL;
            ALTER TABLE StockPurchases ADD FOREIGN KEY (destination_branch_id) REFERENCES Branches(id);
        END
    END
    """
]

def bootstrap(db: Database):
    cur = db.cursor()
    try:
        for sql in SCHEMA_SQL:
            logger.debug(f"Executing schema SQL: {sql}")
            cur.execute(sql)

        # Default data
        cur.execute("IF NOT EXISTS (SELECT 1 FROM Branches) INSERT INTO Branches(name) VALUES ('Warehouse'), ('Karachi'), ('Lahore'), ('Islamabad')")
        cur.execute("IF NOT EXISTS (SELECT 1 FROM Roles) INSERT INTO Roles(name) VALUES ('superadmin'), ('admin'), ('moderator'), ('viewer')")

        cur.execute("SELECT id FROM Users WHERE username = 'admin'")
        if not cur.fetchone():
            cur.execute("SELECT id FROM Roles WHERE name='superadmin'")
            role_id = cur.fetchone()[0]
            pw = sha256_hex('Admin@123')
            cur.execute("INSERT INTO Users(username, password_hash, role_id, branch_id) VALUES (?,?,?,NULL)", ("admin", pw, role_id))

        cur.execute("SELECT id FROM Branches WHERE name='Warehouse'")
        warehouse_id = cur.fetchone()[0]

        cur.execute("IF NOT EXISTS (SELECT 1 FROM Employees) INSERT INTO Employees(name,email,dept,branch_id) VALUES ('John Doe','john@example.com','IT',?)", (warehouse_id,))
        
        # Insert StockPurchase and link to Item
        cur.execute("IF NOT EXISTS (SELECT 1 FROM StockPurchases) INSERT INTO StockPurchases(model_name, category, serial_tag, description, branch_id) OUTPUT INSERTED.id VALUES ('Dell Latitude 5420', 'Laptop', 'SN-1001', 'Standard laptop', ?)", (warehouse_id,))
        stock_purchase_id = cur.fetchone()[0] if cur.rowcount > 0 else None
        
        cur.execute("IF NOT EXISTS (SELECT 1 FROM Items) INSERT INTO Items(asset_no, model_name, category, serial_tag, description, branch_id, stock_purchase_id) VALUES ('1', 'Dell Latitude 5420', 'Laptop', 'SN-1001', 'Standard laptop', ?, ?)", (warehouse_id, stock_purchase_id))

        db.commit()
    except Exception as e:
        db.rollback()
        logger.error(f"Bootstrap failed: {str(e)}")
        raise Exception(f"Bootstrap failed: {str(e)}")