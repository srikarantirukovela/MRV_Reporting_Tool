import os
import time
import pyodbc
from typing import Dict, List, Any, Optional


class DatabaseManager:
    def __init__(self):
        self.connection_string = self._get_mssql_connection_string()
        self.connection = None
        self.db_type = "mssql"

    def _get_mssql_connection_string(self) -> str:
        """Build connection string for SQL Server"""
        server = os.getenv("DB_SERVER", "localhost")
        database = os.getenv("DB_NAME", "master")
        trusted = os.getenv("DB_TRUSTED", "1")  # 1 = Windows auth
        driver = os.getenv("ODBC_DRIVER", "ODBC Driver 17 for SQL Server")

        if trusted == "1":
            return f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};Trusted_Connection=yes;"
        else:
            username = os.getenv("DB_USER", "")
            password = os.getenv("DB_PASSWORD", "")
            return f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};UID={username};PWD={password};"

    def get_connection(self):
        """Get or create database connection"""
        try:
            if self.connection is None or not self._is_connection_alive():
                self.connection = pyodbc.connect(self.connection_string)
            return self.connection
        except Exception as e:
            raise Exception(f"Failed to connect to MSSQL: {str(e)}")

    def _is_connection_alive(self) -> bool:
        try:
            self.connection.cursor().execute("SELECT 1")
            return True
        except:
            return False

    def test_connection(self) -> Dict[str, Any]:
        """Test database connection"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            return {"status": "connected", "message": "MSSQL connection successful"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_schema_info(self) -> Optional[Dict[str, Any]]:
        """Get schema info from SQL Server"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()

            schema_query = """
            SELECT 
                c.TABLE_SCHEMA,
                c.TABLE_NAME,
                c.COLUMN_NAME,
                c.DATA_TYPE,
                c.IS_NULLABLE,
                c.COLUMN_DEFAULT,
                CASE 
                    WHEN k.COLUMN_NAME IS NOT NULL THEN 'YES'
                    ELSE 'NO'
                END AS IS_PRIMARY_KEY
            FROM INFORMATION_SCHEMA.COLUMNS c
            LEFT JOIN (
                SELECT KU.TABLE_SCHEMA, KU.TABLE_NAME, KU.COLUMN_NAME
                FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS TC
                INNER JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE KU
                    ON TC.CONSTRAINT_NAME = KU.CONSTRAINT_NAME
                WHERE TC.CONSTRAINT_TYPE = 'PRIMARY KEY'
            ) k 
            ON c.TABLE_SCHEMA = k.TABLE_SCHEMA 
               AND c.TABLE_NAME = k.TABLE_NAME 
               AND c.COLUMN_NAME = k.COLUMN_NAME
            ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION
            """

            cursor.execute(schema_query)
            rows = cursor.fetchall()
            schema_info = {}

            for row in rows:
                schema_name, table_name, column_name, data_type, is_nullable, col_default, is_pk = row

                if schema_name not in schema_info:
                    schema_info[schema_name] = {}
                if table_name not in schema_info[schema_name]:
                    schema_info[schema_name][table_name] = {"columns": [], "primary_keys": []}

                column_info = {
                    "name": column_name,
                    "type": data_type,
                    "nullable": is_nullable == "YES",
                    "default": col_default,
                    "is_primary_key": is_pk == "YES",
                }

                schema_info[schema_name][table_name]["columns"].append(column_info)
                if is_pk == "YES":
                    schema_info[schema_name][table_name]["primary_keys"].append(column_name)

            cursor.close()
            return schema_info

        except Exception as e:
            print(f"Error getting schema info: {str(e)}")
            return None

    def execute_query(self, sql_query: str) -> Dict[str, Any]:
        """Execute SQL query and return results"""
        try:
            start_time = time.time()
            conn = self.get_connection()
            cursor = conn.cursor()

            cursor.execute(sql_query)

            columns = [col[0] for col in cursor.description] if cursor.description else []

            if sql_query.strip().upper().startswith(("SELECT", "WITH")):
                rows = cursor.fetchall()
                data = [dict(zip(columns, row)) for row in rows]
            else:
                conn.commit()
                data = [{"affected_rows": cursor.rowcount}]
                columns = ["affected_rows"]

            execution_time = time.time() - start_time
            cursor.close()

            return {"data": data, "columns": columns, "execution_time": round(execution_time, 3)}

        except Exception as e:
            return {"error": str(e)}
