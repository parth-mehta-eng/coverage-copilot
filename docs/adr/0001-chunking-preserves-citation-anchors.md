# ADR 0001 — Chunk coverage documents along citation anchors, not token windows

Status: accepted
Date: 2026-08-18

## Context

The system's output is only useful if a reviewer can verify it. A determination that says "not
covered" without pointing at the paragraph that says so is worse than no answer, because it costs
the reviewer the same lookup they would have done anyway plus the time spent trusting it.

That makes citation accuracy the primary metric, ahead of determination accuracy. A retrieved
chunk therefore has to carry enough structural identity to cite: document id, section, and
paragraph position.

CMS coverage documents are strongly hierarchical. An LCD has numbered coverage-criteria sections,
and criteria nest — a procedure is covered if condition A and any of B1/B2/B3 hold. Fixed-size
token windows cut across that nesting arbitrarily, which produces two specific failures:

- A chunk contains B2 but not the "any of the following" stem, so the model reads a sufficient
  condition as a necessary one.
- A chunk straddles the boundary between two criteria lists, and the model attributes a condition
  to the wrong procedure.

Both produce a confident answer with a real-looking citation pointing at the wrong paragraph. That
is the worst failure mode available to this system.

## Decision

Chunk on the document's own section structure. Each chunk is one leaf criteria block plus the
chain of parent headings that governs it, and carries `(document_id, section_path, ordinal)` as a
citation anchor.

Oversized leaves are split with the parent-heading chain repeated on each part, and the split is
recorded so the eval harness can measure whether splitting hurts.

## Consequences

Chunks are variable-length and some are small, which makes pure vector similarity noisier — a short
chunk has less signal. This is the reason a reranking stage exists rather than being optional
polish; ADR 0002 covers it.

Ingestion becomes parser-dependent. If CMS changes its export structure, ingestion breaks loudly
rather than silently degrading, which is the preferred failure.

The eval harness can score citations exactly, because an anchor is a tuple and not a fuzzy text
span. Citation precision/recall becomes a real number rather than a judgement call.

## Alternatives rejected

**Fixed 512-token windows with 15% overlap.** The standard default. Rejected because overlap
reduces the frequency of the split-criteria failure without bounding it, and the failure is silent.

**Whole documents as single chunks.** Some LCDs exceed 40k tokens. Cost per query becomes
unpredictable and retrieval stops discriminating between sections of the same document, which is
exactly the granularity a citation needs.

---

## Revision — 2026-08-18, after measuring the corpus

The reasoning above holds. The mechanism it assumed does not, and the correction matters enough to
record rather than quietly fix.

**Measured against all 357 NCDs in the CMS `ncd.zip` export:**

| Property | Finding |
|---|---|
| `<h1>`–`<h6>` tags | **zero**, corpus-wide |
| `<p>` / `<li>` / `<strong>` | 2145 / 1495 / 582 |
| `<ol>` / `<ul>` | 170 / 159 |
| `indctn_lmtn` length | p50 891, p90 5752, max 32758 chars |

Two consequences.

**There is no heading hierarchy to chunk on.** The original decision said "the chain of parent
headings." No such markup exists. Structure is carried by `<strong>` used as a visual pseudo-heading
and by `<ol>`/`<ul>` nesting. The parent chain has to be reconstructed from document order plus list
nesting depth, which is inference rather than parsing, and it can be wrong.

**Most documents don't need splitting at all.** At p50 891 characters, the median NCD fits in one
chunk whole. Only the tail above roughly 6k characters needs decomposition. Chunking is a tail
problem, not a uniform pass — the pipeline treats whole-document as the default and splits only when
size forces it.

### The failure mode, confirmed in real data

NCD 20.29 (Hyperbaric Oxygen Therapy) contains, in nesting order:

1. `<strong>A. Covered Conditions</strong>` — pseudo-heading
2. a stem paragraph, "limited to the following conditions:"
3. an `<ol>` of 15 covered conditions
4. inside item 15, a nested `<ol type="a">` under the stem "patients who meet the following **three
   criteria**"

Retrieve leaf (a) — "Patient has type I or type II diabetes" — in isolation and three things are
lost: that it sits under *Diabetic wounds of the lower extremities*, that all three sub-criteria are
conjunctive, and that the whole block is a *covered* rather than *excluded* condition. The model
then has every ingredient it needs to state a sufficient condition with an accurate-looking
citation. This is the failure the ADR was written to prevent, and it is present in the corpus.

### Revised decision

A chunk is a leaf block plus a reconstructed context header carrying:

- the nearest preceding `<strong>` pseudo-heading at or above its nesting depth
- the stem text of every enclosing `<li>` and list
- the detected quantifier from those stems (`all` / `any` / `n of`), stored as a field rather than
  left implicit in prose

The citation anchor stays `(document_id, section_path, ordinal)` and stays a hashable tuple, so
exact set-comparison scoring in the eval harness is unaffected. `document_id` is the NCD manual
section (`20.29`); `section_path` is the reconstructed chain.

Because the chain is inferred, the eval harness scores it: a `context_recall` metric measures how
often the reconstructed chain contains the quantifier stem that actually governs the leaf. If that
number is poor, this decision is wrong and gets revisited on evidence rather than intuition.

---

## Revision — 2026-08-18, leaf-size cap after validating against LCDs

Extending the chunker to CMS's LCD export (`current_lcd.zip`, `indication` field, 853 active
documents) surfaced a failure mode the NCD-only validation didn't exercise: some documents contain
long runs of bullet-like content marked up with `<br>` rather than `<li>`, which produces one flat
text run with no list structure and few or no sentence-ending periods to split on. Worst observed
case (`L36139`) was a single 34,903-character chunk.

This is a distinct problem from the nested-criteria loss the original decision addressed — it isn't
about losing a governing condition, it's about a chunk large enough to silently truncate at
embedding time. A 512-token embedding model would cut that chunk without any error, and nothing in
the pipeline would signal that content was dropped.

**Fix:** every emitted chunk, regardless of which code path produced it, passes through a uniform
`MAX_LEAF_CHARS` (1800) cap — sentence-boundary packing first, with a hard character-wrap fallback
for any single sentence-delimited run that is itself oversized. Validated against both corpora
post-fix: 1523 NCD chunks and 21,877 LCD chunks, zero exceeding the cap, zero duplicate anchors.

Also fixed during this pass: the CMS CSV exports are UTF-8, not the `latin-1` used in earlier
ad-hoc analysis. Confirmed by finding raw `\xe2\x80\x93` / `\xc2\xae` byte sequences in the LCD
export — valid UTF-8 multi-byte encodings that `latin-1` would have split into separate garbage
code points. `download.py`/`load.py` decode as UTF-8.

---

## Revision — 2026-08-18, collapsing two thresholds into one

The LCD revision above added `MAX_LEAF_CHARS` (1800) as a safety cap on every emitted chunk,
layered underneath the original `SPLIT_THRESHOLD_CHARS` (6000, "does this document need
structural decomposition at all") without reconciling the two. That gap was live in production.

**The bug:** a document whose flattened text was under 6000 chars took the whole-document
shortcut - no `<li>`/`<ol>` walk, no context reconstruction, no quantifier detection. If that
same text then exceeded 1800 chars, `_explode_oversized` sentence-packed it blindly. NCD 20.29
(Hyperbaric Oxygen Therapy) is 4060 chars flattened - squarely in that gap. Its real,
already-ingested output was three flat chunks with empty context paths and no quantifiers, despite
containing the exact nested "Diabetic wounds ... following three criteria" structure this ADR was
originally written to protect. **This document is the test fixture (`HBO_HTML`) every chunker
regression test in this repo is built around, and every one of those tests passed**, because
`_padded()` only ever inflated the fixture past the *old*, higher 6000-char threshold - never
tested the 1800-6000 range where the real document actually lives.

Measured corpus-wide: 422 of 1198 documents (35%) fell in that gap.

**Fix:** one threshold. The whole-document shortcut now applies only when flattened text is
`<= MAX_LEAF_CHARS`; anything longer always goes through structural per-element chunking,
regardless of whether it would also need leaf-splitting. `SPLIT_THRESHOLD_CHARS` is removed.

**Verified against the full corpus:** 28,917 chunks (up from 23,400 - the missing 5,517 chunks
are the structural decomposition that should have been happening for those 422 documents),
2,532 carrying a detected quantifier, zero over the leaf cap, zero duplicate anchors, zero
empty context paths. NCD 20.29 specifically: 3 flat chunks -> 33 structured chunks; the Wagner
grade III criterion now carries `quantifier="all"` and its full governing chain.

**What this cost:** the corpus had to be re-ingested a second time (another ~35 minutes of
CPU-bound embedding) after this fix landed, on top of the reload already required by ADR 0003's
incident. A one-line "does the test fixture's size land in the range the real corpus actually
exercises" question, asked when `MAX_LEAF_CHARS` was first introduced, would have caught this
before any data was ever loaded. Recorded here because the earlier corpus validation (checked
chunk counts, size distribution, duplicate anchors) never checked whether context reconstruction
was actually firing - a structural invariant is not the same guarantee as a semantic one.
