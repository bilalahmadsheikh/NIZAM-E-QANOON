"""Field validation rules for a document form. Messages never repeat what the user typed."""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Mapping

FIELD_TYPES = ("text", "multiline", "number", "date", "cnic", "phone")

DEFAULT_VALIDATION: dict[str, dict] = {
    "text": {"max_length": 200},
    "multiline": {"max_length": 2000},
    "number": {"min": 0},
    "date": {"message": "Enter a date as YYYY-MM-DD."},
    "cnic": {"pattern": r"^\d{5}-\d{7}-\d$", "message": "Use the format 12345-1234567-1."},
    "phone": {"pattern": r"^(\+92|0)[0-9]{9,10}$", "message": "Use a number like 03001234567."},
}

# What an uploaded template may ask of the matcher: a pattern is run against text the user typed.
MAX_PATTERN_LENGTH = 200


def validate_value(field: Mapping[str, Any], value: Any) -> str | None:
    """Return an error message, or None."""
    rules = field.get("validation", {})
    kind = field["type"]
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return "Enter text or a number."
    text = str(value).strip()
    if kind == "date":
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return rules.get("message", "Enter a date as YYYY-MM-DD.")
        try:
            date.fromisoformat(text)
        except ValueError:
            return "This date does not exist."
        return None
    if kind == "number":
        if not re.fullmatch(r"-?\d+(\.\d+)?", text):
            return "Enter digits only."
        number = float(text)
        if "min" in rules and number < rules["min"]:
            return f"Must be at least {rules['min']}."
        if "max" in rules and number > rules["max"]:
            return f"Must be at most {rules['max']}."
        return None
    limit = rules.get("max_length", DEFAULT_VALIDATION.get(kind, {}).get("max_length", 2000))
    if len(text) > limit:
        return f"Use at most {limit} characters."
    pattern = rules.get("pattern")
    if pattern and not re.fullmatch(pattern, text, re.ASCII):
        return rules.get("message", "This is not in the expected format.")
    return None


def validate_values(fields: list[Mapping[str, Any]], values: Mapping[str, Any]) -> list[dict]:
    """Check a whole form. Returns [{field, message}] for every problem."""
    errors = []
    for field in fields:
        value = values.get(field["key"])
        if value is None or str(value).strip() == "":
            if field["required"]:
                errors.append({"field": field["key"], "message": "This field is required."})
            continue
        message = validate_value(field, value)
        if message:
            errors.append({"field": field["key"], "message": message})
    known = {f["key"] for f in fields}
    errors += [{"field": key, "message": "Unknown field."} for key in values if key not in known]
    return errors
