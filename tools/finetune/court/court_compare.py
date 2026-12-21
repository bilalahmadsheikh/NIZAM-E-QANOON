"""court_compare.py : the courtroom adapter against the base, on the live Kaggle session's own /v1/generate (D-404).

  run   OUT --url URL --conn CONN.json [--heldout F] [--test F --test-n N]
        every bench turn (judge tasks; they are in the live /v1/generate shape) is sent twice, base (no adapter) and
        "adapter": "court", back to back, the order alternating; each reply, its digest and its seconds go to OUT
        (one JSON line per turn, appended, so a stopped run resumes). Counsel turns are not served by the adapter
        (D-401) and are skipped.
        --explicit ID --arms SPEC (D-405): any number of arms, each NAME:SCALE[:dry], e.g.
        "base:0,court:1:dry,half:0.5,halfdry:0.5:dry"; every arm sends /v1/generate's exact request with the court
        adapter (llama-server id ID) at SCALE, and ":dry" adds llama.cpp's DRY repetition sampler (DRY below). The
        first arm is the one the others are measured against. --sample-seed and --exclude-from OLD_OUT draw a fresh
        test sample that leaves out turns an earlier run used.
  score OUT [--json RESULT]
        the live bench turn's own checks on each arm (simulation/service/app/main.py generate_reply):
          schema   the reply parses and validates as AgentReplyData (speaker judge/state_counsel, text 1..6000)
          judge    the speaker is "judge"
          unknown  a bracketed [ID] that is not one of the turn's allowed authorities (normalize_reply refuses it: 503)
          bare     a bare legal citation left (PLD year, year SCMR, section N, Article N: normalize_reply refuses it)
          action   "End with one focused question" in mandatory_action and the text does not end with "?" or "؟"
          repeat   share of the reply's word 6-grams found in latest_student_submission (> 0.5 counts as repeating)
          script   the reply's script (Urdu or Latin letters, majority) differs from the hearing judge's real reply
        plus seconds, characters, and chrF (character 3-gram F) against the real judge's reply, for information.
        A turn the live path would fail (schema, unknown, bare) counts once as `fails_live`.
  blind OUT --sheet SHEET.csv [--test F]
        the lawyer's blind sheet: each turn's submission and the two replies as A / B in a seeded order; the key in
        SHEET.csv.key.json.
The hearing set is private (D-401): OUT lives outside git; RESULT holds counts only.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request

SEP = "\n\nReturn JSON only. It must validate against this JSON Schema:\n"
ARMS = ("base", "court")
# DRY ("don't repeat yourself"), llama.cpp's sampler: a token that would extend a sequence already said is penalised
# multiplier * base ^ (length - allowed_length). It runs before the greedy pick, so it acts at temperature 0. The
# values are llama.cpp's defaults (common.h) with the multiplier turned on.
DRY = {"dry_multiplier": 0.8, "dry_base": 1.75, "dry_allowed_length": 2, "dry_penalty_last_n": 64}


def parse_arms(spec: str | None) -> list[tuple[str, float | None, bool]]:
    """NAME:SCALE[:dry],... ; without a spec the D-404 pair (base, court) as before"""
    if not spec:
        return [("base", 0.0, False), ("court", 1.0, False)]
    arms = []
    for item in spec.split(","):
        parts = item.strip().split(":")
        if len(parts) not in (2, 3) or (len(parts) == 3 and parts[2] != "dry"):
            raise SystemExit(f"bad arm {item!r}: NAME:SCALE[:dry]")
        arms.append((parts[0], float(parts[1]), len(parts) == 3))
    if len({a[0] for a in arms}) != len(arms):
        raise SystemExit("arm names repeat")
    return arms


def arms_of(recs: list[dict]) -> list[str]:
    """the arm names in a replies file, the reference arm first (D-404 files hold no list: base, court)"""
    return list(recs[0].get("arms", ARMS))


def bench_turns(path: str) -> list[dict]:
    out = []
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if "judge" not in r["task"]:
            continue
        system_full, user, target = (m["content"] for m in r["messages"])
        i = system_full.rfind(SEP)
        system, schema, payload = system_full[:i], json.loads(system_full[i + len(SEP):]), json.loads(user)
        assert f"{system}{SEP}{json.dumps(schema, ensure_ascii=False)}" == system_full, r["qid"]
        assert json.dumps(payload, ensure_ascii=False) == user, r["qid"]
        out.append(dict(qid=r["qid"], task=r["task"], system=system, schema=schema, payload=payload, target=target))
    return out


def sample(turns: list[dict], n: int, seed: int = 404) -> list[dict]:
    """n turns, each task in proportion to its share (at least one), drawn with a fixed seed"""
    by = collections.defaultdict(list)
    for t in turns:
        by[t["task"]].append(t)
    rng = random.Random(seed)
    picked = []
    for task, ts in sorted(by.items()):
        k = max(1, round(n * len(ts) / len(turns)))
        picked += rng.sample(ts, min(k, len(ts)))
    return picked


def explicit_body(turn: dict, scale: float, adapter_id: int, dry: bool = False) -> dict:
    """the exact llama-server request serve_qwen4.py /v1/generate builds, with the adapter's scale stated: a request
    naming no adapter gets llama-server's start-up list, every adapter at 1.0 (D-404), so the base arm must say 0"""
    return {**(DRY if dry else {}),
            "model": "qwen4-35b-a3b-q4km",
            "messages": [{"role": "system", "content": f"{turn['system']}{SEP}{json.dumps(turn['schema'], ensure_ascii=False)}"},
                         {"role": "user", "content": json.dumps(turn["payload"], ensure_ascii=False)}],
            "temperature": 0,
            "max_tokens": int(turn["payload"].get("generation", {}).get("num_predict", 400)),
            "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "schema": turn["schema"]}},
            "chat_template_kwargs": {"enable_thinking": False},
            "lora": [{"id": adapter_id, "scale": scale}]}


def generate(url: str, token: str, turn: dict, adapter: str | None, explicit: int | None = None,
             scale: float | None = None, dry: bool = False) -> dict:
    if explicit is None:
        body, path = {"system": turn["system"], "payload": turn["payload"], "schema": turn["schema"]}, "/v1/generate"
        if adapter:
            body["adapter"] = adapter
    else:
        scale = (1.0 if adapter else 0.0) if scale is None else scale
        body, path = explicit_body(turn, scale, explicit, dry), "/v1/chat/completions"
    req = urllib.request.Request(f"{url}{path}", json.dumps(body, ensure_ascii=False).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"Bearer {token}"})
    t0 = time.time()
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=900) as resp:
                got = json.loads(resp.read())
            if explicit is not None:
                got = {"content": (got["choices"][0]["message"].get("content") or "").strip(),
                       "digest": f"scale:{body['lora'][0]['scale']}" + (":dry" if dry else ""),
                       "finish": got["choices"][0].get("finish_reason")}
                return dict(content=got["content"], digest=got["digest"], finish=got["finish"],
                            seconds=round(time.time() - t0, 2))
            return dict(content=got["content"], digest=got["digest"], seconds=round(time.time() - t0, 2))
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 409, 422):           # wrong token, adapter not held, bad request: never retried
                raise
            err = f"HTTP {exc.code}"
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            err = repr(exc)[:200]
        time.sleep(10 * (attempt + 1))
    return dict(content=None, error=err, seconds=round(time.time() - t0, 2))


def run(a: argparse.Namespace) -> None:
    token = json.load(open(a.conn))["token"]
    arms = parse_arms(a.arms)
    if a.arms and a.explicit is None:
        raise SystemExit("--arms needs --explicit (the scales are stated per request)")
    names = [n for n, _, _ in arms]
    turns = [dict(t, split="heldout") for t in bench_turns(a.heldout)]
    if a.test:
        used = ({json.loads(l)["qid"] for l in open(a.exclude_from, encoding="utf-8")} if a.exclude_from else set())
        turns += [dict(t, split="test") for t in sample([t for t in bench_turns(a.test) if t["qid"] not in used],
                                                        a.test_n, a.sample_seed)]
    done = {json.loads(l)["qid"] for l in open(a.out, encoding="utf-8")} if os.path.exists(a.out) else set()
    todo = [t for t in turns if t["qid"] not in done]
    print(f"{len(turns)} bench turns x {len(arms)} arms, {len(done)} done, {len(todo)} to run", flush=True)
    for n, t in enumerate(todo):
        k = (len(done) + n) % len(arms)                      # the order rotates, so no arm always runs first
        order = arms[k:] + arms[:k]
        rec = dict(qid=t["qid"], task=t["task"], split=t["split"], arms=names, order=[o[0] for o in order])
        for name, scale, dry in order:
            if a.arms:
                rec[name] = generate(a.url, token, t, None, a.explicit, scale, dry)
            else:
                rec[name] = generate(a.url, token, t, "court" if name == "court" else None, a.explicit)
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(f"{len(done) + n + 1}/{len(turns)} {t['task']} " + " ".join(f"{x} {rec[x]['seconds']}s" for x in names),
              flush=True)


URDU = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]")
BARE = re.compile(r"\b(?:PLD\s+\d{4}|\d{4}\s+SCMR|section\s+\d+[A-Za-z]?|Article\s+\d+[A-Za-z]?)\b", re.I)


def script(text: str) -> str:
    u, l = len(URDU.findall(text)), len(LATIN.findall(text))
    return "none" if u + l == 0 else ("urdu" if u > l else "latin")


def grams(text: str, n: int) -> list[tuple]:
    w = re.findall(r"\w+", text.lower())
    return [tuple(w[i:i + n]) for i in range(len(w) - n + 1)]


def chrf(hyp: str, ref: str, n: int = 3) -> float:
    h = collections.Counter(hyp[i:i + n] for i in range(len(hyp) - n + 1))
    r = collections.Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
    if not h or not r:
        return 0.0
    m = sum((h & r).values())
    p, q = m / sum(h.values()), m / sum(r.values())
    return 0.0 if m == 0 else 2 * p * q / (p + q)


def check(turn: dict, reply: dict) -> dict:
    payload = turn["payload"]
    allowed = {a["id"] if isinstance(a, dict) else a for a in payload.get("allowed_authorities", [])}
    out = dict(seconds=reply.get("seconds"), schema=0, judge=0, unknown=0, bare=0, action=0, repeat=0, script=0,
               error=int(reply.get("content") is None), cut=int(reply.get("finish") == "length"))
    if reply.get("content") is None:
        out.update(schema=1, fails_live=1, chars=0, chrf=0.0)
        return out
    try:
        data = json.loads(reply["content"])
        text = data["text"]
        assert data["speaker"] in ("judge", "state_counsel") and isinstance(text, str) and 1 <= len(text) <= 6000
    except Exception:
        out.update(schema=1, fails_live=1, chars=len(reply["content"]), chrf=0.0)
        return out
    out["judge"] = int(data["speaker"] != "judge")
    out["unknown"] = int(bool(set(re.findall(r"\[([A-Z][A-Z0-9-]+)\]", text)) - allowed))
    out["bare"] = int(bool(BARE.search(re.sub(r"\[[A-Z][A-Z0-9-]+\]", "", text))))
    # the Urdu question mark ؟ closes a question as "?" does (D-405)
    out["action"] = int("End with one focused question" in payload.get("mandatory_action", "")
                        and not text.rstrip().endswith(("?", "\u061f")))
    student = payload.get("latest_student_submission", "") or ""
    g, s = grams(text, 6), set(grams(student, 6))
    out["repeat"] = int(bool(g) and sum(x in s for x in g) / len(g) > 0.5)
    target = json.loads(turn["target"])["text"]
    out["script"] = int(script(text) != script(target))
    out["fails_live"] = int(out["schema"] or out["unknown"] or out["bare"])
    out.update(chars=len(text), chrf=round(chrf(text, target), 4))
    return out


def score(a: argparse.Namespace) -> None:
    turns = {t["qid"]: t for f in (a.heldout, a.test) if f for t in bench_turns(f)}
    recs = [json.loads(l) for l in open(a.out, encoding="utf-8")]
    names = arms_of(recs)
    keys = ("fails_live", "schema", "judge", "unknown", "bare", "action", "repeat", "script", "error", "cut")
    result = {}
    for split in sorted({r["split"] for r in recs}) + ["all"]:
        rs = [r for r in recs if split in ("all", r["split"])]
        res = {"n": len(rs)}
        for arm in names:
            cs = [check(turns[r["qid"]], r[arm]) for r in rs]
            secs = sorted(c["seconds"] for c in cs if c["seconds"] is not None)
            res[arm] = {k: sum(c[k] for c in cs) for k in keys}
            res[arm].update(median_seconds=secs[len(secs) // 2] if secs else None,
                            median_chars=sorted(c["chars"] for c in cs)[len(cs) // 2],
                            mean_chrf=round(sum(c["chrf"] for c in cs) / len(cs), 4))
            by = collections.defaultdict(list)
            for r, c in zip(rs, cs):
                by[r["task"]].append(c)
            res[arm]["by_task"] = {t: {"n": len(v), "fails_live": sum(c["fails_live"] for c in v),
                                       "mean_chrf": round(sum(c["chrf"] for c in v) / len(v), 4),
                                       "median_chars": sorted(c["chars"] for c in v)[len(v) // 2]} for t, v in sorted(by.items())}
        digests = {arm: sorted({r[arm].get("digest") for r in rs if r[arm].get("digest")}) for arm in names}
        res["digests"] = digests
        ref = names[0]
        if len(names) == 2:
            res["identical_text"] = sum(r[ref].get("content") == r[names[1]].get("content") for r in rs)
        else:
            res["identical_text"] = {arm: sum(r[ref].get("content") == r[arm].get("content") for r in rs)
                                     for arm in names[1:]}
        result[split] = res
    print(json.dumps(result, indent=1, ensure_ascii=False))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1, ensure_ascii=False)


def blind(a: argparse.Namespace) -> None:
    """the lawyer's blind sheet (FINETUNE-HEARINGS-PLAN §5.3): per bench turn the student's latest submission and the
    two replies as A and B in a seeded random order, nothing that names the arm; the key goes to its own file"""
    import csv
    turns = {t["qid"]: t for f in (a.heldout, a.test) if f for t in bench_turns(f)}
    rng = random.Random(a.seed)
    rows, key = [], []
    recs = [json.loads(l) for l in open(a.out, encoding="utf-8")]
    pair = tuple(a.pair.split(",")) if a.pair else tuple(arms_of(recs)[:2])
    if len(pair) != 2:
        raise SystemExit("--pair names two arms")
    for r in recs:
        texts = {}
        for arm in pair:
            try:
                texts[arm] = json.loads(r[arm]["content"])["text"]
            except Exception:
                texts[arm] = "(no valid reply)"
        flip = rng.random() < 0.5
        first, second = pair[::-1] if flip else pair
        n = len(rows) + 1
        rows.append({"item": n, "language": r["task"].split("_")[-1], "student_submission":
                     turns[r["qid"]]["payload"].get("latest_student_submission", ""),
                     "reply_A": texts[first], "reply_B": texts[second], "better (A / B / same)": "", "reason": ""})
        key.append({"item": n, "qid": r["qid"], "A": first, "B": second})
    rng.shuffle(order := list(range(len(rows))))
    rows = [dict(rows[i], item=j + 1) for j, i in enumerate(order)]
    key = [dict(key[i], item=j + 1) for j, i in enumerate(order)]
    with open(a.sheet, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(a.sheet + ".key.json", "w", encoding="utf-8") as f:
        json.dump(key, f, indent=1)
    print(f"{len(rows)} items -> {a.sheet} (key beside it)")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("what", choices=("run", "score", "blind"))
    p.add_argument("--sheet")
    p.add_argument("--seed", type=int, default=404)
    p.add_argument("out")
    p.add_argument("--url")
    p.add_argument("--conn")
    p.add_argument("--heldout", default="/mnt/e/nizam-data/finetune/court/court-2/heldout.jsonl")
    p.add_argument("--test")
    p.add_argument("--test-n", type=int, default=64)
    p.add_argument("--json")
    p.add_argument("--explicit", type=int, help="the court adapter's llama-server id: send /v1/generate's exact request "
                   "through /v1/chat/completions with its scale stated (0 base, 1 court)")
    p.add_argument("--arms", help="NAME:SCALE[:dry],... (needs --explicit); the first is the reference")
    p.add_argument("--sample-seed", type=int, default=404)
    p.add_argument("--exclude-from", help="an earlier replies file: its turns are left out of the test sample")
    p.add_argument("--pair", help="blind: the two arms to put side by side (default the first two)")
    a = p.parse_args()
    {"run": run, "score": score, "blind": blind}[a.what](a)


if __name__ == "__main__":
    main()
