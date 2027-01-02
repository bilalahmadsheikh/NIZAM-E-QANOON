"""D-458 (owner, 2 Jan 2027; narrows ADR-4): an Urdu or Roman Urdu question is also searched in English, each text through its
own gate at the same threshold (INV-2). A reading that adds a law, a number or a fact-sized text is never searched."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from nizam.generation.contracts import ProviderFailure
from nizam.generation.providers.fake import ScriptedProvider
from nizam.generation.reading import english_reading, fault

Q = "Mere bhai Lahore mein abbu ke ghar mein mera hissa nahi de rahe, 25 saal ho gaye"


@pytest.mark.parametrize("question, english, why", [
    (Q, "My brothers are not giving me my share in our father's house in Lahore; it has been 25 years", None),
    (Q, "My brothers have withheld my share in the house for 30 years", "a number the question does not hold"),
    (Q, "My brothers are not giving me my share", "a number of the question is missing"),
    (Q, "Under the Muslim Family Laws Ordinance, 25 years on, what is my share?", "a law the question does not name"),
    ("PPC ki dafa 302 kya hai?", "What is section 302 of the PPC?", None),
    ("چیک باؤنس ہونے پر ۳ سال سزا ہے؟", "Is the punishment for a bounced cheque 3 years?", None),
    ("Solah saal ki larki ki shadi jurm hai?", "Is it a crime to marry off a sixteen-year-old girl?", None),
    (Q, "", "empty"), ("kya hai?", "x" * 300, "far longer"), ("talaq kaise?", "How to get 离婚?", "another script"),
    ("zameen ka order kaise hota hai", "How is the order of land made?", None),
])
def test_what_may_be_searched(question, english, why):
    got = fault(question, english)
    assert (got is None) if why is None else (why in got), got


def test_one_call_and_every_failure_is_no_reading_never_an_error():
    ok = english_reading("talaq kaise hoti hai?", ScriptedProvider(json.dumps({"english": " How does  divorce happen? "})))
    assert ok.text == "How does divorce happen?" and ok.record()["text"] == ok.text and ok.record()["completion"]["text"]
    bad = english_reading("talaq kaise hoti hai?", ScriptedProvider("How does divorce happen?"))
    assert bad.text is None and "JSON" in bad.reason
    down = english_reading("talaq?", SimpleNamespace(complete=lambda r: ProviderFailure("UNAVAILABLE", "no")))
    assert down.text is None and "did not reply" in down.reason
    assert english_reading("a " * 900, None).text is None                                # never asked


def _client(reading, seen):
    from datetime import date

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from nizam.api import answers
    from nizam.retrieval.gate import Abstention
    answers.ANSWERS._d.clear()
    app = FastAPI()

    def retrieve(q, f, **kw):
        seen.append((q, kw.get("parts")))
        return Abstention("INSUFFICIENT_EVIDENCE", "r")
    answers.register(app, lambda d: d or date(2027, 1, 2), retrieve_fn=retrieve, writer_fn=lambda: object(),
                     precedent_fn=lambda *a, **k: ((), (), dict(outcome="off")), reading_fn=reading)
    return TestClient(app)


def _reading(text):
    from nizam.generation.reading import Reading
    return Reading(text, None if text else "refused", "sha", None, 5)


def test_the_english_is_searched_beside_the_question_and_shown():
    seen = []
    out = _client(lambda q, f: _reading("How does divorce happen?"), seen).post("/v1/answers", json={"q": "talaq kaise hoti hai?"}).json()
    assert seen == [("talaq kaise hoti hai?", ["How does divorce happen?"])]
    assert out["trail"]["searched_in_english"] == "How does divorce happen?"
    seen.clear()
    out = _client(lambda q, f: _reading(None), seen).post("/v1/answers", json={"q": "nikah kaise hota hai?"}).json()
    assert seen == [("nikah kaise hota hai?", None)] and "searched_in_english" not in out["trail"]


def test_an_english_reading_about_another_country_is_declined_as_that():
    seen = []
    text = "What is the punishment for theft in Saudi Arabia?"
    _client(lambda q, f: _reading(text), seen).post("/v1/answers", json={"q": "saudia mein chori ki saza kya hai?"})
    assert seen == [(text, None)]


def test_an_english_question_or_a_cited_one_is_never_read_again(monkeypatch):
    from nizam.api import answers
    monkeypatch.setattr(answers, "writer", lambda base=False: pytest.fail("the writer is not asked"))
    for q in ("Can my landlord evict me?", "PPC ki dafa 302 mein kya saza hai?", "PPC 302 mein kya saza hai aur kab hoti hai?"):
        from nizam.retrieval.query import parse
        if parse(q).citations or q.startswith("Can"):
            assert answers.reading_for(q, None) is None
    monkeypatch.setenv("NIZAM_ENGLISH_READING", "off")
    assert answers.reading_for("talaq kaise hoti hai?", None) is None


# D-471: a declined question said once more in a statute's words ---------------------------------------------------------

def _gate(monkeypatch, passes):
    from types import SimpleNamespace as N

    from nizam.retrieval import gate as G
    from nizam.storage.lexical import Filters
    from datetime import date
    searched = []

    def search(spec, filters, **kw):
        searched.append(spec.text)
        if spec.text in passes:
            return object.__new__(G.GroundingContext)
        return G.Abstention("INSUFFICIENT_EVIDENCE", "r", gate=dict(p=.4, tau=.663215, decision="abstain"))
    monkeypatch.setattr(G, "_search", search)
    monkeypatch.setattr(G, "_assembled", lambda out, c: out)
    monkeypatch.setattr(G, "_with_parts", lambda spec, f, whole, parts, kw, name="part": N(
        gate=dict(parts=[dict(search="whole")] + [dict(search=f"{name}{n}", text=t) for n, t in enumerate(parts, 1)]), searched=parts))
    monkeypatch.setattr(G, "replace", lambda o, **k: N(**{**vars(o), **k}))
    return G, searched, Filters(as_of=date(2027, 1, 2))


def test_the_law_words_are_asked_for_only_when_the_question_was_declined(monkeypatch):
    G, searched, f = _gate(monkeypatch, {"How is rent fixed?"})
    asked = []
    G.retrieve("How is rent fixed?", f, other_words=lambda: asked.append(1))
    assert not asked and searched == ["How is rent fixed?"]
    out = G.retrieve("How can a wife get khula?", f, other_words=lambda: "Dissolution of marriage by khula before the Family Court")
    assert [p["search"] for p in out.gate["parts"]] == ["whole", "law_words1"]


@pytest.mark.parametrize("said", [None, "", "What is the punishment for theft in Saudi Arabia?"])
def test_no_law_words_or_ones_the_scope_rules_refuse_leave_the_decline_as_it_was(monkeypatch, said):
    G, _, f = _gate(monkeypatch, set())
    out = G.retrieve("How can a wife get khula?", f, other_words=lambda: said)
    assert isinstance(out, G.Abstention) and "parts" not in out.gate


def test_a_reading_that_changes_nothing_or_invents_is_not_searched():
    from nizam.generation.reading import law_reading
    q = "Can my landlord keep my deposit?"
    assert law_reading(q, _provider("Can my landlord keep my deposit")).reason == "the same words"
    assert "does not name" in law_reading(q, _provider("Refund under the Rent Act")).reason
    ok = law_reading(q, _provider("Refund of security deposit to tenant by landlord on vacating premises"))
    assert ok.text and ok.record()["version"] == "nizam.law_reading/1"


def _provider(text):
    from types import SimpleNamespace as N

    from nizam.generation.contracts import ProviderCompletion
    return N(complete=lambda req: ProviderCompletion(text=json.dumps({"english": text}), finish="stop", model="m", usage={}))
