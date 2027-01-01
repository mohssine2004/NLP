"""Étiquettes communes à la classification (T10), aux fiches (T11) et au graphe (T09).

Le modèle de langage ne renvoie que ces étiquettes, jamais un texte libre.
"""

SCENARIOS = {
    "arret_cardiaque": "Arrêt cardiaque",
    "etouffement": "Étouffement",
    "hemorragie": "Hémorragie externe",
    "brulure": "Brûlure",
    "inconscience": "Inconscience",
    "avc": "AVC",
}

ANSWERS = {
    "oui": "Oui",
    "non": "Non",
    "respire": "Respire",
    "ne_respire_pas": "Ne respire pas",
    "saigne": "Saigne",
}

UNCERTAIN = "incertain"
OUT_OF_SCOPE = "hors_perimetre"

# Boutons sans classification : ils ne sont jamais renvoyés par le modèle.
CONTINUE = "suite"
OTHER_SITUATION = "autre_situation"
BUTTONS = {
    CONTINUE: "Continuer",
    OTHER_SITUATION: "Autre situation",
}
