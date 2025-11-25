import json
import sqlite3

# File paths for JSON data and SQLite database
json_file = "data/MTS/APIdatabase/data/module_bolognamodulbeschreibung_output.json"
db_file = "data/MTS/APIdatabase/mydbfull.db"

# Read the JSON data from file
with open(json_file, "r", encoding="utf-8") as f:
    data = json.load(f)

# Connect to the existing SQLite database
conn = sqlite3.connect(db_file)
cursor = conn.cursor()

# Create the table if it doesn't already exist
cursor.execute('''
    CREATE TABLE IF NOT EXISTS bolognamodultitel (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bolognamodulbeschreibung_id INTEGER,
        sprache TEXT,
        title TEXT
    )
''')
conn.commit()

# Iterate over each bolognamodulbeschreibung object in the JSON data
for modul in data.get("bolognamodulbeschreibung", []):
    modul_id = modul.get("id")
    multiname = modul.get("multiname", {})
    # For each language in multiname, insert a row
    for sprache, title in multiname.items():
        cursor.execute('''
            INSERT INTO bolognamodultitel (bolognamodulbeschreibung_id, sprache, title)
            VALUES (?, ?, ?)
        ''', (modul_id, sprache, title))

conn.commit()
conn.close()

print("Data inserted successfully into the SQLite table in the existing database.")
