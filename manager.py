from pathlib import Path
import pandas as pd

from chatu.chatu_lib import ManagerBase
from chatu.chatu_lib.cli import run_manager_cli
from chatu.chatu_lib.rasa_builder import RasaBuilder
from chatu.chatu_lib.config import Config
from chatu.chatu_lib.rasa_setup import write_domain_rules_nlu

from .bot_lib.generate_moses import MosesTrainingDataGenerator
from .bot_lib.database_moses import DatabaseExecutor


class BotManager(ManagerBase):
    def initial_setup(self) -> None:
        config = Config(bot_name=self.bot_name)
        RasaBuilder(repo_root=config.repo_root, bot_name=self.bot_name).build(bot_name=self.bot_name, output_dir=Path(
            __file__).resolve().parent)

    def scrape(self) -> None:
        config = Config(bot_name=self.bot_name)

        # Run the full scraping pipeline
        from .bot_lib.APIdatabase.scrape_pipeline import MTSScrapePipeline
        pipeline = MTSScrapePipeline(bot_name=self.bot_name, repo_root=config.repo_root)
        pipeline.run()

        # After pipeline completes, export entities from final database
        db_path = config.get_path("mts_database_path")
        if db_path is None:
            db_path = config.get("mts_database_path")  # Fallback to raw value if absolute path
        db = DatabaseExecutor(str(db_path))

        # Export distinct values per column for entity value generation
        columns = db.execute_query("PRAGMA table_info(study_program);")
        entities_dir = config.repo_root / "mts" / "data" / "MTS" / "entities"
        entities_dir.mkdir(parents=True, exist_ok=True)
        for col in columns:
            name = col["name"]
            df = pd.DataFrame(db.execute_query(f"select distinct {name} as value from study_program;"))
            if "value" not in df:
                continue
            df = df[df["value"].astype(str).str.len() > 0]
            df.sort_values(by=["value"]).to_csv(entities_dir / f"{name}.csv", index=False)

        # Persist curated table snapshot for downstream use
        table = pd.DataFrame(db.execute_query("SELECT * FROM study_program;")).drop_duplicates(keep="first")
        db_file_path = config.get_path("mts_database_file")
        db_pkl_path = config.get_path("mts_database_pkl")
        table.to_csv(str(db_file_path) if db_file_path else config.get("mts_database_file"), index=False)
        table.to_pickle(str(db_pkl_path) if db_pkl_path else config.get("mts_database_pkl"))

    def generate(self) -> None:
        examples, entities, synonyms = MosesTrainingDataGenerator().run()
        write_domain_rules_nlu("mts", examples, "action_mts", entities, synonyms=synonyms, nlu_file_name="generated")


if __name__ == "__main__":
    run_manager_cli(BotManager)


