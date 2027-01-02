"""Document factory routes (/v1/documents/*), served through the library's own create_app with a fake repository.

No database is needed: the factory reads template files. Review states are changed only on a temporary copy of the
data folder, never on the real one.
"""
import base64
import io
import json
import logging
import shutil
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("docx")
pytest.importorskip("docxtpl")
from docx import Document
from fastapi.testclient import TestClient

from nizam.api.library import create_app
from nizam.domain.documents import DocumentService, DocumentSettings
from nizam.domain.documents import pdf
from nizam.domain.documents.catalog import Catalog

DATA = Path(__file__).resolve().parents[1] / "data" / "documents"
REAL = Catalog(DATA)
APPROVED = [t for t in REAL.all() if t.status == "approved"]
ID = "general-affidavit"
BASE = "/v1/documents"
MAPPED = [t.id for t in REAL.all() if (DATA / "process" / f"{t.id}.yaml").exists()]


class FakeRepository:
    """The library's repository, with nothing in it: these tests never read the legal corpus."""
    def open(self): pass
    def close(self): pass
    def instruments(self, **kwargs): return []
    def children(self, *args, **kwargs): return None


@pytest.fixture(autouse=True)
def look_every_time(monkeypatch):
    """these tests change template files and look at once; the service looks for a change once a second"""
    monkeypatch.setattr(Catalog, "LOOK_EVERY_S", 0.0)


def make_client(data_dir=DATA, drafts=True, token=None, **settings) -> TestClient:
    service = DocumentService(DocumentSettings(data_dir=data_dir, allow_drafts=drafts, admin_token=token, **settings))
    return TestClient(create_app(FakeRepository(), documents=service), raise_server_exceptions=False)


def client(**kwargs) -> TestClient:
    return make_client(**kwargs)


@pytest.fixture
def data(tmp_path):
    target = tmp_path / "documents"
    shutil.copytree(DATA, target)
    for meta_path in (target / "templates").glob("*/*/template.json"):
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["review"] = {"status": "draft", "reviewed_by": None, "reviewed_on": None, "note": None, "edited": False}
        meta_path.write_text(json.dumps(meta), encoding="utf-8")
    return target


def set_status(data, template_id, status):
    path = next(data.glob(f"templates/*/{template_id}/template.json"))
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["review"]["status"] = status
    path.write_text(json.dumps(meta), encoding="utf-8")


def sample(template_id=ID):
    return REAL.get(template_id).sample()


def text_of(content: bytes) -> str:
    document = Document(io.BytesIO(content))
    cells = [c.text for t in document.tables for r in t.rows for c in r.cells]
    return "\n".join([*(p.text for p in document.paragraphs), *cells])


def assert_filled_docx(response, template_id):
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"] == f'attachment; filename="{template_id}.docx"'
    assert response.headers["cache-control"] == "no-store"
    text = text_of(response.content)
    assert "{{" not in text and "}}" not in text


# --- serving -------------------------------------------------------------------------------------------------------

def test_the_library_routes_are_untouched_by_the_documents_routes():
    api = client()
    assert api.get("/v1/law/instruments", params={"as_of": "2020-01-01"}).status_code == 200
    assert api.get("/v1/law/instruments/00000000-0000-0000-0000-000000000001/children").status_code == 404
    paths = api.get("/openapi.json").json()["paths"]
    assert any(p.startswith("/v1/law/") for p in paths) and any(p.startswith(BASE) for p in paths)


def test_documents_can_be_left_out(monkeypatch):
    monkeypatch.setenv("NIZAM_DOCUMENTS", "off")
    assert TestClient(create_app(FakeRepository())).get(f"{BASE}/health").status_code == 404
    assert TestClient(create_app(FakeRepository(), documents=False)).get(f"{BASE}/health").status_code == 404


def test_the_library_still_starts_when_the_documents_extra_is_not_installed(monkeypatch):
    import sys
    import nizam.api
    monkeypatch.delattr(nizam.api, "documents")
    monkeypatch.setitem(sys.modules, "nizam.api.documents", None)        # an import of it now raises ImportError
    app = create_app(FakeRepository())
    assert TestClient(app).get(f"{BASE}/health").status_code == 404
    assert TestClient(app).get("/v1/law/instruments", params={"as_of": "2020-01-01"}).status_code in (200, 503)


@pytest.mark.parametrize("template_id", [t.id for t in REAL.all()])
def test_every_template_renders_with_its_sample(template_id):
    response = client().post(f"{BASE}/templates/{template_id}/render", json={"values": sample(template_id)})
    assert_filled_docx(response, template_id)


@pytest.mark.skipif(not APPROVED, reason="no template has been approved yet")
def test_every_approved_template_renders_without_drafts():
    api = client(drafts=False)
    for template in APPROVED:
        assert_filled_docx(api.post(f"{BASE}/templates/{template.id}/render", json={"values": template.sample()}),
                           template.id)


def test_only_approved_templates_are_served(data):
    api = client(data_dir=data, drafts=False)
    assert api.get(f"{BASE}/templates").json() == []
    assert api.get(f"{BASE}/categories").json() == []
    assert api.get(f"{BASE}/templates/{ID}").status_code == 404
    assert api.get(f"{BASE}/templates/{ID}/checklist").status_code == 404
    assert api.post(f"{BASE}/templates/{ID}/render", json={"values": sample()}).status_code == 404
    set_status(data, ID, "approved")
    assert [t["id"] for t in api.get(f"{BASE}/templates").json()] == [ID]
    assert api.get(f"{BASE}/categories").json() == [
        {"id": "affidavits", "name": "Affidavits", "count": 1, "icon": "description"}]
    assert api.get(f"{BASE}/health").json()["templates"] == 1


def test_rejected_templates_are_hidden_even_with_drafts_allowed(data):
    set_status(data, ID, "rejected")
    assert client(data_dir=data).get(f"{BASE}/templates/{ID}").status_code == 404


def test_search_by_situation_keywords_and_category():
    api = client()
    assert api.get(f"{BASE}/templates", params={"q": "duplicate CNIC"}).json()[0]["id"] == "affidavit-for-cnic-loss"
    assert any(t["id"] == "utility-connection-affidavit"
               for t in api.get(f"{BASE}/templates", params={"q": "electricity meter"}).json())
    assert api.get(f"{BASE}/templates", params={"q": "zzzz"}).json() == []
    assert api.get(f"{BASE}/templates", params={"category": "nothing"}).json() == []
    for category in {t.category for t in REAL.all()}:
        listed = api.get(f"{BASE}/templates", params={"category": category}).json()
        assert len(listed) == sum(t.category == category for t in REAL.all())


def test_search_runs_across_all_categories():
    api = client()
    found = {t["id"] for t in api.get(f"{BASE}/templates", params={"q": "loan"}).json()}
    assert {"loan-application-form", "loan-undertaking-affidavit"} <= found
    assert {t["category"] for t in api.get(f"{BASE}/templates", params={"q": "banking"}).json()} == {"banking_and_finance"}


def test_template_detail():
    detail = client().get(f"{BASE}/templates/affidavit-for-cnic-loss").json()
    cnic = next(f for f in detail["fields"] if f["key"] == "cnic")
    assert cnic["type"] == "cnic" and cnic["validation"]["pattern"]
    assert detail["execution"]["attestation_block_printed"] is True
    assert detail["source"]["licence"] == "unknown"


def test_what_people_need_most_is_listed_first_and_an_unnamed_category_last(data):
    import yaml
    listed = [c["id"] for c in client().get(f"{BASE}/categories").json()]
    named = list(yaml.safe_load((REAL.data_dir / "categories.yaml").read_text(encoding="utf-8"))["categories"])
    assert listed == [c for c in named if c in listed]                     # the order the file gives (D-468)
    shown = [t["category"] for t in client().get(f"{BASE}/templates").json()]
    assert [c for n, c in enumerate(shown) if n == 0 or shown[n - 1] != c] == listed
    (data / "categories.yaml").write_text("categories: {business: {icon: x}}", encoding="utf-8")
    after = [c["id"] for c in client(data_dir=data).get(f"{BASE}/categories").json()]
    assert after[0] == "business" and after[1:] == sorted(after[1:])
    (data / "categories.yaml").write_text("categories: [not, a, map]", encoding="utf-8")
    assert client(data_dir=data).get(f"{BASE}/categories").status_code == 200


def test_categories_come_from_the_data_with_names_counts_and_icons():
    categories = {c["id"]: c for c in client().get(f"{BASE}/categories").json()}
    assert categories["banking_and_finance"]["name"] == "Banking & Finance"
    assert categories["banking_and_finance"]["icon"] == "account_balance"
    for category in categories.values():
        assert category["count"] == sum(t.category == category["id"] for t in REAL.all()) and category["icon"]
    assert Catalog(DATA).category_icon("a_category_nobody_has_described_yet") == "folder"


# --- filling -------------------------------------------------------------------------------------------------------

def test_validation_errors_name_fields_without_echoing_input():
    values = {**sample(), "cnic": "SECRET-123", "signing_date": "2026-02-30", "age": "SECRET-AGE",
              "extra_field": "SECRET-EXTRA"}
    del values["deponent_name"]
    response = client().post(f"{BASE}/templates/{ID}/render", json={"values": values})
    assert response.status_code == 422
    errors = {e["field"]: e["message"] for e in response.json()["detail"]["fields"]}
    assert set(errors) == {"deponent_name", "cnic", "signing_date", "age", "extra_field"}
    assert "SECRET" not in response.text


@pytest.mark.parametrize("body", [
    {"values": {"cnic": {"SECRET": 1}}},
    {"values": "SECRET"},
    {"values": {}, "SECRET_KEY": "SECRET"},
])
def test_malformed_requests_never_echo_values(body):
    response = client().post(f"{BASE}/templates/{ID}/render", json=body)
    assert response.status_code == 422
    assert '"SECRET"' not in response.text and response.json()["detail"]["code"] == "invalid_request"


def test_requests_to_the_library_keep_the_default_validation_answer():
    # the documents handler must not change how the host's own routes report a bad request
    response = client().get("/v1/law/instruments", params={"limit": 0})
    assert response.status_code == 422 and isinstance(response.json()["detail"], list)


def test_urdu_digits_are_not_accepted_as_a_cnic():
    values = {**sample(), "cnic": "۳۵۲۰۲-۱۲۳۴۵۶۷-۸"}
    assert client().post(f"{BASE}/templates/{ID}/render", json={"values": values}).status_code == 422


def test_dates_print_day_first_and_user_text_stays_text():
    values = {**sample(), "address": "<w:p> {{ 7*7 }} & co", "signing_date": "2026-01-31"}
    text = text_of(client().post(f"{BASE}/templates/{ID}/render", json={"values": values}).content)
    assert "31-01-2026" in text and "<w:p> {{ 7*7 }} & co" in text and "49" not in text


def test_estamp_margin_adds_room_on_the_first_page_only():
    api = client()
    plain = api.post(f"{BASE}/templates/{ID}/render", json={"values": sample()})
    spaced = api.post(f"{BASE}/templates/{ID}/render", json={"values": sample(), "estamp_margin": True})
    a, b = Document(io.BytesIO(plain.content)), Document(io.BytesIO(spaced.content))
    assert a.sections[0].top_margin == b.sections[0].top_margin
    assert 65 < b.paragraphs[0].paragraph_format.space_before.mm < 75     # 90 mm default less the normal 20 mm


def test_large_bodies_are_refused():
    response = client().post(f"{BASE}/templates/{ID}/render", json={"values": {"address": "x" * 300_000}})
    assert response.status_code == 413 and response.json()["detail"]["code"] == "too_large"


def test_form_values_are_not_logged_even_when_rendering_fails(monkeypatch, caplog):
    def explode(*args, **kwargs):
        raise RuntimeError("SECRET inside an exception message")

    monkeypatch.setattr("nizam.domain.documents.service.render_docx", explode)
    with caplog.at_level(logging.DEBUG):
        response = client().post(f"{BASE}/templates/{ID}/render", json={"values": {**sample(), "address": "SECRET address"}})
    assert response.status_code == 500 and response.json()["detail"]["code"] == "render_failed"
    assert [r for r in caplog.records if r.name.startswith("nizam.documents") or r.name.startswith("nizam.domain")]
    assert "SECRET" not in caplog.text and "SECRET" not in response.text


@pytest.mark.skipif(pdf.find_soffice() is None, reason="LibreOffice not installed")
def test_pdf_output_and_temporary_files_removed(tmp_path, monkeypatch):
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr(pdf, "_base", None)
    values = {**sample(), "deponent_name": "Zzyzx Qwerty"}
    for _ in range(2):  # builds the base profile, then reuses it
        response = client().post(f"{BASE}/templates/{ID}/render?format=pdf", json={"values": values})
        assert response.status_code == 200 and response.content[:5] == b"%PDF-"
    left = list(tmp_path.iterdir())
    assert len(left) == 1 and left[0].name.startswith("lo-base-")
    files = [p for p in Path(pdf._long(left[0])).rglob("*") if p.is_file()]
    assert files and not any(p.name.startswith("document.") for p in files)
    assert not any(b"Zzyzx" in p.read_bytes() for p in files)


def test_pdf_without_libreoffice_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("SOFFICE_PATH", "missing.exe")
    response = client().post(f"{BASE}/templates/{ID}/render?format=pdf", json={"values": sample()})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "pdf_unavailable"
    assert client().get(f"{BASE}/health").json()["pdf_available"] is False


# --- the checklist -------------------------------------------------------------------------------------------------

def checklist_of(template_id, **params):
    return client().get(f"{BASE}/templates/{template_id}/checklist", params=params).json()


def steps_of(template_id):
    return {s["id"]: s for s in checklist_of(template_id)["steps"]}


def test_every_template_has_process_data():
    assert [t.id for t in REAL.all() if t.id not in MAPPED] == []


@pytest.mark.parametrize("template_id", MAPPED)
def test_every_checklist_is_ordered_sourced_and_honest(template_id):
    checklist = checklist_of(template_id)
    assert checklist["covered"] is True
    ids = [s["id"] for s in checklist["steps"]]
    order = ["lawyer", "before", "fill", "stamp", "sign", "witnesses", "attestation", "registration", "submit",
             "procedure", "attachments", "portal", "other"]
    assert ids == sorted(ids, key=order.index) and len(set(ids)) == len(ids)
    assert {"fill", "sign", "submit"} <= set(ids)
    assert [s["order"] for s in checklist["steps"]] == list(range(1, len(checklist["steps"]) + 1))
    assert ("lawyer" in ids) == checklist["needs_lawyer"]
    for step in checklist["steps"]:
        if step["status"] == "sourced":
            assert step["sources"] and all(s["url"].startswith("http") and s["last_verified"]
                                           for s in step["sources"]), step["id"]
        if step["status"] == "check":
            assert "Check with the office or an advocate" in step["detail"], step["id"]
            assert step["verified"] or "Not confirmed" in step["detail"], step["id"]
        if step["verified"] is False:
            assert step["status"] == "check" and not step["sources"], step["id"]


def test_unknown_facts_are_marked_for_checking_and_known_ones_are_sourced():
    steps = steps_of(ID)
    assert steps["witnesses"]["status"] == "check" and steps["witnesses"]["sources"] == []
    assert steps["submit"]["status"] == "check" and "Not confirmed" in steps["submit"]["detail"]
    assert "Rs 300" in steps["stamp"]["detail"] and steps["stamp"]["applicability"] == "required"


def test_steps_that_do_not_apply_are_left_out():
    steps = steps_of("court-affidavit")  # filed in court: exempt from stamp duty (Article 4)
    assert "stamp" not in steps and steps["attestation"]["applicability"] == "required"


def test_a_guess_for_the_document_kind_is_never_shown_as_fact():
    steps = steps_of("business-registration-form")
    assert "stamp" not in steps and steps["other"]["verified"] is False
    vendor = steps_of("vendor-agreement")
    assert vendor["submit"]["status"] == "check" and vendor["submit"]["verified"] is False


def test_depends_shows_the_reason_and_the_rule_that_would_apply():
    stamp = steps_of("civil-affidavit")["stamp"]
    assert stamp["status"] == "check" and stamp["applicability"] == "depends" and stamp["verified"]
    assert stamp["sources"] and stamp["sources"][0]["url"].startswith("https://punjablaws.gov.pk/")


def test_the_advocate_notice_comes_before_the_form_and_in_the_checklist():
    api = client()
    detail = api.get(f"{BASE}/templates/criminal-complaint").json()
    assert detail["needs_lawyer"] is True and detail["lawyer_notice"] == (
        "This document is usually drafted, signed and filed by an advocate. Use it as a draft and have it reviewed.")
    checklist = api.get(f"{BASE}/templates/criminal-complaint/checklist").json()
    assert checklist["steps"][0]["id"] == "lawyer" and checklist["lawyer_notice"] == detail["lawyer_notice"]
    plain = api.get(f"{BASE}/templates/bank-affidavit").json()
    assert plain["needs_lawyer"] is False and plain["lawyer_notice"] is None


def test_estamp_margin_is_on_by_default_only_where_stamp_paper_is_confirmed():
    def default(template_id):
        return client().get(f"{BASE}/templates/{template_id}").json()["estamp_margin_default"]

    assert default(ID) is True and default("partnership-agreement") is True
    assert default("bank-account-opening-form") is False and default("civil-affidavit") is False


def test_other_provinces_are_not_yet_covered():
    checklist = client().get(f"{BASE}/templates/{ID}/checklist", params={"province": "sindh"}).json()
    assert checklist["covered"] is False and checklist["steps"] == []
    assert checklist["covered_provinces"] == ["punjab"]


# --- paper, preview and the procedure (D-321) ----------------------------------------------------------------------

def detail_of(template_id):
    return client().get(f"{BASE}/templates/{template_id}").json()


@pytest.mark.parametrize("template_id", [t.id for t in REAL.all()])
def test_every_template_says_which_paper_and_how_to_submit(template_id):
    paper = detail_of(template_id)["paper"]
    offered = {o["id"]: (o["width_mm"], o["height_mm"]) for o in paper["options"]}
    assert offered == {"a4": (210, 297), "legal": (215.9, 355.6), "foolscap": (215.9, 342.9)}
    assert paper["recommended"] in offered and paper["advice"]
    # a size is called confirmed only with a source that says so
    if paper["verified"]:
        assert paper["sources"] and all(s["url"].startswith("https://") and s["last_verified"] for s in paper["sources"])
    steps = steps_of(template_id)
    items = steps["procedure"]["items"]
    assert items and all(item.startswith(f"{n}. ") for n, item in enumerate(items, 1))
    sourced = {s["url"] for s in steps["procedure"]["sources"]}
    if not sourced:
        assert all("no official source" in item for item in items)


def test_court_paper_is_foolscap_with_the_rule_it_comes_from():
    paper = detail_of("court-affidavit")["paper"]
    assert paper["recommended"] == "foolscap" and paper["verified"] is True
    assert paper["sources"][0]["url"].startswith("https://lhc.gov.pk/")


@pytest.mark.parametrize("size, width, height", [("a4", 210, 297), ("legal", 215.9, 355.6),
                                                 ("foolscap", 215.9, 342.9)])
def test_the_file_has_the_chosen_page_size(size, width, height):
    response = client().post(f"{BASE}/templates/{ID}/render", json={"values": sample(), "paper_size": size})
    assert response.status_code == 200, response.text
    for section in Document(io.BytesIO(response.content)).sections:
        assert abs(section.page_width.mm - width) < 0.5 and abs(section.page_height.mm - height) < 0.5


def test_an_unknown_paper_size_is_refused():
    for route in ("render", "preview"):
        response = client().post(f"{BASE}/templates/{ID}/{route}", json={"values": sample(), "paper_size": "poster"})
        assert response.status_code == 422
        assert response.json()["detail"]["fields"][0]["field"] == "paper_size"


@pytest.mark.skipif(pdf.find_soffice() is None, reason="LibreOffice not installed")
def test_preview_returns_page_images_and_stores_nothing(tmp_path, monkeypatch):
    pytest.importorskip("pymupdf")
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setattr(pdf, "_base", None)
    response = client().post(f"{BASE}/templates/{ID}/preview",
                             json={"values": {**sample(), "deponent_name": "Zzyzx Qwerty"}, "paper_size": "legal"})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["page_count"] >= 1 and len(body["pages"]) == body["page_count"] and body["paper_size"] == "legal"
    image = base64.b64decode(body["pages"][0])
    assert image[:8] == b"\x89PNG\r\n\x1a\n"
    # the picture has the proportions of the sheet that was asked for
    wide, high = int.from_bytes(image[16:20], "big"), int.from_bytes(image[20:24], "big")
    assert abs(high / wide - 355.6 / 215.9) < 0.01
    assert [p.name for p in tmp_path.iterdir() if not p.name.startswith("lo-base-")] == []


def test_preview_without_libreoffice_is_a_clear_error(monkeypatch):
    monkeypatch.setenv("SOFFICE_PATH", "missing.exe")
    response = client().post(f"{BASE}/templates/{ID}/preview", json={"values": sample()})
    assert response.status_code == 503 and response.json()["detail"]["code"] == "pdf_unavailable"


def test_preview_checks_the_form_like_render_does():
    response = client().post(f"{BASE}/templates/{ID}/preview", json={"values": {"cnic": "SECRET"}})
    assert response.status_code == 422 and "SECRET" not in response.text

def test_openapi_describes_every_documents_endpoint():
    paths = client(token="t").get("/openapi.json").json()["paths"]
    mine = {p: ops for p, ops in paths.items() if p.startswith(BASE)}
    assert set(mine) == {
        f"{BASE}/health", f"{BASE}/categories", f"{BASE}/templates", f"{BASE}/templates/{{template_id}}",
        f"{BASE}/templates/{{template_id}}/render", f"{BASE}/templates/{{template_id}}/checklist",
        f"{BASE}/templates/{{template_id}}/preview", f"{BASE}/assist",
        f"{BASE}/admin/templates", f"{BASE}/admin/templates/{{template_id}}/review",
        f"{BASE}/admin/templates/{{template_id}}"}
    assert all(op.get("summary") for ops in mine.values() for op in ops.values())


def test_a_change_to_the_data_folder_shows_without_a_restart(data):
    api = client(data_dir=data)
    before = len(api.get(f"{BASE}/templates").json())
    shutil.rmtree(next(data.glob(f"templates/*/{ID}")))
    assert len(api.get(f"{BASE}/templates").json()) == before - 1
