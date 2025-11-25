
This is the strategy to update the MTS bot if there is a new column in the database.

Step-1: update the templates

 - Update the entity_variables.json ad add the new columns.

Step-2: create database columm csvs

 - RUN data_scraper.py to create the CSV file for each colum/entity.

Step-3:

  - run generate_moses.py to generate the training examples. 

Step-4:

 - run rasa_setup.py for rasa ymls generation

Step-5:

 - Train and deploy.




