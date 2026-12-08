# How document drafting and procedure walk-throughs plug into the generator

For: whoever builds the document factory and the procedure walk-through (L5, `docs/06`). Status: G0 built,
29 Nov 2026 (D-190). The model is the self-hosted generator decided in D-187.

> **Update, 8 Dec 2026.** G0–G2 are built (D-190–D-202) and the generator is Qwen4-35B-A3B (D-278), served 4-bit
> from a Kaggle session (D-333). The document factory was built on its own deterministic path (Word templates, no
> model; D-320–D-322); the procedure walk-through is not built. The rule below still holds for both.

## The one rule

The model calls nothing. Your service decides what the law requires: which clauses, which steps, which deadlines.
It hands the generator **one sealed packet** and gets back **verified wording**. The generator never chooses a clause,
computes a period or fee, or searches.

```
your L5 service ──► EvidencePacket ──► propose(request, provider) ──► Draft | GenerationFailure
     (rules)          (sealed data)         (L4, one call, T0)          (typed; no repair)
```

The direction of calls is fixed by `.importlinter`: L5 (`nizam.domain`) may import L4 (`nizam.generation`); L4 never
imports L5.

## What you build against

| Piece | File | What it is |
|---|---|---|
| `PacketItem` | `nizam/generation/packet.py` | One citable piece of evidence: a provision node or a judgment paragraph. It carries `key` (the node id), `label` (the record's own citation), `text`, `facts` and `version_ids`. |
| `EvidencePacket` | same | The items in order, with scope (`as_of`, territory), conflicts and coverage. Handles `E1…En` are assigned by position. |
| `from_grounding(context, extra_items)` | same | Builds a packet from a **passing** `retrieve()` result. It raises on an Abstention (INV-2). |
| `GenerationRequest` | `nizam/generation/contracts.py` | `request_id`, `task`, `packet`, `language` (`en`/`ur`) and `reading_level`. |
| `propose()` | `nizam/generation/draft.py` | One provider call. It returns a `Draft` that passed T0, or a `GenerationFailure` with a code. |
| `ScriptedProvider` | `nizam/generation/providers/fake.py` | Use it in your tests: it returns the replies you script and needs no GPU. |
| `packet_items(ctx)` | `nizam/domain/precedent/packet.py` | An example of an L5 producer: judgment paragraphs from a gated precedent context. |

## What you add, in your slice

1. **Your task name.** `contracts.TASKS` holds only `legal_answer` today. You add `document_fill` or
   `procedure_walkthrough` in the same change that builds its producer and tests. A task is never added as a stub.
2. **Your evidence.** The provisions your clauses or steps rest on come from `retrieve()`, or from your own
   reviewed rules turned into `PacketItem`s. Every item needs a real record id (`key`) and its exact text. Your
   calculator results (a limitation period, a fee) are facts on an item, rendered from your computation. The model
   must never compute them.
3. **Your output shape.** For a document, the model writes only the **slots** your factory opens: the facts as the
   user stated them, or a recital. That is a new block kind or a new output field, added to `output_model()` with
   its bounds. The clauses themselves are yours, never the model's.
4. **Your tests.** Copy the pattern in `tests/test_generation_g0.py`. One test for the good path, and one for each
   forged or malformed reply your shape allows.

## What the model can never write (T0 refuses the whole reply)

Section, article or rule numbers; a law's title with its year; case numbers or names; law reports; dates; URLs;
markup; quotations; and "persuasive", "overruled" or "good law". It refers to evidence only by handle (`E3`), and
the database renders the citation. If exact words matter, it asks for a span and the renderer prints it.
"Binding" about a judgment comes from the records too.

## Not built yet (you will see these appear)

- **G1:** the database renderer (citations and quotes from records), the T1 checks, and the INV-3 persistence tables.
- **G2:** the D-187 model's adapter, T2 support checking with Urdu parity, and the whole-answer gate.

Build your producer against `propose()` and `ScriptedProvider` now. When G1/G2 land, only the provider changes.
