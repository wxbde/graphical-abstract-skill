# Innovation evidence

What this Skill adds over a general-purpose agent that "draws a figure" directly,
and over a naive "shrink the body onto one page" pipeline. Every claim below is
backed by a machine-checkable artefact produced on the same input, not a
self-report.

## 1. A source-bound, not a decorative, diagram

A generic agent turns a paper into a "nice-looking infographic" but cannot say
why an arrow points one way or where a number came from. This Skill makes the
contract explicit and *enforceable*:

- every entity, relation and numeric value carries `source.file` + `source.quote`;
- `provenance.json` joins each glyph to its source and the source file's sha256;
- the self-check fails (`entities_have_source`, `relations_have_source`,
  `bar_heights_match_source`, `bar_values_in_svg`) when a glyph cannot trace back;
- a **verbatim-source gate** (`quotes_verbatim_in_source`) goes beyond "has a
  quote": each `source.quote` is stripped of citation brackets and full-/half-width
  whitespace and must appear verbatim in the referenced source file's full text.
  A fabricated or misattributed quote is a hard `fail`; a URL/reference name with
  no local file is `warn` (unverifiable), never a false fail;
- a number absent from the material is never plotted — the gap goes into
  `uncertainty` / `limitations` instead.

## 2. "Rather unknown than invented"

- A relation whose orientation the material does not state is drawn as a neutral
  line (`direction = unknown`), never defaulted to `forward` — the self-check
  `relations_have_direction` guards this.
- Unknown/miscased types and placeholder labels are repaired mechanically and
  *recorded* in `auto_repairs`; a biological fact (a label, a quote, a scale
  value, a number) is never invented.

## 3. Deterministic, order-free layout

- Same spec → byte-identical SVG/PNG/PDF (`stability_test.py`, diff = 0).
- Shuffling the input paragraph / panel / entity order yields the same structure
  (`structure_stable_under_shuffle`).
- Layout comes from templates + stable sorting, never random coordinates or
  insertion-order-dependent iteration.

## 4. Real validation, with negative controls

`validate_abstract` / `validate_chart` / `verify_rendered_outputs` read the
rendered SVG/PNG/PDF back and compare against the spec and source — no
"file exists = pass" shortcut. Every check has a deliberately-broken
counterexample that fails locally (see `checklists/verification.md`).
`negative_controls_test.py` proves the verbatim gate catches a fabricated quote
(fail) while a verbatim quote passes and an unreadable source warns — 5/5.
`exception_test.py` proves the six named failure classes (missing key value,
entity ambiguity, text overflow, missing font, canvas overflow, export failure)
degrade to a partial result with an explicit diagnosis, never a crash — 6/6.
The `negative_controls_test.py` suite (12/12) also proves the **source-preserving
edit red-line** — a visual edit (label) is applied while a factual edit
(entity/relation type, direction, source quote) is reverted, and adding an entity
is caught — and that the 16-point `own16rubric` maps its 11 machine-checkable
points to a pass and its 5 judgement points to `review`.

## 5. Colour accessibility as a check, not a slogan

The palette is shape + colour dual-encoded. `colors_distinguishable` simulates
deuteranopia and grayscale and fails any pair of types that share a shape and
collapse; the default palette passes, and a spec that overrides colours into a
collision is flagged.

## 6. Quantified gain over a naive pipeline

`baseline_compare.py` renders a naive "shrink the body onto one page" reference
from the same spec and reports eight glyph-level dimensions with
numerator/denominator (entity completeness, source coverage, relation direction,
value traceability, units, legend consistency, editability, text overflow,
export compliance) plus efficiency (steps / rework rounds / manual moves).

## Boundary

The Skill owns the *mechanical* contract (traceability, layout, encoding,
export, editability, checks). Scientific judgement — which entities to extract,
what a relation means, what the takeaway is — stays with the LLM; the Skill
surfaces `inferred`/`uncertain` and never converts a guess into a fact.
