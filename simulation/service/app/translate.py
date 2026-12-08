"""Optional English -> Urdu translation for the counsel pipeline: NLLB-200 (the project's translator), loaded on first use.

Enabled with NQ_URDU_TRANSLATE=nllb. Needs `transformers` and `torch` (not in service/requirements.txt, so the service runs without them and
answers an Urdu speaker in English). The model translates already-checked English, so it can add no citation or fact: markers are protected
by counsel.translate_protected and a result that is not Urdu is dropped.
"""
from __future__ import annotations

import os
from typing import Callable

MODEL = os.getenv("NQ_NLLB_MODEL", "facebook/nllb-200-distilled-600M")


def nllb_translator() -> Callable[[str], str] | None:
    if os.getenv("NQ_URDU_TRANSLATE", "").lower() != "nllb":
        return None
    try:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    except ImportError:
        return None
    loaded: dict = {}

    def translate(text: str) -> str:
        if not loaded:
            loaded["tok"] = AutoTokenizer.from_pretrained(MODEL, src_lang="eng_Latn")
            loaded["model"] = AutoModelForSeq2SeqLM.from_pretrained(MODEL)
        tok, model = loaded["tok"], loaded["model"]
        inputs = tok(text, return_tensors="pt", truncation=True, max_length=400)
        out = model.generate(**inputs, forced_bos_token_id=tok.convert_tokens_to_ids("urd_Arab"), max_new_tokens=400, num_beams=4)
        return tok.batch_decode(out, skip_special_tokens=True)[0]

    return translate
