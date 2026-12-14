# Layout templates

Three single-page layouts, chosen by the material's reading order and panel
count. All three keep the four reading-order roles (problem → method → result →
conclusion) in a fixed visual band, so the reader never loses the main line.

## 1. Four horizontal bands (`layout: bands`)

Best for a mechanism + a single key result + a short conclusion.

```
+------------------------------------------------------------+
|  TITLE (centered, wraps to panel width)                     |
+------------------------------------------------------------+
|  a) PROBLEM        —  one or two question bullets          |
+------------------------------------------------------------+
|  b) METHOD         —  entities + causal relations (diagram)|
+------------------------------------------------------------+
|  c) RESULT         —  bar/line chart from source data      |
+------------------------------------------------------------+
|  d) CONCLUSION     —  takeaway bullet(s)                   |
+------------------------------------------------------------+
```

Set `"layout": "bands"` in the spec (default). Panels stack top-to-bottom; each
role is one band. The legend sits to the right of the method band.

## 2. Two-by-two grid (`layout: grid`)

Best for a fuller study where the method and result each need room.

```
+---------------------+---------------------+
| a) PROBLEM          | b) METHOD           |
+---------------------+---------------------+
| c) RESULT           | d) CONCLUSION       |
+---------------------+---------------------+
```

Set `"layout": "grid"`. Reading order is left-to-right, top-to-bottom
(problem → method → result → conclusion), matching the rubric's order.

## 3. Flow-style single diagram (`layout: flow`)

Best for a mechanism-only figure (no numeric result). Use the `apparatus` /
`flowchart` / `roadmap` `figure_type` instead of `graphical_abstract` — the four
reading-order roles are not required, and the self-check skips `element_*`.

```
+------------------------------------------------------------+
|  TITLE                                                      |
+------------------------------------------------------------+
|  A ──activation──▶ B ──activation──▶ C ──inhibition──▶ D   |
|  (molecule)      (protein)       (gene)       (phenotype)  |
+------------------------------------------------------------+
|  Legend: activates / inhibits    Node shapes: ...           |
+------------------------------------------------------------+
```

## Panel rules (all layouts)

- Each entity belongs to exactly one panel; the driver's `panel_plan.json` fails
  if an entity id is assigned to two panels.
- A `diagram` panel node label should be short (≤ ~24 chars); long gene lists go
  in `source.quote`.
- Panel letters `a) b) c) d)` are added automatically; disable with
  `"panel_labels": false`.
- A spatial panel (cell/tissue at a physical scale) may carry
  `"scale": {"value": 50, "unit": "µm"}`; causal pathways omit it.
