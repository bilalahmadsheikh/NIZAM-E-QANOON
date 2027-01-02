"""D-462: a document asked for in the chat and filled from what the person writes. Rules read the order, the document and a
reply to one question; the model only copies details out of a longer message, and nothing it returns is kept unless the
message itself holds it."""
import json
from datetime import date

import pytest

pytest.importorskip("docxtpl")
from nizam.api.documents import AssistRequest, assist_reply
from nizam.domain.documents import DocumentService, assist
from nizam.domain.documents.settings import DocumentSettings
from nizam.generation.contracts import ProviderCompletion
from nizam.generation.form_values import faithful, mask, read_values

TODAY = date(2027, 1, 2)
SERVICE = DocumentService()
pytestmark = pytest.mark.skipif(not SERVICE.served(), reason="the forms are not on this machine")


def say(message="", template_id=None, values=None, asked=(), skipped=(), reader=None):
    return assist_reply(SERVICE, AssistRequest(message=message, template_id=template_id, values=values or {}, asked=list(asked),
                                               skipped=list(skipped)), lambda: reader, TODAY)


@pytest.mark.parametrize("message, wanted", [
    ("Mujhe CNIC gum hone ka halafnama bana do", "affidavit-for-cnic-loss"),
    ("Draft an affidavit for my lost CNIC", "affidavit-for-cnic-loss"),
    ("mere beti ki paidaish ka affidavit chahiye", "affidavit-of-birth"),
    ("مجھے نکاح کا حلف نامہ بنا دیں", "marriage-affidavit"),
    ("Can you draft a letter of guarantee for my cousin's loan?", "guarantee-letter"),
    ("write a complaint against a shopkeeper who sold me a defective phone", "consumer-complaint"),
    ("mujhe ghar ke qabze ka halaf nama chahiye", "affidavit-of-possession"),
])
def test_an_order_finds_its_document(message, wanted):
    got = say(message)
    assert got.status == "collect" and got.template.id == wanted and got.ask


@pytest.mark.parametrize("message", [
    "Is an affidavit needed for a lost CNIC?", "How do I write an affidavit?", "Can my landlord evict me without notice?",
    "What is the notice period law for eviction?", "I need to know if an agreement on plain paper is valid",
    "I want to file a complaint against the police", "kya halafnama zaroori hai?", "make sense of section 302 PPC",
    "What is the punishment for theft?", ""])
def test_a_question_about_the_law_is_not_an_order(message):
    assert say(message).status == "question"


def test_a_question_is_offered_the_paper_it_is_about():
    assert [t.id for t in say("CNIC gum ho gaya hai kya karun").templates] == ["affidavit-for-cnic-loss"]
    assert say("What is the punishment for theft?").templates == []
    assert say("Can my landlord evict me?").templates == []


def test_only_the_kind_named_offers_a_choice():
    got = say("make me an affidavit")
    assert got.status == "choose" and got.templates[0].id == "general-affidavit" and got.template is None


def test_what_the_office_asks_for_is_said_first():
    got = say("Draft an affidavit for my lost CNIC")
    assert "NADRA" in got.before
    assert say("Ali Khan", got.template.id, got.values, [got.ask[0].key]).before is None


def test_one_detail_at_a_time_to_the_end_with_no_model():
    got = say("Draft an affidavit for my lost CNIC")
    replies = {"deponent_name": "my name is Ayesha Khan", "father_name": "Imran Khan", "age": "34 years", "cnic": "3520212345678",
               "address": "House 12, Street 4, Gujrat", "loss_date": "3 May 2026", "loss_place": "Saddar Bazaar, Lahore"}
    for _ in range(10):
        if got.status == "ready":
            break
        assert len(got.ask) == 1
        got = say(replies[got.ask[0].key], got.template.id, got.values, [got.ask[0].key], got.skipped)
        assert not got.problems
    assert got.status == "ready" and got.left == 0
    assert got.values == {"deponent_name": "Ayesha Khan", "father_name": "Imran Khan", "age": "34", "cnic": "35202-1234567-8",
                          "address": "House 12, Street 4, Gujrat", "loss_date": "2026-05-03", "loss_place": "Saddar Bazaar, Lahore"}
    data, _ = SERVICE.render(SERVICE.get(got.template.id), got.values, "docx")
    assert data[:2] == b"PK"


def test_a_wrong_detail_is_said_and_asked_again():
    got = say("35202", "affidavit-for-cnic-loss", {"deponent_name": "A"}, ["cnic"])
    assert got.problems[0].field == "cnic" and got.ask[0].key == "cnic" and "cnic" not in got.values
    assert say("31 February 2026", "affidavit-for-cnic-loss", {"deponent_name": "A"}, ["loss_date"]).problems
    assert say("عائشہ خان", "affidavit-for-cnic-loss", {"age": "3"}, ["deponent_name"]).problems[0].message.startswith("This document is in English")


def test_a_required_detail_can_be_passed_over_and_is_still_counted():
    got = say("skip", "affidavit-for-cnic-loss", {"deponent_name": "A"}, ["father_name"])
    assert got.skipped == ["father_name"] and got.ask[0].key != "father_name" and got.left == 6


def test_the_day_it_is_made_is_filled_and_shown():
    got = say("write a complaint against a shopkeeper who sold me a defective phone")
    assert got.values == {"complaint_date": "2027-01-02"} and got.filled[0].value == "2027-01-02"


def test_dates_and_amounts():
    assert assist.read_date("12/3/2026", TODAY) == "2026-03-12"        # day first
    assert assist.read_date("March 5th, 2026", TODAY) == "2026-03-05"
    assert assist.read_date("aaj", TODAY) == "2027-01-02"
    assert assist.read_date("from 1 May 2026 to 3 May 2026", TODAY) is None
    assert assist.read_amounts("5 lakh") == ["500000"] and assist.read_amounts("Rs 50,000") == ["50000"]
    assert assist.read_amounts("2.5 crore") == ["25000000"]


class Writer:
    def __init__(self, values):
        self.values, self.seen = values, None

    def complete(self, req):
        self.seen = req.messages[1]["content"]
        return ProviderCompletion(text=json.dumps({"values": [dict(key=k, value=v) for k, v in self.values]}), finish="stop",
                                  model="m", usage={})


FIELDS = SERVICE.get("affidavit-for-cnic-loss").meta["fields"] if SERVICE.served() else []


def test_the_model_reads_several_details_and_never_sees_a_cnic():
    w = Writer([("deponent_name", "Ayesha Khan"), ("father_name", "Imran Khan"), ("cnic", "CNIC_1"), ("loss_place", "Saddar"),
                ("loss_date", "3 May 2026"), ("address", "Lahore Cantt")])
    got = say("I am Ayesha Khan daughter of Imran Khan, CNIC 35202-1234567-8, lost at Saddar on 3 May 2026",
              "affidavit-for-cnic-loss", {"age": "34"}, ["deponent_name", "father_name", "address"],
              reader=lambda f, m, have: read_values(f, m, have, w))
    assert "35202" not in w.seen and "CNIC_1" in w.seen
    assert got.values["cnic"] == "35202-1234567-8" and got.values["loss_date"] == "2026-05-03"
    assert "address" not in got.values                                # the message never said it
    assert got.read_by == "model" and {f.key for f in got.filled if f.check} == {"deponent_name", "father_name", "loss_place"}


def test_a_value_must_be_the_messages_own():
    assert faithful("text", "Imran Khan", "my father is imran khan") and not faithful("text", "Imran Ahmed", "my father is imran khan")
    assert not faithful("multiline", "He paid the money", "He has not paid the money")
    assert faithful("text", "Ayesha Khan", "میرا نام عائشہ خان ہے") and not faithful("text", "House 12", "مکان 14")
    text, held = mask("cnic 35202-1234567-8 and 03001234567, again 35202-1234567-8")
    assert text == "cnic CNIC_1 and PHONE_1, again CNIC_1" and len(held) == 2


def test_an_amount_written_with_commas_is_the_messages_own():
    # live, 2 Jan: "a cheque of Rs 350,000" read as 350000 was thrown away as not the person's own number
    assert faithful("number", "350000", "a cheque of Rs 350,000") and faithful("number", "350,000", "Rs 350,000")
    assert not faithful("number", "35000", "a cheque of Rs 350,000")


@pytest.mark.parametrize("message, begun", [
    ("make a rent agreement for my flat in Karachi", False),                    # D-473: it was given Punjab's
    ("mujhe kiraya nama bana do, ghar peshawar mein hai", False),
    ("make a rent agreement for my flat in Lahore", True),
    ("make a rent agreement", True),
    ("make a rent agreement, I live in Karachi and the flat is in Lahore", True)])
def test_a_paper_for_one_areas_law_is_not_begun_for_another(message, begun):
    drafts = DocumentService(DocumentSettings(allow_drafts=True))       # the four papers of one area are drafts until a person approves them
    got = assist_reply(drafts, AssistRequest(message=message), lambda: None, TODAY)
    assert got.template.id == "tenancy-agreement" and got.status == ("collect" if begun else "elsewhere")
    if not begun:
        assert "Punjab" in got.before and not got.values and not got.ask


def test_a_model_failure_leaves_the_rules():
    class Down:
        def complete(self, req):
            return None                                   # the provider's failures are values, never a completion
    got = say("my cnic is 35202-1234567-8", "affidavit-for-cnic-loss", {"age": "34"}, ["deponent_name", "cnic"],
              reader=lambda f, m, have: read_values(f, m, have, Down()))
    assert got.values["cnic"] == "35202-1234567-8"


def test_the_route_stores_and_echoes_nothing(caplog):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from nizam.api import documents
    app = FastAPI()
    documents.register(app, SERVICE)
    http = TestClient(app)
    r = http.post("/v1/documents/assist", json={"message": "Draft an affidavit for my lost CNIC"})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store" and r.json()["status"] == "collect"
    bad = http.post("/v1/documents/assist", json={"message": "x", "secret": "35202-1234567-8"})
    assert bad.status_code == 422 and "35202" not in bad.text
    assert "35202" not in caplog.text


def test_a_question_while_filling_goes_to_the_law_and_the_form_stays():
    got = say("What is an oath commissioner?", "affidavit-for-cnic-loss", {"age": "34"}, ["deponent_name"])
    assert got.status == "question" and got.values == {"age": "34"} and got.template.id == "affidavit-for-cnic-loss"
