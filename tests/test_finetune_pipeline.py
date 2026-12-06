"""The writer's training-data pipeline (D-207): questions never touch the golden sets; candidates are sampled through the
production adapter path; selection keeps only replies that pass the production checks, best first, and pairs each with
a failure for the preference round."""
from __future__ import annotations

import io
import json

from nizam.generation.packet import to_record
from nizam.generation.providers.fake import ScriptedProvider
from tools.finetune.build_prompts import no_supreme_court_text
from tools.finetune.build_questions import near_gold, question
from tools.finetune.generate_candidates import run
from tools.finetune.select_examples import select

from test_generation_g0 import _packet
from test_generation_g1_render import FakeReader
from test_generation_g2_t4 import _d


def test_a_seed_inside_beside_or_above_a_gold_unit_is_excluded():
    gold = {"fed.act.y1860.s_302"}
    assert near_gold("fed.act.y1860.s_302", gold)
    assert near_gold("fed.act.y1860.s_302.ss_1", gold)                  # inside it
    assert near_gold("fed.act.y1860", gold)                              # contains it
    assert not near_gold("fed.act.y1860.s_303", gold)


def test_questions_take_the_three_forms_people_use():
    q, form = question("Punishment for qatl-i-amd", "302", "Pakistan Penal Code", "pid-a")
    assert form in ("punishment", "lookup")
    if form == "punishment":
        assert q == "What is the punishment for qatl-i-amd?"
    forms = {question("Grounds for eviction", "15", "Punjab Rented Premises Act", f"p{i}")[1] for i in range(40)}
    assert forms >= {"citizen", "professional", "lookup"}


def test_questions_read_as_a_person_asks():
    from tools.finetune.build_questions import askable, tidy_title
    assert tidy_title("The The Land Revenue Act, 1967") == "Land Revenue Act, 1967"
    assert tidy_title("NADIRSHAW EDULJI DINSHAW UNIVERSITY ORDINANCE, 1977") == "Nadirshaw Edulji Dinshaw University " \
        "Ordinance, 1977"
    assert tidy_title("PAK-AUSTRIA FACHHOCHSCHULE ACT, 2020.") == "Pak-Austria Fachhochschule Act, 2020"
    assert tidy_title("CIVIL SERVANTS (AMENDMENT) ACT, PART II") == "Civil Servants (Amendment) Act, Part II"
    for bad in ("driver (BPS-04)", "All the Under Secretaries/Section Officers in S&GAD, Quetta", "Power to make "
                "regulations", "If claim established, possession not to be given", "Ordinance to override other laws",
                "General power to make rules", "Vacancy etc, not to invalidate Acts or proceedings",
                "Directorate General 432[...] Internal Audit"):
        assert not askable(bad), bad
    assert askable("Grounds for eviction") and askable("Punishment for qatl-i-amd")


def test_every_drafting_pattern_gets_its_quota_and_some_questions_are_left_open():
    from tools.finetune.build_questions import patterns_in, pick, question
    assert patterns_in("Provided that the period shall not be less than seven years, subject to section 5") == \
        {"proviso", "not_less_than", "subject_to"}
    assert patterns_in("within thirty days of the order") == {"within_period"}
    plain = [dict(pid=f"p{i}", patterns=set(), shared=False) for i in range(100)]
    rare = [dict(pid=f"r{i}", patterns={"deemed"}, shared=True) for i in range(10)]
    got = pick(plain + rare, 50)                      # the rare pattern sits after 100 plain sections
    assert len(got) == 50 and sum("deemed" in x["patterns"] for x in got) == 4     # 7% of 50
    assert sum(x["open"] for x in got) == 4 and all(x["shared"] for x in got if x["open"])
    assert question("Grounds for eviction", "15", "Rented Premises Act", "p1", open_=True) == \
        ("What does the law say about grounds for eviction?", "open")


def test_candidates_are_sampled_k_times_and_resume_by_question():
    p = dict(qid="tq-1", packet=to_record(_packet()))
    sink = io.StringIO()
    n = run([p], ScriptedProvider(json.dumps(_d()), "not json", json.dumps(_d())), k=3, temperature=0.7, sink=sink,
            done=set())
    rows = [json.loads(x) for x in sink.getvalue().splitlines()]
    assert n == 3 and [r["k"] for r in rows] == [0, 1, 2] and rows[1]["text"] == "not json"
    assert run([p], ScriptedProvider(), k=3, temperature=0.7, sink=io.StringIO(), done={"tq-1"}) == 0


def test_selection_keeps_the_best_verified_reply_and_pairs_it_with_a_failure():
    packet = _packet()
    prompts = {"tq-1": dict(qid="tq-1", messages=[{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                            packet=to_record(packet))}
    good = json.dumps(_d())
    forged = json.loads(good)
    forged["blocks"][0]["claims"][0]["support"][0]["handle"] = "E9"
    cands = [dict(qid="tq-1", k=0, text="not json", finish="stop"),
             dict(qid="tq-1", k=1, text=good, finish="stop"),
             dict(qid="tq-1", k=2, text=json.dumps(forged), finish="stop")]
    sft, dpo, report = select(prompts, cands, FakeReader())
    assert len(sft) == 1 and sft[0]["messages"][-1] == {"role": "assistant", "content": good}
    assert len(dpo) == 1 and dpo[0]["chosen"] == good and dpo[0]["rejected_reason"].startswith("T0")
    assert report["candidates_graded"] == 3 and report["yield_rate"] == 1.0
    assert report["outcomes"]["VERIFIED"] == 1


def test_a_verified_answer_with_a_rejected_claim_is_not_fit_to_train_on():
    """D-211: a served answer may drop a rejected claim and still verify, but the training target is the raw reply"""
    from tools.finetune.grading import Grade
    assert Grade(True, "VERIFIED", cites_rule=True).clean
    assert not Grade(True, "VERIFIED", rejected=(("C2", "T1_NEGATION"),), cites_rule=True).clean
    assert not Grade(True, "VERIFIED", cites_rule=False).clean                # rests on no governing provision
    assert not Grade(False, "T0 SCHEMA_INVALID", cites_rule=True).clean


def test_an_answer_citing_a_minority_personal_law_must_say_whom_it_covers():
    """D-211, from smoke run 3: "the minimum age of marriage for a girl in Sindh is 18", from the Hindu marriage law"""
    from dataclasses import replace
    from types import SimpleNamespace as NS
    from tools.finetune.grading import Grade, scope_missing
    p = _packet()
    hindu = replace(p, items=(replace(p.items[0], label="Sindh Hindus Marriage Act, 2016, s. 4"),) + p.items[1:])
    claim = lambda text: NS(text=text, support=[NS(handle="E1")])                       # noqa: E731
    says = lambda text: NS(blocks=[NS(claims=[claim(text)])], missing_facts=[])         # noqa: E731
    assert scope_missing(hindu, says("The minimum age of marriage for a girl is 18 years.")) == ("hindu",)
    assert scope_missing(hindu, says("For a Hindu marriage in Sindh, both parties must be 18.")) == ()
    assert scope_missing(p, says("A public servant who takes gratification is punished.")) == ()
    assert not Grade(True, "VERIFIED", cites_rule=True, scope_missing=("hindu",)).clean


def test_an_open_question_prefers_the_reply_that_asks_the_deciding_fact():
    packet = _packet()
    prompts = {q: dict(qid=q, messages=[{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
                       packet=to_record(packet)) for q in ("tq-open", "tq-plain")}
    asks = _d()                                     # the fixture asks who received the payment
    assert asks["missing_facts"] and all(b["kind"] != "conditional_application" for b in asks["blocks"])
    plain = json.dumps(dict(asks, missing_facts=[]))
    asks = json.dumps(asks)
    cands = [dict(qid=q, k=k, text=t, finish="stop") for q in ("tq-open", "tq-plain") for k, t in enumerate((plain, asks))]
    sft, _, report = select(prompts, cands, FakeReader(), forms={"tq-open": "open", "tq-plain": "citizen"})
    chosen = {r["qid"]: r["messages"][-1]["content"] for r in sft}
    assert chosen["tq-open"] == asks and chosen["tq-plain"] == plain          # the plain one is shorter
    assert report["outcomes"]["VERIFIED"] == 4


def test_a_golden_gold_unit_is_never_trained_on_nor_kept_as_a_distractor():
    from tools.finetune.trim_examples import cites_gold, trim
    big, _, big_reply, rng = _padded()
    assert cites_gold(big, json.dumps(big_reply), frozenset({"p161"}))       # E5 is s.161 in the padded packet
    assert not cites_gold(big, json.dumps(big_reply), frozenset({"d0"}))
    for seed in range(20):                                                   # d0..d3 are gold here: never kept
        import random
        small, _, _ = trim(big, json.dumps(big_reply), "tq-1", random.Random(seed), 10 ** 6,
                           exclude=frozenset({"d0", "d1", "d2", "d3"}))
        assert not {"d0", "d1", "d2", "d3"} & {i.key for i in small.items}


def test_a_prompt_with_no_verified_candidate_gives_no_example():
    prompts = {"tq-2": dict(qid="tq-2", messages=[], packet=to_record(_packet()))}
    sft, dpo, report = select(prompts, [dict(qid="tq-2", k=0, text="not json", finish="stop")], FakeReader())
    assert sft == [] and dpo == [] and report["yield_rate"] == 0.0


def _padded():
    """the bribery packet with ten distractors around it, and the reply re-pointed at the cited items' new handles"""
    import random
    from dataclasses import replace
    from nizam.generation.packet import PacketItem
    from test_generation_g0 import _reply, quote_whole_items
    from tools.finetune.trim_examples import rewrite
    p = _packet()
    pad = [PacketItem(kind="provision", role="reference", key=f"d{i}", label=f"Some Act, 2001, s. {i}",
                      text=f"Distractor section {i} says nothing about bribery at all.", unit_id=f"ud{i}")
           for i in range(10)]
    big = replace(p, items=tuple(pad[:4]) + p.items + tuple(pad[4:]))
    reply = quote_whole_items(_reply())
    reply["missing_facts"] = [{"fact_id": "F1", "question": "Who received the payment?", "turns_on": ["E1", "E2"]}]
    return big, reply, rewrite(reply, {"E1": "E5", "E2": "E6", "E3": "E7"}), random.Random(0)


def test_trimming_keeps_every_cited_item_renumbers_and_rewrites_the_reply():
    from tools.finetune.trim_examples import cited_handles, trim
    big, reply, big_reply, rng = _padded()
    assert cited_handles(big_reply) == {"E5", "E6", "E7"}
    small, messages, text = trim(big, json.dumps(big_reply), "tq-1", rng, max_chars=10 ** 6)
    keys = [i.key for i in small.items]
    assert {"p161", "p171e", "para1"} <= set(keys)                       # every cited item, in packet order
    assert keys == [i.key for i in big.items if i.key in set(keys)]
    assert 3 <= len(keys) - 3 <= 5                                        # 30-50% of the ten distractors
    new = json.loads(text)
    back = {f"E{i}": k for i, k in enumerate(keys, 1)}
    assert [back[s["handle"]] for s in new["blocks"][0]["claims"][0]["support"]] == ["p161", "p171e"]
    assert [back[h] for h in new["missing_facts"][0]["turns_on"]] == ["p161", "p171e"]
    assert messages[0]["role"] == "system" and f"E{len(small.items)}" in messages[1]["content"]   # recompiled


def test_trimming_drops_distractors_to_fit_and_gives_no_example_when_the_cited_items_alone_do_not():
    from tools.finetune.trim_examples import trim
    big, _, big_reply, rng = _padded()
    full = trim(big, json.dumps(big_reply), "tq-1", rng, max_chars=10 ** 6)
    size = sum(len(m["content"]) for m in full[1]) + len(full[2])
    small = trim(big, json.dumps(big_reply), "tq-1", rng, max_chars=size - 1)
    assert small is None or len(small[0].items) < len(full[0].items)
    assert trim(big, json.dumps(big_reply), "tq-1", rng, max_chars=500) is None


def test_a_preference_pair_is_cut_to_one_packet_holding_both_replies_evidence():
    """D-235: the rejected reply's wrong evidence must survive the cut, both replies renumbered alike"""
    import random
    from tools.finetune.trim_examples import rewrite, trim_pair
    big, reply, big_reply, _ = _padded()
    wrong = rewrite(reply, {"E1": "E5", "E2": "E9", "E3": "E7"})          # cites distractor E9 (key d5)
    got = trim_pair(big, json.dumps(big_reply), json.dumps(wrong), "tq-1", random.Random(0), 10 ** 6)
    small, messages, c_text, r_text = got
    back = {f"E{i}": it.key for i, it in enumerate(small.items, 1)}
    assert {"p161", "p171e", "para1", "d5"} <= set(back.values())
    c, r = json.loads(c_text), json.loads(r_text)
    assert [back[s["handle"]] for s in c["blocks"][0]["claims"][0]["support"]] == ["p161", "p171e"]
    assert [back[s["handle"]] for s in r["blocks"][0]["claims"][0]["support"]] == ["p161", "d5"]
    # a rejected reply that is not JSON is kept verbatim; one citing a handle the packet lacks is too
    assert trim_pair(big, json.dumps(big_reply), "not json", "tq-1", random.Random(0), 10 ** 6)[3] == "not json"
    stray = json.dumps(rewrite(reply, {"E1": "E5", "E2": "E99", "E3": "E7"}))
    assert trim_pair(big, json.dumps(big_reply), stray, "tq-1", random.Random(0), 10 ** 6)[3] == stray


def test_the_law_cap_keeps_failed_and_hard_examples_first():
    from tools.finetune.trim_examples import cap_order
    rows = [dict(qid="e", base_failed=False), dict(qid="h", base_failed=False), dict(qid="f", base_failed=True),
            dict(qid="m", base_failed=False)]
    assert [r["qid"] for r in cap_order(rows, {"h": "hard", "m": "medium"})] == ["f", "h", "m", "e"]


def test_held_out_laws_are_a_fixed_tenth():
    from tools.finetune.trim_examples import held_out
    ids = [f"00000000-0000-0000-0000-{i:012d}" for i in range(2000)]
    share = sum(map(held_out, ids)) / len(ids)
    assert 0.07 < share < 0.13 and not held_out(None) and held_out(ids[0]) == held_out(ids[0])


def test_the_pilot_samples_every_form_and_never_a_held_out_law():
    from tools.finetune.trim_examples import held_out
    from tools.kaggle.pilot_export import sample
    laws = [f"00000000-0000-0000-0000-{i:012d}" for i in range(400)]
    prompts = [dict(qid=f"tq-{i:05d}") for i in range(400)]
    forms = {f"tq-{i:05d}": ("citizen" if i % 10 else "open") if i % 50 else "punishment" for i in range(400)}
    law_of = {f"tq-{i:05d}": laws[i] for i in range(400)}
    got = sample(prompts, forms, law_of, 30)
    assert len(got) == 30 and {forms[p["qid"]] for p in got} == {"citizen", "open", "punishment"}
    assert not any(held_out(law_of[p["qid"]]) for p in got)


def test_a_packet_with_supreme_court_text_is_refused_for_training():
    from dataclasses import replace
    p = _packet()
    sc = replace(p.items[2], facts=(("court", "SC"),))
    assert no_supreme_court_text(p)
    assert not no_supreme_court_text(replace(p, items=p.items[:2] + (sc,)))


def test_two_clean_replies_far_apart_in_the_laws_terms_make_a_language_pair(monkeypatch):
    """D-235: a preference for the statute book's words, where both replies pass every check"""
    import tools.finetune.select_examples as S
    from tools.finetune.grading import Grade
    kept = {"keeps": (4, 4), "swaps": (1, 4), "close": (3, 4)}
    monkeypatch.setattr(S, "grade", lambda packet, qid, text, *a, **k: Grade(
        True, "VERIFIED", cites_rule=True, rendered=2, terms_kept=kept[text][0], terms_seen=kept[text][1]))
    prompts = {q: dict(qid=q, messages=[], packet=to_record(_packet(with_judgment=False))) for q in ("tq-a", "tq-b")}
    cands = [dict(qid="tq-a", k=0, text="keeps"), dict(qid="tq-a", k=1, text="swaps"),
             dict(qid="tq-b", k=0, text="keeps"), dict(qid="tq-b", k=1, text="close")]
    sft, dpo, _ = S.select(prompts, cands, FakeReader())
    assert {r["qid"]: r["messages"][-1]["content"] for r in sft} == {"tq-a": "keeps", "tq-b": "keeps"}
    assert [(p["qid"], p["chosen"], p["rejected"], p["kind"]) for p in dpo] == [("tq-a", "keeps", "swaps", "language")]


def test_the_policy_ab_compares_findings_without_the_counts_policy_6_changed():
    """D-235: /6 turned FINDINGS' omitted units into counts; every other finding must still match word for word"""
    from tools.kaggle.policy_ab_export import _findings
    old = 'x\nFINDINGS: {"omitted": [{"provision": "5d63"}], "continued_definitions": [], "conflicts": 2, "assembly_ms": 5}\ny'
    new = 'x\nFINDINGS: {"omitted": {"governing: budget": 1}, "continued_definitions": 0, "conflicts": 2}\ny'
    assert _findings(old) == _findings(new) == {"conflicts": 2}
    assert _findings(new.replace('"conflicts": 2', '"conflicts": 3')) != _findings(old)
