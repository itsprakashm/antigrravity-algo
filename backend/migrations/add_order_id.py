import sqlite3
import os

# Database path
db_path = os.path.join(os.getcwd(), 'instance', 'prod_trading.db')

print(f"Applying migration on: {db_path}")

try:
    if not os.path.exists(db_path):
        print("Database not found! Migration skipped.")
        exit(1)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check if column exists
    cursor.execute("PRAGMA table_info(trades)")
    columns = [col[1] for col in cursor.fetchall()]
    
    if 'order_id' not in columns:
        print("Adding 'order_id' column to 'trades' table...")
        cursor.execute("ALTER TABLE trades ADD COLUMN order_id VARCHAR(50)")
        conn.commit()
        print("Migration successful: Added order_id column.")
    else:
        print("Column 'order_id' already exists. Skipping.")

    conn.close()

except Exception as e:
    print(f"Migration failed: {e}")
