"""D-467: the courtroom's log keeps nobody's words (docs/11 §3)."""

import json

from pydantic import BaseModel, ValidationError

from service.app.monitoring import ExecutionMonitor

SAID = "Did your husband strike you on the night of the fourteenth of March before the neighbours came?"


class _Reply(BaseModel):
    answerable: bool


def test_what_was_said_in_court_never_reaches_the_log(tmp_path):
    monitor = ExecutionMonitor(tmp_path)
    try:
        _Reply.model_validate({"answerable": SAID})
    except ValidationError as exc:
        error = f"ValidationError: {exc}"
    assert "neighbours came" in error  # the checker's own message quotes it
    monitor.record("trial.witness.retrieval.completed", session_id="s", question=SAID, offered=3)
    monitor.record("trial.witness.record_support.completed", supported=False, explanation=f"The account does not say: {SAID}")
    monitor.record("trial.witness.generation.failed", error=error)
    monitor.record("trial.witness.generation.retrying", violation=f'The reply "{SAID}" cites nothing')
    written = monitor.path.read_text(encoding="utf-8")
    assert "husband" not in written and "neighbours" not in written
    entries = [json.loads(line) for line in written.splitlines()]
    assert entries[1]["question_length"] == len(SAID) and entries[1]["offered"] == 3
    assert "answerable" in entries[3]["error"] and "ValidationError" in entries[3]["error"]  # still says what failed and where
    assert entries[4]["violation"] == "The reply [not kept] cites nothing"


def test_a_short_reason_is_kept_as_it_is(tmp_path):
    monitor = ExecutionMonitor(tmp_path)
    monitor.record("trial.action.rejected", reason="The action 'object' is not available now")
    assert json.loads(monitor.path.read_text(encoding="utf-8").splitlines()[-1])["reason"] == "The action 'object' is not available now"
