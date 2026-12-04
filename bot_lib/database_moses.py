import sqlite3
from pathlib import Path
import pandas as pd

class DatabaseExecutor:
    """
    Class for executing SQL queries and returning results.
    """

    def __init__(self, db_path, read_only=False):
        self.db_path = db_path
        self.read_only = read_only

    def execute_query(self, sql_query: str) -> dict:
        """
        Executes the SQL query and returns the result.

        Args:
            sql_query: SQL query to execute.

        Returns:
            result: Dictionary containing the query result.
        """
        # Initialize the list to hold the results
        result = []
        # Connect to the SQLite database
        path = Path(self.db_path).resolve().as_uri() + "?mode=ro" if self.read_only else self.db_path
        conn = sqlite3.connect(path, uri=self.read_only)
        # Create a cursor object to execute SQL queries
        cursor = conn.cursor()

        try:
            # Execute the query
            cursor.execute(sql_query)

            # Fetch column names
            column_names = [description[0] for description in cursor.description]

            # Fetch all rows
            rows = cursor.fetchall()

            for row in rows:
                row_dict = {}
                for i, value in enumerate(row):
                    row_dict[column_names[i]] = value
                result.append(row_dict)

        except sqlite3.Error as e:
            print(f"SQLite error: {e}")

        finally:
            # Close the cursor and the connection
            cursor.close()
        return result


def run_query(sql_query):
    query_result = database_executor.execute_query(sql_query)
    print(pd.DataFrame(query_result))
    print("=====================")
    print("executed sql results: " + str(len(query_result) - 1))
    print("=====================")
