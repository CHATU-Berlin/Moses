import copy
import json


def split_lists(list1, list2):
    intersection = list(set(list1) & set(list2))
    return intersection, list(set(list1) - set(intersection)), list(set(list2) - set(intersection))

def restructure_entity_descriptions():
    with open('data/MTS/entity_variables.json', 'r') as file:
        entity_variables = json.load(file)

    for type in entity_variables:
        new = copy.deepcopy(entity_variables[type]["description"])
        if "intent_phrases" not in new: new["intent_phrases"] = {"english":[], "deutsch":[]}
        if "entity_phrases" not in new: new["entity_phrases"] = {"english":[], "deutsch":[]}
        if "phrases" not in new: new["phrases"] = {"english":[], "deutsch":[]}
        for language in ["deutsch", "english"]:
            new["phrases"][language], new["intent_phrases"][language], new["entity_phrases"][language] = split_lists(new["intent_phrases"][language], new["entity_phrases"][language])
        entity_variables[type]["description"] = new

    with open('data/MTS/entity_variables.json', 'w', encoding="utf-8") as file:
        json.dump(entity_variables, file, indent=2, ensure_ascii=False)
