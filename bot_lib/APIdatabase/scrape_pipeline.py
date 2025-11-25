"""
MTS API Scraping Pipeline
Orchestrates the full scraping process from API calls to final database.
"""

import os
import sys
from pathlib import Path
import sqlite3
import subprocess
import logging

from chatu.chatu_lib.config import Config


class MTSScrapePipeline:
    """
    Orchestrates the MTS scraping pipeline:
    1. Fetch API data (mosesAPI.v.0.1.py)
    2. Convert JSON to SQL (sqlConvertJSON.v.0.0.py)
    3. Create module title table (sqlCreateModuleTitleTable.py)
    4. Reduce tables (sqlReduceTables.v.0.0.py)
    5. Create event days (sqlCreateEventDays.py)
    6. Merge to final database (sqlMergeTables.v.0.0.py)
    """
    
    def __init__(self, bot_name: str = "mts", repo_root: Path = None):
        """
        Initialize the pipeline.
        
        Args:
            bot_name: Bot name for config loading
            repo_root: Repository root path (defaults to using config.repo_root)
        """
        self.bot_name = bot_name
        self.config = Config(bot_name=bot_name)

        # Use config.repo_root if repo_root not provided
        if repo_root is None:
            repo_root = self.config.repo_root
        self.repo_root = Path(repo_root)

        # Set up data directory paths
        # Default to data/MTS/APIdatabase if not in config
        self.data_base = self.repo_root / "data" / "MTS" / "APIdatabase"
        self.data_dir = self.data_base / "data"
        self.intermediate_db = self.data_base / "mydbfull.db"
        # Use config.get_path() if available, otherwise fall back to config.get() or default
        db_path = self.config.get_path("mts_database_path")
        if db_path is None:
            db_path_str = self.config.get("mts_database_path")
            if db_path_str:
                self.final_db = Path(db_path_str)
            else:
                self.final_db = self.data_base / "mydbfinal.db"
        else:
            self.final_db = db_path
        self.log_file = self.data_base / "api_requests.log"

        # Ensure directories exist
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.data_base.mkdir(parents=True, exist_ok=True)

        # Script directory (where this module is)
        self.script_dir = Path(__file__).parent

    def run(self):
        """
        Execute the full scraping pipeline.
        """
        print("Starting MTS scraping pipeline...")

        # Step 1: Fetch API data
        print("\n[1/6] Fetching API data...")
        self._fetch_api_data()

        # Step 2: Convert JSON to SQL
        print("\n[2/6] Converting JSON to SQL...")
        self._convert_json_to_sql()

        # Step 3: Create module title table
        print("\n[3/6] Creating module title table...")
        self._create_module_title_table()

        # Step 4: Reduce tables
        print("\n[4/6] Reducing tables...")
        self._reduce_tables()

        # Step 5: Create event days
        print("\n[5/6] Creating event days...")
        self._create_event_days()

        # Step 6: Merge to final database
        print("\n[6/6] Merging to final database...")
        self._merge_tables()

        print("\n✓ Scraping pipeline completed successfully!")
        print(f"Final database: {self.final_db}")

    def _fetch_api_data(self):
        """Step 1: Fetch data from MOSES API."""
        # Import and run the API fetcher
        # Use importlib to import module with dots in filename
        import importlib.util
        import sys
        import types

        # Ensure parent package is importable
        parent_package = "mts.bot_lib.APIdatabase"
        if parent_package not in sys.modules:
            # Create a proper module for the package
            package_module = types.ModuleType(parent_package)
            package_module.__path__ = [str(self.script_dir)]
            sys.modules[parent_package] = package_module

        moses_api_path = self.script_dir / "mosesAPI.v.0.1.py"
        spec = importlib.util.spec_from_file_location(
            f"{parent_package}.mosesAPI",
            moses_api_path,
            submodule_search_locations=[str(self.script_dir)]
        )
        moses_api = importlib.util.module_from_spec(spec)
        # Set package and name for proper relative import resolution
        moses_api.__package__ = parent_package
        moses_api.__name__ = f"{parent_package}.mosesAPI"
        # Register in sys.modules before execution
        sys.modules[moses_api.__name__] = moses_api

        # Add script_dir to sys.path temporarily
        original_path = sys.path[:]
        try:
            sys.path.insert(0, str(self.script_dir))
            spec.loader.exec_module(moses_api)
        finally:
            sys.path[:] = original_path

        try:
            api = moses_api.BolognaModulVersionAPI(
                data_dir=self.data_dir,
                log_file=self.log_file,
                bot_name=self.bot_name
            )
            api.run()
        except Exception as e:
            print(f"Error fetching API data: {e}")
            raise

    def _convert_json_to_sql(self):
        """Step 2: Convert JSON files to SQLite database."""
        import importlib.util
        import types

        # Ensure parent package is importable
        parent_package = "mts.bot_lib.APIdatabase"
        if parent_package not in sys.modules:
            package_module = types.ModuleType(parent_package)
            package_module.__path__ = [str(self.script_dir)]
            sys.modules[parent_package] = package_module

        sql_convert_path = self.script_dir / "sqlConvertJSON.v.0.0.py"
        spec = importlib.util.spec_from_file_location(
            f"{parent_package}.sqlConvertJSON",
            sql_convert_path,
            submodule_search_locations=[str(self.script_dir)]
        )
        sql_convert = importlib.util.module_from_spec(spec)
        sql_convert.__package__ = parent_package
        sql_convert.__name__ = f"{parent_package}.sqlConvertJSON"
        sys.modules[sql_convert.__name__] = sql_convert

        original_path = sys.path[:]
        try:
            sys.path.insert(0, str(self.script_dir))
            spec.loader.exec_module(sql_convert)
        finally:
            sys.path[:] = original_path

        try:
            import sqlite3
            ConvertToSQL = sql_convert.ConvertToSQL
            
            # Create connection to intermediate DB
            conn = sqlite3.connect(str(self.intermediate_db))
            try:
                # Temporarily change to repo root for path resolution in ConvertToSQL
                old_cwd = os.getcwd()
                os.chdir(self.repo_root)
                try:
                    # ConvertToSQL expects to be in repo root and uses os.getcwd()
                    converter = ConvertToSQL()
                finally:
                    os.chdir(old_cwd)
            finally:
                conn.close()
        except Exception as e:
            print(f"Error converting JSON to SQL: {e}")
            raise
    
    def _create_module_title_table(self):
        """Step 3: Create module title table."""
        sys.path.insert(0, str(self.script_dir))
        try:
            import json
            import sqlite3
            
            json_file = self.data_dir / "module_bolognamodulbeschreibung_output.json"
            if not json_file.exists():
                print(f"Warning: {json_file} not found, skipping module title table creation")
                return
            
            db_file = self.intermediate_db
            
            with open(json_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            conn = sqlite3.connect(db_file)
            cursor = conn.cursor()
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS bolognamodultitel (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bolognamodulbeschreibung_id INTEGER,
                    sprache TEXT,
                    title TEXT
                )
            ''')
            conn.commit()
            
            for modul in data.get("bolognamodulbeschreibung", []):
                modul_id = modul.get("id")
                multiname = modul.get("multiname", {})
                for sprache, title in multiname.items():
                    cursor.execute('''
                        INSERT INTO bolognamodultitel (bolognamodulbeschreibung_id, sprache, title)
                        VALUES (?, ?, ?)
                    ''', (modul_id, sprache, title))
            
            conn.commit()
            conn.close()
            print("Module title table created successfully.")
        except Exception as e:
            print(f"Error creating module title table: {e}")
            raise
    
    def _reduce_tables(self):
        """Step 4: Reduce tables by updating foreign key references."""
        sys.path.insert(0, str(self.script_dir))
        try:
            import sqlite3
            
            db_path = str(self.intermediate_db)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            reference_tables = [
                'semester', 'notenschluessel', 'semesterbis', 'campus', 'veranstaltungsformat',
                'ansprechpartner', 'verantwortlicher', 'makroturnus', 'oetyp', 'gebaeude',
                'lvmakroturnus', 'portfolioart', 'bolognamodulportfolioart', 'letzteseinschreibesemester',
                'bolognamodulpruefungsform', 'vertiefungsrichtung', 'semesterab', 'studiengangart',
                'lvlehrformat', 'termingruppe', 'parent', 'raumtyp', 'sekretariat', 'klausurplanung'
            ]
            
            # Update foreign key references
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = [row[0] for row in cursor.fetchall()]
            
            for ref_table in reference_tables:
                for table in tables:
                    cursor.execute(f"PRAGMA foreign_key_list({table});")
                    fks = cursor.fetchall()
                    for fk in fks:
                        if fk[2] == ref_table:
                            ref_column = fk[3]
                            new_column = ref_column.replace('_id', '')
                            
                            try:
                                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {new_column} TEXT;")
                                cursor.execute(f"""
                                    UPDATE {table}
                                    SET {new_column} = (
                                        SELECT name FROM {ref_table} WHERE id = {table}.{ref_column}
                                    );
                                """)
                                cursor.execute(f"ALTER TABLE {table} DROP COLUMN {ref_column};")
                            except sqlite3.OperationalError as e:
                                # Column might already exist or not exist, skip
                                pass
            
            # Drop reference tables
            for ref_table in reference_tables:
                cursor.execute(f"DROP TABLE IF EXISTS {ref_table};")
            
            conn.commit()
            conn.close()
            print("Tables reduced successfully.")
        except Exception as e:
            print(f"Error reducing tables: {e}")
            raise
    
    def _create_event_days(self):
        """Step 5: Create event days from dates."""
        sys.path.insert(0, str(self.script_dir))
        try:
            import sqlite3
            import re
            from datetime import datetime
            import copy
            
            db_path = str(self.intermediate_db)
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Add columns if not exist
            cursor.execute("PRAGMA table_info(buchungsgruppe)")
            columns = [info[1] for info in cursor.fetchall()]
            if "event_days_english" not in columns:
                cursor.execute("ALTER TABLE buchungsgruppe ADD COLUMN event_days_english TEXT")
            if "event_days_german" not in columns:
                cursor.execute("ALTER TABLE buchungsgruppe ADD COLUMN event_days_german TEXT")
            if "event_start_time_of_day" not in columns:
                cursor.execute('ALTER TABLE buchungsgruppe ADD COLUMN event_start_time_of_day TEXT')
            
            # Update time of day
            cursor.execute('''
                UPDATE buchungsgruppe
                SET event_start_time_of_day = CASE
                    WHEN substr(strftime('%H:%M:%S', startpoint), 1, 2) < '12' THEN 'morning'
                    ELSE 'afternoon'
                END
            ''')
            
            # Update day of week
            date_pattern = re.compile(r'\b\d{2}\.\d{2}\.\d{2}\b')
            days_of_week_en = {0: 'Monday', 1: 'Tuesday', 2: 'Wednesday', 3: 'Thursday', 4: 'Friday', 5: 'Saturday', 6: 'Sunday'}
            days_of_week_de = {0: 'Montag', 1: 'Dienstag', 2: 'Mittwoch', 3: 'Donnerstag', 4: 'Freitag', 5: 'Samstag', 6: 'Sonntag'}
            
            cursor.execute("PRAGMA table_info(buchungsgruppe)")
            all_columns = [col[1] for col in cursor.fetchall()]
            cursor.execute(f"SELECT * FROM buchungsgruppe")
            rows = cursor.fetchall()
            
            for row in rows:
                row_dict = dict(zip(all_columns, row))
                record_id = row_dict["id"]
                name = row_dict.get("name", "")
                
                dates = date_pattern.findall(name)
                unique_days = set()
                
                for date_str in dates:
                    try:
                        date_obj = datetime.strptime(date_str, "%d.%m.%y")
                        weekday_index = date_obj.weekday()
                        unique_days.add((days_of_week_en[weekday_index], days_of_week_de[weekday_index]))
                    except ValueError:
                        continue
                
                if len(unique_days) <= 1:
                    for en_day, de_day in unique_days:
                        cursor.execute(
                            "UPDATE buchungsgruppe SET event_days_english = ?, event_days_german = ? WHERE id = ?",
                            (en_day, de_day, record_id)
                        )
                else:
                    for en_day, de_day in unique_days:
                        new_row = copy.deepcopy(row_dict)
                        new_row["event_days_english"] = en_day
                        new_row["event_days_german"] = de_day
                        del new_row["id"]
                        
                        columns_to_insert = ", ".join(new_row.keys())
                        placeholders = ", ".join(["?"] * len(new_row))
                        cursor.execute(
                            f"INSERT INTO buchungsgruppe ({columns_to_insert}) VALUES ({placeholders})",
                            list(new_row.values())
                        )
                    cursor.execute("DELETE FROM buchungsgruppe WHERE id = ?", (record_id,))
            
            conn.commit()
            conn.close()
            print("Event days created successfully.")
        except Exception as e:
            print(f"Error creating event days: {e}")
            raise
    
    def _merge_tables(self):
        """Step 6: Merge tables into final database."""
        sys.path.insert(0, str(self.script_dir))
        try:
            import sqlite3
            
            select_query = """
SELECT DISTINCT
  sg.id AS "study_program_id",
  sg.name AS "study_program_name",
  st.name AS "study_program_exam_regulation",
  mlg.name AS "study_program_module_group",
  CASE
    WHEN mlg.parent IS NULL THEN mlg.name
    ELSE mlg.parent
  END AS study_program_module_group_combined,
  sg.description AS "study_program_description",
  sg.studiengangart AS "study_program_degree_type",
  oe.name AS "study_program_institute",
  bmt.title AS "module_title",
  bmt.sprache AS "module_title_language",
  bm.number AS "module_number",
  bmsz.modullp AS "module_ects_credit_point",
  CASE
    WHEN bmb.addressedLanguages = 'de' THEN 'Deutsch'
    WHEN bmb.addressedLanguages = 'en' THEN 'English'
    WHEN bmb.addressedLanguages =  'de,en' THEN 'Deutsch, English'
    ELSE 'Deutsch, English'
  END AS "module_language",
  bmsz.modulbenotet AS "module_is_graded",
  bmsz.bolognamodulpruefungsform AS "module_exam_type",
  bm.verantwortlicher AS "module_contact_person",
  cv.semester AS "course_semester"
FROM bolognamodullistengruppe mlg
JOIN bolognamodullistenzuordnung mlz ON mlg.id = mlz.bolognamodullistengruppe_id
JOIN bolognamodulliste ml ON mlz.bolognamodulliste_id = ml.id
JOIN studiengangsabbildung sg ON ml.studiengangsabbildung_id = sg.id
JOIN studiengang st ON sg.studiengang_id = st.id
JOIN bolognamodulversion bv ON ml.bolognamodulversion_id = bv.id
JOIN bolognamodul bm ON bv.bolognamodul_id = bm.id
JOIN bolognamodulbeschreibung bmb ON bm.bolognamodulbeschreibung_id = bmb.id
LEFT JOIN bolognamodultitel bmt ON bmb.id = bmt.bolognamodulbeschreibung_id
JOIN bolognamodulbestandteilgruppe bmbg ON bm.id = bmbg.bolognamodul_id
JOIN bolognamodulbestandteil bmbst ON bmbg.id = bmbst.bolognamodulbestandteilgruppe_id
JOIN bolognamodulaufwand bmsz ON bmbst.id = bmsz.bolognamodulbestandteil_id
JOIN calveranstaltung cv ON bmbst.calveranstaltung_id = cv.id
JOIN organisationseinheit oe ON sg.organisationseinheit_id = oe.id
WHERE (cv.semester = 'WiSe 2024/25' OR cv.semester = 'SoSe 2025')
ORDER BY sg.name
"""
            
            source_conn = sqlite3.connect(str(self.intermediate_db))
            source_cursor = source_conn.cursor()
            source_cursor.execute(select_query)
            rows = source_cursor.fetchall()
            columns = [description[0] for description in source_cursor.description]
            
            # Ensure final DB directory exists
            self.final_db.parent.mkdir(parents=True, exist_ok=True)
            new_conn = sqlite3.connect(str(self.final_db))
            new_cursor = new_conn.cursor()
            
            create_table_query = 'CREATE TABLE IF NOT EXISTS study_program ({})'.format(
                ', '.join(['{} TEXT'.format(column) for column in columns])
            )
            new_cursor.execute(create_table_query)
            
            # Clear existing data
            new_cursor.execute('DELETE FROM study_program')
            
            insert_query = 'INSERT INTO study_program ({}) VALUES ({})'.format(
                ', '.join(columns),
                ', '.join(['?'] * len(columns))
            )
            new_cursor.executemany(insert_query, rows)
            
            new_conn.commit()
            source_conn.close()
            new_conn.close()
            print("Tables merged to final database successfully.")
        except Exception as e:
            print(f"Error merging tables: {e}")
            raise

