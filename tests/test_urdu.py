"""D-367: a reader who asks for Urdu gets the same verified answer, each claim and question explained in Urdu and
checked against its English before it is shown (docs/13 §9.1, docs/05 §12.2, docs/08 §6.1).

The writer's own prompt is unchanged by the language (it writes the English payload, as trained). The Urdu is one more
call on the base model, and every text faces parity(): a lost or added number, unit, negation, duty, permission,
exception, "only" or condition, advice to the reader, an INV-1 breach, or English left in English withholds that one
text; its claim is then shown in its verified English. A model that is down is the writer down (D-364)."""
from __future__ import annotations

import json
import uuid

import pytest

from nizam.generation import t4, urdu
from nizam.generation.contracts import GenerationFailure, GenerationRequest, ProviderCompletion, ProviderFailure
from nizam.generation.generate import generate
from nizam.generation.prompt import compile_prompt
from nizam.generation.providers.fake import ScriptedProvider

from test_generation_g0 import _packet  # noqa: E402
from test_generation_g1_render import FakeReader  # noqa: E402
from test_generation_g2_t4 import _d, _verify  # noqa: E402

GOOD_UR = {"B1.C1": "جو شخص کوئی رشوت قبول کرے اسے سزا دی جائے گی۔",
           "B2.C2": "جو شخص کوئی رشوت قبول کرے اسے جرمانے کی سزا دی جائے گی۔",
           "B3.C3": "ایک عدالت نے قرار دیا ہے کہ جب ادائیگی انعام کے طور پر قبول کر لی جائے تو جرم مکمل ہو جاتا ہے۔",
           "F1": "ادائیگی کس نے وصول کی: کسی سرکاری افسر نے یا کسی ووٹر نے؟"}


def _reply(over=None, ids=("B1.C1", "B2.C2", "F1")):
    """the Urdu step's reply for the answer's ids (with T2 off, generate() keeps the interpretation claim B3.C3)"""
    m = dict(GOOD_UR, **(over or {}))
    return json.dumps({"items": [{"id": k, "ur": m[k]} for k in ids]}, ensure_ascii=False)


ALL = ("B1.C1", "B2.C2", "B3.C3", "F1")


def _answer():
    ans, _ = _verify(_d())
    assert isinstance(ans, t4.VerifiedAnswer)
    return ans


# ------------------------------------------------------------------------------------------------ parity, one marker each

@pytest.mark.parametrize("en,ur", [
    ("The punishment may extend to three years' imprisonment, or a fine, or both.",
     "سزا 3 سال تک قید، یا جرمانہ، یا دونوں ہو سکتی ہے۔"),
    ("The tenant must pay the rent within fifteen days.", "کرایہ دار 15 دن کے اندر کرایہ ادا کرے گا۔"),
    ("The court may grant bail.", "عدالت ضمانت دے سکتی ہے۔"),
    ("No suit shall be filed unless notice is given.", "جب تک نوٹس نہ دیا جائے کوئی مقدمہ دائر نہیں کیا جائے گا۔"),
    ("A marriage without consent is void.", "رضامندی کے بغیر نکاح باطل ہے۔"),
    ("A fine of five thousand rupees may be imposed.", "پانچ ہزار روپے جرمانہ عائد کیا جا سکتا ہے۔"),
    ("The fine may extend to Rs. 500,000.", "جرمانہ 5 لاکھ روپے تک ہو سکتا ہے۔"),
    ("The appeal shall be filed within thirty days.", "اپیل ۳۰ دن کے اندر دائر کی جائے گی۔"),
    ("The court may not only fine but also imprison.", "عدالت نہ صرف جرمانہ بلکہ قید بھی کر سکتی ہے۔"),
    ("If the tenant fails to pay rent, the landlord may apply for eviction.",
     "اگر کرایہ دار کرایہ ادا نہ کرے تو مالک مکان بے دخلی کی درخواست دے سکتا ہے۔"),
    ("The appeal lies only to the High Court.", "اپیل صرف High Court میں ہو سکتی ہے۔"),
    ("Every person may appeal, except a minor.", "نابالغ کے سوائے ہر شخص اپیل کر سکتا ہے۔"),
    ("Half of the property goes to the widow.", "جائیداد کا نصف حصہ بیوہ کو ملتا ہے۔"),
])
def test_a_faithful_urdu_text_passes(en, ur):
    assert urdu.parity(en, ur) is None


@pytest.mark.parametrize("en,ur,why", [
    ("The punishment may extend to three years' imprisonment.", "سزا 5 سال تک قید ہو سکتی ہے۔", "number_missing"),
    ("The court may grant bail.", "عدالت 7 دن میں ضمانت دے سکتی ہے۔", "number_added"),
    ("The period is three months.", "اس کی مدت 3 سال ہے۔", "unit_changed"),
    ("The tenant must pay the rent within fifteen days.", "کرایہ دار 15 دن کے اندر کرایہ ادا کر سکتا ہے۔", "duty_lost"),
    ("The court may grant bail.", "عدالت پر ضمانت دینا لازم ہے۔", "duty_added"),
    ("The court may grant bail.", "عدالت ضمانت دے گی۔", "permission_lost"),
    ("A police officer shall not arrest a woman at night.", "پولیس افسر رات کو کسی عورت کو گرفتار کرے گا۔",
     "negation_lost"),
    ("The landlord may evict the tenant.", "مالک مکان کرایہ دار کو بے دخل نہیں کر سکتا۔", "negation_added"),
    ("A marriage without consent is void.", "رضامندی کے بغیر نکاح ہو جاتا ہے۔", "invalidity_lost"),
    ("Every person may appeal, except a minor.", "ہر شخص اپیل کر سکتا ہے۔", "exception_lost"),
    ("Every person may appeal.", "نابالغ کے سوائے ہر شخص اپیل کر سکتا ہے۔", "exception_added"),
    ("The appeal lies only to the High Court.", "اپیل High Court میں ہو سکتی ہے۔", "only_lost"),
    ("The appeal lies to the High Court.", "اپیل صرف High Court میں ہو سکتی ہے۔", "only_added"),
    ("If the rent is unpaid, the landlord may apply to the Rent Controller.",
     "مالک مکان Rent Controller کو درخواست دے سکتا ہے۔", "condition_lost"),
    ("The tenant may apply to the Rent Controller.", "آپ کو Rent Controller کو درخواست دینی چاہیے۔", "advice"),
    ("Murder is punishable with death.", "دفعہ 302 کے تحت قتل کی سزا موت ہے۔", "inv1"),
    ("The court may grant bail.", "The court may grant bail.", "not_urdu"),
])
def test_each_change_of_legal_force_withholds_the_urdu(en, ur, why):
    got = urdu.parity(en, ur)
    assert got is not None and got.startswith(why), got


def test_a_question_to_the_reader_stays_a_question():
    assert urdu.parity("Was the payment made in cash?", "کیا ادائیگی نقد کی گئی تھی؟", question=True) is None
    assert urdu.parity("Was the payment made in cash?", "ادائیگی نقد کی گئی تھی۔", question=True) == \
        "question_not_kept"


@pytest.mark.parametrize("text,want", [
    ("۳ سال", {(3.0, "year")}), ("پانچ ہزار روپے", {(5000.0, "money")}), ("10,000 روپے", {(10000.0, "money")}),
    ("ایک شخص", set()), ("نصف", {(0.5, "fraction")}), ("دو تہائی", {(0.6667, "fraction")}),
    ("50% حصہ", {(50.0, "percent")}), ("پانچ سو روپے", {(500.0, "money")}), ("2 لاکھ", {(200000.0, None)}),
])
def test_urdu_numbers_are_read_as_t1_reads_english(text, want):
    assert urdu.urdu_quantities(text) == want


# ------------------------------------------------------------------------------------------------ the call

def test_every_verified_claim_and_question_is_explained_and_checked():
    ans = _answer()
    p = ScriptedProvider(_reply())
    u = urdu.explain(ans, p, "citizen")
    assert u.failure is None and [i.verdict for i in u.items] == ["pass", "pass", "pass"]
    assert u.shown("B2.C2") == GOOD_UR["B2.C2"] and u.shown("F1") == GOOD_UR["F1"]
    req = p.seen[0]
    assert req.json_schema["properties"]["items"]["items"]["properties"]["id"]["enum"] == ["B1.C1", "B2.C2", "F1"]
    assert req.max_tokens == urdu.URDU_MAX_TOKENS and req.temperature == 0.0
    sent = req.messages[1]["content"]
    assert all(en in sent for _, en in urdu.sources(ans))          # the verified English, and nothing of the packet
    assert "Pakistan Penal Code" not in sent
    rec = u.record()
    assert rec["completion"]["text"] == _reply() and rec["check"] == urdu.BILINGUAL_VERSION


def test_a_text_that_fails_is_withheld_alone():
    u = urdu.explain(_answer(), ScriptedProvider(_reply({"B2.C2": "جو شخص رشوت قبول کرے اسے سزا نہیں دی جائے گی۔"})))
    assert [(i.id, i.verdict) for i in u.items] == [("B1.C1", "pass"), ("B2.C2", "reject"), ("F1", "pass")]
    assert u.shown("B2.C2") is None and u.items[1].reason.startswith("negation_added")


@pytest.mark.parametrize("reply,code", [
    ("not json", "SCHEMA_INVALID"),
    (json.dumps({"items": [{"id": "B1.C1", "ur": "ا"}, {"id": "B1.C1", "ur": "ب"}, {"id": "F1", "ur": "ج"}]}),
     "SCHEMA_INVALID"),
    (ProviderCompletion(text="{", finish="length", model="m"), "TRUNCATED"),
    (ProviderFailure("PROVIDER_UNAVAILABLE", "HTTP 502"), "PROVIDER_UNAVAILABLE"),
])
def test_an_unreadable_reply_withholds_every_text(reply, code):
    u = urdu.explain(_answer(), ScriptedProvider(reply))
    assert u.failure == code and all(i.verdict == "reject" and i.ur is None for i in u.items)


# ------------------------------------------------------------------------------------------------ in the pipeline

def _ur_req(anonymous=True):
    return GenerationRequest(request_id=f"ur-{uuid.uuid4().hex}", task="legal_answer", packet=_packet(),
                             language="ur", anonymous=anonymous)


def test_the_writer_sees_the_same_prompt_whatever_the_readers_language():
    en = GenerationRequest(request_id="x", task="legal_answer", packet=_packet())
    ur = GenerationRequest(request_id="x", task="legal_answer", packet=_packet(), language="ur")
    assert compile_prompt(en).sha256 == compile_prompt(ur).sha256


def test_an_urdu_request_runs_the_english_answer_then_the_urdu_on_its_own_model():
    writer, base = ScriptedProvider(json.dumps(_d())), ScriptedProvider(_reply(ids=ALL))
    out = generate(_ur_req(), writer, retrieval={}, reader=FakeReader(), urdu_provider=base)
    assert isinstance(out, t4.VerifiedAnswer) and len(writer.seen) == 1 and len(base.seen) == 1
    assert [b.claims[0].text for b in out.blocks][0] == "whoever accepts any gratification shall be punished"
    assert out.urdu.shown("B1.C1") == GOOD_UR["B1.C1"]


def test_an_english_request_makes_no_urdu_call():
    p = ScriptedProvider(json.dumps(_d()))
    out = generate(GenerationRequest(request_id="e", task="legal_answer", packet=_packet(), anonymous=True), p,
                   retrieval={}, reader=FakeReader())
    assert isinstance(out, t4.VerifiedAnswer) and out.urdu is None and len(p.seen) == 1


def test_the_urdu_model_down_is_the_writer_down():
    out = generate(_ur_req(), ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(),
                   urdu_provider=ScriptedProvider(ProviderFailure("PROVIDER_UNAVAILABLE", "HTTP 502")))
    assert isinstance(out, GenerationFailure) and out.code == "PROVIDER_UNAVAILABLE"


def test_the_answer_carries_each_texts_urdu_or_none():
    from nizam.api.answers import answer_out
    out = generate(_ur_req(), ScriptedProvider(json.dumps(_d())), retrieval={}, reader=FakeReader(),
                   urdu_provider=ScriptedProvider(_reply({"B2.C2": "The court may grant bail."}, ids=ALL)))
    a = answer_out(out, {}, {})
    assert [c["ur"] for b in a["blocks"] for c in b["claims"]] == [GOOD_UR["B1.C1"], None, GOOD_UR["B3.C3"]]
    assert a["blocks"][1]["claims"][0]["text"] == "whoever accepts any gratification shall be punished with fine"
    assert a["missing_facts"][0]["question_ur"] == GOOD_UR["F1"]
    assert a["urdu"]["shown"] == 3 and a["urdu"]["withheld"] == 1 and "English only" in a["urdu"]["note"]
    en = answer_out(_answer(), {}, {})
    assert "urdu" not in en and "ur" not in en["blocks"][0]["claims"][0]


def test_an_urdu_run_is_recorded_and_replays_with_every_verdict():
    try:
        from nizam.storage.db import connect
        with connect() as c, c.cursor() as cur:
            cur.execute("SELECT 1 FROM generation_run LIMIT 1")
    except Exception as exc:                                    # noqa: BLE001
        pytest.skip(f"generation record not reachable: {type(exc).__name__}")
    from nizam.generation.record import replay
    from nizam.storage.generation_record import read_run
    from test_generation_g1_record import _erase, _reader, _uuid_packet
    rid = f"test-{uuid.uuid4()}"
    req = GenerationRequest(request_id=rid, task="legal_answer", packet=_uuid_packet(), language="ur")
    try:
        out = generate(req, ScriptedProvider(json.dumps(_d())), retrieval={"gate": {"decision": "pass"}},
                       reader=_reader(),
                       urdu_provider=ScriptedProvider(_reply({"B2.C2": "The court may grant bail."}, ids=ALL)))
        assert isinstance(out, t4.VerifiedAnswer), out
        run = read_run(rid)
        rec = run["pipeline"]["urdu"]
        assert [i["verdict"] for i in rec["items"]] == ["pass", "reject", "pass", "pass"]
        assert "urdu" in run["pipeline"]["timing_ms"]
        again = replay(rid, reader=_reader())
        assert again.exact, again.mismatches
    finally:
        _erase(connect, rid)
