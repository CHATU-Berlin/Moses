"""Prompts for MTS entity handling and result summaries."""


ENTITY_RANGE = """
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


def entity_range_query(entity_dataframe, current_message):
    return (
        f"entity_dataframe: {entity_dataframe}\n\n"
        f"current_message: {current_message}\n\n"
        f"Output JSON:"
    )


FOLLOW_UP = """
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


def follow_up_query(previous_user_messages, current_message, previous_dialogue_state, previous_result_table, entity_groups):
    return (
        f"previous_message: {previous_user_messages}\n\n"
        f"current_message: {current_message}\n\n"
        f"previous_dialogue_state: {previous_dialogue_state}\n\n"
        f"previous_result_table: {previous_result_table}\n\n"
        f"entity_groups: {entity_groups}\n\n"
        f"Output JSON:"
    )


ENTITY_RANKING = """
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


def entity_ranking_query(entity_value, full_message, entity_description, top_n):
    return (
        f"query_string: {entity_value}\n"
        f"full_message: {full_message}\n"
        f"entity_description: {entity_description}\n"
        f"top_n: {top_n}\n"
        f"Output JSON:"
    )


ENTITY_SELECTION = '''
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


def entity_selection_query(entity, entity_value, candidate_dict, message):
    return (
        f"entity_type: {entity}, \n\n entity_value: {entity_value}, \n\n"
        f" candidate_dict: {candidate_dict}\n\n, message : {message}\n\n, Output JSON:"
    )


RESULT_SUMMARY = '''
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


def result_summary_query(last_user_message, asked_columns, selected_entities, nlg_result_df, language):
    return (
        f"last user message: {last_user_message}, \n\n intents: {asked_columns}, \n\n"
        f" entities: {selected_entities}\n\n, \n\n results: {nlg_result_df} \n\n, language: {language} \n\n"
        "Output json:"
    )
