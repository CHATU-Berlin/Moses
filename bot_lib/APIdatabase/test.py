import sqlite3
import os

# Path to the database
conn = sqlite3.connect(os.getcwd() + '/data/MTS/APIdatabase/mydbfinal.db')
cursor = conn.cursor()

# Execute the query
cursor.execute('SELECT * FROM study_program LIMIT 1')

# Fetch and print the results
rows = cursor.fetchall()
for row in rows:
    print(row)

# Close the connection
conn.close()
