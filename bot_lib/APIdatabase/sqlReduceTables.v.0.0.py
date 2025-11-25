import sqlite3
import os

def update_foreign_key_references(conn, reference_tables):
    cursor = conn.cursor()

    # Step 1: Get the list of all tables in the database
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = [row[0] for row in cursor.fetchall()]

    # Step 2: For each table, check if it has a foreign key reference to any of the reference tables
    for ref_table in reference_tables:
        for table in tables:
            cursor.execute(f"PRAGMA foreign_key_list({table});")
            fks = cursor.fetchall()
            # Identify the specific foreign key column that references the reference table
            for fk in fks:
                if fk[2] == ref_table:
                    ref_column = fk[3]  # This is the foreign key column in the current table referencing ref_table
                    new_column = ref_column.replace('_id', '')  # New column name

                    # Add a new column to hold the name from the reference table
                    cursor.execute(f"ALTER TABLE {table} ADD COLUMN {new_column} TEXT;")

                    # Update the new column with the name values from the reference table
                    cursor.execute(f"""
                        UPDATE {table}
                        SET {new_column} = (
                            SELECT name FROM {ref_table} WHERE id = {table}.{ref_column}
                        );
                    """)
                    print(f"Updated {table}.{new_column} with names from {ref_table}.")

                    # Step 3: Remove the old foreign key column
                    cursor.execute(f"ALTER TABLE {table} DROP COLUMN {ref_column};")
                    print(f"Removed old foreign key column {table}.{ref_column}.")
    conn.commit()
    print("All foreign key references have been updated.")

    
    # Step 4: After updating all necessary tables, drop the reference tables
    for ref_table in reference_tables:
        cursor.execute(f"DROP TABLE IF EXISTS {ref_table};")
        print(f"Dropped reference table {ref_table}.") 
    
    # Final commit after dropping reference tables
    conn.commit()
    print("All reference tables dropped.")

# Example usage
conn = sqlite3.connect(os.getcwd() + '/data/MTS/APIdatabase/mydbfull.db')

# List of reference tables for which the foreign keys need to be updated
reference_tables = ['semester', 'notenschluessel', 'semesterbis', 'campus', 'veranstaltungsformat', 'ansprechpartner', 'verantwortlicher', 'makroturnus', 'oetyp', 'gebaeude', 'lvmakroturnus', 'portfolioart', 'bolognamodulportfolioart', 'letzteseinschreibesemester', 'bolognamodulpruefungsform', 'vertiefungsrichtung', 'semesterab', 'studiengangart', 'lvlehrformat', 'termingruppe', 'parent', 'raumtyp', 'sekretariat', 'klausurplanung']

#bolognamodulportfolioart
try:
    update_foreign_key_references(conn, reference_tables)
except sqlite3.Error as e:
    print(f"SQLite error: {e}")
finally:
    conn.close()