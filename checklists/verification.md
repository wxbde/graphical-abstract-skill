# Verification checklist

The Skill's self-check is **real evidence**, not a self-report: it reads the
rendered SVG/PNG/PDF back and checks the glyph map against the spec. Below is the
full check set for a `graphical_abstract`, plus the negative controls that must
fail.

## Graphical-abstract checks (run by `validate_abstract` + `verify_rendered_outputs`)

| check | passes when |
|---|---|
| `panels_present` | ≥ 1 panel declared |
| `panels_have_content` | every panel has entities/relations/data/points/text |
| `element_question` / `element_method` / `element_result` / `element_conclusion` | the four reading-order elements are declared in panel titles/ids |
| `entities_present` | ≥ 1 entity across panels |
| `entity_types_valid` | every entity type is in the semantic table |
| `relation_types_valid` | every relation type is in the semantic table |
| `relations_present` | ≥ 1 relation across panels |
| `relations_have_direction` | every relation has a `direction` |
| `relations_resolve_entities` | every `from`/`to` is an entity in the same panel |
| `arrow_matches_relation` | drawn endpoint/linestyle match the relation type |
| `entities_have_source` / `relations_have_source` | every entity/relation has `source` or `inferred` |
| `glyphs_match_entities` | one entity glyph per declared entity |
| `glyphs_have_source` | every entity/relation/bar/point/bullet glyph carries a source |
| `entity_labels_in_svg` | each entity label's flattened text is actually present in the SVG `<text>` (wrapped labels compared line-break-free; a blank label fails) |
| `colors_distinguishable` | entities of different types sharing a shape stay distinguishable under deuteranopia and grayscale simulation |
| `layers_present` | the SVG carries semantic layer ids (`panel:` / `entity:` / `relation:`) so layers are selectable by name |
| `data_attrs_present` | each drawn entity/relation/bar carries `data-entity-id` / `data-relation` / `data-value` + `data-source-*` attributes, so the SVG alone is traceable to the source |
| `text_x_within_canvas` | every text element's estimated right edge stays inside the canvas width (catches a long unwrapped legend gloss overflowing the right edge) |
| `no_placeholder_labels` | no lorem/xxx/???/待填/todo tokens anywhere |
| `legend_present` | the legend block is in the SVG when entities/relations exist |
| `data_encoding_declared` | the mapping strings are rendered in the legend and present in the SVG (not just declared) |
| `glyphs_have_source_value` | every bar/point glyph carries a numeric source value |
| `no_null_glyphs` | no bar/point glyph has a null value |
| `bar_heights_match_source` | each drawn bar/point value equals its recorded source value |
| `bar_values_in_svg` | each numeric value is actually printed on the figure |
| `error_kind_recorded` | a chart `error.column` (or `lower_column`+`upper_column`) has a stated `error.kind` (SD/SEM/CI) |
| `significance_recorded` | a chart `significance` list actually produces a bracket glyph (and the `*`/label is in the SVG) |
| `scale_rendered` | a panel declaring a `scale` has its `value unit` label actually in the SVG |
| `png_exists` / `png_not_blank` | PNG exists and non-white pixel fraction > 0.005 |
| `pdf_exists` / `pdf_non_trivial` | PDF exists, > 2000 bytes and references an embedded font |
| `svg_exists` / `svg_has_text` | SVG exists and has `<text>` elements |
| `text_within_canvas` | every `<text>` y-coordinate is inside the SVG viewBox height (no legend/panel clipping) |

## Determinism

Render the same spec twice into two directories; the two PNGs, SVGs, and PDFs must
each be byte-identical and the two glyph maps must be identical. The library sets
a fixed `svg.hashsalt` and `Agg` backend, and strips wall-clock timestamps
(`metadata={"Date": None}` for SVG, `metadata={"CreationDate": None}` for PDF),
so layout and metadata are deterministic.

## Negative controls (each must FAIL, not silently pass)

| input | expected |
|---|---|
| empty `panels` / empty data | `panels_present` or `glyphs_have_source_value` fail |
| entity without `source` | `entities_have_source` fail |
| relation to an unknown entity | `relations_resolve_entities` fail |
| relation without `direction` | `relations_have_direction` fail |
| invalid entity/relation type | `entity_types_valid` / `relation_types_valid` fail |
| a reading-order element missing | the matching `element_*` fail |
| placeholder text ("待填") | `no_placeholder_labels` fail |
| a color-coded node with no data-encoding legend | `data_encoding_declared` fail |
| a missing chart column | `ValueError` naming the missing column |
| a null data cell | recorded as null; `no_null_glyphs` fail |
| two same-shape types given the same colour | `colors_distinguishable` fail |

## Re-verification after an edit

Re-run `run_case.py --spec <name>_spec.json` and confirm: the new label appears in
the SVG, the old one is gone, the glyph count is unchanged, and `changes` records
the edit. Never hand-edit the PNG; edit the spec.
