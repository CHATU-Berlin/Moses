"""Export the MOSES study-program data."""

import json
import logging
import os

import pandas as pd


def scrape_moses():
    """
    Handles the scraping of the 'moses' or 'mts' bot by interacting with a specific database.
    It fetches and processes unique entries from the database to generate CSV files
    based on distinct values in each column of the 'study_program' table.
    """

    from modules.database_moses import DatabaseExecutor
    from modules.config import Config
    config = Config()

    # Ensure the data directory exists
    current_path = os.getcwd()
    full_path = current_path + '/data/MTS/entities/'
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    print(full_path)

    # sqlite database path
    db_path = config.get("mts_database_path")
    database_executor = DatabaseExecutor(db_path)

    # loop through all columns
    columns = database_executor.execute_query("PRAGMA table_info(study_program);")

    # and get distinct values for each
    for column in columns:
        df = pd.DataFrame(
            database_executor.execute_query(f"select distinct {column['name']} from study_program;")
        )
        print(df)
        df = df[df[column['name']].str.len() > 0]
        # then put them all into a folder with one file per column
        df.rename(columns={column['name']: "value"}).sort_values(by=["value"]).to_csv(f"data/MTS/entities/{column['name']}.csv", index=False)
    # then I need examples for each... and can generate the training data

    # build csv of database
    logging.info("Start: Load Database")
    database = pd.DataFrame(database_executor.execute_query("SELECT * FROM study_program;")).drop_duplicates(keep="first")
    

    # get entity variables
    with open(config.get("mts_data_dir") + 'entity_variables.json', 'r') as file:
        entity_variables = json.load(file)

    # get all columns that we need
    necessary_columns = []
    for entity in entity_variables:
        if entity_variables[entity]["ignore"]: continue
        # added by adnan
        if entity_variables[entity].get('language_specific', False):
            necessary_columns.append(entity + "_english")
            necessary_columns.append(entity + "_german")
        else:
            necessary_columns.append(entity)

    print(necessary_columns)

    # write it to csv
    database[necessary_columns].drop_duplicates(keep="first").to_csv(config.get("mts_database_file"), index=False)

    # write it to pkl
    database[necessary_columns].drop_duplicates(keep="first").to_pickle(config.get("mts_database_pkl"))


    return database, columns
