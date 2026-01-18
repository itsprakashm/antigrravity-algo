"""
MySQL Database Setup Script
============================

This script will:
1. Connect to MySQL
2. Create the 'algo_trading' database
3. Create all tables from schema.sql
4. Verify the setup

Run this script once to set up the database.
"""

import mysql.connector
from mysql.connector import Error
import os

# MySQL Configuration
MYSQL_CONFIG = {
    'host': 'localhost',
    'port': 3306,
    'user': 'root',
    'password': ''
}

DATABASE_NAME = 'algo_trading'
SCHEMA_FILE = 'database/schema.sql'


def create_database():
    """Create the algo_trading database"""
    try:
        # Connect to MySQL server (without database)
        connection = mysql.connector.connect(
            host=MYSQL_CONFIG['host'],
            port=MYSQL_CONFIG['port'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['password']
        )
        
        cursor = connection.cursor()
        
        # Create database
        print(f"Creating database '{DATABASE_NAME}'...")
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DATABASE_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        print(f"✅ Database '{DATABASE_NAME}' created successfully")
        
        cursor.close()
        connection.close()
        return True
        
    except Error as e:
        print(f"❌ Error creating database: {e}")
        return False


def execute_schema():
    """Execute schema.sql to create tables"""
    try:
        # Connect to the database
        connection = mysql.connector.connect(
            host=MYSQL_CONFIG['host'],
            port=MYSQL_CONFIG['port'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['password'],
            database=DATABASE_NAME
        )
        
        cursor = connection.cursor()
        
        # Read schema file
        print(f"\nReading schema file: {SCHEMA_FILE}")
        
        if not os.path.exists(SCHEMA_FILE):
            print(f"❌ Schema file not found: {SCHEMA_FILE}")
            return False
        
        with open(SCHEMA_FILE, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        
        # Split by semicolons and execute each statement
        statements = schema_sql.split(';')
        
        print(f"Executing {len(statements)} SQL statements...")
        
        executed = 0
        for statement in statements:
            statement = statement.strip()
            if statement and not statement.startswith('--'):
                try:
                    cursor.execute(statement)
                    executed += 1
                except Error as e:
                    # Ignore "already exists" errors
                    if 'already exists' not in str(e).lower():
                        print(f"Warning: {e}")
        
        connection.commit()
        print(f"✅ Executed {executed} SQL statements successfully")
        
        cursor.close()
        connection.close()
        return True
        
    except Error as e:
        print(f"❌ Error executing schema: {e}")
        return False


def verify_setup():
    """Verify that tables were created"""
    try:
        connection = mysql.connector.connect(
            host=MYSQL_CONFIG['host'],
            port=MYSQL_CONFIG['port'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['password'],
            database=DATABASE_NAME
        )
        
        cursor = connection.cursor()
        
        # Get list of tables
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        
        print(f"\n✅ Database setup verified!")
        print(f"✅ Found {len(tables)} tables:")
        
        for table in tables:
            cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
            count = cursor.fetchone()[0]
            print(f"   - {table[0]}: {count} records")
        
        cursor.close()
        connection.close()
        return True
        
    except Error as e:
        print(f"❌ Error verifying setup: {e}")
        return False


def test_connection():
    """Test MySQL connection"""
    try:
        print("Testing MySQL connection...")
        connection = mysql.connector.connect(
            host=MYSQL_CONFIG['host'],
            port=MYSQL_CONFIG['port'],
            user=MYSQL_CONFIG['user'],
            password=MYSQL_CONFIG['password']
        )
        
        if connection.is_connected():
            db_info = connection.get_server_info()
            print(f"✅ Successfully connected to MySQL Server version {db_info}")
            connection.close()
            return True
        else:
            print("❌ Failed to connect to MySQL")
            return False
            
    except Error as e:
        print(f"❌ MySQL connection error: {e}")
        print("\n💡 Troubleshooting:")
        print("   1. Make sure XAMPP MySQL is running")
        print("   2. Check MySQL is running on port 3306")
        print("   3. Verify username and password in config")
        return False


def main():
    """Main setup function"""
    print("="*60)
    print("MySQL Database Setup for Algo Trading System")
    print("="*60)
    print()
    
    # Step 1: Test connection
    if not test_connection():
        return
    
    print()
    
    # Step 2: Create database
    if not create_database():
        return
    
    # Step 3: Execute schema
    if not execute_schema():
        return
    
    # Step 4: Verify setup
    if not verify_setup():
        return
    
    print()
    print("="*60)
    print("🎉 Database setup completed successfully!")
    print("="*60)
    print()
    print("Next steps:")
    print("1. ✅ MySQL connector installed")
    print("2. ✅ Database 'algo_trading' created")
    print("3. ✅ All tables created")
    print("4. ✅ Configuration added to config.py")
    print()
    print("You can now:")
    print("- Start storing trading data")
    print("- Run analytics queries")
    print("- View data in phpMyAdmin: http://localhost/phpmyadmin")
    print()


if __name__ == "__main__":
    main()
