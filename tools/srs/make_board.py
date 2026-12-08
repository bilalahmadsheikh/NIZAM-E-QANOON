"""Create the project's GitHub Projects board from the work breakdown in docs/srs/SRS.md (Appendix G).

One card per work package, with its owner, start and end dates, output and decisions, all marked Done; the board is
private and linked to the repository. It needs the GitHub CLI logged in with the project scope:

    gh auth login --scopes project
    python tools/srs/make_board.py            # or --dry-run to print the cards without touching GitHub

Running it twice makes a second board; delete the first by hand on GitHub if that happens.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "docs" / "srs" / "SRS.md"
OWNER = "@me"
REPO = "bilalahmadsheikh/NIZAM-E-QANOON"
TITLE = "Nizam-e-Qanoon: work breakdown"
YEAR = 2026
MONTHS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov",
                                      "Dec"], start=1)}
MEMBERS = ["Bilal", "Wali", "Ammar", "Muzzammil", "All"]


def month_end(month: int) -> int:
    nxt = dt.date(YEAR + (month == 12), month % 12 + 1, 1)
    return (nxt - dt.timedelta(days=1)).day


def dates(text: str) -> tuple[str, str]:
    """'28 to 30 Aug', 'Aug to Sep', '30 Nov to 6 Dec', '9 Dec' -> ISO start and end dates"""
    parts = [p.strip() for p in text.split(" to ")]
    def one(p: str, end: bool, fallback_month: int | None = None) -> dt.date:
        m = re.fullmatch(r"(\d{1,2})?\s*([A-Z][a-z]{2})?", p)
        if not m or not (m.group(1) or m.group(2)):
            raise ValueError(f"unreadable date: {text!r}")
        month = MONTHS[m.group(2)] if m.group(2) else fallback_month
        day = int(m.group(1)) if m.group(1) else (month_end(month) if end else 1)
        return dt.date(YEAR, month, day)
    if len(parts) == 1:
        d = one(parts[0], False)
        return d.isoformat(), one(parts[0], True).isoformat()
    end = one(parts[1], True)
    start = one(parts[0], False, fallback_month=end.month)
    return start.isoformat(), end.isoformat()


def packages() -> list[dict]:
    lines = SRC.read_text(encoding="utf-8").splitlines()
    i = next(k for k, line in enumerate(lines) if line.startswith("| ID | Work package"))
    out = []
    for line in lines[i + 2:]:
        if not line.startswith("|"):
            break
        n, task, owner, when, output, decisions = [c.strip() for c in line.strip().strip("|").split("|")]
        lead = owner.split(" (")[0]
        if lead not in MEMBERS:
            raise ValueError(f"unknown owner {owner!r} in package {n}")
        start, end = dates(when)
        out.append({"n": int(n), "task": task, "owner": owner, "lead": lead, "when": when, "start": start,
                    "end": end, "output": output, "decisions": decisions})
    return out


def gh(*args: str) -> dict | list | str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"gh {' '.join(args[:3])} failed: {r.stderr.strip()}")
    out = r.stdout.strip()
    return json.loads(out) if out.startswith(("{", "[")) else out


def main() -> None:
    cards = packages()
    if "--dry-run" in sys.argv:
        for c in cards:
            print(f"{c['n']:>2}  {c['lead']:<9} {c['start']} .. {c['end']}  {c['task']}")
        return
    proj = gh("project", "create", "--owner", OWNER, "--title", TITLE, "--format", "json")
    num, pid = str(proj["number"]), proj["id"]
    gh("project", "link", num, "--owner", OWNER, "--repo", REPO)
    gh("project", "field-create", num, "--owner", OWNER, "--name", "Owner", "--data-type", "SINGLE_SELECT",
       "--single-select-options", ",".join(MEMBERS))
    for name in ("Start", "End"):
        gh("project", "field-create", num, "--owner", OWNER, "--name", name, "--data-type", "DATE")
    for name in ("Support", "Output", "Decisions"):
        gh("project", "field-create", num, "--owner", OWNER, "--name", name, "--data-type", "TEXT")
    fields = {f["name"]: f for f in gh("project", "field-list", num, "--owner", OWNER, "--format", "json")["fields"]}
    option = lambda field, name: next(o["id"] for o in fields[field]["options"] if o["name"] == name)
    for c in cards:
        body = f"Owner: {c['owner']}\nDates: {c['when']} {YEAR}\nOutput: {c['output']}\nDecisions: {c['decisions']}"
        item = gh("project", "item-create", num, "--owner", OWNER, "--title", f"{c['n']}. {c['task']}",
                  "--body", body, "--format", "json")
        edit = ["project", "item-edit", "--id", item["id"], "--project-id", pid]
        gh(*edit, "--field-id", fields["Status"]["id"], "--single-select-option-id", option("Status", "Done"))
        gh(*edit, "--field-id", fields["Owner"]["id"], "--single-select-option-id", option("Owner", c["lead"]))
        gh(*edit, "--field-id", fields["Start"]["id"], "--date", c["start"])
        gh(*edit, "--field-id", fields["End"]["id"], "--date", c["end"])
        support = c["owner"].partition("(")[2].rstrip(")")
        for name, value in (("Support", support), ("Output", c["output"]), ("Decisions", c["decisions"])):
            if value:
                gh(*edit, "--field-id", fields[name]["id"], "--text", value)
        print(f"card {c['n']} added")
    print(f"board {num} created and linked to {REPO}")


if __name__ == "__main__":
    main()
