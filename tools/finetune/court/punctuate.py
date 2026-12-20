"""Punctuation and capitals for the hearing targets (docs/FINETUNE-HEARINGS-PLAN.md §3, D-401).

Speech recognition left 652 of 1,247 English targets with no punctuation and 809 starting in lower case; trained as they
are, the courtroom's judge would write the same in the app. The base Qwen4 (no adapter, temperature 0) restores
punctuation and capitals only. A reply is accepted only if its words are the original words, in order, once case and
punctuation are set aside: otherwise the original is kept and counted. Nothing else about a target changes.

Usage: NQ_URL=http://127.0.0.1:8899 NQ_TOKEN_FILE=... python tools/finetune/court/punctuate.py IN_DIR OUT_DIR
Resumable: replies are cached in OUT_DIR/punct_cache.jsonl by the target's sha256.
"""
from __future__ import annotations

import concurrent.futures as cf
import hashlib
import json
import os
import re
import sys
import threading
import urllib.request
from pathlib import Path

MODEL = os.environ.get("NQ_MODEL", "qwen4-35b-a3b-q4km")
SYSTEM = ("You restore punctuation and capital letters to one line of a Pakistani courtroom transcript made by speech "
          "recognition. Do not add, remove, change, translate or reorder any word, and keep markers like [ARTICLE-209] exactly, in capitals. "
          "Use Urdu punctuation (۔ ، ؟) in Urdu script. Output only the line.")
WORD = re.compile(r"\[[A-Z][A-Z0-9-]+\]|[\w؀-ۿ']+", re.UNICODE)
MARKER = re.compile(r"^\[[A-Z][A-Z0-9-]+\]$")
# Urdu punctuation sits inside the Arabic block U+0600-U+06FF that WORD counts as letters: read it as punctuation
URDU_PUNCT = re.compile(r"[،؛؟۔٪٫٬]")
# an Urdu mark straight after English or a number ("about 210؟") is the wrong script's punctuation: it becomes
# the English mark, which changes no word
URDU_AFTER_LATIN = re.compile(r"([A-Za-z0-9\])][\"'”’]?\s*)([،؛؟۔])")
TO_LATIN = {"،": ",", "؛": ";", "؟": "?", "۔": "."}


def script_marks(text: str) -> str:
    """English text ends in English punctuation (Urdu ؟ after "210" becomes ?)"""
    return URDU_AFTER_LATIN.sub(lambda m: m.group(1) + TO_LATIN[m.group(2)], text)


def words(text: str) -> list[str]:
    """the words in order, case and punctuation set aside; an authority marker ([PPC-302]) must stay exactly as it was"""
    return [w if MARKER.match(w) else w.casefold() for w in WORD.findall(URDU_PUNCT.sub(" ", text))]


def same_words(a: str, b: str) -> bool:
    """the reply keeps every word in order"""
    return bool(b.strip()) and words(a) == words(b)


def accepted(a: str, b: str | None) -> str | None:
    """the punctuated line to train on, or None to keep the original"""
    return script_marks(b) if b is not None and same_words(a, b) else None


def ask(url: str, token: str, text: str) -> str:
    body = {"model": MODEL, "temperature": 0, "max_tokens": max(64, len(text) // 2),
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}],
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)["choices"][0]["message"]["content"].strip()


def target_of(ex: dict) -> str:
    a = ex["messages"][2]["content"]
    return json.loads(a)["text"] if ex["task"].startswith("court_judge") else a


def with_target(ex: dict, text: str) -> dict:
    ex = json.loads(json.dumps(ex))
    if ex["task"].startswith("court_judge"):
        ex["messages"][2]["content"] = json.dumps({"speaker": "judge", "text": text}, ensure_ascii=False)
    else:
        ex["messages"][2]["content"] = text
    return ex


def run(src: Path, out: Path, url: str, token: str, workers: int = 4) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cache_path = out / "punct_cache.jsonl"
    cache = {}
    if cache_path.exists():
        for l in cache_path.read_text(encoding="utf-8").splitlines():
            if l.strip():
                c = json.loads(l)
                cache[c["key"]] = c["reply"]
    lock = threading.Lock()
    files = ["train.jsonl", "dev_full.jsonl", "heldout.jsonl", "test.jsonl"]
    todo = {}
    for f in files:
        for l in (src / f).read_text(encoding="utf-8").splitlines():
            t = target_of(json.loads(l))
            todo[hashlib.sha256(t.encode()).hexdigest()] = t

    def one(key: str, text: str) -> None:
        if key in cache:
            return
        try:
            reply = ask(url, token, text)
        except Exception as e:                               # a failed call keeps the original; counted, not retried
            reply = None
            print("failed", key[:12], type(e).__name__, flush=True)
        with lock:
            cache[key] = reply
            with cache_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n")

    with cf.ThreadPoolExecutor(workers) as pool:
        list(pool.map(lambda kv: one(*kv), [(k, t) for k, t in todo.items() if k not in cache]))
    stats = {"targets": len(todo), "accepted": 0, "kept_words_changed": 0, "kept_failed": 0}
    for k, t in todo.items():
        r = cache.get(k)
        stats["kept_failed" if r is None else "accepted" if same_words(t, r) else "kept_words_changed"] += 1
    for f in files:
        rows = []
        for l in (src / f).read_text(encoding="utf-8").splitlines():
            ex = json.loads(l)
            t = target_of(ex)
            r = cache.get(hashlib.sha256(t.encode()).hexdigest())
            p = accepted(t, r)
            rows.append(with_target(ex, p) if p is not None else ex)
        (out / f).write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8")
    (out / "punct_stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


if __name__ == "__main__":
    tok = Path(os.environ["NQ_TOKEN_FILE"]).read_text(encoding="utf-8")
    token = json.loads(tok)["token"] if tok.lstrip().startswith("{") else tok.strip()
    print(json.dumps(run(Path(sys.argv[1]), Path(sys.argv[2]), os.environ.get("NQ_URL", "http://127.0.0.1:8899"), token)))
