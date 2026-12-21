"""court_status.py [RUN]: how far the courtroom adapter's Modal run is, what is left, and what it has cost (D-403).

Reads the run's files on the private Volume `nizam-court` (nothing is started, nothing is billed but a few kB read):
  /runs/RUN/train_log.jsonl   one line an example trained (loss, seconds, its pass)
  /runs/RUN/console.log       the trainer's own lines (steps, the time box's plan, checkpoints)
  /runs/RUN/budget.json       the time box over every session
  /runs/RUN/sessions.jsonl    each session's machine and hourly rate (written by court_train_modal.train)
  /runs/RUN/ckpt/, summary.json
and asks Modal whether the app is still running and what the workspace has been billed this month.

  wsl bash /mnt/e/Nizam_e_Qanoon/tools/modal/court_status.sh                 # once
  wsl bash /mnt/e/Nizam_e_Qanoon/tools/modal/court_status.sh court-2p 10     # again every 10 minutes (Ctrl+C stops it)

It says the stage (loading, preflight, training, held-out loss, finished), the last line the trainer wrote and how long
ago, the examples done (judge and counsel), the loss, the speed by the wall clock, the finish time in PKT, the
checkpoints, the time box, and the cost so far and at the end.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import re
import statistics
import subprocess
import sys
import time

import modal

CPU_PER_CORE_HOUR, MEMORY_PER_GIB_HOUR = 0.0473, 0.008
PKT = dt.timezone(dt.timedelta(hours=5))


def read(vol, path: str) -> str | None:
    try:
        return b"".join(vol.read_file(path)).decode("utf-8", "replace")
    except Exception:                                        # noqa: BLE001 - not written yet
        return None


def clock(t: float) -> str:
    return dt.datetime.fromtimestamp(t, PKT).strftime("%d %b %H:%M")


def hm(seconds: float) -> str:
    m = int(round(seconds / 60))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def modal_cli(*args: str) -> str:
    exe = sys.executable.replace("/python", "/modal")
    try:
        return subprocess.run([exe, *args], capture_output=True, text=True, timeout=60).stdout
    except Exception as e:                                   # noqa: BLE001
        return f"({e})"


def app_running() -> bool:
    """the training app has a live container (Modal's table wraps names across lines, so read its JSON)"""
    try:
        apps = json.loads(modal_cli("app", "list", "--json") or "[]")
    except json.JSONDecodeError:
        return False
    return any(a.get("description") == "nizam-court-train" and a.get("state") != "stopped"
               and str(a.get("tasks", "0")) not in ("0", "") for a in apps)


def stamped(console: str) -> list[tuple[float, str]]:
    """the trainer's lines with their time (it prints HH:MM:SS in UTC), as epoch seconds; days counted across midnight"""
    out, day, prev = [], dt.datetime.now(dt.timezone.utc).date(), None
    lines = [ln for ln in console.splitlines() if re.match(r"\d\d:\d\d:\d\d ", ln)]
    # walk back from now: the last line is today (UTC), a later clock reading on an earlier line is the day before
    for ln in reversed(lines):
        hh, mm, ss = map(int, ln[:8].split(":"))
        t = dt.datetime(day.year, day.month, day.day, hh, mm, ss, tzinfo=dt.timezone.utc)
        if prev is not None and t > prev:
            day -= dt.timedelta(days=1)
            t -= dt.timedelta(days=1)
        prev = t
        out.append((t.timestamp(), ln[9:]))
    return out[::-1]


def stage(lines: list[tuple[float, str]], summary) -> str:
    if summary:
        return "finished"
    for _, ln in reversed(lines):
        m = re.match(r"shard (\d+)/(\d+)", ln)
        if m:
            return f"loading the model (shard {m.group(1)} of {m.group(2)}, ~7 min in all)"
        if ln.startswith("step "):
            return "training"
        if ln.startswith("checkpoint"):
            m = re.search(r"examples (\d+)/(\d+)", next((x for _, x in reversed(lines) if x.startswith("step ")), ""))
            return "held-out loss (training done)" if m and m.group(1) == m.group(2) else "training"
        if ln.startswith("preflight"):
            return "first step (compiling, a few minutes)"
        if ln.startswith(("loaded", "initialised", "resumed", "time box")):
            return "preflight: the heaviest batch, compiling (a few minutes)"
        if ln.startswith("tokenized"):
            return "starting"
    return "starting"


def main(run: str = "court-2p", watch: str = "0") -> int:
    while True:
        report(run)
        if not float(watch):
            return 0
        time.sleep(float(watch) * 60)
        print("\n" + "-" * 72 + "\n")


def report(run: str) -> int:
    vol = modal.Volume.from_name("nizam-court")
    base = f"/runs/{run}"
    data = read(vol, "/data/p2/train.jsonl") or ""
    tasks = [json.loads(x)["task"] for x in data.splitlines() if x.strip()]
    total = len(tasks)
    role = lambda t: "judge" if t.startswith("court_judge") else "counsel"   # noqa: E731
    totals = collections.Counter(role(t) for t in tasks)
    log = [json.loads(x) for x in (read(vol, f"{base}/train_log.jsonl") or "").splitlines() if x.strip()]
    console = read(vol, f"{base}/console.log") or ""
    budget = json.loads(read(vol, f"{base}/budget.json") or "null")
    sessions = [json.loads(x) for x in (read(vol, f"{base}/sessions.jsonl") or "").splitlines() if x.strip()]
    summary = json.loads(read(vol, f"{base}/summary.json") or "null")
    running = app_running()
    now = time.time()
    lines = stamped(console)

    print(f"Courtroom adapter, phase 2 ({run}) at {clock(now)} PKT")
    print("Status:", "FINISHED" if summary else ("RUNNING" if running else
                                                  ("NOT RUNNING (stopped or preempted)" if log or sessions
                                                   else "not started")))
    if not sessions and not log:
        return 0
    if lines:
        quiet = now - lines[-1][0]
        print(f"Stage:            {stage(lines, summary)}")
        print(f"Last log line:    {clock(lines[-1][0])} PKT ({hm(quiet)} ago): {lines[-1][1][:110]}"
              + ("   <- quiet for long: check it" if running and quiet > 15 * 60 else ""))

    # what is done and what is planned
    done = len(log)
    by = collections.Counter(role(r["task"]) for r in log)
    steps = [(int(a), int(b)) for a, b in re.findall(r"step (\d+)/(\d+)", console)]
    plan = re.findall(r"deadline: (\d+) of (\d+) steps fit", console)
    accum = next((int(f[f.index("--accum") + 1]) for f in [s["flags"] for s in sessions] if "--accum" in f), 8)
    planned_steps = steps[-1][1] if steps else (int(plan[-1][0]) if plan else -(-total // accum))
    planned = min(total, planned_steps * accum)
    print(f"\nExamples trained: {done:,} of {total:,} ({100 * done / max(1, total):.1f}%)"
          f"  -  judge {by['judge']:,}/{totals['judge']:,}, counsel {by['counsel']:,}/{totals['counsel']:,}")
    print(f"Optimizer steps:  {steps[-1][0] if steps else 0} of {planned_steps} planned"
          + (f"  (the time box fits {planned:,} examples; {total - planned:,} would be left out)"
             if planned < total else "  (the whole set fits the time box)"))
    if log:
        first, last = log[:50], log[-50:]
        print(f"Loss:             first 50 examples {statistics.mean(r['loss'] for r in first):.3f}  ->  "
              f"last 50 {statistics.mean(r['loss'] for r in last):.3f}")
        for who in ("judge", "counsel"):
            mine = [r["loss"] for r in log if role(r["task"]) == who]
            if mine:
                print(f"  {who:8}        {len(mine):,} trained, mean of the last 50: "
                      f"{statistics.mean(mine[-50:]):.3f}")
        recent = log[-100:]
        spe = statistics.mean(r["seconds"] for r in recent)          # GPU time an example, inside its pass
        # the wall clock between step lines (optimizer and logging included), over the last 20 steps
        st = [(t, int(m.group(1))) for t, x in lines if (m := re.search(r"examples (\d+)/", x)) and x.startswith("step ")]
        wall = None
        if len(st) >= 3:
            a0, b0 = st[max(1, len(st) - 21)], st[-1]        # the session's first step compiles: left out
            if b0[1] > a0[1]:
                wall = (b0[0] - a0[0]) / (b0[1] - a0[1])
        print(f"Speed:            {wall or spe:.2f} s an example"
              + (" (wall clock over the last steps)" if wall else "")
              + f"; passes of {statistics.mean(r.get('batch', 1) for r in recent):.1f} examples, "
              f"{spe:.2f} s an example inside them; peak {max(r.get('peak_gib') or 0 for r in recent):.1f} GiB")
        if not summary:
            left = max(0, planned - done) * (wall or spe) + 6 * 60
            print(f"Left:             {max(0, planned - done):,} examples, about {hm(left)} "
                  f"(ends about {clock(now + left)} PKT, held-out loss included)")

    # the time box and the checkpoints
    if budget:
        used = sum(max(0.0, s.get("last", s["start"]) - s["start"]) for s in budget["sessions"])
        print(f"\nTime box:         {hm(used)} used of {budget['deadline_minutes']} min, "
              f"{len(budget['sessions'])} session(s)" + (" (a restart after preemption resumes)" if
                                                         len(budget['sessions']) > 1 else ""))
    try:
        ck = sorted(vol.listdir(f"{base}/ckpt"), key=lambda e: e.path)
        print("Checkpoints:      " + (", ".join(f"{e.path.rsplit('/', 1)[-1]} ({clock(e.mtime)})" for e in ck)
                                      or "none yet (the first comes ~10 min into training)"))
    except Exception:                                        # noqa: BLE001
        print("Checkpoints:      none yet (the first comes ~10 min into training)")
    if read(vol, f"{base}/adapter-latest/step.json"):
        print("Usable adapter:   adapter-latest, step", json.loads(read(vol, f"{base}/adapter-latest/step.json"))["opt_step"])

    # what it has cost: each session from its start to the next session's start (or now, or the end)
    cost = 0.0
    end_all = now if not summary else (budget["sessions"][-1].get("last", now) + 6 * 60 if budget else now)
    for k, s in enumerate(sessions):
        end = sessions[k + 1]["start"] if k + 1 < len(sessions) else (end_all if (running or summary) else
                                                                    (budget["sessions"][-1].get("last", now)
                                                                     if budget else now))
        hourly = s["gpu_per_hour"] + s["cpu"] * CPU_PER_CORE_HOUR + s["memory_gib"] * MEMORY_PER_GIB_HOUR
        cost += max(0.0, end - s["start"]) / 3600 * hourly
    if sessions:
        s = sessions[-1]
        hourly = s["gpu_per_hour"] + s["cpu"] * CPU_PER_CORE_HOUR + s["memory_gib"] * MEMORY_PER_GIB_HOUR
        line = f"\nCost of this run: ~${cost:.2f} so far ({s['gpu']}, ${hourly:.2f} an hour with CPU and RAM)"
        if log and not summary:
            line += f"; ~${cost + left / 3600 * hourly:.2f} when it ends"
        print(line)
    billed = re.search(r"Metered Cost:\s*\$?([\d.,]+)", modal_cli("billing", "summary"))
    if billed:
        print(f"Modal's own meter this month (whole workspace, can lag): ${billed.group(1)} of the $30 credit")

    if summary and summary.get("heldout"):
        h = summary["heldout"]
        print(f"\nHeld-out loss: {h['mean']:.3f}  (phase 1: 2.542, base: 3.457)")
        for t, v in sorted(h["by_task"].items()):
            print(f"  {t:28} {v:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
