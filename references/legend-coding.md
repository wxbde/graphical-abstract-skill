# Legend and data encoding rules (图例与数据编码)

The legend must equal the figure: every symbol actually drawn appears, and no
legend item describes something not drawn.

## Auto-generated legend

`render_figure` generates the legend from the nodes/edges actually present:
every relation type used (with its arrow/line style) and every entity type used
(with its real shape). Do not hand-write a legend that disagrees with it.

## Data encoding

If a node's color, size, or an edge's width encodes a value (flow rate,
temperature, priority, confidence), the mapping must be declared in
`legend.data_encoding` as short strings, e.g.:

```json
"legend": {"data_encoding": [
  "node color: temperature (°C) — blue=cold, red=hot",
  "edge width: flow rate (mL/min)"
]}
```

The check `data_encoding_declared` fails if a color/size-coded node has no such
mapping. The strings are rendered in the legend so legend == figure.

## Rules

- Same color must mean the same thing everywhere; do not reuse one color for two
  meanings.
- Numbers written on the figure must appear in the glyph map with their source
  (file + quote + value).
- If the material gives no value for an annotated number, mark it `inferred`.

## Grayscale / colour-vision safety

Entity categories are separated by **shape first** (hexagon / circle / diamond /
ellipse / rounded rectangle), not by colour alone, so the figure stays legible
when printed in grayscale. Chart bars carry their numeric value above the bar and
a category label below it, so they remain readable without relying on fill hue.
