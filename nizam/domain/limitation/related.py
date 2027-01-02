"""The time-limit page a question of law is plainly about, to be offered beneath its answer (docs/06 §7, docs/13; D-474).

Rules only, and silent unless the words say it: a link to the wrong page would tell a reader of the wrong time. It names a
situation of `cases.yaml`, never a case or a period; the reader still chooses their case from the law's own words (LIM-0).
English, Roman Urdu and Urdu, as people write them."""
from __future__ import annotations

import re

from nizam.domain.limitation.service import table

_UNPAID = r"(?:\b(?:not|never|without|refus\w*|withh[eo]ld\w*|unpaid|owe[sd]?|arrears|remaining|delay\w*|nahi\w*|nai|nhi)\b|n't\b|نہیں|نہ|روک)"
# situation -> what must all be found, in any order. A pattern that starts with "!" must not be found.
_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("cheque", (r"\bche(?:que|ck)s?\b|\bchq\b|چیک", r"bounc\w*|dishono\w*|insufficient|returned|" + _UNPAID, r"!\bbail\b|\bmy bank\b|\bpresent\w*")),
    ("rent_appeal", (r"\brent\w*\b|\bevict\w*|کرای", r"\bappeal\w*|اپیل")),
    ("family_appeal", (r"family (?:court|judge)|khula|maintenance|custody|فیملی|خلع|نفقہ|خرچ", r"\bappeal\w*|اپیل")),
    ("rent", (r"\brent\b|\btenants?\b|\bkiray?a(?:dar)?\b|کرای", r"arrears|unpaid|\bvacat\w*|\bleave\b|\bkhali\b|خالی|" + _UNPAID,
              r"!deposit|advance|regist|\bappeal|\bmy (?:landlord|landowner)|threw me|\bI rent\b|\bleave to\b|اپیل")),
    ("dower", (r"\bdower\b|ha(?:q|k)\s*-?\s*(?:e\s*-?\s*)?me?he?r|\bmehe?r\b|حق\s*مہر", _UNPAID + r"|\bpaid\b|\bclaim\w*|\brecover\w*|\bask for\b|\bdemand\w*|\bmang|مانگ|لینا",
               r"!non-payment of maintenance")),
    ("wages", (r"\bwages?\b|\bsalar(?:y|ies)\b|\bovertime\b|tankh?w?ah?|تنخواہ|اجرت", _UNPAID, r"!government servant|civil servant")),
    # D-488: hurt or killed at work, whoever asks: the worker, or the family of one who died
    ("work_injury", (r"\b(?:injur\w*|hurt|accidents?|died|dies|killed|death|crushed|lost (?:my|his|her) (?:hand|finger|arm|leg|eye|foot)\w*)\b|\bzak?hmi\b|\bhaa?dsa\b|\bchoo?t\b|"
                     r"workm[ae]n'?s'? compensation|workers?'? compensation|چوٹ|زخمی|حادث|فوت",
                     r"\b(?:at|during) work\b|\bon (?:the |his |her |my )?(?:job|duty|site)\b|\bfactory\b|\bworkplace\b|\bworkm[ae]n|\bworkers?\b|\bemployers?\b|\bcoal mine\b|\bconstruction site\b|"
                     r"\bkaam (?:karte|ke dor|par)|کام (?:کے دوران|کرتے|پر)|فیکٹری|کارخان|مزدور",
                     r"!\b(?:murder\w*|qatl\w*|robb\w*|harass\w*|polic\w*|terror\w*|beat\w*|notice|reputation)\b|قتل|ہراس|\bappeal\w*|اپیل")),
    ("civil_servant", (r"civil servant|government (?:servant|employee|job)|sarkari mulazim|سرکاری ملازم",
                       r"appeal|dismiss\w*|remov\w*|promot\w*|seniority|suspen\w*|transfer\w*|penalt\w*|tribunal|اپیل|برطرف|معطل|ترقی")),
    ("grievance", (r"\bdismiss\w*|\bterminat\w*|\bfired\b|\bsacked\b|naukri se nikal|نوکری سے نکال|برطرف",
                   r"\bwork(?:er|man|men|place)?s?\b|\bemploy\w*|\bjob\b|\bfactory\b|naukri|نوکری|ملازم|مزدور", r"!civil servant|government (?:servant|employee)|\bcase\b|\bsuit\b|\bappeal\b|سرکاری")),
    ("consumer", (r"\bconsumer\b|\bdefective\b|\bfaulty\b|\bwarranty\b|صارف|خراب مال",)),
    ("pre_emption", (r"pre-?emption|\bshuf+a\b|شفعہ",)),
    ("defamation", (r"\bdefam\w*|\blibel\b|\bslander\b|ہتک",)),
    ("information", (r"right to information|information (?:request|commission)|معلومات تک رسائی", r"!constitution")),
    ("sale_of_land", (r"agreement to sell|specific performance|\bbayana\b|بیعانہ", r"!attest|witness|scribe")),
    ("dispossessed", (r"\bdispossess\w*|illegal(?:ly)? occup\w*|land grab\w*|\bqabz[ae]\b|قبضہ", r"\bland\b|\bhouse\b|\bplot\b|\bproperty\b|\bshop\b|zameen|makan|ghar|زمین|مکان|گھر|پلاٹ|دکان", r"!adverse|mukhalif|مخالفانہ")),
    ("ex_parte", (r"ex[- ]parte|یک\s*طرفہ",)),
    ("money_lent", (r"\bloan\b|\blent\b|\budhaa?r\b|\bqarz\w*|ادھار|قرض", _UNPAID + r"|return|recover|back|wapa?s|واپس", r"!\bbank\b|\brepay\b|guarantor|secured|\bI borrowed\b|بینک")),
    ("civil_appeal", (r"\bcivil (?:court|suit|judge|decree|case)|دیوانی", r"\bappeal\w*|اپیل")),
    ("criminal_appeal", (r"\bconvict\w*|\bsentence[ds]?\b|\bacquit\w*|فوجداری|سزا", r"\bappeal\w*|اپیل")),
]
_RX = [(key, [(w.startswith("!"), re.compile(w.removeprefix("!"), re.I)) for w in words]) for key, words in _RULES]


def related(message: str, most: int = 2) -> list[dict]:
    said = " ".join(message.replace("’", "'").split())
    keys = [key for key, words in _RX if all(bool(rx.search(said)) != never for never, rx in words)]
    by = table()["by_key"]
    return [{"key": k, "say": by[k]["say"], "say_ur": by[k]["ur"]} for k in keys[:most]]
