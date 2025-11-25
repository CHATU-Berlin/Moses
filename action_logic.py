from rasa_sdk.events import SlotSet
import json
import markdown
import difflib
from .database_moses import DatabaseExecutor
from chatu.chatu_lib.config import Config
from chatu.chatu_lib.action_logic_base import ActionLogicBase
from sentence_transformers import SentenceTransformer
import torch
import re
from collections import defaultdict
from itertools import combinations

# transformer Version: 4.43.2

# lsof -i :2347

from dotenv import load_dotenv
#from openai import AsyncOpenAI, APIError, RateLimitError, AuthenticationError
# Load environment variables from a .env file
load_dotenv()

# Set the base URL for the OpenAI-compatible API
base_url = "https://chat-ai.academiccloud.de/v1"


# Specify the model name to use
chat_model_meta = "meta-llama-3.1-8b-instruct" 
#chat_model_meta = "gemma-3-27b-it"  
#chat_model_qwen = "qwen3-32b"

default_chat_model = chat_model_meta
chat_model_is_cont = "gemma-3-27b-it"
chat_model_correct_entity_type = "gemma-3-27b-it"



import time

'''
# Initialize the OpenAI client with API key and custom base URL
client = OpenAI(
    api_key=os.environ.get("CHATAI_API_KEY"),
    base_url=base_url,
    timeout=600
)
def call_openai(system_prompt, user_prompt, model = default_chat_model) -> str:
    """
    Async wrapper around `client.chat.completions.create`.
    """
    try:
        
        resp = client.chat.completions.create(
            model       = model,
            temperature = 0,
            messages    = [
                {"role": "system", "content": str(system_prompt)},
                {"role": "user",   "content": str(user_prompt)},
            ],
        )

        print("got response")
        time.sleep(.25)


        return resp.choices[0].message.content
    except (APIError, RateLimitError, AuthenticationError) as exc:
        # Re-raise so the caller sees the _actual_ failure reason.
        print(exc)
        #raise exc
'''
import requests
import time

def call_openai(system_prompt, user_prompt, max_length=2024, endpoint="http://0.0.0.0:5001/generate") -> str:
    """
    Synchronous wrapper around a local OpenAI-compatible HTTP API with retry logic.
    Sends a system and user prompt to the specified endpoint and returns the assistant's reply.
    Retries up to 3 times on failure.
    """
    payload = {
        "max_length": max_length,
        "messages": [
            {"role": "system", "content": str(system_prompt)},
            {"role": "user",   "content": str(user_prompt)},
        ]
    }

    max_retries = 3
    delay = 1  # seconds

    for attempt in range(1, max_retries + 1):
        try:
            response = requests.post(endpoint, json=payload)
            response.raise_for_status()
            result = response.json()
            print("got response")
            return result["generate"]
        except requests.exceptions.RequestException as exc:
            print(f"Request failed (attempt {attempt}/{max_retries}): {exc}")
            if attempt == max_retries:
                raise
            time.sleep(delay)




# make pandas pickle (done)
# use semantic search
# exclude zero resutl filters



config = Config(bot_name="mts")
# sqlite database path
db_path = config.get("mts_database_path")#"/home/adnan/workstation/shared/mydbfinal.db"
database_executor = DatabaseExecutor(db_path)


#model_name = 'paraphrase-multilingual-MiniLM-L12-v2'
#model_name = 'Qwen/Qwen3-Embedding-0.6B'
#model_name = 'thenlper/gte-large'
model_name = 'intfloat/multilingual-e5-large-instruct'
embedding_model = SentenceTransformer(model_name)#.to('cpu')

import pandas as pd
import logging

def get_language_filtered_database(language):
    # Define language postfix mapping (expandable)
    language_map = {
        "english":  ["en", "english"],
        "deutsch":  ["de", "german"]
    }

    if language.lower() not in language_map:
        raise ValueError(f"Unsupported language: {language}")

    target_postfixes = language_map[language.lower()]
    all_postfixes = [postfix for postfixes in language_map.values() for postfix in postfixes]

    # Load database
    logging.info("Start: Load Database")
    database = pd.read_pickle(config.get("mts_database_pkl"))
    logging.info("Done: Load Database")

    # Build column mapping: base name → selected language column
    columns_to_keep = {}
    for column in database.columns:
        base_name = column
        matched_postfix = None

        # Check if column matches any known postfix
        for postfix in all_postfixes:
            if column.endswith(f"_{postfix}"):
                base_name = column.replace(f"_{postfix}", "")
                matched_postfix = postfix
                break

        if matched_postfix:
            # Only keep if postfix belongs to target language
            if matched_postfix in target_postfixes:
                columns_to_keep[base_name] = column
        else:
            # Column without postfix → keep as-is
            columns_to_keep[base_name] = column

    # Filter and rename DataFrame
    filtered_database = database[[col for col in columns_to_keep.values()]].copy()
    filtered_database.rename(columns={v: k for k, v in columns_to_keep.items()}, inplace=True)

    # Replace floats, NaNs etc.
    float_columns = filtered_database.select_dtypes(include=['float']).columns
    filtered_database[float_columns] = filtered_database[float_columns].fillna(-1)
    filtered_database[float_columns] = filtered_database[float_columns].astype(int)

    if language == "english":
            filtered_database = filtered_database[(filtered_database["module_title_language"] == 'en') | (filtered_database["module_title_language"].isna())].copy()
    
    if language == "deutsch":
            filtered_database = filtered_database[(filtered_database["module_title_language"] == 'de') | (filtered_database["module_title_language"].isna())].copy()


    return filtered_database



database_en = get_language_filtered_database('english')
database_de = get_language_filtered_database('deutsch')



priority_order = [
    'study_program_id', 'study_program_name', 'study_program_description', 'study_program_degree_type', 'module_contact_person',
    'study_program_module_group', 'study_program_module_group_combined', 'study_program_institute', 'study_program_exam_regulation', 'event_semester', 'module_title', 
    'module_ects_credit_point', 'module_title_language', 'module_language', 'module_exam_language', 'module_learning_outcome', 'module_teaching_contents',
    'module_prerequisite', 'module_exam_type', 'module_exam_duration',
    'module_exam_description', 'module_registration_formalities',
    'module_recommended_literature', 'module_contact_email', 'module_lecture_script_electronic_form',
    'course_number', 'course_name', 'course_format', 'course_hours_per_week', 'course_effort_type',
    'event_days', 'event_time_description', 'event_start_hour', 'event_room_location', 'event_booking_datetime'
]


entity_groups = {

	'study_program_name' : ['study_program_id', 'study_program_name', 'study_program_description', 'study_program_degree_type', 
                         'study_program_module_group_combined', 'study_program_institute', 'study_program_exam_regulation', 'module_title'],
	
	'module_title' : ['event_semester', 'module_title','module_ects_credit_point', 'module_title_language', 'module_language', 'module_exam_language', 
                        'module_learning_outcome', 'module_teaching_contents', 'module_prerequisite', 'module_exam_type', 'module_exam_duration',
					    'module_exam_description', 'module_registration_formalities', 'module_recommended_literature', 'module_contact_email', 
                        'module_lecture_script_electronic_form', 'module_contact_person', 'course_name'],


    'course_name': ['course_number', 'course_name', 'course_format', 'course_hours_per_week', 'course_effort_type', 'event_booking_datetime'],

    'event_booking_datetime': ['event_days', 'event_time_description', 'event_start_hour', 'event_room_location', 'event_booking_datetime']


}

 

def append_no_duplicates(old_list, item):
    if item.lower() not in [l.lower() for l in old_list]:
        old_list.append(item)
    return old_list


def compute_similarities(input_str, df):
    # get similarity sorted values for a given column and an entity
    df = df.copy()
    df['similarity'] = df['value'].apply(lambda s: difflib.SequenceMatcher(None, input_str, s).ratio())
    df = df.drop_duplicates(keep="first").sort_values(by='similarity', ascending=False).reset_index(drop=True)
    return df





'''
def find_top_n_similar_strings(query_string, strings_list, entity_type, n=3, string_list_map=None, mapped_query = None):
    # Convert strings to lowercase for cosine similarity comparison
    lowercase_strings_list = [s.lower() if s is not None else None for s in strings_list]
    lowercase_query_string = query_string.lower()
    
    # Calculate embeddings for all lowercase strings plus the lowercase query string
    embeddings = model.encode(lowercase_strings_list + [lowercase_query_string], convert_to_tensor=True)
    # Calculate the magnitudes of the embeddings
    magnitudes = torch.norm(embeddings, dim=1)
    # Compute cosine similarity
    cosine_similarities = torch.matmul(embeddings[:-1], embeddings[-1]) / (magnitudes[:-1] * magnitudes[-1])

    if cosine_similarities.is_cuda:
        cosine_similarities = cosine_similarities.cpu()

    cosine_similarities = cosine_similarities.numpy()

    if string_list_map== None:
        df = create_similarity_dataframe(strings_list, entity_type, cosine_similarities, query_string, entity_type)
    else:
        df = create_similarity_dataframe(string_list_map, entity_type, cosine_similarities, mapped_query, entity_type)

    df.sort_values(by='similarity', ascending=False, inplace=True)

    return df.head(n)
'''


def get_detailed_instruct(task_description: str, query: str) -> str:
    return f'Instruct: {task_description}\nQuery: {query}'


def find_top_n_similar_strings(
    query_string: str,
    strings_list: list,
    entity_type: str,
    user_message: str,
    n: int = 3,
    string_list_map: list = None,
    mapped_query: str = None
):
    
    task_description = f"Given an entity value from user, retrieve most relevant entity values from the candidate list.\
        user message: {user_message} \n"

    # Construct input strings with instruction for the query only
    query_with_instruction = get_detailed_instruct(task_description, query_string)
    
    # Lowercase the list
    lowercase_strings_list = [s.lower() if s else '' for s in strings_list]
    
    # Compute embeddings
    input_texts = [query_with_instruction] + lowercase_strings_list
    embeddings = embedding_model.encode(input_texts, convert_to_tensor=True, normalize_embeddings=True)

    query_embedding = embeddings[0]
    candidate_embeddings = embeddings[1:]

    # Cosine similarity
    cosine_similarities = (candidate_embeddings @ query_embedding.T).cpu().numpy()

    # Prepare the result DataFrame
    df = create_similarity_dataframe(
        string_list_map if string_list_map else strings_list,
        entity_type,
        cosine_similarities,
        mapped_query if mapped_query else query_string,
        entity_type
    )

    df.sort_values(by='similarity', ascending=False, inplace=True)
    return df.head(n)

def create_similarity_dataframe(values, entity, similarities, input_value, input_entity):
    """
    Create a DataFrame with the given lists and strings.

    :param values: List of values to include in the 'value' column.
    :param entity: String representing the entity type for all rows.ƒ
    :param similarities: List of similarity scores for each value.
    :param input_value: String representing the input value.
    :param input_entity: String representing the input entity.
    :return: A pandas DataFrame with the specified structure.
    """
    # Create the DataFrame
    df = pd.DataFrame({
        'value': values,
        'entity': [entity] * len(values),
        'similarity': similarities,
        'input_value': [input_value] * len(values),
        'input_entity': [input_entity] * len(values)
    })
    return df


class Arguments(ActionLogicBase):

    returns = []

    def __init__(self, tracker, dispatcher, domain, intent=None, entities=None, slot_prefix="", payload_transformer=None):
        # Initialize common attributes
        self._init_common(tracker, dispatcher, domain, "mts")
        
        # Bot-specific parameters
        self.payload_transformer = payload_transformer
        self.slot_prefix = slot_prefix
        
        # Override intent/entities if provided
        if intent is not None:
            self.intent = intent["name"]
            self.confidence = intent["confidence"]
        if entities is not None:
            self.entities = pd.DataFrame(entities)
            self.entities = self.sort_entity_dataframe(self.entities)
        
        self.debug = tracker.get_slot('debug')
        
        # Override data slot handling for mts-specific prefix
        data_slot = self.tracker.get_slot(self.slot_prefix+'data')
        if data_slot is None or data_slot == "null":
            self.data = {}
        else:
            self.data = data_slot


        self.database = database_en if self.language == 'english' else database_de

        self.question_queue = self.data["question_queue"] if "question_queue" in self.data else []
        self.columns = self.data["columns"] if "columns" in self.data else []

        self.results = self.data["results"] if "results" in self.data else []
        self.results_count = len(self.results)
        self.entity_matches = []

        self.logging.info(f"{self.debug}, {self.tracker.latest_message['text']}")
        self.answers = []
        self.buttons = []
        self.results_table, self.dialog_state = None, None

        # if the last input changed something (wasn't an answer to a previous queue question) the queue might need to be disregarded

        self.entity_directory_path = config.get("mts_data_dir")+"entities"
        self.entity_values = pd.read_csv(config.get("mts_data_dir")+"generated/database_entity_values.csv")
        with open(config.get("mts_data_dir")+'entity_variables.json', 'r') as file:
            self.entity_variables = json.load(file)
        with open(config.get("mts_data_dir")+'column_clusters.json', 'r') as file:
            self.column_clusters = json.load(file)
        with open(config.get("mts_data_dir")+'column_groups.json', 'r') as file:
            self.column_groups_result = json.load(file)
        # only use columns that are declired in entity variables as not ignored
        self.columns_global = [entity for entity in self.entity_variables if self.entity_variables[entity]["ignore"] == False]


        self.entity_description = {
            key: value["description"]["definition"][self.language]
            for key, value in self.entity_variables.items()
            if not value.get("ignore", False)
            and "description" in value
            and "definition" in value["description"]
            and self.language in value["description"]["definition"]
            and (value.get("intent", False) or value.get("entity", False))
        }


        # remove ignored columns from generated entities list
        self.current_entities_corrected =  defaultdict(list)
        self.processed_inputs = set()
        self.last_not_button_user_message = None


        if self.intent == "resetall":
            self.last_not_button_user_message = "User reset everything"
        
        else:

            is_rasa_button = lambda s: bool(re.search(r'\/[a-zA-Z_][a-zA-Z0-9_]*\s*(\{.*\})?', s))

            previous_messages = []

            for event in reversed(self.tracker.events):
                if event.get("event") == "user":
                    text = event.get("text", "")
                    if not is_rasa_button(text):
                        previous_messages.append(text)

            # Reverse to chronological order: [older_msg, newer_msg]
            #previous_messages = list(reversed(previous_messages))

            print("User message list ordered")
            print(previous_messages)

            if len(previous_messages) > 0:
                self.last_not_button_user_message = previous_messages[0]


        # copy the last dialogue state before you process
        #self.last_dialogue_state = self.data["last_dialogue_state"] if "last_dialogue_state" in self.data else {}

    def run(self):

        self.setup_data_slot()
        self.process_intent()
        self.process_low_confidence_entities()
        self.process_entities()
        self.produce_entity_question()
        self.get_results()
        self.feedback_utters()
        self.produce_next_question()
        self.adjust_question_queue()
        self.answer()


    def feedback_utters(self):
        self.utter_template("default")

        messages = []
        dialog_state = {
            "requested_columns": "-",
            "filter": "-"
        }
        #if len(self.data["columns"]) > 0: self.utter("Columns: " + ", ".join(self.data["columns"]))
        if len(self.data["columns"]) > 0:
            requested_columns = ", ".join(self.entity_name(entity) for entity in self.data["columns"])
            messages.append(self.get_template('columns') + requested_columns)
            dialog_state["requested_columns"] = requested_columns

        if len(self.data["slots"]) > 0:
            filter = "<br>".join(["<br>".join([f"{self.entity_name(entity)}: {' + '.join(self.data['slots'][entity])}" for entity in self.data["slots"]])])
            messages.append(self.get_template('slots') +"<br>"+filter)
            dialog_state["filter"] = filter

        if len(messages) > 0:

            results = self.results.copy()
            # TODO: decide which columns need to be shown on the cards and in the resulting table
            # TODO: e.g. we could add an additional column named "card content"
            # turn module title into link

            #columns = ["module_title", "module_ects_credit_point", "study_program_name"]

            default_columns = ["module_number", "module_title", "module_ects_credit_point", "event_semester"]
            columns = self.data['columns'] + list(self.data['slots'].keys()) + default_columns
            results = results[columns].drop_duplicates(keep="first")
            results["module_link"] = ""
            results.loc[~results["module_number"].isna(), 'module_link'] = (
                results[~results["module_number"].isna()].apply(
                    lambda x: f"https://moseskonto.tu-berlin.de/moses/modultransfersystem/bolognamodule/ansehen.html?nummer={int(x.module_number)}",
                    axis=1
                )
            )

            def get_card_markdown(row):
                md = "|||\n"
                md += "|-------|-------|\n"
                for k, v in row.items():
                    if k in ["module_link", "module_title", "module_ects_credit_point"]: continue
                    if k in self.data["slots"] and len(self.data['slots'][k]) == 1: continue
                    if k in self.data["columns"]:
                        md += f"| **{self.entity_name(k)}** | **{v}** |\n"
                    else:
                        md += f"| {self.entity_name(k)} | {v} |\n"
                return md

            results["card_markdown"] = results.apply(get_card_markdown, axis=1)

            self.results_table = results.astype(str).to_dict("records")

            self.dialog_state = dialog_state

            button = {
                "title": self.get_template("reset_ask"),
                "payload": '/resetall{}'
            }

            button2 = {
                "title": self.get_template("reset_one"),
                "payload": '/reset{}'
            }
            self.utter(
                "\n\n".join(messages),
                buttons=[button, button2],
                send_result_table=True
            )

        self.display_results()

    def setup_data_slot(self):
        if "columns" not in self.data:
            self.data["columns"] = []
        if "irrelevant_entities" not in self.data:
            self.data["irrelevant_entities"] = []
        if "slots" not in self.data:
            self.data["slots"] = {}
        if "question_queue" not in self.data:
            self.data["question_queue"] = []


    def refresh_question_queue(self, entity_type):

        print("question_queue refreshing")


        # whenever there is a confirmed entity by user or llm
        # we need to refresh question queue by putting the question candidates into the self.entity, so that they can be processed again with new
        for question in self.question_queue[:]:


            # you have to add "entity": true for all the entity releted confirmation question
            if 'refresh' not in question:
                continue

            # these are basically intent releted confirmation question
            if question['refresh'] == False:
                continue

            if 'value' not in question:
                continue

            if 'entity' not in question:
                continue

            # only process the queued question that comes after in the priority order, cause the ones come before has no implication
            if priority_order.index(question['entity']) <= priority_order.index(entity_type):
                continue

            new_row = {
                "entity_index": len(self.entities),
                "entity_type": question['entity'],
                "entity": question['entity'],
                "value": question['value'],
                "confidence_entity": 0.95 # just a placeholder, BUT SHOULD WE USE THE ORIGINAL CONFIDENCE?? MAYBE THAT IS IMPORTANT FOR LOW CONFIDENCE ENTITIES
            }

            new_row_df = pd.DataFrame([new_row])

            self.entities = pd.concat([self.entities, new_row_df], ignore_index=True)
            self.entities = self.sort_entity_dataframe(self.entities)

            print("Current entity after queue refreshing")
            print(self.entities)

            # Remove the processed question
            self.question_queue.remove(question)            

            if (question['value'], question['entity']) in self.processed_inputs:
                self.processed_inputs.remove((question['value'], question['entity']))
        

    def adjust_question_queue(self):

        # Create a lookup table for priority
        priority_map = {entity: i for i, entity in enumerate(priority_order)}

        # Sort the question queue based on the entity priority
        self.question_queue.sort(key=lambda q: priority_map.get(q.get("entity"), float("inf")))



    def llm_entity_range_detection(self, entity_dataframe, current_message):
        print('inside llm_entity_range_detection')

        entity_dataframe = entity_dataframe.to_json(orient="records")

        system_prompt = """
            Think step-by-step. You are a entity range detector. Your job is to decide whether the **entity_dataframe** contains one or more entity *value* that user is asking as a range (from...to..) according to *current_message*.

            ### Inputs:

                - **entity_dataframe** – a JSON or the current output of the entity classifier, contains the entities detected for which there are multiple values.
                - **current_message**   – the user utterance from where the *entity_dataframe* was created


            ### Your task:

                - Ask yourself, did use user meant a range, or did the user meant independent values?
                - A range must have a start value and an end value, and the user must want things not only start *and* end value, but also everything in *between*. Otherwise its not a range.
                - For multiple entity values user meant as a range according to *current_message* (ex. from...to...), add them as range_start and range_end.
                - Range are usually asked by numbers, day or the weeks etc.
                - *important* Just because there are two values of an entity in the *current_message*, does not mean its a range. A range should be asking explicitly about values in between a range.
                - Be mindful, do your best reasoning.
                - You must output in one valid JSON.

            
            ### Output (valid JSON)

                ```json
                {
                    [   
                        {   
                            "reasoning": <string> , # a detailed step-by-step reasoning of your choice
                            "entity_type" : <str> , # entity
                            "is_range" : <boolean> , 
                            "range_start": <str> , # start value of the range from *entity_dataframe*
                            "range_end": <str> , # start value of the range from *entity_dataframe*
                        },
                        ... # add more if there are multiple

                    ]
                }
            """

        query = (
            f"entity_dataframe: {entity_dataframe}\n\n"
            f"current_message: {current_message}\n\n"
            f"Output JSON:"
        )

        reply = call_openai(system_prompt, query)

        print("raw reply")
        print(reply)

        # Extract the first JSON object in the text
        json_match = re.search(r"\{[^}]*\}", reply)
        json_text = json_match.group(0).strip() if json_match else None

        if not json_text:
            print("No JSON found in LLM reply.")
            return False

        try:
            json_data = json.loads(json_text)
            print('llm_entity_range_detection output:', json_data)
            return json_data.get("corrected_entity_dataframe", False)
        except json.JSONDecodeError:
            print("Invalid JSON from LLM.")
            return False



    def llm_is_continue(self, current_message, previous_user_messages, previous_dialogue_state, previous_result_table, entity_groups):
        print('inside llm_is_continue')

        previous_dialogue_state = json.dumps(previous_dialogue_state)
        previous_user_messages = json.dumps(previous_user_messages)

        system_prompt = """
            Think step-by-step. You are a classification assistant. Your job is to decide whether the **current_message** is a follow-up to the user’s **previous_user_messages** in an ongoing chat.

            ### Inputs
            1. **previous_user_messages** – ordered list of all prior user utterances.  
            2. **current_message**   – the latest user utterance to classify.  
            3. **previous_dialogue_state** – the structured JSON of intents and entities slot values
            4. **previous_result_table** – the tabular result filtered with that *previous_dialogue_state*, implicitely has all th slot entity_types and columns of *previous_dialogue_state* as columns
            5. **entity_groups** - a json dict that contain four major entity_type groups as keys,and their respective information attributes entity_types as a list, and one value in each of these lists (except for the last one) is link between these groups.

            
            ### important information about *entity_groups*
            - entity_groups defines four major entity groups, each mapping a high-level key entity_type to its related attribute list of entity_type.
            - Each group (except the last) includes one linking attribute that connects it hierarchically to the next group from parent to child. Attribute values of one group are parent/child to others based on this link.
            - If a group key or attribute entity_types also appears in *previous_dialogue_state* slots and *current_message* only contains requests/informs about its or its decendent group's attributes, it's likely a follow-up.
            - If *current_message* is informing/requesting one or more entity_types that are parent (or higher) to the top parent group attribute of *previous_dialogue_state* slots, it is probably now a follow-up query.
            
            
            ### What counts as a follow-up?
            - *Follow-up message*  is, if and only if *current_message* asks farther information about one or more existing modules of *previous_result_table*, or corrects information of *previous_dialogue_state*.
            - A *Follow-up message* should be asking to either add new columns to the existing list of columns in *previous_dialogue_state*, or implicitely asks to fartehr filter the *previous_result_table* by proposing new entity_values for new and existing entity_types in *previous_dialogue_state* slots, or both.
            - If the new message launches a different topic or lacks a clear semantic link, it is **not** a follow-up.
            - One *important* hint : if the answer to the *current_message* requires to remove one or more slots from *previous_dialogue_state*, it is *not a follow-up* question.
            - Another *important* hint : if the answer to the *current_message* only requires adding new column/key in the *previous_result_table*, it is a *follow-up* question.
            - if the *previous_result_table* is empty, that means there are no results for the *previous_dialogue_state*
            - when you have ``major doubt`` about whether *current_message* is a follow up or not, prioritise follow-up.
            - Another *important* hint : If the user *current_message* indicates that its a new question, then it is definately not a followup. 

            
            ### Output
            Return **exactly** this JSON (nothing else, no extra keys, no commentary):

            ```json
            {
                "reasoning" : <str>, # a short reasoning for your choice.
                "is_follow_up": <boolean>, # True if the *current_message* is a follow-up
                "confidence": "very_high" | "high" | "low"
            }
            """

        query = (
            f"previous_message: {previous_user_messages}\n\n"
            f"current_message: {current_message}\n\n"
            f"previous_dialogue_state: {previous_dialogue_state}\n\n"
            f"previous_result_table: {previous_result_table}\n\n"
            f"entity_groups: {entity_groups}\n\n"
            f"Output JSON:"
        )

        reply = call_openai(system_prompt, query)

        # Extract the first JSON object in the text
        json_match = re.search(r"\{[^}]*\}", reply)
        json_text = json_match.group(0).strip() if json_match else None

        if not json_text:
            print("No JSON found in LLM reply.")
            return False

        try:
            json_data = json.loads(json_text)
            print('llm_is_continue output:', json_data)
            return json_data.get("is_follow_up", False)
        except json.JSONDecodeError:
            print("Invalid JSON from LLM.")
            return False



    def ask_followup_confirmation(self):

        buttons = []

        entity = "module_title_itype"

        buttons.append({
                "title": self.get_template('no_button'),
                "payload": '/confirm+resetall{"'+entity+'":"None"}' # module_title_itype just as a placeholder
            })


        buttons.append({
                "title": self.get_template('yes_button'),
                "payload": '/confirm+resetall{"'+entity+'":"'+str(self.message)+'"}' # add a entity for it
            })



        '''
        
        # this is a follow up confirmation, there is no need to refresh it during qq refresh
        self.question_queue.append({
                "answers": ["It seems lke you are asking a new independent query, which is not a follow-up question. Would you like me to process this as a follow-up query?"],
                "buttons": buttons,
                "refresh": False
            })
        '''
        
        
        self.utter("It seems like you are asking a new independent query, which is not a follow-up question. Would you like me to process this as a follow-up query?", buttons)



    def merge_current_and_previous_dialogue_state(self):
        # Initialize if any slot or column is None
        self.data.setdefault("slots", {})
        self.last_dialogue_state.setdefault("slots", {})
        self.data.setdefault("columns", [])
        self.last_dialogue_state.setdefault("columns", [])

        # Merge slots
        merged_slots = {}

        all_keys = set(self.data["slots"].keys()).union(set(self.last_dialogue_state["slots"].keys()))
        for key in all_keys:
            current_values = self.data["slots"].get(key, [])
            previous_values = self.last_dialogue_state["slots"].get(key, [])
            # Preserve order and remove duplicates
            merged_values = []
            seen = set()
            for val in current_values + previous_values:
                if val not in seen:
                    seen.add(val)
                    merged_values.append(val)
            merged_slots[key] = merged_values

        # Merge columns, preserving order and removing duplicates
        merged_columns = []
        seen_columns = set()
        for col in self.data["columns"] + self.last_dialogue_state["columns"]:
            if col not in seen_columns:
                seen_columns.add(col)
                merged_columns.append(col)

        # Update self.data with merged result
        self.data["slots"] = merged_slots
        self.data["columns"] = merged_columns




    def process_intent(self):
        '''

        inform+request : ask if needs to be added or replaced? 
                        ex. Credit 3+6 or 3 should be replaced by 6
        inform+reset : if multiple entity values are there, remove the informed entity.
        '''
        self.logging.info(f"Intent: {self.intent}")
        self.logging.info(f"entities: {self.entities}")


        '''
         if self.intent == "confirm+resetall": # comes from user confirming the last message as not a follow up
            print("User confirmed its a new query")
            print(self.entities)
            if (self.entities['entity'] == "module_title_itype") & self.entities['value'] == "None":
            
                #do not process as follow-up
                print("User confirmed the quesry as independent query.")

            else:
                # process as flow-up
                self.merge_current_and_previous_dialogue_state()
                return       
        '''

        




        # this is for requested columns
        if self.intent == 'inform':
            if len(self.entities) > 0:
                if len(self.entities[self.entities["entity"].str.contains("_itype")]) > 0:
                    self.intent = 'inform+request'

        if self.intent == 'inform+confirm':
            entity_entity_values = self.entities[~self.entities["entity"].str.contains("itype")]

            for index, row in entity_entity_values.iterrows():
                self.refresh_question_queue(row['entity'])
            self.intent = 'inform'


        if self.intent in ['replace','inform+reset']:
            
            entity_entity_values = self.entities[~self.entities["entity"].str.contains("itype")]
            for index, row in entity_entity_values.iterrows():
                self.refresh_question_queue(row['entity'])


        if self.intent == "add":
            # added by utterance
            if "confidence_entity" in self.entities.columns:
                self.intent = "inform+add"




        is_rasa_button = lambda s: bool(re.search(r'\/[a-zA-Z_][a-zA-Z0-9_]*\s*(\{.*\})?', s))


        if not is_rasa_button(self.message):

            current_message = self.message
            previous_messages = []

            for event in reversed(self.tracker.events):
                if event.get("event") == "user":
                    text = event.get("text", "")
                    if text == current_message:
                        continue  # skip current message
                    if not is_rasa_button(text):
                        previous_messages.append(text)

            # Reverse to chronological order: [older_msg, newer_msg]
            previous_messages = list(reversed(previous_messages))


            if len(previous_messages) == 0: # in case of first message
                is_continue = True
            else:

                # ---- get the table (DataFrame or None) ---------------------------------
                nlg_result_df = self.get_nlg_table()

                # ---- convert to JSON or placeholder ------------------------------------
                if len(nlg_result_df) > 5:                 # table too large (your sentinel)
                    nlg_result_json = f"<Result table too large> Table columns: {nlg_result_df.columns.tolist()}"

                elif nlg_result_df.empty:                 # legitimate but empty table
                    nlg_result_json = "<Result table is empty>"

                else:                                     # normal, non-empty DataFrame
                    nlg_result_json = nlg_result_df.to_json(orient="records", indent=2)                
                
                '''
                 is_continue = self.llm_is_continue(
                    current_message,
                    previous_messages,
                    {
                        "intents":  self.data["columns"] + ["module_title"],
                        "entities": self.data["slots"]          # ← fixed key name
                    },
                    nlg_result_json,
                    entity_groups
                )                  
                '''
             
                
            

            is_continue = True

            if is_continue == False:

                self.utter("It seems like a you asked a new question, which is not a follow-up to your last question.", [])

                # it seems lke you are asking a new independent query, which is not a follow-up question.
                #self.ask_followup_confirmation()
                # once confirmed, reset slot and do nlu on last message

                #self.last_dialogue_state['columns'] = self.data["columns"].copy()
                #self.last_dialogue_state['slots'] = self.data["slots"].copy()

                self.data["columns"] = []
                self.data["slots"] = {}
                self.data["question_queue"] = []


        request = True if "request" in self.intent else False
        request_informed = True if "inform+request" == self.intent else False
        reset = True if "reset" in self.intent else False
        reset_informed = True if "inform+reset" == self.intent else False

        replace = True if "replace" in self.intent else False
        add = True if "add" in self.intent else False

        reset_all = True if "resetall" == self.intent else False

        if not (request or reset or add or reset_informed or replace or request_informed or reset_all): return

        if reset_all:
            # ask_resetall_question
            self.ask_resetall_question()
            return


        
        if reset:
            if len(self.entities) == 0:
               print("user asked reset with no intent or entity value, this is coming from specific filter removal")
               self.ask_exclude_question(list(self.data['slots'].keys()))        
        



        if len(self.entities) == 0:
            # meaning no i-intent or entities are detected from the uterance
            print('should utter what next, no entities. intent maybe?')
            self.utter(text = self.get_template('what_next'))
            return
        

                
        if len(self.entities[~self.entities["entity"].str.contains("_itype")]) > 0:
            if "inform" not in self.intent:
                self.intent = 'inform+'+self.intent

        if len(self.entities[self.entities["entity"].str.contains("_itype")]) > 0:
            if "request" not in self.intent:
                self.intent = 'request+'+self.intent


        '''

        
        # check if there are any range type values
        if not is_rasa_button(self.message):

            if len(self.entities[~self.entities["entity"].str.contains("_itype")]) > 0:

                entity_dataframe_for_llm = self.entities[~self.entities["entity"].str.contains("_itype")]
                entity_dataframe_for_llm = entity_dataframe_for_llm[["entity", "value"]]
                # Step 1: Count occurrences of each entity
                entity_counts = entity_dataframe_for_llm['entity'].value_counts()

                # Step 2: Get only entities that appear more than once
                duplicate_entities = entity_counts[entity_counts > 1].index
                # Step 3: Filter the DataFrame for those entities
                entity_dataframe_for_llm = entity_dataframe_for_llm[entity_dataframe_for_llm['entity'].isin(duplicate_entities)]
                entity_dataframe_for_llm["is_range"] = None

                print("before llm llm_entity_range_detection")
                print(entity_dataframe_for_llm)

                entity_dataframe_for_llm = self.llm_entity_range_detection(entity_dataframe_for_llm, self.message)

                print("After llm llm_entity_range_detection")
                print(entity_dataframe_for_llm)

        '''

        
        # FOR MULTIPLE SAME INTENTS
        # Step 1: Identify entities that end with '_itype'
        df_itype = self.entities[self.entities['entity'].str.endswith('_itype')]
        # Step 2: For each unique '_itype' entity, keep the one with highest confidence
        if 'confidence_entity' in df_itype.columns:
            df_itype_dedup = df_itype.sort_values('confidence_entity', ascending=False).drop_duplicates('entity')
        else:
            df_itype_dedup = df_itype.drop_duplicates('entity', keep='first')
        # Step 3: Get the rest of the dataframe (non '_itype' rows)
        df_other = self.entities[~self.entities['entity'].str.endswith('_itype')]
        # Step 4: Concatenate both parts to get the final filtered dataframe
        df_filtered = pd.concat([df_itype_dedup, df_other], ignore_index=True)
        # Optional: Reset index
        df_filtered = df_filtered.reset_index(drop=True)
        
        self.entities = df_filtered

        # this means remove all existing values in the slots for an entity type (as the user wants only the latest value to be in the slot)
        if replace:
             # remove the slot values except for the current value

            entity_entity_values = self.entities[~self.entities["entity"].str.contains("itype")]

            if len(entity_entity_values) > 0:

                print('processing intent replace')
                for index, row in entity_entity_values.iterrows():
                    
                    # if the slot is already there, remove all values one by one
                    if row["entity"] in self.data["slots"]:
                        existing_slot_values = self.data["slots"][row["entity"]]
                        for value in existing_slot_values[:]:  # Using list slicing to create a copy
                            # remove the values from an entity slot
                            self.remove_entity_value(row['entity'], value)
                        self.data["slots"][row["entity"]] = [row["value"]]
                        # drop this value from entities as it does not need to be processed by entity processing
                        self.entities = self.entities[self.entities["entity"] != row["entity"]].reset_index(drop=True)

                    # if the slot is not there, but user still asks for replacing (not the usal case)
                    else:
                        self.data["slots"][row["entity"]] = [row["value"]]


        if add:
            # add to the exiting list of values for an entity
            entity_entity_values = self.entities[~self.entities["entity"].str.contains("_itype")]

            if len(entity_entity_values) > 0:
                print('processing entity add')

                for index, row in entity_entity_values.iterrows():
                    
                    # if the slot is already there, remove all values one by one
                    if row["entity"] in self.data["slots"]:
                        if row["value"] not in self.data["slots"][row["entity"]]:
                            self.data["slots"][row["entity"]].append(row["value"])
                            self.entities = self.entities[self.entities["entity"] != row["entity"]].reset_index(drop=True)
                            self.refresh_question_queue(row['entity'])
                    # if the slot is not there, but user still asks for adding (not the usal case)
                    else:
                        self.data["slots"][row["entity"]] = [row["value"]]
                        self.refresh_question_queue(row['entity'])


            # get the column name in the utterance (type entity is a column name), usually they are requested
            type_entity_values = self.entities[self.entities["entity"].str.contains("itype")]
            type_entity_values = type_entity_values.copy()
            type_entity_values["entity"] = type_entity_values["entity"].str.replace("_itype", "", regex=False)


            # if there is one or more requested column in the utterance (sometimes the inform+request contains no type column)
            if len(type_entity_values) > 0:
                            
                # add the requested column name (type) to the targated columns (ask question for no direct match)
                targeted_columns = []
                for index, row in type_entity_values.iterrows():
                    if row['entity'] != "None":
                        targeted_columns.append(row['entity'])

                        '''
                        if row['entity'] not in self.columns_global or row.get("confidence_entity", 1.0) < 0.75:
                            if self.process_intent_confirmation(row['value'], row['entity']) == True:
                                # lower confidence intents confirmed by llm
                                targeted_columns.append(row['entity'])
                        else:                        
                        '''                
                # unlike inform+reset, the entities in inform+request dont need to be processed here, it will be processed automaticaly in entity processing
                combined = targeted_columns + self.data["columns"]
                # dont add same element twice
                seen = set()
                self.data["columns"] = [x for x in combined if x not in seen and not seen.add(x)]
                
    


        # in case of user askes to reset a particular column
        if reset or reset_informed:
            
            # get the column name in the utterance (type entity is a column name), usually they are requested
            type_entity_values = self.entities[self.entities["entity"].str.contains("itype")]
            type_entity_values = type_entity_values.copy()
            type_entity_values["entity"] = type_entity_values["entity"].str.replace("_itype", "", regex=False)

            # if there is one or more requested column in the utterance
            if len(type_entity_values) > 0:
                print("resetting column")

                # add the column name to the targated columns (ask question for no direct match)
                targeted_columns = []
                for index, row in type_entity_values.iterrows():
                    if row['entity'] != "None":
                        targeted_columns.append(row['entity'])

                        '''
                        if row['entity'] not in self.columns_global:
                            if self.process_intent_confirmation(row['value'],  row['entity'], row['confidence_entity']) == True:
                                targeted_columns.append(row['entity'])
                        else:                        
                        '''


                # remove the targeted columns from the data
                if len(targeted_columns) >= 1:
                    # process reset column
                    # then append intent to self.data["columns"]
                    for column in targeted_columns:
                        # if reset, reset the slots firsts for that column
                        self.remove_entity(column)
                        # remove the column entirely
                        if column in self.data["columns"]:
                            self.data["columns"].remove(column)
                            print("comumn removed")
            
            # get the entities
            entity_entity_values = self.entities[~self.entities["entity"].str.contains("itype")]

            if len(entity_entity_values) > 0:
                # if "reset" contains normal entity (with or without type), basically resetting/removing a particular value. This needs to be processed here, not in entity
                for index, row in entity_entity_values.iterrows():

                    if row['value'] != "None":
                        self.remove_entity_value(row['entity'], row['value']) # row['entity'] is entity type, row['value'] is list of values

                        # if there is no values in the slot after removing, then delete the slot altogather
                        if row['entity'] in self.data["slots"]:
                            if len(self.data["slots"][row['entity']]) < 1:
                                del self.data["slots"][row['entity']]
                                # if the slot is removed altogather, remove it also from columns
                                if row['entity'] in self.data["columns"]:
                                    self.data["columns"].remove(row['entity'])
            return
        

        # in case of reset or inform+reset
        if request_informed or request:
            print("request or inform+request called")

            # get the column name in the utterance (type entity is a column name), usually they are requested
            type_entity_values = self.entities[self.entities["entity"].str.contains("itype")]
            type_entity_values = type_entity_values.copy()
            type_entity_values["entity"] = type_entity_values["entity"].str.replace("_itype", "", regex=False)


            # if there is one or more requested column in the utterance (sometimes the inform+request contains no type column)
            if len(type_entity_values) > 0:
                            
                # add the requested column name (type) to the targated columns (ask question for no direct match)
                targeted_columns = []
                for index, row in type_entity_values.iterrows():
                    if row['entity'] != "None":
                        targeted_columns.append(row['entity'])

                        '''
                        if row['entity'] not in self.columns_global or row.get("confidence_entity", 1.0) < 0.75:
                            if self.process_intent_confirmation(row['value'], row['entity']) == True:
                                # lower confidence intents confirmed by llm
                                targeted_columns.append(row['entity'])
                        else:                        
                        '''     
                
                # unlike inform+reset, the entities in inform+request dont need to be processed here, it will be processed automaticaly in entity processing
                combined = targeted_columns + self.data["columns"]
                # dont add same element twice
                seen = set()
                self.data["columns"] = [x for x in combined if x not in seen and not seen.add(x)]

            return


    def produce_next_question(self):

        print('produce next question')

        # only need a next question when the question queue is empty
        # especially since questions in the question queue could change the outcome of this
        if len(self.question_queue) > 0: return

        #TODO: if there are no results left offer alternatives for certain set entity values
        #TODO: or just ask which one could be discarded / different for now
        if self.results_count < 1:
            return
        # if there are less than 6 result left, we don't need to specify anything
        if self.results_count < 6:
            return

        # get all entity columns of results
        filter_columns = [entity for entity in self.entity_variables if self.entity_variables[entity]["filter"] and entity not in list(self.data["slots"])]
        results = self.results[filter_columns].drop_duplicates(keep="first")

        nunique = results.nunique()
        # iterate nunique, ignore ones, prefer options with less than x choices (e.g., 5, 8, 10, or n/2)
        nunique = nunique[nunique > 1]
        results_length = len(results)
        max_options = min(int(2*results_length/3), 10) # maximum of 10 options for now
        nunique_less_than_max_options = nunique[nunique < max_options]
        if len(nunique_less_than_max_options) > 0:
            nunique = nunique_less_than_max_options

        # sort by number of occurrences (most occurring first)
        #stats = results[list(nunique.index)].drop_duplicates(keep="first").apply(pd.value_counts).agg(['mean', 'median']).T
        stats = results[list(nunique.index)].copy()
        stats = stats.drop_duplicates(keep="first")
        stats = stats.astype(str)
        stats = stats.apply(lambda x: pd.Series(x).value_counts())
        stats = stats.agg(['mean', 'median'])
        stats = stats.T
        stats = pd.concat([stats, nunique.rename('nunique')], axis=1).sort_values(by=['median', 'mean', 'nunique'])
        #print(stats)

        # especially if nothing changed since asking the last question...
        # if the only questions left are questions that are already asked, then do ask these questions

        if len(self.data["irrelevant_entities"]) > 0:
            # first filter "irrelevant_entities" by entities that are valid columns
            irrelevant_entities = [entity for entity in self.data["irrelevant_entities"]]
            if len(irrelevant_entities) > 0:
                relevant_entity_stats = stats[~stats.index.isin(irrelevant_entities)]
                if len(relevant_entity_stats) > 0:
                    stats = relevant_entity_stats
                else:
                    stats = stats[stats.index == [ie for ie in irrelevant_entities if ie in stats.index][0]]
        if len(stats) < 1: return
        next_entity = list(stats.index)[0]

        buttons = []
        entity_type_title = self.entity_name(next_entity)
        buttons.append({
            "title": self.get_template("no_pick", [entity_type_title]),
            "payload": '/inform{"' + next_entity + '":"None"}'
        })

        # Construct buttons with value name and frequency
        df = results[[next_entity]].copy().dropna().rename(columns={next_entity: "value"})
        df["entity"] = next_entity
        
        buttons.extend(self.entity_value_buttons(df))


        # this does not need to refresh as this does not trigger as long as there are values in question queue
        self.question_queue.append({
            "answers": [
                self.get_template("which",[entity_type_title, entity_type_title])],
            "buttons": buttons,
            "refresh": False
        })

        append_no_duplicates(self.data["irrelevant_entities"], next_entity)


    def entity_value_buttons(self, df, entity_confirmation=False):

        print("Entity value button append with count called")

        entities = list(df["entity"].unique())
        default_columns = ['module_title'] + list(self.data['slots'].keys())

        results = self.get_filtered_entity_value_candidates(entities[0], True)
        
        if len(results) == 0:
            results = self.database

        df = df.copy()[df["value"].astype(str).str.lower() != "nan"].drop_duplicates(keep="first")
        df["count"] = 0
        if "similarity" not in df.columns: df["similarity"] = 1

        results = results[list(set(default_columns+entities))].drop_duplicates(keep="first").copy()

        for entity in entities:
            # Build value_counts table
            value_counts = (
                results.dropna(subset=[entity, "module_title"])
                    .drop_duplicates(subset=[entity, "module_title"])
                    .groupby(entity)
                    .size()
                    .reset_index()
                    .rename(columns={entity: "value", 0: "count"})
            )

            value_counts["value"] = value_counts["value"].astype(str).str.strip()
            df["value"] = df["value"].astype(str).str.strip()

            # Filter df only for this entity
            df_entity = df[df["entity"] == entity].copy()

            # Merge on value
            df_entity = df_entity.merge(value_counts, on="value", how="left", suffixes=("", "_merged"))
            df_entity["count"] = df_entity["count_merged"].fillna(0).astype(int)
            df_entity = df_entity.drop(columns=["count_merged"])

            # Replace in original df
            df.loc[df["entity"] == entity, "count"] = df_entity["count"].values

        ####### if count is zero, but similarity high, do something

        # only add non zero count values , here non-zero means count after applying the already processed filters that are before the entity in priority order
        #df = df[(df["count"] > 0) | (df["similarity"] >= 0.85)]       
        df = df.sort_values(by=["count", "similarity"], ascending=False)

        # if there is more than one entity-type, mark the entity type?
        template = "entity_value_button" if len(df["entity"].unique()) < 2 else "entity_value_type_button"

        # do not give counts if its just entity confirmation
        if entity_confirmation == True:
                return [{
                "title": row["value"],
                "payload": '/add{"'+row["entity"]+'":"'+row["value"]+'"}'
            } for r, row in df.iterrows()]
        
        else:
            return [{
                "title": self.get_template(template, [str(row["value"]).title(), row["count"], self.entity_name(row["entity"])]),
                "payload": '/add{"' + row["entity"] + '":"' + str(row["value"]) + '"}' # was just in
            } for r, row in df.iterrows()]        
        


    def entity_name(self, entity):
        return self.entity_variables[entity]["title"][self.language] if entity in self.entity_variables else entity.replace('_', ' ').title()



    def produce_cluster_question(self, columns, entity_value, entity_type):

        print('calling cluster question : because llm could not determine what it is')

        print(columns)

        buttons = []
        buttons.append({
                "title": self.get_template("none_button"),
                "payload": '/request{}'
            })

        if entity_type not in columns:
            buttons.append({
                "title": f"{self.entity_name(entity_type)}",
                "payload": '/inform+confirm{"'+entity_type+'":"'+entity_value+'"}'
            })

        for column in columns:
            buttons.append({
                "title": f"{self.entity_name(column)}",
                "payload": '/inform+confirm{"'+column+'":"'+entity_value+'"}'
            })


        # this does not need to be refreshed as this is intent releted question, and the entity_value here might not be correct
        self.question_queue.append({
                "answers": [self.get_template("column_cluster", [entity_value])],
                "buttons": buttons,
                "refresh": False,
                "entity" : entity_type,
                "value": entity_value
            })


    def llm_find_top_n_similar_intents(self, entity_value, full_message, entity_description, top_n=3):

        entity_description = json.dumps(entity_description, indent=2)

        system_prompt = """
        You are an expert in language understanding and semantic matching. Your task is to identify the most semantically relevant **entity types** for a given **query string**, based on a set of detailed entity descriptions.

        Inputs:

            - **full_message**: The query where the *entity_value* was detected from.
            - **entity_value**: An entity value extracted from *full_message*, it can be imperfect in terms of spellig, formatting, start and closing boundery etc.
            - **entity_description**: A JSON object where each key is an entity type and each value is a detailed natural language description of that entity type.
            - **top_n**: The number of most relevant entity types to return.

        Instructions:

        1. Analyze the *full_message* to understand the context of *entity_value*.
        3. Rank all entity types in **entity_description** by how well their descriptions semantically match the **entity_value** in *full_message* context.
        4. Consider semantic similarity, concept matching, paraphrasing, format compatibility, translation equivalence, and context alignment.
        5. Favor entity types whose descriptions **directly or closely match** to the posible entity_type of the *entity_value* in *full_message*.
        6. Return only the **top_n or less** most relevant entity types, sorted from most to least similar.

        Output Format (strictly JSON):
        
        {
            "reasoning": "<str>", # a short reasoning for your output
            "top_entity_types": ["<entity_type_1>", "<entity_type_2>", ..., "<entity_type_n>"], # sorted with confidence
            "confidence": "low|high|very_high" # how confident you are about the first element of *top_entity_types* list <entity_type_1> being the correct entity_type of *entity_value*
        }

        """


        query = (
            f"query_string: {entity_value}\n"
            f"full_message: {full_message}\n"
            f"entity_description: {entity_description}\n"
            f"top_n: {top_n}\n"
            f"Output JSON:"
        )

        reply = call_openai(system_prompt, query)

        # Extract the first JSON object in the text
        json_match = re.search(r"\{[^}]*\}", reply)
        json_text = json_match.group(0).strip() if json_match else None

        print('top n similarity intent llm output')
        print(json_text)

        if not json_text:
            print("LLM did not return a valid JSON.")
            return []

        try:
            result = json.loads(json_text)
            print('llm intent pick ====')
            print(result.get("top_entity_types"))
            return result.get("top_entity_types", []), result.get("confidence", None)
        except json.JSONDecodeError:
            print("Failed to parse LLM output as JSON.")
            return []


    def llm_select_entity(self, entity, entity_value, candidate_dict, message):

        print('inside llm selector')
        candidate_dict = json.dumps(candidate_dict, ensure_ascii=False)

        system_prompt = '''
            This is a selection problem. You will be given an *entity_type*, an *entity_value*, list of candidate values as *candidate_dict* and a user *message*. \
            You task is to find and select the most similar candidate form *candidate_dict* that is semantically the same as *entity_value*.\
            You are also given the *message* to understand the context.
            
            - For *entity_value* that contain numbers, you look for the exact value (formatting can vary) in the *candidate_dict*. If the number does not exist in the  *candidate_dict*, no match should be found.
            - For strings, you look for most similar synonym, nearest spelling, semantical similarity or a direct translation in the *candidate_dict*
            - Be *very careful about being very_high confident* for the direct translations, it should be a translation with *same meaning* for you to be very_high confident.
            - For translated similarities, first translate the both source and target to english and then match similarity.
            - *candidate_dict* is sorted based on some similarity to *entity_value* but its not perfect, so I ask you task expertise
            - You also assign a confidence rating of your choice (very_high/high/low). Only assign very_high if it's an almost direct match or direct translation.
            - Only return one *most_similar_value* from *candidate_dict*. 
            - Always prefer the closest match, but in case of multiple highly close matches, prioritize candidates with `filter_removed == False`. But keep your confidence 'high' in that case.
            - Candidate that is a direct translation to the *entity_value* are preferable.
            - Return None in case of low confidence, or if there is no suitable candidate.
            - You have to give the output in a valid JSON format.
            - Be quick to give the output, time is important.


            Input:

            - **entity_type** , it tells you what type of values are in *entity_value* and *candidate_dict* 
            - **entity_value** , which is an input value, for which you choose a candidate from the *candidate_dict*
            - **candidate_dict** , which is a collection of candidates to match with the *entity_value*, with additional `filter_removed` flag for each
            - **message** , contains the muser message from where the entity is detected


            Output JSON format (Only this format, no additional text after this):

            {
                "reasoning": "<str>", # a detailed reasoning for your choice
                "most_similar_value": "<str>", # most similar value,'None' in case of lower confidence
                "confidence": "<str>", # very_high/high/low
            }

        '''

        query = (
            f"entity_type: {entity}, \n\n entity_value: {entity_value}, \n\n candidate_dict: {candidate_dict}\n\n, message : {message}\n\n, Output JSON:"
            
        )
        try:
            reply = call_openai(system_prompt, query)

            # Extract the first JSON object in the text (first { to first })
            json_match = re.search(r"\{[^}]*\}", reply)
            if not json_match:
                return None, "low"

            json_text = json_match.group(0).strip()
            json_data = json.loads(json_text)

            print(json_data)

        except json.JSONDecodeError as e:
            return None, "low"
        except ValueError as e:
            return None, "low"
        except Exception as e:
            return None, "low"

        if json_data["most_similar_value"] == 'None' or json_data["most_similar_value"] == None:
            return None, "low"

        return json_data["most_similar_value"], json_data["confidence"]

    def produce_entity_question(self):

        if "inform" not in self.intent: return
        if "inform+reset" in self.intent: return
        if len(self.entity_matches) < 1: return

        print("calling normal entity question========")

        self.processed_inputs = set()


        while True:

            self.entity_matches = self.sort_entity_dataframe(self.entity_matches)

            '''
            print("Entity total dataframe")
            print(self.entities)

            print("Entity match total dataframe")
            print(self.entity_matches)              
            '''

            # Step 1: Preserve original entity order
            entity_order = self.entity_matches['entity'].drop_duplicates().tolist()
            self.entity_matches['entity'] = pd.Categorical(self.entity_matches['entity'], categories=entity_order, ordered=True)

            # Step 2: Sort by entity (in original order) and similarity within each entity group
            entity_matches = (
                self.entity_matches
                .copy()
                .sort_values(by=["entity", "similarity"], ascending=[True, False])
                .drop_duplicates(subset=["entity", "value"], keep="first")
                .reset_index(drop=True)
            )

            # Get all (input_value, entity) pairs not yet processed
            all_pairs = list(zip(entity_matches["input_value"], entity_matches["entity"]))
            remaining_pairs = [pair for pair in all_pairs if pair not in self.processed_inputs]

            if not remaining_pairs:
                break

            input_value, entity = remaining_pairs[0]
            self.processed_inputs.add((input_value, entity))

            df = entity_matches[entity_matches["input_value"] == input_value]   # in rare cases like 6 being both cp and time, this might break

            entity = list(df["entity"])[0]
            filter_removed = df["filter_removed"]
            hight_similarity = df["hight_similarity"]

            last_considered_filter = list(df["last_considered_filter"])[0]
            if last_considered_filter is not None:
                last_considered_filter = self.entity_name(last_considered_filter)

            entity_type_title = self.entity_name(entity)
            entity_candidate_list = list(df["value"].unique())
            entity_candidate_df = df[["value", "filter_removed"]].copy().drop_duplicates(keep="first")
            entity_candidate_df = entity_candidate_df.to_dict(orient="records")

            process_normally = False
            is_top_match = False


            #exact match
            choosen_entity_value = None
            confidence = None

            normalized_input = input_value.strip().lower()
            matched_value = next((val for val in entity_candidate_list if val.lower() == normalized_input), None)


            if matched_value:
                choosen_entity_value = matched_value
                confidence = "very_high"
                hight_similarity = pd.DataFrame([True])
                process_normally = True
                is_top_match = True
                print("top match considered , not calling llm!!!!!!!!!!!!")
            else:
                choosen_entity_value, confidence = self.llm_select_entity(entity_type_title, input_value, entity_candidate_df, self.message)

            print(entity_candidate_list)
            print('chosen entity value :' + str(choosen_entity_value))



            if choosen_entity_value is not None and confidence not in ["low"]:
                
                self.current_entities_corrected[entity].append(choosen_entity_value)

                value_already_in_slot = False
                
                if entity in self.data['slots']:
                    if choosen_entity_value in self.data['slots'][entity]:
                        value_already_in_slot = True
                
                if not value_already_in_slot:
                    process_normally = False

                    #entity_values were there after removing criterias, 
                    if True in filter_removed.values:

                        # but none of them has high similarity (wanted 9cp, but there are 3 and 6 cp after removing criteria)
                        if False in hight_similarity.values:
                            print('111')

                            if confidence in ["high", "very_high"]:
                                # pocess normally means just add it in the data slot.
                                process_normally = True
                            
                        # entity_values are with high similarity
                        else:
                            print('112')

                            if confidence in ["high","very_high"]:
                                # pocess normally
                                process_normally = True

                            if confidence in ["low"]:   

                                buttons = []

                                buttons.append({
                                            "title": self.get_template("yes_button"),
                                            "payload": '/add{"'+entity+'":"'+choosen_entity_value+'"}'
                                        })  

                                buttons.append({
                                        "title": self.get_template("no_button"),
                                        "payload": '/request{}'
                                    })


                                # this need to be refreshed as a new value in the data slot ight change it
                                self.question_queue.append({
                                        "answers": [f'There is no {entity_type_title} with a value {choosen_entity_value} given the current value of {last_considered_filter}. Would you still like to add {choosen_entity_value} {entity_type_title} in the filter?'],
                                        "buttons": buttons,
                                        "entity": entity,
                                        "value": input_value,
                                        "refresh": True                                    
                                    })


                    #entity_values were there even before  removing criterias
                    else:

                        # but none of them has high similarity (wanted 9cp, but there are 3 and 6 cp after removing criteria)
                        if False in hight_similarity.values:

                            print('211')

                            if confidence in ["high","very_high"]:
                                # even if its very high, thats because the total list of entity values were given , just to correct the typed entity value
                                # but adding this to the data slot make sense as the user probably asked for it. But we can also suggest to remove it.
                                process_normally = True


                            # only ask this is llm is not confident enough for the choosen value
                            # even if similarity scores are lower, as llm found high confident match while no criteria was removed, the value is probably a translation or something
                            temp_entity = {}
                            temp_entity['entity'] = entity
                            entity_values = self.get_entity_list_with_prior_filter(temp_entity)

                            entity_candidate_list = []
                            if not entity_values.empty:
                                entity_values = entity_values[entity_values["entity"] == temp_entity['entity']].copy()
                                entity_candidate_list = list(entity_values["value"].unique())

                            # the llm choosen value is also in the filtered entity value list (9 cp was choosen and the fintered list is [9,3,6])
                            # process normally in this case
                            if choosen_entity_value in entity_candidate_list:
                                process_normally = True

                            else:
                                print('211-1')
                               
                                # if its not only value in the slot
                                if entity in self.data['slots']:
                                    # add it to the data slot anyway, but the value may not be correct or may result into no tables
                                    process_normally = True

                                    # ask to remove it

                                    buttons = []
                                    buttons.append({
                                            "title": self.get_template("no_button"),
                                            "payload": '/request{}'
                                        })
                
                                    buttons.append({
                                        "title": f"Remove {choosen_entity_value} {entity_type_title}",
                                        "payload": '/inform+reset{"'+entity+'":"'+choosen_entity_value+'"}'
                                    })


                                    # this need to be refreshed as a new value in the data slot might change it
                                    self.question_queue.append({
                                            "answers": [f'One of your requested {entity_type_title} value {choosen_entity_value} may not be possible with the currently selected filters. Would you like to remove it?'],
                                            "buttons": buttons,
                                            "entity": entity,
                                            "value": input_value,
                                            "refresh": True

                                        })
                               
                                # only value
                                else:
                                    print('212')
                                    
                                    # add it to the data slot anyway, but the value may not be correct or may result into no tables
                                    process_normally = True

                                    # suggest values to replace this

                                    buttons = []
                                    buttons.append({
                                            "title": self.get_template("no_button"),
                                            "payload": '/request{}'
                                        })

                                    for entity_candidate in entity_candidate_list:
                
                                        buttons.append({
                                            "title": f"{entity_candidate}",
                                            "payload": '/inform+replace{"'+entity+'":"'+entity_candidate+'"}'
                                        })


                                    
                                    # # this need to be refreshed as a new value in the data slot might change it
                                    self.question_queue.append({
                                            "answers": [f'One of your requested {entity_type_title} value {choosen_entity_value} value may not be possible with the currently selected filters. Here are some alternative values you can choose. Would you like to replace the value?'],
                                            "buttons": buttons,
                                            "entity": entity,
                                            "value": input_value,
                                            "refresh": True
                                        })
                        

                        # entity_values are with high similarity (best case scenerio)
                        # user aske for 9 cp and 9 cp is in the list of filtered entity value list
                        else:
                            print('311')
                            if confidence in ["very_high"]: # mabe also include high
                                process_normally = True

                            else:
                                print('312')

                                # do not process normally here, ask user to select, because there may be ambegious values

                                buttons = []
                                buttons.append({
                                        "title": self.get_template("no_pick", [entity_type_title]),
                                        "payload": '/request{}'
                                    })


                                buttons.extend(self.entity_value_buttons(df))


                                 # this need to be refreshed as a new value in the data slot might change it
                                self.question_queue.append({
                                        "answers": [f'It seems like your requested value {input_value} for {entity_type_title} does not exist given the current {last_considered_filter} criterias.  Please select an alternative {entity_type_title} from this list. I would suggest {choosen_entity_value}'],
                                        "buttons": buttons,
                                        "entity": entity,
                                        "value": input_value,
                                        "refresh": True
                                    })
                        
                # means just add it to the data slot
                if process_normally:
                    print('411')
                    # you are not going to add a value in the data slot if the question queue has a question about and entity 
                    # that appears prior to 


                    if entity not in self.data["slots"]:
                        self.data["slots"][entity] = [choosen_entity_value]

                        # if no results, then say
                        # i have added xxxxx, for which there are no results. you should consider yyy,zzz as value
                        self.get_results()
        
                        if len(self.results) == 0:

                            print('411-2')

                            buttons = []
                            buttons.append({
                                    "title": self.get_template("correct_pick", [entity_type_title]),
                                    "payload": '/request{}'
                                })

                            buttons.extend(self.entity_value_buttons(df)) # values without removing filter
                                # this need to be refreshed as a new value in the data slot might change it
                            
                            
                            self.question_queue.append({
                                    "answers": [f'I have added <b>{choosen_entity_value}</b> as <b>{entity_type_title}</b> based on your requested value <b>{input_value}</b>. But there are no results for this, given the selected filters. You should consider the following values.'],
                                    "buttons": buttons,
                                    "entity": entity,
                                    "value": input_value,
                                    #"refresh": True,
                                    "priority": False
                                })                            
                            

                            
                        # if the results are not zero
                        else:

                            if not is_top_match: # not top match
                                print('411-3')

                                buttons = []
                                buttons.append({
                                        "title": self.get_template("correct_pick", [entity_type_title]),
                                        "payload": '/request{}'
                                    })


                                buttons.extend(self.entity_value_buttons(df)) # values without removing filter
                                    # this need to be refreshed as a new value in the data slot might change it


                                
                                self.question_queue.append({
                                        "answers": [f'I have added <b>{choosen_entity_value}</b> as <b>{entity_type_title}</b> based on your requested value <b>{input_value}</b> because there are some results for this value, given the selected filters. You can also consider the following values.'],
                                        "buttons": buttons,
                                        "entity": entity,
                                        "value": input_value,
                                        #"refresh": True,
                                        "priority": False
                                    })                                
                                
                                


                        self.refresh_question_queue(entity)

                    else:

                        
                        print("661")
                        if choosen_entity_value in self.data["slots"][entity]:
                            # value already is in entity slot
                            print(f"{choosen_entity_value} already in slot")
                        else:

                            has_difference = False
                            if entity in self.current_entities_corrected and entity in self.data["slots"]:
                                has_difference = any(
                                    val not in self.current_entities_corrected[entity]
                                    for val in self.data["slots"][entity]
                                )


                            if "add" in self.intent or "replace" in self.intent:
                                has_difference = False 

                            
                            # if data slot contains value which is not in current_entities_corrected
                            # meaning we have to ask add or replace question
                            if has_difference == True:
                                self.produce_entity_question_for_adding_new_value(entity, choosen_entity_value)
                            else:
                                self.current_entities_corrected[entity].append(choosen_entity_value)
                                append_no_duplicates(self.data["slots"][entity], choosen_entity_value)
                                
                                # if no results, then say
                                # i have added xxxxx, for which there are no results. you should consider yyy,zzz as value

                                self.get_results()
                
                                if len(self.results) == 0:

                                        print("662")


                                        buttons = []
                                        buttons.append({
                                                "title": self.get_template("correct_pick", [entity_type_title]),
                                                "payload": '/request{}'
                                            })


                                        buttons.extend(self.entity_value_buttons(df)) # values without removing filter

                                        
                                        
                                        # this need to be refreshed as a new value in the data slot might change it
                                        self.question_queue.append({
                                                "answers": [f'I have added <b>{choosen_entity_value}</b> as <b>{entity_type_title}</b> based on your requested value <b>{input_value}</b>. But there are no results for this given the selected filters. You should consider the following values.'],
                                                "buttons": buttons,
                                                "entity": entity,
                                                "value": input_value,
                                                "refresh": True,
                                                "priority": False
                                            })                                        
                                            

                                else:

                                    if not is_top_match:
                                        print("663")


                                        buttons = []
                                        buttons.append({
                                                "title": self.get_template("correct_pick", [entity_type_title]),
                                                "payload": '/request{}'
                                            })


                                        buttons.extend(self.entity_value_buttons(df)) # values without removing filter




                                        
                                        # this need to be refreshed as a new value in the data slot might change it
                                        self.question_queue.append({
                                                "answers": [f'I have added <b>{choosen_entity_value}</b> as <b>{entity_type_title}</b> based on your requested value <b>{input_value}</b> because are some results for this value, given the selected filters. You can also consider the following values.'],
                                                "buttons": buttons,
                                                "entity": entity,
                                                "value": input_value,
                                                "refresh": True,
                                                "priority": False
                                            })                                        
                                        


                                self.refresh_question_queue(entity)
                        
                # remove entity after adding to data slot
                print("entity removed after processing from self.entities :" + str(entity)+" : "+str(input_value))
                self.entities = self.entities[~((self.entities['entity'] == entity) & (self.entities['value'] == input_value))]
                
                
                # do we or do we not dete also from entity_matches here? 
                self.process_entities()

                # Loop continues with updated self.entity_matches
                continue

            # this happens when there is a no candidate value chosen by llm with high or very_high confidence
            else:
                print('511')

                # suggest from non filtered similarity entity_values

                entity_values = self.entity_values[self.entity_values["entity"] == entity].copy()
                temp_entity = {}
                temp_entity['entity'] = entity 
                temp_entity['value'] = input_value
                sim_df = self.get_similarity_matched_candidates(temp_entity, entity_values)

                df = pd.concat([df, sim_df]).drop_duplicates(keep="first")
                df.sort_values(by="similarity", ascending=False, inplace=True)     

                buttons = []
                buttons.append({
                    "title": self.get_template("no_pick", [entity_type_title]),
                    "payload": '/request{}'
                })
                
                print("THIS IS CALLED")

                buttons.extend(self.entity_value_buttons(df[:10]))


                # this need to be refreshed as a new value in the data slot might change it
                self.question_queue.append({
                    "answers": [self.get_template("understood", [entity_type_title, input_value.title(), entity_type_title])],
                    "buttons": buttons,
                    "entity": entity,
                    "value": input_value,
                    "refresh": True

                })

                # remove entity after adding toquestion queue ??
                self.entities = self.entities[~((self.entities['entity'] == entity) & (self.entities['value'] == input_value))]
                self.entity_matches = self.entity_matches[~((self.entity_matches['entity'] == entity) & (self.entity_matches['input_value'] == input_value))]

                self.process_entities()
                # Loop continues with updated self.entity_matche



                continue  # Try next input_value if selection failed

    
    
    def process_intent_confirmation(self, itype_entity_value, itype_entity): # for request columns 

        print("calling intent confirmation")

        if self.intent not in {"inform+request", "request", "reset"}: return

        intent_list = [entity for entity in self.entity_variables if self.entity_variables[entity]["intent"] == True]

        filtered_intent_description = {
            key: value for key, value in self.entity_description.items() if key in intent_list
        }

        if "_itype" in itype_entity_value: # the value contains _itype because of rasa synonyms
            itype_entity_value = self.message

        candidates, confidence = self.llm_find_top_n_similar_intents(self.message, self.message,  filtered_intent_description) # itype_entity,  confidence
        

        match_found = False

        if itype_entity.replace("_itype", "") in candidates:
            # lower confidence intent confirmed by llm,
            return True
        else:
            # lower confidence intent couldn't be confirmed by llm, ignore this intent
            return False
        

    def produce_entity_question_for_reset(self, entity_type, candidates):
        # call this if an entity is asked to reset, but doesn not have a direct match in the slots

        print("calling special entity question for resetting entity type")

        #if not ("reset" in self.intent or "replace" in self.intent): return
        if not ("reset" in self.intent): return

        buttons = []
        entity_type_title = self.entity_name(entity_type)

        buttons.append({
                "title": self.get_template("no_pick", [entity_type_title]),
                "payload": '/inform+reset{"'+entity_type+'":"None"}'
            })

        # get the recognized entity value with the highest confidence first
        for candidate in candidates:

            buttons.append({
                "title": candidate,
                "payload": '/inform+reset{"'+entity_type+'":"'+candidate+'"}'
            })

         # this does not need to be refreshed as this is only triggered after user ask for resetting and the candidates are on the data slot already
        self.question_queue.append({
                "answers": [self.get_template("reset", [entity_type_title, entity_type_title])],
                "buttons": buttons,
                "refresh": False
            })
        


        
    def produce_entity_question_for_adding_new_value(self, entity_type, entity_value):
        # add/replace question

        if "add" in self.intent: return
        if "replace" in self.intent: return

        print("calling special entity question for adding/replacing new value")

        #if "inform" not in self.intent: return

        buttons = []
        entity_type_title = self.entity_name(entity_type)

    
        # add with existing slots
        buttons.append({
                "title": self.get_template("add_button"),
                "payload": '/add{"'+entity_type+'":"'+entity_value+'"}'
            })

        # add only the new value
        buttons.append({
                "title": self.get_template("replace_button"),
                "payload": '/replace{"'+entity_type+'":"'+entity_value+'"}'
            })
        

        # add with existing slots
        buttons.append({
                "title": self.get_template("none_button"),
                "payload": '/request{}'
            })


        # this is an add/replace question, so we can ignore it. but maybe it is a good idea to refresh this too
        self.question_queue.append({
                "answers": [self.get_template("add_or_replace", [entity_type_title, entity_value, entity_type_title])],
                "buttons": buttons,
                "entity": entity_type,
                "refresh": False

            })

    def ask_resetall_question(self):

        print('asking confirmation for reset all')

        if self.intent != "resetall" : return

        buttons = []

        buttons.append({
                    "title": self.get_template("yes_button"),
                    "payload": '/confirm+resetall{}'
                })  

        buttons.append({
                "title": self.get_template("no_button"),
                "payload": '/request{}'
            }) 
        
        # reset all, no need to refresh
        self.question_queue.append({
                "answers": [self.get_template("resetall")],
                "buttons": buttons,
                "refresh": False
            })


    def suggest_minimal_removal_filters(self):
        slots = self.data.get("slots", {})
        if not slots:
            return [], {}

        slot_keys = list(slots.keys())
        database = self.database.copy()
        entity_candidates_by_removed_slot = {}

        # Step 1: collect candidate values for each individual slot removal
        for key_to_test in slot_keys:
            criteria_keys = [k for k in slot_keys if k != key_to_test]

            request = {"criteria": {}}
            for k in criteria_keys:
                request["criteria"][k] = [
                    str(int(v)) if isinstance(v, float) else str(v).lower()
                    for v in slots[k]
                ]

            data = database.copy()
            for column, criteria_list in request["criteria"].items():
                if column not in data.columns:
                    continue
                regex = '|'.join([re.escape(c) for c in criteria_list])
                data = data[data[column].astype(str).str.lower().str.contains(regex, na=False)]

            # Collect candidate values for the slot that was removed
            if key_to_test in data.columns and not data.empty:
                candidates = data[key_to_test].dropna().drop_duplicates().tolist()
                entity_candidates_by_removed_slot[key_to_test] = candidates

        # Step 2: Find the minimal set of slot keys to remove that yields non-empty results
        for r in range(1, len(slot_keys) + 1):
            removable_combos = sorted(
                combinations(slot_keys, r),
                key=lambda combo: [slot_keys.index(k) for k in combo],
                reverse=True
            )

            for remove_keys in removable_combos:
                keep_keys = [k for k in slot_keys if k not in remove_keys]

                request = {"criteria": {}}
                for k in keep_keys:
                    request["criteria"][k] = [
                        str(int(v)) if isinstance(v, float) else str(v).lower()
                        for v in slots[k]
                    ]

                data = database.copy()
                for column, criteria_list in request["criteria"].items():
                    if column not in data.columns:
                        continue
                    regex = '|'.join([re.escape(c) for c in criteria_list])
                    data = data[data[column].astype(str).str.lower().str.contains(regex, na=False)]

                if not data.empty:
                    return list(remove_keys), entity_candidates_by_removed_slot

        # No combination worked
        return slot_keys, entity_candidates_by_removed_slot




    
    def ask_exclude_question(self, entities):

        buttons = []

        buttons.append({
                    "title": self.get_template("no_button"),
                    "payload": '/reset{}'
                })  

        for entity in entities:

            itype_entity = entity+ '_itype'

            buttons.append({
                    "title": self.entity_name(entity),
                    "payload": '/reset{"'+itype_entity+'":"'+entity+'"}'
                }) 
            
        # reset intent, no need to refresh
        self.question_queue.append({
                "answers": [self.get_template("remove_filter")],
                "buttons": buttons,
                "refresh": True
            })

    def sort_entity_dataframe(self, entity_df):
        # Define your priority order

        if entity_df is None or entity_df.empty:
            return entity_df

        # Create a priority mapping: entity → index
        priority_map = {name: idx for idx, name in enumerate(priority_order)}

        # Apply a new column 'priority' to the DataFrame
        entity_df['priority'] = entity_df['entity'].apply(lambda e: priority_map.get(e, float('inf')))

        # Sort the DataFrame by priority
        sorted_df = entity_df.sort_values(by='priority').drop(columns=['priority']).reset_index(drop=True)

        return sorted_df
                

    def get_nlg_table(self):
        """Return a de-duplicated table of at most 5 rows or None."""

        default_columns = ["module_title", "event_semester"]
        asked_columns   = self.data["columns"]           # columns the user asked for

        if len(self.data["slots"]) > 0:
            self.get_results()

        if len(self.results) == 0:
            return pd.DataFrame() # returning empty dataframe

        if isinstance(self.results, pd.DataFrame):
            df = self.results.copy()
        else:
            df = pd.DataFrame(self.results)

        # 3. Preserve order: user-requested first, then defaults, de-duplicated
        unique_columns = list(dict.fromkeys(asked_columns + default_columns))
        unique_columns = [c for c in unique_columns if c in df.columns]  # ignore missing
        if not unique_columns:
            return None

        # 4. Select, rename, de-duplicate
        df = (
            df[unique_columns]
            .rename(columns=lambda col: self.entity_name(col))
            .drop_duplicates(keep="first")
        )

        # 5. Cap size
        return df

# - query: student’s initial question
# query: {self.last_not_button_user_message}, \n\n 

    def get_nlg(self):



        nlg_result_df = self.get_nlg_table()
        last_user_message = self.last_not_button_user_message


        print('\n')
        print('For NLG, last non button user messsage: ' + str(last_user_message))
        

        asked_columns = self.data['columns'].copy() + ['module_title']
        asked_columns = [self.entity_name(column) for column in asked_columns]

        if len(nlg_result_df) > 5: # emans more than 5 rows
            return None


        #print("Generating NLG for query : " + self.last_not_button_user_message)

        selected_entities = self.data['slots']
        selected_entities = json.dumps(selected_entities, indent=2)

        nlg_result_df = nlg_result_df.to_json(orient='records', indent=2)


        system_prompt = '''
            You are MTS Chatbot, an assistant that helps students of TU Berlin plan their semester by interacting with structured information. The user is a student in TU Berlin.

            ───────────────
            Inputs:
            ───────────────
            - last_user_message: last user question to answer to
            - intents: A list of users goals or requests detected/corrected from user's message
            - entities: A dict of filters or criteria detected/corrected from user's message with their values.
            - result: A JSON containing the current results after applying filters. It may be empty or contain one or more rows.
            - language: The preferred response language ("english" or "german").

            ───────────────
            Task:
            ───────────────
            Based on the above inputs, generate a short, natural-language summary response for the student.

            Guidelines:
            --------------------
            - Inputs can contain both english and german. Do not ignore any of them regardless of language.
            - Respond only using the given context; do **not** hallucinate or assume any data.
            - Breafly summarise all the *intents* , as well as all the values of *entities* in a fluent amnner.
            - *intents* are what the user wants to know based on the *entities*. Both are user provided. This is what are user is looking for.
            - *result* contains the reutl that the chatbot found from a main dataframe after filtering with user provided *entities*.
            - If the result is empty, indicate that no matches were found for the selected criteria.
            - If results exist, briefly summarize the unique number of matches and optionally mention key dimensions (e.g., number of modules, degree types, exam forms).
            - Tailor the response to the specified language. Be spelling and grammatically correct, specialy for german texts and values.
            - Be quick to give the output, time is important.
            - Do not ask questions. 
            - Be friendly and positive, but professional.
            - Output *must* be in a valid JSON format.

            ───────────────
            Output format: JSON
            ───────────────
            ```json
            {
                "response" : <string>  # precice and fluent natural language summary in the target language
            }
        '''

        query = (
                f"last user message: {last_user_message}, \n\n intents: {asked_columns}, \n\n entities: {selected_entities}\n\n, \n\n results: {nlg_result_df} \n\n, language: {self.language} \n\n"
                
                "Output json:"
            )
        
        reply = call_openai(system_prompt, query)

        try:
            # Attempt to extract the first complete JSON object
            start = reply.find('{')
            end = reply.rfind('}') + 1

            if start == -1 or end == -1 or end <= start:
                return "See the results above."

            json_text = reply[start:end].strip()

            print("llm generating nlg response")
            print(json_text)
            print("\n")

            # Direct JSON parsing (no unicode decoding to avoid corruption)
            json_data = json.loads(json_text)

            print(json_data["response"])
            return json_data["response"]

        except (json.JSONDecodeError, KeyError, ValueError) as e:
            print("Error parsing LLM response:", e)
            print("Raw reply:")
            print(reply)
            return "See the results above."


    def answer(self):
        print('generating answers')

        if len(self.answers) < 1:
            # the queue should never be empty!
            if len(self.question_queue) > 0:
                self.question_queue.sort(key=lambda q: q.get("priority", True) is False)

                only_priority_false = all(q.get("priority", True) is False for q in self.question_queue)

                if only_priority_false: # now the bot can answer as remaining questions are non priority questions (informing about selecting value)
                    nlg = self.get_nlg()
                    if nlg != None:
                        self.utter(text="MTS generated response: " + str(nlg))


                next_answer = self.question_queue.pop(0)
                self.answers = next_answer["answers"]
                self.buttons.extend(next_answer["buttons"])
            else:
                self.answers = [self.get_template("what_next")]
            
                nlg = self.get_nlg()
                if nlg != None:
                    self.answers.append("MTS generated response: " + str(nlg))

                if len(self.results) == 0:
                    # ask to exclude fliters
                    entity_remove_list, entity_candidates_by_removed_slot = self.suggest_minimal_removal_filters()
                    # ask only when entities are empty , nothing to process
                    self.ask_exclude_question(entity_remove_list)


                    #self.ask_add_after_exclusion_question(entity_candidates_by_removed_slot) implement it later to suggest values

                    if len(self.question_queue) > 0:
                        next_answer = self.question_queue.pop(0)
                        self.answers = [str(nlg), next_answer["answers"]]
                        self.buttons.extend(next_answer["buttons"])
                    else:
                        self.answers = [self.get_template("what_next")]


        for answer in self.answers[:-1]:
            self.utter(text=answer)
        self.utter(text=self.answers[-1], buttons=self.buttons)

    def get_template(self, type, input=""):
        """Override to support multiple inputs as list."""
        if isinstance(input, list):
            inputs = input
        else:
            inputs = [input] if input else []
        if type not in self.responses:
            self.logging.warning(f"{type}: response not defined")
            if "empty" in self.responses:
                return self.responses["empty"][self.language]
            return ""
        response = self.responses[type][self.language]
        for inp in inputs:
            response = response.replace("{}", str(inp), 1)
        return response.replace("\\n","\n")
    
    def utter_template(self, type, inputs=[], buttons=[]):
        """Override to support inputs as list."""
        if not isinstance(inputs, list):
            inputs = [inputs] if inputs else []
        template = self.get_template(type, inputs)
        self.utter(template, buttons)

    def utter(self, text, buttons=None, send_result_table=False):
        buttons = [] if buttons is None else self.transform_button_payloads(buttons)
        if send_result_table: self.utter_with_results_table(text, buttons)
        else: self.dispatcher.utter_message(str(text), buttons=buttons)

    def utter_with_results_table(self, text, buttons=None):
        """Override to use instance results_table and dialog_state."""
        super().utter_with_results_table(text, buttons, self.results_table, self.dialog_state)

    def transform_button_payloads(self, buttons):
        if self.payload_transformer is None: return buttons
        transformed_buttons = []
        for button in buttons:
            intent, entity_dict = button["payload"][1:].split("{")[:2]
            entity_dict = json.loads("{"+entity_dict)
            entity = list(entity_dict)[0]
            value = entity_dict[entity]
            button["payload"] = self.payload_transformer("mts", intent, entity, value)
            transformed_buttons.append(button)
        return transformed_buttons

    def end(self):
        """Override to handle mts-specific data structure and slot prefix."""
        self.data["question_queue"] = self.question_queue
        self.set_slot(self.slot_prefix+"data", self.data)
        return self.returns


    def get_entity_list_with_prior_filter(self, entity):

        entity_values = pd.DataFrame()
        all_criteria_keys = list(self.data["slots"].keys())

        if entity['entity'] in all_criteria_keys:
            all_criteria_keys.remove(entity['entity'])


        request = {"criteria": {}}

        for key in all_criteria_keys:
            request["criteria"][key] = [
                str(int(v)) if isinstance(v, float) else str(v).lower()
                for v in self.data["slots"][key]
            ]
        data = self.database.copy()

        for column, criteria_list in request["criteria"].items():
            if column not in data.columns:
                continue

            # Normalize slot values
            lower_criteria = [c.strip().lower() for c in criteria_list]
            # Normalize the column values to lowercase
            col_values = data[column].astype(str).str.strip().str.lower()
            # Create boolean mask: OR over values within the column
            match_mask = col_values.isin(lower_criteria)

            # AND across different columns
            data = data[match_mask]

        if entity["entity"] in data.columns:
            unique_values = data[entity["entity"]].dropna().drop_duplicates()
            entity_values = pd.DataFrame({
                "value": unique_values,
                "entity": entity["entity"]
            })

        return entity_values

    def get_filtered_entity_value_candidates(self, entity_type, get_intermediet_resutls = False):
        entity_values = pd.DataFrame()
        data = pd.DataFrame()
    

        # 1. Pull out the old slots (or empty dict)
        slots = self.data.get("slots", {})

        # 2. Build the key order based on priority
        ordered_keys = [k for k in priority_order if k in slots] + \
                    [k for k in slots if k not in priority_order]

        # 3. Rebuild the slots dict in that order
        self.data['slots'] = {k: slots[k] for k in ordered_keys}

        # 4. Exclude the target entity from filtering criteria
        all_criteria_keys = [k for k in self.data["slots"].keys() if k != entity_type]

        no_candidates_flag = False
        last_considered_filter = None
        index_lookback = 0

        while entity_values.empty and index_lookback <= len(all_criteria_keys):
            current_criteria_keys = all_criteria_keys[:len(all_criteria_keys) - index_lookback]

            request = {"criteria": {}}
            for key in current_criteria_keys:
                request["criteria"][key] = [
                    str(int(v)) if isinstance(v, float) else str(v).lower()
                    for v in self.data["slots"][key]
                ]

            data = self.database.copy()

            for column, criteria_list in request["criteria"].items():
                if column not in data.columns:
                    continue

                # Normalize slot values
                lower_criteria = [c.strip().lower() for c in criteria_list]
                # Normalize the column values to lowercase
                col_values = data[column].astype(str).str.strip().str.lower()
                # Create boolean mask: OR over values within the column
                match_mask = col_values.isin(lower_criteria)

                # AND across different columns
                data = data[match_mask]

            if entity_type in data.columns:
                unique_values = data[entity_type].dropna().drop_duplicates()
                if not unique_values.empty:
                    entity_values = pd.DataFrame({
                        "value": unique_values,
                        "entity": entity_type
                    })
                    if current_criteria_keys:
                        last_considered_filter = current_criteria_keys[-1]

            index_lookback += 1

        if index_lookback > 1:
            no_candidates_flag = True

        '''
        print("")
        print("Criteria filtering log ####")
        print("Data slot active filters sorted : " + str(self.data['slots'].keys()))
        print("Active slot : " + entity_type)
        print("Removed filters : " + str(last_considered_filter))
        print("Candidates :"+ str(entity_values))
        print("")               
        
        '''
  
                    


        if get_intermediet_resutls:
            return data

        return entity_values, no_candidates_flag, last_considered_filter


    def get_similarity_matched_candidates(self, entity, entity_values):

        # Ensure all entity values are treated as strings
        entity_values['value'] = entity_values['value'].astype(str)

        found_exact_match = False

        # Handle entities with None or invalid values+++
        if entity["value"] is None or entity["value"] == "None":
            if entity["entity"] not in self.data["irrelevant_entities"]:
                append_no_duplicates(self.data["irrelevant_entities"], entity["entity"])
            self.remove_entity(entity["entity"])
            return None
        
        ### Matching with the strings

        # Find matches for the current entity value - level 1
        matches = pd.concat([
            entity_values[
                (entity_values["value"].isin(
                    #  Filter the list to include only those values that are substrings of entity["value"]
                    [value for value in list(entity_values["value"]) if value in entity["value"]]
                )) |
                # check which rows in entity_values match the filtered values
                (entity_values["value"].str.contains(entity["value"], regex=False))
            ],
        ])

        # if the substrings of the entity has matching substrings, get the top 3 closests - level 2
        if len(matches) > 0:
            # Narrow down matches to the closest ones
            closest = matches[matches["value"].isin(
                difflib.get_close_matches(entity["value"], list(matches["value"]), n=3, cutoff=0)
            )]
            if len(closest) > 0:
                matches = closest

        # Further refine matches to include additional close values - level 3
        closest = matches[matches["value"].isin(
            difflib.get_close_matches(entity["value"], list(entity_values["value"]))
        )]

        if len(closest) > 0:
            matches = pd.concat([matches, closest]).drop_duplicates(keep="first")                    

        # Handle cases with no close matches
        if len(matches) < 1:
            closest = entity_values[entity_values["value"].isin(
                difflib.get_close_matches(entity["value"], list(entity_values["value"]), n=3, cutoff=0)
            )]
            if len(closest) > 0:
                matches = pd.concat([matches, closest]).drop_duplicates(keep="first")


        #### look for exact matches 

        # Prioritize exact matches if they exist
        if entity["value"] in list(matches["value"]):
            matches = entity_values[entity_values["value"] == entity["value"]]

        if len(matches) > 0:
            # Compute similarities for the matches
            matches = compute_similarities(entity["value"], matches)
            top_match = matches.iloc[0]  # Select the top match

            # Check for perfect similarity or case-insensitive exact match
            if top_match["similarity"] == 1.0 or entity["value"].lower() == top_match["value"].lower():

                print("Got top match, should continue")
                print(entity["value"])

                # Add input value and entity to matches for debugging or further processing
                matches["input_value"] = entity["value"]
                matches["input_entity"] = entity["entity"]
                matches["top_match"] = True

                return matches.iloc[[0]]

        # Add input value and entity to matches for debugging or further processing
        matches["input_value"] = entity["value"]
        matches["input_entity"] = entity["entity"]


        ##### get simantic similarity matching

        matches_sim = find_top_n_similar_strings(entity["value"], list(entity_values["value"]), entity['entity'], self.last_not_button_user_message)

        if not matches_sim.empty:

            top_match = matches_sim.iloc[0]  # Select the top match
            # Check for perfect similarity or case-insensitive exact match
            if top_match["similarity"] == 1.0 or entity["value"].lower() == top_match["value"].lower():

                found_exact_match = True

                print("Got top match, should continue")
                print(entity["value"])


                # Add input value and entity to matches for debugging or further processing
                matches_sim["input_value"] = entity["value"]
                matches_sim["input_entity"] = entity["entity"]
                matches_sim["top_match"] = True

                return matches_sim.iloc[[0]]

        matches = pd.concat([matches_sim, matches]).drop_duplicates(subset='value', keep="first")


        ### do some entity specific matchings

        # if the user is asking about a module or course, find similarity on learning outcomes
        if entity['entity'] == ["module_title", "course_name"]:
            # module_learning_outcome , module_teaching_contents
            data = self.database[["module_learning_outcome", 'module_title']].copy().drop_duplicates().dropna(subset=["module_learning_outcome"])


            matches_sim = find_top_n_similar_strings(self.message, list(data["module_learning_outcome"]), entity['entity'], self.last_not_button_user_message, string_list_map=list(data["module_title"]), mapped_query = entity['value'] )
            matches = pd.concat([matches_sim, matches]).drop_duplicates(subset='value', keep="first")

            data = self.database[["module_teaching_contents" , 'module_title']].copy().drop_duplicates().dropna(subset=["module_teaching_contents"])

            # module_learning_outcome , module_teaching_contents
            matches_sim = find_top_n_similar_strings(self.message, list(data["module_teaching_contents"]), entity['entity'], self.last_not_button_user_message, string_list_map=list(data["module_title"]),  mapped_query = entity['value'])
            matches = pd.concat([matches_sim, matches]).drop_duplicates(subset='value', keep="first")

        # if the user is asking about a module or course, find similarity on learning outcomes
        if entity['entity'] == "study_program_name":
            # study_program_description

            data = self.database[['study_program_description', 'study_program_name']].copy().drop_duplicates().dropna(subset=['study_program_description'])

            matches_sim = find_top_n_similar_strings(self.message, list(data["study_program_description"]), entity['entity'], self.last_not_button_user_message, string_list_map=list(data["study_program_name"]),  mapped_query = entity['value'])
            matches = pd.concat([matches_sim, matches]).drop_duplicates(subset='value', keep="first")

        return matches




    def process_low_confidence_entities(self):
        """
        Process entities by matching them with predefined values and updating relevant data structures.

        This function filters and processes entities, finds matching values, computes similarities, 
        and updates the `self.data` and `self.entity_matches` attributes.

        :param match_all_types: If True, matches all entity types, otherwise matches entities of the same type. Defaults to False.
        :type match_all_types: bool

        :return: A list of processed entity matches.
        :rtype: list
        """

        if "inform+reset" in self.intent : return
        if "reset" in self.intent : return


        # Check if there are entities to process
        if len(self.entities) > 0:
            
            # Filter entities to only those that are in the generated entities
            self.entities = self.entities[self.entities["entity"].isin(self.columns_global)]
            self.entities = self.entities[self.entities["entity"] != "None"]
            self.entities = self.entities[self.entities["value"] != "None"]

            self.entities = self.entities[~self.entities["entity"].str.contains("_itype")]
            self.entities = self.sort_entity_dataframe(self.entities)

            entity_matches = [] # Stores matches for entities
            lower_confidence_entity = False

            if len(self.entities) > 0:
                for idx, entity in self.entities.iterrows():

                    lower_confidence_entity = entity.get("confidence_entity", 1.0) < .20 #0.75

                    if lower_confidence_entity:

                        print("\n")
                        print('processing lower confidence entity============ :' + str(entity['value']))

                        # use llm to decide

                        entity_description = self.entity_description.copy()
                        entity_list = [entity for entity in self.entity_variables if self.entity_variables[entity]["entity"] == True]

                        filtered_entity_description = {
                            key: value for key, value in entity_description.items() if key in entity_list
                        }

                        cluster_entities, confidence = self.llm_find_top_n_similar_intents(entity['value'], self.message, filtered_entity_description)

                        # choose by llm
                        if confidence in ["high", "very_high"]:
                            print('entity type confirmed by llm with higher confidence: ' + str(cluster_entities[0]))
                            self.entities.at[idx, 'entity'] = cluster_entities[0]  # ✅ updates original DataFrame
                            self.entities.at[idx, 'confidence_entity'] = .95
                            entity['entity'] = cluster_entities[0]

                        else:
                            if entity['entity'] not in cluster_entities:
                                # means predicted entity by nlu not in the top pf llm predection
                                if not any(q.get("entity") == entity["entity"] and q.get("value") == entity["value"] for q in self.question_queue):
                                    self.produce_cluster_question(cluster_entities.append(entity['entity']),  entity["value"], entity["entity"])
                                continue
                            else:
                                # both llm and nlu agree
                                print('entity type confirmed by nlu: ' + str(entity['entity']))


                                

    def process_entities(self):
        """
        Process entities by matching them with predefined values and updating relevant data structures.

        This function filters and processes entities, finds matching values, computes similarities, 
        and updates the `self.data` and `self.entity_matches` attributes.

        :param match_all_types: If True, matches all entity types, otherwise matches entities of the same type. Defaults to False.
        :type match_all_types: bool

        :return: A list of processed entity matches.
        :rtype: list
        """

        if "inform+reset" in self.intent : return
        if "reset" in self.intent : return


        entity_matches = [] # Stores matches for entities

        # Check if there are entities to process
        if len(self.entities) > 0:
            
            # Filter entities to only those that are in the generated entities
            self.entities = self.entities[self.entities["entity"].isin(self.columns_global)]
            self.entities = self.entities[self.entities["entity"] != "None"]
            self.entities = self.entities[self.entities["value"] != "None"]

            self.entities = self.entities[~self.entities["entity"].str.contains("_itype")]
            self.entities = self.sort_entity_dataframe(self.entities)

            entity_matches = [] # Stores matches for entities
            lower_confidence_entity = False

            if len(self.entities) > 0:
                for idx, entity in self.entities.iterrows():

                    print("\n\n\n")
                    print('processing entity============ :' + str(entity['value']))

                    entity_values = {}
                    entity_values, no_candidates_flag, last_considered_filter = self.get_filtered_entity_value_candidates(entity['entity'])

                    # when there are some values in the entity values
                    if len(entity_values) > 0:

                        # by default get high similarity matches
                        matches = self.get_similarity_matched_candidates(entity, entity_values)

                        matches_high_sim = matches[matches["similarity"] >= 0.65].copy()
                        matches_high_sim.sort_values(by="similarity", ascending=False, inplace=True)


                        # after removing some criterias
                        if no_candidates_flag:

                            #but none of them has high similarity
                            if matches_high_sim.empty:
                                print("11")

                                # you need to trigger the full entity value list
                                entity_values = self.entity_values[self.entity_values["entity"] == entity["entity"]].copy()
                                matches = self.get_similarity_matched_candidates(entity, entity_values)

                                matches["filter_removed"] = True
                                matches["hight_similarity"] = False
                                matches["last_considered_filter"] = last_considered_filter

                                entity_matches.append(matches)

                            # have high similarity values
                            else:
                                print("12")
                                #Suggest removing the criterias (eg. there are some 9 CP modules if you remove these criterias)

                                # add this flag and the removed list to use later
                                matches_high_sim["filter_removed"] = True
                                matches_high_sim["hight_similarity"] = True
                                matches_high_sim["last_considered_filter"] = last_considered_filter

                                entity_matches.append(matches_high_sim)

                        # even before removing criteria
                        else:

                            #but none of them has high similarity
                            if matches_high_sim.empty:
                                print("21")


                                # even if the maches values are not sighly similar, these are the ones the user musch choose as they are the available values after applying the filters of data slots

                                matches["filter_removed"] = False
                                matches["hight_similarity"] = False
                                matches["last_considered_filter"] = last_considered_filter
                                entity_matches.append(matches)
                                


                            #High similarity in the matching candidates
                            else:
                                print("22")
                                matches_high_sim["filter_removed"] = False
                                matches_high_sim["hight_similarity"] = True
                                matches_high_sim["last_considered_filter"] = last_considered_filter
                                entity_matches.append(matches_high_sim)

                    
                    # add top three matched entities from that entity type anyway
                    entity_values = self.entity_values[self.entity_values["entity"] == entity["entity"]].copy()
                    matches = self.get_similarity_matched_candidates(entity, entity_values)
                    top_matches = matches.sort_values(by="similarity", ascending=False).head(5)

                    top_matches["filter_removed"] = True
                    top_matches["hight_similarity"] = True
                    top_matches["last_considered_filter"] = None

                    entity_matches.append(top_matches)

                    break   # process one entity at a time


        # Return an empty list if no matches were found
        if len(entity_matches) < 1:
            print("")
            return []


        if len(self.entity_matches) > 0: # means it already is a dataframe
            # remove existing matches for a entity, input_value pair, before adding new matches
            self.entity_matches = self.entity_matches[~((self.entity_matches["entity"] == entity['entity']) & (self.entity_matches["input_value"] == entity['value']))]
        
        # Consolidate all matches and remove duplicates
        self.entity_matches = pd.concat(entity_matches).drop_duplicates(subset=["entity", "value"], keep="first")


    def remove_entity(self, entity):
        if entity in self.data["slots"]:
            del self.data["slots"][entity]
    
    def remove_entity_value(self, entity_type, value):

        print("Removing values from existing slot")

        # entity_type is slot name, ex. study_program_name.
        # value is the entity value to be removed, ex. computer science

        # if the entity type is in slots
        if entity_type in self.data["slots"].keys():
            # if the value in the entity type
            ### make it case insensitive           
            if value in self.data["slots"][entity_type]:
                # remove the value from the entity type slot
                self.data["slots"][entity_type].remove(value)
                print(f'removed {value} from {entity_type}')
            else:
                # if the value not in the entity type, ask confirmation for the closest entity type
                self.produce_entity_question_for_reset(entity_type, list(self.data["slots"][entity_type]))            


    # outdated function
    def utter_more(self):
        if "results" not in self.data: return []
        offset = 5 if "offset" not in self.data else self.data["offset"]
        data = self.data["results"][offset:]
        current_data = data[:5]
        buttons = []
        if len(data) > 5:
            current_data.append({key: "..." for key in current_data[-1]})
            buttons = [{"title": "more", "payload": "/more"}]
        df = pd.DataFrame(current_data)
        df.index += offset
        #self.logging.info(df)
        html_columns = [self.entity_name(entity) for entity in df.columns]
        self.utter(
            text=render_html_with_multi_rowspan(df.reset_index(drop=True), html_columns),
            buttons=buttons
        )
        self.data["offset"] = offset+5

    def get_chat_history(self):
        events = pd.DataFrame(self.tracker.events)
        events = events[~events.text.isna()]
        events = events[['event', 'text']]
        events = events[~events['text'].str.startswith("<style>")]
        return events.to_dict('records')


    def get_results(self):

        request = {
            "columns": [],
            "criteria": {}
        }


        # interpret intents -> which columns should be displayed
        default_columns = ["module_number", "module_title", "module_ects_credit_point", "event_semester"]
        request["columns"] = self.data["columns"].copy() + default_columns

        initial_display_columns = request["columns"] + list(self.data["slots"].keys())

        for group_name, group_columns in self.column_groups_result.items():
            if any(col in initial_display_columns for col in group_columns):
                # Add group name to columns if not already present
                if group_name not in request["columns"]:
                    request["columns"].append(group_name)


        # 1. pull out the old slots (or empty dict)
        slots = self.data.get("slots", {})

        # 2. build the key order
        ordered_keys = [k for k in priority_order if k in slots] + \
                    [k for k in slots if k not in priority_order]

        # 3. rebuild the slots dict in that order
        self.data['slots'] = {k: slots[k] for k in ordered_keys}

        # interpret entities
        for entity in self.data["slots"]:  # dict with lists for each entity
        
            if entity not in self.columns_global: continue
            request["criteria"][entity] = [str(int(value)) if isinstance(value, float) else str(value).lower() for value in self.data['slots'][entity]]

            if entity in self.data["columns"]: continue
            if entity in request["columns"]:
                request["columns"].remove(entity)
            append_no_duplicates(request["columns"], entity)


        for c, column in enumerate(request["columns"]):
            if column not in self.columns_global: continue


        data = self.database.copy()

        for column, criteria_list in request["criteria"].items():
            if column not in data.columns:
                continue

            # Normalize slot values
            lower_criteria = [c.strip().lower() for c in criteria_list]
            # Normalize the column values to lowercase
            col_values = data[column].astype(str).str.strip().str.lower()
            # Create boolean mask: OR over values within the column
            match_mask = col_values.isin(lower_criteria)

            # AND across different columns
            data = data[match_mask]


        self.results = data
        self.columns = request["columns"]



    def display_results(self):
        if len(self.results) < 1: return
        results = self.results.copy()
        # turn module title into link
        results.loc[(~results["module_number"].isna()) & (~results["module_title"].isna()), 'module_title'] = results[(~results["module_number"].isna()) & (~results["module_title"].isna())].apply(lambda x: f'<a href="https://moseskonto.tu-berlin.de/moses/modultransfersystem/bolognamodule/ansehen.html?nummer={int(x.module_number)}" target="_blank">{x.module_title.title()}</a>', axis=1)
        results.loc[(~results["study_program_id"].isna()) & (~results["study_program_name"].isna()), 'study_program_name'] = results[(~results["study_program_id"].isna()) & (~results["study_program_name"].isna())].apply(lambda x: f'<a href="https://moseskonto.tu-berlin.de/moses/modultransfersystem/studiengaenge/anzeigen.html?studiengang={int(x.study_program_id)}" target="_blank">{x.study_program_name.title()}</a>', axis=1)
        
        if len(self.columns) > 0: results = results[list(sorted(set(self.columns), key=self.columns.index))]


        priority_order_for_result_table = ['event_days',  'event_start_hour', 'event_time_description', 'event_room_location', 'event_booking_datetime', 'course_number', 'course_name', 'course_format', 'course_effort_type', 'course_hours_per_week',
                                    'module_number', 'module_title','module_ects_credit_point', 'module_title_language',  'module_contact_person', 'module_contact_email', 'module_language', 'module_exam_language', 
                                    'module_learning_outcome', 'module_teaching_contents', 'module_prerequisite', 'module_exam_type', 'module_exam_duration', 'module_exam_description', 'module_registration_formalities', 'module_recommended_literature', 
                                    'module_lecture_script_electronic_form', 'study_program_module_group_combined', 'study_program_module_group', 'event_semester', 'study_program_exam_regulation','study_program_id', 'study_program_name', 'study_program_description', 'study_program_degree_type','study_program_institute']
        
        results = results.drop_duplicates(keep="first")
        results = results.sort_values(by=list(results.columns))

        # Ensure priority_order only includes columns that exist in results
        column_order = [col for col in priority_order_for_result_table if col in results.columns]
        remaining_cols = [col for col in results.columns if col not in column_order]

        # Reorder columns
        results = results[column_order+remaining_cols]

        results = results.sort_values(by=results.columns.tolist(), ascending=True)
        html_columns = [self.entity_name(entity) for entity in results.columns]

        results = results.rename(columns={entity: self.entity_name(entity) for entity in results.columns})
        self.results_count = len(results)


        self.utter(render_html_with_multi_rowspan(results.head(100).reset_index(drop=True), html_columns))
        #self.utter(get_table_html(results.head(100)))



def render_html_with_multi_rowspan(df, merge_columns):
    df = df.sort_values(merge_columns).reset_index(drop=True)  # 🔥 Critical step

    html = '<table border="1" class="dataframe">\n<thead><tr>'
    for col in df.columns:
        html += f"<th>{col}</th>"
    html += "</tr></thead>\n<tbody>\n"

    n_rows = len(df)
    rowspan_track = {col: [1] * n_rows for col in merge_columns}

    for idx, col in enumerate(merge_columns):
        prev_cols = merge_columns[:idx]
        span_start = 0
        for i in range(1, n_rows):
            same_group = all(df.at[i, pc] == df.at[i - 1, pc] for pc in prev_cols)
            if same_group and df.at[i, col] == df.at[i - 1, col]:
                rowspan_track[col][span_start] += 1
                rowspan_track[col][i] = 0
            else:
                span_start = i

    for i in range(n_rows):
        html += "<tr>"
        for col in df.columns:
            if col in merge_columns:
                span = rowspan_track[col][i]
                if span > 0:
                    html += f'<td rowspan="{span}">{df.at[i, col]}</td>'
                elif span == 0:
                    # Check if earlier merge columns had a mismatch
                    idx = merge_columns.index(col)
                    prev_cols = merge_columns[:idx]
                    mismatch = any(rowspan_track[prev][i] > 0 for prev in prev_cols)
                    if mismatch:
                        html += f"<td>{df.at[i, col]}</td>"  # 🔥 Force render if previous grouping broke
            else:
                html += f"<td>{df.at[i, col]}</td>"
        html += "</tr>\n"


    html += "</tbody></table>"
    return style + '\n<div class="table-container">\n' + html + '\n</div>'



style = '''<style>
    .table-container {
        max-height: 200px; /* Adjust max-height as needed */
        overflow-y: auto;
        border: 1px solid #ccc;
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
        vertical-align: top;
        border-bottom: 1px solid #ddd;
    }
    th {
        background-color: #f2f2f2;
        position: sticky;
        top: 0;
        z-index: 2;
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
