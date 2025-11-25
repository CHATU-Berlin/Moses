import sqlite3
import re
from datetime import datetime
import os

# Path to the SQLite database
db_path = os.getcwd() + '/data/MTS/APIdatabase/mydbfull.db'


def update_day_of_the_week(db_path):
    import copy

    # Connect to the database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check and add new columns if not exist
    cursor.execute("PRAGMA table_info(buchungsgruppe)")
    columns = [info[1] for info in cursor.fetchall()]
    if "event_days_english" not in columns:
        cursor.execute("ALTER TABLE buchungsgruppe ADD COLUMN event_days_english TEXT")
    if "event_days_german" not in columns:
        cursor.execute("ALTER TABLE buchungsgruppe ADD COLUMN event_days_german TEXT")

    # Regex for dd.mm.yy
    date_pattern = re.compile(r'\b\d{2}\.\d{2}\.\d{2}\b')

    # Weekday mappings
    days_of_week_en = {
        0: 'Monday', 1: 'Tuesday', 2: 'Wednesday', 
        3: 'Thursday', 4: 'Friday', 5: 'Saturday', 6: 'Sunday'
    }
    days_of_week_de = {
        0: 'Montag', 1: 'Dienstag', 2: 'Mittwoch',
        3: 'Donnerstag', 4: 'Freitag', 5: 'Samstag', 6: 'Sonntag'
    }

    # Fetch all column names to replicate entire row later
    cursor.execute("PRAGMA table_info(buchungsgruppe)")
    all_columns = [col[1] for col in cursor.fetchall()]

    # Fetch all rows from buchungsgruppe
    cursor.execute(f"SELECT * FROM buchungsgruppe")
    rows = cursor.fetchall()

    for row in rows:
        row_dict = dict(zip(all_columns, row))
        record_id = row_dict["id"]
        name = row_dict["name"]

        dates = date_pattern.findall(name)
        unique_days = set()

        for date_str in dates:
            try:
                date_obj = datetime.strptime(date_str, "%d.%m.%y")
                weekday_index = date_obj.weekday()
                en_day = days_of_week_en[weekday_index]
                de_day = days_of_week_de[weekday_index]
                unique_days.add((en_day, de_day))
            except ValueError:
                continue

        if len(unique_days) <= 1:
            # Only one or none: just update the original row
            for en_day, de_day in unique_days:
                cursor.execute(
                    "UPDATE buchungsgruppe SET event_days_english = ?, event_days_german = ? WHERE id = ?",
                    (en_day, de_day, record_id)
                )
        else:
            # Multiple days: create new row for each, keep all other fields identical
            for en_day, de_day in unique_days:
                new_row = copy.deepcopy(row_dict)
                new_row["event_days_english"] = en_day
                new_row["event_days_german"] = de_day
                del new_row["id"]  # Remove ID so that INSERT autogenerates a new one

                columns_to_insert = ", ".join(new_row.keys())
                placeholders = ", ".join(["?"] * len(new_row))
                values = list(new_row.values())

                cursor.execute(
                    f"INSERT INTO buchungsgruppe ({columns_to_insert}) VALUES ({placeholders})",
                    values
                )

            # Optionally delete the original row (with multiple days)
            cursor.execute("DELETE FROM buchungsgruppe WHERE id = ?", (record_id,))

    conn.commit()
    conn.close()


def update_time_of_the_day(db_path):

    # Connect to the database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Check if the column 'event_start_time_of_day' exists
    cursor.execute("PRAGMA table_info(buchungsgruppe)")
    columns = [info[1] for info in cursor.fetchall()]

    # Add the new column if it doesn't already exist
    if "event_start_time_of_day" not in columns:
        cursor.execute('ALTER TABLE buchungsgruppe ADD COLUMN event_start_time_of_day TEXT')

    # Update the new column based on the event_start_time
    cursor.execute('''
        UPDATE buchungsgruppe
        SET event_start_time_of_day = CASE
            WHEN substr(strftime('%H:%M:%S', startpoint), 1, 2) < '12' THEN 'morning'
            ELSE 'afternoon'
        END
    ''')

    # Commit the changes and close the connection
    conn.commit()
    conn.close()

    print("Column event_start_time_of_day has been added and updated successfully.")


update_time_of_the_day(db_path)
update_day_of_the_week(db_path)

