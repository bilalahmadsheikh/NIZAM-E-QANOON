"""Adding, reviewing, replacing and removing templates through /v1/documents/admin/*, on a temporary data folder."""
import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("multipart")
from docx import Document
from fastapi.testclient import TestClient

from nizam.api.library import create_app
from nizam.domain.documents.catalog import Catalog
from nizam.domain.documents import DocumentService, DocumentSettings
from nizam.domain.documents.rendering import render_docx

DATA = Path(__file__).resolve().parents[1] / "data" / "documents"
BASE = "/v1/documents"
TOKEN = "test-token-not-a-secret"
AUTH = {"X-Documents-Admin-Token": TOKEN}
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class FakeRepository:
    def open(self): pass
    def close(self): pass


@pytest.fixture(autouse=True)
def look_every_time(monkeypatch):
    """these tests change template files and look at once; the service looks for a change once a second"""
    monkeypatch.setattr(Catalog, "LOOK_EVERY_S", 0.0)


@pytest.fixture
def data(tmp_path):
    target = tmp_path / "documents"
    shutil.copytree(DATA, target)
    return target


def make_client(data_dir, token=TOKEN, drafts=False, **settings) -> TestClient:
    service = DocumentService(DocumentSettings(data_dir=data_dir, allow_drafts=drafts, admin_token=token, **settings))
    return TestClient(create_app(FakeRepository(), documents=service), raise_server_exceptions=False)


def make_docx(*paragraphs: str) -> bytes:
    document = Document()
    for text in paragraphs:
        document.add_paragraph(text)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


NOTICE = make_docx("NOTICE", "I, {{ sender_name }}, holding CNIC {{ sender_cnic }}, call on {{ recipient_name }}.",
                   "Dated {{ notice_date }}. Mobile {{ sender_mobile }}.")
META = {"title": "Test Legal Notice", "category": "civil_law", "document_kind": "legal_notice",
        "keywords": ["notice", "demand"], "purpose": "A notice used by the tests."}


def upload(api, raw=NOTICE, name="notice.docx", meta=META, replace=False, headers=AUTH):
    return api.post(f"{BASE}/admin/templates", headers=headers,
                    files={"file": (name, raw, DOCX)},
                    data={"metadata": json.dumps(meta) if meta is not None else "", "replace": str(replace).lower()})


def zip_package(**members) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in members.items():
            archive.writestr(name.replace("__", "."), content)
    return buffer.getvalue()


# --- access ------------------------------------------------------------------------------------------------------

def test_management_is_off_without_a_token(data):
    api = make_client(data, token=None)
    assert api.get(f"{BASE}/health").json()["management_enabled"] is False
    assert api.get(f"{BASE}/admin/templates", headers=AUTH).status_code == 404
    assert upload(api).status_code == 404


def test_the_token_is_required_and_compared_exactly(data):
    api = make_client(data)
    assert api.get(f"{BASE}/health").json()["management_enabled"] is True
    assert api.get(f"{BASE}/admin/templates").status_code == 401
    assert api.get(f"{BASE}/admin/templates", headers={"X-Documents-Admin-Token": "wrong"}).status_code == 401
    assert api.get(f"{BASE}/admin/templates", headers={"X-Documents-Admin-Token": TOKEN + "x"}).status_code == 401
    assert upload(api, headers={}).status_code == 401
    assert api.delete(f"{BASE}/admin/templates/general-affidavit").status_code == 401
    assert api.post(f"{BASE}/admin/templates/general-affidavit/review", json={"status": "draft"}).status_code == 401
    ok = api.get(f"{BASE}/admin/templates", headers=AUTH)
    assert ok.status_code == 200 and len(ok.json()) == len(Catalog(DATA).all()) and TOKEN not in ok.text


def test_the_token_never_appears_in_the_openapi_document_or_health(data):
    api = make_client(data)
    assert TOKEN not in api.get("/openapi.json").text and TOKEN not in api.get(f"{BASE}/health").text


# --- upload, review, serve ---------------------------------------------------------------------------------------

def test_a_docx_upload_arrives_as_a_draft_and_is_not_served_until_approved(data):
    api = make_client(data)
    response = upload(api)
    assert response.status_code == 200, response.text
    body = response.json()
    created = body["template"]
    assert created["id"] == "test-legal-notice" and created["status"] == "draft" and created["category"] == "civil_law"
    assert created["field_count"] == 5 and created["licence"] == "unknown" and body["replaced"] is False
    assert created["has_process_data"] is False
    # drafts are not served to citizens
    assert api.get(f"{BASE}/templates/test-legal-notice").status_code == 404
    assert "test-legal-notice" not in [t["id"] for t in api.get(f"{BASE}/templates").json()]
    # approving needs a reviewer's name
    assert api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH,
                    json={"status": "approved"}).status_code == 422
    approved = api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH,
                        json={"status": "approved", "reviewer": "Test Reviewer", "note": "ok"})
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    assert approved.json()["reviewed_by"] == "Test Reviewer" and approved.json()["reviewed_on"]
    detail = api.get(f"{BASE}/templates/test-legal-notice")
    assert detail.status_code == 200
    # fields come from the placeholders, in the order they appear; names hint at the type
    fields = detail.json()["fields"]
    assert [f["key"] for f in fields] == ["sender_name", "sender_cnic", "recipient_name", "notice_date", "sender_mobile"]
    assert [f["type"] for f in fields] == ["text", "cnic", "text", "date", "phone"]
    # and the new template fills and downloads
    values = {"sender_name": "A B", "sender_cnic": "35202-1234567-8", "recipient_name": "C D",
              "notice_date": "2026-02-03", "sender_mobile": "03001234567"}
    filled = api.post(f"{BASE}/templates/test-legal-notice/render", json={"values": values})
    assert filled.status_code == 200
    text = "\n".join(p.text for p in Document(io.BytesIO(filled.content)).paragraphs)
    assert "03-02-2026" in text and "35202-1234567-8" in text and "{{" not in text
    assert "civil_law" in [c["id"] for c in api.get(f"{BASE}/categories").json()]
    # a template with no process data still gives a checklist that says so
    assert api.get(f"{BASE}/templates/test-legal-notice/checklist").json()["covered"] is False


def test_a_new_category_needs_no_code(data):
    api = make_client(data, drafts=True)
    meta = {**META, "category": "freshly_invented_law", "title": "Another Notice"}
    assert upload(api, meta=meta).status_code == 200
    category = next(c for c in api.get(f"{BASE}/categories").json() if c["id"] == "freshly_invented_law")
    assert category["name"] == "Freshly Invented Law" and category["icon"] == "folder" and category["count"] == 1


def test_a_process_profile_can_be_attached_at_upload(data):
    api = make_client(data, drafts=True)
    assert upload(api, meta={**META, "profile": "no-such-profile"}).status_code == 422
    assert api.get(f"{BASE}/templates/test-legal-notice").status_code == 404      # nothing was kept
    assert upload(api, meta={**META, "profile": "nadra"}).status_code == 200
    checklist = api.get(f"{BASE}/templates/test-legal-notice/checklist").json()
    assert checklist["covered"] is True and checklist["steps"]
    assert (data / "process" / "test-legal-notice.yaml").is_file()


def test_uploading_the_same_id_again_needs_replace_and_resets_approval(data):
    api = make_client(data)
    upload(api)
    api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH,
             json={"status": "approved", "reviewer": "R"})
    again = upload(api)
    assert again.status_code == 409 and again.json()["detail"]["code"] == "already_exists"
    changed = make_docx("Changed wording {{ sender_name }}.")
    replaced = upload(api, raw=changed, replace=True)
    assert replaced.status_code == 200 and replaced.json()["replaced"] is True
    assert replaced.json()["template"]["status"] == "draft"                  # an approval covered the old wording
    assert api.get(f"{BASE}/templates/test-legal-notice").status_code == 404
    assert list((data / "_backups").glob("replaced-test-legal-notice-*"))     # the old one is kept


def test_reject_and_return_to_draft(data):
    api = make_client(data, drafts=True)
    upload(api)
    rejected = api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH,
                        json={"status": "rejected", "reviewer": "R", "note": "wrong wording"})
    assert rejected.json()["status"] == "rejected" and rejected.json()["review_note"] == "wrong wording"
    assert api.get(f"{BASE}/templates/test-legal-notice").status_code == 404     # even with drafts allowed
    back = api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH, json={"status": "draft"})
    assert back.json()["status"] == "draft" and back.json()["reviewed_on"] is None
    assert api.get(f"{BASE}/templates/test-legal-notice").status_code == 200
    assert api.post(f"{BASE}/admin/templates/nothing/review", headers=AUTH, json={"status": "draft"}).status_code == 404
    assert api.post(f"{BASE}/admin/templates/test-legal-notice/review", headers=AUTH,
                    json={"status": "maybe"}).status_code == 422


def test_remove_keeps_a_backup_and_the_process_mapping_with_it(data):
    api = make_client(data)
    assert api.delete(f"{BASE}/admin/templates/general-affidavit", headers=AUTH).status_code == 204
    assert not list(data.glob("templates/*/general-affidavit"))
    assert not (data / "process" / "general-affidavit.yaml").exists()
    saved = list((data / "_backups").glob("removed-general-affidavit-*"))
    assert saved and (saved[0] / "template.docx").is_file() and (saved[0] / "process.yaml").is_file()
    assert api.delete(f"{BASE}/admin/templates/general-affidavit", headers=AUTH).status_code == 404
    assert "general-affidavit" not in [t["id"] for t in api.get(f"{BASE}/admin/templates", headers=AUTH).json()]


# --- packages ----------------------------------------------------------------------------------------------------

def package_meta(**changes):
    source = json.loads(next(DATA.glob("templates/affidavits/general-affidavit/template.json")).read_text(encoding="utf-8"))
    return {**source, "id": "zip-affidavit", "title": "Zip Affidavit", **changes}


def test_a_zip_package_is_read_and_can_never_arrive_approved(data):
    api = make_client(data)
    source = next(DATA.glob("templates/affidavits/general-affidavit"))
    meta = package_meta()
    assert meta["review"]["status"] == "approved"
    raw = zip_package(template__docx=(source / "template.docx").read_bytes(), template__json=json.dumps(meta),
                      sample__json=(source / "sample.json").read_text(encoding="utf-8"))
    response = upload(api, raw=raw, name="pack.zip", meta=None)
    assert response.status_code == 200, response.text
    assert response.json()["template"]["status"] == "draft"
    kept = json.loads(next(data.glob("templates/affidavits/zip-affidavit/template.json")).read_text(encoding="utf-8"))
    assert kept["review"]["status"] == "draft" and kept["review"]["reviewed_by"] is None


def test_a_package_that_does_not_declare_its_placeholders_is_refused_with_the_names(data):
    api = make_client(data)
    meta = {**package_meta(), "fields": package_meta()["fields"][:2]}
    source = next(DATA.glob("templates/affidavits/general-affidavit"))
    raw = zip_package(template__docx=(source / "template.docx").read_bytes(), template__json=json.dumps(meta))
    response = upload(api, raw=raw, name="pack.zip", meta=None)
    assert response.status_code == 422 and response.json()["detail"]["code"] == "invalid_package"
    assert any("Placeholders without a field" in f["message"] for f in response.json()["detail"]["fields"])
    assert not list(data.glob("templates/*/zip-affidavit"))


@pytest.mark.parametrize("category", ["../escape", "civil/law", "Civil", "..", "a" * 0])
def test_a_category_cannot_name_a_path(data, category):
    api = make_client(data)
    response = upload(api, meta={**META, "category": category})
    assert response.status_code == 422, response.text
    assert not (data.parent / "escape").exists() and not list(data.rglob("test-legal-notice"))


def test_an_id_is_made_safe_in_a_form_upload_and_refused_in_a_package(data):
    api = make_client(data)
    # a form id is turned into a plain slug, so it cannot name a path
    made = upload(api, meta={**META, "id": "../../x"})
    assert made.status_code == 200 and made.json()["template"]["id"] == "x"
    assert next(data.glob("templates/civil_law/x")).resolve().parent == (data / "templates" / "civil_law").resolve()
    # a package states its own id, which must already be a plain slug
    source = next(DATA.glob("templates/affidavits/general-affidavit"))
    meta = package_meta(id="../x")
    raw = zip_package(template__docx=(source / "template.docx").read_bytes(), template__json=json.dumps(meta))
    refused = upload(api, raw=raw, name="pack.zip", meta=None)
    assert refused.status_code == 422 and refused.json()["detail"]["code"] == "invalid_package"


def test_bad_files_are_refused(data):
    api = make_client(data)
    assert upload(api, raw=b"not a zip at all").json()["detail"]["code"] == "not_a_package"
    assert upload(api, raw=zip_package(readme__txt="hello"), name="x.zip").json()["detail"]["code"] == "not_a_package"
    assert upload(api, meta=None).json()["detail"]["code"] == "metadata_required"
    assert upload(api, meta={"title": "T"}).json()["detail"]["code"] == "metadata_required"
    with_macro = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(NOTICE)) as source, zipfile.ZipFile(with_macro, "w") as target:
        for item in source.infolist():
            target.writestr(item, source.read(item.filename))
        target.writestr("word/vbaProject.bin", b"x")
    assert upload(api, raw=with_macro.getvalue()).json()["detail"]["code"] == "macros_not_allowed"
    linked = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(NOTICE)) as source, zipfile.ZipFile(linked, "w") as target:
        for item in source.infolist():
            target.writestr(item, source.read(item.filename))
        target.writestr("word/_rels/settings.xml.rels",
                        '<Relationships><Relationship Id="r1" TargetMode="External" '
                        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/attachedTemplate" '
                        'Target="http://example.invalid/t.dotm"/></Relationships>')
    assert upload(api, raw=linked.getvalue()).json()["detail"]["code"] == "external_content"
    assert not list(data.glob("templates/civil_law/test-legal-notice"))


def test_a_pattern_that_cannot_compile_is_refused(data):
    fields = [{"key": "name", "label": "Name", "type": "text", "required": True, "validation": {"pattern": "(["}}]
    response = upload(api := make_client(data), raw=make_docx("{{ name }}"), meta={**META, "fields": fields})
    assert response.status_code == 422 and api


def test_oversize_uploads_are_refused(data):
    api = make_client(data, max_upload_bytes=1_000)
    response = upload(api, raw=NOTICE)
    assert response.status_code == 413


def test_template_code_in_an_upload_cannot_reach_python(data):
    api = make_client(data, drafts=True)
    fields = [{"key": "name", "label": "Name", "type": "text", "required": True, "validation": {}}]
    evil = make_docx("{{ name.__class__.__mro__ }} {{ name }}")
    response = upload(api, raw=evil, meta={**META, "fields": fields})
    # the sandbox refuses the attribute, so the template fails its own test fill and is not kept
    assert response.status_code == 422 and response.json()["detail"]["code"] == "render_failed"
    assert not list(data.glob("templates/civil_law/test-legal-notice"))
    # and a user's value is data, not code, in any template that is kept
    safe = make_docx("{{ name }}")
    assert upload(api, raw=safe, meta={**META, "fields": fields}).status_code == 200
    template = next(data.glob("templates/civil_law/test-legal-notice"))
    result = render_docx(template / "template.docx", {"fields": fields, "blank_text": "..."},
                         {"name": "{{ 7*7 }} {% if 1 %}x{% endif %}"})
    assert "{{ 7*7 }} {% if 1 %}x{% endif %}" in "\n".join(p.text for p in Document(io.BytesIO(result)).paragraphs)


def test_uploads_are_not_written_to_the_real_data_folder():
    # the whole file above runs on a temporary copy; the real folder must hold exactly what is committed
    assert not (DATA / "templates" / "civil_law" / "test-legal-notice").exists()
    assert not (DATA / "_backups").exists() and not (DATA / "_incoming").exists() or not list((DATA / "_incoming").iterdir())
