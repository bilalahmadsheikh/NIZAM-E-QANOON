"""One error type for the document factory. The API turns it into a response; the message never repeats user input."""
from __future__ import annotations


class DocumentError(Exception):
    def __init__(self, code: str, message: str, fields: list[dict] | None = None, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.fields, self.status = code, message, fields or [], status
