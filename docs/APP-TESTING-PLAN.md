# Full app testing on the Kaggle models: the plan (proposed, 20 Dec 2026)

**Status:** proposed, nothing built yet. It is planned while the D-399 streaming run and the D-400 offload test use the
laptop and the Kaggle accounts. Building starts after both finish. When a part is built it gets its D-entry.

**The goal:** a tester on any phone, on any network, opens the app and uses every tab against the live system: Ask
Nizam with streamed answers, Library, Judgments, Simulation and Documents. The owner starts everything with one
double-click and stops it with another. No APK is rebuilt when a Kaggle URL changes.

## 1. What runs where

```
 tester's phone (APK built once)
        │  HTTPS, test key
        ▼
 public entrance ──► laptop (WSL)
                      ├─ entrance.py :8000   one address: /v1/* → API :8080, /court/* → courtroom :8100
                      ├─ API :8080            the only part that touches Postgres (layer rule, docs/01)
                      ├─ courtroom :8100      Nomosphere service
                      ├─ Postgres 17          nizam_clean, ~15 GB
                      └─ relays :8897 / :8899 (tunnel_relay.py, D-335)
                              │                     │
                              ▼                     ▼
               Kaggle "nq-gpu-retrieval"   Kaggle "nq-courtroom-qwen4"
               8B encoder + 2 rerankers    Qwen4 writer + LoRA (answers),
               (2×T4)                      base (judge, courtroom, summaries) (2×T4)
```

Only the API reads the database, and the app talks only to the API and the courtroom, as it does today. What is new:

- the public entrance;
- a test key on both services;
- the app learning its server address at run time instead of at build time;
- one script that does what is done by hand today:
  1. `nq_live.sh push` / `gpupush`;
  2. watch for a session to start;
  3. `nq_connect.sh`;
  4. build the APK with the WSL IP.

If D-400 shows the writer can give up room with `--n-cpu-moe`, the two Kaggle sessions become one (the merged layout).
The script takes `--layout merged|two` so this plan does not wait for that result.

## 2. One writer copy already serves both the chatbot and the simulation

There is one llama-server and one copy of the Qwen4 weights. The fine-tune is a LoRA that the server holds unapplied
(`--lora-init-without-apply`, D-346). Each request says whether to use it:

| Request | Adapter |
|---|---|
| Grounded answers (`/v1/answers`) | writer LoRA, scale 1.0 (D-346) |
| Situation judge, judgment summaries | none: base (FINETUNE-QWEN4 §8) |
| Courtroom hearings (Nomosphere) | none: base (FINETUNE-QWEN4 §8) |

`nq_connect.sh` already points the courtroom at the writer's session by default (`KG_COURT_ACCOUNT` = the writer's).
So no second copy is needed for the simulation, and the merged layout keeps it that way.

**The simulation was not fine-tuned.** A separate simulation adapter was proposed (D-315) so that dialogue training
never pulls the writer toward uncited authority (INV-1). Its offered data, transcribed Supreme Court hearings, is held,
because the Court's site says ai-train=no (D-144). If such an adapter is ever trained, the same server holds both
adapters unapplied and each request picks one, so it would still be one copy. On the pinned llama.cpp build, two
things are unverified:

- whether several adapters can be held and chosen per request;
- whether requests on different adapters share a batch or take turns.

The second point matters now, even with one adapter. A hearing turn (base) and an answer (LoRA) running at once may
wait for each other. **Measure it in the dry run (§5, step 5):** one answer and one hearing started together, against
each alone.

The four writer slots (D-388) are shared by answers, judge labels and hearings. With several testers, a hearing can
wait behind answers. The dry run measures this too.

## 3. The files

| File | What it does |
|---|---|
| `tools/test_env/nq_up.sh` | The one command. (1) Preflight: Postgres up, the D-397 serving flags present, the accounts' tokens, no session already running. (2) Push the writer to the accounts with the `nizam-writer-lora` dataset (3, 9, 5) and GPU retrieval to two free accounts; keep the first to start and delete the rest (the Kaggle queue rule). (3) Wait for both tunnels. (4) Run `nq_connect.sh` with `NIZAM_TEST_KEY` set. (5) Start `entrance.py` and the public tunnel. (6) Write the connect link and its QR code. (7) Run one question and one hearing turn through the public address. (8) Print a summary: address, the session hours left, every check's result. |
| `tools/test_env/nq_down.sh` | Delete the Kaggle sessions, stop the public tunnel, the entrance and the relays (by their own pids). Keep the logs. |
| `tools/test_env/nq_status.sh` | One line per part: each Kaggle session (time left), relay, API, courtroom, entrance and public address. Warns when a session has under 30 minutes left. |
| `NQ-Test-Up.cmd`, `NQ-Test-Down.cmd` (repo root) | The double-clicks. Each runs `wsl bash tools/test_env/nq_up.sh` (or `nq_down.sh`) and keeps the window open with the summary. |
| `tools/test_env/entrance.py` | One public address for both services: `/court/*` goes to :8100, everything else to :8080. It passes event streams piece by piece, as `tunnel_relay.pass_stream` does (D-399), so streamed answers are not held back. Stdlib only, with tests. |
| `nizam/api/test_access.py` | Off unless `NIZAM_TEST_KEY` is set. When it is set, every route except `/health` needs `Authorization: Bearer <key>` or `X-Nizam-Test-Key`. The comparison is constant-time. A refusal is a problem response that never echoes the key, and the key is never logged. A per-key request ceiling keeps one tester from filling the writer's slots. Tests cover a missing key, a wrong key, the right key, and the key never appearing in a log line. |
| `simulation/service/app/test_access.py` | The same guard for the courtroom service. |
| `apps/mobile/lib/data/server_config.dart` | The server address and key, stored on the device. The defaults still come from `--dart-define`, so the emulator build is unchanged. Both HTTP clients (library/answers and Nomosphere) read it and send the key. |
| App: connect link | `nizam://connect?u=<address>&k=<key>`. An Android intent filter opens the app from the QR code, saves the address and shows "Connected to the test server", or what failed. A "Test server" row in settings shows the address, its health and "Forget". |
| `tools/test_env/build_test_apk.sh` | Builds the tester APK once, with no address baked in. A new Kaggle URL only needs a new QR code, not a new APK. |
| `tools/test_env/README.md` | Two pages for the team: start, share the QR, stop, and what each failure line means. |

The key lives in a 0600 file in `~/.nq/`. It is never printed in full, never committed and never sent anywhere but
the QR code (nizam-security).

## 4. The public entrance (verified 20 Dec 2026; the owner chooses)

| Option | Address | Cost | Streaming and limits (official pages, read 20 Dec) |
|---|---|---|---|
| Cloudflare quick tunnel | new hostname on every start | free | **"SSE is not supported"**; 200 requests in flight; no uptime guarantee; "for testing and development" ([trycloudflare](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/do-more-with-tunnels/trycloudflare/)). **Ruled out for the app:** `/v1/answers/stream` is an event stream |
| Cloudflare named tunnel | fixed, on our own domain | tunnel free (Zero Trust Free plan, 50 users); needs a domain added to Cloudflare. A .com at Cloudflare Registrar is at cost; ~$11.17/yr per a third-party tracker, **unconfirmed** until seen in Cloudflare's search | Event streams pass when the origin sends `Content-Type: text/event-stream`. Proxy read timeout is 125 s, changeable only on Enterprise. Community reports of 524s on idle streams are answered with an early comment and a heartbeat every ~15 s |
| Tailscale Funnel | fixed (`device.tailnet.ts.net`) | free Personal plan (non-commercial, 6 users); Funnel "available for all plans", **in beta** | Ports 443/8443/10000, TLS only; "non-configurable bandwidth limits" with no figures; nothing stated on streaming or timeouts. Traffic goes through Tailscale's relays |
| ngrok free | one fixed dev domain (`*.ngrok-free.app`) | free | 1 GB out and 20,000 requests a month, then 403 until the 1st. The warning page hits only GETs with a browser User-Agent, not the app's HTTP client |

**Deeper: the team may not need a public entrance at all.** Tailscale's ordinary private network (not Funnel) puts
the laptop and each tester's phone on one private network. Each person installs the Tailscale app once. The Personal
plan is free for up to 6 users, which covers the four of us and two more.

- Nothing is public, so there is no test key to leak.
- Streams are a plain encrypted connection end to end, with no proxy buffering and no 125 s limit.
- The address is fixed (a MagicDNS name or a 100.x address), so the QR code is made once.

The work it needs:

- Tailscale on Windows;
- the WSL services reached from it: WSL's mirrored networking, or a `netsh portproxy` for :8000;
- the 6-user ceiling and the app's cleartext-HTTP rule are checked in build step 2.

**Recommendation, by who tests:**

- **Team only (≤ 6 people): Tailscale private network.** Free, private, and streaming has no proxy in the way.
- **Outside testers: Cloudflare named tunnel on our own domain**, with the test key and the keep-alive below.

**If only one public option is wanted:**

- **First choice: Cloudflare named tunnel on a domain bought at cost.** It is the only option whose streaming support
  is documented, and the address never changes.
- **Free alternative: Tailscale Funnel.** It is stable and costs nothing. It is in beta and its limits are not
  published, so streaming must be shown working in build step 2 before testers rely on it.
- **ngrok's** 1 GB a month is likely too small for a team test month: an answer's events and a law's text are tens of
  KB each.

**What this changes in the build:**

- `entrance.py` sends an SSE comment at once, then one every 15 s while an answer stream is quiet. That covers the
  125 s timeout and the reported idle-stream 524s.
- Long non-streamed calls go through the stream route or are kept under 125 s.
- The QR code still carries the address, so changing the option later changes no app code.

**Today's writer link uses a quick tunnel too.** The writer's link from Kaggle to the laptop also runs on a quick
tunnel, whose page says event streams are not supported. D-399's pass B shows whether the writer's stream actually
arrives piece by piece through it: the relay's stream counts and the time to the first drafting event against the
writer's own first token. If it arrives as one piece, the app still gets the answer unchanged but no live progress.
The fix would then be on the Kaggle side (a named tunnel there too), not in the app.

## 5. Build order (one slice at a time, each finished before the next)

1. **Test key:** `test_access.py` for the API, then for the courtroom, with tests. Nothing public before this exists.
2. **The entrance and the public tunnel**, tested with curl from a phone on mobile data: health, one search, one
   streamed answer, one hearing turn.
3. **`nq_up.sh` / `nq_down.sh` / `nq_status.sh` and the `.cmd` files**, run end to end once from a cold laptop, timed.
4. **The app:** `server_config.dart`, the connect link, the settings row; Flutter tests; the APK built once.
5. **Dry run with one teammate's phone away from the home network:**
   - every tab;
   - two people at once;
   - an answer and a hearing started together (§2);
   - times recorded per stage, from the INV-3 record and the D-399 report.

## 6. Limits that stay true in this setup

- **The laptop is the server.** It must stay on and awake, with WSL running, and the screen may lock. Windows sleep
  must be off while testing; `nq_up.sh` checks the power plan and says so.
- **Kaggle sessions end.** Today's push gives 6 hours (`NQ_TIMEOUT`, 21,600 s). `nq_status.sh` warns before the end.
  `nq_up.sh` run again starts fresh sessions; the QR code changes and the APK does not.
- **No anonymous mode yet** (docs/11). Questions are stored in the INV-3 record on the laptop. Testers are told not
  to type real personal matters. The test key keeps strangers out; it does not make the system private.
- **No fallback** while a model is down: the app says the models are down (owner, D-364). Testers will see this
  between sessions.
- **The golden test split is not used** (spent, D-347). The dry run measures time and behaviour, not accuracy.

## 7. Not proposed: the database on Kaggle

A laptop-free setup would put Postgres in a third Kaggle session:

- PostgreSQL 17 with pgvector, pg_search, ltree and btree_gist, installed without Docker, so the digest-pinned image
  could not be used (docs/03);
- the ~15 GB database restored at every session start, from a private dataset;
- one more public tunnel;
- ParadeDB publishes no `pg_search` package for Ubuntu 22.04, only for Debian 12/13 and Ubuntu 24.04/26.04
  (v0.28.3, read 20 Dec). On an older image it would be built from source.

It costs a session, a restore wait every time, and a server that is not the pinned one. It gains only freedom from the
laptop. If the laptop has to go, the better path is a rented machine (the RunPod A6000 trial, 20 Dec), which runs
everything in one place with no tunnels between the parts.

## 8. What the owner decides

1. The public entrance (§4), once the vendor check is back.
2. Who tests: the team only, or outside testers too. Outside testers need the privacy notice in the app first.
3. The Kaggle layout, after D-400: merged (one session) or two.
