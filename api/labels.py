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

# Textes des boutons en arabe et en darija. Propositions, à relire comme graph/texts.py.
TRANSLATIONS = {
    "ar": {
        "arret_cardiaque": "توقف القلب",
        "etouffement": "اختناق",
        "hemorragie": "نزيف خارجي",
        "brulure": "حرق",
        "inconscience": "فقدان الوعي",
        "avc": "سكتة دماغية",
        "oui": "نعم",
        "non": "لا",
        "respire": "يتنفس",
        "ne_respire_pas": "لا يتنفس",
        "saigne": "ينزف",
        "suite": "متابعة",
        "autre_situation": "حالة أخرى",
    },
    "ary": {
        "arret_cardiaque": "القلب وقف",
        "etouffement": "مخنوق",
        "hemorragie": "الدم كيسيل",
        "brulure": "حرقة",
        "inconscience": "غايب على الوعي",
        "avc": "جلطة فالدماغ",
        "oui": "إيه",
        "non": "لا",
        "respire": "كيتنفس",
        "ne_respire_pas": "ما كيتنفسش",
        "saigne": "كيسيل منو الدم",
        "suite": "كمل",
        "autre_situation": "حالة أخرى",
    },
}


def button_text(id_: str, language: str) -> str:
    french = SCENARIOS | ANSWERS | BUTTONS
    return TRANSLATIONS.get(language, french)[id_]
