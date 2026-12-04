"""Manage MOSES scraping and training data."""

from modules.manager_base import ManagerBase


class BotManager(ManagerBase):
    def scrape(self):
        from modules.moses_scraper import scrape_moses
        return scrape_moses()

    def generate(self):
        from modules.generate_moses import MosesTrainingDataGenerator
        from modules.rasa_setup import write_domain_rules_nlu
        examples, entities, synonyms = MosesTrainingDataGenerator().run()
        write_domain_rules_nlu(self.bot_name, examples, "action_mts", entities,
                               synonyms=synonyms, nlu_file_name="generated")
