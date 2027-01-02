"""Document factory routes (docs/06 §9, docs/07): fill a reviewed template, download it, follow the execution checklist.

    GET    /v1/documents/health                         is it up, how many templates, is PDF possible, is management on
    GET    /v1/documents/categories                     categories with at least one served template
    GET    /v1/documents/templates?category&q           list and search
    GET    /v1/documents/templates/{id}                 form fields, validation rules, printed signing areas
    POST   /v1/documents/templates/{id}/render?format   the filled .docx (or .pdf); nothing is stored or logged
    GET    /v1/documents/templates/{id}/checklist       the steps that apply, each with its source
    POST   /v1/documents/assist                         a document asked for in words, and filled from them (D-462)

    management, off unless NIZAM_DOCUMENTS_ADMIN_TOKEN is set; every call needs the X-Documents-Admin-Token header
    GET    /v1/documents/admin/templates                every template with its review status
    POST   /v1/documents/admin/templates                upload a .docx or .zip package (arrives as a draft)
    POST   /v1/documents/admin/templates/{id}/review    approve, reject or send back to draft
    DELETE /v1/documents/admin/templates/{id}           remove (kept in data/documents/_backups)

Privacy: the service is stateless. Form values build one response and are never stored, logged or echoed in an error
(request validation errors on these routes are rewritten to say where, not what). The library's own routes are
unchanged: this module only adds ``/v1/documents/*`` and two exception handlers whose reach is limited to it.
"""
from __future__ import annotations

import base64
import hmac
import json
import logging
import re
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, FastAPI, File, Form, Header, Query, Request, UploadFile
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr

from nizam.domain.documents import DocumentService, assist
from nizam.domain.documents.catalog import Template, category_name
from nizam.domain.documents.errors import DocumentError

logger = logging.getLogger("nizam.documents")

PREFIX = "/v1/documents"
DOCX_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


# --- response models (the app's Dart models mirror these) ---------------------------------------------------------

class Health(BaseModel):
    status: Literal["ok"] = "ok"
    templates: int = Field(description="Number of templates currently served.")
    allow_drafts: bool = Field(description="True when unreviewed drafts are served (testing only).")
    pdf_available: bool = Field(description="False when LibreOffice is not installed.")
    management_enabled: bool = Field(description="True when an admin token is configured on the server.")


class Category(BaseModel):
    id: str
    name: str = Field(description="Display name made from the folder name, e.g. Banking & Finance.")
    count: int
    icon: str = Field(description="Icon name for the app to map to its own icon set; 'folder' if none is set.")


class TemplateSummary(BaseModel):
    id: str
    category: str
    category_name: str
    title: str
    purpose: str
    language: str
    status: Literal["draft", "approved"]
    document_kind: str = Field(description=(
        "affidavit, declaration_undertaking, agreement, application_or_letter, legal_notice, "
        "petition_or_pleading, complaint or form."))
    needs_lawyer: bool = Field(description="True when an advocate usually drafts, signs or files this document.")


class Validation(BaseModel):
    pattern: str | None = None
    max_length: int | None = None
    min: float | None = None
    max: float | None = None
    message: str | None = None


class TemplateField(BaseModel):
    key: str
    label: str
    type: Literal["text", "multiline", "number", "date", "cnic", "phone"]
    required: bool
    help: str | None = None
    validation: Validation


class Execution(BaseModel):
    """Signing areas as printed on the form. Legal requirements are in the checklist."""
    signature_lines: int
    thumb_impression_space: bool
    witness_spaces: int
    attestation_block_printed: bool


class SourceInfo(BaseModel):
    origin: str
    licence: str


class PaperSize(BaseModel):
    id: str
    label: str
    width_mm: float
    height_mm: float


class PaperSource(BaseModel):
    url: str
    source_type: str | None = None
    last_verified: str | None = None
    note: str | None = None


class Paper(BaseModel):
    recommended: str
    verified: bool = Field(description="True only when an official source states this size for this use.")
    advice: str
    sources: list[PaperSource]
    options: list[PaperSize]


class Preview(BaseModel):
    pages: list[str] = Field(description="The first pages as base64 PNG images.")
    page_count: int
    paper_size: str | None


class TemplateDetail(TemplateSummary):
    paper: Paper | None = Field(None, description="Which paper to print on; null if the server has no paper data.")
    keywords: list[str]
    fields: list[TemplateField]
    execution: Execution
    estamp_top_margin_mm: float
    estamp_margin_default: bool = Field(description=(
        "True only where stamp paper is confirmed as required, so the app can turn on the e-stamp top margin "
        "by default."))
    needs_lawyer_reason: str | None = None
    lawyer_notice: str | None = Field(None, description=(
        "Notice to show before the form when needs_lawyer is true; null otherwise."))
    source: SourceInfo


class RenderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"examples": [{
        "values": {"deponent_name": "Ayesha Khan", "cnic": "35202-1234567-8", "signing_date": "2026-11-28"},
        "estamp_margin": True,
    }]})

    values: dict[str, StrictStr | StrictInt | StrictFloat | None] = Field(
        description="Field key to value. Dates are YYYY-MM-DD. Leave optional fields out to print a dotted line.",
        max_length=200)
    estamp_margin: bool = Field(False, description="Leave room at the top of page 1 for the e-stamp header.")
    top_margin_mm: float | None = Field(None, ge=0, le=200,
                                        description="Override the height of that room, in millimetres.")
    paper_size: str | None = Field(None, max_length=20, description=(
        "a4, legal or foolscap (see the template's paper options). Left out, the template's own A4 layout is used."))


class ChecklistSource(BaseModel):
    url: str
    source_type: str | None = Field(None, description="government, court, regulator, law_firm or news.")
    last_verified: str | None
    note: str | None = None


class ChecklistLink(BaseModel):
    label: str
    url: str
    official: bool


class ChecklistStep(BaseModel):
    order: int
    id: str
    title: str
    detail: str
    status: Literal["info", "sourced", "unconfirmed", "check"] = Field(description=(
        "info: general advice. sourced: a fact with a source. unconfirmed: not known. "
        "check: 'Check with the office or an advocate'."))
    applicability: Literal["required", "not_required", "depends", "unknown"] | None = Field(
        None, description="Whether this execution step applies; null for steps that always apply.")
    verified: bool = Field(True, description=(
        "False when the step rests on a starting guess for the document kind, not a sourced answer."))
    items: list[str]
    links: list[ChecklistLink]
    sources: list[ChecklistSource]


class Checklist(BaseModel):
    template_id: str
    province: str
    needs_lawyer: bool
    lawyer_notice: str | None = None
    covered: bool = Field(description="False when there is no process data for this province.")
    covered_provinces: list[str]
    steps: list[ChecklistStep]
    open_questions: list[str]


class AssistRequest(BaseModel):
    """One message to the document assistant. The server keeps nothing between two of them: the caller sends back what the
    last reply held."""
    model_config = ConfigDict(extra="forbid")
    message: str = Field("", max_length=assist.MAX_MESSAGE)
    template_id: str | None = Field(None, max_length=120, description="The chosen document; left out until one is chosen.")
    values: dict[str, StrictStr] = Field({}, max_length=200, description="What the form holds so far, as the last reply gave it.")
    asked: list[str] = Field([], max_length=10, description="The fields the last reply asked for.")
    skipped: list[str] = Field([], max_length=200, description="Required fields the person has passed over.")


class AssistField(BaseModel):
    key: str
    label: str
    type: Literal["text", "multiline", "number", "date", "cnic", "phone"]
    required: bool
    help: str | None = None


class AssistFilled(AssistField):
    value: str
    check: bool = Field(False, description="True when it was read out of a longer message, so the person should look at it.")


class AssistProblem(BaseModel):
    field: str
    label: str
    message: str


class AssistReply(BaseModel):
    status: Literal["question", "choose", "nothing", "elsewhere", "collect", "ready"] = Field(description=(
        "question: no document was asked for (answer it as a question about the law; `templates` are the papers it touches). "
        "choose: pick one of `templates`. nothing: no document here fits. elsewhere: the paper that fits is written for one "
        "area's law and the message names another area (`before` says so), so it is not begun. collect: `ask` holds the next details. "
        "ready: every required detail is there, or was passed over (`skipped`)."))
    templates: list[TemplateSummary] = []
    template: TemplateSummary | None = None
    lawyer_notice: str | None = None
    before: str | None = Field(None, description="What is known about the office's own requirement, said before any detail is asked for.")
    values: dict[str, str] = {}
    filled: list[AssistFilled] = []
    ask: list[AssistField] = []
    problems: list[AssistProblem] = []
    skipped: list[str] = []
    left: int = Field(0, description="How many required details are still missing.")
    optional: list[AssistField] = Field([], description="Details the form can also hold, not yet given.")
    read_by: Literal["rules", "model"] = "rules"


class AdminTemplate(TemplateSummary):
    status: str                                      # draft, approved or rejected
    reviewed_by: str | None = None
    reviewed_on: str | None = None
    review_note: str | None = None
    origin: str
    licence: str
    field_count: int
    has_process_data: bool = Field(description="True when a process mapping exists, so a checklist can be built.")


class UploadResult(BaseModel):
    template: AdminTemplate
    warnings: list[str]
    replaced: bool


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["draft", "approved", "rejected"]
    reviewer: str | None = Field(None, max_length=120, description="Who is approving. Required to approve.")
    note: str | None = Field(None, max_length=500)


class FieldError(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    fields: list[FieldError] = []


class ErrorResponse(BaseModel):
    detail: ErrorBody


ERRORS = {code: {"model": ErrorResponse} for code in (401, 404, 409, 411, 413, 422, 503)}


# --- helpers ---------------------------------------------------------------------------------------------------------

def _error(status: int, code: str, message: str, fields: list[dict] | None = None) -> JSONResponse:
    # The host app's own error key is "detail"; the object inside carries the code and per-field messages.
    return JSONResponse({"detail": {"code": code, "message": message, "fields": fields or []}},
                        status_code=status, headers={"Cache-Control": "no-store"})


def _summary(template: Template) -> dict:
    meta = template.meta
    return {"id": meta["id"], "category": meta["category"], "category_name": category_name(meta["category"]),
            "title": meta["title"], "purpose": meta["purpose"], "language": meta["language"],
            "status": template.status, "document_kind": template.document_kind,
            "needs_lawyer": template.needs_lawyer}


def _admin_view(service: DocumentService, template: Template) -> dict:
    meta = template.meta
    review = meta["review"]
    return {**_summary(template), "reviewed_by": review.get("reviewed_by"), "reviewed_on": review.get("reviewed_on"),
            "review_note": review.get("note"), "origin": meta["source"]["origin"], "licence": meta["source"]["licence"],
            "field_count": len(meta["fields"]),
            "has_process_data": (service.settings.data_dir / "process" / f"{template.id}.yaml").is_file()}


def _body_limit(limit):
    """Refuse a body announced as larger than ``limit()`` before reading it; a body with no length is refused too."""
    async def check(request: Request) -> None:
        length = request.headers.get("content-length")
        if length is None or not length.isdigit():
            raise DocumentError("length_required", "Send a Content-Length header.", status=411)
        if int(length) > limit():
            raise DocumentError("too_large", "The request is too large.", status=413)
    return check


def _details_reader():
    """reads several details out of one message with the writer's base model, or None while it is down: the assistant then
    asks for one detail at a time, which needs no model"""
    from nizam.api.answers import writer
    from nizam.inference import liveness
    provider = writer(base=True)
    if provider is None or liveness.down("writer") is not None:
        return None
    from nizam.generation.form_values import read_values
    return lambda fields, message, have: read_values(fields, message, have, provider)


def assist_reply(service: DocumentService, body: AssistRequest, reader_fn=_details_reader, today: date | None = None) -> AssistReply:
    today = today or datetime.now(ZoneInfo("Asia/Karachi")).date()
    served = service.served()
    if body.template_id is None:
        if not assist.asks_for_document(body.message):
            return AssistReply(status="question", templates=[_summary(t) for t in assist.related(served, body.message)])
        found = assist.match(served, body.message)
        if not found.clear:
            return AssistReply(status="choose" if found.templates else "nothing", templates=[_summary(t) for t in found.templates])
        template = found.templates[0]
        other = assist.elsewhere(template, body.message)
        if other:                                       # D-473: a Karachi flat was given the Punjab agreement
            return AssistReply(status="elsewhere", template=_summary(template), before=other)
    else:
        template = service.get(body.template_id)
    fields = template.meta["fields"]
    keys = {f["key"] for f in fields}
    have = {k: v for k, v in body.values.items() if k in keys and v.strip()}
    started = body.template_id is None or not (have or body.asked)
    if not started and re.search(r"[?؟]\s*$", body.message):       # "what is an oath commissioner?" while the form is open
        return AssistReply(status="question", template=_summary(template), values=have)
    reader = reader_fn() if body.message.strip() else None
    got = assist.take(fields, body.message, have, [] if started else body.asked, today,
                      (lambda fs, m: reader(fs, m, have)) if reader else None)
    have.update(got.values)
    if started:
        have = {**assist.dated_today(fields, have, today), **have}
    skipped = [k for k in dict.fromkeys([*body.skipped, *got.skipped]) if k in keys and k not in have]
    with_model = reader is not None or (not body.message.strip() and reader_fn() is not None)
    ask = [f for f in fields if f["key"] in got.problems] or assist.next_asked(fields, have, skipped, with_model)

    def shape(f) -> dict:
        return {"key": f["key"], "label": f["label"], "type": f["type"], "required": f["required"], "help": f.get("help")}
    left = [f for f in fields if f["required"] and f["key"] not in have]
    return AssistReply(
        status="collect" if ask else "ready", template=_summary(template), lawyer_notice=template.lawyer_notice,
        templates=[_summary(t) for t in found.templates[1:]] if body.template_id is None else [],
        before=service.before_you_start(template) if started else None,
        values=have, filled=[{**shape(f), "value": have[f["key"]], "check": f["key"] in got.check} for f in fields if f["key"] in have],
        ask=[shape(f) for f in ask], skipped=skipped, left=len(left), read_by=got.read_by,
        problems=[{"field": f["key"], "label": f["label"], "message": got.problems[f["key"]]} for f in fields if f["key"] in got.problems],
        optional=[shape(f) for f in fields if not f["required"] and f["key"] not in have])


def register(app: FastAPI, service: DocumentService | None = None) -> DocumentService:
    """Add the document routes to ``app``. ``service`` is injectable so a test can point at its own data folder."""
    service = service or DocumentService()
    app.state.documents = service

    @app.exception_handler(DocumentError)
    async def document_error(request: Request, error: DocumentError):
        return _error(error.status, error.code, error.message, error.fields)

    previous = app.exception_handlers.get(RequestValidationError)

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        if not request.url.path.startswith(PREFIX):
            return await (previous or request_validation_exception_handler)(request, error)
        # Only where and why: pydantic's "input" would echo what the user typed.
        fields = [{"field": ".".join(str(p) for p in e["loc"][1:3]) or "body", "message": e["msg"]}
                  for e in error.errors()]
        return _error(422, "invalid_request", "The request is not valid.", fields)

    router = APIRouter(prefix=PREFIX, responses=ERRORS)

    def authorised(x_documents_admin_token: str | None = Header(None)) -> None:
        token = service.settings.admin_token
        if not token:
            raise DocumentError("management_disabled", "Template management is not enabled on this server.", status=404)
        if not x_documents_admin_token or not hmac.compare_digest(x_documents_admin_token.encode(), token.encode()):
            raise DocumentError("unauthorised", "The management token is missing or wrong.", status=401)

    @router.get("/health", response_model=Health, tags=["documents"], summary="Is the document service up?")
    def health():
        return Health(templates=len(service.served()), allow_drafts=service.settings.allow_drafts,
                      pdf_available=service.pdf_available, management_enabled=service.settings.management_enabled)

    @router.get("/categories", response_model=list[Category], tags=["documents"],
                summary="Categories that have at least one served template")
    def categories():
        return service.categories()

    @router.get("/templates", response_model=list[TemplateSummary], tags=["documents"],
                summary="List and search templates")
    def templates(
        category: str | None = Query(None, max_length=80, description="Category id from /categories."),
        q: str | None = Query(None, max_length=100, description=(
            "Words to find in the title, purpose, situation keywords, category name and kind of document, across "
            "all categories unless one is given. Every word must match.")),
    ):
        return [_summary(t) for t in service.search(category, q)]

    @router.get("/templates/{template_id}", response_model=TemplateDetail, tags=["documents"],
                summary="Form fields, validation rules and printed signing areas")
    def template_detail(template_id: str):
        template = service.get(template_id)
        meta = template.meta
        return {**_summary(template), "keywords": meta["keywords"], "fields": meta["fields"],
                "execution": meta["execution"],
                "estamp_top_margin_mm": meta["layout"]["estamp_top_margin_mm"],
                "estamp_margin_default": service.process.stamp_default_margin(template, "punjab"),
                "paper": service.process.paper(template, "punjab"),
                "needs_lawyer_reason": meta.get("needs_lawyer_reason"), "lawyer_notice": template.lawyer_notice,
                "source": {"origin": meta["source"]["origin"], "licence": meta["source"]["licence"]}}

    @router.post(
        "/templates/{template_id}/render", tags=["documents"], summary="Fill a template and download it",
        description="Returns the filled Word file, or a PDF with ?format=pdf. Values are used only to build the "
                    "response: nothing is stored or logged.",
        response_class=Response, responses={200: {"content": {DOCX_TYPE: {}, "application/pdf": {}}}},
        dependencies=[Depends(_body_limit(lambda: service.settings.max_body_bytes))],
    )
    def render(template_id: str, body: RenderRequest,
               format: Literal["docx", "pdf"] = Query("docx", description="docx (default) or pdf.")):
        template = service.get(template_id)
        data, media_type = service.render(template, body.values, format, body.estamp_margin, body.top_margin_mm,
                                          body.paper_size)
        return Response(data, media_type=media_type, headers={
            "Content-Disposition": f'attachment; filename="{template.id}.{format}"', "Cache-Control": "no-store"})

    @router.post(
        "/templates/{template_id}/preview", tags=["documents"], summary="See the filled document before downloading",
        description="Returns the pages as images. Needs LibreOffice on the server. Nothing is stored or logged.",
        response_model=Preview, dependencies=[Depends(_body_limit(lambda: service.settings.max_body_bytes))],
    )
    def preview(template_id: str, body: RenderRequest, response: Response):
        template = service.get(template_id)
        pages, count = service.preview(template, body.values, body.estamp_margin, body.top_margin_mm,
                                       body.paper_size)
        response.headers["Cache-Control"] = "no-store"
        return Preview(pages=[base64.b64encode(p).decode("ascii") for p in pages], page_count=count,
                       paper_size=body.paper_size)

    @router.get("/templates/{template_id}/checklist", response_model=Checklist, tags=["documents"],
                summary="Ordered steps after filling the form, with sources")
    def checklist(template_id: str,
                  province: str = Query("punjab", pattern="^[a-z-]{2,40}$", description="Province id, e.g. punjab.")):
        return service.checklist(service.get(template_id), province)

    @router.post(
        "/assist", response_model=AssistReply, tags=["documents"], summary="Ask for a document in words, and fill it from them",
        description="Says whether the message asks for a document and which, reads the details it gives, and asks for the "
                    "next ones. Stateless: nothing is stored or logged; CNIC and phone numbers are not sent to the model.",
        dependencies=[Depends(_body_limit(lambda: service.settings.max_body_bytes))],
    )
    def assist_route(body: AssistRequest, response: Response):
        response.headers["Cache-Control"] = "no-store"
        return assist_reply(service, body)

    # -- management ---------------------------------------------------------------------------------------------

    @router.get("/admin/templates", response_model=list[AdminTemplate], tags=["management"],
                summary="Every template with its review status", dependencies=[Depends(authorised)])
    def admin_list():
        return [_admin_view(service, t) for t in service.all_templates()]

    try:
        import multipart  # noqa: F401  (python-multipart: needed to read an upload)
        uploads = True
    except ImportError:                                           # the rest of the app must not fail for this
        logger.warning("python-multipart is not installed: template upload is disabled")
        uploads = False

    if uploads:
        @router.post("/admin/templates", response_model=UploadResult, tags=["management"],
                     summary="Upload a template (.docx or .zip package); it arrives as a draft",
                     description=(
                         "A bare .docx needs ``metadata`` (JSON: title, category, optional id, purpose, document_kind, "
                         "keywords, needs_lawyer, origin, licence, profile). A .zip holds template.docx and "
                         "template.json (and optionally sample.json and process.yaml). Nothing uploaded is approved: "
                         "review it, then approve it with the review route."),
                     dependencies=[Depends(authorised),
                                   Depends(_body_limit(lambda: service.settings.max_upload_bytes + 20_000))])
        def admin_upload(file: UploadFile = File(...), metadata: str | None = Form(None, max_length=20_000),
                         replace: bool = Form(False)):
            limit = service.settings.max_upload_bytes
            raw = file.file.read(limit + 1)
            if len(raw) > limit:
                raise DocumentError("too_large", "The file is too large.", status=413)
            try:
                form = json.loads(metadata) if metadata else {}
            except ValueError:
                raise DocumentError("invalid_json", "metadata is not valid JSON.") from None
            if not isinstance(form, dict):
                raise DocumentError("invalid_json", "metadata must be a JSON object.")
            package = service.read_upload(raw, file.filename or "upload", form)
            existed = any(t.id == package.meta["id"] for t in service.all_templates())
            template = service.install(package, replace)
            return {"template": _admin_view(service, template), "warnings": package.warnings,
                    "replaced": existed and replace}

    @router.post("/admin/templates/{template_id}/review", response_model=AdminTemplate, tags=["management"],
                 summary="Approve, reject or send a template back to draft", dependencies=[Depends(authorised)])
    def admin_review(template_id: str, body: ReviewRequest):
        return _admin_view(service, service.review(template_id, body.status, body.reviewer, body.note))

    @router.delete("/admin/templates/{template_id}", status_code=204, tags=["management"],
                   summary="Remove a template (kept in data/documents/_backups)", dependencies=[Depends(authorised)])
    def admin_remove(template_id: str):
        service.remove(template_id)
        return Response(status_code=204)

    app.include_router(router)
    return service
