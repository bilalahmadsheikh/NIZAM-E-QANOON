# Fine-tuning review sheets

Written for the reviewing lawyer. Each sheet holds claims the writer produced for training examples. A claim is used
to train the model only if it is right, so your verdict decides what the model learns.

## `lawyer-assembly-6.csv`

The sheet for the training set that is trained (assembly-6, D-319): 70 answers, 598 claims. Assembly-6 is assembly-5
(D-318) less the medium questions the base writer already answered correctly on every try, and at most 6 examples a
law, to bring the run to about 28 hours. The owner trains without a second review (D-317): the assembly-4 review
(`review-assembly-4.md`, 94.6% faithful) was corrected by excluding its 28 flagged answers (`excluded-assembly-4.txt`)
and by four new checks run over the whole set. This sheet is for a later spot check. `lawyer-assembly-5.csv` is
superseded; `lawyer-assembly-4.csv` is kept as the sheet that review read.

One row per claim. Excel opens it correctly (UTF-8 with a byte-order mark, so Urdu displays).

| Column | Meaning |
|---|---|
| `task` | `statute` (an answer from statutes), `precedent` (an answer from statutes plus court decisions), `summary` (a summary of one judgment) |
| `example` | the example's id; claims with the same id belong to one answer |
| `question` | what the user asked (for a summary: "Summarise this judgment") |
| `block` | the claim's role: `short_answer`, `rule`, `qualification`, `conditional_application`, `procedure`, `conflict`, `interpretation`, `coverage_limit`; in a summary `case_facts`, `issues`, `arguments`, `holding`, `reasoning`, `observations`, `law_applied`, `outcome` |
| `claim` | the sentence the model wrote |
| `citation` | the source it cites, **as the database renders it**: the model never writes citations itself |
| `quoted_words` | the exact words of the source the claim rests on (empty for a short answer or a coverage note, which need none) |
| `source_words` | the full text of each cited source, separated by ` \|\| ` |
| `faithful` | **your verdict, below** |
| `problem` | what is wrong, in a few words, when `faithful` is N or PARTLY |

## What "faithful" means

A claim is **faithful** when everything it says is stated by the source it cites, read as a lawyer reads it: no
added condition or exception, none dropped, the same actor (who may or must act), the same force ("shall", "may",
"shall not"), the same numbers and periods, and nothing the source only implies stated as a rule.

- **Y**: faithful.
- **N**: says something the source does not say, or the opposite of it.
- **PARTLY**: right in substance but loses or changes something that matters, for example a dropped "if so
  required", "subject to", "only if" added, or a different authority named.

Judge the claim against **its own cited source**, not against the law at large: whether the source is still in force
is shown by the system separately. If a source looks garbled (scanning errors), write "garbled source" in `problem`.

**Acceptance:** at least 97% of claims faithful (Y). A class of errors found here (for example, conditions dropped)
is fixed in the rule that let it through before training, and the examples carrying it are removed.
