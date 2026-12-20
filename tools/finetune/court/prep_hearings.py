"""Clean the lawyer's hearing set for the courtroom adapter (docs/FINETUNE-HEARINGS-PLAN.md §3, steps 1, 6, 7).

Deterministic only. Every change is logged, and each dropped example is logged with its reason; the counts go to stats.json.
- speech-recognition noise: fillers ("uh", "um") and a word said twice in a row are removed, in targets and context;
- a cut-off target (ends in "..." or "…") or one under MIN_WORDS words is dropped;
- court language is kept (owner, 20 Dec): "Mr. Khan", "Khawaja sahib", "Justice Ali", "My Lord" keep their form of
  address and only the real name becomes a pseudonym, consistent within a hearing; anything else that looks like a
  person's name is listed for the model + person pass (step 2), never guessed here;
- targets: English only by default (the courtroom writes English and translates afterwards, D-367); Urdu and mixed
  turns stay in the context;
- splits: test = the set's own 3 held-out hearings; dev = DEV_HEARINGS whole train hearings; no hearing in two splits.

Usage: python tools/finetune/court/prep_hearings.py RAW_DIR OUT_DIR [--targets en|all]
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

MIN_WORDS = 6
DEV_HEARINGS = 2

FILLER = re.compile(r"(?<![\w'])(?:uh+|um+|uhm+|erm|hmm+)(?![\w'])[,.]?\s*", re.IGNORECASE)
# a word (Latin or Urdu script) said twice or more in a row: "practicability practicability"
REPEAT = re.compile(r"\b(\w+)(?:\s+\1\b)+", re.IGNORECASE | re.UNICODE)
CUT = ("...", "…")

# Court language is kept: how the bench and the bar address each other ("Mr. Khan", "Khawaja sahib", "Justice Ali",
# "My Lord", "learned counsel") is part of what the adapter learns (owner, 20 Dec). Only the real person is withheld
# (D-131, D-314): the name becomes a pseudonym, the same one for the same person throughout a hearing, female names for
# female forms of address. The form of address itself never changes.
_NAME = r"[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?"
MALE = ["Ahmed", "Raza", "Tariq", "Imran", "Kamran", "Naveed", "Shahid", "Asif", "Bilal", "Faisal", "Haroon", "Javed",
        "Khalid", "Majid", "Nadeem", "Qasim", "Rashid", "Saleem", "Usman", "Waqar", "Yasir", "Zahid", "Arif", "Danish"]
FEMALE = ["Ayesha", "Fatima", "Saima", "Nadia", "Rabia", "Sana", "Hina", "Farah", "Amina", "Zara", "Mehreen", "Sadia"]
FEMALE_FORMS = re.compile(r"^(?:Mrs\.?|Ms\.?|Mst\.?|Mussammat|Begum)$", re.IGNORECASE)
PREFIXED = re.compile(rf"\b(Mr\.?|Mister|Mrs\.?|Ms\.?|Mst\.?|Mussammat|Begum|Advocate|(?:Chief\s+)?Justice)\s+({_NAME})")
SUFFIXED = re.compile(rf"\b({_NAME})\s+((?i:sahib|sahab|saheb|sahiba))\b")   # the name stays case-sensitive
# speech recognition often writes the name in lower case ("azmat sahib's note"); one word, and not a court word
LOWER_SUFFIXED = re.compile(r"\b([a-z]{3,})\s+(sahib|sahab|saheb|sahiba)\b")
NOT_NAMES_LATIN = {"judge", "justice", "chief", "learned", "counsel", "the", "his", "her", "your", "our", "their", "this",
                   "that", "attorney", "advocate", "general", "and", "with", "from", "for", "sir", "janab", "jinab", "bhai"}
# the same in Urdu script: "<name> صاحب"; "جج صاحب" (the judge) and other court words keep their form
URDU_SUFFIXED = re.compile(r"(?<!\S)(\S{2,})\s+(صاحب|صاحبہ)(?=[\s،۔.,!?؟]|$)")
NOT_NAMES_URDU = {"جج", "وکیل", "جناب", "چیف", "اٹارنی", "ایڈووکیٹ", "سر", "آپ", "یہ", "وہ", "اس", "ان", "کے", "کی", "کو",
                  "جسٹس", "صدر", "وزیر", "سیکرٹری", "کمشنر", "چیئرمین", "لارڈ", "مائی", "فاضل", "محترم", "میرے", "ہمارے", "بھائی"}
URDU_MALE = ["احمد", "رضا", "طارق", "عمران", "کامران", "نوید", "شاہد", "آصف", "بلال", "فیصل", "ہارون", "جاوید"]
URDU_FEMALE = ["عائشہ", "فاطمہ", "صائمہ", "نادیہ", "رابعہ", "ثنا"]


def pseudonym(name: str, key: str, female: bool) -> str:
    """The same pseudonym for the same name within one hearing (key); deterministic."""
    pool = FEMALE if female else MALE
    h = int(hashlib.sha256(f"{key}|{name.lower()}".encode()).hexdigest(), 16)
    return pool[h % len(pool)]


# words that look like names but are not people (courts, places, institutions, the bench's forms of address)
NOT_PEOPLE = {
    "Sir", "Lord", "Lords", "Lordship", "Lordships", "Lady", "Ladies", "Court", "Bench", "Counsel", "Article", "Section",
    "Constitution", "Pakistan", "Punjab", "Sindh", "Balochistan", "Islamabad", "Lahore", "Karachi", "Peshawar",
    "Supreme", "High", "Election", "Commission", "Government", "Federal", "Assembly", "National", "Senate", "State",
    "Parliament", "Act", "Order", "Rules", "Ordinance", "President", "Prime", "Minister", "Chief", "Attorney", "General",
    "Advocate", "The", "This", "That", "And", "But", "Now", "So", "Yes", "No", "Please", "Kindly", "If", "In", "It",
    "We", "You", "Your", "My", "Our", "They", "He", "She", "What", "Why", "How", "When", "Where", "Which", "Who", "Is",
    "Are", "Was", "Not", "Then", "There", "Here", "Let", "May", "Can", "Ok", "Okay", "Mr", "Mrs", "Ms", "Justice",
}
CAPITALISED = re.compile(r"\b[A-Z][a-z]{2,}\b")


def clean_text(text: str) -> tuple[str, list[str]]:
    """Remove speech-recognition noise; return the text and what was changed."""
    changes = []
    out = FILLER.sub("", text)
    if out != text:
        changes.append("filler")
    rep = REPEAT.sub(r"\1", out)
    if rep != out:
        changes.append("repeat")
    rep = re.sub(r"[ \t]+", " ", rep).strip()
    return rep, changes


def withhold_names(text: str, key: str = "") -> tuple[str, list[str]]:
    """Real names after a form of address become pseudonyms; the form of address is kept. Returns the names replaced."""
    replaced = []

    def pre(m: re.Match) -> str:
        replaced.append(m.group(2))
        return f"{m.group(1)} {pseudonym(m.group(2), key, bool(FEMALE_FORMS.match(m.group(1))))}"

    def suf(m: re.Match) -> str:
        replaced.append(m.group(1))
        return f"{pseudonym(m.group(1), key, m.group(2).lower() == 'sahiba')} {m.group(2)}"

    def lower(m: re.Match) -> str:
        if m.group(1) in NOT_NAMES_LATIN:
            return m.group(0)
        replaced.append(m.group(1))
        return f"{pseudonym(m.group(1), key, m.group(2) == 'sahiba').lower()} {m.group(2)}"

    def urdu(m: re.Match) -> str:
        if m.group(1) in NOT_NAMES_URDU:
            return m.group(0)
        replaced.append(m.group(1))
        pool = URDU_FEMALE if m.group(2) == "صاحبہ" else URDU_MALE
        h = int(hashlib.sha256(f"{key}|{m.group(1)}".encode()).hexdigest(), 16)
        return f"{pool[h % len(pool)]} {m.group(2)}"

    text = PREFIXED.sub(pre, text)
    text = SUFFIXED.sub(suf, text)
    text = LOWER_SUFFIXED.sub(lower, text)
    text = URDU_SUFFIXED.sub(urdu, text)
    return text, replaced


def name_candidates(text: str) -> set[str]:
    """Capitalised words that may be people, for the model + person pass; never replaced here."""
    return {w for w in CAPITALISED.findall(text) if w not in NOT_PEOPLE}


def is_fragment(target: str) -> str | None:
    t = target.rstrip()
    if t.endswith(CUT):
        return "cut_off"
    if len(t.split()) < MIN_WORDS:
        return "too_short"
    return None


def prep_example(row: dict, targets: str) -> tuple[dict | None, dict]:
    """One example -> (cleaned example or None, log entry)."""
    meta = row["meta"]
    msgs = row["messages"]
    log = {"video_id": meta["video_id"], "turn_index": meta["turn_index"], "role": meta["role"], "lang": meta["lang"]}
    if targets == "en" and meta["lang"] != "en":
        log["dropped"] = "target_language"
        return None, log
    out_msgs, changes, names = [], [], []
    for m in msgs:
        content = m["content"]
        if m["role"] != "system":
            content, ch = clean_text(content)
            content, nm = withhold_names(content, meta["video_id"])
            changes += [f"{m['role']}:{c}" for c in ch]
            names += nm
        out_msgs.append({"role": m["role"], "content": content})
    reason = is_fragment(out_msgs[-1]["content"])
    if reason:
        log["dropped"] = reason
        return None, log
    log.update(changes=sorted(set(changes)), names_replaced=names)
    cand = sorted(name_candidates(out_msgs[-1]["content"]) | name_candidates(out_msgs[1]["content"]))
    log["name_candidates"] = cand
    return {"messages": out_msgs, "meta": dict(meta)}, log


def dev_hearings(rows: list[dict], n: int = DEV_HEARINGS) -> list[str]:
    """Whole train hearings for dev: the ones nearest the median size, ties by id (deterministic)."""
    sizes = collections.Counter(r["meta"]["video_id"] for r in rows)
    ordered = sorted(sizes.values())
    median = ordered[len(ordered) // 2]
    return sorted(sorted(sizes, key=lambda v: (abs(sizes[v] - median), v))[:n])


def run(raw: Path, out: Path, targets: str = "en") -> dict:
    out.mkdir(parents=True, exist_ok=True)
    stats: dict = {"targets": targets, "inputs": {}, "dropped": collections.Counter(), "kept": {}, "changes": collections.Counter()}
    splits: dict[str, list[dict]] = {"train": [], "dev": [], "test": []}
    logs = []
    train_rows = [json.loads(l) for l in (raw / "train.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    test_rows = [json.loads(l) for l in (raw / "eval.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    for name in ("train.jsonl", "eval.jsonl"):
        stats["inputs"][name] = hashlib.sha256((raw / name).read_bytes()).hexdigest()
    test_ids = {r["meta"]["video_id"] for r in test_rows}
    if test_ids & {r["meta"]["video_id"] for r in train_rows}:
        raise SystemExit("a held-out hearing is also in train")
    dev_ids = set(dev_hearings(train_rows))
    stats["dev_hearings"] = sorted(dev_ids)
    stats["test_hearings"] = sorted(test_ids)
    all_candidates = collections.Counter()
    for split_rows, default in ((train_rows, "train"), (test_rows, "test")):
        for row in split_rows:
            ex, log = prep_example(row, targets)
            split = "dev" if row["meta"]["video_id"] in dev_ids else default
            log["split"] = split
            logs.append(log)
            if ex is None:
                stats["dropped"][f"{split}:{log['dropped']}"] += 1
                continue
            for c in log["changes"]:
                stats["changes"][c] += 1
            stats["changes"]["names_replaced"] += len(log["names_replaced"])
            all_candidates.update(log["name_candidates"])
            splits[split].append(ex)
    for split, rows in splits.items():
        (out / f"{split}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        stats["kept"][split] = dict(collections.Counter(f"{r['meta']['role']}_{r['meta']['lang']}" for r in rows), total=len(rows))
    (out / "changes.jsonl").write_text("".join(json.dumps(l, ensure_ascii=False) + "\n" for l in logs), encoding="utf-8")
    (out / "name_candidates.json").write_text(json.dumps(all_candidates.most_common(), ensure_ascii=False, indent=1), encoding="utf-8")
    stats["dropped"] = dict(stats["dropped"])
    stats["changes"] = dict(stats["changes"])
    stats["name_candidate_words"] = len(all_candidates)
    (out / "stats.json").write_text(json.dumps(stats, indent=1, ensure_ascii=False), encoding="utf-8")
    return stats


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("raw", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--targets", choices=["en", "all"], default="en")
    a = ap.parse_args(argv)
    print(json.dumps(run(a.raw, a.out, a.targets), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
