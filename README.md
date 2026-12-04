# Moses

MTS/MOSES provides module and study planning. Its Rasa setup and lifecycle
overrides are at the root. The SDK actions live in `actions/`, the dialogue
behavior in `action_logic.py`, and the database and training implementation
in `bot_lib/`. Versioned MOSES inputs live in [Data](https://github.com/CHATU-Berlin/Data).
The generated NLU training set stays in the local asset workspace.
Start or train this bot as `mts`.

See the [modular server guide](https://github.com/CHATU-Berlin/CHATU/blob/master/MODULAR.md).
