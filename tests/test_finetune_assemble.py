"""D-303: the training set's one assembly (D-281). Every example passes again: its prompt compiles byte-identical, its
reply is still clean (a law + judgment one keeps a judgment claim), no Supreme Court judgment, never a golden gold
unit; held out by law in every task and summaries by judgment; nothing trimmed."""
from __future__ import annotations

import json
from dataclasses import replace

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest
from nizam.generation.packet import to_record
from nizam.generation.prompt import compile_prompt
from tools.finetune.assemble import assemble, held_out_judgment
from tools.finetune.trim_examples import held_out

from test_generation_g0 import _packet, _reply
from test_generation_g1_render import FakeReader


# law ids that are, and are not, in the held-out tenth (md5 % 10)
KEEP = [f"law-k{i}" for i in range(200) if not held_out(f"law-k{i}")][:4]
HELD = next(f"law-h{i}" for i in range(1000) if held_out(f"law-h{i}"))


def _answer(keep_judgment=True):
    r = _reply()
    r["blocks"][1]["kind"] = "rule"
    if not keep_judgment:
        r["blocks"] = r["blocks"][:2]
    return json.dumps(r)


def _write(d, task, qid, packet, reply, questions=None):
    # written at the training level, as every training tool writes them (D-309)
    pr = compile_prompt(GenerationRequest(request_id=qid, task="legal_answer", packet=packet,
                                          reading_level=TRAINING_READING_LEVEL))
    msgs = [dict(m) for m in pr.messages]
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "prompts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(qid=qid, messages=msgs, packet=to_record(packet), task="legal_answer")) + "\n")
    with open(d / "sft.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(qid=qid, messages=msgs + [{"role": "assistant", "content": reply}],
                                base_failed=False)) + "\n")
    with open(d / "questions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(questions or dict(qid=qid, form="citizen", jurisdiction="fed")) + "\n")


def _law(packet, law):
    """the packet with every provision under the given instrument id"""
    items = tuple(replace(i, facts=tuple((k, v) for k, v in i.facts if k != "instrument_id") + (("instrument_id", law),))
                  if i.kind == "provision" else i for i in packet.items)
    return replace(packet, items=items)


def test_a_clean_example_is_trained_and_the_mix_is_reported(tmp_path):
    _write(tmp_path / "st", "statute", "q1", _law(_packet(with_judgment=False), KEEP[0]), _answer(False))
    _write(tmp_path / "pr", "precedent", "q1+j", _law(_packet(), KEEP[0]), _answer(True),
           dict(qid="q1+j", form=None))
    out = assemble({"statute": [tmp_path / "st"], "precedent": [tmp_path / "pr"]}, FakeReader(), frozenset())
    r = out["report"]
    assert r["statute"]["counts"]["train"] == 1 and r["precedent"]["counts"]["train"] == 1
    assert {t["task"] for t in out["train"]} == {"statute", "precedent"}
    assert r["mix"]["precedent"]["share"] == 0.5 and r["longest_tokens"] > 0
    # the law + judgment example takes its law and form from its statute question
    assert r["precedent"]["shares"]["form"] == {"citizen": 1}


def test_a_changed_prompt_is_sent_for_regeneration_not_trained(tmp_path):
    d = tmp_path / "st"
    _write(d, "statute", "q1", _law(_packet(with_judgment=False), KEEP[0]), _answer(False))
    rows = [json.loads(x) for x in open(d / "sft.jsonl")]
    rows[0]["messages"][0]["content"] += " (an older policy)"
    (d / "sft.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    out = assemble({"statute": [d]}, FakeReader(), frozenset())
    assert out["report"]["statute"]["counts"]["prompt_changed"] == 1 and out["regenerate"] == [
        {"qid": "q1", "task": "statute"}] and not out["train"]


def test_a_judgment_example_without_a_judgment_claim_and_a_gold_example_are_dropped(tmp_path):
    _write(tmp_path / "pr", "precedent", "q2+j", _law(_packet(), KEEP[1]), _answer(False))
    out = assemble({"precedent": [tmp_path / "pr"]}, FakeReader(), frozenset())
    assert out["report"]["precedent"]["counts"]["failed_regrade"] == 1
    p = _law(_packet(with_judgment=False), KEEP[1])
    _write(tmp_path / "st", "statute", "q3", p, _answer(False))
    gold = frozenset(i.key for i in p.items if i.kind == "provision")
    out = assemble({"statute": [tmp_path / "st"]}, FakeReader(), gold)
    assert out["report"]["statute"]["counts"]["cites_gold"] == 1


def test_a_supreme_court_judgment_never_enters(tmp_path):
    p = _law(_packet(), KEEP[2])
    items = tuple(replace(i, facts=tuple((k, v) for k, v in i.facts if k != "court") +
                          (("court", "Supreme Court of Pakistan"),)) if i.kind == "judgment_paragraph" else i
                  for i in p.items)
    _write(tmp_path / "pr", "precedent", "q4+j", replace(p, items=items), _answer(True))
    out = assemble({"precedent": [tmp_path / "pr"]}, FakeReader(), frozenset())
    assert out["report"]["precedent"]["counts"]["supreme_court"] == 1 and not out["train"]


def test_a_held_out_law_is_held_out_and_the_per_law_cap_holds(tmp_path):
    _write(tmp_path / "st", "statute", "q5", _law(_packet(with_judgment=False), HELD), _answer(False))
    for n in range(3):
        _write(tmp_path / "st", "statute", f"r{n}", replace(_law(_packet(with_judgment=False), KEEP[3]),
                                                           question=f"A distinct question {n}?"), _answer(False))
    out = assemble({"statute": [tmp_path / "st"]}, FakeReader(), frozenset(), per_law=2)
    c = out["report"]["statute"]["counts"]
    assert c["heldout"] == 1 and c["law_cap"] == 1 and c["train"] == 2
    assert out["heldout"][0]["qid"] == "q5"
    assert isinstance(held_out_judgment("x"), bool)


def test_a_small_task_is_weighted_and_the_shares_count_the_copies(tmp_path):
    """D-304: weights repeat a task's verified examples in the one pass; held-out examples are never repeated"""
    _write(tmp_path / "st", "statute", "q1", _law(_packet(with_judgment=False), KEEP[0]), _answer(False))
    _write(tmp_path / "pr", "precedent", "q1+j", _law(_packet(), KEEP[0]), _answer(True), dict(qid="q1+j", form=None))
    out = assemble({"statute": [tmp_path / "st"], "precedent": [tmp_path / "pr"]}, FakeReader(), frozenset(),
                   weights={"precedent": 2})
    m = out["report"]["mix"]
    assert m["precedent"] == {"examples": 1, "weight": 2, "in_pass": 2, "share": round(2 / 3, 4)}
    assert sorted(e["copy"] for e in out["train"] if e["task"] == "precedent") == [0, 1]


def test_the_same_prompt_is_trained_once_and_the_quota_drops_easy_examples(tmp_path):
    """D-306: a duplicated prompt (two question sets, one packet) is kept once; FINETUNE-PLAN §3's quota drops examples
    easy on both counts until 40% are base-failed"""
    p = _law(_packet(with_judgment=False), KEEP[0])
    _write(tmp_path / "st", "statute", "a1", p, _answer(False))
    _write(tmp_path / "st", "statute", "a1-twin", p, _answer(False))
    out = assemble({"statute": [tmp_path / "st"]}, FakeReader(), frozenset(), quota=False)
    assert out["report"]["statute"]["counts"] == {"examples": 2, "duplicate_prompt": 1, "train": 1}
    d = tmp_path / "q"
    for n in range(5):                                  # 5 easy examples on 5 laws, 1 base-failed hard example
        _write(d, "statute", f"e{n}", _law(_packet(with_judgment=False), KEEP[n % 4] + str(n)), _answer(False),
               dict(qid=f"e{n}", form="citizen", jurisdiction="fed"))
    rows = [json.loads(x) for x in open(d / "sft.jsonl")]
    rows[0]["base_failed"] = True
    (d / "sft.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (d / "difficulty.jsonl").write_text("\n".join(json.dumps(dict(qid=f"e{n}", tier="hard" if n == 0 else "easy"))
                                                  for n in range(5)) + "\n")
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), template_cap=None)   # not about templates
    q = out["report"]["quota"]["statute"]
    assert q["base_failed_share"] >= 0.4 and q["met"] and out["report"]["statute"]["counts"]["train"] < 5


def test_template_questions_are_capped_but_a_laws_only_example_stays(tmp_path):
    """D-308: at most 15% templates; a template that is its law's only example is kept"""
    from tools.finetune.assemble import is_template
    assert is_template("What does the law say about budget?") and is_template("What does section 5 of the Act provide?")
    assert not is_template("My landlord locked my shop while I was away. Can he do that?")
    d = tmp_path / "st"
    for n in range(6):                                       # 6 templates on one law, 4 situations on another
        _write(d, "statute", f"t{n}", replace(_law(_packet(with_judgment=False), KEEP[0]),
                                               question=f"What does the law say about topic {n}?"), _answer(False))
    for n in range(4):
        _write(d, "statute", f"s{n}", replace(_law(_packet(with_judgment=False), KEEP[1]),
                                               question=f"My neighbour built a wall on my land in case {n}. What now?"),
               _answer(False))
    _write(d, "statute", "only", replace(_law(_packet(with_judgment=False), KEEP[2]),
                                         question="What does the law say about rare things?"), _answer(False))
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, per_law=99)
    kept = {e["qid"] for e in out["train"]}
    assert "only" in kept and all(f"s{n}" in kept for n in range(4))
    t = out["report"]["templates"]["statute"]
    # breadth outranks the cap: each law taught only by templates keeps one
    assert t["templates"] <= max(round(0.15 * t["of"]) + 1, t["protected"]) and t["protected"] == 2 and t["dropped"] == 5


def test_a_judgment_with_withheld_names_never_enters(tmp_path):
    """D-313: an example whose packet holds a judgment whose names are withheld (D-131) is not trained"""
    p = _law(_packet(), KEEP[0])
    jid = next(i.judgment_id for i in p.items if i.judgment_id)
    _write(tmp_path / "pr", "precedent", "q1+j", p, _answer(True), dict(qid="q1+j", form=None))
    out = assemble({"precedent": [tmp_path / "pr"]}, FakeReader(), frozenset(), withheld=frozenset({jid}))
    assert out["report"]["precedent"]["counts"]["withheld_names"] == 1 and not out["train"]
    out = assemble({"precedent": [tmp_path / "pr"]}, FakeReader(), frozenset(), withheld=frozenset({"other"}))
    assert len(out["train"]) == 1


def test_at_most_two_language_versions_of_a_situation(tmp_path):
    """D-313: the English, Urdu and Roman Urdu versions of one situation, with the same evidence, keep two; a version
    with other evidence is another situation; which language goes rotates by situation"""
    from tools.finetune.assemble import language_variants
    d = tmp_path / "st"
    base = _law(_packet(with_judgment=False), KEEP[0])
    for n in range(6):
        for lang, q in (("sc", f"My shop was sealed, case {n}."), ("ur", f"میری دکان سیل کر دی گئی، کیس {n}"),
                        ("ro", f"Meri dukaan seal kar di gayi, case {n}.")):
            _write(d, "statute", f"{lang}2-{n:04d}", replace(base, question=q), _answer(False))
    other = replace(_law(_packet(with_judgment=False), KEEP[1]), question="Meri zameen par qabza hai.")
    _write(d, "statute", "ro2-0000x", other, _answer(False))
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, per_law=99, template_cap=None)
    kept = {e["qid"] for e in out["train"]}
    assert len(kept) == 6 * 2 + 1 and "ro2-0000x" in kept
    lv = out["report"]["language_versions"]["statute"]
    assert lv["dropped"] == 6 and len(lv["by_language"]) >= 2      # rotated, not always the same language
    assert language_variants([], 2) == (set(), {})
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, per_law=99, template_cap=None,
                   languages_per_situation=None)
    assert len(out["train"]) == 6 * 3 + 1


def test_easy_questions_the_base_passed_can_be_dropped(tmp_path):
    """D-315: --drop-easy-passed keeps hard ones and easy ones the base failed"""
    d = tmp_path / "st"
    for n, (tier, failed) in enumerate((("easy", False), ("easy", True), ("hard", False))):
        _write(d, "statute", f"e{n}", replace(_law(_packet(with_judgment=False), KEEP[n]),
                                              question=f"My neighbour built on my land, case {n}. Can I object?"),
               _answer(False))
    rows = [json.loads(x) for x in open(d / "sft.jsonl")]
    rows[1]["base_failed"] = True
    (d / "sft.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (d / "difficulty.jsonl").write_text("\n".join(json.dumps(dict(qid=f"e{n}", tier=t)) for n, t in
                                                  enumerate(("easy", "easy", "hard"))) + "\n")
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, template_cap=None, drop_easy_passed=True)
    assert {e["qid"] for e in out["train"]} == {"e1", "e2"}
    assert out["report"]["statute"]["counts"]["easy_base_passed_dropped"] == 1


def test_medium_questions_the_base_passed_can_be_dropped_but_no_law_is_left_bare(tmp_path):
    """D-319: --drop-medium-passed drops medium questions the base answered clean on every try; a law left with no other
    example keeps one; hard and base-failed questions stay"""
    d = tmp_path / "st"
    plan = [("m0", KEEP[0], "medium", False), ("m1", KEEP[0], "medium", True), ("m2", KEEP[1], "medium", False),
            ("m3", KEEP[1], "medium", False), ("h0", KEEP[2], "hard", False)]
    for qid, law, _, _ in plan:
        _write(d, "statute", qid, replace(_law(_packet(with_judgment=False), law),
                                          question=f"My neighbour built on my land, case {qid}. Can I object?"),
               _answer(False))
    rows = [json.loads(x) for x in open(d / "sft.jsonl")]
    for r, (_, _, _, failed) in zip(rows, plan):
        r["base_failed"] = failed
    (d / "sft.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    (d / "difficulty.jsonl").write_text("\n".join(json.dumps(dict(qid=q, tier=t)) for q, _, t, _ in plan) + "\n")
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, template_cap=None, drop_medium_passed=True)
    kept = {e["qid"] for e in out["train"]}
    assert {"m1", "h0"} <= kept and "m0" not in kept and len(kept & {"m2", "m3"}) == 1
    c = out["report"]["statute"]["counts"]
    assert c["medium_base_passed_dropped"] == 2 and c["medium_base_passed_anchors"] == 1
    out = assemble({"statute": [d]}, FakeReader(), frozenset(), quota=False, template_cap=None)
    assert len(out["train"]) == 5


def test_stored_training_prompts_are_checked_at_the_training_level(tmp_path):
    """D-309: the training prompts carry no audience section; the compiler's default (citizen, D-308) would mark every
    stored example changed and send it for regeneration"""
    p = replace(_law(_packet(with_judgment=False), KEEP[0]), question="My neighbour built on my land. Can I object?")
    _write(tmp_path / "st", "statute", "q1", p, _answer(False))
    out = assemble({"statute": [tmp_path / "st"]}, FakeReader(), frozenset())
    assert out["report"]["statute"]["counts"].get("prompt_changed", 0) == 0 and len(out["train"]) == 1
