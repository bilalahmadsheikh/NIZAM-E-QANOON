"""Document factory (L5, docs/06 §9): fill a reviewed template, explain how to execute it.

A *template pack* is a folder under ``data/documents/templates/<category>/<id>/`` holding ``template.docx``
(original wording with ``{{ placeholders }}`` where the blanks were), ``template.json`` (fields, signing areas,
review status) and ``sample.json``. The process data that says how to execute a document (stamp paper, witnesses,
attestation, where to submit) lives beside it in ``data/documents/process`` and ``data/documents/reference``.

Nothing here reads the legal corpus or the database: the layer is files in, bytes out, and it keeps no user data
(INV-2 and INV-3 govern generated *answers*; this factory generates none: the model, if one is ever added, writes
only slots, see docs/L4-INTERFACE-FOR-L5.md).

``DocumentService`` is the one entry point the API uses; every other module is a part of it.
"""
from nizam.domain.documents.service import DocumentService
from nizam.domain.documents.settings import DocumentSettings

__all__ = ["DocumentService", "DocumentSettings"]
