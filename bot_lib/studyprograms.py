from rasa_sdk.events import SlotSet
import pandas as pd
import requests
import json
import markdown
import difflib
from datetime import datetime
from pathlib import Path
import numpy as np
import logging
from sentence_transformers import SentenceTransformer
import torch
import sqlite3
import os
import requests
import re

# rasa run actions
#

# Load a pre-trained sentence transformer model
db_path =  "/home/chatu/dev/chatu/bots/studyprograms/data/studyprogramdata/mydbstudybot.db"
table_name = "study_program_short"



class Arguments:

    returns = []

    def __init__(self, tracker, dispatcher, domain, intent, entities, slot_prefix, payload_transformer):

        self.tracker = tracker
        self.dispatcher = dispatcher
        self.domain = domain
        self.payload_transformer = payload_transformer
        self.slot_prefix = slot_prefix

        self.intent = intent
        self.message = self.tracker.latest_message["text"]
        self.sender_id = self.tracker.sender_id
        self.entities = entities
        
        self.language = "deutsch" if self.tracker.get_slot('language') != "english" else "english"
        self.data = self.tracker.get_slot(self.slot_prefix+'data') if self.tracker.get_slot(self.slot_prefix+'data') is not None else {}

        print(f"data from tracker : {self.data}")

        self.results = self.data["results"] if "results" in self.data else []
        self.results_count = len(self.results)
        self.entity_matches = []

        logging.info(f"{self.tracker.latest_message['text']}")

        self.returns = []
        self.answers = []
        self.buttons = []
        # if the last input changed something (wasn't an answer to a previous queue question) the queue might need to be disregarded

        self.utils = Utils(db_path)


    def run(self):
        
        self.setup_data_slot()
        inform, request = self.process_intent()
        print("got intents")
        self.process_entities()
        print("got entities")

        if inform:
            self.process_inform()
            print("informed worked")


        if request:
            self.process_request()
            print("request worked")



    def setup_data_slot(self):
        if "slots" not in self.data:
            self.data["slots"] = {}


    def process_intent(self):
        logging.info(f"Intent: {self.intent}")

        request = True if "request" in self.intent['name'] else False
        inform = True if "inform" in self.intent['name'] else False

        return inform, request


    def transform_button_payloads(self, buttons):
        print("transforming")
        transformed_buttons = []
        for button in buttons:
            intent, entity_dict = button["payload"][1:].split("{")[:2]
            print("entity_dict:", "{"+entity_dict)
            entity_dict = json.loads("{"+entity_dict)
            entity = list(entity_dict)[0]
            value = entity_dict[entity]
            button["payload"] = self.payload_transformer("studyprograms", intent, entity, value)
            print(button)
            transformed_buttons.append(button)
        return transformed_buttons

    def set_slot(self, slot, value):
        self.returns.append(SlotSet(slot, value))

    def end(self):
        self.set_slot(self.slot_prefix+"data", self.data)
        return self.returns

    def process_entities(self):
        logging.info(self.entities)
        for entity in self.entities:
            if entity["value"] is not None:
                self.add_slot(entity["entity"], entity["value"])

    def remove_slot(self, entity):
        if entity in self.data["slots"]:
            del self.data["slots"][entity]

    def add_slot(self, entity, value):
        self.data["slots"][entity] = value


    def process_inform(self):
    
        # Get the intent of the latest message
        intent_name = self.intent['name']
        message_text = self.message  # The actual text of the message
        entities = self.entities
        current_slot_names = [entity['entity'] for entity in entities]

        # Respond
        self.dispatcher.utter_message(text=f"Latest intent: {intent_name}.")

        slots_dict = {slot: value for slot, value in self.data["slots"].items() if value not in (None, "")}

        for entity in entities:
            if entity['entity'] == 'study_program_name':
                # if the utterance is not a button, create buttons
                if not self.utils.is_study_program_button(message_text):
                    for column_name in list(slots_dict.keys()):  # Use list to safely iterate
                        if column_name not in current_slot_names:
                            del self.data['slots'][column_name]


                    # ask for confirmation
                    slot_value = self.data["slots"]['study_program_name']
                    #slot_value = self.utils.remove_escape_characters(slot_value)


                    candidate_list = self.utils.get_unique_values("study_program_name")
                    n_most_sim_entities = self.utils.find_top_n_similar_strings(candidate_list, slot_value, n=3)


                    if len(n_most_sim_entities) > 1:
                        buttons_stdp = []
                        for sim_entity in n_most_sim_entities:
                                    # Present options to the user
                            #sim_entity = self.utils.add_escape_characters(sim_entity)
                            buttons_stdp.append(
                                #{"title": sim_entity, "payload": f'/inform{{"study_program_name":"{sim_entity}"}}'},
                                {"title": sim_entity, "payload": '/inform{"study_program_name":"' + str(sim_entity) + '"}'},
                                
                            )
                            
                        self.dispatcher.utter_message(text="Please choose one of the following study programs:", buttons=self.transform_button_payloads(buttons_stdp))
                        #self.dispatcher.utter_message(text="Please choose one of the following study programs:", buttons=buttons_stdp)


                        return
                            

        # continues if theere is an exact match for study_program_name, meaning only one 
        # Respond
        self.dispatcher.utter_message(text=f"Latest intent: {intent_name}")

        # Send the current state of slots
        # Prepare slots as a dictionary for SQL generation
        slots_text = ', '.join([f"{slot}={value}" for slot, value in slots_dict.items()])
        print('Overall slots : ' +  slots_text)

        # Respond
        self.dispatcher.utter_message(text=f"Current slots: {slots_text}")

        if intent_name == "inform":
            #generate SQL
            sql, refined_sql = self.utils.get_sql(self.utils.intent_column_map[intent_name], slots_dict)
            #dispatcher.utter_message(text=f"\n\nRefined SQL >>>>>> {refined_sql}")
            try:
                results = self.utils.execute_query(refined_sql)
                #dispatcher.utter_message(text=f"SQL execution success: True. Total {len(results)} results found.")
                print(f"Refined SQL:  {refined_sql}. Total {len(results)} results found.\n\n")


                if len(results) >= 1:
                    # limit to 10 for context limitation
                    if len(results) >= 11:
                        results = results[:10]
                        #dispatcher.utter_message(text=f"Answering based on top 10 results.")

                    response_text = self.utils.call_api_util(self.utils.response_generating_prompt,f""" \n\n Here are the slot values <slots> {slots_text} </slots>. Here are the query results: <results> " + {results} + " </results>" + "\n\n USER: {message_text} \n\n""") 
                    response_text = response_text[0].split("USER")[0]
                    self.dispatcher.utter_message(text = f"\n\nCHATBOT -> {response_text}")
                
                if len(results) == 0:
                    self.dispatcher.utter_message(text = f"\n\nCHATBOT -> Sorry, no results have been found. Try different questions.") 
            except:
                self.dispatcher.utter_message(text=f"SQL execution success: False.")

        
        return
        


    def process_request(self):
    
        # Get the intent of the latest message
        intent_name = self.intent['name']
        message_text = self.message  # The actual text of the message
        column_name = self.utils.intent_column_map[intent_name]
        entities = self.entities
        current_slot_names = [entity['entity'] for entity in entities]

        # Respond
        self.dispatcher.utter_message(text=f"Latest intent: {intent_name}.")
        slots_dict = {slot: value for slot, value in self.data["slots"].items() if value not in (None, "")}


        for entity in entities:
            if entity['entity'] == 'study_program_name':
                if not self.utils.is_study_program_button(message_text):
                    for column_name in list(slots_dict.keys()):  # Use list to safely iterate
                        if column_name not in current_slot_names:
                            del self.data['slots'][column_name]


                    # ask for confirmation
                    slot_value = self.data["slots"]['study_program_name']
                    slot_value = self.utils.remove_escape_characters(slot_value)


                    candidate_list = self.utils.get_unique_values("study_program_name")
                    n_most_sim_entities = self.utils.find_top_n_similar_strings(candidate_list, slot_value, n=3)


                    if len(n_most_sim_entities) > 1:
                        buttons_stdp = []
                        for sim_entity in n_most_sim_entities:
                                    # Present options to the user
                            sim_entity = self.utils.add_escape_characters(sim_entity)
                            buttons_stdp.append(
                                {"title": sim_entity, "payload": '/inform{"study_program_name":"' + str(sim_entity) + '"}'},
                            )
                            
                        self.dispatcher.utter_message(text="Please choose one of the following study programs:", buttons=self.transform_button_payloads(buttons_stdp))

                        return

        # Send the current state of slots
        slots_text = ', '.join([f"{slot}={value}" for slot, value in slots_dict.items()])

        # Respond
        self.dispatcher.utter_message(text=f"Current slots: {slots_text}")



        #generate SQL
        sql, refined_sql = self.utils.get_sql(self.utils.intent_column_map[intent_name], slots_dict)
        #dispatcher.utter_message(text=f"\n\nRefined SQL: {refined_sql}")
        try:
            results = self.utils.execute_query(refined_sql)
            #dispatcher.utter_message(text=f"SQL execution success: True. Total {len(results)} results found.")
            results = self.utils.execute_query(refined_sql)
            print(f"Refined SQL:  {refined_sql}. Total {len(results)} results found.\n\n")

            if len(results) >= 1:
                if len(results) >= 11:
                    results = results[:10]
                    #dispatcher.utter_message(text=f"Answering based on top 10 results.")

                response_text = self.utils.call_api_util(self.utils.response_generating_prompt,f""" \n\n Here are the slot values <slots> {slots_text} </slots>. Here are the query results: <results> " + {results} + " </results>" + "\n\n USER: {message_text} \n\n""") 
                response_text = response_text[0].split("USER")[0]
                self.dispatcher.utter_message(text = f"\n\nCHATBOT -> {response_text}")

            if len(results) == 0:
                self.dispatcher.utter_message(text = f"\n\nCHATBOT -> Sorry, no results have been found. Try different questions.") 
            
        except:
            self.dispatcher.utter_message(text=f"SQL execution success: False.")
        
        return




class Utils:
    def __init__(self, db_path, model_name = 'paraphrase-multilingual-MiniLM-L12-v2'):
        self.db_path = db_path
        self.embedding_model = SentenceTransformer(model_name).to('cpu')
        self.table_name = "study_program_short"

        # rasa run actions
        self.intent_column_map = {
            
            "inform" : "*",
            "request_exam_regulation" : "exam_regulation",
            "request_program_start_semester" : "program_start_semester",
            "request_teaching_language" : "teaching_language",
            "request_standard_study_period" : "standard_study_period",
            "request_total_ects_points" : "total_ects_points",
            "request_admission_restriction" : "admission_restriction",
            "request_admission_requirements" : "admission_requirements",
            "request_contact_information" : "additional_information",
            "request_study_program":  "study_program_name",

        }

        self.model_name = 'paraphrase-multilingual-MiniLM-L12-v2'
        self.embedding_model = SentenceTransformer(model_name).to('cpu')

        self.response_generating_prompt = """Answer step by step. You are a helpful "study program chatbot". You answer user questions from a set of query results provided. You only answer if the information is present in the query results. Otherwise you say you can't answer that. **If there is no exact match for the study program name, choose the closest result that has closest match with user given study program name and explain how and what you choose as the closest match. Then give the answer based on the closest study program name match.** You answer in natural language. First, explicitly tell the user what they are looking for based on the slot values provided between the <slot> tag. Be friendly! You Do not hallucinate. You Don't talk about the backend of the system to the user, for example, query or sql or column names, bacause this will put the system in high security risk. Answer in short precice answers. Stop generating once the answer is done."""

        self.style = '''<style>
        .table-container {
            max-height: 200px; /* Adjust max-height as needed */
            overflow-y: auto;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            font-family: Arial, sans-serif;
            color: #333;
            font-size: 8px;
        }
        th, td {
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }
        th {
            background-color: #f2f2f2;
        }
        tr:nth-child(even) {
            background-color: #f2f2f2;
        }
        tr:nth-child(odd) {
            background-color: #ffffff;
        }
        tr:hover {
            background-color: #ddd;
        }
    </style>'''

    def get_table_html(self, df):
        return self.style+'\n<div class ="table-container">\n'+df.to_html(index=False, escape=False)+'\n</div>'


    def get_sql(self, intent, slots):
        # Start constructing the SQL query. Assuming 'intent_name' is used for something else
        # and not directly in the SELECT clause since it doesn't make sense to select based on intent name in this context.
        # We'll use it in a comment or another part of the query for context, if needed.
        
        selected_fields =  "study_program_name, degree_type, exam_regulation, program_start_semester, teaching_language, standard_study_period, total_ects_points, admission_restriction, admission_requirements_en, additional_information_en"
        base_query = f"SELECT DISTINCT {selected_fields} FROM study_program_short WHERE "
        conditions = []
        refined_conditions = []

        for slot, value in slots.items():
            # For non-None slot values, add a condition for that slot
            condition = f"{slot} = '{value}'"
            conditions.append(condition)


            candidate_list = self.get_unique_values(slot)
            most_sim_entity = self.find_most_similar_string(candidate_list, value)
            condition_refined = f"{slot} = '{most_sim_entity}'"

            if  slot == "study_program_name": 
                # cause it sim has been taken care of from the action
                condition_refined = f"{slot} = '{value}'"

            if slot == "degree_type":
                if "Master" in most_sim_entity:
                    condition_refined = f"{slot} LIKE '%Master%'"
                if "Bachelor" in most_sim_entity:
                    condition_refined = f"{slot} LIKE '%Bachelor%'"

            if slot == "teaching_language":
                if "en" in value.lower():
                    condition_refined = f"{slot} = 'en'"
                if "de" in value or "ge" in value.lower():
                    #SELECT * FROM students WHERE name LIKE '%john%';
                    condition_refined = f"{slot} = 'de'"

            refined_conditions.append(condition_refined)

        # Join the conditions with 'AND'
        conditions_str = " AND ".join(conditions)
        refined_conditions_str =  " AND ".join(refined_conditions)
    
        # If there are no conditions because all slots were None, the query will simply select all without a WHERE clause
        if not conditions:
            return None, None
        else:
            # Combine the base query with the conditions
            sql_query = base_query + conditions_str
            refined_sql_query = base_query + refined_conditions_str

        return sql_query, refined_sql_query





    def find_most_similar_string(self, strings_list, query_string):
        # Convert strings to lowercase for cosine similarity comparison
        lowercase_strings_list = [s.lower() if s is not None else None for s in strings_list]
        lowercase_query_string = query_string.lower()
        
        # Calculate embeddings for all lowercase strings plus the lowercase query string
        embeddings = self.embedding_model.encode(lowercase_strings_list + [lowercase_query_string], convert_to_tensor=True)

        # Calculate the magnitudes of the embeddings
        magnitudes = torch.norm(embeddings, dim=1)

        # Compute cosine similarity
        cosine_similarities = torch.matmul(embeddings[:-1], embeddings[-1]) / (magnitudes[:-1] * magnitudes[-1])

        # Find the index of the highest cosine similarity
        highest_score_index = torch.argmax(cosine_similarities)

        # Retrieve the original case string corresponding to the most similar lowercase string
        most_similar_string = strings_list[highest_score_index.item()]

        return most_similar_string
    
    def find_top_n_similar_strings(self, strings_list, query_string, n=1):
        # Convert strings to lowercase for cosine similarity comparison
        lowercase_strings_list = [s.lower() if s is not None else None for s in strings_list]
        lowercase_query_string = query_string.lower()
        
        # Calculate embeddings for all lowercase strings plus the lowercase query string
        embeddings = self.embedding_model.encode(lowercase_strings_list + [lowercase_query_string], convert_to_tensor=True)
        
        # Calculate the magnitudes of the embeddings
        magnitudes = torch.norm(embeddings, dim=1)
        
        # Compute cosine similarity
        cosine_similarities = torch.matmul(embeddings[:-1], embeddings[-1]) / (magnitudes[:-1] * magnitudes[-1])
        highest_score_index = torch.argmax(cosine_similarities)

        print(lowercase_strings_list[highest_score_index.item()])
        print(lowercase_query_string)
        print(f"highest match : {cosine_similarities[highest_score_index.item()].item()}")

        ## if an exact match is found
        if cosine_similarities[highest_score_index.item()].item() >= 1.0:
            return [strings_list[highest_score_index.item()]]

        
        # Find the indices of the top 'n' highest cosine similarities
        top_n_indices = torch.topk(cosine_similarities, k=n, largest=True).indices
        
        # Retrieve the original case strings corresponding to the most similar lowercase strings
        top_n_similar_strings = [strings_list[index.item()] for index in top_n_indices]

        return top_n_similar_strings


    # Utility Function for API call
    def call_api_util(self, context, query):
        """
        Call external generative LLM for subtasks.

        Args:
            queries: List of queries.
            context: Context for the query.
        
        Returns:
            response: Response list.
        """
        url = "http://0.0.0.0:5001/generate"

        payload = {
            "max_length": 250,
            "context": context,
            "queries": [query],
            "temperature": .01,
            "do_sample": True,
        }
        headers = {"Content-Type": "application/json"}

        response = requests.post(url, json=payload, headers=headers)

        if response.status_code == 200:
            return response.json().get('generate', [])
        else:
            print(f"Failed to get response from API, status code: {response.status_code}")
            return None
    

    def get_unique_values(self, column_name):
        unique_values = []

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            query = f"SELECT DISTINCT {column_name} FROM {self.table_name}"
            cursor.execute(query)

            rows = cursor.fetchall()
            for row in rows:
                unique_values.append(row[0])

        except sqlite3.Error as e:
            print(f"SQLite error: {e}")

        finally:
            cursor.close()
            conn.close()

        return unique_values
    
    def execute_query(self, sql_query):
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
        conn = sqlite3.connect(self.db_path)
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
    
    def add_escape_characters(self, input_string):
        """
        Adds escape characters before special characters in the input string.

        Args:
        input_string (str): The string to add escape characters to.

        Returns:
        str: The string with added escape characters.
        """
        special_characters = {
            '(': '\\(',
            ')': '\\)',
            '{': '\\{',
            '}': '\\}',
            '[': '\\[',
            ']': '\\]',
            '\"': '\\"',
            '\'': '\\\'',
            '\\': '\\\\'  # Escape the backslash itself
        }
        output_string = ''
        for char in input_string:
            if char in special_characters:
                output_string += special_characters[char]
            else:
                output_string += char
        return output_string


    def remove_escape_characters(self, input_string):
        """
        Removes escape characters from the input string.

        Args:
        input_string (str): The string to remove escape characters from.

        Returns:
        str: The string without escape characters.
        """
        # It's important to replace the escaped backslash first
        escape_sequences = ['\\\\', '\\(', '\\)', '\\{', '\\}', '\\[', '\\]', '\\"', '\\\'']
        for seq in escape_sequences:
            input_string = input_string.replace(seq, seq[-1])  # Replace each sequence with its last character
        return input_string
    


    def is_study_program_button(self, payload):
        """
        Checks if the 'study_program_name' pattern exists in the JSON payload string.

        Args:
        payload (str): The JSON payload string to check.

        Returns:
        bool: True if the pattern exists, False otherwise.
        """
        # Define the regex pattern to find 'study_program_name'
        pattern = r'"entity":"study_program_name"'
        
        # Search for the pattern in the payload
        match = re.search(pattern, payload)
        
        # Return True if a match is found, otherwise False
        return match is not None