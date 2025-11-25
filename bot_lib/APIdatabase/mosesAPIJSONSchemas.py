"""
1.
    This class contains the structure of keys and attributes that we are going to get from the MOSES APIs endpoints.
    Update this JSON if new API endpoint data needs to be added to the database.
    
"""

class MosesAPIJSONSchemas:
    def __init__(self):

        self.nested_dicts = dict()


        self.nested_dicts["bolognamodulbeschreibung"] = {
            "bolognamodulbeschreibung": {} 
        }

        self.nested_dicts["bolognamodulpruefung"] = {
            "bolognamodulpruefung": {} 
        }

        self.nested_dicts["bolognamodulversion"] = {
        "bolognamodulversion": {} 
        }
        self.nested_dicts["semester"] = {
        "semester": {} 
        }
        self.nested_dicts["bolognamodul"] = {
        "bolognamodul": {} 
        }
        self.nested_dicts["bolognamodulbeschreibung"] = {
        "bolognamodulbeschreibung": {}
        }
        self.nested_dicts["bolognamodulpruefung"] = {
        "bolognamodulpruefung": {} 
        }
        self.nested_dicts["bolognamodulpruefungsform"] = {
        "bolognamodulpruefungsform": {} 
        }
        self.nested_dicts["makroturnus"] = {
        "makroturnus": {} 
        }
        self.nested_dicts["studiengangsbereich"] = {
        "studiengangsbereich": {} 
        }
        self.nested_dicts["studiengangsabbildung"] = {
        "studiengangsabbildung": {} 
        }
        self.nested_dicts["stupo"] = {
        "stupo": {} 
        }
        self.nested_dicts["studiengang"] = {
        "studiengang": {
        } 
        }
        self.nested_dicts["studiengangart"] = {
        "studiengangart": {} 
        }
        self.nested_dicts["makroturnus"] = {
        "makroturnus": {} 
        }
        self.nested_dicts["organisationseinheit"] = {
        "organisationseinheit": {} 
        }
        self.nested_dicts["bolognamodullistengruppe"] = {
         "bolognamodullistengruppe": {
            "childrenList": [{}],  # just N
         } 
        }
        self.nested_dicts["bolognamodullistenzuordnung"] = {
        "bolognamodullistenzuordnung": {} 
        }
        self.nested_dicts["bolognamodulliste"] = {
        "bolognamodulliste": {} 
        }
        self.nested_dicts["buchungsgruppe"] = {
        "buchungsgruppe": {} 
        }
        self.nested_dicts["calveranstaltung"] = {
        "calveranstaltung": {} 
        }
        self.nested_dicts["lvvorlage"] = {
        "lvvorlage": {} 
        }
        self.nested_dicts["veranstaltungsformat"] = {
        "veranstaltungsformat": {} 
        }
        self.nested_dicts["bolognamodulbestandteil"] = {
        "bolognamodulbestandteil": {} 
        }
        self.nested_dicts["bolognamodulbestandteilgruppe"] = {
        "bolognamodulbestandteilgruppe": {} 
        }
        self.nested_dicts["kurs"] = {
        "kurs": {} 
        }
        self.nested_dicts["bolognamodulbeschreibung"] = {
        "bolognamodulbeschreibung": {}
        }
        self.nested_dicts["campus"] = {
        "campus": {} 
        }
        self.nested_dicts["bolognamodulaufwand"] = {
        "bolognamodulaufwand": {} 
        }
        self.nested_dicts["bolognamodulliteratur"] = {
        "bolognamodulliteratur": {} 
        }


    def get_schemas(self):
        return self.nested_dicts
    
    def get_schema(self, key):
        return self.nested_dicts[key]
    
