# ADR 0002 — LCD ingestion scope: `indication` field only, `L{lcd_id}` as document id

Status: accepted
Date: 2026-08-18

## Context

`lcd.csv` (CMS `current_lcd.zip`) has 48 columns. Measured against all 948 rows (853 active,
`status == 'A'`):

| Field | Non-empty | p50 chars | Max chars |
|---|---|---|---|
| `indication` | 948/948 | 6,240 | 177,039 |
| `associated_info` | 660/948 | 145 | 22,049 |
| `summary_of_evidence` | 948/948 | 8,979 | 145,895 |
| `analysis_of_evidence` | 948/948 | 1,115 | 301,290 |
| `bibliography` | 948/948 | 5,481 | 200,933 |
| `coding_guidelines`, `doc_reqs`, `diagnoses_support` | 0/948 | — | — |

`display_id` — the human-facing LCD identifier CMS publishes elsewhere (`L33797`-style) — is blank
in every row of this export. `lcd_id` (the internal numeric key, e.g. `33252`) is always populated.

## Decision

**Content scope:** only `indication` feeds the citation-anchored index for v1. It is the field that
plays the same role as NCD's `indctn_lmtn` — pass/fail coverage criteria. `summary_of_evidence`,
`analysis_of_evidence`, and `bibliography` are evidentiary rationale and literature review, not
criteria; indexing them into the same retrieval pool would let the agent cite a discussion paragraph
as if it were a coverage rule, which is the exact failure this system is built to avoid. They may
become a separate, clearly-labeled "supporting evidence" index later — not this decision.

`coding_guidelines`, `doc_reqs`, `diagnoses_support` are excluded because they're empty in the
current export, not because of a scoping judgment. Revisit if a future export populates them.

**Document id:** `L{lcd_id}` (e.g. `L33252`), reconstructing CMS's public convention since
`display_id` isn't in the data. This is inferred, not confirmed against a second source — flagged
here so it's easy to find if a citation ever resolves to the wrong public LCD page.

## Consequences

The corpus this system reasons over is coverage criteria only, deliberately narrower than "every
word CMS published about a procedure." A user asking "why is this covered" gets a criteria answer,
not a literature summary — that's the intended product surface for a decision-support tool.

`L{lcd_id}` is a bet. If it's wrong, every LCD citation link is wrong in the same, easily-greppable
way, rather than being wrong in 853 different unpredictable ways — an intentional failure shape.
