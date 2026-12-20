"""Hearing turns into the courtroom's own prompts, ordered by priority (docs/FINETUNE-HEARINGS-PLAN.md §3 steps 4-5, §8).

Bench turns are trained exactly as the live courtroom asks the bench (simulation/service/app/main.py generate_reply):
  system = prompts/judge_v1.txt + the schema instruction serve_qwen4.py adds; user = json.dumps(payload) built by the
  courtroom's own _prompt_payload on a per-hearing packet; answer = the AgentReplyData JSON {"speaker", "text"}.
  Only mandatory_action is replaced by a neutral one the real turn satisfies (the live one demands "Counsel," first,
  which the hearings do not do: training on it would teach the adapter to ignore its instruction).
Counsel turns keep the set's own advocate prompt, with the hearing's authorities listed on file.

Authorities (the INV-1 spirit, D-315): every case, Article, section or report the hearing names is listed on file as
[A1], [A2] ... (its surface words, from the hearing itself, never from a model) and replaced by its marker in the
context and the target. A target still naming authority-like words after that is dropped, never guessed.

Usage: python tools/finetune/court/convert_hearings.py CLEAN_DIR OUT_DIR [--heldout 60]
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "simulation"))

# a number: digits, or spelled-out number words ("two hundred and one"); never "and" or spaces alone (D-401 audit:
# "in order and" had become [ORDER-AND])
_NUMW = (r"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|"
         r"seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred)")
NUM = (rf"(?:\d+[A-Z]?(?:\(\d+\))*(?:\([a-z]\))?|{_NUMW}(?:[-\s]+(?:and[-\s]+)?{_NUMW})*)")
CAP = r"[A-Z][a-zA-Z.']+"
# Urdu speech: آرٹیکل / دفعہ / سیکشن count only with a number after them. دفعہ is also "time" (ایک دفعہ, "once"), and
# the D-401 audit found "دفعہ پھر", "آرٹیکل یہاں" marked as authorities. Numbers: digits, Urdu number words, and English
# number words as Urdu speech recognition writes them (ون, سکسٹی), with a letter suffix after a number (اے, بی)
_UR_NUM = ("ایک دو تین چار پانچ چھ سات آٹھ نو دس گیارہ بارہ تیرہ چودہ پندرہ سولہ سترہ اٹھارہ انیس بیس تیس چالیس "
           "پچاس ساٹھ ستر اسی نوے سو ون وان ٹو تری تھری فور فائیو فائو سکس سیون ایٹ نائن ٹین الیون ٹویلو "
           "تھرٹین فورٹین ففٹین سکسٹین سیونٹین ایٹین نائنٹین ٹوئنٹی تھرٹی فورٹی ففٹی سکسٹی سیونٹی ایٹی "
           "نائنٹی ہنڈرڈ زیرو").split()
_UR_TOK = r"(?:[0-9۰-۹٠-٩]+[A-Za-z]?|" + "|".join(sorted(_UR_NUM, key=len, reverse=True)) + r")(?![؀-ۿ])"
UR_AUTHORITY = re.compile(rf"(?:آرٹیکلز|آرٹیکل|دفعہ|سیکشن)\s+{_UR_TOK}(?:\s+(?:{_UR_TOK}|اے|بی|سی)(?![؀-ۿ]))*")
AUTHORITY = [
    re.compile(r"\b(?:PLD|SCMR|CLC|YLR|PCr\.?LJ|MLD|PLC|CLD|PTD|SCR|CLR)\s+\d{4}\s+\w+\s+\d+", re.I),
    # year first, as SCMR, YLR, PCr.LJ, MLD, CLC and the rest are cited ("2019 SCMR 1362", D-401 audit)
    re.compile(r"\b\d{4}\s+(?:SCMR|YLR|P\.?\s?Cr\.?\s?L\.?\s?J|MLD|CLC|PLC|CLD|PTD|SCR|CLR|PLJ|NLR|GBLR|KLR)\s+\d+", re.I),
    re.compile(rf"\b(?:Article|Art\.|Section|Sec\.|Rule|Order)\s+{NUM}(?=[\s,.;:?!)]|$)", re.I),
    re.compile(rf"\b{CAP}(?:\s+{CAP}){{0,4}}\s+(?:v\.|vs\.?|versus)\s+{CAP}(?:\s+{CAP}){{0,4}}"),
    re.compile(rf"\b(?:the\s+)?(?:(?:first|second|third)\s+)?{CAP}(?:\s+{CAP}){{0,3}}\s+(?:case|judgment|judgement|reference)\b"),
    re.compile(rf"(?<=\bin light of\s){CAP}(?:\s+{CAP}){{0,3}}|(?<=\bin the light of\s){CAP}(?:\s+{CAP}){{0,3}}"),
    UR_AUTHORITY,
]
# a case name is a name: words that only point ("your case", "this judgment", "no reference") or only name a court
# ("the Supreme Court judgment") identify no authority (D-401 audit: [YOUR-CASE], [THIS-JUDGMENT], [NO-REFERENCE])
LEAD = {"but", "in", "and", "so", "as", "by", "of", "on", "to", "from", "also", "then", "now", "see", "per",
        "under", "like", "if", "because", "where", "when", "while", "with", "after", "before", "since", "even",
        "only", "yes", "no", "sir", "well", "okay", "ok", "therefore", "thus", "hence", "however"}
NOT_NAME = LEAD | {"the", "a", "an", "your", "my", "our", "his", "her", "their", "its", "this", "that", "these",
                   "those", "earlier", "previous", "present", "instant", "same", "said", "above", "next", "last",
                   "first", "second", "third", "dead", "lord", "lordship", "lordships", "every", "any", "each",
                   "which", "what", "whose", "one", "another", "other", "such", "whole", "entire", "main", "real",
                   "leading", "landmark", "famous", "celebrated", "recent", "latest", "old", "new", "full", "larger",
                   "bench", "supreme", "high", "federal", "shariat", "court", "courts", "apex", "lahore", "sindh",
                   "peshawar", "islamabad", "balochistan", "district", "sessions", "appellate", "trial", "his", "him",
                   "pakistan", "indian", "india", "english", "american", "us", "uk", "british"}
NAMED = re.compile(r"\b(?:case|judgment|judgement|reference)$", re.I)


def clean_surface(surface: str) -> str | None:
    """the authority's own words, or None when the words name no authority"""
    words = surface.split()
    while words and words[0].casefold().strip(".,") in LEAD:
        words = words[1:]
    surface = re.sub(r"\.?\s+(?:PLD|SCMR)$", "", " ".join(words)).strip(" ,.;:")
    if not surface:
        return None
    if re.match(r"(?i)(?:article|art\.|section|sec\.|rule|order)\s", surface) or re.search(r"[؀-ۿ]", surface) \
            or re.search(r"\b(?:v\.|vs\.?|versus)\b", surface) or re.match(r"[A-Z]{2,}[a-z]*\.?\s+\d{4}", surface):
        return surface                                       # a numbered provision, a reporter or "X v. Y": as found
    words = [w.casefold().removesuffix("'s").strip(".,'") for w in surface.split()]
    if NAMED.search(surface):                                # "X case": X must hold a name
        words = words[:-1]
    if not [w for w in words if w and w not in NOT_NAME]:    # "your case", "this judgment", "in light of Your Lordship"
        return None
    return surface


def residual(target: str, found: dict[str, str]) -> bool:
    """an authority still in the target once the hearing's authorities are markers (the example is dropped), by the
    same rules that find them, and the bare citations the live validator refuses (packet.normalize_reply)"""
    marked = mark(target, found)
    bare = re.sub(r"\[[A-Z][A-Z0-9-]+\]", "", marked)
    return bool(authorities_in([bare])) or bool(re.search(
        r"\b(?:PLD|SCMR|v\.|versus)\b|\b(?:PLD\s+\d{4}|\d{4}\s+SCMR|section\s+\d+[A-Za-z]?|Article\s+\d+[A-Za-z]?)\b",
        bare, re.I))


TURN = re.compile(r"^\[(Bench|Counsel)\]:\s*(.*)$")
JUDGE_ACTION = ("Respond now as the appellate bench to the latest submission: question it, test it against the record "
                "and the law, or rule on it, in the language of the hearing. Cite only as [AUTHORITY-ID]. The response "
                "text must not equal, repeat, or merely paraphrase latest_student_submission.")
CHALLENGE = re.compile(r"\?|\b(?:why|how|where|which|what|show|read|not|but|cannot|can't|no)\b|کیوں|کیسے|کہاں|نہیں", re.I)


def authorities_in(texts: list[str]) -> dict[str, str]:
    """surface words -> marker id, in order of first appearance across the texts"""
    found: dict[str, str] = {}
    for text in texts:
        spans = sorted({(m.start(), m.end()) for p in AUTHORITY for m in p.finditer(text)})
        merged: list[list[int]] = []
        for s, e in spans:                                   # overlapping matches: the longest covering span
            if merged and s < merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        for s, e in merged:
            surface = clean_surface(" ".join(text[s:e].split()).strip(" ,.;:"))
            if surface and surface.casefold() not in {k.casefold() for k in found}:
                found[surface] = slug(surface, set(found.values()))
    return found


def slug(surface: str, taken: set[str]) -> str:
    """an id in the live packets' own style (PPC-302, CRPC-423, SC-NAVEED-2021): the surface words in capitals, joined
    by hyphens; Urdu-script words, which give no letters, become AUTH-n. Never [A1]: the live validator rejects an id
    that is not in the case's packet, so a generic marker learnt here would fail a real hearing."""
    base = re.sub(r"[^A-Z0-9]+", "-", re.sub(r"\bthe\b|'s\b", "", surface, flags=re.I).upper()).strip("-")
    base = base if re.match(r"^[A-Z][A-Z0-9-]+$", base or "") else "AUTH"
    cand, n = base, 1
    while cand in taken or cand == "AUTH":
        n += 1
        cand = f"{base}-{n}" if base != "AUTH" else f"AUTH-{n - 1}"
    return cand


def mark(text: str, found: dict[str, str]) -> str:
    """each listed authority's words -> [A#], longest first"""
    for surface in sorted(found, key=len, reverse=True):
        pat = r"\s+".join(re.escape(w) for w in surface.split())
        text = re.sub(pat, f"[{found[surface]}]", text, flags=re.I)
    return text


def parse_context(user: str) -> list[tuple[str, str]]:
    turns: list[tuple[str, str]] = []
    for line in user.splitlines():
        m = TURN.match(line.strip())
        if m:
            turns.append((m.group(1), m.group(2)))
        elif turns and line.strip() and not line.startswith(("Hearing so far", "Continue as")):
            turns[-1] = (turns[-1][0], turns[-1][1] + " " + line.strip())
    return turns


# Urdu's everyday short words, so they never count as fragments
URDU_SHORT = set("کے کی کا کو سے نے ہے ہیں تو یہ وہ اس ان جو جی کہ پر بھی ہو ہم آپ میں نہ لی دی دے کر گا گی گے تک اب جب سب کب کس کن رہ دو ای وی".split())


def garbled(target: str, lang: str) -> bool:
    """Urdu speech recognition that fell apart: too few words, or mostly one- and two-letter fragments"""
    if lang == "en":
        return False
    words = [w for w in re.findall(r"[؀-ۿ]+", target)]
    stray = [w for w in words if len(w) <= 2 and w not in URDU_SHORT]
    return len(words) >= 6 and len(stray) / len(words) > 0.2


def packet_for(case_id: str, found: dict[str, str]):
    from service.app.packet import CasePacket
    ids = list(found.values())
    by_id = {v: k for k, v in found.items()}
    authorities = {i: dict(id=i, title=by_id[i], citation=by_id[i], proposition="As cited in the hearing.",
                        source_url="")
                   for i in ids}
    issue = dict(id="hearing_points", question="The points argued before the bench in this hearing.",
                 authority_refs=ids, record_refs=[])
    rounds = ["opening", "grounds", "bench", "response_rebuttal", "closing_order"]
    return CasePacket(case_id=case_id, version="hearing-1", overview="", record="", issues={"hearing_points": issue},
                      burden_map=dict(standing_burden=dict(text="As argued in the hearing.", authority_refs=[]),
                                      issues={"hearing_points": dict(text="As argued in the hearing.")}),
                      authorities=authorities, state_arguments={}, round_issues={r: ["hearing_points"] for r in rounds})


ADDRESS = re.compile(r"^\s*(?:Counsel|Mr\.?|Ms\.?|Mrs\.?|learned counsel|sir|janab|جناب|وکیل)\b", re.I)


def action_for(target: str) -> str:
    """the live action's clauses that this real turn satisfies, so the adapter learns to follow the action it is given
    (the live one adds "Begin text with 'Counsel,'"), never to ignore it"""
    parts = [JUDGE_ACTION]
    if ADDRESS.match(target):
        parts.append("Address counsel directly.")
    if target.rstrip().endswith(("?", "؟")):
        parts.append("End with one focused question.")
    return " ".join(parts)


def memory_for(turns: list[tuple[str, str]], target: str, found: dict[str, str]) -> dict:
    """the live diary's case memory (register.case_memory + issues.issue_memory), holding only what the transcript
    shows: hearing 1; the one issue, open; the bench's own earlier questions, word for word (the last 5, as live), less
    any the target repeats. Arguments and concessions are the live register's judgement (status, quotes): left empty
    rather than invented (D-401)."""
    from service.app.diary import _repeats
    asked = [mark(t, found) for who, t in turns if who == "Bench" and t.rstrip().endswith(("?", "؟"))]
    asked = [q for q in asked if not _repeats(mark(target, found), [q]) and not _repeats(q, [mark(target, found)])][-5:]
    return {"hearing": 1, "arguments": [], "concessions": [], "issues": [{"id": "hearing_points", "status": "open"}],
            "open_bench_questions": [{"id": f"BQ-{k}", "issue_id": "hearing_points", "text": q}
                                     for k, q in enumerate(asked, 1)]}


MEMORY_QUESTION = " Do not repeat a question listed in open_bench_questions"


def live_memory_clauses(packet, body, settings, target: str) -> str:
    """the clauses the live courtroom adds to the action when a turn carries case memory, read from its own
    _prompt_payload (never copied here); the closing-question clause only where the real turn ends in a question"""
    from service.app.main import _prompt_payload
    with_memory = _prompt_payload(packet, body, settings)[1]["mandatory_action"]
    without = _prompt_payload(packet, body.model_copy(update={"case_memory": None}), settings)[1]["mandatory_action"]
    assert with_memory.startswith(without), "the live action no longer extends the same way"
    clauses = with_memory[len(without):]
    if not target.rstrip().endswith(("?", "؟")) and MEMORY_QUESTION in clauses:
        clauses = clauses[:clauses.index(MEMORY_QUESTION)]
    return clauses


def judge_example(case_id: str, turns: list[tuple[str, str]], target: str, found: dict[str, str]) -> dict:
    from service.app.config import Settings
    from service.app.diary import MODEL_WINDOW
    from service.app.main import _prompt_payload
    from service.app.models import AgentReplyData, DiarySessionRequest
    transcript = [dict(speaker="student" if who == "Counsel" else "judge", text=mark(text, found)[:4000] or "-")
                  for who, text in turns][-MODEL_WINDOW:]       # the live diary's window
    if not any(t["speaker"] == "student" for t in transcript):
        transcript.insert(0, dict(speaker="student", text="May it please the Court."))
    # D-401: the adapter is served on case-diary bench turns, which carry case memory: so do these
    body = DiarySessionRequest(case_id=case_id, user_side="appellant", round="bench", transcript=transcript,
                               prompt_version="judge_v1", case_memory=memory_for(turns, target, found))
    packet, settings = packet_for(case_id, found), Settings()
    system, payload = _prompt_payload(packet, body, settings)
    payload["mandatory_action"] = action_for(target) + live_memory_clauses(packet, body, settings, target)
    instruction = (f"{system}\n\nReturn JSON only. It must validate against this JSON Schema:\n"
                   f"{json.dumps(AgentReplyData.model_json_schema(), ensure_ascii=False)}")      # serve_qwen4.py generate
    text = mark(target, found)
    packet = packet_for(case_id, found)
    if packet.normalize_reply(text)[0] != text:              # the live courtroom's own check; raises PacketError
        raise ValueError("the live validator would rewrite this reply")
    answer = json.dumps({"speaker": "judge", "text": text}, ensure_ascii=False)
    return {"messages": [{"role": "system", "content": instruction},
                         {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                         {"role": "assistant", "content": answer}]}


def counsel_example(system: str, user: str, target: str, found: dict[str, str]) -> dict:
    on_file = "\n".join(f"- [{i}] {s}" for s, i in found.items())
    marked = mark(user, found)
    if on_file:
        marked = marked.replace("\n\nContinue as", f"\n\nAuthorities on the case file (cite by marker only):\n{on_file}\n\nContinue as", 1)
    return {"messages": [{"role": "system", "content": system}, {"role": "user", "content": marked},
                         {"role": "assistant", "content": mark(target, found)}]}


def score(role: str, target: str) -> float:
    """bench first; a turn that questions, challenges or rules; a full-sized reply"""
    s = 2.0 if role == "judge" else 1.0
    s += min(3, len(CHALLENGE.findall(target))) * 0.5
    s += 0.5 if 60 <= len(target) <= 600 else 0.0
    return s


def convert(rows: list[dict]) -> tuple[list[dict], collections.Counter]:
    out, why = [], collections.Counter()
    for r in rows:
        meta, msgs = r["meta"], r["messages"]
        target = msgs[-1]["content"]
        if garbled(target, meta["lang"]):
            why["garbled_urdu"] += 1
            continue
        turns = parse_context(msgs[1]["content"])
        found = authorities_in([t for _, t in turns] + [target])
        if residual(target, found):
            why["authority_unmarked"] += 1
            continue
        case_id = f"hearing_{meta['video_id']}".lower().replace("-", "_")
        try:
            ex = judge_example(case_id, turns, target, found) if meta["role"] == "judge" else \
                counsel_example(msgs[0]["content"], msgs[1]["content"], target, found)
        except Exception as e:                               # PacketError from the live validator, or ours
            why[f"fails_live_validator"] += 1
            continue
        ex.update(qid=f"{meta['video_id']}#{meta['turn_index']}", task=f"court_{meta['role']}_{meta['lang']}",
                  meta=dict(meta, authorities=len(found), score=score(meta["role"], target)))
        out.append(ex)
        why[f"kept_{meta['role']}"] += 1
    return out, why


def by_priority(examples: list[dict]) -> list[dict]:
    """bench turns first (round 1 serves the adapter on the courtroom's bench calls only), then counsel; inside each,
    every language spread evenly through the order, best first, so a prefix cut by the time box keeps the language mix
    and loses only the least useful turns"""
    buckets = collections.defaultdict(list)
    for e in examples:
        buckets[e["task"]].append(e)
    keyed = []
    for task, items in buckets.items():
        items.sort(key=lambda e: (-e["meta"]["score"], e["qid"]))
        keyed += [(0 if "judge" in task else 1, (k + 0.5) / len(items), e["qid"], e) for k, e in enumerate(items)]
    return [k[-1] for k in sorted(keyed, key=lambda k: k[:3])]


def run(clean: Path, out: Path, heldout: int = 60) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    stats = {}
    for split in ("train", "dev", "test"):
        rows = [json.loads(l) for l in (clean / f"{split}.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        ex, why = convert(rows)
        if split == "train":
            ex = by_priority(ex)
        stats[split] = dict(why, examples=len(ex))
        name = {"train": "train.jsonl", "dev": "dev_full.jsonl", "test": "test.jsonl"}[split]
        (out / name).write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ex), encoding="utf-8")
        if split == "dev":           # the in-run held-out loss: two thirds bench (what is served), an even spread of each
            pick = []
            for role, n in (("judge", heldout * 2 // 3), ("counsel", heldout - heldout * 2 // 3)):
                items = [e for e in ex if f"_{role}_" in e["task"]]
                step = max(1, len(items) // max(1, n))
                pick += items[::step][:n]
            (out / "heldout.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in pick), encoding="utf-8")
            stats["heldout"] = dict(collections.Counter(e["task"].split("_")[1] for e in pick))
    stats["chars_train"] = sum(len(m["content"]) for l in (out / "train.jsonl").read_text(encoding="utf-8").splitlines()
                               for m in json.loads(l)["messages"])
    (out / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    return stats


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("clean", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--heldout", type=int, default=60)
    a = ap.parse_args(argv)
    print(json.dumps(run(a.clean, a.out, a.heldout), indent=1))


if __name__ == "__main__":
    main()
