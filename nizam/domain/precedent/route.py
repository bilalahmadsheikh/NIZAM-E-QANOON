"""The answer's route (ANSWER-COMPOSITION stage 1; D-359, ANSWER-LAYER-PLAN B3): law first, or precedent.

Chosen from the question's words and the law gate's own finding, never by a model:
  * the statute search's source veto already names a court's decision, case law, precedents or a law report
    (`gate.refer_to == "precedent"`, D-170)                                         -> precedent ("source")
  * a case by its number ("Civil Appeal No. 415 of 2018", "W.P. No. 12505/2020")   -> precedent ("case")
  * "judgments on / case law on / rulings under ..."                              -> precedent ("judgments_on")
  * anything else                                                                 -> law first, judgments joined
                                                                                     by the situation gate (D-355)
On the precedent route the judgments are cited only if the precedent gate (D-174) passes them; the law answer, if
its own gate passed, stands beside them. INV-2 holds on both routes: nothing is written from material no gate passed.
"""
from __future__ import annotations

import re

_CASE_KIND = (r"(?:civil|criminal|crl\.?|cr\.?|constitution(?:al)?|writ|review|regular\s+(?:first|second)|intra[- ]court|"
              r"jail|murder|bail|human\s+rights|suo\s+motu|tax|income\s+tax|sales\s+tax|first|second)?\s*")
_CASE_NOUN = (r"(?:appeal|appl\.?|petition|revision|application|reference|case|suit|miscellaneous|misc\.?|"
              r"c\.?\s?p\.?\s?l\.?\s?a\.?|c\.?\s?a\.?|c\.?\s?p\.?|w\.?\s?p\.?|cr\.?\s?a\.?|crl\.?\s?a\.?|crl\.?\s?p\.?|"
              r"c\.?\s?r\.?|r\.?\s?f\.?\s?a\.?|f\.?\s?a\.?\s?[ob]\.?|i\.?\s?c\.?\s?a\.?|r\.?\s?s\.?\s?a\.?|"
              r"s\.?\s?m\.?\s?c\.?|h\.?\s?r\.?\s?c\.?)")
# the number as printed: "415", "S-424", "1729-L", "02-D", "41-K"; "No." is often left out ("Crl. Appeal 138/2024")
CASE_NUMBER = re.compile(r"\b" + _CASE_KIND + _CASE_NOUN + r"\s*(?:No\.?\s*)?(?:[A-Z]-)?\d+(?:-[A-Z]{1,2})?\s*"
                         r"(?:of|/)\s*(?:19|20)\d{2}\b", re.I)
JUDGMENTS_ON = re.compile(r"\b(?:case[- ]law|judgments?|judgements?|rulings?|precedents?)\s+"
                          r"(?:on|under|about|interpreting|regarding|concerning|applying)\b", re.I)


def route_of(question: str, law=None) -> tuple[str, str | None]:
    """("precedent", why) or ("law", None). `law` is retrieve()'s result for the same question, if run."""
    gate = getattr(law, "gate", None) or {}
    if gate.get("refer_to") == "precedent":
        return "precedent", "source"
    if CASE_NUMBER.search(question or ""):
        return "precedent", "case"
    if JUDGMENTS_ON.search(question or ""):
        return "precedent", "judgments_on"
    return "law", None
