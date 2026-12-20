"""The hearing set's cleaning (tools/finetune/court/prep_hearings.py, FINETUNE-HEARINGS-PLAN §3)."""
import json

import pytest

from tools.finetune.court import prep_hearings as P


def row(vid, idx, target, lang="en", role="judge", context="Hearing so far:\n[Counsel]: My Lord, uh, the the appeal is time barred.\n\nContinue as the Bench."):
    return {"messages": [{"role": "system", "content": "You are a judge."}, {"role": "user", "content": context},
                         {"role": "assistant", "content": target}],
            "meta": {"video_id": vid, "turn_index": idx, "role": role, "lang": lang}}


def test_fillers_and_doubled_words_are_removed_and_logged():
    text, changes = P.clean_text("So uh the the full bench, um, is is all the judges")
    assert text == "So the full bench, is all the judges"
    assert changes == ["filler", "repeat"]


def test_words_that_merely_contain_a_filler_are_kept():
    assert P.clean_text("Umar's humble umbrella")[0] == "Umar's humble umbrella"


def test_forms_of_address_are_kept_and_only_the_real_name_is_replaced():
    text, names = P.withhold_names("Mr. Hamid Khan, Justice Mansoor said; Khawaja sahib; Mst. Waziran", key="h1")
    for real in ("Hamid", "Mansoor", "Khawaja", "Waziran"):
        assert real not in text
    assert text.startswith("Mr. ") and "Justice " in text and " sahib" in text and "Mst. " in text
    assert len(names) == 4
    mst = text.split("Mst. ")[1]
    assert mst in P.FEMALE                                   # a female form of address gets a female name


def test_the_same_person_keeps_one_pseudonym_within_a_hearing_and_court_words_stay():
    a, _ = P.withhold_names("Khawaja sahib, please. My Lord, learned counsel says", key="h1")
    b, _ = P.withhold_names("I agree with Khawaja sahib", key="h1")
    assert a.split(" sahib")[0] == b.split("with ")[1].split(" sahib")[0]
    assert "My Lord" in a and "learned counsel" in a


def test_other_capitalised_words_are_only_listed_never_replaced():
    ex, log = P.prep_example(row("v1", 1, "Counsel, in light of Asad Ali the bench is all available judges of the Court."), "en")
    assert "Asad" in ex["messages"][-1]["content"]          # an authority's name: the packet step handles it
    assert "Asad" in log["name_candidates"] and "Court" not in log["name_candidates"]


def test_cut_off_and_short_targets_are_dropped_with_a_reason():
    assert P.prep_example(row("v1", 1, "Sir, because the contempt proceedings are..."), "en")[1]["dropped"] == "cut_off"
    assert P.prep_example(row("v1", 2, "Yes, go on."), "en")[1]["dropped"] == "too_short"


def test_english_targets_only_by_default_but_urdu_context_stays():
    assert P.prep_example(row("v1", 1, "یہ بات درست نہیں ہے آپ آگے پڑھیں جناب", lang="ur"), "en")[1]["dropped"] == "target_language"
    ex, _ = P.prep_example(row("v1", 1, "Counsel, which provision gives the Commission that power today?",
                               context="[Bench]: یہ بات درست نہیں ہے\n\nContinue as the Bench."), "en")
    assert "یہ بات" in ex["messages"][1]["content"]
    assert P.prep_example(row("v1", 1, "یہ بات درست نہیں ہے آپ آگے پڑھیں جناب", lang="ur"), "all")[0] is not None


def test_system_prompt_is_never_changed():
    ex, _ = P.prep_example(row("v1", 1, "Counsel, which provision gives the Commission that power today?"), "en")
    assert ex["messages"][0]["content"] == "You are a judge."


def test_splits_keep_whole_hearings_apart(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir()
    train = [row(f"h{h}", i, f"Counsel, point number {i} of hearing {h} needs a provision.") for h in range(5) for i in range(h + 2)]
    test = [row("held", i, f"Counsel, held-out point number {i} needs a provision now.") for i in range(3)]
    (raw / "train.jsonl").write_text("".join(json.dumps(r) + "\n" for r in train), encoding="utf-8")
    (raw / "eval.jsonl").write_text("".join(json.dumps(r) + "\n" for r in test), encoding="utf-8")
    stats = P.run(raw, tmp_path / "out")
    seen = {}
    for split in ("train", "dev", "test"):
        for line in (tmp_path / "out" / f"{split}.jsonl").read_text(encoding="utf-8").splitlines():
            vid = json.loads(line)["meta"]["video_id"]
            assert seen.setdefault(vid, split) == split
    assert stats["test_hearings"] == ["held"] and len(stats["dev_hearings"]) == 2
    assert stats["kept"]["test"]["total"] == 3
    assert sum(s["total"] for s in stats["kept"].values()) == len(train) + len(test)


def test_a_held_out_hearing_in_train_is_refused(tmp_path):
    raw = tmp_path / "raw"; raw.mkdir()
    r = row("same", 1, "Counsel, which provision gives the Commission that power today?")
    (raw / "train.jsonl").write_text(json.dumps(r) + "\n", encoding="utf-8")
    (raw / "eval.jsonl").write_text(json.dumps(r) + "\n", encoding="utf-8")
    try:
        P.run(raw, tmp_path / "out")
    except SystemExit as e:
        assert "held-out" in str(e)
    else:
        raise AssertionError("not refused")


def test_lower_case_and_urdu_names_before_sahib_are_withheld_but_court_words_stay():
    text, names = P.withhold_names("let me come to azmat sahib's note; the judge sahib asked", key="h1")
    assert "azmat" not in text and "judge sahib" in text and names == ["azmat"]
    text, names = P.withhold_names("خواجہ صاحب یہ بات سن لیجیے، جج صاحب نے کہا", key="h1")
    assert "خواجہ" not in text and "جج صاحب" in text and names == ["خواجہ"]


# --- the conversion and the punctuation pass (convert_hearings.py, punctuate.py) ---
from tools.finetune.court import convert_hearings as C
from tools.finetune.court import punctuate as PU


def test_authorities_become_markers_listed_from_the_hearing_itself():
    found = C.authorities_in(["in light of Asad Ali the bench", "see Article 209 and PLD 2016 SC 1"])
    assert set(found) == {"Asad Ali", "Article 209", "PLD 2016 SC 1"}
    assert found["Asad Ali"] == "ASAD-ALI" and found["PLD 2016 SC 1"] == "PLD-2016-SC-1"
    assert C.mark("so in light of Asad Ali and article 209", found) == "so in light of [ASAD-ALI] and [ARTICLE-209]"


def test_a_target_still_naming_an_authority_is_dropped_never_guessed():
    row = {"meta": {"video_id": "v", "turn_index": 1, "role": "counsel", "lang": "en"},
           "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "Hearing so far:\n[Bench]: go on\n\nContinue as the Counsel."},
                        {"role": "assistant", "content": "My Lord, the judgment of this Court versus the State settles it"}]}
    ex, why = C.convert([row])
    assert ex == [] and why["authority_unmarked"] == 1


def test_a_bench_turn_is_trained_in_the_courtrooms_own_prompt_and_reply_shape():
    row = {"meta": {"video_id": "v1", "turn_index": 3, "role": "judge", "lang": "en"},
           "messages": [{"role": "system", "content": "old"},
                        {"role": "user", "content": "Hearing so far:\n[Counsel]: My Lord, Article 209 governs removal.\n\nContinue as the Bench."},
                        {"role": "assistant", "content": "Which part of Article 209 gives the Council that power?"}]}
    (ex,), _ = C.convert([row])
    system, user, answer = (m["content"] for m in ex["messages"])
    assert system.startswith(open("simulation/service/prompts/judge_v1.txt", encoding="utf-8").read().strip()[:80])
    assert "It must validate against this JSON Schema" in system
    payload = json.loads(user)
    assert payload["mandatory_action"].startswith(C.JUDGE_ACTION + " End with one focused question. Use case_memory:")
    assert payload["allowed_authorities"][0]["id"] == "ARTICLE-209" and payload["transcript"][0]["speaker"] == "student"
    assert "[ARTICLE-209]" in payload["latest_student_submission"]
    assert json.loads(answer) == {"speaker": "judge", "text": "Which part of [ARTICLE-209] gives the Council that power?"}


def test_priority_order_spreads_every_bucket_and_puts_the_best_first():
    ex = [{"task": t, "qid": f"{t}{i}", "meta": {"score": s}} for t, n in (("court_judge_en", 4), ("court_counsel_ur", 2))
          for i, s in zip(range(n), (1, 3, 2, 0))]
    order = C.by_priority(ex)
    assert order[0]["task"] == "court_judge_en" and order[0]["meta"]["score"] == 3
    assert [e["task"] for e in order] == ["court_judge_en"] * 4 + ["court_counsel_ur"] * 2     # bench first


def test_urdu_everyday_words_are_not_garble_but_fragments_are():
    assert not C.garbled("یہ بات درست نہیں ہے آپ آگے پڑھیں جناب اس کو دیکھیں", "ur")
    assert C.garbled("ڈ ف ک ر ت پ س ل م ن", "ur")


def test_punctuation_is_accepted_only_when_every_word_is_kept_in_order():
    assert PU.same_words("court no it is a domestic body", "Court, no. It is a domestic body.")
    assert not PU.same_words("court no it is a domestic body", "The court says no, it is a domestic body.")
    assert not PU.same_words("see [ARTICLE-209] now", "See [ARTICLE-204] now.")
    assert not PU.same_words("see [ARTICLE-209] now", "See [article-209] now.")      # a marker keeps its capitals
    assert PU.same_words("see [ARTICLE-209] now", "See [ARTICLE-209] now.")
    assert not PU.same_words("anything", "")
    # Urdu marks are punctuation, not part of the word they follow (the Arabic block holds both)
    assert PU.same_words("یہ کیس تھا نا وہ رپورٹڈ ہے", "یہ کیس تھا نا؟ وہ رپورٹڈ ہے۔")
    assert PU.same_words("میں نہیں کر رہا ہوں آپ", "میں نہیں کر رہا ہوں، آپ")
    assert not PU.same_words("یہ کیس تھا نا", "یہ کیس تھا ناں؟")                     # a changed word still fails
    assert not PU.same_words("یہ کیس تھا", "یہ کی۔س تھا")                            # a mark inside a word splits it
    # an Urdu mark after English or a number is the wrong script's punctuation
    # an Urdu mark after English or a number becomes the English mark; the Urdu after Urdu stays
    assert PU.accepted("what about 210? see", "What about 210؟ See.") == "What about 210? See."
    assert PU.accepted("vast powers why", "Vast powers، why?") == "Vast powers, why?"
    assert PU.accepted("has to be interpreted یہ ایسا نہیں", "Has to be interpreted۔ یہ ایسا نہیں۔") == \
        "Has to be interpreted. یہ ایسا نہیں۔"
    assert PU.accepted("see [ARTICLE-210] now", "See [ARTICLE-210]۔ Now") == "See [ARTICLE-210]. Now"
    assert PU.accepted("ok", None) is None and PU.accepted("court no", "The court no") is None


def test_ids_are_in_the_live_packets_style_never_a_generic_marker():
    assert C.slug("the second Benazir Bhutto case", set()) == "SECOND-BENAZIR-BHUTTO-CASE"
    assert C.slug("آرٹیکل 17", set()) == "AUTH-1" and C.slug("آرٹیکل 18", {"AUTH-1"}) == "AUTH-2"
    assert C.slug("Article 209", {"ARTICLE-209"}) == "ARTICLE-209-2"


def test_every_bench_target_passes_the_live_courtrooms_own_validator():
    row = {"meta": {"video_id": "v2", "turn_index": 1, "role": "judge", "lang": "en"},
           "messages": [{"role": "system", "content": "old"},
                        {"role": "user", "content": "Hearing so far:\n[Counsel]: My Lord, see section 302.\n\nContinue as the Bench."},
                        {"role": "assistant", "content": "Mr. Raza, how does section 302 help you here?"}]}
    (ex,), why = C.convert([row])
    text = json.loads(ex["messages"][2]["content"])["text"]
    assert text == "Mr. Raza, how does [SECTION-302] help you here?"
    assert "Address counsel directly." in json.loads(ex["messages"][1]["content"])["mandatory_action"]


# D-401 audit: words that name no authority must never become markers (the live validator refuses a marker that is
# not in the case packet, so a learnt [YOUR-CASE] would fail a real hearing's turn)
@pytest.mark.parametrize("text", [
    "In your case the bench is not satisfied", "This judgment and Your case", "No reference was made",
    "the Supreme Court judgment says so", "in order and then", "Section and the rest",
    "in light of Your Lordship's view", "میں نے ایک دفعہ کہا تھا", "آرٹیکل یہاں دیکھیں", "دفعہ پھر پوچھا"])
def test_words_that_name_no_authority_stay_words(text):
    assert C.authorities_in([text]) == {}
    assert not C.residual(text, {})


def test_a_case_name_loses_its_leading_conjunction():
    assert C.authorities_in(["But H.M. Sayah's case is clear"]) == {"H.M. Sayah's case": "H-M-SAYAH-CASE"}


def test_spelled_and_urdu_numbers_are_whole_authorities():
    assert list(C.authorities_in(["Article one hundred and eighty four"]).values()) == \
        ["ARTICLE-ONE-HUNDRED-AND-EIGHTY-FOUR"]
    found = C.authorities_in(["آرٹیکل سکسٹی ٹو اے کے تحت"])
    assert list(found) == ["آرٹیکل سکسٹی ٹو اے"] and C.mark("آرٹیکل سکسٹی ٹو اے کے تحت", found) == "[AUTH-1] کے تحت"


def test_a_bare_reporter_left_in_a_target_drops_it():
    t = "Rav Nivas Dhadwana versus Muhammad Akram. PLD said so"
    assert C.residual(t, C.authorities_in([t]))


# --- D-401 simulation fit: case memory, judgment turns, asides, assembly ---
def test_a_bench_turn_carries_the_live_case_memory_and_its_clauses():
    turns = [("Counsel", "The FIR was delayed by a day."), ("Bench", "Where is the delay explained?"),
             ("Counsel", "It is explained in the complaint, my Lord.")]
    ex = C.judge_example("hearing_x", turns, "Read the complaint to us. Which line explains it?", {})
    payload = json.loads(ex["messages"][1]["content"])
    memory = payload["case_memory"]
    assert memory["issues"] == [{"id": "hearing_points", "status": "open"}]
    assert [q["text"] for q in memory["open_bench_questions"]] == ["Where is the delay explained?"]
    assert memory["arguments"] == [] and memory["concessions"] == []          # never invented
    assert "Use case_memory:" in payload["mandatory_action"]
    assert "Do not repeat a question listed in open_bench_questions" in payload["mandatory_action"]


def test_the_closing_question_clause_only_where_the_real_turn_asks_one():
    turns = [("Counsel", "The FIR was delayed by a day."), ("Bench", "Where is the delay explained?")]
    ex = C.judge_example("hearing_x", turns, "The delay is explained in the complaint itself.", {})
    action = json.loads(ex["messages"][1]["content"])["mandatory_action"]
    assert "Use case_memory:" in action and "Do not repeat a question" not in action


from tools.finetune.court import assemble_court as A  # noqa: E402
from tools.finetune.court import judgment_turns as J  # noqa: E402


def test_statute_references_become_the_courtrooms_ids():
    text = "convicted under section 302(b) PPC and section 342 Cr.P.C."
    refs = [dict(start=text.index("302(b) PPC"), end=text.index("302(b) PPC") + 10, label="302", resolved=True, inst="p"),
            dict(start=text.index("342 Cr.P.C"), end=text.index("342 Cr.P.C") + 10, label="342", resolved=True, inst="c")]
    marked, found = J.mark_statutes(text, refs, {"p": "PPC", "c": "CRPC"})
    assert marked == "convicted under section [PPC-302] and section [CRPC-342]." and set(found) == {"PPC-302", "CRPC-342"}
    assert J.mark_statutes(text, [dict(refs[0], resolved=False)], {"p": "PPC"}) is None     # never guessed
    assert J.mark_statutes(text, [dict(refs[0], inst="other")], {"p": "PPC"}) is None      # a law with no courtroom id


def test_a_reply_is_the_courts_voice_not_a_partys():
    assert J.PARTY_VOICE.search("On the other hand, learned Addl. P.G. opposed the appeal on the grounds that")
    assert J.PARTY_VOICE.search("Learned counsel for the appellant argued that the FIR was delayed")
    assert not J.PARTY_VOICE.search("The contention that the FIR was delayed is misconceived; PW-1 explained it.")


def test_every_fact_in_a_reply_must_be_in_the_record():
    record = "PW-1 deposed that the occurrence took place on 28.6.2007 at 1300 hours."
    assert J.fact_tokens("PW-1 was clear about 1300 hours") <= J.fact_tokens(record)
    assert not J.fact_tokens("PW-2 contradicted him") <= J.fact_tokens(record)


def test_arguments_are_found_in_the_ways_judgments_write_them():
    for t in ("Learned counsel for appellant contended that the FIR was delayed.",
              "It is contended by learned counsel for the appellants that the recovery was planted.",
              "Mr. Ali, Advocate for the appellant, argued that"):
        assert J.ARG.search(t), t
    assert J.TAKES_UP.search("As regards the plea of the appellant that the recovery was planted, the record shows")


def _bench(qid, text, ids=()):
    payload = {"allowed_authorities": [{"id": i} for i in ids]}
    return {"qid": qid, "task": "court_judge_en", "messages": [{"role": "system", "content": "s"},
            {"role": "user", "content": json.dumps(payload)}, {"role": "assistant", "content": json.dumps({"speaker": "judge", "text": text})}]}


def test_the_assembly_checks_each_reply_as_the_live_courtroom_does():
    assert A.bench_ok(_bench("a", "Read [PPC-302] again.", ["PPC-302"]))
    assert not A.bench_ok(_bench("a", "Read [PPC-304] again.", ["PPC-302"]))         # not on the case file
    assert not A.bench_ok(_bench("a", "Read section 302 again."))                     # a bare citation


def test_judgment_turns_are_spread_through_the_bench_turns():
    out = A.interleave(list("abcdefgh"), [1, 2])
    assert out == ["a", "b", "c", "d", 1, "e", "f", "g", "h", 2]


def test_asides_are_left_out(tmp_path):
    h, j, o = tmp_path / "h", tmp_path / "j", tmp_path / "o"
    h.mkdir(); j.mkdir()
    keep, aside = _bench("v#1", "Which witness says so?"), _bench("v#2", "On a lighter note, the weather is fine.")
    (h / "train.jsonl").write_text(json.dumps(keep) + "\n" + json.dumps(aside) + "\n", encoding="utf-8")
    (h / "labels.json").write_text(json.dumps({A.label_key(keep): "ENGAGES", A.label_key(aside): "ASIDE"}), encoding="utf-8")
    stats = A.assemble(h, j, o)
    assert stats["train"] == 1 and stats["train_aside_dropped"] == 1
