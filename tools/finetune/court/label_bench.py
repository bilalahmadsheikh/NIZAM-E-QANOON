"""Asides among the bench turns (docs/FINETUNE-HEARINGS-PLAN.md §8f, D-401).

The courtroom's judge must answer the submission in front of it. Some real bench turns are remarks outside the case
("on a lighter note ..."); trained under an action that says "question it, test it against the record and the law, or
rule on it", they would teach the judge that an aside satisfies that action. The base Qwen4 (no adapter, temperature
0) gives each bench turn one label; the label only decides whether the real turn is kept. No model text is trained.

  ENGAGES    questions, tests, accepts, rejects or rules on what counsel argued; presses on the record, law or facts
  PROCEDURE  directs the hearing: time, order of speakers, documents to produce, adjournment
  ASIDE      outside the case: small talk, a joke, a personal or political comment, courtesies alone

Only ASIDE is dropped (assemble_court.py). A failed call or an unreadable label keeps the turn.

Usage: NQ_URL=http://127.0.0.1:8899 NQ_TOKEN_FILE=... python tools/finetune/court/label_bench.py IN_DIR OUT_DIR
Resumable: labels are cached in OUT_DIR/label_cache.jsonl by the example's qid and the target's sha256.
"""
from __future__ import annotations

import collections
import concurrent.futures as cf
import hashlib
import json
import os
import sys
import threading
import urllib.request
from pathlib import Path

MODEL = os.environ.get("NQ_MODEL", "qwen4-35b-a3b-q4km")
LABELS = ("ENGAGES", "PROCEDURE", "ASIDE")
SYSTEM = (
    "You label one bench turn from a transcript of a Pakistani court hearing (English, Urdu or both; made by speech "
    "recognition, so words may be garbled). Read the last exchanges, then the bench turn. Answer with one word:\n"
    "ENGAGES: the bench questions, tests, accepts, rejects or rules on what counsel argued, or presses counsel on the "
    "record, the law or the facts of the case.\n"
    "PROCEDURE: the bench directs the conduct of the hearing: time, the order of speakers, documents to be produced, "
    "an adjournment, who argues next.\n"
    "ASIDE: a remark outside the case: small talk, a joke, a personal or political comment, praise or courtesies "
    "alone, or commentary unrelated to the argument.\n"
    "Output only ENGAGES, PROCEDURE or ASIDE.")


def key_of(ex: dict) -> str:
    target = json.loads(ex["messages"][2]["content"])["text"]
    return ex["qid"] + ":" + hashlib.sha256(target.encode()).hexdigest()[:16]


def prompt_of(ex: dict) -> str:
    payload = json.loads(ex["messages"][1]["content"])
    who = {"student": "Counsel", "judge": "Bench", "state_counsel": "Counsel"}
    last = "\n".join(f"[{who.get(t['speaker'], t['speaker'])}]: {t['text'][:800]}" for t in payload["transcript"][-3:])
    return f"Last exchanges:\n{last}\n\nBench turn to label:\n{json.loads(ex['messages'][2]['content'])['text']}"


def parse(reply: str | None) -> str | None:
    word = (reply or "").strip().split()[:1]
    word = word[0].strip(".:*").upper() if word else ""
    return word if word in LABELS else None


def ask(url: str, token: str, text: str) -> str:
    body = {"model": MODEL, "temperature": 0, "max_tokens": 8,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]["content"].strip()


def run(src: Path, out: Path, url: str, token: str, workers: int = 4) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cache_path = out / "label_cache.jsonl"
    cache: dict[str, str | None] = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                c = json.loads(line)
                cache[c["key"]] = c["reply"]
    lock = threading.Lock()
    todo: dict[str, str] = {}
    for f in ("train.jsonl", "dev_full.jsonl", "heldout.jsonl", "test.jsonl"):
        for line in (src / f).read_text(encoding="utf-8").splitlines():
            ex = json.loads(line)
            if ex["task"].startswith("court_judge"):
                todo[key_of(ex)] = prompt_of(ex)

    def one(key: str, text: str) -> None:
        try:
            reply = ask(url, token, text)
        except Exception as e:                               # a failed call keeps the turn; counted, not retried
            reply = None
            print("failed", key[:24], type(e).__name__, flush=True)
        with lock:
            cache[key] = reply
            with cache_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n")

    with cf.ThreadPoolExecutor(workers) as pool:
        list(pool.map(lambda kv: one(*kv), [(k, t) for k, t in todo.items() if k not in cache]))
    labels = {k: parse(cache.get(k)) for k in todo}
    (out / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=0), encoding="utf-8")
    stats = dict(collections.Counter(v or "unreadable_kept" for v in labels.values()), turns=len(labels))
    (out / "label_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


if __name__ == "__main__":
    tok = Path(os.environ["NQ_TOKEN_FILE"]).read_text(encoding="utf-8")
    token = json.loads(tok)["token"] if tok.lstrip().startswith("{") else tok.strip()
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2]), os.environ.get("NQ_URL", "http://127.0.0.1:8899"), token)))
