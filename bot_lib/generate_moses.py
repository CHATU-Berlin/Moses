import pandas as pd
import os
import yaml
import random
import regex as re
import json
import logging
from itertools import product
import numpy as np

from chatu.chatu_lib.translator import translate
from chatu.chatu_lib.config import Config


# Values may contain brackets, and brackets may contain entities
# 1. Add the value without the bracket by removing the bracket part. e.g. Arbeitslehre (Zweitfach) (Lehramt) to Arbeitslehre
# 2. Add value by adding the bracket part without the bracket. e.g. Arbeitslehre (Zweitfach) (Lehramt) to Arbeitslehre Zweitfach, Arbeitslehre Zweitfach Lehramt, Arbeitslehre Lehramt
def handle_brackets(values):
    brackets_removed = values.copy()
    brackets_removed['value'] = brackets_removed['value'].apply(lambda x: re.sub(r'\s*\([^)]*\)', '', x.strip()))
    brackets_added = values.copy()
    brackets_added['value'] = brackets_added['value'].apply(lambda x: [x] + re.findall(r'\s*\(([^)]*)\)', x.strip()))
    brackets_added = brackets_added.explode('value')
    values = pd.concat([brackets_removed, brackets_added]).drop_duplicates(keep="first")
    return values


# format types are often being added with the title. e.g. Fachdidaktische Unterrichtsforschung Seminar
# 1. add data with or without the format. e.g. Fachdidaktische Unterrichtsforschung Seminar as Fachdidaktische Unterrichtsforschung
def remove_type(values):
    return values


# Values may contain roman numbers.
# 1. Replace roman numbers with indo-arabic alphanumeric system. e.g. Architecture Theory II to Architecture Theory 2
def handle_romans(values):
    values_original = values.copy()
    values['value'] = values['value'].apply(
        lambda x: re.sub(r'\b([IVXLCDM]+)\b', lambda m: str(int(m.group(0))), x.strip()))
    values = pd.concat([values_original, values]).drop_duplicates(keep="first")
    return values


def handle_joins(values):
    return remove_joins(split_joins(values))


# Values may contain comma, and, or, etc.
# 1. Remove them
def remove_joins(values):
    values_original = values.copy()
    values_collection = [values_original]
    for join in [" and ", " or ", " und ", " oder ", "; ", " - ", "- ", " / ", "/ ", " /", "/", ", "]:  # ": "
        values['value'] = values['value'].str.replace(join, " ")
        values_collection.append(values_original['value'].str.replace(join, " "))
    values_collection.append(values)
    values = pd.concat(values_collection).drop_duplicates(keep="first")
    return values


# Values may contain comma, and, or, etc.
# 1. Split values with comma and create training data for each. e.g. Volkswirtschaftlehre, insbesondere Makroökonomie to Volkswirtschaftlehre and insbesondere Makroökonomie
def split_joins(values):
    values_original = values.copy()
    values_collection = [values_original]
    values_replace = values_original.copy()
    for join in [" and ", " or ", " und ", " oder ", "; ", " - ", "- ", " / ", "/ ", " /", "/", ", "]:  # ": "
        values['value'] = values['value'].apply(lambda x: x.split(join))
        values_collection.append(values.explode('value'))
        values = values_original.copy()
        values_replace['value'] = values_replace['value'].str.replace(join, ", ")
    values_replace['value'] = values_replace['value'].apply(lambda x: x.split(", "))
    values_collection.append(values_replace.explode('value'))
    values = pd.concat(values_collection).drop_duplicates(keep="first")
    return values


# Short forms are often being used + Users often use paraphrase
# 1. Add the short form, comma separated. e.g. Bachelor of Science, Bsc, B.Sc., bachelor
# 2. Generate training data with both full and short form.
# 3. Entities can be partially matched.
# +
# 1. Add the paraphrased form. e.g. SoSe 2023 to summer 2023.
# 2. Generate training data with both original and paraphrased form.
def handle_synonyms(values):
    return values


# Person name.
# 1. Names are comma separated lastname,firstname. Create concatenated firstname lastname. For example, Lauenburger, Adina to Adina Lauenburger
def handle_names(values):
    values['value'] = values['value'].apply(lambda x: ' '.join(reversed(x.split(', '))))
    return values


# values have parent and child in other columns. Its a bit tricky to
# 1. The parent column value can be concatenated with the child column value with a comma. e.g. Pflichtbereich Architektur [parent] Hochbauprojekt [child].
# 2. Training data can be generated using both parent, child, and parent+child strings.
# don't think I want to do that...
def handle_hierarchical(values):
    return values


# Values can potentially be categorized as often the students use category.
# 1. Add the category with a comma and generate training data for both. e.g. Wahlpflichtbereich im Themenfeld 1 - Arbeit und Beruf can be categorized as Wahlpflichtbereich.
# 2. Training data can be generated using both full and categorized strings.
# certain words are mentioned in most values ("Wahlpflichtbereich xy", "Pflichtbereich xy") -> extract these most mentioned words
# find most mentioned words and phrases / word groups
# add categories as single entity values (& add other entity values without these values ?)
def handle_categories(values):
    return values


# need to translate the values
# 1. Add both the original and translated values to generate data. e.g. Vorlesung as lecture
# -> translate both ways, add both + original
def handle_multilingual(values):
    values_original = values.copy()
    translated_values = translate(list(values["value"]), cache_path='data/MTS')
    values['value'] = translated_values
    values = pd.concat([values_original, values]).drop_duplicates(keep="first")

    return values


# true false value
# 1. Have to rephrase the data as a yes/no question e.g. True as Is there...
# not really plausible for entities
def handle_boolean(values):
    return values


# requires preprocessing to appropriate format
# 1. Create new columns with parsed string. e,g, datetime to day, start time, end time
def handle_datetime(values):
    return values


# need to generate keywords.
# Add the generated keywords as entities
def generate_keywords(values):
    return values


# need to remove number from entity, often ID type numbers.
# 1. Replace institute id. e.g. 36365901 FG Stadtentwicklung und urbane Mobilität to FG Stadtentwicklung und urbane Mobilität
# 2. Remove the preceding numeric indexing. e.g. 01.3.2 Lehrforschungsprojekt to Lehrforschungsprojekt
def remove_number(values):
    values['value'] = values['value'].apply(lambda x: re.sub(r'^\d+(\.\d+)?\s*', '', x.strip()))
    values['value'] = values['value'].apply(lambda x: re.sub(r'^\d+[\s.-]*', '', x.strip()))
    return values


# need to remove prefix from entity
# 1. Replace institute id. e.g. FG Stadtentwicklung und urbane Mobilität to Stadtentwicklung und urbane Mobilität
def handle_prefix(values):
    values_original = values.copy()
    values['value'] = values['value'].apply(lambda x: re.sub(r'^\d+\s*', '', x.strip()))
    values = pd.concat([values_original, values]).drop_duplicates(keep="first")
    return values


def handle_language_short(values):
    values_original = values.copy()
    values['value'] = values['value'].apply(lambda x: x[1:-1] if x.startswith('[') and x.endswith(']') else x)

    # Define a mapping from language codes to full names
    language_map_en = {
        'de': 'german',
        'en': 'english'
    }

    # Define a mapping from language codes to full names
    language_map_de = {
        'de': 'deutsch',
        'en': 'englisch'
    }

    # Replace the language codes with full names
    def replace_language_codes_en(text):
        # Split the string by comma to handle multiple languages
        parts = text.split(',')
        # Translate each part using the mapping, and strip extra whitespace
        translated_parts = [language_map_en.get(part.strip(), part.strip()) for part in parts]
        # Join back the translated parts with a comma and space
        return ' and '.join(translated_parts)

        # Replace the language codes with full names

    def replace_language_codes_de(text):
        # Split the string by comma to handle multiple languages
        parts = text.split(',')
        # Translate each part using the mapping, and strip extra whitespace
        translated_parts = [language_map_de.get(part.strip(), part.strip()) for part in parts]
        # Join back the translated parts with a comma and space
        return ' und '.join(translated_parts)

    values_en = values.copy()
    values_en['value'] = values_en['value'].apply(replace_language_codes_en)

    values_de = values.copy()
    values_de['value'] = values_de['value'].apply(replace_language_codes_de)

    values = pd.concat([values, values_en, values_de]).drop_duplicates(keep="first")

    return values


def handle_hour_text(values):
    # change 10:00 like values to 10

    values_original = values.copy()

    values['value'] = values_original['value'].apply(
        lambda x: x.split(":")[0] if isinstance(x, str) and ":" in x else x
    )

    values = pd.concat([values]).drop_duplicates(keep="first")

    return values


preprocessing_functions = {
    "bracket": handle_brackets,
    "slash": handle_joins,
    "dash_remove": remove_joins,
    "dash": handle_joins,
    "remove_type": remove_type,
    "colon": handle_joins,
    "romans": handle_romans,
    "comma": handle_joins,
    "remove_number": remove_number,
    "paraphrase": handle_synonyms,
    "person_name": handle_names,
    "categorize": handle_categories,
    "translation_needed": handle_multilingual,
    "boolean": handle_boolean,
    "datetime": handle_datetime,
    "keywords": generate_keywords,
    "remove_prefix": handle_prefix,
    "language_short": handle_language_short,
    "hour_text": handle_hour_text
}


def first_preprocessing(values):
    # Remove NaN and None values
    values = values.replace('', np.nan)[values['value'].notna()]
    # Cast all others to string
    values.loc[:, 'value'] = values['value'].astype(str)
    values.loc[:, 'value'] = values['value'].str.strip()
    values.loc[:, 'value'] = values['value'].str.strip()
    return values


def final_preprocessing(values):
    # Remove special characters except alphabets, numbers, and spaces
    values['value'] = values['value'].apply(lambda x: re.sub(r'[^a-zA-Z0-9\säöüß]', '', x.strip()))
    # Remove double spacing
    values['value'] = values['value'].apply(lambda x: re.sub(r'\s+', ' ', x.strip()))
    # Remove unnecessary words like "insbesondere" or "weitere"
    unnecessary_words = ['insbesondere', 'weitere']  # Add more if needed
    values['value'] = values['value'].apply(
        lambda x: ' '.join(word for word in x.split() if word not in unnecessary_words))

    values_original = values.copy()
    # Title
    values_original['value'] = values_original['value'].str.title()
    # Lowercase
    values['value'] = values['value'].str.lower()
    values = pd.concat([values_original, values])

    # Remove duplicates
    values.drop_duplicates(subset=['value'], inplace=True)
    return values


def remove_special_characters_at_end(s):
    return re.sub(r'[^\w\d\s]+$', '', s)


def remove_special_characters_at_beginning(s):
    return re.sub(r'^[^\w\d]+', '', s)


def remove_content_inside_brackets(s):
    return re.sub(r'\(.*?\)', '', s)


def remove_special_characters_excect_exceptions(s):
    return re.sub(r'[^\w\d\s.@()-]', '', s)


def remove_double_spacing(s):
    return re.sub(r'\s+', ' ', s)


class MosesTrainingDataGenerator:

    def __init__(self, num_samples=10000):

        config = Config(bot_name="moses")
        self.path = str(config.get_path("mts_data_dir") or config.repo_root / "mts" / "db")
        self.entities_path = 'entities'
        self.phrases_csv_file = 'generated/phrases_template.csv'
        self.intents_csv_file = 'generated/intents_template.csv'
        self.full_sentences_file = 'full_sentence_templates.csv'

        # Ensure the data directory exists
        current_path = os.getcwd()
        full_path = os.path.join(current_path, self.path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        print(full_path)

        # Load entity variables from a JSON file
        with open(self.path + 'entity_variables.json', 'r') as file:
            self.entity_variables = json.load(file)
            # Iterate through each entity and its descriptions
            for entity in self.entity_variables:
                for description_kind in self.entity_variables[entity]["description"]:
                    if description_kind != "definition":
                        for language in self.entity_variables[entity]["description"][description_kind]:
                            # Normalize the descriptions by making them unique and case-insensitive
                            self.entity_variables[entity]["description"][description_kind][language] = list(set(
                                self.entity_variables[entity]["description"][description_kind][language]
                                + list(map(lambda x: x.lower(),
                                           self.entity_variables[entity]["description"][description_kind][language]))
                                + list(map(lambda x: x.title(),
                                           self.entity_variables[entity]["description"][description_kind][language]))
                            ))

        # General phrases to conwtruct sencences with
        with open(self.path + 'general_phrases.json', 'r') as file:
            self.general_phrases = json.load(file)

        with open(self.path + 'type_description.json', 'r') as file:
            self.type_descriptions = json.load(file)

        self.entities = self.get_entity_values()
        self.entity_types = list(pd.unique(self.entities["entity"]))

        self.num_samples = num_samples
        self.itypes = set()

    def get_entity_values(self):
        dataframes = []
        for filename in os.listdir(self.path + self.entities_path):
            if filename.endswith('.csv'):  # Ensure the file is a CSV file
                file_path = os.path.join(self.path, self.entities_path, filename)  # Get the full file path
                # print(file_path)
                df = pd.read_csv(file_path)  # Read the CSV file into a pandas DataFrame

                entity_name = filename
                for phrase in ["_german.", "_de.", "_english.", "_en.", "_englisch.", "_parent."]:
                    entity_name = entity_name.replace(phrase, '.')
                entity_name = entity_name.replace('.csv', '')
                df["entity"] = entity_name

                dataframes.append(df)  # Add the DataFrame to your list
        entities = pd.concat(dataframes)
        entities.to_csv(os.path.join(self.path, "generated/database_entity_values.csv"), index=False)
        return entities

    def run(self):
        logging.info("Start - Preprocess Entity Values")
        self.preprocess_entity_values()
        logging.info("Done - Preprocess Entity Values")
        logging.info("Start - Recreate Sentences")
        synonyms = self.recreate_sentences()
        logging.info("Done - Recreate Sentences")
        logging.info("Start - Get Examples and Used Entities")
        examples, entities = self.get_examples()
        logging.info("Done - Get Examples and Used Entities")
        entities.extend(self.itypes)  # why
        return examples, entities, synonyms

    # needs to return a pandas dataframe with a "value" column that has a row for each new entity value!
    # needs a df with the columns "entity" and "value"
    def preprocess_entity_values(self):

        all_values = []
        # either loop through all preprocessing types and apply them to the values
        # or loop through all entity types and then through their preprocessing types
        for entity in self.entity_types:
            if entity not in self.entity_variables: continue
            if "type" not in self.entity_variables[entity]: continue
            values = self.entities[self.entities["entity"] == entity].copy()
            for mtype in self.entity_variables[entity]["type"]:
                if mtype not in self.type_descriptions: continue
                if "preprocess" not in self.type_descriptions[mtype] or not self.type_descriptions[mtype][
                    "preprocess"]: continue
                if mtype not in preprocessing_functions.keys(): continue
                values = first_preprocessing(values)
                values = preprocessing_functions[mtype](values)
            values = first_preprocessing(values)
            values = final_preprocessing(values)
            values = first_preprocessing(values)
            all_values.append(values)
        pd.concat(all_values)[["entity", "value"]].to_csv(os.path.join(self.path, "generated/entity_values.csv"),
                                                          index=False)
        self.entities = pd.concat(all_values)[["entity", "value"]]

    def recreate_sentences(self):

        used_entities = []
        used_entity_intents = []

        intent_phrases_rows = []
        entity_phrases_rows = []

        synonyms = []

        entity_phrases = self.general_phrases["entity_phrases"]
        intent_phrases = self.general_phrases["intent_phrases"]

        # Iterate through the files in the folder
        for entity_name in self.entity_variables:  # added by adnan to check if entity name is in entity_variables, rather than database column
            if self.entity_variables[entity_name]["entity"]:
                for language in ["deutsch", "english"]:
                    descriptions = self.entity_variables[entity_name]["description"]["entity_phrases"][language] + \
                                   self.entity_variables[entity_name]["description"]["phrases"][language]
                    for phrase in entity_phrases[language]:
                        for description in descriptions:
                            entity_phrases_rows.append(
                                f'0,{language},{entity_name},' + phrase.replace("{e}", entity_name.strip()).replace(
                                    "{d}", description.strip()) + '\n'
                            )
                            if "{d}" not in phrase: break  # maybe this should be checked first?
                used_entities.append(entity_name)

            if self.entity_variables[entity_name]["intent"]:
                synonym = {
                    "synonym": entity_name,
                    "examples": [[]]
                }
                for intent in intent_phrases:
                    if not intent_phrases[intent]['static']:
                        for language in intent_phrases[intent]['languages']:
                            descriptions = self.entity_variables[entity_name]["description"]["intent_phrases"][
                                               language] + self.entity_variables[entity_name]["description"]["phrases"][
                                               language]
                            synonym["examples"][0].extend(descriptions)
                            for phrase in intent_phrases[intent]['languages'][language]:
                                for description in descriptions:
                                    entity_name_connotation = f"[{entity_name}]({entity_name}_itype)"
                                    description_entity_connotation = f"[{description}]({entity_name}_itype)"
                                    self.itypes.add(f"{entity_name}_itype")
                                    intent_phrases_rows.append(
                                        f'0,{language},{intent},"' + phrase.replace("{e}",
                                                                                    entity_name_connotation.strip()).replace(
                                            "{d}", description_entity_connotation.strip()) + '"\n'
                                    )
                                    if "{d}" not in phrase: break  # maybe this should be checked first?
                used_entity_intents.append(entity_name)
                synonyms.append(synonym)

        entity_joins = self.general_phrases["entity_joins"]

        # additional multi-entity-intents (e.g. request more than one column)
        for intent in intent_phrases:
            if not intent_phrases[intent]['static']:
                for language in intent_phrases[intent]['languages']:
                    for phrase in intent_phrases[intent]['languages'][language]:
                        for _ in range(int(self.num_samples / 50)):
                            # pick random number of values
                            k = random.randint(2, 5)
                            selected_values = random.sample(used_entity_intents, k=k)
                            full_description = None
                            for value_name in selected_values:
                                descriptions = self.entity_variables[value_name]["description"]["intent_phrases"][
                                                   language] + \
                                               self.entity_variables[value_name]["description"]["phrases"][language]
                                description = random.choice(descriptions + [value_name, value_name.replace('_', ' ')])
                                description_entity_connotation = f"[{description}]({value_name}_itype)"  # why type
                                self.itypes.add(f"{value_name}_itype")
                                if full_description is None:
                                    full_description = description_entity_connotation
                                else:
                                    full_description = random.choice(entity_joins[language]).join(
                                        [full_description, description_entity_connotation])

                            intent_phrases_rows.append(
                                f'0,{language},{intent},"' + phrase.replace("{e}", "{d}").replace("{d}",
                                                                                                  full_description.strip()) + '"\n'
                            )

            else:
                # for static intents
                for language in intent_phrases[intent]['languages']:
                    for phrase in intent_phrases[intent]['languages'][language]:
                        intent_phrases_rows.append(
                            f'0,{language},{intent},"' + phrase + '"\n'
                        )

            # Open the CSV file for writing
        with open(self.path + self.phrases_csv_file, 'w') as csv_file:
            # Write the header row
            csv_file.write('full,language,entity,phrase\n')
            for phrase in entity_phrases_rows:
                csv_file.write(phrase)

        print(f'CSV file "{self.phrases_csv_file}" created successfully.')

        with open(self.path + self.intents_csv_file, 'w') as csv_file:
            # Write the header row
            csv_file.write('full,language,intent,phrase\n')
            for phrase in intent_phrases_rows:
                csv_file.write(phrase)

        print(f'CSV file "{self.intents_csv_file}" created successfully.')

        return synonyms

    def get_examples(self):

        all_entity_joins = self.general_phrases["entity_joins"]
        all_intent_joins = self.general_phrases["intent_joins"]

        all_entity_phrases = pd.read_csv(self.path + self.phrases_csv_file)
        all_entity_phrases = all_entity_phrases[all_entity_phrases["full"] == 0]
        all_intent_phrases = pd.read_csv(self.path + self.intents_csv_file)
        full_sentences = pd.read_csv(self.path + self.full_sentences_file)
        unique_phrased_entities = list(pd.unique(all_entity_phrases["entity"]))
        unique_valued_entities = list(pd.unique(self.entities["entity"]))

        intent_phrases_template = self.general_phrases["intent_phrases"]
        static_intents = []
        for intent in intent_phrases_template:
            if intent_phrases_template[intent]['static']:
                static_intents.append(intent)

        examples = {}
        # for each language
        for language in ["english", "deutsch"]:
            entity_phrases = all_entity_phrases[all_entity_phrases["language"] == language]
            intent_phrases = all_intent_phrases[all_intent_phrases["language"] == language]
            all_possible_intents = list(intent_phrases["intent"].unique())
            all_possible_intents = list(set(all_possible_intents) - set(static_intents))
            entity_joins = all_entity_joins[language]
            intent_joins = all_intent_joins[language]

            for _ in range(self.num_samples):
                # first pick random intent
                # either only inform, request or reset or request+inform or reset+inform
                if random.randint(0, len(all_possible_intents)) == 0:
                    selected_intents = ["inform"]
                else:
                    # whats happening here??
                    selected_intents = random.sample(all_possible_intents, k=1)
                    chance = random.randint(0, len(all_possible_intents) * 10)
                    if chance == 0:
                        selected_intents.append("inform")
                    elif chance == 1:
                        selected_intents.insert(0, "inform")
                # iterate over intents and get a sentence part for each

                sentence_parts = []
                for intent in selected_intents:
                    if intent != "inform":
                        # check if the intent can be independent of Inform
                        intent_data = intent_phrases[intent_phrases["intent"] == intent].sample().reset_index().iloc[0]
                        sentence_part = intent_data["phrase"]
                    else:
                        # pick between 1 and 5 entities from the unique entities
                        # for each unique entity, pick one random phrase part and one random entity value
                        parts = []
                        while len(parts) < 1:
                            selected_entities = random.choices(unique_phrased_entities, k=random.randint(1, 5))
                            for entity in selected_entities:
                                part = entity_phrases[entity_phrases["entity"] == entity].sample()["phrase"].iloc[0]
                                if entity not in self.entity_types: continue
                                if entity not in unique_valued_entities:
                                    print(entity)
                                    continue
                                # print(entities[entities["entity"] == entity], entity)
                                value = str(self.entities[self.entities["entity"] == entity].sample()["value"].iloc[0])
                                value = value.strip()
                                if len(value) > 100 or len(value) < 1: continue
                                parts.append(part.replace("{" + entity + "}", f"[{value}]({entity})"))
                            # combine them randomly with entity_joins such as "," or "and" or "und" or "or" or "oder"

                        sentence_part = parts.pop()
                        while len(parts) > 0:
                            sentence_part = random.choice(entity_joins).join(
                                [sentence_part.strip(), parts.pop().strip()])

                    sentence_parts.append(sentence_part)

                if len(sentence_parts) != len(selected_intents):
                    print(selected_intents)
                    continue

                example = sentence_parts.pop()
                while len(sentence_parts) > 0:
                    example = random.choice(intent_joins).join([example.strip(), sentence_parts.pop().strip()])

                if "inform" in selected_intents:
                    selected_intents.remove("inform")
                    selected_intents.sort()
                    selected_intents.insert(0, "inform")
                else:
                    selected_intents.sort()

                intent = "+".join(selected_intents)

                if intent not in examples: examples[intent] = []
                examples[intent].append(example)

            for intent in static_intents:
                intent_data = intent_phrases[intent_phrases["intent"] == intent]

                if intent not in examples:
                    examples[intent] = []

                examples[intent].extend(intent_data["phrase"].tolist())

                # add confirm+resetall in the domain with a placeholder
                if intent == 'resetall':
                    intent = 'confirm+resetall'
                    examples[intent] = []

                if intent == 'confirm':
                    intent = 'inform+confirm'
                    examples[intent] = []

                examples[intent].extend(['placeholder'])

        # add full sentences -> how many per sentence?? dependent on self.num_samples?
        for _ in range(int(self.num_samples * 0.2 / len(full_sentences))):
            for i, row in full_sentences.iterrows():
                example = row["phrase"]
                language = row["language"]
                for entity in re.findall(r'\{([^}]+)\}', example):
                    if entity not in self.entity_types or entity not in unique_valued_entities: continue
                    while True:
                        value = str(self.entities[self.entities["entity"] == entity].sample()["value"].iloc[0])
                        value = value.strip()
                        if 100 > len(value) > 0: break
                    example = example.replace("{" + entity + "}", f"[{value}]({entity})")

                examples[row["intent"]].append(example)

        examples_list = []
        for intent in examples:
            for example in examples[intent]:
                examples_list.append({"intent": intent, "example": example})
        pd.DataFrame(examples_list).to_csv(os.path.join(self.path, "generated/training_examples.csv"), index=False)
        return examples, unique_phrased_entities
