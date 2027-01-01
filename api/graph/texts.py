"""Textes fixes de l'application, sans consigne médicale.

Les versions arabe (ar) et darija (ary) sont des propositions.
TODO : les faire relire par une personne qui parle couramment ces langues.
"""

ALERT = {
    "fr": "Appelez le 141 (SAMU) ou le 15 (Protection civile) et activez le haut-parleur.",
    "ar": "اتصلوا بالرقم 141 (الإسعاف الطبي) أو 15 (الوقاية المدنية) وشغّلوا مكبر الصوت.",
    "ary": "عيطو على 141 (الإسعاف) ولا 15 (الوقاية المدنية) وشعلو مكبر الصوت.",
}
ASK_SCENARIO = {
    "fr": "Quelle est la situation ?",
    "ar": "ما هي الحالة؟",
    "ary": "شنو هي الحالة؟",
}
CONFIRM_SCENARIO = {
    "fr": "Situation reconnue : {scenario}. Est-ce bien cela ?",
    "ar": "الحالة التي فُهمت: {scenario}. هل هذا صحيح؟",
    "ary": "الحالة اللي تفهمات: {scenario}. واش هادشي صحيح؟",
}
ASK_ANSWER = {
    "fr": "Je n'ai pas compris la réponse. Choisissez un bouton.",
    "ar": "لم أفهم الجواب. اختاروا أحد الأزرار.",
    "ary": "ما فهمتش الجواب. ختارو واحد من الأزرار.",
}
OUT_OF_SCOPE = {
    "fr": "Je ne peux pas répondre à cette demande. En cas d'urgence, appelez le 141 ou le 15.",
    "ar": "لا يمكنني الرد على هذا الطلب. في حالة الطوارئ، اتصلوا بالرقم 141 أو 15.",
    "ary": "ما نقدرش نجاوب على هاد الطلب. إلا كانت حالة مستعجلة، عيطو على 141 ولا 15.",
}
UNAVAILABLE = {
    "fr": "Aucune fiche validée n'est disponible pour cette situation. Appelez le 141 ou le 15.",
    "ar": "لا توجد بطاقة معتمدة لهذه الحالة. اتصلوا بالرقم 141 أو 15.",
    "ary": "ما كايناش شي بطاقة معتمدة لهاد الحالة. عيطو على 141 ولا 15.",
}
END = {
    "fr": "Le guidage est terminé. En cas de besoin, appelez le 141 ou le 15.",
    "ar": "انتهى الإرشاد. عند الحاجة، اتصلوا بالرقم 141 أو 15.",
    "ary": "الإرشاد سالا. إلا احتاجيتو، عيطو على 141 ولا 15.",
}
