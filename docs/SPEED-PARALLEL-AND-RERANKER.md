# Speed: running the searches in parallel, and what the reranker is worth

Measured 16 Dec 2026 on golden **dev** only (the test split is spent, D-347), against the live GPU service: the
8B encoder and the 8B reranker, NF4, on Kaggle 2×T4 (D-338). Decision records: D-387, and D-388 for what was then built (§7–8). Scripts and results:
`evals/reranker_worth.py`, `evals/reranker_worth_analyse.py`, `evals/precedent_seed_check.py`,
`evals/results/reranker-worth-dev-2026-12-16.json`, `evals/results/reranker-worth-features-dev-2026-12-16.json.gz`,
`evals/results/precedent-seed-dev-2026-12-16.json`.

## 1. The short answer

- **The reranker is worth keeping. It is what lets the gate answer.**
  - Ranking improves: NDCG@10 rises from .675 to .834.
  - The writer's 10 sections hold everything needed more often: 218 → 245 of 254 answerable questions.
  - The gate answers far more at 95% precision. Without the reranker it answers 88 questions correctly, against 252
    with it, about a third as many. Put the other way, answering as many as today without it means about 1 wrong
    answer in 7, not 1 in 20.
  - The price is about 21 s per question: 90% of law search's time.
- **Judgment search does not need the law result to find judgments.** On 24 dev questions, discovery found the same
  judgments in the same order with and without the law's sections (24 of 24). The law is needed only afterwards:
  to mark which judgments cite it, and to choose which ones the situation judge reads.
- **Running the two searches side by side gains nothing on today's GPU service.** About 21 s of each search is
  the same 8B reranker on the same card, behind one lock that allows one GPU job at a time. Two searches started
  together would still take about 21 + 21 s on that card.
- **What would make it faster without changing any output:**
  - a second copy of the reranker on card 0, with one lock per card, so judgment discovery runs alongside law
    search: about 21 s saved on every answered question;
  - the situation judge's calls in parallel slots on the writer: about 10 s saved at the median, up to about 40 s
    when 5 judgments are read.
  - Each needs a measured identity check before it ships (§6).

## 2. Where an answer's time goes today

The live answers of 15–16 Dec (D-383, D-385), median 136 s end to end. The stages run strictly one after another
(`nizam/api/answers.py` `answer_events`):

| Stage | Median | What takes the time |
|---|---|---|
| 1. Law search (`retrieve`) | 30 s live; 23.5 s alone on dev | **8B reranker 21 s** (50 sections × 800 characters); encoder 1.2 s; database 1–2 s |
| 2. Judgment search (`precedent_for`) | 43 s live (0.1–81 s) | **discovery 23 s, of it the same 8B reranker choosing paragraphs 21 s**; then the situation judge, about 10 s per judgment read, at most 5 |
| 3. Writer and checks | 57 s | Qwen4 prefill and decode on one llama.cpp slot |

Measured today on the 305 dev questions, one at a time, with nothing else running:

| Law search stage | Median | p90 |
|---|---|---|
| Question encoded (8B encoder, card 0) | 1.2 s | 2.1 s |
| Candidates, all of it (encoder + citation path + dense search) | 2.4 s | 3.7 s |
| **Reranker (8B, card 1)** | **21.0 s** | **22.7 s** |

Judgment discovery on 24 dev questions (law gate off, no judge): median 23.1 s (21.1–30.5). The paragraph chooser
(the 8B reranker scoring up to 10 judgments × 3 paragraphs × 2,000 characters, D-176) took 21.0 s (19.3–27.9). The
judgment dense search took 0.8–4.2 s and BM25 0.3–0.7 s.

**The 8B reranker accounts for about 42 s of every answered question: 21 s ranking the law and 21 s choosing the
judgment paragraphs.**

## 3. Why judgment search waits for law search

There are three reasons. Only the first is a real data dependency, and it covers only the last step.

1. **The situation judge needs the law.** The situation gate reads a judgment only if it cites one of the
   answer's sections (condition 1, `nizam/domain/precedent/situation.py:147`), then asks the writer model whether it
   is the same situation. Which judgments qualify is known only once the law's sections are known.
   - In the 24 questions measured, the number of found judgments citing the law was:

     | Judgments citing the law | Questions |
     |---|---|
     | 0 | 2 |
     | 1 | 4 |
     | 2 | 6 |
     | 3 | 3 |
     | 4–10 | 9 |

   - The judge reads at most 5, so its share of the time depends on the law.
2. **Judgments join only an answer that passed the law gate** (D-355). If the law gate declines, no judgment search
   is needed. On dev the served gate declines about 1 question in 9 (35 of 305). That share stays the same in any
   reordering: a question declined at the gate would have discovery run for nothing if it had started early.
3. **The code calls them in order.** `answer_events` runs `retrieve()`, then `precedent_for(question, ctx, ...)`, then
   the writer. Discovery itself does not read the law: with `law_join=False`, the default since D-173 because using the
   law to choose judgments made them worse, `search()` never sees the seed. The law units only mark each judgment's
   `interprets` afterwards, which is a database lookup taking milliseconds.

**Proof that discovery is independent of the law** (`evals/precedent_seed_check.py`):
- On 24 dev questions, `context_for(..., gate=False)` was run twice: with no seed, and with the question's served law
  bundle as seed.
- The found judgments and their chosen paragraphs were identical, in the same order, in 24 of 24.
- Times were 24.2 s against 23.1 s (median). The first unseeded run took 68 s while the service warmed up.

## 4. Parallel options and their trade-offs

| Option | Saves (per answered question) | Output | Costs and risks |
|---|---|---|---|
| **A. Start discovery alongside law search, on today's service** | **~0**: both wait on one lock, and both need the reranker on card 1 | identical | A judgment search wasted on every declined question |
| **B. As A, with a second reranker copy on card 0 and one lock per card** | **~21 s**: discovery (23 s) is hidden behind law search (23.5 s) | identical if card 0 scores identically (check below) | Card 0 must hold the 8B encoder and an NF4 reranker together (memory not yet measured). Card 0 also encodes for every user, so encodes queue behind chooser batches under load. Discovery is wasted on about 1 declined question in 9 |
| **C. Judge speculatively before the law gate** (all 10 found judgments, before knowing which cite the law) | little after B: discovery and law search already finish together | identical labels for the judgments kept | Up to 10 judge calls instead of ≤5, wasted on the ones that do not cite the law and on declined questions. The writer has one slot, so these calls delay other users' answers. Not recommended |
| **D. The situation judge's calls in parallel slots** (llama-server `-np N`) | up to ~40 s when 5 judgments are read (5 × 10 s → about 10–15 s) | identical if each slot decodes the same tokens (greedy) | KV memory per slot; each slot is slower when several run, but the batch is faster. Also lets two users' writers overlap (D-385: two at once took 148 s and 206 s, against 136 s alone) |
| **E. Split the law reranker's 50 sections across both cards** | ~10 s (21 → ~11 s) | **must be proven**: a batch scored in other company may shift scores (the int8 CPU reranker was batch-dependent, D-101), and a shifted score moves the gate | Conflicts with B for card 0. Under load it gains nothing: both cards are already busy with different users' work |

Under several users at once, the useful idea is **two independent workers (one per card), not one job split over
both cards**. B and D add capacity; E only shortens one user's wait while the service is idle.

## 5. What the reranker is worth, measured

**Setup.**
- All 305 golden dev questions (254 answerable, 22 conditional, 29 unanswerable), each scoped as the gate's features
  are (the question's place plus federal).
- The live slate: the citation fast path, then the 8B encoder's 50 nearest sections (`SLATE_WINDOWS["gpu"]`).
- Each question was ranked two ways: in the encoder's own order ("without"), and by the served 8B reranker
  ("with"). The reranker reads the same 50 and never adds a section, so recall@50 is the same in both.
- A second pass recomputed the encoder's own similarity scores, to give a gate without the reranker a fair signal.
  Its bundles matched the first pass in 305 of 305.

### 5.1 Ranking (276 questions with labelled sections; paired bootstrap, 10,000 resamples)

| Metric | Without | With | Change (95% CI) |
|---|---|---|---|
| NDCG@10 | .675 | **.834** | +.159 (+.119 to +.199) |
| MRR@10 | .628 | **.801** | +.173 (+.128 to +.219) |
| Recall@10 | .848 | **.953** | +.105 (+.069 to +.143) |
| Right section first (hit@1) | .500 | **.685** | +.185 (+.123 to +.250) |
| Recall@50 | .973 | .973 | 0 (same 50 sections) |

- NDCG@10 rose on 109 questions, fell on 28 and was unchanged on 139.
- By kind of question:

  | Kind | Questions | Without | With |
  |---|---|---|---|
  | citizen | 123 | .583 | **.792** |
  | procedural | 46 | .599 | **.832** |
  | professional | 76 | .873 | .933 |
  | Urdu | 31 | .668 | .758 |

- The gain is largest where people describe their situation in their own words, not a section number.
- This agrees with the bake-off of 20 Nov (D-101; 108 dev questions then): .704 → .832. The 4B reranker reached .782
  then, so it gives up about a third of the gain.

### 5.2 Does the writer get what it needs? (every necessary section within the 10 it reads)

| | Without | With |
|---|---|---|
| Answerable questions with a complete bundle | 218 of 254 (85.8%) | **245 of 254 (96.5%)** |

- The difference is +10.6 points (95% CI +6.7 to +15.0).
- 28 questions became complete with the reranker and 1 became incomplete (S9-U03, an Urdu question).

### 5.3 What the gate can answer

Each way of scoring was fitted under the gate's own rule (D-102: leave-one-family-out, τ at 95% precision, falling
back to 90% only with at least 10% coverage). All 305 questions:

| Gate input | At 95% precision: answered (right / wrong) | At 90% precision: answered (right / wrong) |
|---|---|---|
| Rank-based fusion scores, no reranker | none: no threshold reaches even 85% | none |
| **The 8B encoder's own similarity, no reranker** | 92 (88 / 4) | 201 (181 / 20) |
| **The 8B reranker (as served)** | **265 (252 / 13)** | 293 (264 / 29) |

Leaving out the 25 questions the scope rules decline before search (D-175 "reach"):

| Gate input | At 95% precision | Answer all 280 |
|---|---|---|
| Encoder similarity, no reranker | 121 answered (115 / 6) | 239 right, **41 wrong (85%)** |
| 8B reranker | 278 answered (265 / 13) | 266 right, **14 wrong (95%)** |

For a check, the served calibration (`gpu-nf4`, [top, margin], τ 0.663215) was applied unchanged to today's reranked
scores. It answers 270, 259 right and 11 wrong. This is in-sample, since that calibration was fitted on dev. It
reproduces what the gate does live.

**What this means.** Without the reranker, the encoder's scores cannot tell a question the corpus answers from one
it does not. At the precision we promise (INV-2, τ fixed, D-371), the system would answer about a third as many
questions correctly. Keeping today's coverage would instead mean about 1 wrong answer in 7 rather than 1 in 20.
Removing it is not an option.

### 5.4 Cheaper rerankers, and why each is out

| Alternative | Measured | Verdict |
|---|---|---|
| No reranker | §5.1–5.3: NDCG −.159; correct answers at 95% precision 252 → 88 | rejected |
| Qwen3-Reranker-4B | D-101: NDCG .782 against .832 | a quality loss; the owner's rule is no loss |
| Read only the top 30 | D-180: −0.7 NDCG points. Today, 10 of the 266 complete bundles need a section the encoder ranks 31–50 | rejected |
| Shorter passages | D-180: 800 characters lost nothing against 1,600. Shorter not measured | possible, but each cut must be measured |
| fp16 instead of NF4 | D-182: NF4 is no slower; it saves memory | no speed in it |
| A small CPU cross-encoder (int8 mMiniLM) | D-101: worse than no reranker on the CPU slate; the owner rules out CPU models (D-338) | rejected |

## 6. Recommendation

1. **Keep the 8B reranker on the law search, unchanged.** It accounts for almost all of the ranking and gate quality
   above.
2. **Build B: a second reranker copy on card 0, one lock per card, and judgment discovery started alongside law
   search once the scope rules have passed.**
   - The situation judge still runs only after the law gate passes.
   - Before shipping, check:
     - card 0 fits both models (measure peak memory);
     - card 0's chooser picks the same paragraphs as card 1's on the 24 dev questions above, the same
       identity test this document uses;
     - the law gate's decisions are unchanged on the 305 dev questions.
   - Expected gain: about 21 s per answered question. The cost is one wasted discovery (about 23 s of card 0) per
     declined question.
3. **Then D: parallel judge slots on the writer** (the A1 proposal). Check that the labels are unchanged on golden dev
   and measure memory per slot. Expected gain: up to about 40 s when 5 judgments are read, and two users no longer
   wait for each other's writer.
4. **Not C or E for now.** C wastes writer time for little gain once B is built. E risks the gate's scores and gains
   nothing under load.
5. After B and D, the writer's prefill (28–61 s, no prompt-cache hit, D-383) is the largest stage left. The answer
   cache's miss (D-385) is still open.

**Expected total if B and D land as estimated: median about 136 s → about 105 s.**
- B saves about 21 s.
- The judge's share of the 43 s median judgment stage is about 20 s, so D saves about 10 s at the median and up to
  about 40 s when 5 judgments are read.
- No answer, ranking or gate decision would change.
- This is an estimate, to be measured live once built.

## 7. Built and measured (D-388, 16 Dec 2026)

Options B and D of §4 were built. Decision record: D-388. Scripts: `evals/parallel_identity.py`,
`evals/live_compare.py`, `evals/judge_determinism.py`.

**The second reranker copy fits, and changes nothing that is scored.**
- Card 0 holds the 8B encoder and a second 8B NF4 reranker: peak 12.8 of 14.56 GiB after a full run. The copy's unused
  output head is released.
- Law ranking stays on card 1: on 59 dev questions, the same order and scores as D-387 (largest difference 0.000000).
- The paragraph chooser runs on card 0: the same paragraphs on all 24 precedent questions.
- Both searches started together: 21.4 s against 47.6 s in turn (median of 12), the same law and judgments in 12 of 12.

**Live, the same 15 dev questions as D-385:**

| Stage | Before (D-385) | After (D-388) | Why |
|---|---|---|---|
| Law search | 30.3 s | 24.8 s | less waiting on the GPU service |
| Judgments | 49.6 s | 18.3 s | discovery (about 23 s) now runs during law search |
| Writer and checks | 56.9 s | 60.4 s | unchanged (prompt reading and writing) |
| **End to end (median)** | **136.3 s** | **107.3 s** | 11 questions answered both times |
| Two readers at once | 148 s and 206 s | 132 s and 136 s | four writer slots |
| The same question again | 116 s (a miss) | 0.0 s (from the cache) | |

**What the parallel judge slots did and did not do.**
- With the prompts already in the server's cache, five judge calls together took 5–6 s, against 10–12 s in turn.
- Cold, each call is mostly prompt reading, which is compute-bound on a T4. Four at once take about as long as four
  in turn, so live the judge's share barely moved (0.1 s with no judgment to read, about 9 s for one, 25–52 s for
  five).
- The slots do help a second reader, whose writer now runs alongside the first.
- Labels were the same in turn and together. The judge's own run-to-run variation on borderline labels is a separate
  open question (D-388).

## 8. Where the 107 s goes now, and what could still save time

| Stage | Median now | What takes the time | What could save time without trimming anything | Status |
|---|---|---|---|---|
| Law search | 25 s | 8B reranker 21 s; encoder 1 s; database 2 s | (a) the encoder's own stream on card 0, so a part's encoding never waits behind a chooser batch: **done, D-389** (§9); (b) split the 50 sections across both cards when the service is idle: **tested, D-389** (18.3 → 8.8 s, scores up to 0.033 apart), not shipped; (c) a faster GPU (production hosting) | (a) closed, no gain; (b), (c) open |
| Judgments | 18 s (0–52) | the situation judge reading each judgment's paragraphs (prefill), about 9 s each when cold | (a) start judging each candidate as soon as discovery and the law are both known, which it already does; (b) a stable shared prompt prefix, so the five calls reuse one cached prefix: a prompt change, measured on dev first; (c) a faster GPU; (d) remembered labels, so an input read once is never read again: **done, D-391** (§11: 26 s → 0.2 s on a repeated question, none on a new one) | (d) done; (a)–(c) open |
| Writer and checks | 60 s | reading a 10-section packet (prefill, 28–61 s in D-383) and writing the answer | (a) a cached leading part of the prompt: **measured, no gain on this hybrid model** (D-389, §9); turning the cache off was estimated 2–6 s faster but timed live it saved nothing, so the default is back (D-390, §10); (b) speculative decoding with a small draft model, giving the same output at greedy decoding (decode share only); (c) a faster GPU | (a) closed, no gain; (b), (c) open |
| Transport | about 1–2 s per call | the Cloudflare quick tunnel | the relay now resends a failed connection; an encoder or reranker request that stalls after it went out is sent once more (D-391); a production host removes the hop | partly done |
| A repeated question | 0 s | | the answer cache | done |

No figure in this table has been measured unless the table says so. Each option ships only after an identity or
quality check on golden dev, as D-388's did.

## 9. The encoder's stream, the writer's prompt cache, and the split (D-389, 17 Dec 2026)

Decision record: D-389. Scripts: `evals/stream_split.py`, `evals/writer_prime_probe.py`, `evals/writer_cache.py`,
`evals/writer_nocache.py`. All on golden dev, on the live sessions, stopped afterwards.

**The encoder no longer waits behind the chooser.** The wait was not a lock (the locks were separate since D-388) but
the card's one default CUDA stream, shared by every model on the card. Each model now has its own stream, the
encoder's at the highest priority. With card 0 kept busy by chooser batches, an encode took 3.30 s median and up to
28.06 s on the shared stream, and 1.57 s median and at most 2.50 s on its own, against 1.52 s with the card idle.
The vectors were identical in every case.

**Why a cached prompt prefix does not save time here.** The writer is a hybrid model: 30 of its 40 layers are Gated
DeltaNet, which carry a running state rather than one entry per token. The server can roll ordinary attention back
to any shared prefix, but not that state. It can only reuse an exact repeat, or a checkpoint saved near the end of
an earlier prompt. Every writer prompt opens with the same ~3,300-token contract, but:
- sending each request to the slot that last held a writer prompt reused 0 tokens on new questions;
- first sending the slot only the shared contract made the server lend 2,765 tokens to the next prompt, but cached
  requests read more slowly (about 580–650 tokens a second against 700–880 uncached), so the primed requests took
  longer overall.

**What shipped instead:** the writer's requests ask the server not to cache (`cache_prompt: false`). On 24 dev prompts
sent both ways, the text was the same on all 24, and reading was faster by about 2–6 s per call at the median prompt.
*Withdrawn in D-390: timed live, it saved nothing (§10).*
The judge and the courtroom keep the cache (the judge is open; the courtroom's growing conversations do reuse it).

**The split, tested only.** Scoring the 50 sections half on each reranker copy at once took 8.8 s against 18.3 s on
59 dev questions. The ten the writer reads were the same, in the same order, every time; no gate decision changed.
Scores moved by up to 0.033, because the sections are scored in two batches instead of one; the other card alone
gives identical numbers. In an answer both cards are already busy at the same moment (law on card 1, the chooser on
card 0), so the split helps only a search alone or a question with no judgments. It is not shipped.

**Other overlaps considered.**
- *Reading two prompts at once.* Prompt reading on a T4 is already as parallel as the card allows (every token of a
  prompt is processed together, and the card is compute-bound). Two at once take about as long as one after the
  other (D-388: five judge calls cold, about the same together as in turn).
- *Starting the reranker while the encoder is still working.* The reranker needs the fused top 50, and those exist
  only after both the dense and the word search are done. The encoder takes about 1 s and candidate search about
  2 s, so overlapping them could save at most about 2 s, against 18 s of ranking.
- *Fewer sections to rank.* D-180 measured it: 30 sections lost 0.7 NDCG points against 50, and 10 or 20 lost more.
  50 stays.

## 10. The judge's cache and a live batch (D-390, 17 Dec 2026)

Decision record: D-390. Scripts: `evals/judge_cache.py`, `.scratch/live_measure3.py`, `evals/live_compare.py`.
Golden dev only, live sessions stopped afterwards.

**The judge keeps its cache.** On 32 dev questions (two passes; in the second, a warm-up before each pair and a third
uncached run), the situation gate read new prompts at the same speed with the cache on and off (236 / 227 and
297 / 316 prompt tokens per second of gate time). Labels differed in 3 of 106 reads, while two uncached runs of the
same prompts differed in 1 of 56, so the cache is not what moves the judge's borderline labels. An exact repeat comes
back in 3–5 s with the cache against about 16 s without.

**A live batch on D-388's 15 questions,** with the encoder's own stream (D-389) and the writer's cache off. Paired on
the 11 answered both times:

| Stage | D-388 | Now | Paired median difference |
|---|---|---|---|
| Law search | 24.9 s | 23.8 s | −1.5 s |
| Judgments | 25.3 s | 24.9 s | 0.0 s |
| Writer and checks | 63.2 s | 65.3 s | +0.06 s |
| Whole answer | 108.0 s | 100.5 s | +0.7 s |

So the writer's cache-off gained nothing live (the offline 2–6 s came from comparing reads in different positions:
any prompt read a second time reads faster, with nothing reused), and the writer's default is back. The encoder's
stream matters when an encode lands during the chooser's batches, as several-part questions' searches do (D-383); a
single question encodes before the chooser starts, so the law search here barely moved. Two answers did not come: one encoder request stalled over 30 s in the tunnel,
and the answer said the models are down (D-364); one answer failed the quote check after the judge read one
judgment differently and the writer misquoted another. Both are open in the decision log.

**What is left to save time, after this.** The writer's step (about 65 s: reading a 10-section packet, then writing)
is the largest. What could still cut it: speculative decoding (the same output at greedy decoding, the writing share
only) and a faster GPU. Law search (24 s, 21 s of it the reranker) and judgments (25 s) already run side by side.


## 11. Labels remembered, one resend, and where the time goes per component (D-391, 18 Dec 2026)

Decision record: D-391. Scripts: `.scratch/run391.sh` (two passes, the API restarted between them), `evals/live_compare.py`.
Golden dev only, D-388's 15 questions; writer on account 3, GPU service on account 6, both deleted after measuring.

**What changed.** The situation judge's labels are remembered (migration 0158, `situation_label`): the first read of
an exact input (the judge's prompt, its model, and the question, facts, judgment and paragraph as the judge reads
them) is kept and every later read of that input is the kept label. An encoder or reranker request that times out, is
cut or gets a 5xx is sent once more, the same bytes; a second failure is "the models are down" (D-364).

**Two passes, the second after an API restart** (so nothing came from the answer cache). Paired on the 11 answered both
times:

| Stage | Pass a (labels read) | Pass b (labels remembered) | Paired median difference |
|---|---|---|---|
| Law search | 31.1 s | 29.6 s | −1.7 s |
| Judgments, after law search | 26.1 s | 0.2 s | −25.9 s |
| Writer and checks | 65.5 s | 46.7 s | −14.4 s |
| Whole answer | 113.8 s | 77.6 s | −37.7 s |

Judgments shown were the same in all 11 (and in every question that found any). The judge's 26 s is saved only when
the exact input was read before; a new question is read fresh, as before. The writer's 14 s is **not** the memo: pass
b sent the writer the same prompts pass a had, and a prompt read a second time reads faster with nothing reused (D-390,
open). Against D-390, pass a's law search was slower (+6.8 s paired, the same in both passes); nothing on that path
changed except the resend wrapper, which adds nothing when the first send succeeds, and no resend was logged, so this
is the session's GPU (open until the next session shows it again or not).

**Where an answer's time goes, per component, and what could cut each** (writer split from 27 INV-3 records'
provider usage; the rest from the passes above):

| Component | Time | What could cut it | Status |
|---|---|---|---|
| Writer reads the prompt | ~33 s (median 19,177 tokens, ~530 tokens/s) | A larger llama.cpp batch and micro-batch (`-b`/`-ub`; the writer runs on llama.cpp's defaults). Prompt reading of a mixture-of-experts model is often batch-bound; measure tokens/s, memory on the T4 pair, and identical text on dev | proposed, first |
| Writer writes | ~21 s (median 756 tokens, ~38 tokens/s) | Speculative decoding from the prompt itself (n-gram / prompt lookup): answers quote the packet, so drafts should often be accepted; output identical at greedy decoding. Whether the pinned llama.cpp build offers it with a schema grammar and a LoRA must be verified | proposed, second |
| Writer's tunnel and checks | ~2 s tunnel, ~0.05 s checks | A production host removes the tunnel | hosting |
| Law search | ~24–31 s, 21 s of it the 8B reranker | Already length-sorted and token-budgeted; the split across cards (D-389) helps only a search alone; 50 sections stay (D-180). Otherwise a faster GPU | hardware |
| Judgments | ~9–50 s of judge after the searches (median 26 s) | Remembered labels (done) on repeats; a larger batch speeds the judge's reading too, since it is the same server | done / with the first |
| Encoder | ~1 s | nothing to gain | — |

The order: the writer's batch size first (one server setting, it also speeds the judge), then speculative decoding.
Nothing here trims what the writer or judge reads (owner rule).

**One answer did not come.** S6-C07 in pass b: the writer's request went into the tunnel and no reply came back; the
relay's read timed out after the API's 600 s limit (every other writer call that pass took 30–53 s). It answered in
pass a. The relay resends only before a request has gone out (D-388), and the writer is never sent a second attempt
(docs/05 §7), so the reply said the models are down. Open in the decision log.

## 12. The writer's batch sizes and an early judge, measured together (D-392, 18 Dec 2026)

The owner asked to test §11's first proposal (a larger llama.cpp batch on the writer server) and the early judge
together, then give the full time and the time per component. One writer session (account 3) and one GPU-service
session (account 6), both deleted after measuring. Golden **dev** only.

**Batch sizes, measured inside the writer session before it opened** (`NQ_BATCH=auto`; six real writer prompts from
D-391 pass a, 11,720–24,513 tokens, read one at a time, prompt cache off, LoRA on, temperature 0; the server
restarted for each configuration; run in the order A B C D A so drift shows;
`evals/results/writer-batch-bench-d392-2026-12-18.json`):

| Run | `-b` / `-ub` | Reading the six prompts | Writing | Same text as run 1 | GPU memory (card 0 / 1) |
|---|---|---|---|---|---|
| 1 | default | 297 s (383 tokens/s) | 36.3 tokens/s | — | 11.7 / 11.2 GB |
| 2 | 2048 / 1024 | 288 s (396) | 36.1 | 1 of 6 | 12.0 / 11.5 GB |
| 3 | 2048 / 2048 | 220 s (518) | 36.5 | 0 of 6 | 12.6 / 12.1 GB |
| 4 | 4096 / 4096 | 177 s (643) | 36.5 | 0 of 6 | 13.9 / 13.4 GB |
| 5 | default again | 179 s (636) | 36.7 | 6 of 6 | 11.7 / 11.2 GB |

- The default run at the end was as fast as the largest batch (179 s against 177 s). The rise from run 1 to run 4 was
  the session getting faster, not the batch size. The same server settings read the same prompts 1.66 times faster
  about 40 minutes later, with the server restarted four times in between. So D-390's "a second read is faster" is
  not in llama-server's own memory; it is the machine, and it is larger than any batch effect here.
- Every non-default batch changed the writer's text (0–1 of 6 identical), while the default reproduced its own text
  6 of 6. Writing speed does not move with batch size (36–37 tokens/s in every run).
- `auto` therefore served the default, as built: it chooses a non-default batch only when the text is identical.
  **Rejected:** no measured gain, a different answer text, and up to 2.3 GB more memory on each card.
- None of the five runs matched the text recorded live in pass a: the live server ran four slots at once, and that
  changes the arithmetic's grouping. The comparison that counts is within the benchmark.

**The early judge, live.** The judge started reading the first five discovered judgments as soon as judgment search
ended, while law search ran, without waiting for the law (`start_early_judge`, `early_labels`). D-391 pass a's 15
questions were run again, with the label memory off so every label was a fresh read; the trace is in each INV-3
record (`retrieval.precedent.early`).

| | Pass a (D-391, no early judge) | Pass c (early judge) |
|---|---|---|
| Judgments step after law search, paired over the 8 with candidates | — | median +1.0 s, mean +9 s |
| Early reads used by the gate | — | 25 of 50 (11 questions) |
| Judgments the gate still read itself | — | 16 |

- Only half the early reads were of judgments that turned out to be candidates, because a candidate must cite the
  law found, and the law is not known when the early reads begin. The wasted reads took the writer server's slots,
  and the gate's own reads queued behind them. S4-C14's step went from 9 s to 71 s this way.
- S4-C17's early reads took 121 s, and three judge requests were cut off at their deadline. Then the writer's request
  got an HTTP 500 from the writer server after 20.6 s, and the reply said the models are down (D-364). The cause of
  the 500 is not in the logs kept (open). It answered in pass a.
- **Rejected as the default.** The early judge stays built and tested, and is off unless `NIZAM_EARLY_JUDGE=on`.

**Full time now** (serving as in D-391: default batch, no early judge, labels remembered):

| Component | Time for a new question | Notes |
|---|---|---|
| Law search | ~30 s (24–41 s) | ~21 s of it the 8B reranker; the encoder ~1 s |
| Judgment search | runs beside law search (~23 s) | D-388; costs no extra time |
| Situation judge, after law search | ~18–26 s median when there are candidates; 0 s when there are none | ~0.2 s for an input it has read before (D-391) |
| Writer reads the prompt | ~26–33 s (median ~14–19k tokens, 530–600 tokens/s) | varies 1.6 times within a session (above) |
| Writer writes | ~21 s (median 756 tokens, ~33–38 tokens/s) | |
| Checks, Urdu check, tunnel | ~2–5 s | |
| **Whole answer** | **~110 s median** (68–180 s) | law-only answers ~70–80 s; with judgments ~115–145 s |
| Exact repeat | 0 s | from the answer cache (D-336) |
| Search alone | 6–7 s | |

Pass c's own medians, for the record (10 answered in both passes; `evals/results/live-compare-d391a-d392-2026-12-18.json`):
law search 30.8 → 29.4 s, judgments 18.5 → 31.0 s, writer and checks 66.0 → 54.4 s, whole answer 110.2 → 117.9 s.
The writer's drop is the faster second reading again: the benchmark had just read these prompts five times. Two
answers at once took 176 s (pass a 140 s), and the repeated question was answered from the cache in 0.0 s. Of the 15:
11 answered, 3 unanswerable questions declined, S2-U04 failed the quote check (C7, after the judge read one more
judgment as related; the label memory was off), and S4-C17 was refused as above.

**What next for time.** Speculative decoding for the writer's ~21 s of writing (§11's second proposal; the pinned
build's support with a schema grammar and a LoRA to be verified first). The reranker's 21 s waits for hardware.
Reading the prompt (~30 s) has no setting left to try on this server; it shortens only with a faster GPU, or if the
machine-side speed-up above can be explained and kept.

## 13. The warm-up test and the writer's speed techniques (D-394, 19 Dec 2026)

One Kaggle session, the writer alone. Twelve writer prompts from D-391 pass a (11.7–24.5k tokens) were sent exactly
as recorded, one at a time, with the LoRA on, temperature 0 and the prompt cache off. The server restarted for each
configuration. Speed comes from llama.cpp's own timings; quality is the text compared byte for byte with run 1,
and every reply graded with the production checks (`evals/writer_speed_grade.py`,
`evals/results/writer-speed-d394-2026-12-18.json`).

| Configuration | Reading 12 prompts | Writing speed | Same text | Verified |
|---|---|---|---|---|
| Page cache emptied, first read | 511 s (420 tok/s) | 36.7 tok/s | 12/12 | 11 of 12 |
| Same server, same prompts again | 238 s (901 tok/s) | 38.0 | 12/12 | 11 |
| Restarted (reference) | 505 s (425 tok/s) | 36.7 | — | 11 |
| No mmap (`--load-mode none`), page cache emptied | 482 s | 36.8 | 12/12 | 11 |
| Per-layer embeddings on the GPUs | 484 s | 36.8 | 12/12 | 11 |
| n-gram drafts: ngram-mod / ngram-simple / ngram-map-k | 466 / 465 / 437 s | 36.0 / 36.5 / 36.0 | 2 / 1 / 0 of 12 | 11 / 12 / 10 |
| MTP draft heads | did not start: the model has no MTP layers | | | |
| Restarted again, at the end | 393 s (545 tok/s) | 36.9 | 12/12 | 11 |

**What this shows.**
- **The warm-up is not the page cache, mmap or where the embeddings sit.** Emptying the page cache made no
  difference, and neither did no-mmap or the embeddings on the GPUs.
- **A first read's speed follows the prompt.** Each prompt kept its own speed across a restart: one read at 241
  and 240 tok/s, another at 333 and 339.
- **The same prompt read again on the same server is 2.1× faster.** It reads at a flat ~900 tok/s with nothing
  reused (`cache_n` 0) and the same clocks, and a restart loses it. The GPUs draw more power on the fast pass
  (64 W against 51–58 W), so on a first read they are waiting on something.
- **The whole session also speeds up slowly, and that survives restarts** (the last run read 22% faster than
  the first).
- **Neither effect helps a new question yet.** Serving never reads the same prompt twice.

**Speculative decoding does not help this model here.** Only 9–18% of drafted tokens are accepted, and on a
mixture-of-experts model checking a draft reads extra expert weights. Writing stayed at ~36 tok/s and the text
changed. MTP needs layers this GGUF does not have. All rejected; writing stays at 36–38 tok/s under every setting.

**Next test.** The build turns off llama.cpp's CUDA VMM memory pool (`GGML_CUDA_NO_VMM`, because Kaggle's image has
no linkable driver library). The legacy pool calls cudaMalloc whenever an operation needs a larger buffer than it
holds. On an MoE model those sizes follow the experts each prompt picks, which fits everything above. Build with
VMM on (the toolkit's driver stub to link against) and read the same 12 prompts. If first reads reach ~900 tok/s,
the writer's ~30 s of reading would roughly halve.

## 14. The CUDA VMM memory pool (D-396, 19 Dec 2026)

§13's next test, run in one Kaggle session with the same twelve prompts, LoRA on, temperature 0 and the prompt cache
off. A second llama-server was built with VMM on, linked against the driver's libcuda found on the machine (the
first session failed at CMake for want of one). `evals/results/writer-speed-d396-2026-12-19.json`.

| Configuration | Reading 12 prompts | Writing speed | Same text | Verified |
|---|---|---|---|---|
| Serving build (VMM off) | 518 s (414 tok/s) | 36.0 tok/s | reference | 11 of 12 |
| VMM on, first read | 521 s (411 tok/s) | 35.9 | 12/12 | 11 |
| VMM on, same server, read again | 240 s (892 tok/s) | 37.2 | 12/12 | 11 |
| VMM on, after a restart | 511 s (420 tok/s) | 35.9 | 12/12 | 11 |

**VMM changes nothing.** First reads are as slow, every prompt at its own speed in both builds. The second read is
still ~2.1× faster, so the effect is not the memory pool. The text is identical and the grade unchanged. Not
adopted; serving keeps its build.

**Where the writer stands.** Reading ~30 s and writing ~36 tok/s per answer. Every setting measured so far is
either no faster or changes the text: batch sizes (D-392), speculative decoding, MTP, no-mmap, embeddings on the GPUs
(D-394) and VMM. What is left would change the serving setup or the model, not a flag:
- a third GPU session for the writer (more slots, not faster answers);
- a smaller writer quantisation (changes the text: needs a full dev re-grade);
- a different GPU than the two T4s.

## 15. The per-layer token embeddings read into RAM at start (D-397, 20 Dec 2026)

§14 left the second-read effect unexplained. The pinned llama.cpp's `--lazy-mode auto` (the default) leaves any
tensor over 4 GiB on disk, mapped, and reads it row by row the first time a row is used. The writer's per-layer
token embeddings (~11.6 GB, kept in host RAM) are such a tensor. So a token's first read in a server's life waited
on the disk, and a restart that reloads the GPU weights pushed those rows out of the page cache. That is both the
2.1× faster second read and the ~22% drift over a session. `--load-mode none` alone (§13) still left the table lazy.

Same twelve prompts, LoRA on, temperature 0, prompt cache off. `evals/results/writer-speed-d397-2026-12-20.json`.

| Configuration | Reading 12 prompts | Median reading speed | Writing speed | Same text | Verified |
|---|---|---|---|---|---|
| Serving flags as they were | 497 s | 461 tok/s | 36.8 tok/s | reference | 11 of 12 |
| `--lazy-mode off --load-mode none`, first read | 248 s | 872 tok/s | 37.7 | 12/12 | 11 |
| The same, read again | 250 s | 862 tok/s | 37.5 | 12/12 | 11 |

**Adopted.** Reading is ~1.9× faster from the first request, the text byte-identical and the grade unchanged. A
reply's reading drops from ~41 s to ~21 s, and the 12 replies take 545 s against 802 s. The server starts ~40 s
slower, once per session, and holds the table in host RAM (14 of 32 GB in use after start). The situation judge
runs on the same server and reads faster too. A live answer's total is to be re-measured; D-392's median was ~110 s.

## 16. The writer streams for progress (D-399, 21 Dec 2026)

The writer's reply now streams through the proxy, the relay and the provider, and the app shows how far the writer
has read, the points and words drafted and the sections it is citing. It never shows the text, which is checked once
whole (D-358). Golden dev, 15 questions, unstreamed against streamed (`evals/results/writer-stream-d399-2026-12-21.json`):

| | Unstreamed | Streamed |
|---|---|---|
| Writer's text, same prompt | reference | byte-identical, 12 of 12 |
| Writer's call, median | 42.2 s | 42.8 s |
| Server reading / writing, median | 21.2 / 19.3 s | 21.1 / 19.3 s |
| Outside the server (proxy, relay, parsing) | 2.6 s | 3.1 s |
| First thing the reader sees from the writer | the answer | a reading count ~3 s after the writer is asked |

Streaming costs about half a second and gains no speed; it is on so that the reader sees the writer working.
