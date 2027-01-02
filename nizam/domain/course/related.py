"""The course-of-a-case page a question is plainly about, to be offered beneath its answer (D-495), as the where-to-go page is (D-477).
"What happens after an FIR is registered?" is answered by a whole Chapter and by no one section, so the search declines it: the page has
it stage by stage. Rules only, and silent unless the words ask how a case goes on."""
from __future__ import annotations

import re

from nizam.domain.course.service import table

_GOES = re.compile(r"\bwhat (?:happens|comes|will happen|is next|next)\b|\bstages?\b|\bstep[- ]by[- ]step\b|\bsteps\b|\bhow (?:does|do|is|will|long does)\b[^.?]{0,40}\b(?:case|trial|suit)s?\b"
                   r"[^.?]{0,15}\b(?:go|goes|work|works|proceed|proceeds|run|conducted|tried|move|progress)\b|\b(?:procedure|process|course) (?:of|for|in|at) (?:an? |the )?(?:criminal |civil |sessions? )?(?:case|trial|suit)s?\b|"
                   r"\bke ba+d kya\b|\bkais[ae]y? ch[ae]l\w*|کے بعد کیا|کیسے چلتا|مراحل", re.I)
_SUBJECT = [
    ("criminal", re.compile(r"\bF\.?I\.?R\b|\bcriminal (?:case|trial|matter|proceeding)s?\b|\bsessions? (?:case|trial)\b|\bchall?an\b|\b(?:murder|theft|fraud|drugs?) (?:case|trial)\b|\bafter (?:an? |the |my )?arrest\b|\b(?:been|was|got|is) arrested\b|"
                            r"\bfojdari\b|ایف\s*آئی\s*آر|فوجداری|چالان", re.I)),
    ("civil", re.compile(r"\bcivil (?:case|suit|trial|matter|proceeding)s?\b|\bplaint\b|\bsuit (?:is|has been|was) filed\b|\bfil(?:e|ing) a (?:civil )?suit\b|\bd[ie]wani\b|دیوانی", re.I)),
]
# a family, rent or labour case has its own Act's steps: the where-to-go page shows those
_OWN = re.compile(r"\bfamily\b|\bkhula\b|\bdivorce\b|\brent\b|\btenan\w*|\blabour\b|\bconsumer\b|\bbanking\b|\btax\b|\bterroris\w*|\bcourt[- ]martial\b|خلع|طلاق|کرایہ", re.I)


def related(message: str) -> list[dict]:
    said = " ".join(message.replace("’", "'").split())
    if not _GOES.search(said) or _OWN.search(said):
        return []
    key = next((k for k, rx in _SUBJECT if rx.search(said)), None)
    return [{"key": key, "say": table()[key]["say"], "say_ur": table()[key]["ur"]}] if key else []
