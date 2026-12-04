"""Rasa actions owned by Moses."""

from typing import Any, Text, Dict, List
from rasa_sdk import Action, Tracker
from rasa_sdk.executor import CollectingDispatcher
from rasa_sdk.events import SlotSet

import logging
logging.basicConfig(format='%(asctime)s;%(levelname)s - %(message)s', level=logging.INFO, datefmt='%Y-%m-%d %H:%M:%S')

from ..action_logic import Arguments


class ActionMTS(Action):

    def name(self) -> Text:
        return "action_mts"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        if tracker.latest_message["intent"]["name"] == "confirm+resetall":


            print("confirm+resetall called in the main action")
            print(tracker.latest_message.get("entities", []))
            if not any(ent.get("entity") == "module_title_itype" for ent in tracker.latest_message.get("entities", [])):

                if tracker.get_slot('language')  == "deutsch":
                    dispatcher.utter_message(text='Die Tabelle wurde zurückgesetzt. Alle Spalten und Filter werden gelöscht.')
                
                if tracker.get_slot('language') == "english":
                    dispatcher.utter_message(text='The table has been reset. All columns and filters are forgotten.')

            
                return [SlotSet('data', None)]
            
            else:
                print("confirm+resetall has a module_title_itype")

                args = Arguments(tracker, dispatcher, domain)
                args.run()
                return args.end()

        else:
            args = Arguments(tracker, dispatcher, domain)
            args.run()
            return args.end()


class ActionMore(Action):

    def name(self) -> Text:
        return "action_more"

    def run(self, dispatcher: CollectingDispatcher,
            tracker: Tracker,
            domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:

        args = Arguments(tracker, dispatcher, domain)

        args.utter_more()
        return args.end()


__all__ = ('ActionMTS', 'ActionMore')
