"""D-286 / D-292: a law + judgment training example must keep a rendered judgment claim. A reply that verifies by
dropping every judgment claim is not an example (it would teach the writer to ignore the judgments it is given)."""
from __future__ import annotations

import json

from nizam.generation.packet import to_record
from tools.finetune.select_examples import select

from test_generation_g0 import _packet, _reply
from test_generation_g1_render import FakeReader


def _answer(keep_judgment: bool) -> str:
    r = _reply()
    r["blocks"][1]["kind"] = "rule"                 # the governing rule T4 requires (as test_generation_applies does)
    if not keep_judgment:
        r["blocks"] = r["blocks"][:2]
    return json.dumps(r)


def _prompts(packet):
    return {"q": dict(qid="q", messages=[{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                      packet=to_record(packet))}


def test_the_reply_keeping_the_judgment_is_the_example():
    p = _packet()
    cands = [dict(qid="q", k=0, text=_answer(False), finish="stop"), dict(qid="q", k=1, text=_answer(True), finish="stop")]
    sft, dpo, report = select(_prompts(p), cands, FakeReader())
    assert len(sft) == 1 and sft[0]["messages"][-1]["content"] == _answer(True)
    assert report["outcomes"].get("VERIFIED_NO_JUDGMENT_CLAIM") == 1
    assert dpo and dpo[0]["rejected_reason"].startswith("VERIFIED_NO_JUDGMENT_CLAIM")


def test_a_reply_dropping_every_judgment_claim_gives_no_example():
    sft, _, report = select(_prompts(_packet()), [dict(qid="q", k=0, text=_answer(False), finish="stop")], FakeReader())
    assert not sft and report["outcomes"] == {"VERIFIED_NO_JUDGMENT_CLAIM": 1}


def test_a_statute_only_prompt_is_selected_as_before():
    sft, _, report = select(_prompts(_packet(with_judgment=False)),
                            [dict(qid="q", k=0, text=_answer(False), finish="stop")], FakeReader())
    assert len(sft) == 1 and "VERIFIED_NO_JUDGMENT_CLAIM" not in report["outcomes"]
