# The API's logs

What the server writes down, where, for how long, and how to read it. Decided in D-427 and D-428.

## The two files

| File | What is in it | Kept |
|---|---|---|
| `logs/api-requests.jsonl` | one JSON line per request | 14 days, a new file each midnight UTC (`api-requests.jsonl.2026-12-28`) |
| `logs/api.log` | what the server prints: start-up, warnings, the traceback of a route that failed | until the API is next started |

`logs/` is in `.gitignore`. Neither file is ever committed, exported or put in the teammate kit.

## One line

```json
{"ts": "2026-12-28T11:02:31.114Z", "id": "9f1c...", "method": "GET", "path": "/v1/law/instruments",
 "route": "/v1/law/instruments", "query": "q=tenancy&as_of=2026-12-28", "status": 200, "ms": 41, "client": "172.22.238.x"}
```

| Field | Meaning |
|---|---|
| `id` | also returned to the app as the `X-Request-Id` header, so a reader's report can be matched to its line |
| `route` | the route that served it, so `/v1/law/provisions/{id}` counts as one route |
| `query` | the words after `?` in the address. **Library and judgment search words are here** (owner's ruling, D-427). The time-limit routes' and the where-to-go route's are not: what somebody says there is their own trouble, not a search (D-469, D-477) |
| `status`, `ms` | the reply's code, and the time to its last byte, a streamed answer included |
| `client` | the caller's address without its last part |
| `error` | the kind of failure when a route failed; its traceback is in `logs/api.log` |

**Never in the log:** the body of a request. A question to Ask Nizam, a document's fields and a judgment search sent as
a POST are bodies, so none of their words are here. A question asked by voice (`/v1/speech`, D-437) is a body too: neither the
recording nor the words read from it is written anywhere.

## Reading it

```bash
./nz api log                                             # today by route: how many, how many failed, how long
tail -f logs/api-requests.jsonl                          # live
grep '"status": 5' logs/api-requests.jsonl               # server faults
grep '"id": "9f1c' logs/api-requests.jsonl               # one request, by the id the app was given
```

## Settings

| Variable | Default | What it does |
|---|---|---|
| `NIZAM_API_LOG` | `on` | `off` writes no request log |
| `NIZAM_API_LOG_DIR` | `<repo>/logs` | where the file goes |

A log that cannot be written never fails a request.

## Saved questions are not a log

Ask Nizam's questions and answers are saved in the database (INV-3's record), not in these files.

- They are deleted after 30 days. The API does it by itself, 90 seconds after it starts and every 6 hours;
  `./nz retention` does it by hand. `question_erasure` holds how many went and when, without any words.
- The database refuses to delete anything younger than 30 days, whoever asks.
- **What a deletion does not reach at once:** database snapshots in `/mnt/e/nizam-data/snapshots/`, and exports already
  handed to a teammate. A snapshot's copy goes when the snapshot is replaced.

## Before a public launch

Two things here were ruled for the pilot and should be looked at again first: search words are in the log, and docs/11
§5 asks for operational logs without any content.
