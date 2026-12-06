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


def test_among_clean_replies_the_one_with_an_under_shown_block_is_chosen(monkeypatch):
    """D-304: both replies are clean; the one carrying a procedure block is the example"""
    import tools.finetune.select_examples as S
    from tools.finetune.grading import Grade
    monkeypatch.setattr(S, "grade", lambda packet, qid, text, *a, **k: Grade(True, "VERIFIED", cites_rule=True, rendered=2))
    plain = json.dumps({"blocks": [{"block_id": "B1", "kind": "rule", "claims": []}]})
    rich = json.dumps({"blocks": [{"block_id": "B1", "kind": "rule", "claims": []},
                                  {"block_id": "B2", "kind": "procedure", "claims": []}]})
    sft, _, _ = select(_prompts(_packet(with_judgment=False)),
                       [dict(qid="q", k=0, text=plain, finish="stop"), dict(qid="q", k=1, text=rich, finish="stop")],
                       FakeReader())
    assert sft[0]["messages"][-1]["content"] == rich


def test_law_applied_counts_only_where_the_judgment_applied_a_provision():
    from tools.finetune.select_examples import rich_blocks
    reply = json.dumps({"blocks": [{"kind": "law_applied"}]})
    assert rich_blocks(reply, _packet(), "judgment_summary") == 1                    # the packet holds provisions
    assert rich_blocks(reply, _packet(with_judgment=False), "legal_answer") == 0     # not an answer's block


def test_a_question_naming_no_law_prefers_the_reply_naming_its_law():
    """D-306: "What does the law say about budget?" -> the reply saying which law it describes is the example"""
    from dataclasses import replace
    from tools.finetune.select_examples import names_its_law
    p = replace(_packet(with_judgment=False), question="What does the law say about bribes?")
    law = next(i.label for i in p.items if i.kind == "provision").split(",")[0]
    named = json.dumps({"blocks": [{"kind": "short_answer", "claims": [{"text": f"Under the {law}, a bribe is an offence."}]}]})
    bare = json.dumps({"blocks": [{"kind": "short_answer", "claims": [{"text": "The law makes a bribe an offence."}]}]})
    assert names_its_law(named, p, "legal_answer") == 1 and names_its_law(bare, p, "legal_answer") == 0
    asked = replace(p, question=f"What does the {law} say about bribes?")
    assert names_its_law(named, asked, "legal_answer") == 0                 # the question named it: no preference
