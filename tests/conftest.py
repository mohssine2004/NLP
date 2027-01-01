"""Les tests n'appellent jamais un vrai Ollama : cette adresse refuse la connexion."""

import os

os.environ["OLLAMA_URL"] = "http://127.0.0.1:1"
