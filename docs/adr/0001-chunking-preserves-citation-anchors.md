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
