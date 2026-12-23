# The examination of a witness, and objections ruled live (D-409)

The trial exercise (`/sessions`, `service/app/trial.py`, the Unity courtroom) puts a witness through the examination the
Qanun-e-Shahadat Order, 1984 prescribes, and makes objections a contest with a ruling on the spot. Before D-409 an
objection was a fixed rule: on medium and hard only SPECULATION was ever sustained, whatever had been asked.

## Where the rules come from

**The law, from the corpus.** `legal/build_evidence_articles.py` reads Articles 71, 133, 136, 137, 138, 148 and 161 of the
federal Qanun-e-Shahadat Order (instrument `b2502aba-…`) through `operative_provision` as at a date and writes them,
verbatim and with each provision id, to `legal/evidence/qso_examination.yaml`. Nothing in that file is written by hand
or by a model (INV-1); every ruling's feedback carries the article's title, heading, text and provision id.

| Article | What the game takes from it |
|---|---|
| 133(1) | Examination-in-chief by the party calling the witness, then cross-examination, then re-examination |
| 133(2) | Questions must relate to relevant facts (IRRELEVANT); cross need not keep to what was said in chief |
| 133(3) | Re-examination explains matters raised in cross; new matter needs leave (BEYOND_SCOPE) |
| 136, 137(1) | A leading question is barred in chief and re-examination **if the adverse party objects**: silence lets it in |
| 137(2) | Leading is permitted on introductory or undisputed matters |
| 138 | Leading questions may be asked in cross-examination: State counsel can never object to the player's question as leading |
| 71 | Oral evidence must be direct: what others told the witness (HEARSAY), or what she could not perceive (SPECULATION) |
| 148 | A question meant to insult or annoy, or needlessly offensive in form, is forbidden (ARGUMENTATIVE) |
| 161 | The Judge may ask any question and no objection lies to it |

**Practice, from real proceedings.** About 2,300 judgment paragraphs in the corpus speak of objections, leading questions
or hearsay. The High Court paragraphs read for this (Supreme Court website text was left out: that site opts out of AI use) show:

- open questions ("who, what, when, where, why, describe") are proper in chief; leading questions are permitted if not
  objected to, and only with the Court's permission if objected to (Art. 137), and are not permitted in re-examination;
- what a witness was told by someone else is hearsay that "renders no support" to the case;
- an objection to how a document is proved is often recorded and kept for final arguments, and a judgment that never
  decides it is faulted for that;
- prolonged cross-examination meant to lead a tired witness into error is disapproved.

The lawyer's hearing transcripts (private) are appellate and constitutional hearings with no witness; they set the bench's
manner — brief, interrupting, moving between English and Urdu — not the rules of examination.

## How a hearing runs

1. **Examination-in-chief.** State counsel calls Sana Tariq, PW-1, and puts the questions drawn for the session from the
   case's plan (`legal/cases/ahmed_appeal/examination.yaml`): the introduction first, then proper and flawed questions in a
   shuffled order and, on medium and hard, one question from the Court. Each question waits on the player: **object** on a
   ground, or **no objection**. On every level the hearing runs live (D-410): a clock runs in Unity (6 s on every level by
   default, D-412; the player sets 3-30 s or no limit in Settings) while the camera cuts between State counsel, the bench and the witness, and when it ends the witness
   answers, as in court, where she answers unless counsel is on his feet. The clock waits while the guide is open.
2. **Cross-examination.** The player questions the witness. On medium and hard State counsel may object, live, to a
   question that asks for hearsay or speculation, is irrelevant, or badgers the witness; the bench rules, live. A
   sustained objection means the witness does not answer and the player rephrases.
3. **Re-examination.** State counsel puts one question. Whether it is proper depends on the player's cross: a question that
   explains a matter the cross reached is proper; the same question is new matter if the cross never reached it.
4. The witness steps down; closing submissions; the final feedback adds the objection record.

### The player's objections (planned questions)

Each planned question carries the objection that lies against it (or none), the article that decides it and the bench's
words for each ruling, so a ruling is immediate and the same for every player. The plan is checked when loaded: a flawed
question rests on the article for its ground and has a rephrase or a withdrawal; the Court's question has no objection
(Art. 161). The model checks the plan too (below).

| Player's move | Ruling | Procedure points (low / medium / hard) |
|---|---|---|
| Objects on the ground that lies | Sustained; counsel rephrases (the witness answers the cured question) or withdraws | +2 |
| Objects, but on another ground, to a flawed question | Overruled on that ground; "right instinct, wrong ground" | 0 |
| Objects to a proper question, or to the Court's | Overruled | −1 / −1 / −2 |
| Lets a flawed question stand | The witness answers; feedback names the objection that lay | 0 / 0 / −1 |
| Lets a proper question stand | The witness answers | 0 |

### State counsel's objections (the player's own questions)

Two model turns, each checked before anything reaches the player (`service/app/objections.py`):

- **State counsel's objection**: grounds HEARSAY, SPECULATION, IRRELEVANT, ARGUMENTATIVE only (the schema has no LEADING,
  Art. 138); a line to the Court that names no authority and does not call the question leading. Its temperament follows
  the difficulty: never on low, plain violations on medium, every arguable point on hard.
- **The bench's ruling**: begins "Sustained." or "Overruled." and says nothing to the contrary; carries no citation; its
  reason cites only as `[QSO-n]` markers from the articles given, rendered to titles from the records; a sustained
  ruling rests on the article for its ground.

An objection that fails its check is not taken. A ruling that fails its check reserves the objection for final
arguments, as trial courts do; the witness answers and the reservation is reported at closing. A model that does not
answer stops the question with the session unchanged (no fallback while the models are down, D-364). Sustained against
the player: −1 Questioning; overruled: +1.

## The witness's account and the judgment (D-412)

**The account.** PW-1 answers from `cases/ahmed_appeal/witness_pw1.yaml`: a list of facts, each with its kind
(perception, assertion, hearsay, opinion), the side it helps, the record references it rests on, and its search terms.
Hearsay and opinion facts are planned: only the State's planned questions draw them, so an objection has something to
keep out. Each planned question names its facts (`draws`, and `rephrase_draws` for the rephrased question); a free
question in cross is matched against the account, and the model is handed the best matches first. Her reply may use
only the facts it names in `record_refs`; a question the account cannot answer gets "I don't know. I can only tell the
Court what I saw myself." Every fact she gives is recorded with its phase.

**The judgment** (`service/app/trial_judgment.py`). The doubt the defence raised is counted from that record:

- a defence fact drawn in cross counts in full; one that came out in chief, re-examination or the Court's question, half;
- hearsay and opinion let in without objection are excluded under QSO Article 71, and the judgment says so;
- confronting her concession on the light with her police statement adds 3; each exhibit presented adds 1;
- each line of defence argued in closing (read by the model, backed by cue words) counts only when the record supports
  it, and an unsupported one is named as carrying no weight; a concession placing the accused at the scene costs 2.

| Level | Acquittal at | Life at |
|---|---|---|
| Low | 6 | 3 |
| Medium | 8 | 4 |
| Hard | 10 | 5 |

Acquittal (CrPC s.265-H(1)) also needs a line of doubt argued in closing; life (PPC s.302(b), with s.544-A
compensation and s.382-B credit) comes at the life line or when mitigation is argued; otherwise death, subject to
confirmation under s.374. The paragraphs are fixed templates; every provision and judgment in them is rendered from
`legal/sentencing/murder_trial.yaml`, which `legal/build_sentencing_law.py` writes from the corpus (INV-1).

## Measured

`evaluation/objection_bench.py labels` (the plan checked by the model) and `cross` (State counsel's objections as served),
23 Dec 2026, base Qwen4-35B-A3B on Kaggle (D-409). Outputs stay private in `E:\nizam-data\courtroom-bench\d409\`.

- **The plan:** the model, asked to rule on each planned question as the bench would, agreed with 13 of 14 labels. The one
  disagreement was right in substance: the re-examination question then asked what the witness had told the police, and
  CrPC s.162 lets a police statement into re-examination only after the defence has used it to contradict the witness,
  and only to explain. No record item marks that use, so the question was reworded to ask what she could see.
- **State counsel in cross**, 12 probe questions (5 proper, 7 flawed) at medium and at hard: no proper question was
  objected to (0 of 10); every flawed question was (14 of 14). The Court sustained the ground in 9 and overruled 5. Read
  by hand, four of the five are defensible (asking what the police or neighbours said can go to how the identification
  was formed, which is not hearsay offered for its truth); one is lenient (a speculation question, overruled at medium,
  sustained at hard). No turn failed its check. A contested question took about 8 s (median).
