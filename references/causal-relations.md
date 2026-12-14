# Causal and spatial relation types

A relation is an edge between two entities. Its `type` selects the **endpoint**
(arrow / T-bar / none) and **line style** (solid / dashed / dotted), which is the
visual grammar for causality, binding and transport. Direction and evidence are
separate, explicit fields.

| type | endpoint | line | meaning |
|---|---|---|---|
| `activation` | arrow | solid | promotes / phosphorylates / drives |
| `inhibition` | tbar | solid | suppresses / blocks |
| `transport` | arrow | solid | moves / translocates |
| `catalysis` | arrow | solid | catalyzes a reaction |
| `transformation` | arrow | solid | converts A into B |
| `binding` | none | solid | physical association (no direction) |
| `interaction` | arrow | dotted | mutual/unspecified interaction |
| `regulation` | arrow | dashed | modulates (positive or negative not resolved) |
| `localization` | arrow | dashed | moves to a compartment |
| `signal` | arrow | dotted | a signal / readout |

Also available (apparatus / roadmap reuse): `flow`, `sequence`, `dependency`,
`split`, `merge`, `recycle`, `waste_out`, `branch`, `loop`, `connect`, `unknown`.

## Direction

- `forward` — from the `from` entity to the `to` entity.
- `backward` — arrow points from `to` back to `from`.
- `bidirectional` — double arrowhead.
- `unknown` — the material does not state an orientation; draw a neutral line
  (dashed, no one-way arrowhead) and flag it for review. Leave `direction` out
  rather than guessing `forward`: the driver auto-fills `unknown`, never a
  fabricated causal direction.

## Evidence

- A relation with a source quote is drawn solid (per its type) and recorded with
  the quote.
- `evidence: "inferred"` or `"uncertain"` draws the edge dashed and records the
  inference, so a reader can tell a documented edge from an assumed one.
- Never reverse a causal arrow to make the layout look neater: direction is
  science, not style. The self-check `relations_have_direction` and
  `arrow_matches_relation` guard both.

## Source contract

Every relation must carry `source.file` + `source.quote` (or `inferred: true`).
The self-check fails `relations_have_source` otherwise, and
`relations_resolve_entities` fails if either endpoint is not a declared entity in
the same panel.
