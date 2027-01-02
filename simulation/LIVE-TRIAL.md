# The live trial: three parts to play, five witnesses, no clock (D-429)

What changed on 28 December 2026. `EXAMINATION-AND-OBJECTIONS.md` still sets out the law of examination, the witness's
account and how a judgment is weighed; where the two differ, this file is the current one.

## The court never stops for the player

There is no objection window. The player's objections (or the Judge's rulings) stand on screen for the whole hearing and
may be pressed at any moment: while the question is being put, while it is being answered, or after.

What a late objection can still do is the law's own distinction (`J-LATE`, and Article 137 of the Qanun-e-Shahadat Order):

| When | Objection to the form of the question (leading, argumentative) | Evidence the law shuts out (hearsay, opinion, inadmissible) |
|---|---|---|
| Before the answer is in | Ruled on; if sustained the witness does not answer | The same |
| After the answer | `too_late`: waived | Ruled on; if sustained the answer is `struck` from the record |

One case is accepted as it is: an objection pressed in the instant after the client has told the service to go on is
ruled as a late one.

## Who the player is

| Part | What the player does |
|---|---|
| Defence counsel | Cross-examines the State's witnesses, objects, may call a witness, sums up |
| State counsel | Examines the State's witnesses in chief and again after the cross, cross-examines the defence witness, sums up |
| The Judge | Hears two AI counsel, rules on their objections, may disallow a question or strike an answer, puts the circumstances to the accused under s.342, asks questions, and pronounces judgment on the points chosen. A High Court review then says whether it can stand |

Opposing counsel objects as the level and the drawn seniority allow (`TAKES`, `IDLE` in `trial_flow.py`). Counsel and the
bench speak from checked lines where the file has them, so a planned question needs no model and comes at once.

## Lengths, witnesses and what varies

| Length | State's witnesses | Defence witness |
|---|---|---|
| Short | PW-1, the neighbour | none |
| Medium | PW-1, PW-4, the investigating officer | DW-1, a pharmacist, if called |
| Long | PW-1, PW-2, the complainant, PW-3, the medical officer, PW-4 | DW-1, if called |

Each hearing draws one value for each variable in `cases/ahmed_appeal/trial/cast.yaml` from its session id: how and when
the FIR was lodged, how the knife was recovered, whether the CCTV was examined, how senior State counsel is, how patient
the Judge is, how composed PW-1 is, and what the defence witness can produce. The case file tells the player the drawn
facts before court sits. The order of the trial is the Code's: State evidence (s.265-F), the accused examined (s.342),
the defence asked for its evidence, summing up in the order of s.265-G, judgment (s.265-H).

## The law on screen, and hints

`legal/build_courtroom_law.py` reads 73 provisions and 23 judgment paragraphs from the corpus, as at a date, into
`legal/evidence/courtroom_law.yaml` with their record ids. When anyone names one of them the service sends its card and
the client opens it at the right, over nothing that is playing. A provision outside that file is read from the corpus on
request (`GET /sessions/law?ref=PPC-497`). No text or number in a card is typed by hand or by a model (INV-1).

Hints (`GET /sessions/{id}/hints`) come from `trial/hints.yaml`, chosen by part, stage, witness, the drawn variables and
what is already on the record; each names its laws by id. "Ask the adviser" (`POST /sessions/{id}/strategy`) puts the same
packet to the model for advice on this record; with no model it says the adviser is unavailable and shows nothing in its
place (D-364). A hint says what the law allows; it does not tell the player what to do.

## Is it fair?

`evaluation/trial_balance.py` plays whole hearings against the scripted court. 16 games for each part, length and level:

| Part | Careful player | Idle player |
|---|---|---|
| Defence, wins | 81-100% | 0% |
| State counsel, wins | 56-100% | 0-6% |
| The Judge, judgment upheld | 100% | 0% |

These are scripted players; no person has been measured yet.

The second case, over 24 games each: careful defence 75-100%, careful State counsel 67-100%, careful Judge 79-100%; idle 0%, 0-17% and 0-42%.

## The cases

| Case | What it turns on |
|---|---|
| The State v. Ahmed Khan | Murder, Lahore. A chain of circumstances and one identification in the dark |
| The State v. Rashid Iqbal (D-466) | Narcotics, Islamabad. Whether the parcels can be followed from the road to the laboratory, and whether the driver knew |
| The State v. Danish Saleem (D-492) | Online blackmail, Lahore. A number, a shop's internet and a phone three people used: whose hand was it |

All are fictional. `GET /sessions/cases` lists them, `POST /sessions {case_id}` begins one, `?case=` picks the story and options.

## Writing another case

A case is a folder, `legal/cases/<case>/`; no code names it.

| File | Holds |
|---|---|
| `agreed_record.md`, `overview.md` | What is on the file, each passage with its id |
| `story.yaml` | The prologue, the opening of court, the charge and plea, the case file |
| `witness_pw1.yaml`, `trial/witness_*.yaml`, `trial/pw1_cross.yaml` | Each witness's fixed account: what they know, what each fact is worth, the questions counsel plans |
| `trial/cast.yaml` | The witnesses, the three lengths (`card` is the line on the menu, 62 letters at most), what varies from one hearing to the next |
| `trial/rules.yaml` | Exhibits, arguments, thresholds, sentences, the judgment's wording, `guide`, `charged_under`, an optional deciding `gap` |
| `trial/balance.yaml` | What a careful, ordinary or idle player argues when the hearing is played by the script |
| `trial/hints.yaml`, `statement_342.yaml`, `examination.yaml` | Advice, the accused's examination, objections |
| `spoken.yaml` | Every line in Urdu and in the bilingual register |

1. Read the law first. Every section and judgment goes into an evidence file by a builder that copies it from the corpus
   (`build_narcotics_law.py`, `build_online_law.py`), and is written `{ID}` everywhere else.
2. Play it: `python -m evaluation.trial_balance --case <case> --games 24`. Move the thresholds until a careful player usually
   wins, an ordinary one sometimes, an idle one almost never.
3. Run `test_trial_cases.py` and `test_court_language.py`. They read every case there is, and fail on a fact, exhibit or
   line that is missing.

## Playing it

The bar at the foot right holds the objections (F1 to F7) or the rulings (F1 to F4). V changes the view (director, third
person, first person), C the shot, N the counsel's notes, B the law last named. The part and the length are chosen on the
case file's first page; `POST /sessions {difficulty, role, length}` starts a hearing without the client.
