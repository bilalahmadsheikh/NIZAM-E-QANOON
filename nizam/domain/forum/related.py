"""The where-to-go page a question is plainly about, to be offered beneath its answer (D-477), as the time-limit page is (D-474).
Rules only, and silent unless the words say it. It names a trouble of `forum.yaml`, never a court: the reader still chooses the area."""
from __future__ import annotations

import re

from nizam.domain.forum.service import table
from nizam.domain.limitation.related import related as limits

# a time-limit page whose trouble has a place; an appeal's does not (it goes to the court above, which its own law names)
_FROM_LIMIT = {"cheque": "money", "money_lent": "money", "rent": "rent", "dower": "family", "wages": "wages", "work_injury": "work_injury", "consumer": "consumer", "information": "information",
               "dispossessed": "dispossessed", "grievance": "dismissed", "civil_servant": "dismissed"}
_REFUSE = r"refus\w*|(?:does|do|did|will|would|is|are)(?: not|n't)|won't|nahi\w*|nhi|inkar|نہیں|انکار"
# trouble -> what must all be found, in any order. A pattern that starts with "!" must not be found.
_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("fir", (r"\bF\.?I\.?R\b|ایف\s*آئی\s*آر|first information report", _REFUSE, r"!quash|cancel|delay")),
    ("online", (r"\bblackmail\w*|fake (?:account|profile|id)\b|\bhack\w*|cyber ?(?:stalk|bull|crime)\w*|بلیک\s*میل|جعلی (?:اکاؤنٹ|آئی ڈی)|ہیک",)),
    ("violence", (r"domestic violence|\b(?:husband|in-laws|shohar|susral)\b.*\b(?:beat\w*|hit(?:s|ting)?|violen\w*|maar\w*)|شوہر.*(?:مارتا|مار|تشدد)|گھریلو تشدد",)),
    ("harassment", (r"\bharass\w*|ہراس", r"\bwork(?:place)?\b|\boffice\b|\bboss\b|\bemploy\w*|\bdaftar\b|دفتر|ملازمت|\bjob\b")),
    ("dismissed", (r"\b(?:dismiss\w*|terminat\w*|fired|sacked|laid off|removed from service)\b|نوکری سے نکال|ملازمت سے نکال|\b(?:naukri|nokri|job) se nik[a]+l\w*",
                   r"\bwork\w*|\bjob\b|\bemploy\w*|\bservice\b|\bcompany\b|\bfactory\b|\bboss\b|\bnotice\b|n[ao]u?kri|نوکری|ملازمت",
                   r"!\b(?:suit|appeal|plaint|petition|revision|application|complaint|contract|lease|tenan\w*|agreement|tribunal)\b")),
    ("arrested", (r"\b(?:has|have|was|were|been|got|is)\b[^.?]{0,20}\barrested\b|\bpolice (?:has |have )?(?:arrested|taken|picked up) (?:my|him|her|me)\b|\bgiraft?[ae]r (?:kar|ho)|گرفتار|"
                  r"\bhow\b[^.?]{0,40}\b(?:get|apply for|obtain)\b[^.?]{0,20}\bbail\b",)),
    ("shared_property", (r"\bpartition\b|\bjoint(?:ly)?[ -]owned\b|\bjoint (?:house|land|property|ownership)\b|\bdivid\w*\b[^.?]{0,40}\b(?:house|land|property|plot)\b|\b(?:house|land|property|plot|zameen|makan|ghar)\b"
                         r"[^.?]{0,30}\b(?:divided|taqs[ei]+m)|(?:مکان|زمین|جائیداد|گھر)[^؟]{0,20}تقسیم|"
                         r"\bmy (?:brother|sister|uncle|cousin|famil)\w*\b[^.?]{0,40}\bshare\b", r"!\b1947\b|\bombuds\w*|\bIndia\b|\bsubcontinent\b")),
    ("rent", (r"\blandlord\w*|\btenants?\b|\bm[ae]?a?kan malik\b|\bkir[ay]+e?d[ae]r\b|مالک مکان|کرایہ دار",
              r"\bdeposit\b|\bevict\w*|\bthrow\b[^.?]{0,15}\bout\b|\brepairs?\b|\block(?:ed)?\b|\bnotice\b|\bsecurity\b|\brais\w*\b[^.?]{0,15}\brent\b|\bnikal\w*|بے دخل|نکال|ایڈوانس",
              r"!\bagricultur\w*|\bcrops?\b|\bappeal\w*|اپیل")),
    ("succession", (r"succession certificate|letters? of administration|وراثتی? سرٹیفکیٹ|جانشینی",)),
    ("womans_property", (r"\b(?:sister|daughter|widow|woman|women|wife|behen|beti|bewa)s?\b|\bmy brothers?\b.*\b(?:refuse|share|house|land)|بہن|بیٹی|بیوہ|عورت",
                         r"\bshare\b|\bproperty\b|\binherit\w*|\bhissa\b|حصہ|جائیداد|وراثت", r"deprive\w*|withh[eo]ld\w*|denied|taken over|" + _REFUSE)),
    ("federal_office", (r"\bwafaqi mohtasib\b|federal ombudsman|(?:electricity|gas|bijli) bill|(?:WAPDA|LESCO|SNGPL|SSGC|K-?Electric|NADRA|passport office)\b.*(?:complain\w*|wrong\w*|delay\w*|" + _REFUSE
                        + r")|بجلی کا بل|وفاقی محتسب",)),
    ("family", (r"\bkhula\b|\bkhul'?a\b|خلع|\bcustody\b|\bnan nafq\w*|نان نفقہ|\bmaintenance\b.*\b(?:husband|wife|child\w*|father)|\b(?:husband|wife|child\w*|father)\b.*\bmaintenance\b|"
                # D-483: "Can I keep my children?", "How can I see my child?": a parent seldom says "custody"
                r"\b(?:see|meet|visit|keep|get)\b[^.?]{0,12}\bmy (?:own )?(?:child|children|kids?|sons?|daughters?|baby)\b(?!['’]?s\b)|"
                r"\bapn[aei] bach\w*[^.?]{0,20}\b(?:mil\w*|rakh\w*|paas)\b|بچ(?:ے|وں|ی|ہ)[^؟]{0,15}(?:ملاقات|ملنے|مل سک|رکھ)",
                r"!safe custody|police custody|judicial custody|physical custody|in custody|custody of (?:the )?(?:police|accused|property|document)|\bappeal\w*|اپیل|"
                r"\b(?:school|college|admission|passport|visa|jail|prison|abroad|birth|b-?form|vaccin\w*|married|jaidad|property)\b")),
]
_RX = [(key, [(w.startswith("!"), re.compile(w.removeprefix("!"), re.I)) for w in words]) for key, words in _RULES]


def related(message: str, most: int = 2) -> list[dict]:
    said = " ".join(message.replace("’", "'").split())
    keys = [_FROM_LIMIT[x["key"]] for x in limits(said) if x["key"] in _FROM_LIMIT]
    keys += [key for key, words in _RX if all(bool(rx.search(said)) != never for never, rx in words)]
    by = {t["key"]: t for t in table()["troubles"]}
    return [{"key": k, "say": by[k]["say"], "say_ur": by[k]["ur"]} for k in list(dict.fromkeys(keys))[:most]]
