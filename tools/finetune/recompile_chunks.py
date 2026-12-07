"""recompile_chunks.py EXPORT OUT SETS CONFIG CHUNK [CHUNK ...] : chunks of a full run, compiled again by today's
compiler, for another writer (D-273).

The full run (full_export.py) fixed its prompts at export, under the policy then in code (full1: nizam.policy/7). To
let another writer answer the same questions on the policy now served, each prompt of EXPORT/chunk-NN is compiled
again from its stored packet, the packet the export used (found in SETS as gather_replies.py finds it), keeping its
qid and its candidate count k. Nothing is re-retrieved, trimmed or reordered.

Check, per prompt: the recompiled user message holds the same EVIDENCE text as the exported one, byte for byte, so
only the policy's words differ. A prompt that fails the check, or whose packet is missing, stops the run.

OUT/chunk-NN/{prompts.jsonl, config.json} (CONFIG, a JSON file, is the kernel config: models, k, temperature, budget,
parallel) and OUT/manifest.json (EXPORT's manifest with today's policy, the chunks recompiled and their source),
read by gen_chain.sh and gather_replies.py exactly as a full_export.py export.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from nizam.generation.contracts import TRAINING_READING_LEVEL, GenerationRequest  # noqa: E402
from nizam.generation.packet import from_record  # noqa: E402
from nizam.generation.prompt import POLICY_VERSION, compile_prompt  # noqa: E402
from nizam.generation.providers.openai_compat import inline_refs  # noqa: E402


def rows(p: Path) -> list[dict]:
    return [json.loads(x) for x in open(p, encoding="utf-8")]


def evidence(messages: list[dict]) -> str:
    """the EVIDENCE block of the user message: from its header to the end"""
    user = next(m["content"] for m in messages if m["role"] == "user")
    i = user.find("\nEVIDENCE:\n")
    if i < 0:
        i = user.find("EVIDENCE:\n")
    if i < 0:
        raise ValueError("no EVIDENCE block in the user message")
    return user[i:]


def packets_for(export: Path, sets: Path, qids: set[str]) -> dict[str, dict]:
    by = json.loads((export / "manifest.json").read_text(encoding="utf-8"))["by"]
    sources = sorted({k.split(":", 1)[0] for k in by} - {"garbled", "heldout", "over-cap"})
    found: dict[str, tuple[str, dict]] = {}
    for s in sources:
        p = sets / s / "prompts.jsonl"
        if not p.exists():
            raise SystemExit(f"{p} missing: is {sets} the directory the export was built from?")
        for x in open(p, encoding="utf-8"):
            r = json.loads(x)
            if r["qid"] not in qids:
                continue
            if r["qid"] in found and found[r["qid"]][0] != s:
                raise SystemExit(f"qid {r['qid']} is in both {found[r['qid']][0]} and {s}")
            found[r["qid"]] = (s, r["packet"])
    return {q: v[1] for q, v in found.items()}


def recompile(export: Path, out: Path, sets: Path, config: dict, chunks: list[str]) -> dict:
    report = dict(policy=POLICY_VERSION, chunks={})
    for c in chunks:
        old = rows(export / f"chunk-{c}" / "prompts.jsonl")
        packets = packets_for(export, sets, {r["qid"] for r in old})
        lost = [r["qid"] for r in old if r["qid"] not in packets]
        if lost:
            raise SystemExit(f"chunk {c}: {len(lost)} prompts have no packet, e.g. {lost[:5]}")
        new, same_policy = [], 0
        for r in old:
            pr = compile_prompt(GenerationRequest(request_id=r["qid"], task="legal_answer",
                                                  packet=from_record(packets[r["qid"]]),
                                                  reading_level=TRAINING_READING_LEVEL))
            msgs = list(pr.messages)
            if evidence(msgs) != evidence(r["messages"]):
                raise SystemExit(f"chunk {c} {r['qid']}: the recompiled EVIDENCE differs from the exported one")
            same_policy += msgs == r["messages"]
            new.append(dict(qid=r["qid"], request_id=r["request_id"], messages=msgs,
                            json_schema=inline_refs(pr.json_schema), k=r["k"]))
        d = out / f"chunk-{c}"
        d.mkdir(parents=True, exist_ok=True)
        with open(d / "prompts.jsonl", "w", encoding="utf-8") as f:
            for r in new:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        (d / "config.json").write_text(json.dumps(config))
        report["chunks"][c] = dict(prompts=len(new), candidates=sum(r["k"] for r in new),
                                   unchanged_messages=same_policy)
    man = json.loads((export / "manifest.json").read_text(encoding="utf-8"))
    rev = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    man.update(policy=POLICY_VERSION, revision=rev, recompiled_from=dict(export=str(export), policy=man["policy"]),
               chunks=[dict(name=f"chunk-{c}", **report["chunks"][c]) for c in chunks])
    (out / "manifest.json").write_text(json.dumps(man, indent=1))
    return report


if __name__ == "__main__":
    if len(sys.argv) < 6:
        raise SystemExit(__doc__)
    cfg = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
    print(json.dumps(recompile(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), cfg, sys.argv[5:]), indent=1))
