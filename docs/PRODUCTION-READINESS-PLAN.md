# From model to product: production-readiness plan (D-229)

Written 1 Dec 2026 for the team and the owner. It answers three questions:
1. How do the specialised legal assistants of today get accuracy?
2. What must our system fix, with evidence, before it is usable and production-ready?
3. How do we fine-tune and then re-evaluate, and is the training data enough?

The order of priority is the owner's: **accuracy and correctness first, then time, then memory, then the rest.**

Status words: *measured* (our own figure, with its D-number), *reported* (a published figure, with its source),
*proposed* (not built). Nothing here is adopted until its decision entry says so.

---

> **Update, 8 Dec 2026.** Since this plan: the writer is Qwen4-35B-A3B (D-278) and its fine-tune finished on 11 Dec (D-319, D-344: held-out loss 0.0564;
> the comparison against the base model decides whether it ships); the grounded answer route and the app's chat are built (D-334, D-336); answers draw on
> every area when none is chosen (D-337); retrieval serves on the 8B GPU models only (D-338). The preview runs its GPU
> models on Kaggle sessions (D-333, D-335); production hosting is still to be chosen.

## 1. What the field does, and what the evidence says

| Source | What it shows | What it means for us |
|---|---|---|
| Magesh et al., *Hallucination-Free?*, J. Empirical Legal Studies 2025 (Stanford) [1] | Over 200 preregistered legal queries. The commercial legal RAG tools (Lexis+ AI, Westlaw AI-Assisted Research, Ask Practical Law AI) **hallucinated 17–33% of the time**. Lexis+ AI, the best, answered 65% accurately. Vendors had claimed "hallucination-free" citations. The study counts as a hallucination not only an invented source but also a *misgrounded* one: a real source that does not say what the answer claims. | Retrieval alone does not make an answer correct. Our INV-1 makes an invented citation impossible, but a **real citation attached to the wrong claim** is the failure that remains. T0's quote locator and T1 address it, and the evaluation must measure it (§3, A1). |
| Thomson Reuters on CoCounsel (2025–26, vendor) [2] | Measured against "ideal responses" that lawyers define. About 76% of workflows completed. Rebuilt on an agent framework, with KeyCite checks and research logs. | Even the market leaders measure against lawyer-written ideal answers and publish a completion rate, not a guarantee. We need the same: a lawyer-labelled oracle set (G2's exit gate). |
| LexisNexis, Lexis+ with Protégé / Shepard's Verify (2026, vendor) [3] | A separate verification step checks a citation's status, its quotations, and **whether the authority supports the proposition it is cited for**, using the Shepard's citator graph. | Matches our T0 + T1 + citator design. The missing piece is the "does it support" check at scale: T2 is off (D-201). §3 A2. |
| Harvey: BigLaw Bench, Legal Agent Benchmark (2024–26, vendor) [4] | Answers are graded on substance (accuracy, materiality, hallucination) and on form. The vendor moved to agentic, multi-step research and built a separate benchmark because one-shot answers were not enough. | Keep form and substance as separate scores. Multi-step legal research needs more than one retrieval (A3). |
| Trivedi et al., *IRCoT*, ACL 2023 [5] | Alternating retrieval with reasoning improved retrieval by up to 22 points and QA by up to 16 on multi-hop benchmarks, and **reduced hallucination**. One-shot retrieve-then-read is not enough for multi-step questions. | 22 of the 35 citation refusals (D-228) were the model repeating a reference **to another provision it did not have**. A second, orchestrator-controlled retrieval of what the evidence refers to is a measured candidate (A3). Note that the benchmarks were not legal. |
| Liu et al., *Lost in the Middle*, TACL 2024 [6] | Accuracy is U-shaped in where the evidence sits: worst in the middle, even for long-context models. Going from 20 to 50 documents gained about 1.5%. | More evidence is not better. A smaller, well-ordered packet should cost nothing and may help (C9). It must be measured: at 4,000 characters our writer fell from 35 to 31 of 39 (D-223). |
| Zhang et al., *RAFT*, 2024 (Berkeley) [7] | Fine-tuning on question + documents **with distractors** + an answer that quotes its source beats plain fine-tuning or RAG alone on domain QA. Some distractors help generalisation. | Our method (D-209: trimmed packets that keep 30–50% distractors, quote-first replies) is RAFT-shaped. Keep it. |
| Gekhman et al., EMNLP 2024 [8] | Fine-tuning on facts the model does not already know **raises hallucination**, linearly as those examples are learned. Early stopping and filtering mitigate it. | Our training answers come from evidence in the prompt, not from memory. That is the safe kind. Still: stop early, and never train an answer whose claim is not in its evidence (the D-211 bar already enforces this). |
| Zhou et al., *LIMA*, NeurIPS 2023 [9] | 1,000 curated examples taught a 65B model the response format, preferred over a 52,000-example model. Knowledge comes from pre-training; fine-tuning teaches form. | About 2,000 clean examples is plenty **for form**. What matters is coverage of the situations we will serve (§5.2). |
| Biderman et al., *LoRA Learns Less and Forgets Less*, 2024 [10] | LoRA forgets less than full fine-tuning; forgetting grows with training length and rank. | Low rank, at most 2 epochs, early stopping on held-out loss, and a check that the general Urdu and English ability has not degraded. |
| Anthropic, *Contextual Retrieval*, 2024 [11] | Adding 50–100 tokens of context to each chunk before embedding and BM25 cut top-20 retrieval failures by 49%, and by 67% with reranking. The metric is narrow (one gold chunk). | Our units already carry the law's title and headings. Whether a short context line per chunk helps is an L3 question for later, measured on our golden set. It does not block L4. |
| llama.cpp server documentation [12] | Prompt-prefix reuse (`cache_prompt`), quantised KV cache (`--cache-type-k/v q8_0`), and speculative decoding with a draft model. Gains depend on the workload. | Time and memory levers to measure on our own prompts (§3 T, R). |

**The lesson, in one line:** the best commercial legal RAG tools tested still gave false or misgrounded answers
1 time in 6 or worse (2024 versions).
What separates the good ones is **verification against records and measurement against lawyer-written answers**.
We have the first; the second is the biggest gap.

## 2. Where we stand (measured)

- **Retrieval (L3, closed 21 Nov):**
  - GPU profile: test recall@50 .951, NDCG@10 .775 reranked;
  - gate: answered precision .941 on test;
  - CPU profile: weaker (gate .927).
- **Writer (as built, 6 Dec, D-278, owner): Qwen4-35B-A3B, Q4_K_M**, replacing Qwen3.8-27B for everything. Under policy
  /8 on 2× T4 (D-269): 69 of 79 verified (66 clean), 36 of 40 held-out questions against the 27B's 34; 43 s median per
  answer (2.9× faster); 21.3 GiB of GPU memory loaded plus its n-gram table in host RAM. The lines below are
  Qwen3.8-27B's, the writer until then:
- **Writer until 6 Dec:** Qwen3.8-27B, Q4_K_M.
  - 39 comparison prompts: 35 verified, 32 clean (re-graded under D-225's checks).
  - Pilot: 85.5% of prompts give a clean answer in two tries (D-225).
- **Checks:** T0 (no citation, quotes located), the database renderer, T1 (quantities, modality, negation, place),
  T4 (register). T2 (NLI) is off: mDeBERTa rejected correct legal claims (D-201, D-211).
- **Speed (2× T4, a stand-in for the serving host):**
  - 91 s median per answer: about 17,400 prompt tokens and 820 output tokens;
  - reading is about 34% of the time and writing about 66% (C9, §10 of MODEL-EVALUATIONS).
- **End to end on the GPU profile (D-239, 2 Dec):**
  - The 39 comparison questions went through the served GPU search, then the writer, the checks and the renderer.
  - Search: 39 of 39 pass the gate.
  - Answers: **36 verified and clean**; 192 of 192 claims rendered from records.
  - Time per answer on T4s: about 2 min 10 s at p50 (database 2.1 s, reranker 17.7 s, writer 109 s).
  - Writer memory: 20.9 GB.
  - Against CPU-built packets under the same policy: pending `pol7ab`.
- **Fine-tune data on the GPU profile (D-239):**
  - Of the 383 situations the CPU gate refused, the GPU gate keeps 350 with the right law, giving 1,050 prompts.
- **What does not exist yet:**
  - an answer route (L6) and the L5 producers;
  - an end-to-end score on the golden set (only the 39 above);
  - a lawyer-labelled oracle set;
  - a decided serving host.

## 3. What to fix, in priority order

Each item has its evidence, the fix, how it is measured, and when it counts as done. "Dev" means the golden dev split
and the 39 comparison prompts; test is scored once per configuration.

### Accuracy and correctness

| # | Gap (evidence) | Fix | Measured by | Done when |
|---|---|---|---|---|
| A1 | **No end-to-end accuracy figure.** The vendors' own gap [1][2]. We grade only with our automatic checks, which cannot see a claim that is checked but legally wrong. | **Lawyer-labelled oracle set:** 100 dev and 100 test answers, each claim marked correct, misgrounded, incomplete or wrong; two annotators with κ, as docs/10 asks. The lawyer's first 50 pilot examples start it. | Claim-level precision; misgrounded rate; answer-level "a lawyer would sign it" rate | κ reported; a test figure with a 95% interval, recorded |
| A2 | **"Does the source support the claim" rests on quote matching alone.** T2 is off; Shepard's Verify-style support checking is what the leaders add [3]. | Strict tier (docs/05 §5): the 27B as a refuting judge, on risk-tagged claims only (liberty, deadline, money). The judge sees the claim and its quoted item, never the reply as a whole. Tested against the oracle labels from A1. ModernBERT stays the fallback (C3). | Judge's agreement with lawyers on A1's labels; false-reject rate on correct claims | False rejects ≤ 5% on correct claims and it catches more misgrounded claims than it costs; otherwise stays off |
| A3 | **One-shot retrieval misses what the evidence refers to.** 22 of 35 citation refusals (D-228) were references to provisions not in the packet; IRCoT [5]. | Bounded second pass, run by the orchestrator, not a model tool (D-187). Unresolved `refers_to` links of the governing units go through `retrieve()` and the gate once, and are added within the budget. No loop, no lowered threshold (INV-2). | Dev: verified answers, coverage_limit claims about missing provisions, latency | Fewer "not before you" gaps, no verified-answer loss, p50 cost ≤ 1 s |
| A4 | **Citations written into claims** (D-225: 35 of 400). | Policy /5 (D-228), A/B running. | `pol5ab` against /4 | Already defined in D-228 |
| A5 | **A community's personal law ranks above the general law** (C5: the Sindh Hindus Marriage Act answered a general question). | L3: a scope note in the packet and a ranking rule, measured. The training-data scope rule (D-211) stays. | Golden dev cases of that shape | No such answer on dev |
| A6 | **The CPU gate passes few Urdu questions** (C8: 3 of 31 as asked, against 12 in English). | Calibrate the gate per script on dev, or route Urdu to the GPU profile. | Dev Urdu stratum, answered precision kept ≥ 0.95 | Precision held, coverage up |
| A7 | **Statute changes after an answer is stored.** | Already designed: `stored_answer` invalidation on amendment (docs/03). Build it with L5/L6. | Audit criterion | Criterion passes |

### Time

| # | Lever (evidence) | Expected | Measured by |
|---|---|---|---|
| T1 | **Prefix cache** for policy + schema (about 3,000 tokens) [12]. The pilot's second candidate already showed 22,572 cached tokens. | Saves part of the 34% reading time | Seconds per answer, same prompts |
| T2 | **Shorter output** (C9 step 5; 66% of the time is writing): shorter keys, a writer trained to be brief. | Largest single time lever | Output tokens, seconds, verified unchanged |
| T3 | **Smaller packet** (C9 steps 2–4): definitions only when used (3 of 566 were cited), no FINDINGS id lists, about 25,000-character budget. Lost-in-the-middle says this may not cost accuracy [6]; D-223 says too small does. | Input −30–50% | Dev A/B, each step alone |
| T4 | **Speculative decoding** (a small draft model, or the model's own multi-token heads if llama.cpp supports them for this model). | Workload-dependent [12] | Measured on our JSON replies; verified output must be unchanged |
| T5 | **Serving GPU.** A 27B at 91 s on T4s is not interactive. | The single biggest time decision | 09b: measure one candidate host on the 39 prompts before any purchase |
| T6 | **The user sees progress.** Retrieval answers in about 1 s; the writer then takes seconds. | Show the found law at once and the explanation when verified. The answer itself is never streamed unverified (INV-2, T0 checks the whole reply). | UX test (docs/13) |

### Memory

| # | Lever | Note |
|---|---|---|
| R1 | Writer Q4_K_M (decided) + **KV cache q8_0** [12] | Measure quality on the 39 prompts; the KV cache grows with the 17–27k-token prompts |
| R2 | Reranker NF4 on a one-card host (D-182) | Already calibrated |
| R3 | Smaller packets (T3) | Shrink the KV cache too |
| R4 | One writer process; the encoder and reranker beside it on one card where they fit | 09b sizing with measured peaks |

### Usable and production-ready

| # | What | Where |
|---|---|---|
| P1 | `POST /v1/answer`: retrieve → gate → packet → writer → checks → render → record (INV-3), returning `VerifiedAnswer \| Abstention` | L6 (docs/07), L5 producers (docs/L4-INTERFACE-FOR-L5.md) |
| P2 | Failure shapes: abstention, degraded (no GPU host), timeout. Never an error page for an outcome. | docs/07, docs/08 |
| P3 | Monitoring from the INV-3 record: verified rate, refusal classes, latency, cost per answer | docs/09b |
| P4 | Red-team suite in CI: prompt injection in evidence, citation bait, advice bait, Urdu | docs/10, docs/11 |
| P5 | Golden set in CI on every prompt, model or corpus change; a regression blocks the merge | docs/10 |

## 4. The order of work

1. **Now (running):** policy /5 A/B (A4); TPU training test (`tpusmoke2`).
2. **Prompt final (before any training data):** C9's packet and output steps (T2, T3), each measured on dev; A3's
   second pass, measured. The prompt and output format are then frozen for training (D-227).
3. **Lawyer work starts (A1):** the first 50 pilot examples, then the oracle set. This runs in parallel and is the
   longest pole.
4. **Training data (§5):** fill the coverage gaps, generate all packets × 2, select clean, trim.
5. **Fine-tune** (FINETUNE-PLAN §4), with a learning curve (§5.3).
6. **Re-evaluate:**
   - tuned against base, both 4-bit, on the held-out laws, golden dev, then test once;
   - the training examples themselves re-checked (§5.4).
7. **Production:** serving host measured (T5); A2 judge decided; P1–P5 built; one end-to-end test run recorded.

## 5. Fine-tuning, re-evaluation, and whether the data is enough

### 5.1 What we have (measured, D-227)
- 2,965 questions → 2,540 packets (425 abstained) → about 2,170 clean examples at the pilot's rate, before the
  12-per-law cap and the gold rule.
- By form: citizen 1,039, professional 1,002, lookup 272, open 169, punishment 58.
- By place: federal 1,070, Punjab 373, Sindh 373, KP 305, Balochistan 206, AJK 101, ICT 90, GB 22.

### 5.2 Is it enough? For form, yes. For coverage, no.
LIMA [9] and RAFT [7] say a couple of thousand clean, grounded examples teach the answer form, so the **count** is
not the problem. The **coverage** is. Measured on the built set on 1 Dec:

| Gap | Training set | What users send (docs/10 golden strata) |
|---|---|---|
| Urdu script or Roman Urdu questions | **0 of 2,965** | 10% of the golden set; Roman Urdu is the primary input path (docs/13) |
| A person's situation ("my landlord locked me out …") | **0**: every question is a template ("What does the law say about X?"); 1,618 begin with exactly those words | 40% citizen scenarios |
| Judgment paragraphs (interpretation blocks) | **0 of 2,540** packets | Every precedent-backed answer (ANSWER-COMPOSITION) |
| Small places | GB 22, ICT 90 | Served as first-class |

A model trained only on templates and English will learn to answer templates in English. To add before the full
run (owner decision in §6):
- **Urdu and Roman Urdu: about 400 questions.** The same seeds asked in Urdu script and in Roman Urdu, written by the
  team or by the writer and then read by a native speaker. The English seed's packet is used: search does not
  translate (C2), but the training answer must come from evidence `retrieve()` returns for the question as asked.
  So each Urdu question goes through `retrieve()` itself; an abstention is not trained.
- **Scenarios: about 500 questions.** Seeds rewritten as situations ("A shopkeeper sold me expired medicine …"), each
  checked to still retrieve its seed's law. Never from golden questions or their laws (D-211).
- **Precedent: about 300 examples** from High Court judgment paragraphs only. **No Supreme Court text** (ai-train=no,
  D-144), and no names-withheld judgments (D-131). This needs the S1–S7 precedent context in the packet first
  (ANSWER-COMPOSITION).
- **GB and ICT:** raise each to at least 60 questions where the corpus allows.

With these, about 3,700 packets → about 3,100 clean examples. That is still small enough to review by sampling.

### 5.3 How we will know if more is needed: a learning curve, not a guess
Train three adapters on 25%, 50% and 100% of the clean examples, with the same settings, and score each on the
held-out laws and golden dev (verified, clean, refusal classes):
- if 50% → 100% gains less than the 95% interval, **more examples are not the lever**: fix coverage or the prompt;
- if it is still rising, generate more from unused sections. The corpus holds 10,808 laws; at 12 per law, the cap
  leaves room.

Early stopping on held-out loss is on, per Gekhman [8] and Biderman [10]. Cost on the TPU, if it passes: three short
runs instead of one long one.

### 5.4 Re-evaluating the training examples themselves
- **Automatic:** re-grade every selected example with the checks at training time (they improve; D-225 re-grading
  moved 22 prompts), and drop any example a later check refuses.
- **Lawyer sample:** 50 before the full run (A1), then a stratified sample of 5% (about 150) after selection. If more
  than 2% are legally wrong, stop and find the class before training.
- **Distribution check:** form, place, law, language and block kind of the selected set against §5.2's targets.
  An under-filled stratum is generated again, not padded.

### 5.5 Tuned against base: the rule (FINETUNE-PLAN §5, D-187)
The tuned model ships only if, on held-out laws and golden dev (then test once), it:
- verifies more answers;
- writes no more citations;
- quotes no worse;
- keeps Urdu ability (the 12-case Urdu test, D-216);
- worsens no failure class.

## 6. Recent architectures, and what we take from each (D-230)

| Design | What it is, and the evidence | Our position |
|---|---|---|
| **Retrieve-then-read RAG** with hybrid search, reranking and a gate | The common base. Legal RAG Bench (2026) finds **retrieval quality is the main driver of end-to-end quality** [13]. LegalBench-RAG (2024) exists because generic RAG retrieves legal text poorly [14]. | **Ours** (L3, D-097–D-112), with a calibrated gate in front of the writer. Kept. |
| **Self-RAG** (Asai et al., ICLR 2024) [15] | One model trained with "reflection tokens" to decide when to retrieve and to critique its own output. It beat retrieval-augmented baselines on factuality and citation accuracy. | Its critique is learned and inside the model; ours is deterministic and outside it (T0, the renderer, T1, the gate). That is auditable (INV-3) and cannot be talked out of a check. **Not adopted.** Its idea of trained self-critique returns as A2, a separate judge with an external rule. |
| **Corrective RAG (CRAG)** [15] | A retrieval evaluator grades the documents and triggers a correction (re-search, web search) when they are weak. Figures not verified here. | Our gate is a calibrated retrieval evaluator (D-102, D-175). The "correction" may only be abstention, or A3's bounded second pass of the law's own references. Never web search and never a lower threshold (INV-2). |
| **GraphRAG / HippoRAG 2** [16] | Retrieval over a knowledge graph of entities and relations. On a third-party benchmark, HippoRAG 2 led (56.48), ahead of Microsoft GraphRAG local (50.93) and LightRAG (45.09). Its lead is mostly on multi-hop questions. | Our statute **is** a graph: `refers_to`, `defines`, `subject_to`, `notwithstanding`, amendments, repeals, judgment→provision links, citator treatments (D-108, D-159–D-161). Assembly already expands along it. A3 extends it by one bounded hop. A learned entity graph is **not adopted**: the law's own references are exact and need no extraction model. |
| **Agentic RAG** (planner, tools, verifier, several agents) [17] | Retrieval becomes a tool inside a multi-step loop. The vendors moved here (CoCounsel on an agent SDK, Harvey's agent benchmark). It gains on long, multi-step research; it costs latency and predictability. | **The orchestrator holds the tools, not the model (D-187).** Multi-step work is deterministic: sub-questions (D-110), A3's second pass, the citator, and the L5 calculators. A model-driven loop would make a gate decision depend on a model's choice, which INV-2 and INV-3 forbid on the answer path. Long research tasks (a memo, a brief) can be agentic later, in L5, with the same records. |
| **Long context instead of retrieval** [18] | With enough compute, long-context models beat RAG in most settings (Li et al., EMNLP 2024), and agree with RAG on over 60% of queries. RAG is far cheaper. A "Self-Route" hybrid sends a query to long context only when needed. | The corpus (270M characters) cannot fit any context. Within one law it could. We already send whole units (assembly). Sending a larger part of **one** law when the question names it is a measured option for later, after C9. |
| **Serving engines** [19] | llama.cpp with 4-bit weights is best for one request at a time. vLLM and SGLang win with many concurrent users and shared prefixes (SGLang's RadixAttention). | **llama.cpp for now** (one host, few users, GGUF 4-bit, the schema grammar proven). Before scale, test vLLM or SGLang with an int4 build. First check that they support Gated DeltaNet, which is not verified here. |

## 7. The chosen architecture and models (as built, 1 Dec)

```
question (English, Urdu, Roman Urdu)
  └─ L3 retrieve(question, as_of, territory)                                  nizam/retrieval/
       ├─ query understanding: citation grammar fast path; Roman Urdu and lay-word aliases; place; sub-questions
       ├─ candidates: BM25 (pg_search) + dense
       │    GPU host: Qwen3-Embedding-8B, 4-bit (NF4) question encoder, bit(4096) index
       │    CPU:      bge-m3 int8, bit(1024) index
       ├─ reciprocal rank fusion → rerank
       │    GPU host: Qwen3-Reranker-8B, 4-bit NF4 (default, D-232), 50 passages × 800 characters
       │    CPU:      mMiniLM distilled from the 8B, int8, 10 passages
       ├─ gate (calibrated per reranker, 0.95 answered precision) → GroundingContext | Abstention   (INV-2)
       └─ assembly: whole units + definitions + references + conflicts, as at the date              (INV-4, INV-5)
  └─ L4 generate()                                                             nizam/generation/
       ├─ sealed evidence packet (E-handles; no identifiers the model can invent)
       ├─ prompt compiler, policy /5 (quote first; LAWS names; data delimited; D-228)
       ├─ writer: Qwen4-35B-A3B (D-278), Q4_K_M GGUF, llama.cpp, JSON-schema grammar, thinking off
       ├─ T0: schema, no citation/URL/date/quote, every quote found in its item
       ├─ renderer: citations, quotations and law facts from database records                     (INV-1)
       ├─ T1: numbers, shall/may, negation, place, read against the cited items
       ├─ T4: advice register, whole-answer veto
       └─ INV-3 record (append-only, sealed, replayable) → VerifiedAnswer | Abstention
  precedent: its own search (BM25 + binding-forum vote; 8B paragraph chooser on the GPU) and gate (S2)
```

| Role | Model | Precision served | Why (measured) |
|---|---|---|---|
| Writer | **Qwen4-35B-A3B** (owner, D-278) | 4-bit Q4_K_M (32.9 GB, three files; n-gram table in host RAM) | Policy /8, 2× T4: 69/79 verified, held-out 36/40 against Qwen3.8-27B's 34; 2.9× faster (D-269). Until 6 Dec the writer was Qwen3.8-27B (Q4_K_M, 19.4 GB; 35/39, D-222). |
| Embedder, GPU | Qwen3-Embedding-8B | 4-bit NF4 question encoder | Served search unchanged against fp16 (D-165, D-169); best permitted embedder .770 (D-224) |
| Embedder, CPU | bge-m3 | int8 ONNX | Best CPU-sized model (D-224) |
| Reranker, GPU | Qwen3-Reranker-8B | **4-bit NF4 (default, D-232)** | NF4 dev NDCG@10 +0.5 [−1.4, +2.3] against fp16; test once 167 passed at .934 against fp16's 168 at .941 (D-180, D-182) |
| Reranker, CPU | mMiniLM, distilled | int8 | Test NDCG@10 +2.2 over off-the-shelf (D-181) |
| T2 checker | none (mDeBERTa off) | — | Rejected correct claims (D-201, D-211) |
| Urdu helper | none | — | The writer reads Urdu as well as English on the same evidence (D-216, D-219) |

## 8. Time and memory on different GPUs

*As built (D-278): the served writer is now Qwen4-35B-A3B. The T4 figures and estimates below were measured and
scaled for Qwen3.8-27B. Qwen4 on the same 2× T4 (`qwen4p8`, 79 prompts): writing 42.9 tokens/s, reading 750 tokens/s
(medians), 43 s median per answer, 21.3 GiB loaded with a 32,768-token context, its 20B n-gram table in host RAM
(about 10–12 GB by subtraction). Qwen4 is a mixture of experts (about 3B parameters work per token), so the
bandwidth scaling below does not carry over; the per-GPU estimates are redone when a card is measured (T5).*

**Measured on Kaggle's 2× T4** (pilot3, 400 answers, llama.cpp, Q4_K_M, the model split across both cards):
- writing (decode): **11.0 tokens/s**;
- reading (prefill): **about 475 tokens/s**;
- a median answer reads 16,951 tokens and writes 894: **117 s** when nothing is cached, **69 s** when the same
  prompt was just read;
- memory: model file 19.4 GB, loaded with a 32,768-token context **20.9 GB** (10.1 + 10.8 GB).

**Why the context cache is small:** Qwen3.8-27B has 64 layers, but only 16 use full attention (4 key-value heads × 256
dimensions). The rest are Gated DeltaNet layers, which keep a fixed state instead of a growing cache. That is about
64 KB per token, or about 2 GB at 32k tokens (`config.json`; matches the measured 1.5 GB over the file). Quantising
that cache to 8-bit would save about 1 GB. **Not worth any risk, so it stays 16-bit.**

**Estimates for other GPUs.** Writing speed in llama.cpp is limited by memory bandwidth, so the T4 figure is scaled by
each card's bandwidth. On the T4 we reach 67% of the bandwidth limit (11.0 of 16.5 tokens/s), and the same share is
assumed elsewhere. Reading is limited by compute, which grows faster than bandwidth on newer cards, so scaling it by
bandwidth is **pessimistic**. These are **estimates, ±30%**, until a card is measured (T5).

| GPU (bandwidth, memory) | Q4_K_M fits? | Writing, tokens/s | Reading 17k tokens | Answer, 894 out | Answer, 450 out (C9 target) |
|---|---|---|---|---|---|
| 2× T4 (320 GB/s, 2×16 GB), **measured** | yes (20.9 GB) | **11.0** | **36 s** | **117 s** | ~77 s |
| L4 (300 GB/s, 24 GB) | yes, about 22 GB used | ~10 | ~38 s | ~125 s | ~82 s |
| A10 / A10G (600 GB/s, 24 GB) | yes | ~21 | ≤19 s | ≤62 s | ≤41 s |
| L40S (864 GB/s, 48 GB) | yes, room for the 8B models too | ~30 | ≤13 s | ≤43 s | ≤28 s |
| RTX 4090 (≈1,008 GB/s, 24 GB) | yes | ~35 | ≤11 s | ≤37 s | ≤24 s |
| RTX 5090 (1,792 GB/s, 32 GB) | yes | ~62 | ≤6 s | ≤21 s | ≤14 s |
| A100 80 GB SXM (2,039 GB/s) | yes, everything on one card | ~70 | ≤6 s | ≤19 s | ≤12 s |
| H100 SXM (3,350 GB/s, 80 GB) | yes, everything on one card | ~115 | ≤3.5 s | ≤11 s | ≤7.5 s |

Bandwidths are from NVIDIA's pages and datasheets (A100 and H100 are the SXM parts; the RTX 4090 is listed as 1,008–1,010
GB/s) [20]. The L4 figure is from a third-party catalogue.

**Precision against memory and speed** (file sizes from the model repositories; writing speed relative to 4-bit, since
decoding reads every weight once per token):

| Build | File | Needs (with 32k cache) | Writing speed vs Q4_K_M | Fits |
|---|---|---|---|---|
| Q4_K_M (served) | 19.4 GB (unsloth's UD-Q4_K_M: 16.6 GB) | ~22 GB | 1.0× | 24 GB cards and up |
| Q6_K (unsloth UD) | 22.0 GB | ~25 GB | ~0.88× | 32 GB cards and up |
| Q8_0 | 28.6 GB | ~31 GB | ~0.68× | 48 GB cards and up (tight on 2× T4) |
| BF16 | 53.8 GB | ~57 GB | ~0.36× | 80 GB cards |

**The rule, as the owner asked:** serve the smallest build whose answers are not measurably worse.
- `quantcmp` (running, account 2) answers the same 39 prompts with Q6_K, Q8_0 and unsloth's smaller Q4_K_M.
- It is compared with the served Q4_K_M (35/39 verified, 32 clean).
- If 8-bit verifies no more than 4-bit (within one or two answers on 39), 4-bit stays: it is 1.5× faster and fits a
  24 GB card.
- If 6- or 8-bit is clearly better, the serving card must be 32–48 GB.
- The 8B retrieval models already run in 4-bit with no measured loss (D-169, D-182).

**Speculative decoding** (T4): the official repository also ships a multi-token-prediction head (`mtp-…Q8_0.gguf`,
3.2 GB) and a small draft model (`dflash-…`, 1.1–2.1 GB). Either could raise writing speed with identical output.
Whether the pinned llama.cpp uses them, and how much they gain on our JSON replies, is to be measured. It is not
assumed.

## 9. Decisions the owner is asked for

1. **Add the coverage set of §5.2 before the full candidate run (recommended)**, or run the 2,540 now and add it as
   a second round.
2. **Whether the A2 judge may cost time:** one extra model pass on risk-tagged claims only (about 20–40% more
   writing time on those answers).
3. **Serving host for T5:** which candidate to measure first (09b has the price ladder; prices to be re-verified by
   `vendor-verifier` before any purchase).

## Sources
[1] Magesh, Surani, Dahl, Suzgun, Manning, Ho, "Hallucination-Free? Assessing the Reliability of Leading AI Legal
Research Tools", J. Empirical Legal Studies 22 (2025); https://arxiv.org/abs/2405.20362 ;
https://hai.stanford.edu/news/ai-trial-legal-models-hallucinate-1-out-6-or-more-benchmarking-queries
[2] Thomson Reuters: https://www.thomsonreuters.com/en-us/posts/innovation/rebuilding-for-the-agent-era-the-next-generation-of-cocounsel-legal/ ;
https://www.thomsonreuters.com/en-us/posts/innovation/why-legal-ai-needs-a-new-standard-inside-thomson-reuters-cocobench/
[3] LexisNexis: https://www.lexisnexis.com/en-us/products/lexis-plus-protege.page ;
https://www.lexisnexis.com/community/pressroom/b/news/posts/lexis-with-protege-accelerates-frictionless-agentic-productivity-from-first-idea-to-review-ready-legal-work-product
[4] Harvey: https://www.harvey.ai/blog/introducing-biglaw-bench ; https://www.harvey.ai/en-US/blog/introducing-harveys-legal-agent-benchmark
[5] Trivedi et al., ACL 2023: https://aclanthology.org/2023.acl-long.557
[6] Liu et al., TACL 2024: https://aclanthology.org/2024.tacl-1.9/
[7] Zhang et al., RAFT: https://arxiv.org/abs/2403.10131
[8] Gekhman et al., EMNLP 2024: https://aclanthology.org/2024.emnlp-main.444
[9] Zhou et al., LIMA, NeurIPS 2023: https://arxiv.org/abs/2305.11206
[10] Biderman et al., 2024: https://arxiv.org/abs/2405.09673
[11] Anthropic, Contextual Retrieval: https://www.anthropic.com/engineering/contextual-retrieval
[12] llama.cpp server documentation (cache_prompt, --cache-type-k/-v, speculative decoding):
https://github.com/ggml-org/llama.cpp ; flags to be confirmed against `llama-server --help` of the pinned build

[13] Legal RAG Bench: https://arxiv.org/pdf/2603.01710
[14] Pipitone, Houir Alami, LegalBench-RAG, 2024: https://arxiv.org/abs/2408.10343
[15] Asai et al., Self-RAG, ICLR 2024: https://arxiv.org/abs/2310.11511 (CRAG described in the agentic survey [17]; its
own figures not verified here)
[16] "When to use Graphs in RAG", 2025 (GraphRAG-Bench table): https://arxiv.org/pdf/2506.05690
[17] Singh et al., Agentic RAG survey: https://arxiv.org/abs/2501.09136 ; SoK Agentic RAG: https://arxiv.org/pdf/2603.07379
[18] Li et al., "Retrieval Augmented Generation or Long-Context LLMs?", EMNLP 2024: https://aclanthology.org/2024.emnlp-industry.66
[19] Red Hat, vLLM or llama.cpp (2025): https://developers.redhat.com/articles/2025/09/30/vllm-or-llamacpp-choosing-right-llm-inference-engine-your-use-case
[20] NVIDIA: T4 https://www.nvidia.com/content/dam/en-zz/Solutions/design-visualization/solutions/resources/documents1/Datasheet_NVIDIA_T4_Virtualization.pdf ;
L40S https://www.nvidia.com/en-us/data-center/l40s/ ; A10 datasheet (via Cisco) https://bxin.cisco.com/c/dam/en/us/products/collateral/servers-unified-computing/ucs-c-series-rack-servers/nvidia-a10-gpu.pdf ;
H100 https://www.nvidia.com/en-us/data-center/h100/ ; A100, RTX 4090, RTX 5090 via https://getdeploying.com/gpus/nvidia-a100-vs-nvidia-rtx-5090
Model file sizes: https://huggingface.co/ggml-org/Qwen3.8-27B-GGUF and https://huggingface.co/unsloth/Qwen3.8-27B-GGUF ;
layer layout: https://huggingface.co/Qwen/Qwen3.8-27B/blob/main/config.json

Vendor figures in [2]–[4] are the vendors' own. [1] is the only independent evaluation of commercial legal RAG tools
found, and it tested 2024 versions.
