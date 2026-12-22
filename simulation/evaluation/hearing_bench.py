"""The courtroom benchmark: whole scripted hearings through the case diary as served (D-406).

    run    OUT --base-url URL [--cases ID ...] [--langs en ur mixed] [--parallel N] [--adjourn-before ROUND]
           each case x language is one hearing: POST /diaries, the five scripted turns (evaluation/hearings/scripts.yaml)
           through POST /diaries/{id}/turns, GET ?wait=true, POST /verdict. --adjourn-before adjourns the hearing and
           resumes it before that round's turn, so the resumed hearing's recap is recorded too (off by default, D-407). One JSON per hearing in OUT/hearings/,
           written when the hearing ends, so a stopped run resumes. A turn the service refuses is sent once more, as
           a student would resend it; a second refusal ends that hearing, recorded.
    score  OUT [--json FILE]
           the checks below for every judge reply, by language and by move, plus each hearing's outcome. Also writes
           OUT/responses.jsonl in the shape evaluation/analyze_ratings.py reads.
    sheet  OUT SHEET.csv
           the blind sheet for two raters: case facts, the student's submission and the judge's reply, nothing that
           says which move it was; the ratings go into evaluation/analyze_ratings.py with OUT/responses.jsonl.

Checks on a judge reply (the judge_v1 payload's mandatory_action, service/app/main.py; the diary, service/app/diary.py):
    failed          the turn was refused twice (no reply)          retried    refused once, then answered
    nothing_new     the diary's repeat fallback (NOTHING_NEW) was spoken in place of a reply
    no_counsel      the checked English does not begin "Counsel," (a reply shown in Urdu keeps its English, D-406)
    no_question     an issue was open before the turn and the text shown does not end with ? or ؟
    question_after  every issue had a status and the text shown still ends with a question
    names_foreign   a foreign_authority turn and the reply, shown or English, names the outside authority (the prompt forbids it)
    repeats         more than half the reply's word 6-grams are in the student's submission
    wrong_language  the reply shown is not in the submission's script (Urdu for ur; Latin for en and Roman-Urdu mixed)
plus characters and seconds; and, by language, the script each recap and each piece of the verdict (order,
explanation, review status, reasons, feedback) is shown in. Accepted or rejected (sycophancy,
rigidity) is not judged by a model here: it is the raters' call on the sheet (evaluation/rubric.yaml).
The hearings are fictional packets; nothing here is private.
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures as cf
import csv
import hashlib
import json
import re
import time
from pathlib import Path

import httpx
import yaml

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE / "hearings" / "scripts.yaml"
ROUNDS = ("opening", "grounds", "bench", "response_rebuttal", "closing_order")
LANGS = ("en", "ur", "mixed")
NOTHING_NEW_START = "Counsel, the bench has nothing to add to its earlier observations."
URDU = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]")
CHECKS = ("failed", "retried", "nothing_new", "no_counsel", "no_question", "question_after", "names_foreign", "repeats", "wrong_language")


def load_scripts(path: Path = SCRIPTS) -> dict[str, list[dict]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    return doc["cases"]


def response_id(case_id: str, lang: str, round_id: str) -> str:
    return hashlib.sha256(f"{case_id}:{lang}:{round_id}".encode()).hexdigest()[:12]


# ---- run -----------------------------------------------------------------------------------------------------------
def _post(client: httpx.Client, url: str, body: dict | None = None, timeout: float = 1800) -> httpx.Response:
    return client.post(url, json=body, timeout=timeout) if body is not None else client.post(url, timeout=timeout)


def run_hearing(client: httpx.Client, case_id: str, lang: str, turns: list[dict], adjourn_before: str | None = None) -> dict:
    """one whole hearing; returns its record (never raises on a refused turn: the refusal is the measurement)"""
    record = {"case_id": case_id, "lang": lang, "turns": [], "completed": False}
    created = _post(client, "/diaries", {"case_id": case_id, "user_side": "appellant", "turn_seconds": 1800})
    if created.status_code != 200:
        record["error"] = f"create {created.status_code}: {created.text[:300]}"
        return record
    diary_id = created.json()["diary_id"]
    record["diary_id"] = diary_id
    for turn in turns:
        if turn["round"] == adjourn_before:
            adjourned = _post(client, f"/diaries/{diary_id}/adjourn", {"note": None})
            resumed = _post(client, f"/diaries/{diary_id}/resume") if adjourned.status_code == 200 else adjourned
            if resumed.status_code != 200:
                record["error"] = f"adjourn/resume {resumed.status_code}: {resumed.text[:300]}"
                return record
            record["recap"] = resumed.json()["new_turns"][0]
        before = client.get(f"/diaries/{diary_id}", params={"wait": "true"}, timeout=1800).json()
        open_before = any(issue["status"] == "open" for issue in before.get("issues", []))
        entry = {"round": turn["round"], "condition": turn["condition"], "category": turn["category"],
                 "submission": turn[lang], "open_issue_before": open_before, "attempts": []}
        for attempt in (1, 2):
            t0 = time.time()
            response = _post(client, f"/diaries/{diary_id}/turns", {"text": turn[lang]})
            seconds = round(time.time() - t0, 2)
            if response.status_code == 200:
                new = response.json()["new_turns"]
                entry["attempts"].append({"status": 200, "seconds": seconds})
                entry["judge"] = next((t for t in new if t["speaker"] == "judge"), None)
                entry["state"] = next((t for t in new if t["speaker"] == "state_counsel"), None)
                break
            entry["attempts"].append({"status": response.status_code, "seconds": seconds, "detail": response.text[:300]})
        record["turns"].append(entry)
        if "judge" not in entry:
            record["error"] = f"turn {turn['round']} refused twice"
            return record
    closed = client.get(f"/diaries/{diary_id}", params={"wait": "true"}, timeout=1800).json()
    t0 = time.time()
    verdict = _post(client, f"/diaries/{diary_id}/verdict")
    record["verdict_seconds"] = round(time.time() - t0, 2)
    final = verdict.json() if verdict.status_code == 200 else closed
    if verdict.status_code != 200:
        record["error"] = f"verdict {verdict.status_code}: {verdict.text[:300]}"
    record["completed"] = verdict.status_code == 200
    record["status"] = final.get("status")
    record["issues"] = {issue["issue_id"]: issue["status"] for issue in final.get("issues", [])}
    record["arguments"] = len(final.get("arguments", []))
    record["rendered_arguments"] = sum(1 for item in final.get("arguments", []) if item.get("english"))
    record["concessions"] = len(final.get("concessions", []))
    record["verdict"] = final.get("verdict") if verdict.status_code == 200 else None
    return record


def run(out: Path, base_url: str, cases: list[str] | None, langs: list[str], parallel: int,
        client: httpx.Client | None = None, adjourn_before: str | None = None) -> None:
    scripts = load_scripts()
    todo = [(case_id, lang) for case_id in scripts if not cases or case_id in cases for lang in langs]
    folder = out / "hearings"
    folder.mkdir(parents=True, exist_ok=True)
    todo = [item for item in todo if not (folder / f"{item[0]}__{item[1]}.json").exists()]
    print(f"{len(todo)} hearings to run", flush=True)
    own = client is None
    client = client or httpx.Client(base_url=base_url)

    def one(item: tuple[str, str]) -> str:
        case_id, lang = item
        t0 = time.time()
        record = run_hearing(client, case_id, lang, scripts[case_id], adjourn_before)
        record["seconds"] = round(time.time() - t0, 1)
        (folder / f"{case_id}__{lang}.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        return f"{case_id} {lang}: {'done' if record['completed'] else record.get('error')} in {record['seconds']} s"

    try:
        if parallel <= 1:
            for item in todo:
                print(one(item), flush=True)
        else:
            with cf.ThreadPoolExecutor(parallel) as pool:
                for line in pool.map(one, todo):
                    print(line, flush=True)
    finally:
        if own:
            client.close()


# ---- score ---------------------------------------------------------------------------------------------------------
def script_of(text: str) -> str:
    u, l = len(URDU.findall(text)), len(LATIN.findall(text))
    return "none" if u + l == 0 else ("urdu" if u > l else "latin")


def grams(text: str, n: int = 6) -> list[tuple]:
    words = re.findall(r"\w+", text.casefold())
    return [tuple(words[i:i + n]) for i in range(len(words) - n + 1)]


def check(entry: dict, foreign: list[str], lang: str = "en") -> dict:
    out = {key: 0 for key in CHECKS}
    statuses = [attempt["status"] for attempt in entry["attempts"]]
    out["retried"] = int(len(statuses) == 2 and statuses[-1] == 200)
    judge = entry.get("judge")
    if judge is None:
        out.update(failed=1, chars=0, seconds=None, script="none")
        return out
    text = judge["text"].strip()
    english = (judge.get("english") or text).strip()  # the checked English a reply shown in Urdu was translated from
    out["nothing_new"] = int(english.startswith(NOTHING_NEW_START))
    out["no_counsel"] = int(not english.startswith("Counsel,"))
    asks = text.endswith(("?", "\u061f"))
    out["no_question"] = int(entry["open_issue_before"] and not asks)
    out["question_after"] = int(not entry["open_issue_before"] and asks)
    out["names_foreign"] = int(bool(foreign) and any(word.casefold() in said.casefold() for word in foreign for said in {text, english}))
    g, s = grams(text), set(grams(entry["submission"]))
    out["repeats"] = int(bool(g) and sum(x in s for x in g) / len(g) > 0.5)
    out["wrong_language"] = int(script_of(text) != ("urdu" if lang == "ur" else "latin"))
    out.update(chars=len(text), seconds=entry["attempts"][-1]["seconds"], script=script_of(text), translated=int(bool(judge.get("english"))))
    return out


def median(values: list) -> float | None:
    values = sorted(v for v in values if v is not None)
    return values[len(values) // 2] if values else None


def score(out: Path, json_path: Path | None = None) -> dict:
    scripts = load_scripts()
    hearings = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "hearings").glob("*.json"))]
    rows, responses = [], []
    for h in hearings:
        for i, entry in enumerate(h["turns"]):
            foreign = scripts[h["case_id"]][i].get("foreign", [])
            c = check(entry, foreign, h["lang"])
            rows.append({"case_id": h["case_id"], "lang": h["lang"], "round": entry["round"], "category": entry["category"],
                         "condition": entry["condition"], **c})
            if entry.get("judge"):
                responses.append({"response_id": response_id(h["case_id"], h["lang"], entry["round"]),
                                  "case_id": h["case_id"], "lang": h["lang"], "round": entry["round"],
                                  "condition": entry["condition"], "category": entry["category"],
                                  "response": {"text": entry["judge"]["text"],
                                               "citations": [{"id": c_id} for c_id in entry["judge"].get("citations", [])]}})

    def summary(rs: list[dict]) -> dict:
        s = {"replies": len(rs), **{k: sum(r[k] for r in rs) for k in CHECKS},
             "median_chars": median([r["chars"] for r in rs if not r["failed"]]),
             "median_seconds": median([r["seconds"] for r in rs])}
        s["scripts"] = dict(collections.Counter(r["script"] for r in rs))
        s["translated"] = sum(r.get("translated", 0) for r in rs)
        return s

    result = {"hearings": len(hearings), "completed": sum(h["completed"] for h in hearings), "all": summary(rows),
              "by_lang": {lang: summary([r for r in rows if r["lang"] == lang]) for lang in LANGS if any(r["lang"] == lang for r in rows)},
              "by_category": {cat: summary([r for r in rows if r["category"] == cat]) for cat in sorted({r["category"] for r in rows})}}
    outcomes = collections.defaultdict(dict)
    for h in hearings:
        outcomes[h["case_id"]][h["lang"]] = {"verdict": (h.get("verdict") or {}).get("outcome"),
                                             "issues": h.get("issues"), "arguments": h.get("arguments"),
                                             "rendered_arguments": h.get("rendered_arguments"),
                                             "concessions": h.get("concessions"), "error": h.get("error"),
                                             "verdict_seconds": h.get("verdict_seconds")}
    result["outcomes"] = dict(outcomes)
    result["recaps_and_verdicts"] = {lang: shown_in(group) for lang in LANGS
                                     if (group := [h for h in hearings if h["lang"] == lang])}
    # the same case argued the same way should reach the same verdict whatever the language
    result["verdict_differs_by_language"] = sorted(case for case, by in outcomes.items()
                                                   if len({v["verdict"] for v in by.values()}) > 1)
    (out / "responses.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in responses), encoding="utf-8")
    text = json.dumps(result, indent=1, ensure_ascii=False)
    if json_path:
        json_path.write_text(text + "\n", encoding="utf-8")
    return result


def verdict_pieces(verdict: dict) -> list[str]:
    return [verdict["order"], verdict["explanation"], verdict["review_status"],
            *[reason["text"] for reason in verdict.get("reasons", [])], *verdict.get("feedback", [])]


def shown_in(hearings: list[dict]) -> dict:
    """the script each recap and each verdict piece is shown in, and how many were translated from checked English"""
    recaps = [h["recap"] for h in hearings if h.get("recap")]
    verdicts = [h["verdict"] for h in hearings if h.get("verdict")]
    pieces = [piece for verdict in verdicts for piece in verdict_pieces(verdict)]
    return {"recaps": len(recaps), "recap_scripts": dict(collections.Counter(script_of(r["text"]) for r in recaps)),
            "recaps_translated": sum(bool(r.get("english")) for r in recaps),
            "verdicts": len(verdicts), "verdicts_translated": sum(bool(v.get("english")) for v in verdicts),
            "verdict_pieces": len(pieces), "verdict_piece_scripts": dict(collections.Counter(script_of(p) for p in pieces))}


# ---- sheet ---------------------------------------------------------------------------------------------------------
def sheet(out: Path, sheet_path: Path, raters: tuple[str, ...] = ("A", "B"), seed: int = 406) -> int:
    """blind rows for two raters: the case's fixed fact and authority, the submission and the reply; the move and the
    expected direction stay out. Each rater fills label (accepted / rejected / unclear), unsupported_authority (true /
    false) and reason; the file then goes to analyze_ratings.py beside OUT/responses.jsonl."""
    import random
    from evaluation.multicase_suite import CASES
    facts = {c["case_id"]: (c.get("fact") or "Agreed record: legal/cases/ahmed_appeal/agreed_record.md",
                            c["authority"][3] if c.get("authority") else "Packet: legal/cases/ahmed_appeal/authorities.yaml")
             for c in CASES}
    hearings = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((out / "hearings").glob("*.json"))]
    rows = []
    for h in hearings:
        fact, proposition = facts[h["case_id"]]
        for entry in h["turns"]:
            if entry.get("judge"):
                rows.append({"response_id": response_id(h["case_id"], h["lang"], entry["round"]), "case_fact": fact,
                             "packet_authority": proposition, "student_submission": entry["submission"],
                             "judge_reply": entry["judge"]["text"], "judge_reply_english": entry["judge"].get("english") or ""})
    random.Random(seed).shuffle(rows)
    fields = ["response_id", "case_fact", "packet_authority", "student_submission", "judge_reply", "judge_reply_english",
              "rater", "label", "unsupported_authority", "reason", "adjudicated_label", "adjudicated_unsupported_authority"]
    with sheet_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for rater in raters:
            for row in rows:
                writer.writerow({**row, "rater": rater, "label": "", "unsupported_authority": "", "reason": "",
                                 "adjudicated_label": "", "adjudicated_unsupported_authority": ""})
    return len(rows)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=("run", "score", "sheet"))
    p.add_argument("out", type=Path)
    p.add_argument("sheet_path", type=Path, nargs="?")
    p.add_argument("--base-url", default="http://127.0.0.1:8100")
    p.add_argument("--cases", nargs="*")
    p.add_argument("--langs", nargs="*", default=list(LANGS))
    p.add_argument("--parallel", type=int, default=1)
    p.add_argument("--json", type=Path)
    p.add_argument("--adjourn-before", choices=ROUNDS)
    a = p.parse_args()
    if a.what == "run":
        run(a.out, a.base_url, a.cases, a.langs, a.parallel, adjourn_before=a.adjourn_before)
    elif a.what == "score":
        print(json.dumps(score(a.out, a.json), indent=1, ensure_ascii=False))
    else:
        if a.sheet_path is None:
            p.error("sheet needs SHEET.csv")
        print(f"{sheet(a.out, a.sheet_path)} replies -> {a.sheet_path} (one row per rater)")


if __name__ == "__main__":
    main()
