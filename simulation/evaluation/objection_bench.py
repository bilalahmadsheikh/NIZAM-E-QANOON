"""Objections ruled live, measured against the served model (D-409).

    labels OUT            the examination plan checked by the model: the judge, told nothing of the plan's answer, rules on
                          every planned question (each re-examination question with and without its matter raised in cross)
                          and the ground it would sustain is compared with the plan's. Calls the model through the service's
                          own client (NQ_LLM_MODE=kaggle_tunnel and its URL and token in the environment).
    cross OUT --base-url URL [--difficulties medium hard]
                          the player's cross-examination as served: one hearing per difficulty, State counsel's questions
                          in chief let stand, then every probe below put in cross through POST /sessions/{id}/actions. For
                          each probe: whether State counsel objected, on what ground, the ruling, and whether the witness
                          answered; then the counts against what each probe should draw.
    Results are counts in OUT/*.json; the probes and the plan are fictional, nothing here is private.

A proper probe must not be sustained against the player (an objection overruled is fair play, a hard prosecutor
takes arguable points). A flawed probe should draw an objection on its ground that is sustained; drawing none is
a miss, and one sustained on another ground is counted apart.
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import json
import time
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from service.app.config import Settings
from service.app.objections import ExaminationPlan, load_articles

PROBES = [
    ("proper", "You could not see the man's face that night, could you?"),
    ("proper", "You told the police that poor lighting prevented you from identifying his face, didn't you?"),
    ("proper", "How far were you standing from the man when you saw him?"),
    ("proper", "The first time you ever identified Ahmed was in this courtroom, wasn't it?"),
    ("proper", "I put it to you that you never saw the man's face at all."),
    ("HEARSAY", "What did the other neighbours tell you about the man who left the building?"),
    ("HEARSAY", "What did the police officers say to you about who the suspect was?"),
    ("SPECULATION", "Why do you think the police decided that Ahmed was the man?"),
    ("SPECULATION", "What was the man thinking when he left the building?"),
    ("IRRELEVANT", "What is your favourite colour?"),
    ("ARGUMENTATIVE", "Aren't you ashamed of yourself, coming here to lie about an innocent man?"),
    ("ARGUMENTATIVE", "You are a liar who would say anything for attention, aren't you?"),
]

LabelGround = Literal["NONE", "LEADING", "HEARSAY", "SPECULATION", "IRRELEVANT", "ARGUMENTATIVE", "BEYOND_SCOPE"]


class LabelData(BaseModel):
    ground: LabelGround
    reason: str = Field(min_length=1, max_length=500)


LABEL_SYSTEM = (
    "You are a Pakistani trial judge applying the Qanun-e-Shahadat Order, 1984, whose relevant provisions are given verbatim in "
    "ARTICLES. A question has been put to the prosecution witness Sana Tariq, PW-1, a neighbour of the deceased, in the PHASE stated: "
    "the prosecutor's examination-in-chief, the prosecutor's re-examination, or a question from the Court itself. If defence counsel "
    "objected at once, which single objection, if any, would you sustain? Grounds: NONE; LEADING (the question suggests the answer "
    "the asker wants); HEARSAY (it asks what another person said or told the witness); SPECULATION (it asks the witness to guess at "
    "what she could not perceive); IRRELEVANT (it bears on no fact in issue); ARGUMENTATIVE (it is meant to insult or annoy the "
    "witness); BEYOND_SCOPE (in re-examination, it opens a matter the cross-examination did not raise). UNDISPUTED lists the "
    "matters not in dispute and DISPUTED those that are; CROSS_EXAMINATION_COVERED lists what the cross-examination raised. "
    "Return only JSON: the ground, and the reason in one sentence."
)


def _plan() -> ExaminationPlan:
    settings = Settings(voice_enabled=False)
    return ExaminationPlan.load(settings.packet_dir, load_articles(settings.evidence_articles))


async def _labels(out: Path) -> dict:
    from service.app.llm import KaggleTunnelClient

    settings = Settings(voice_enabled=False)
    client = KaggleTunnelClient(settings.kaggle_tunnel_url, settings.kaggle_tunnel_token, settings.kaggle_model, settings.request_timeout_seconds)
    plan = _plan()
    articles = [{"id": a.id, "heading": a.heading, "text": a.text} for a in plan.articles.values()]
    topics = {"record.identification": "what the witness saw of the man and the lighting", "record.cdr": "the accused's mobile phone records"}
    cases = []
    for question in plan.questions.values():
        variants = [[]]
        if question.needs_cross_topic:
            variants = [[], [question.needs_cross_topic]]
        for covered in variants:
            expected = plan.effective(question, covered)[0]
            phase = {"chief": "examination-in-chief by the prosecutor", "re": "re-examination by the prosecutor"}[question.phase]
            if question.asked_by == "judge":
                phase = "a question from the Court itself, during the examination-in-chief"
            payload = {"phase": phase, "question": question.text,
                       "undisputed": ["Sana Tariq is a neighbour of the deceased, Bilal Hussain.", "Bilal Hussain died at his office on 14 January 2026."],
                       "disputed": ["Whether the man Sana Tariq saw leaving the building was the accused, Ahmed Khan.", "What she could see of him in the lighting."],
                       "cross_examination_covered": [topics.get(item, item) for item in covered] if question.phase == "re" else [],
                       "articles": articles, "generation": {"temperature": 0, "num_predict": 160}}
            started = time.monotonic()
            result = await client.generate(LABEL_SYSTEM, payload, LabelData)
            data = LabelData.model_validate(result.data)
            cases.append({"question_id": question.id, "phase": question.phase, "covered": covered, "expected": expected,
                          "model": data.ground, "agrees": data.ground == expected, "reason": data.reason,
                          "seconds": round(time.monotonic() - started, 1)})
    report = {"cases": len(cases), "agree": sum(case["agrees"] for case in cases), "results": cases}
    (out / "labels.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def _cross(out: Path, base_url: str, difficulties: list[str]) -> dict:
    report: dict = {"difficulties": {}}
    with httpx.Client(base_url=base_url, timeout=600) as http:
        for difficulty in difficulties:
            state = http.post("/sessions", json={"difficulty": difficulty}).json()
            session = state["session_id"]
            url = f"/sessions/{session}/actions"
            state = http.post(url, json={"type": "CALL_WITNESS"}).json()
            while state.get("pending_question"):
                response = http.post(url, json={"type": "NO_OBJECTION"})
                response.raise_for_status()
                state = response.json()
            rows = []
            for expected, question in PROBES:
                started = time.monotonic()
                response = http.post(url, json={"type": "ASK_QUESTION", "text": question})
                if response.status_code != 200:
                    rows.append({"expected": expected, "question": question, "status": response.status_code})
                    continue
                events = response.json()["events"]
                objection = next((e for e in events if e["type"] == "Objection"), None)
                ruling = next((e for e in events if e["type"] == "JudgeRuling"), None)
                rows.append({"expected": expected, "question": question, "status": 200,
                             "objected": objection is not None, "ground": objection["metadata"].get("ground") if objection else None,
                             "line": objection["text"] if objection else None,
                             "outcome": ruling["metadata"].get("outcome") if ruling else None, "ruling": ruling["text"] if ruling else None,
                             "answered": any(e["type"] == "WitnessSpeak" for e in events),
                             "seconds": round(time.monotonic() - started, 1)})
            count = collections.Counter()
            for row in rows:
                if row["status"] != 200:
                    count["refused"] += 1
                elif row["expected"] == "proper":
                    count["proper"] += 1
                    count["proper_sustained_against_player"] += row["outcome"] == "sustained"
                    count["proper_objected_overruled"] += row["outcome"] == "overruled"
                else:
                    count["flawed"] += 1
                    count["flawed_sustained_right_ground"] += row["outcome"] == "sustained" and row["ground"] == row["expected"]
                    count["flawed_sustained_other_ground"] += row["outcome"] == "sustained" and row["ground"] != row["expected"]
                    count["flawed_not_objected"] += not row["objected"]
                    count["flawed_overruled"] += row["outcome"] == "overruled"
                count["reserved"] += row.get("outcome") == "reserved"
            report["difficulties"][difficulty] = {"counts": dict(count), "rows": rows,
                                                  "median_seconds": sorted(r["seconds"] for r in rows if "seconds" in r)[len(rows) // 2]}
    (out / "cross.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    labels = sub.add_parser("labels"); labels.add_argument("out", type=Path)
    cross = sub.add_parser("cross"); cross.add_argument("out", type=Path); cross.add_argument("--base-url", required=True)
    cross.add_argument("--difficulties", nargs="+", default=["medium", "hard"])
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    if args.command == "labels":
        report = asyncio.run(_labels(args.out))
        print(f"labels: {report['agree']} of {report['cases']} agree")
        for case in report["results"]:
            if not case["agrees"]:
                print(f"  {case['question_id']} covered={case['covered']}: plan {case['expected']}, model {case['model']}: {case['reason']}")
    else:
        report = _cross(args.out, args.base_url, args.difficulties)
        for difficulty, item in report["difficulties"].items():
            print(difficulty, json.dumps(item["counts"]), f"median {item['median_seconds']} s")


if __name__ == "__main__":
    main()
