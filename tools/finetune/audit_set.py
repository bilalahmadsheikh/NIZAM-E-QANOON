"""audit_set.py ASSEMBLY [GRADED_DIR ...] : read a whole assembled training set for defects the graders do not see (D-313).

assemble.py already re-grades every reply (T0 with quotes located, the renderer, T1, T4), recompiles every prompt, and
keeps out the Supreme Court and the golden gold units. This audit reads what the model will actually be trained on, one
example at a time, for the things those checks do not look at:

  structure   roles, the reply parses and validates against the task's output contract with the prompt's handles
  handles     every support and missing-fact handle is in the prompt's manifest
  prompt      machine artefacts the model would learn to read: Python reprs (datetime.date, Decimal), internal decision
              ids (D-NNN), Gazette page furniture, replacement characters, mojibake, control characters
  sources     how garbled each cited evidence item reads (share of tokens that are not words), per claim
  language    the question's script, the SCOPE language and the reply's script, together
  claims      empty, overlong, repeated within a reply, a bare copy of the quote; block kinds; claims per reply
  register    advice words in claims ("you should", "we recommend", "consult a lawyer")
  inv1        citation-like strings in claim text (sections, years, URLs, reporters): T0 refuses these; counted again
  duplicates  the same reply under two ids, the same question under two ids, a train question in the held-out set or
              in any golden set
  privacy     for every judgment in a packet whose names are withheld (D-131), none of the withheld names appears in
              the prompt or the reply (needs the database and GRADED_DIRs, which hold the packets)
  dpo         chosen differs from rejected, chosen parses
Writes ASSEMBLY/audit.json (counts and up to 12 examples per finding) and prints a summary.
"""
from __future__ import annotations

import collections
import glob
import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import output_model  # noqa: E402

ARABIC = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
LATIN = re.compile(r"[A-Za-z]")
MANIFEST = re.compile(r"^(E\d+) \| ", re.M)
ARTEFACTS = {
    "python_repr": re.compile(r"datetime\.date\(|Decimal\('|\{'[a-z_]+': "),
    "decision_id": re.compile(r"\bD-\d{3}\b"),
    "gazette_furniture": re.compile(r"GAZETTE OF PAKISTAN|THE \w+ GAZETTE,? EXTRA|\[PART [IVX]+\]", re.I),
    "replacement_char": re.compile("�"),
    "mojibake": re.compile(r"Ã[\x80-\xbf]|â€|Â "),
    "control_char": re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]"),
}
ADVICE = re.compile(r"\byou should\b|\bI (?:advise|recommend)\b|\bwe (?:advise|recommend)\b|\bconsult (?:a|an|your) "
                    r"(?:lawyer|advocate)\b|\bmy advice\b|\bit is advisable\b", re.I)
CITATION_LIKE = re.compile(r"\bs\.\s?\d|\bsection\s+\d|\bArt(?:icle|\.)\s*\d|\b(?:18|19|20)\d{2}\b|https?://|www\.|"
                           r"\bPLD\b|\bSCMR\b|\bYLR\b|\bCLC\b|\bMLD\b|\bPCr\.?LJ\b")
WORD = re.compile(r"\S+")


def garble(text: str) -> float:
    """share of whitespace tokens that do not read as words or numbers: letters mixed with digits or symbols inside a
    token, or a long letter run with no vowel; Urdu-script tokens are left alone"""
    toks = WORD.findall(text)
    if not toks:
        return 0.0
    bad = 0
    for t in toks:
        core = t.strip(".,;:()[]{}\"'‘’“”-—–/")
        if not core or ARABIC.search(core):
            continue
        letters = sum(c.isalpha() for c in core)
        digits = sum(c.isdigit() for c in core)
        other = len(core) - letters - digits
        if letters and digits and not re.fullmatch(r"\d+[A-Za-z]{1,3}|[A-Za-z]{1,3}\d+[A-Za-z]?|\d+(?:st|nd|rd|th)",
                                                    core):
            bad += 1
        elif letters and other > 1 and not re.fullmatch(r"[A-Za-z]+(?:[-'’./][A-Za-z]+)+\.?", core):
            bad += 1
        elif letters >= 5 and not re.search(r"[aeiouyAEIOUY]", core):
            bad += 1
    return bad / len(toks)


def evidence_blocks(user: str) -> dict:
    out = {}
    for m in re.finditer(r"<<DATA (\w+) (E\d+)>>\n(.*?)\n<<END \1 \2>>", user, re.S):
        out[m.group(2)] = m.group(3)
    return out


def question_of(user: str) -> str:
    m = re.search(r"<<DATA (\w+) QUESTION>>\n(.*?)\n<<END \1 QUESTION>>", user, re.S)
    return m.group(2).strip() if m else ""


def script(text: str) -> str:
    a, l = len(ARABIC.findall(text)), len(LATIN.findall(text))
    if a + l == 0:
        return "none"
    return "urdu" if a > l else "latin"


class Findings:
    def __init__(self):
        self.n = collections.Counter()
        self.ex = collections.defaultdict(list)

    def add(self, key: str, qid: str, detail=None):
        self.n[key] += 1
        if len(self.ex[key]) < 12:
            self.ex[key].append([qid, detail] if detail is not None else qid)


def norm_q(q: str) -> str:
    return re.sub(r"\W+", " ", q.lower()).strip()


def main() -> int:
    asm = Path(sys.argv[1])
    graded = sys.argv[2:]
    rows = [json.loads(x) for x in open(asm / "train.jsonl", encoding="utf-8")]
    held = [json.loads(x) for x in open(asm / "heldout.jsonl", encoding="utf-8")]
    f = Findings()
    uniq = {}
    for r in rows:
        uniq.setdefault(r["qid"], r)
    stats = collections.defaultdict(collections.Counter)
    lens = collections.defaultdict(list)
    replies, questions = collections.defaultdict(list), collections.defaultdict(list)
    garbled_items = {}
    for qid, r in uniq.items():
        roles = [m["role"] for m in r["messages"]]
        if roles != ["system", "user", "assistant"]:
            f.add("structure:roles", qid, roles)
            continue
        system, user, reply = (m["content"] for m in r["messages"])
        task = (re.search(r"^TASK: (\w+)", user, re.M) or [None, "?"])[1]
        handles = tuple(MANIFEST.findall(user))
        lens[r["task"] + ":prompt_chars"].append(len(system) + len(user))
        lens[r["task"] + ":reply_chars"].append(len(reply))
        try:
            d = json.loads(reply)
        except ValueError as e:
            f.add("structure:reply_not_json", qid, str(e)[:80])
            continue
        try:
            output_model(handles, task).model_validate(d)
        except Exception as e:                                   # noqa: BLE001
            f.add("structure:contract_invalid", qid, str(e)[:160])
        hs = set(handles)
        ev = evidence_blocks(user)
        q = question_of(user)
        questions[norm_q(q)].append(qid)
        replies[reply].append(qid)
        for name, rx in ARTEFACTS.items():
            if rx.search(user):
                f.add(f"prompt:{name}", qid, rx.search(user).group(0))
            if rx.search(reply):
                f.add(f"reply:{name}", qid, rx.search(reply).group(0))
        lang = (re.search(r'"language": "(\w+)"', user) or [None, "?"])[1]
        claims = [c for b in d.get("blocks") or () for c in b.get("claims") or ()]
        claim_text = " ".join(c.get("text") or "" for c in claims)
        stats["language"][f"{r['task']}: question {script(q)} / scope {lang} / reply {script(claim_text)}"] += 1
        stats["claims_per_reply"][min(len(claims), 30)] += 1
        for b in d.get("blocks") or ():
            stats["block_kinds:" + r["task"]][b.get("kind")] += 1
        seen_text = set()
        for c in claims:
            t = (c.get("text") or "").strip()
            if not t:
                f.add("claims:empty", qid)
            if len(t) > 700:
                f.add("claims:over_700_chars", qid, len(t))
            if t in seen_text:
                f.add("claims:repeated_in_reply", qid, t[:100])
            seen_text.add(t)
            if ADVICE.search(t):
                f.add("register:advice_words", qid, ADVICE.search(t).group(0))
            if CITATION_LIKE.search(t):
                f.add("inv1:citation_like_in_claim", qid, t[max(0, CITATION_LIKE.search(t).start() - 30):][:90])
            for s in c.get("support") or ():
                h = s.get("handle")
                if h not in hs:
                    f.add("handles:support_not_in_manifest", qid, h)
                quote = (s.get("quote") or "").strip()
                if quote and quote == t:
                    f.add("claims:bare_copy_of_quote", qid)
                if h in ev:
                    body = ev[h].split("\n", 2)[-1]
                    g = garble(body)
                    if g >= 0.12:
                        garbled_items[(qid, h)] = g
                        f.add("sources:cited_item_garbled_12pct", qid, [h, round(g, 3), body[:120]])
        for mf in d.get("missing_facts") or ():
            for h in mf.get("turns_on") or ():
                if h not in hs:
                    f.add("handles:missing_fact_not_in_manifest", qid, h)
    for reply, ids in replies.items():
        if len(ids) > 1:
            f.add("duplicates:same_reply_two_ids", ids[0], ids[:4])
    for q, ids in questions.items():
        if len(ids) > 1:
            f.add("duplicates:same_question_two_ids", ids[0], ids[:4])
    held_q = {norm_q(question_of(h["messages"][1]["content"])) for h in held}
    for q, ids in questions.items():
        if q in held_q:
            f.add("duplicates:train_question_in_heldout", ids[0])
    golden = set()
    for p in glob.glob(str(ROOT / "evals/golden/*.jsonl")):
        for x in open(p, encoding="utf-8"):
            try:
                q = json.loads(x).get("question") or ""
            except ValueError:
                continue
            for v in (q.values() if isinstance(q, dict) else [q]):  # a golden question may carry one text a language
                if isinstance(v, str):
                    golden.add(norm_q(v))
    golden.discard("")
    for q, ids in questions.items():
        if q in golden:
            f.add("duplicates:train_question_in_golden", ids[0], q[:100])
    # privacy: the packets hold the judgment ids
    if graded:
        want = set(uniq)
        jids = collections.defaultdict(set)
        for d in graded:
            p = Path(d) / "prompts.jsonl"
            if not p.exists():
                continue
            for x in open(p, encoding="utf-8"):
                r = json.loads(x)
                if r["qid"] in want:
                    for it in (r.get("packet") or {}).get("items") or ():
                        if it.get("judgment_id"):
                            jids[r["qid"]].add(it["judgment_id"])
        allj = sorted({j for s in jids.values() for j in s})
        withheld = {}
        if allj:
            from nizam.storage.db import connect
            with connect() as c:
                for jid, names in c.execute("SELECT judgment_id::text, names_withheld FROM judgment_display "
                                            "WHERE redacted AND judgment_id = ANY(%s::uuid[])", (allj,)):
                    withheld[jid] = [n for n in names if n and len(n.strip()) >= 3]
        stats["privacy"]["examples_with_judgments"] = len(jids)
        stats["privacy"]["judgments"] = len(allj)
        stats["privacy"]["judgments_with_withheld_names"] = len(withheld)
        for qid, js in jids.items():
            text = " ".join(m["content"] for m in uniq[qid]["messages"][1:]).lower()
            for j in js & set(withheld):
                stats["privacy"]["examples_with_a_withheld_judgment"] += 1
                for name in withheld[j]:
                    if re.search(r"\b" + re.escape(name.lower()) + r"\b", text):
                        f.add("privacy:withheld_name_present", qid, [j, name])
    # dpo
    dpo_path = asm / "dpo_train.jsonl"
    if dpo_path.exists():
        for x in open(dpo_path, encoding="utf-8"):
            p = json.loads(x)
            stats["dpo"]["pairs"] += 1
            if p["chosen"] == p["rejected"]:
                f.add("dpo:chosen_equals_rejected", p["qid"])
            try:
                json.loads(p["chosen"])
            except ValueError:
                f.add("dpo:chosen_not_json", p["qid"])
            stats["dpo_reason"][p["rejected_reason"].split(":")[0][:40]] += 1
    out = dict(examples=len(uniq), rows=len(rows), heldout=len(held),
               findings={k: dict(n=v, examples=f.ex[k]) for k, v in sorted(f.n.items())},
               stats={k: dict(v.most_common(40)) for k, v in stats.items()},
               lengths={k: dict(n=len(v), median=statistics.median(v), p90=sorted(v)[int(len(v) * .9)], max=max(v),
                                min=min(v)) for k, v in lens.items()})
    (asm / "audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(dict(examples=len(uniq), findings=dict(sorted(f.n.items())), stats=out["stats"],
                          lengths=out["lengths"]), indent=1, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
