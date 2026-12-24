"""End-to-end check of every API route that does not need the writer (first run 23 Dec 2026, docs/E2E-CHECK-2026-12-23.md).

Run while the GPU retrieval service is up and the writer is not (or is): law search with the 8B encoder and reranker,
the citation fast path, judgment search, the law library, judgments, documents; and the writer's routes are asked once
to show they report the models down rather than falling back (D-364). Standard library only.

    python tools/e2e/check_no_writer.py http://<WSL-IP>:8080 E:/nizam-data/e2e/<stamp>

Writes calls.jsonl (one line per request: group, name, status, milliseconds, what came back, the expectation and
whether it held) and summary.json. A failed expectation is reported, never retried.
"""
from __future__ import annotations

import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip("/")
OUT = pathlib.Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
LOG = (OUT / "calls.jsonl").open("w", encoding="utf-8")
ROWS: list[dict] = []


def call(group, name, method, path, body=None, params=None, timeout=300):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status, raw, ctype = r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        status, raw, ctype = e.code, e.read(), e.headers.get("Content-Type", "")
    except Exception as e:  # noqa: BLE001 - recorded as the outcome
        status, raw, ctype = 0, repr(e).encode(), "text/plain"
    ms = round((time.perf_counter() - t) * 1000)
    payload = None
    if "json" in ctype:
        try:
            payload = json.loads(raw)
        except ValueError:
            payload = None
    return status, ms, payload, raw, ctype


def record(group, name, method, path, status, ms, got, expect, ok, params=None, body=None):
    row = {"group": group, "name": name, "method": method, "path": path, "params": params, "body": body,
           "status": status, "ms": ms, "got": got, "expect": expect, "ok": bool(ok)}
    ROWS.append(row)
    LOG.write(json.dumps(row, ensure_ascii=False) + "\n")
    LOG.flush()
    print(f"{'PASS' if ok else 'FAIL'} {group:10} {name:45} {status} {ms:>6} ms  {str(got)[:110]}")


def top(results, n=5):
    return [f"{h.get('citation') or ''} | {h.get('law') or ''}" for h in (results or [])[:n]]


# ---------------------------------------------------------------- law search on the GPU models (POST /v1/search)
SEARCH = [
    # name, body, expectation: a substring that must appear in one of the top five "citation | law" lines
    ("citizen: punishment for murder", {"q": "what is the punishment for murder"}, "302"),
    ("citizen: locked out by landlord, Punjab", {"q": "my landlord locked me out of my rented house", "territory": "punjab"}, "Rented Premises"),
    ("citizen: tenant eviction, Sindh", {"q": "can my landlord evict me without notice", "territory": "sindh"}, "Rented Premises"),
    ("citizen: cheque bounced", {"q": "someone gave me a cheque that bounced"}, "489-F"),
    ("citizen: pre-arrest bail", {"q": "how to get pre-arrest bail"}, "498"),
    ("roman urdu: talaq procedure", {"q": "talaq ka tareeqa kya hai"}, "Muslim Family Laws"),
    ("roman urdu: khula", {"q": "biwi khula kaise le sakti hai"}, "Dissolution of Muslim Marriages"),
    ("urdu: pre-arrest bail", {"q": "ضمانت قبل از گرفتاری کیسے ملتی ہے"}, "498"),
    ("urdu: dower", {"q": "حق مہر ادا نہ کرنے پر بیوی کیا کر سکتی ہے"}, "Family"),
    ("professional: harassment at workplace", {"q": "protection against harassment of women at the workplace"}, "Harassment"),
    ("professional: limitation for a suit on a promissory note", {"q": "limitation period for a suit on a promissory note"}, "Limitation"),
    ("territory KP: rent", {"q": "tenant eviction for non-payment of rent", "territory": "kp"}, "Rent"),
    # a bare Article names no law, so the fast path does not guess it (AJK's Interim Constitution has Articles too);
    # the free-text search should still bring the Constitution's Art. 184 into the top five
    ("bare citation: Article 184(3)", {"q": "Article 184(3)"}, "Art. 184"),
]
ABSENT = [  # INV-5: PPC s.302 is known only from its capture date (one version), so at 1995 it must not be served
    ("as_of 1995: punishment for murder", {"q": "punishment for qatl-e-amd", "as_of": "1995-01-01"}, "s. 302 |"),
]
CITES = [  # the citation fast path through /v1/search: the citation itself must come first
    ("fast path: s.302 PPC", {"q": "s.302 PPC"}, "302"),
    ("fast path: Article 184(3) of the Constitution", {"q": "Article 184(3) of the Constitution"}, "184"),
    ("fast path: section 9(c) CNSA", {"q": "section 9(c) CNSA"}, "9"),
    ("fast path: s.7 MFLO", {"q": "section 7 Muslim Family Laws Ordinance"}, "7"),
]
UNANSWERABLE = [  # /v1/search is discovery (nearest law, no gate); the gate is /v1/answers, which abstains before the writer
    ("gate: UK passport renewal", {"q": "how do I renew a British passport from London"}),
    ("gate: recipe", {"q": "recipe for chicken biryani"}),
    ("gate: roman urdu, cricket score", {"q": "aaj ke cricket match ka score kya hai"}),
]

first_provision = first_instrument = None
for kind, cases in (("top5", SEARCH), ("absent", ABSENT), ("first", CITES)):
    for name, body, want in cases:
        s, ms, p, raw, _ = call("search", name, "POST", "/v1/search", body=body)
        res = (p or {}).get("results") or []
        lines = top(res)
        low = [l.lower() for l in lines]
        if kind == "top5":
            ok, expect = any(want.lower() in l for l in low), f"'{want}' in the top five"
        elif kind == "absent":
            ok, expect = not any(want.lower() in l for l in [t.lower() for t in top(res, 20)]), f"'{want}' not served at that date"
        else:
            ok, expect = bool(low) and want.lower() in low[0], f"'{want}' first"
        mode = (p or {}).get("mode") or {}
        got = {"kind": (p or {}).get("kind"), "reranker": mode.get("reranker"), "device": mode.get("reranker_device"),
               "degraded": mode.get("degraded"), "dense_gen": mode.get("dense_generation"), "n": len(res), "top": lines,
               "note": (p or {}).get("note"), "scope_findings": [f.get("code") for f in (p or {}).get("scope_findings") or []],
               "detail": None if s == 200 else (p or raw.decode("utf-8", "replace")[:300])}
        record("search", name, "POST", "/v1/search", s, ms, got, expect, s == 200 and ok and not mode.get("degraded"), body=body)
        if res and not first_provision:
            first_provision, first_instrument = res[0]["provision_id"], res[0]["instrument_id"]

for name, body in UNANSWERABLE:
    s, ms, p, raw, _ = call("gate", name, "POST", "/v1/answers", body=body, timeout=600)
    got = {"outcome": (p or {}).get("outcome"), "code": (p or {}).get("code"), "reason": (p or {}).get("reason"),
           "nearest": [n.get("citation") for n in (p or {}).get("nearest") or []][:3],
           "laws_searched": ((p or {}).get("searched") or {}).get("laws")}
    record("gate", name, "POST", "/v1/answers", s, ms, got, "200 abstained (INV-2), nearest shown apart, no writer needed",
           s == 200 and (p or {}).get("outcome") == "abstained", body=body)

# ---------------------------------------------------------------- citation resolution
for raw_cite, want in [("s.302 PPC", "302"), ("Article 199 of the Constitution", "199"), ("section 489-F PPC", "489"),
                       ("s.497 CrPC", "497"), ("section 99 of the Imaginary Act 2099", None)]:
    body = {"citation": raw_cite}
    s, ms, p, raw, _ = call("citations", raw_cite, "POST", "/v1/citations/resolve", body=body)
    cs = (p or {}).get("citations") or []
    got = [{"resolved": c.get("resolved"), "citation": c.get("citation"), "law": c.get("law"), "unresolved": c.get("unresolved")} for c in cs]
    ok = s == 200 and (any(c.get("resolved") and want in (c.get("citation") or "") for c in cs) if want
                       else not any(c.get("resolved") for c in cs))
    record("citations", raw_cite, "POST", "/v1/citations/resolve", s, ms, got,
           f"resolved to {want}" if want else "unresolved, never guessed (INV-1)", ok, body=body)

# ---------------------------------------------------------------- judgment search on the GPU models
first_judgment = None
for q, params in [("bail in a murder case", {}), ("pre-arrest bail mala fide of the complainant", {}),
                  ("khula dissolution of marriage return of dower", {}), ("cheque dishonoured 489-F bail", {}),
                  ("ejectment of tenant default in rent", {"court": "SHC"}),
                  ("talaq ka notice chairman union council", {})]:
    params = {"q": q, **params}
    s, ms, p, raw, _ = call("judgments", q, "GET", "/v1/precedent/search", params=params)
    hits = (p or {}).get("hits") or []
    got = {"mode": (p or {}).get("mode"), "kind": (p or {}).get("kind"), "n": len(hits),
           "top": [f"{h.get('citation')} | {h.get('court')} | {h.get('decided_on')} | {h.get('disposition')}" for h in hits[:3]],
           "coverage_note": (p or {}).get("coverage_note"),
           "detail": None if s == 200 else (p or raw.decode("utf-8", "replace")[:300])}
    record("judgments", q, "GET", "/v1/precedent/search", s, ms, got, "200, GPU mode (not the laptop), hits",
           s == 200 and hits and (p or {}).get("mode") not in (None, "none", "lexical"), params=params)
    if hits and not first_judgment:
        first_judgment = hits[0]["judgment_id"]

# ---------------------------------------------------------------- the law library (no model)
lib = [("law search: Penal Code", "/v1/law/search", {"q": "Pakistan Penal Code"}),
       ("law search: Punjab, rent", "/v1/law/search", {"q": "rented premises", "jurisdiction": "punjab"}),
       ("instruments", "/v1/law/instruments", {"limit": 5}),
       ("popular", "/v1/law/collections/popular", None),
       ("constitution", "/v1/law/collections/constitution", None),
       ("heritage", "/v1/law/collections/heritage", None)]
if first_instrument:
    lib += [("instrument", f"/v1/law/instruments/{first_instrument}", None),
            ("instrument children", f"/v1/law/instruments/{first_instrument}/children", None),
            ("instrument sections", f"/v1/law/instruments/{first_instrument}/sections", None),
            ("instrument judgments", f"/v1/law/instruments/{first_instrument}/judgments", None)]
if first_provision:
    lib += [("provision", f"/v1/law/provisions/{first_provision}", None),
            ("provision text", f"/v1/law/provisions/{first_provision}/text", None),
            ("provision neighbours", f"/v1/law/provisions/{first_provision}/neighbours", None),
            ("provision judgments", f"/v1/law/provisions/{first_provision}/judgments", {"limit": 5})]
for name, path, params in lib:
    s, ms, p, raw, _ = call("library", name, "GET", path, params=params)
    size = len(p) if isinstance(p, list) else len((p or {}).get("results") or (p or {}).get("items") or []) if isinstance(p, dict) else 0
    got = {"type": type(p).__name__, "count": size, "keys": list(p)[:12] if isinstance(p, dict) else None,
           "detail": None if s == 200 else raw.decode("utf-8", "replace")[:300]}
    record("library", name, "GET", path, s, ms, got, "200", s == 200, params=params)

# ---------------------------------------------------------------- judgments (no model)
s, ms, courts, raw, _ = call("precedent", "courts", "GET", "/v1/precedent/courts")
record("precedent", "courts", "GET", "/v1/precedent/courts", s, ms,
       {"n": len((courts or {}).get("items") or []) if isinstance(courts, dict) else len(courts or []),
        "codes": [c.get("code") for c in ((courts or {}).get("items") or [])] if isinstance(courts, dict) else None},
       "200, every court held", s == 200 and bool(courts))
courts = (courts or {}).get("items") if isinstance(courts, dict) else courts
court_code = courts[0].get("code") if courts else None
pre = [("coverage", "/v1/precedent/coverage", None)]
if court_code:
    pre += [(f"court judgments {court_code}", f"/v1/precedent/courts/{court_code}/judgments", {"limit": 5}),
            ("authority: SC over LHC", "/v1/precedent/authority", {"deciding": "SC", "receiving": "LHC"}),
            ("authority: LHC in Sindh", "/v1/precedent/authority", {"deciding": "LHC", "receiving_territory": "sindh"})]
case_path = None
if first_judgment:
    s, ms, j, raw, _ = call("precedent", "judgment", "GET", f"/v1/precedent/judgments/{first_judgment}")
    record("precedent", "judgment", "GET", f"/v1/precedent/judgments/{first_judgment}", s, ms,
           {"keys": list(j or {})[:20], "title": (j or {}).get("title"), "citation": (j or {}).get("citation")}, "200", s == 200)
    pre += [("cited-by", f"/v1/precedent/judgments/{first_judgment}/cited-by", None),
            ("history", f"/v1/precedent/judgments/{first_judgment}/history", None)]
    case = (j or {}).get("case") or ((j or {}).get("cases") or [None])[0]
    if isinstance(case, dict) and all(case.get(k) for k in ("court", "case_type", "number", "year")):
        case_path = f"/v1/precedent/cases/{case['court']}/{urllib.parse.quote(str(case['case_type']))}/{case['number']}/{case['year']}"
        pre.append(("case lookup", case_path, None))
for name, path, params in pre:
    s, ms, p, raw, _ = call("precedent", name, "GET", path, params=params)
    got = {"type": type(p).__name__, "keys": list(p)[:12] if isinstance(p, dict) else None,
           "count": len(p) if isinstance(p, list) else None, "detail": None if s == 200 else raw.decode("utf-8", "replace")[:300]}
    record("precedent", name, "GET", path, s, ms, got, "200", s == 200, params=params)

# ---------------------------------------------------------------- documents (no model)
docs = [("health", "/v1/documents/health"), ("categories", "/v1/documents/categories"), ("templates", "/v1/documents/templates")]
for name, path in docs:
    s, ms, p, raw, _ = call("documents", name, "GET", path)
    record("documents", name, "GET", path, s, ms, {"count": len(p) if isinstance(p, list) else None,
           "body": p if isinstance(p, dict) else None}, "200", s == 200)
tid = "affidavit-for-cnic-loss"
s, ms, t, raw, _ = call("documents", "template", "GET", f"/v1/documents/templates/{tid}")
fields = (t or {}).get("fields") or []
record("documents", "template", "GET", f"/v1/documents/templates/{tid}", s, ms, {"fields": len(fields)}, "200", s == 200)
s, ms, p, raw, _ = call("documents", "checklist", "GET", f"/v1/documents/templates/{tid}/checklist")
record("documents", "checklist", "GET", f"/v1/documents/templates/{tid}/checklist", s, ms,
       {"keys": list(p)[:8] if isinstance(p, dict) else None}, "200", s == 200)
values = {}
for f in fields:
    if f.get("required"):
        k, ty = f.get("key"), (f.get("type") or "text")
        values[k] = ("2026-12-01" if "date" in ty else 1 if ty in ("number", "integer", "money")
                     else "35202-1234567-1" if "cnic" in k else "Test value")
s, ms, p, raw, ctype = call("documents", "render", "POST", f"/v1/documents/templates/{tid}/render", body={"values": values})
record("documents", "render", "POST", f"/v1/documents/templates/{tid}/render", s, ms,
       {"content_type": ctype, "bytes": len(raw), "detail": None if s == 200 else raw.decode("utf-8", "replace")[:300]},
       "200, a .docx", s == 200 and len(raw) > 5000, body={"values": "<required fields filled with test values>"})
s, ms, p, raw, ctype = call("documents", "preview", "POST", f"/v1/documents/templates/{tid}/preview", body={"values": values})
record("documents", "preview", "POST", f"/v1/documents/templates/{tid}/preview", s, ms,
       {"status_detail": raw.decode("utf-8", "replace")[:200] if s != 200 else f"{len((p or {}).get('pages') or [])} pages"},
       "200 with LibreOffice, or 503 pdf_unavailable where it is not installed (documented)", s in (200, 503),
       body={"values": "<required fields filled with test values>"})

# ---------------------------------------------------------------- the writer's routes: they must say the writer is down
for name, body in [("answer: murder (golden wording)", {"q": "What is the punishment for murder in Pakistan?"}),
                   ("answer: theft", {"q": "what is the punishment for theft"})]:
    s, ms, p, raw, _ = call("writer", name, "POST", "/v1/answers", body=body, timeout=600)
    p = p if isinstance(p, dict) else {}
    detail, law = p.get("detail"), (p.get("trail") or {}).get("law") or {}
    got = {"status_outcome": p.get("outcome"), "gate": law.get("decision"), "p": law.get("p"),
           "down": detail if isinstance(detail, dict) else None}
    record("writer", name, "POST", "/v1/answers", s, ms, got,
           "answered when the writer is up; else 503 MODELS_UNAVAILABLE, never an answer made without it (D-364)",
           (s == 200 and p.get("outcome") in ("answer", "conditional", "abstained")) or (s == 503 and "MODELS_UNAVAILABLE" in json.dumps(detail)),
           body=body)
if first_judgment:
    path = f"/v1/precedent/judgments/{first_judgment}/summary"
    s, ms, p, raw, _ = call("writer", "judgment summary", "GET", path, timeout=600)
    record("writer", "judgment summary", "GET", path, s, ms,
           {"detail": raw.decode("utf-8", "replace")[:300] if s != 200 else None, "note": (p or {}).get("note") if s == 200 else None,
            "summary": str((p or {}).get("summary"))[:300] if s == 200 else None},
           "200 if the writer is up, else a stated models-down reply (never a summary made without it)", s in (200, 503))

LOG.close()
summary = {"base": BASE, "when": time.strftime("%Y-%m-%d %H:%M:%S"), "calls": len(ROWS),
           "passed": sum(r["ok"] for r in ROWS), "failed": [f"{r['group']}: {r['name']}" for r in ROWS if not r["ok"]],
           "by_group": {g: {"calls": sum(r["group"] == g for r in ROWS), "passed": sum(r["ok"] for r in ROWS if r["group"] == g),
                            "median_ms": sorted(r["ms"] for r in ROWS if r["group"] == g)[sum(r["group"] == g for r in ROWS) // 2]}
                        for g in dict.fromkeys(r["group"] for r in ROWS)}}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(summary, indent=2, ensure_ascii=False))
