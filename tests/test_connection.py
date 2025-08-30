from database_connection import DatabaseConnection


# Test the database connection
def test_connection():
    # Create database connection object
    db = DatabaseConnection(
        host="localhost",
        database="library_management",
        user="postgres",
        password="root",  # Replace with your PostgreSQL password
        port="5432",
    )

    # Test connection
    if db.connect():
        print("✅ Connection test successful!")

        # Test a simple query
        result = db.execute_query("SELECT version();")
        if result:
            print(f"✅ Query test successful! PostgreSQL version: {result[0][0]}")

        # Test table existence
        check_tables = """
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public';
        """
        tables = db.execute_query(check_tables)
        if tables:
            print("✅ Tables found:")
            for table in tables:
                print(f"   - {table[0]}")

        # Close connection
        db.diconnect()
    else:
        print("❌ Connection failed!")


# Run the test
if __name__ == "__main__":
    test_connection()
