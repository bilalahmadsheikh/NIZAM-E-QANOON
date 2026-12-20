"""judgment_turns.py OUT_DIR [--max N] : bench turns from High Court criminal-appeal judgments (FINETUNE-HEARINGS-PLAN
§8f, D-401).

The hearing set is mostly constitutional and election matters; the courtroom is a criminal appeal. A criminal-appeal
judgment holds the same exchange the courtroom's judge must make: counsel's contention ("learned counsel for the
appellant contended ...") and the court's own answer to it ("the contention ... is misconceived because PW-2 ...").
Each example is the live judge turn, every word from the judgment:

  latest_student_submission   the appellant's contention paragraph the answer is closest to (shared content words)
  record_excerpt              the body paragraphs before the answer, contentions left out, as "- [record.pN] ..."
  reply                       the court's paragraph answering a contention (300-2,200 characters)
  authorities                 the reply's statute references from judgment_statute_reference, resolved, in the
                              courtroom's own id style (PPC-302, CRPC-423, QSO-117: simulation/legal/
                              authority_catalogue.yaml); reported cases by the hearing converter's rules

Nothing is generated. An example is left out when the reply:
  - cites a statute the record does not resolve, or a law outside PPC, CrPC, QSO, CNSA, ATA and the Constitution;
  - holds a PW/DW/CW label, an exhibit, a date or a number that the record and the submission do not (the judge must
    use only supplied facts);
  - answers the prosecution or the complainant rather than the appellant;
  - fails the live courtroom's own validator (packet.normalize_reply).

Sources: active judgments of the High Courts (LHC, SHC, IHC, PHC, BHC) in criminal appeals, jail appeals, appeals
against acquittal and murder references, with a recorded disposition and no sensitivity flag. Never the Supreme Court
(D-144) or the Federal Constitutional Court. Names pass prep_hearings.withhold_names, keyed by judgment.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "simulation"))
from tools.finetune.court import convert_hearings as C  # noqa: E402
from tools.finetune.court import prep_hearings as P  # noqa: E402

CASE_TYPES = ("SHC:CRLA", "LHC:CRLA", "PHC:CRLA", "IHC:CRLA", "BHC:CRLA", "SHC:CRLJA", "SHC:CRLACQA", "LHC:MR",
              "PHC:CRLA", "IHC:CRLACQA", "LHC:CRLACQA", "PHC:CRLACQA")
COURTS = ("LHC", "SHC", "IHC", "PHC", "BHC")
# the courtroom's id prefix for each law, from the aliases the linker recorded for its references
PREFIX = [("PPC", re.compile(r"^p\.?p\.?c\b|penal code")), ("CRPC", re.compile(r"^cr\.?\s?p\.?\s?c\b|criminal procedure")),
          ("QSO", re.compile(r"^q\.?s\.?o\b|qanoo?n[- ]e[- ]shahadat")), ("CNSA", re.compile(r"^c\.?\s?n\.?\s?s\b|cnasa|narcotic")),
          ("ATA", re.compile(r"^a\.?\s?t\.?\s?a\b|^atc\b|anti[- ]terrorism")), ("CONST", re.compile(r"^constitution"))]
TITLE = {"PPC": "Pakistan Penal Code, 1860", "CRPC": "Code of Criminal Procedure, 1898", "QSO": "Qanun-e-Shahadat Order, 1984",
         "CNSA": "Control of Narcotic Substances Act, 1997", "ATA": "Anti-Terrorism Act, 1997",
         "CONST": "Constitution of the Islamic Republic of Pakistan, 1973"}
UNIT = {"CONST": "Article", "QSO": "Article"}

ARG = re.compile(r"\b(?:(?:counsel|advocate)s? (?:for|representing|appearing (?:for|on behalf of)) (?:the )?(?:appellant|accused|convict)s?|"
                 r"on behalf of (?:the )?(?:appellant|accused|convict)s?|defen[cs]e counsel).{0,200}?\b(?:contend|argu|submi|urg|"
                 r"maintain|aver|plead|stress|emphasi|took the (?:plea|stance))"
                 r"|\b(?:contend|argu|submi|urg|averr?|plead)\w*\s+(?:by|on behalf of|for)\s+(?:the\s+)?(?:learned\s+)?"
                 r"(?:counsel|advocate)s?\s+(?:for|of)\s+the\s+(?:appellant|accused|convict)", re.I | re.S)
CONTENTION = re.compile(r"\b(?:contention|argument|submission|plea|objection|stance)s?\b", re.I)
# a paragraph that opens by taking up a contention ("As regards the plea ...", "Coming to the argument ...")
TAKES_UP = re.compile(r"^\W*(?:\d+\s*[.)]\s*)?(?:as regards|as for|as to|so far as|insofar as|in so far as|regarding|"
                      r"coming to|adverting to|turning to|now,? (?:as regards|coming to)|the (?:next|other|last|second|"
                      r"third|first|main|sole) (?:contention|argument|submission|plea|objection)|the (?:contention|argument|"
                      r"submission|plea|objection))\b[^.]{0,160}?\b(?:contention|argument|submission|plea|objection|stance)", re.I)
VERDICT = re.compile(r"without (?:any )?(?:force|substance|merit)|devoid of (?:any )?(?:force|substance|merit)|"
                     r"lacks? (?:force|substance|merit)|misconceived|no (?:force|merit|substance)|not (?:convincing|"
                     r"persuaded|tenable|sustainable|acceptable|impressed)|has (?:got )?(?:force|substance|merit)|"
                     r"carries (?:no )?weight|repelled|untenable|of no (?:help|avail|consequence)|does not hold water|"
                     r"well[- ]founded|cannot be (?:accepted|believed|relied|given)|we (?:do not|cannot) agree|"
                     r"find (?:no|much|some) (?:force|merit|substance)|(?:we are|we find ourselves|this court is) (?:not )?"
                     r"(?:inclined|persuaded|convinced|impressed)|not (?:helpful|relevant|material) to the (?:defen[cs]e|appellant)|"
                     r"has no bearing|does not advance the case|no (?:help|benefit) to the (?:defen[cs]e|appellant)", re.I)
OTHER_SIDE = re.compile(r"for the complainant|prosecutor|\bD\.?\s?P\.?\s?G\b|\bA\.?\s?P\.?\s?G\b|\bA\.?\s?A\.?\s?G\b|"
                        r"State counsel|learned Law Officer|Deputy Prosecutor|Additional Advocate General", re.I)
# the reply is the court speaking: a paragraph that reports a party's argument (counsel, the P.G., the prosecutor, the
# State) is that party's voice, not the court's (D-401 review: "learned Addl. P.G. opposed the appeal ..." had passed)
PARTY_VOICE = re.compile(r"\b(?:counsel|advocate|P\.?\s?G\.?|D\.?\s?P\.?\s?G|A\.?\s?P\.?\s?G|prosecutor|Law Officer|"
                         r"Advocate[- ]General|State)(?!\w)[^;]{0,120}?\b(?:opposed|argued|contended|submitted|urged|"
                         r"maintained|supported|stated|averred|pleaded|prayed|vehemently|has argued|has contended)\b", re.I)
CRIMINAL = re.compile(r"\bF\.?\s?I\.?\s?R\b|\boffen[cs]e|\bP\.?\s?P\.?\s?C\b|\bCr\.?\s?P\.?\s?C\b|\bconvict|\bacquit|"
                      r"\bsentenc|\bC\.?\s?N\.?\s?S", re.I)
FACT = re.compile(r"\b(?:[PCD]\.?\s?W\.?\s?[-.]?\s?\d+|Ex(?:h)?\.?\s?[A-Z]{0,3}[-/]?\d+[-/]?[A-Z]?|\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|"
                  r"\d+(?:\.\d+)?)\b", re.I)
STOP = set("""learned counsel appellant appellants accused convict contended argued submitted urged further that which
this there their with from were have been into also would could should shall upon said case court trial evidence
prosecution state judgment present matter impugned""".split())


def content_words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z]{4,}", text.casefold()) if w not in STOP}


def fact_tokens(text: str) -> set[str]:
    return {re.sub(r"[\s.]", "", m.group(0)).upper() for m in FACT.finditer(text)}


def statute_id(prefix: str, label: str) -> str:
    return f"{prefix}-" + re.sub(r"[^A-Z0-9]+", "-", label.upper()).strip("-")


def prefix_of(aliases: set[str]) -> str | None:
    for pfx, pat in PREFIX:
        if any(pat.search(a) for a in aliases):
            return pfx
    return None


def load(conn) -> tuple[list[dict], dict, dict, dict]:
    judgments = conn.execute(
        """select j.id::text, j.court_code, j.case_type_code, j.disposition from judgment j
           where j.is_active and j.court_code = any(%s) and j.case_type_code = any(%s)
             and j.disposition in ('allowed', 'dismissed', 'partly_allowed', 'remanded')
             and j.publish_scope = 'judgments'
             and not exists (select 1 from judgment_sensitivity s where s.judgment_id = j.id)
           order by j.id""", (list(COURTS), list(CASE_TYPES))).fetchall()
    ids = [r[0] for r in judgments]
    paras = collections.defaultdict(list)
    for jid, pid, ordinal, text in conn.execute(
            """select judgment_id::text, id::text, ordinal, text from judgment_paragraph
               where judgment_id = any(%s::uuid[]) and kind = 'body' order by judgment_id, ordinal""", (ids,)):
        paras[jid].append(dict(id=pid, ordinal=ordinal, text=text))
    refs = collections.defaultdict(list)
    aliases = collections.defaultdict(set)
    for pid, s, e, label, resolution, inst, alias in conn.execute(
            """select r.paragraph_id::text, r.char_start, r.char_end, r.label, r.resolution, r.dst_instrument_id::text,
                      r.alias from judgment_statute_reference r where r.judgment_id = any(%s::uuid[])""", (ids,)):
        refs[pid].append(dict(start=s, end=e, label=label, resolved=resolution == "resolved", inst=inst))
        if inst and alias:
            aliases[inst].add(alias.casefold())
    prefix = {inst: prefix_of(a) for inst, a in aliases.items()}
    return [dict(id=r[0], court=r[1], type=r[2], disposition=r[3]) for r in judgments], paras, refs, prefix


def mark_statutes(text: str, refs: list[dict], prefix: dict) -> tuple[str, dict[str, str]] | None:
    """the paragraph with each statute reference as its courtroom marker, and the markers' titles; None when one cannot
    be marked (unresolved, or a law without a courtroom prefix)"""
    found: dict[str, str] = {}
    last = len(text) + 1
    for r in sorted(refs, key=lambda r: r["start"], reverse=True):
        if r["end"] > last:                                   # overlapping spans: the later one is already marked
            continue
        pfx = prefix.get(r["inst"]) if r["resolved"] else None
        if not pfx or not r["label"]:
            return None
        sid = statute_id(pfx, r["label"])
        found[sid] = f"{TITLE[pfx]}, {UNIT.get(pfx, 'section')} {r['label']}"
        text = text[:r["start"]] + f"[{sid}]" + text[r["end"]:]
        last = r["start"]
    return text, found


def packet(case_id: str, record: str, authorities: dict[str, str]):
    from service.app.packet import CasePacket
    ids = list(authorities)
    auth = {i: dict(id=i, title=authorities[i], citation=authorities[i], proposition="As cited in the judgment.",
                    source_url="") for i in ids}
    issue = dict(id="appeal_points", question="Whether the judgment under appeal can be sustained on the record.",
                 authority_refs=ids, record_refs=[])
    rounds = ["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
    return CasePacket(case_id=case_id, version="judgment-1", overview="", record=record, issues={"appeal_points": issue},
                      burden_map=dict(standing_burden=dict(text="The prosecution must prove the charge beyond reasonable "
                                                                 "doubt on the record.", authority_refs=[]),
                                      issues={"appeal_points": dict(text="As argued in the appeal.")}),
                      authorities=auth, state_arguments={}, round_issues={r: ["appeal_points"] for r in rounds})


def example(j: dict, paras: list[dict], k: int, refs: dict, prefix: dict, why: collections.Counter,
            record_chars: int) -> dict | None:
    from service.app.config import Settings
    from service.app.diary import MODEL_WINDOW  # noqa: F401  (the transcript here is one turn)
    from service.app.main import _prompt_payload
    from service.app.models import AgentReplyData, DiarySessionRequest
    answer = paras[k]
    key = j["id"]
    args = [p for p in paras[:k] if ARG.search(p["text"])]
    if not args:
        why["no_contention_before"] += 1
        return None
    if OTHER_SIDE.search(answer["text"][:400]):
        why["answers_the_prosecution"] += 1
        return None
    if PARTY_VOICE.search(answer["text"]):
        why["reply_is_a_partys_argument"] += 1
        return None
    words = content_words(answer["text"])
    arg = max(args, key=lambda p: (len(words & content_words(p["text"])), p["ordinal"]))
    if len(words & content_words(arg["text"])) < 3:
        why["no_contention_matches"] += 1
        return None
    marked = mark_statutes(answer["text"], refs.get(answer["id"], []), prefix)
    if marked is None:
        why["statute_not_marked"] += 1
        return None
    text, authorities = marked
    rest = C.authorities_in([re.sub(r"\[[A-Z][A-Z0-9-]+\]", " ", text)])
    if any(re.match(r"(?i)(?:article|art\.|section|sec\.|rule|order)\s", s) or re.search(r"[؀-ۿ]", s)
           for s in rest):
        why["statute_not_linked"] += 1                       # a provision the linker did not resolve: never guessed
        return None
    cases = rest                                              # reported cases, "X v. Y", "X's case": as in the hearings
    text = C.mark(text, cases)
    authorities.update({i: s for s, i in cases.items()})
    if C.residual(text, {}):
        why["authority_unmarked"] += 1
        return None
    # the record: body paragraphs before the answer, the contentions left out, nearest first within the budget
    before = [p for p in paras[:k] if not ARG.search(p["text"])]
    chosen, total = [], 0
    for p in reversed(before):
        if total + len(p["text"]) > record_chars:
            continue
        chosen.append(p)
        total += len(p["text"])
    chosen.sort(key=lambda p: p["ordinal"])
    record = "\n".join(f"- [record.p{p['ordinal']}] {P.withhold_names(' '.join(p['text'].split()), key)[0]}" for p in chosen)
    submission = P.withhold_names(" ".join(arg["text"].split()), key)[0]
    reply = P.withhold_names(" ".join(text.split()), key)[0]
    missing = fact_tokens(re.sub(r"\[[A-Z][A-Z0-9-]+\]", "", reply)) - fact_tokens(record + " " + submission)
    if missing:
        why["fact_not_in_record"] += 1
        return None
    if not CRIMINAL.search(record + " " + submission):
        why["not_a_criminal_case"] += 1                     # a case code on a non-criminal appeal
        return None
    case_id = f"judgment_{j['id'][:8]}"
    pk = packet(case_id, record, authorities)
    if pk.normalize_reply(reply)[0] != reply:
        why["fails_live_validator"] += 1
        return None
    memory = {"hearing": 1, "arguments": [], "concessions": [], "issues": [{"id": "appeal_points", "status": "open"}],
              "open_bench_questions": []}
    body = DiarySessionRequest(case_id=case_id, user_side="appellant", round="bench", prompt_version="judge_v1",
                               transcript=[dict(speaker="student", text=submission[:4000])], case_memory=memory)
    settings = Settings()
    system, payload = _prompt_payload(pk, body, settings)
    payload["mandatory_action"] = C.action_for(reply) + C.live_memory_clauses(pk, body, settings, reply)
    instruction = (f"{system}\n\nReturn JSON only. It must validate against this JSON Schema:\n"
                   f"{json.dumps(AgentReplyData.model_json_schema(), ensure_ascii=False)}")
    return {"messages": [{"role": "system", "content": instruction},
                         {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                         {"role": "assistant", "content": json.dumps({"speaker": "judge", "text": reply}, ensure_ascii=False)}],
            "qid": f"J:{j['id']}:{answer['ordinal']}", "task": "court_judge_judgment_en",
            "meta": dict(court=j["court"], case_type=j["type"], disposition=j["disposition"], authorities=len(authorities),
                         record_chars=len(record), score=0.0)}


def build(out: Path, max_examples: int, per_judgment: int = 3, record_chars: int = 9000, heldout: int = 10) -> dict:
    from nizam.storage.db import connect
    with connect() as conn:
        judgments, paras, refs, prefix = load(conn)
    why = collections.Counter(judgments=len(judgments))
    made = []
    for j in judgments:
        ps = paras.get(j["id"], [])
        took = 0
        for k, p in enumerate(ps):
            if took >= per_judgment:
                break
            if not (300 <= len(p["text"]) <= 2200 and CONTENTION.search(p["text"])
                    and (VERDICT.search(p["text"]) or TAKES_UP.search(p["text"]))):
                continue
            why["answers_found"] += 1
            ex = example(j, ps, k, refs, prefix, why, record_chars)
            if ex:
                made.append(ex)
                took += 1
    why["made"] = len(made)
    # split by judgment (never one judgment on both sides), deterministic
    by_j = collections.defaultdict(list)
    for e in made:
        by_j[e["qid"].split(":")[1]].append(e)
    order = sorted(by_j, key=lambda jid: hashlib.sha256(jid.encode()).hexdigest())
    held, test, train = [], [], []
    for jid in order:
        (held if len(held) < heldout else test if len(test) < heldout else train).extend(by_j[jid])
    # balance by court in the training order: round-robin, so a time-boxed prefix keeps every court
    courts = collections.defaultdict(list)
    for e in train:
        courts[e["meta"]["court"]].append(e)
    mixed = []
    while any(courts.values()):
        for c in sorted(courts):
            if courts[c]:
                mixed.append(courts[c].pop(0))
    train = mixed[:max_examples]
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("train", train), ("heldout", held), ("test", test)):
        (out / f"{name}.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in rows), encoding="utf-8")
    stats = dict(why, train=len(train), heldout=len(held), test=len(test),
                 courts=dict(collections.Counter(e["meta"]["court"] for e in train)),
                 dispositions=dict(collections.Counter(e["meta"]["disposition"] for e in train)),
                 chars_train=sum(len(m["content"]) for e in train for m in e["messages"]))
    (out / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--max", type=int, default=400)
    ap.add_argument("--record-chars", type=int, default=9000)
    a = ap.parse_args()
    print(json.dumps(build(a.out, a.max, record_chars=a.record_chars), indent=1))
