# Graphical abstract panels: layout and reading order

A graphical abstract is a **single page** that a reader should traverse in the
order **question → method → result → conclusion** without getting lost. The
Skill enforces this by making each element a titled panel and checking that all
four are declared.

## Panel grid

- 1 panel → 1×1; 2 panels → 1×2; 3–4 panels → 2×2, read row-major
  (top-left → top-right → bottom-left → bottom-right).
- The `title` is centered above the panels and wraps to the panel width; it never
  overlaps the legend.
- The legend (relation types + node shapes actually used) is placed at the upper
  right and is generated from the spec, so it cannot drift from the drawn glyphs.

## Panel kinds

| kind | content | fields |
|---|---|---|
| `text` | bullet key points | `points` (list of strings or `{text, source}`) |
| `diagram` | entities + relations (mini mechanism / pathway) | `entities`, `relations`, optional `zones` |
| `chart` | bar chart (default) or line chart (`chart_type: "line"`) from source data | `data`, `x.column`, `y.column`, `y.unit`, optional `error: {column, kind}` (symmetric) or `error: {lower_column, upper_column, kind}` (asymmetric CI), optional `significance: [{between, label, p}]`, `chart_type` |

## Rules that keep panels readable

- **Short node labels** (≤ ~24 chars). A node is a place in the pathway, not a
  sentence. Move long enumerations (gene lists, conditions, concentrations) into
  `source.quote` so the figure stays legible and the detail stays verifiable.
- **One idea per text point.** A bullet should be a single claim; split compound
  claims so each can be traced to one quote.
- **One visual channel per meaning.** A bar height (or line-point position)
  encodes the value; a node color encodes a class; an arrowhead encodes
  causality. Do not reuse one channel for two meanings in the same panel.
- **Show the uncertainty.** For a mean result, declare `error: {column, kind}`
  so error bars are drawn and their kind (SD/SEM/CI) is recorded, instead of
  silently dropping the dispersion. For an asymmetric confidence interval
  (e.g. "0.41 to 10.05"), use `error: {lower_column, upper_column, kind: "CI"}`
  with the absolute bounds; they are converted to offsets from the estimate.
- **Conditions on the figure.** Units, doses, time points and cell lines belong
  on the axis label or in the panel title (e.g. "Result (G1 arrest)"), and in the
  source quote, not hidden in the node label.

## Reading-order checks (enforced)

`validate_abstract` checks `element_question`, `element_method`, `element_result`,
`element_conclusion` against the panel titles/ids. Missing an element is a fail,
not a warning, because a graphical abstract without all four is incomplete.

## Explicit placement

An entity may carry `x`/`y` to override the auto-layout (e.g. a two-column
pathway or a side inhibitor such as AG490). The auto-layout stacks a panel
diagram vertically; for a branchy or two-column mechanism, set `x`/`y` or use
multiple small diagram panels.
