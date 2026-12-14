# Glyph library

The visual grammar: **shape + colour** encodes an entity's type (two redundant
channels, so a colour-blind or grayscale reader still distinguishes categories);
**endpoint + linestyle** encodes a relation's causal type; **length** (bar
height) or **position** (line point) encodes a numeric value. The legend renders
only the glyphs actually used, so the legend and the drawn glyphs cannot drift.

## Entity shapes (per type)

| type | shape | stroke | rationale |
|---|---|---|---|
| molecule / ligand | hexagon / circle | purple `#7d3c98` / gold `#d4ac0d` | small molecule, drug |
| protein / receptor | rounded_rect / circle | dark blue `#154360` / dark red `#7b241c` | enzyme, kinase, receptor |
| gene | rounded_rect | green `#148f77` | target gene, oncogene |
| cell / tissue | ellipse / rounded_rect | green `#1e8449` / gold `#b7950b` | cellular/tissue level |
| sample / device / material | ellipse / rect / ellipse | dark red `#7b241c` / green / … | experimental object |
| phenotype | diamond | orange `#a04000` | observable outcome |
| process / organelle | hexagon / circle | slate `#85929e` / orange `#ca6f1e` | infection, organelle |

Shape is the primary channel; colour discriminates within a shape group. The
`colors_distinguishable` self-check verifies that entities of different types
sharing a shape stay distinguishable under deuteranopia and grayscale.

## Relation endpoints + linestyles (per type)

| type | endpoint | line | meaning |
|---|---|---|---|
| activation / transport / catalysis / transformation | arrow | solid | promotes, moves, converts |
| inhibition | t-bar | solid | suppresses |
| binding / interaction | none / arrow | solid / dotted | binds, interacts |
| regulation / localization / signal | arrow | dashed / dotted | modulates, localizes, signals |
| flow / sequence / dependency / … | arrow | (apparatus reuse) | staged order |

`direction` ∈ `forward` / `backward` / `bidirectional` / `unknown`. A relation
whose orientation the material does not state is drawn as a neutral dashed line
with **no** one-way arrowhead (`unknown`) — never a fabricated cause→effect.

## Data encoding

| field | channel | glyph |
|---|---|---|
| a value column | bar height (length) | rectangle, value printed above |
| a value column (line) | point position + connecting line | circle + line |
| error column | whisker length / shaded band | error bar / `fill_between` |
| significance pair | bracket + label | comparison bracket + `*` |

Every numeric value carries its source quote and the source-file sha256 in
`provenance.json`; the `bar_heights_match_source` / `bar_values_in_svg` checks tie
the drawn number back to the recorded source value.

## Legend contract

- The legend auto-lists the relation types and node shapes actually used.
- A custom `color` / `size` / `width` on an entity or edge is a *data encoding*
  and must be declared in `legend.data_encoding`; the self-check verifies the
  mapping string is actually rendered in the SVG (`data_encoding_declared`).
- Units are never omitted: every chart declares `y.unit` (or `y.dimensionless`).
