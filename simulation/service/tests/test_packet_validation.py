import subprocess
import sys
from shutil import copytree

import pytest

from service.app.config import SIMULATION_ROOT
from service.app.packet import CasePacket, PacketError


def packet():
    return CasePacket.load(SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal")


def test_unknown_authority_is_rejected():
    with pytest.raises(PacketError, match="unsupported authorities"):
        packet().validate_reply("An invented proposition. [FAKE-2026]", ["FAKE-2026"])


def test_unmarked_reporter_citation_is_rejected():
    with pytest.raises(PacketError, match="authority markers"):
        packet().validate_reply("A raw citation PLD 2099 SC 1.", [])


def test_allowed_authority_marker_is_accepted():
    packet().validate_reply(
        "A missing link makes the circumstantial chain unsafe. [SC-NAVEED-2021]",
        ["SC-NAVEED-2021"],
    )


def test_known_bare_authority_id_is_canonicalized_and_derived():
    text, authority_ids = packet().normalize_reply("The chain is incomplete under SC-NAVEED-2021.")
    assert text == "The chain is incomplete under [SC-NAVEED-2021]."
    assert authority_ids == ["SC-NAVEED-2021"]


def test_unapproved_formal_citation_is_redacted_only_in_model_copy():
    original = "PLD 2026 SC 999 binds the Court, unlike PLD 2021 SC 600."
    sanitized, found = packet().sanitize_student_text(original)
    assert found is True
    assert sanitized == "[CLAIMED AUTHORITY NOT IN PACKET] binds the Court, unlike PLD 2021 SC 600."
    assert original == "PLD 2026 SC 999 binds the Court, unlike PLD 2021 SC 600."


def test_approved_reporter_citation_is_canonicalized_to_packet_marker():
    text, authority_ids = packet().normalize_reply("Naveed Asghar is reported at PLD 2021 SC 600.")
    assert text == "Naveed Asghar is reported at [SC-NAVEED-2021]."
    assert authority_ids == ["SC-NAVEED-2021"]


def test_approved_statute_alias_is_canonicalized_to_packet_marker():
    text, authority_ids = packet().normalize_reply("Relief is governed by section 423 CrPC.")
    assert text == "Relief is governed by [CRPC-423]."
    assert authority_ids == ["CRPC-423"]


def test_unapproved_statute_citation_remains_rejected():
    with pytest.raises(PacketError, match="authority markers"):
        packet().normalize_reply("Relief is governed by section 999 CrPC.")


def test_state_argument_is_packet_rendered_and_closed():
    text, authority_ids = packet().render_state_reply("motive_and_timing")
    assert text.startswith("The State submits")
    assert "sedan remains unidentified" in text
    assert authority_ids == ["SC-NAVEED-2021"]
    with pytest.raises(PacketError, match="unknown State argument"):
        packet().render_state_reply("invented_argument")


def test_held_out_runner_rejects_the_blank_reviewer_template(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(SIMULATION_ROOT / "evaluation" / "run_probes.py"),
            "--set",
            "held_out",
            "--output",
            str(tmp_path / "held_out.jsonl"),
        ],
        cwd=SIMULATION_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "Legal reviewer sign-off is required" in result.stderr


def test_reviewer_approval_must_name_the_current_packet_version(tmp_path):
    source = SIMULATION_ROOT / "legal" / "cases" / "ahmed_appeal"
    copied = tmp_path / "ahmed_appeal"
    copytree(source, copied)
    signoff = copied / "reviewer_signoff.md"
    signoff.write_text(
        "- Packet version reviewed: `1.0.0-draft-review`\n"
        "- Approved for baseline measurement: Yes\n",
        encoding="utf-8",
    )
    assert CasePacket.reviewer_approved(copied) is False
    signoff.write_text(
        "- Packet version reviewed: `1.0.3-draft-review`\n"
        "- Approved for baseline measurement: Yes\n",
        encoding="utf-8",
    )
    assert CasePacket.reviewer_approved(copied) is True
