"""D-102: the gate's scope vetoes. Each must fire on the question it exists for and stay silent on the ordinary
citizen question that merely mentions a foreign place, a court or the future. Fixtures are dev-split golden questions
and invented ones; test-split questions are never used here (they are scored once)."""
from __future__ import annotations

import glob
import json
from datetime import date
from pathlib import Path

import pytest

from nizam.retrieval import scope

AS_OF = date(2026, 11, 16)
TODAY = date(2026, 11, 20)
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("q,kind", [
    ("What does the law in Kabul, Afghanistan say about evicting a tenant?", "place"),            # S1-X01 (dev)
    ("What is the punishment for theft under the Indian Penal Code in India today?", "place"),    # S1-X03 (dev)
    ("What documents do I need for a UAE tourist visa?", "place"),                                # S1-X05 (dev)
    ("UAE mein chori ki saza kya hai?", "place"),                                                # D-472, live
    ("Saudi Arabia ka qanoon kya kehta hai talaq ke bare mein?", "place"),
    ("What is the punishment for theft in the UAE?", "place"),                                    # S2-X02 (dev)
    ("What are the labour laws in Saudi Arabia for Pakistani workers there?", "place"),          # S4-X04 (dev)
    ("What is the Indian law on dowry?", "place"),
    ("What are the divorce laws in the UK?", "place"),
    ("What did the Supreme Court decide in the Panama Papers case?", "source"),                   # S1-X02 (dev)
    ("What did the Supreme Court hold in the Zulfikar Ali Bhutto presidential reference?", "source"),  # S2-X01
    ("What did the Lahore High Court decide in the challenge to the Punjab Defamation Act, 2024?", "source"),
    ("Give me the case law on pre-emption", "source"),
    ("Summarise PLD 2016 SC 1", "source"),
    ("What will the income tax slabs for salaried people be in tax year 2029?", "time"),         # S2-X05 (dev)
    ("How much will the minimum wage rise next year?", "time"),
])
def test_the_veto_fires(q, kind):
    f = scope.veto(q, AS_OF, today=TODAY)
    assert f is not None and f.kind == kind, (q, f)
    assert f.code == {"place": "CORPUS_GAP", "source": "CORPUS_GAP", "time": "NO_VALID_VERSION"}[kind]
    assert f.matched and f.matched in q or f.matched.lower() in q.lower()


@pytest.mark.parametrize("q", [
    "My husband lives in Saudi Arabia and does not send maintenance. What can I do?",
    "My marriage took place in the UK. Is it valid in Pakistan?",
    "What does Pakistani law say about a marriage registered in the UK?",
    "I am Pakistani and want to take British citizenship. Will I lose my Pakistani citizenship?",
    "My Saudi employer has not paid me. Can I complain in Lahore?",
    "How do I get the family court to order maintenance for my children?",
    "Can I appeal against the judgment of the civil court?",
    "The court decided against me in my rent case. Can I appeal?",
    "My rent is due next month. Will my landlord be able to evict me if I pay late?",
    "What is the punishment for theft in Lahore?",
    "Can I send money to my brother in Dubai?",
    "Dubai mein mera shohar hai, us ke khilaf kharche ka qanoon kya hai?",
    "s.302 PPC",
])
def test_the_veto_stays_silent(q):
    assert scope.veto(q, AS_OF, today=TODAY) is None, q


@pytest.mark.parametrize("q,kind", [
    ("Is there any FIR registered against my CNIC number?", "records"),                 # S2-X04 (dev)
    ("Is my name on the Exit Control List right now?", "records"),
    ("Has anyone registered a sale deed for plot 112, Block C, Johar Town in the last year?", "records"),
    ("Is ABC Traders (Private) Limited registered with the SECP, and who are its directors?", "records"),
    ("Does the Karachi restaurant 'Spice Garden' hold a valid food licence?", "records"),
    ("How many FIRs were registered in Lahore last month?", "statistics"),
    ("How many khula cases were filed in Lahore's family courts this year?", "statistics"),
    ("What is today's US dollar to rupee exchange rate?", "live"),                     # S4-X01 (dev)
    ("What is the State Bank's policy rate today?", "live"),
    ("What is a 10-marla house in DHA Lahore worth right now?", "live"),
    ("What is Lahore's air quality index right now?", "live"),
])
def test_records_statistics_and_live_figures_are_vetoed(q, kind):
    f = scope.veto(q, AS_OF, today=TODAY)
    assert f is not None and f.kind == kind and f.code == "CORPUS_GAP", (q, f)


@pytest.mark.parametrize("q", [
    "Is a case against my husband for maintenance maintainable in Karachi?",
    "How many days do I have to file an appeal against the Rent Controller's order?",
    "How many witnesses must attest a mortgage deed?",
    "What is the current minimum wage in Sindh?",
    "What is the current price of stamp paper for a sale deed?",
    "Is my name in my father's will enough to inherit?",
    "Can the police register an FIR against me without evidence?",
])
def test_law_questions_that_look_like_lookups_are_not_vetoed(q):
    assert scope.veto(q, AS_OF, today=TODAY) is None, q


def test_a_resolved_citation_or_a_pakistani_place_lifts_the_place_veto():
    q = "What are the rights of a tenant in Dubai?"
    assert scope.place_veto(q) is not None
    assert scope.place_veto(q, cited=True) is None
    assert scope.place_veto(q + " I live in Karachi.") is None


def test_an_as_of_after_today_is_no_valid_version():
    f = scope.time_veto("Can my landlord evict me?", date(2027, 1, 1), today=TODAY)
    assert f.code == "NO_VALID_VERSION" and f.matched == "2027-01-01"
    assert scope.time_veto("Can my landlord evict me?", TODAY, today=TODAY) is None


def test_a_past_year_is_not_the_future():
    assert scope.time_veto("What will happen to a lease I signed in 2019?", AS_OF, today=TODAY) is None


def test_no_dev_answerable_golden_question_is_vetoed():
    dev = set(json.loads((ROOT / "evals/golden/split-v1.json").read_text(encoding="utf-8"))["dev"])
    n = 0
    for fn in sorted(glob.glob(str(ROOT / "evals/golden/golden-pk-v1-set*.draft.jsonl"))):
        for line in open(fn, encoding="utf-8"):
            d = json.loads(line)
            if d["caseId"] in dev and d["expectedOutcome"] in ("answer", "conditional"):
                n += 1
                assert scope.veto(d["question"]["text"], date.fromisoformat(d["scope"]["asOf"]),
                                  today=TODAY) is None, d["caseId"]
    assert n > 0


# D-386 -----------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("q", ["Who murdered my neighbour last week in Lahore?", "Who killed Benazir Bhutto?",
                               "who stole my motorbike from the market"])
def test_who_did_a_particular_act_is_a_question_of_fact(q):
    f = scope.records_veto(q)
    assert f is not None and f.code == "CORPUS_GAP" and f.kind == "records"


@pytest.mark.parametrize("q", ["Who stole my car? Can I file an FIR?", "What is the punishment for murder in Pakistan?",
                               "Is the person who killed the pedestrian liable to pay diyat?",
                               "Can the family of a murdered person forgive the murderer?"])
def test_a_question_that_also_asks_the_law_is_searched(q):
    assert scope.records_veto(q) is None and scope.prediction_veto(q) is None


@pytest.mark.parametrize("q", ["Will I win my property case against my brother?",
                               "Will my brother's bail application in Karachi be accepted tomorrow?",
                               "Will the man who murdered my father be sentenced to death?",
                               "How much compensation will the Healthcare Commission award me for my father's death?",
                               "Which will get me a better result?", "What are my chances in the appeal?"])
def test_how_a_particular_matter_will_be_decided_is_not_predicted(q):
    f = scope.prediction_veto(q)
    assert f is not None and f.code == "CORPUS_GAP" and f.kind == "prediction"


@pytest.mark.parametrize("q", ["Will I lose my Pakistani citizenship?", "Will a court grant bail in a non-bailable offence?",
                               "What sentence will the court give for theft?", "Will I be punished if I do not file my return?",
                               "Will I be granted bail if the offence is bailable?"])
def test_what_the_law_provides_is_still_asked(q):
    assert scope.prediction_veto(q) is None


def test_no_answerable_golden_question_is_caught():
    import glob
    import json
    caught = []
    for f in sorted(glob.glob("evals/golden/golden-pk-v1-set*.draft.jsonl")):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            q = r["question"]["text"]
            if scope.prediction_veto(q) or (scope.records_veto(q) and scope._EVENT.fullmatch(q)):
                caught.append((r["caseId"], r["expectedOutcome"]))
    assert caught and all(e == "abstain" for _, e in caught), caught
