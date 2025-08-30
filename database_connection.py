import psycopg2
from psycopg2 import sql, Error
import logging
from datetime import datetime


class DatabaseConnection:
    def __init__(
        self,
        host="localhost",
        database="library_management",
        user="postgre",
        password="root",
        port="5432",
    ):
        self.host = host
        self.database = database
        self.user = user
        self.password = password
        self.port = port
        self.connection = None

    def connect(self):
        try:
            self.connection = psycopg2.connect(
                host=self.host,
                database=self.database,
                user=self.user,
                password=self.password,
                port=self.port,
            )
            print("✅ Database connection successful!")
            return True
        except Error as e:
            print(f"❌ Error connection to database: {e}")
            return False

    def diconnect(self):
        if self.connection:
            self.connection.close()
            print("❌ Database connection closed")

    def execute_query(self, query, params=None):
        cursor = self.connection.cursor()
        try:
            cursor.execute(query, params)
            self.connection.commit()
            return cursor.fetchall()
        except Error as e:
            self.connection.rollback()
            print(f"Error executing query: {e}")
        finally:
            cursor.close()

    def execute_function(self, function_name, params=None):
        """Execute a PostgreSQL function"""
        cursor = self.connection.cursor()
        try:
            if params:
                cursor.callproc(function_name, params)
            else:
                cursor.execute(f"SELECT {function_name}()")
            result = cursor.fetchall()
        except Error as e:
            print(f"Error executing function: {e}")
            return None
        finally:
            cursor.close()

    def refresh_materialized_view(self, view_name):
        """Refresh a materialized view"""
        query = f"REFRESH MATERIALISED VIEW {view_name}"
        return self.execute_query(query)

    def get_table_info(self, table_name):
        """Get information about table columns"""
        query = """
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_name = %self
        ORDER BY ordinal_position:
        """
        return self.execute_query(query, (table_name,))
