import json
import pprint
import sqlite3
import os
import json

# Connect to a new SQLite database in memory
conn = sqlite3.connect(os.path.join(os.getcwd(), "data/MTS/APIdatabase/mydbfull.db"))
#conn = sqlite3.connect(':memory:')

key_mapping = {

    "bestandteil": "bolognamodulbestandteil",
    "version": "bolognamodulversion",
    "pruefung": "bolognamodulpruefung",
    "pruefungsform": "bolognamodulpruefungsform",
    "aufwand": "bolognamodulaufwand",
    "beschreibung": "bolognamodulbeschreibung",
    "bestandteilgruppe":"bolognamodulbestandteilgruppe",
    "oe": "organisationseinheit",
    "portfolioart":"bolognamodulportfolioart"
}

class ConvertToSQL:
    def __init__(self):
        self.cursor = conn.cursor()

        directory = os.getcwd() + "/data/MTS/APIdatabase/data"
        json_files = [f for f in os.listdir(directory) if f.endswith(".json")]

        self.set_tables = set()

        for json_file in json_files:
            print("start processing " + json_file)
            with open(os.path.join(directory, json_file), "r") as file:
                self.data = json.load(file)
            self.data = self.replace_keys(self.data , key_mapping)

            # Generate the complete schema by extracting entities from the provided data
            self.complete_schema = self.extract_entities_from_data(self.data, "root")

            # Create tables based on the corrected schema
            self.create_tables_from_schema(self.complete_schema, self.cursor)
            # Commit the changes
            conn.commit()

            # Insert data into the tables
            for table_name in self.complete_schema:
                self.set_tables.add(table_name)
                if table_name in self.data:
                    self.recursively_insert_data(
                        self.data[table_name],
                        table_name,
                        self.complete_schema,
                        self.cursor,
                    )

            # Commit the changes
            conn.commit()

        # print row counts
        self.print_row_counts(self.set_tables)


    def replace_keys(self, obj, key_mapping):
        if isinstance(obj, list):
            return [self.replace_keys(item, key_mapping) for item in obj]
        elif isinstance(obj, dict):
            new_obj = {}
            for key, value in obj.items():
                # Apply the key_mapping if the key is present, otherwise use the key itself.
                # Then convert the key to lowercase.
                key = key.lower()
                new_key = key_mapping.get(key, key).lower()
                new_obj[new_key] = self.replace_keys(value, key_mapping)  # Recursively apply to nested objects
            return new_obj
        return obj  # Return the object if it is neither a list nor a dict

    # sql schema creation

    def extract_entities_from_data(self, data, current_entity, schema={}):
        """
        Recursively extract entities from the given data and build the schema.
        """
        if isinstance(data, list):
            for item in data:
                current_entity = current_entity.replace("list", "") if current_entity.lower().endswith("list") else current_entity
                self.extract_entities_from_data(item, current_entity, schema)
                
        elif isinstance(data, dict):
            if current_entity not in schema: 
                schema[current_entity] = {"id": "integer", "attributes": {}}
            for key, value in data.items():
                if isinstance(value, dict) and "id" in value:
                    # It's a foreign key relationship
                    schema[current_entity]["attributes"][key + "_id"] = "integer"
                    # Recursively extract entities from the nested dictionary
                    self.extract_entities_from_data(value, key, schema)

                elif isinstance(value, list):
                    current_entity = current_entity.replace("list", "") if current_entity.lower().endswith("list") else current_entity
                    key = key.replace("list", "") if key.lower().endswith("list") else key

                    # It's a list of entities, consider it a new table
                    schema[current_entity]["attributes"][key + "_ids"] = "TEXT"
                    self.extract_entities_from_data(value, key, schema)

                else:
                    # It's a regular attribute, but ignore the primary key 'id'
                    if key != "id":
                        schema[current_entity]["attributes"][key] = "TEXT"
        return schema

    def table_exists(self, table_name, cursor):
        """
        Checks if a given table already exists in the database.
        """
        cursor.execute(
            f"SELECT name FROM sqlite_master WHERE type='table' AND name=?",
            (table_name.lower(),),
        )
        return bool(cursor.fetchone())

    def get_existing_columns(self, table_name, cursor):
        """
        Fetches columns of a given table.
        """
        cursor.execute(f"PRAGMA table_info({table_name})")
        return {column[1]: column[2] for column in cursor.fetchall()}  # return {column_name: data_type}

    def create_tables_from_schema(self, schema, cursor):
        """
        Create or alter tables based on the provided schema.
        """
        for table, details in schema.items():
            if self.table_exists(table, cursor):  # If table exists
                existing_columns = self.get_existing_columns(table, cursor)
                # Check for new columns and add them
                for attribute, dtype in details["attributes"].items():
                    if attribute not in existing_columns:
                        if ("_id" in attribute) and ("_ids" not in attribute):  # Treat as foreign key reference
                            ref_table = attribute.replace("_id", "")
                            alter_table_sql = (
                                f"ALTER TABLE {table} ADD COLUMN {attribute} INTEGER REFERENCES {ref_table}(id)"
                            )
                        else:
                            alter_table_sql = f"ALTER TABLE {table} ADD COLUMN {attribute} {dtype.upper()}"
                        cursor.execute(alter_table_sql)
            else:
                columns = ["id INTEGER PRIMARY KEY"]
                for attribute, dtype in details["attributes"].items():
                    if ("_id" in attribute) and ("_ids" not in attribute):  # Treat as foreign key reference
                        ref_table = attribute.replace("_id", "")
                        columns.append(f"{attribute} INTEGER REFERENCES {ref_table}(id)")
                    else:
                        columns.append(f"{attribute} {dtype.upper()}")

                create_table_sql = f"CREATE TABLE {table} ({', '.join(columns)});"
                cursor.execute(create_table_sql)
        conn.commit()

    # sql insert data

    def handle_missing_columns(self, table_name, missing_columns, table_columns, data, schema, cursor):
        """
        Handles missing columns based on the given requirements.
        """
        for col in missing_columns:
            # If the column is a dictionary, that has id
            if isinstance(data[col], dict) and "id" in data[col]:
                # If the column is basically an old column that's already there with tablename_id
                if col + "_id" in table_columns:
                    continue  # Skip this column because it's already in the table schema

                # If there's no table for this dictionary, create one
                if col not in schema:
                    new_schema = self.extract_entities_from_data(data[col], col)
                    self.create_tables_from_schema(new_schema, cursor)
                    schema.update(new_schema)  # Update the main schema with the new table
                    # Insert the data into the new table
                    self.insert_data_into_table(col, data[col], schema, cursor)

                    # Update the data to set the foreign key reference for the new table
                    print(data[col])
                    data[col] = data[col]["id"]

            elif isinstance(data[col], list):
                continue

            else:
                # If the new column is a non-dict value, add it
                cursor.execute(f"ALTER TABLE {table_name} ADD COLUMN {col} TEXT;")
                schema[table_name]["attributes"][col] = "TEXT"
                conn.commit()

    def get_table_columns(self, table_name, cursor):
        """
        Fetches the column names of a given table from the database.
        """
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns_info = cursor.fetchall()
        return set([column[1] for column in columns_info])

    def insert_data_into_table(self, table_name, data, schema, cursor):
        """
        Insert data into the specified table. If certain columns don't exist, create them.
        """
        if isinstance(data, list):
            for item in data:
                self.insert_data_into_table(table_name.replace("list",""), item, schema, cursor)
            return

        # Columns present in the table
        # In your insert_data_into_table function, replace the table_columns line with:

        table_columns = self.get_table_columns(table_name, cursor)

        # Columns in the data
        data_columns = set(data.keys())

        # Identify columns that are present in data but not in the table
        missing_columns = data_columns - table_columns

        # Handle the missing columns
        self.handle_missing_columns(table_name, missing_columns, table_columns, data, schema, cursor)

        # Prepare the data for insertion
        insert_data = {}
        for key, value in data.items():
            # If value is a dictionary and has an 'id', it's a foreign key
            if isinstance(value, dict) and "id" in value:
                insert_data[key + "_id"] = value["id"]
            # If value is a list of dicts, and each dict has an 'id', its a foreign key
            elif isinstance(value, list):
                list_ids = [i["id"] for i in value]
                insert_data[key.replace("list", "") + "_ids"] = str(list_ids) # insert list of IDS
                self.insert_data_into_table(key, value, schema, cursor)
            else:
                insert_data[key] = str(value)

        # Check if an entry with the same ID already exists
        current_id = data.get("id", None)
        # check if current id exists
        if current_id:
            cursor.execute(f"SELECT * FROM {table_name} WHERE id=?", (current_id,))
            existing_entry = cursor.fetchone()

            if existing_entry:
                # If the ID exists, update columns where the column names are in data_columns
                for column in data_columns:
                    if isinstance(data[column], dict) and "id" in data[column]:
                        column = column + "_id"

                    elif isinstance(data[column], list):
                        column = column.replace("list", "") + "_ids"

                    update_sql = f"UPDATE {table_name} SET {column}=? WHERE id=?;"
                    cursor.execute(update_sql, (insert_data[column], current_id))
                    conn.commit()
                return

        # Insert the new entry if no ID exists or the ID does not match any existing entry
        columns_str = ", ".join(insert_data.keys())
        placeholders = ", ".join(["?"] * len(insert_data))
        insert_sql = f"INSERT INTO {table_name} ({columns_str}) VALUES ({placeholders});"
        cursor.execute(insert_sql, list(insert_data.values()))
        conn.commit()

    def recursively_insert_data(self, data, table_name, schema, cursor):
        """
        Recursively insert data into tables.
        """
        if isinstance(data, list):
            for item in data:
                self.recursively_insert_data(item, table_name, schema, cursor)
        elif isinstance(data, dict):
            self.insert_data_into_table(table_name, data, schema, cursor)
            for key, value in data.items():
                if key in schema:  # This means it's a nested entity/table
                    self.recursively_insert_data(value, key, schema, cursor)

    def print_row_counts(self, tables):
        """
        Retrieve the row counts for each table to verify data insertion
        """
        row_counts = {}
        for table in tables:
            self.cursor.execute(f"SELECT COUNT(*) FROM {table};")
            row_counts[table] = self.cursor.fetchone()[0]

        # row_counts
        pprint.pprint(row_counts)


convertToSQL = ConvertToSQL()
