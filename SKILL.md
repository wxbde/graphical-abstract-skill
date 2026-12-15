---
name: graphical-abstract
description: Turn a research material (paper, protocol, experiment log) into a single-page editable graphical abstract — title plus question/method/result/conclusion panels with source-traceable biological entities, causal relations and data encoding — exported as layered SVG, embedded-font PDF and high-DPI PNG with a JSON provenance record. Use when the task asks for a graphical abstract, research figure summary, or mechanism-plus-result one-pager.
---

# Graphical Abstract Skill

Build a single-page **graphical abstract** that a reader can verify, re-run and
edit. The output is a one-page figure (question → method → result → conclusion)
plus a `result.json` provenance record. Scientific judgement stays with the
model; this Skill guarantees the mechanical contract: every glyph traces to a
source, the layout is deterministic, and the deliverable is an editable layered
SVG rather than a flat bitmap.

## Where files live

- Input: `/input/case.json` and `/input/task.md`; the source material (PDF/CSV/
  XLSX) is under `/input` or named by the case. Read the actual files — never
  infer content from a file name.
- Work: `/app/work`. Output: `/app/output/result.json` + figures.
- Skill resources live under `/skills/weekly-skill/`: `scripts/abstractlib.py`
  (library), `scripts/run_case.py` (one-command driver), `references/*`,
  `schemas/`, `checklists/`, `templates/`.
- If `/skills/weekly-skill` is missing, apply the tables inline and write
  minimal matplotlib/SVG directly.

## Fast path (preferred — three steps)

1. Read `/input/case.json`, `task.md`, and the actual material. Take `case_id`
   from case.json and copy its `output_contract` (if any) into the spec so the
   result echoes every required field. **Get the text out of a PDF first** —
   `python /skills/weekly-skill/scripts/extract_text.py --input /input/paper.pdf --out /app/work/paper.txt`
   (uses `pdftotext`; CSV/XLSX stay tabular for the chart route). Start from the
   skeleton `templates/spec_skeleton.json` and fill it. **Route by the
   material**, then extract:

   | material looks like | figure_type |
   |---|---|
   | a mechanism / pathway (molecules, proteins, cells + causal arrows) | `graphical_abstract` with a `diagram` method panel |
   | tabular numbers (measurements ± error, groups) | `chart`, or `graphical_abstract` with a `chart` result panel |
   | a full study (question + method + result + conclusion) | `graphical_abstract` (four panels) |
   | a self-check rubric request | use `templates/rubric16.json` + `apply_rubric` |
   | an equipment / numbered procedure / staged roadmap | `apparatus` / `flowchart` / `roadmap` |
   | **edit an existing figure** (add/change/remove an entity, relation or number) | reconstruct the spec from the existing SVG/text, apply the edit in the spec, re-render, and record it in `changes` (see Step 6) |

   Extract the **question**, the **method** (entities + relations), the
   **result** (numbers), and the **conclusion**, each with a `source` quote from
   the material. Record what was read so a reviewer can re-open the same files:
   `"inputs": {"case": "/input/case.json", "material": "/input/paper.pdf"}`,
   and list source files in `"sources"`. Write `spec.json`.

2. Render and verify in one command. **When `/input/case.json` carries an
   `output_contract` (the platform's fixed cases), use `harbor_run.py`**, which
   probes case.json for `case_id` + `output_contract` + source material, runs the
   renderer, and fills every contract field with the real artifact path and a
   `present`/`missing` status (fields flattened to the top level of
   `result.json`):

   ```bash
   python /skills/weekly-skill/scripts/harbor_run.py \
       --case-json /input/case.json --spec spec.json --out-dir /app/output
   ```

   Otherwise (no output_contract), the plain driver suffices:

   ```bash
   python /skills/weekly-skill/scripts/run_case.py --spec spec.json --out /app/output --name figure1 --case-id CASE
   ```

   (Replace `CASE` with the `case_id` from step 1; it is echoed into
   `result.json`.)

3. Read the printed verification. First the driver prints a `[spec_lint]`
   block — **actionable extraction warnings** (dangling edge, empty label/quote,
   empty data, placeholder text); fix every line there in one pass and re-run.
   Before rendering it also **auto-repairs** recoverable mechanical gaps — a
   missing relation `direction` (→ `unknown`, drawn as a neutral line with no
   one-way arrowhead), an unknown or miscased entity/relation `type`, an
   uninherited `source`, a placeholder label — and lists each fix in `result.json`
   under `auto_repairs`. It never invents a fact (a quote, a label, a scale value,
   a number). The driver also runs a **verbatim-source gate** (`quotes_verbatim_in_source`):
   every `source.quote` is stripped of citation brackets / full-/half-width
   whitespace and must appear verbatim in the referenced source file's full text.
   A fabricated or misattributed quote is a hard `fail` (downgrades to `partial`);
   a source that is a URL/reference name with no local file is reported as `warn`
   (unverifiable), never a false fail. Only a remaining `fail` is a real defect
   (dangling edge, blank preview, value/source mismatch, fabricated quote) — fix
   the spec and re-run. The exact spec is
   saved as `figure1_spec.json` for verbatim re-runs. `references/extraction-example.md`
   has the ten most common mistakes and their fixes.

This produces `figure1.svg` (editable) + `.pdf` + `.png` + `figure1_glyph_map.json`
+ `result.json` (case_id, status, six checkpoints, sources, source_versions,
verification, changes, uncertainty, `partial` flag) plus three derived
traceability artefacts: `panel_plan.json` (reading-order roles, `must_show`),
`provenance.json` (entity/relation/value → source quote + file sha256), and
`encoding_map.json` (field → visual channel → unit → legend id). The SVG is also
self-describing: every drawn glyph carries `data-entity-id` / `data-relation` /
`data-value` plus `data-source-file` / `data-source-quote` / `data-source-sha256`,
so the figure alone traces to the material without opening the JSON sidecars.

## Spec schema

`figure_type` is one of:

- `graphical_abstract` — a title + 2×2 (or 1×n) panels in reading order
  (question → method → result → conclusion). Each panel is a `diagram`,
  `chart`, or `text`.
- `apparatus` / `flowchart` / `roadmap` — the single-diagram forms (see
  `references/apparatus-structure.md`, `flow-sequence.md`, `roadmap-stages.md`).
- `chart` — a standalone bar/line/scatter from source data (see below).

### graphical_abstract example

```json
{
  "figure_type": "graphical_abstract",
  "title": "Inhibition of Jak-Stat suppresses ATL cell growth",
  "panels": [
    {"id": "question", "title": "Question", "kind": "text",
     "points": ["Does constitutive Jak-Stat activation drive ATL cell growth?"],
     "source": {"file": "PMC1483830", "quote": "determine whether activation of Jak-Stat pathway is responsible for the proliferation and survival of ATL cells"}},
    {"id": "method", "title": "Method", "kind": "diagram",
     "entities": [
       {"id": "jak", "label": "Jak1/2/3", "type": "protein",
        "source": {"file": "PMC1483830", "quote": "constitutive phosphorylation of Jak proteins"}},
       {"id": "stat", "label": "Stat3 / Stat5", "type": "protein",
        "source": {"file": "PMC1483830", "quote": "Constitutive activation of Stat3 and Stat5 was observed"}}
     ],
     "relations": [
       {"id": "r1", "from": "jak", "to": "stat", "type": "activation", "direction": "forward",
        "source": {"file": "PMC1483830", "quote": "Jak proteins transduce signals by phosphorylating Stat proteins"}}
     ]},
    {"id": "result", "title": "Result (G1 arrest)", "kind": "chart",
     "data": {"rows": [["line", "G1"], ["MT-2", 72], ["HUT-102", 83], ["ED-40515(-)", 44]]},
     "x": {"column": "line", "label": "Cell line"},
     "y": {"column": "G1", "label": "G1 phase with AG490", "unit": "%"},
     "source": {"file": "PMC1483830", "quote": "G1 phase [MT-2: from 52% to 72%; HUT-102: from 51% to 83%; ED-40515(-): from 35% to 44%]"}},
    {"id": "conclusion", "title": "Conclusion", "kind": "text",
     "points": ["Jak-Stat activation drives ATL growth; AG490 inhibition is a new therapy."],
     "source": {"file": "PMC1483830", "quote": "Inhibition of this pathway may provide a new approach for the treatment of ATL"}}
  ],
  "sources": [{"path": "PMC1483830", "role": "primary",
               "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC1483830/"}]
}
```

Panel rules:

- `kind` ∈ `diagram` (entities + relations), `chart` (source data), `text`
  (bullet `points`). A `chart` panel defaults to bars; set `"chart_type":
  "line"` for a time series / dose-response (points + connecting line).
- A `diagram` panel node label should be **short (≤ ~24 chars)**; put the long
  enumeration (gene lists, conditions) in `source.quote`, not in the label.
- The four reading-order elements should be declared so they are checkable: use
  titles/keywords `question`/`method`/`result`/`conclusion` (or 问题/方法/结果/
  结论; a `mechanism`/`pathway`/`diagram` title counts as `method`). A missing
  element is a **hard failure** (honest `partial`) — the graphical-abstract
  rubric requires all four in reading order, so a mechanism-only or chart-only
  figure must use the `apparatus` / `flowchart` / `chart` form instead of
  `graphical_abstract`.
- Multi-panel abstracts get panel letters `a)` `b)` `c)` … added to the header
  automatically; set `"panel_labels": false` (spec) or `"panel_label": false`
  (panel) to suppress them.
- Explicit `x`/`y` on an entity overrides the auto-layout for precise placement.
- A **spatial** panel (cell / tissue / organelle at a physical scale) may carry
  `"scale": {"value": 50, "unit": "µm"}` to draw a scale bar; the self-check
  verifies the `value unit` label is actually rendered. A causal pathway has no
  physical scale and should omit it.
- **Conditions on the figure**: units, doses, time points and cell lines belong
  on the axis label or in the panel title (e.g. "Result (G1 arrest)"), not
  hidden only in the source quote. Every chart must declare `y.unit` (or
  `y.dimensionless: true` when the quantity is a count/ratio) — the check
  `y_unit_or_declared` fails otherwise.

### Entity types (shape = visual grammar)

| kind | examples | shape |
|---|---|---|
| molecule / ligand / receptor | small molecule, virus, drug | hexagon / circle / circle |
| protein | kinase, TF, enzyme | rounded_rect |
| gene | target gene, oncogene | rounded_rect (green) |
| cell / tissue / organelle | T-cell, tumor, mitochondria | ellipse / rounded_rect / circle |
| sample / device / material | biopsy, sensor, nanoparticle | ellipse / rect / ellipse |
| phenotype / outcome | proliferation, survival | diamond |
| process | infection, differentiation | hexagon |
| equipment / instrument / component / waste / energy / stage / milestone / method / target / input / output / decision / step | (apparatus/roadmap reuse) | see references |

### Relation types (endpoint + line = causal/spatial grammar)

| kind | endpoint | line | meaning |
|---|---|---|---|
| activation / transport / catalysis / transformation | arrow | solid | promotes, moves, converts |
| inhibition | tbar | solid | suppresses |
| binding / interaction | none / arrow | solid / dotted | binds, interacts |
| regulation / localization / signal | arrow | dashed / dotted | modulates, localizes, signals |
| flow / sequence / dependency / split / merge / recycle / waste_out / branch / loop / connect / unknown | arrow | (reuse) | apparatus/roadmap relations |

`direction` ∈ `forward` / `backward` / `bidirectional` / `unknown`. It is
optional; when the material does not state an orientation, leave it out (or set
`unknown`) and the driver draws a neutral dashed line with **no one-way
arrowhead** — never assert a causal direction the material does not state. An
`inferred` or `uncertain` relation (with `evidence`) is drawn dashed and recorded
as such. Entity/relation `type` is matched case-insensitively, so `Protein` ==
`protein`.

### Data encoding + legend

- Chart panels map a column to **bar height** (or **point position** for
  `chart_type: "line"`); the numeric value is printed above each bar / beside
  each point so it is readable and checkable. A dense line series (>6 points)
  thins the value and x labels to first / every ceil(n/6)-th / last so they do
  not overlap. `error: {"column": ..., "kind": "SD"|"SEM"|"CI"}` draws symmetric
  error bars; `error: {"lower_column": ..., "upper_column": ..., "kind": "CI"}`
  draws asymmetric confidence-interval bars (lower/upper are **absolute bounds**,
  converted to offsets from the point estimate). On a line chart the same
  lower/upper columns also fill a shaded confidence band. Either way the kind is
  recorded.
- `significance: [{"between": ["A", "B"], "label": "*", "p": 0.01}]` draws a
  comparison bracket above the bars and records the glyph (`significance_recorded`).
- A custom `color` / `size` / `width` on an entity or edge encodes a value and
  therefore requires `legend.data_encoding` mapping that visual channel back to
  its value; the legend **renders** each mapping string and the self-check
  verifies the string is actually in the SVG (not just declared).
- The legend auto-lists the relation types and node shapes actually used, so the
  figure legend and the drawn glyphs cannot drift apart.
- The legend is auto-localized: when the title/panels are Chinese, the section
  headers and glosses render in Chinese (`图例`/`节点形状`/`激活`…); English
  figures keep the English legend.

### 16-point self-check (own16rubric case)

If the case asks you to self-check the figure against a 16-point rubric, do not
invent one — the platform's rubric is bundled as `templates/rubric16.json` and is
**unchanged**. Load it and let the library fill the machine-checkable points:

```python
import abstractlib as fl
rubric = fl.load_rubric("templates/rubric16.json")
verdicts = fl.apply_rubric(rubric, checks)   # checks from run_selfcheck
```

- Machine-checkable points get `pass` / `fail` / `n/a` from the real check
  results (n/a means the point does not apply to this figure type, e.g. step
  numbering for a non-flowchart).
- Points flagged `judgement` stay `review`: you settle them with concrete
  evidence, e.g. point 15 (source-preserving edit) is evidenced by the
  `changes` + `auto_changes` fields, and point 16 by `result.json`.
- Put the verdicts into `result.json` under `verification.rubric`.

## Workflow (step by step)

### Step 0 — Read, do not assume

Parse the PDF first (`pdf-text-tool` or `pdftotext`), then read the extracted
text. Record every entity, interaction, number and condition with its location.
Do not fill gaps from background knowledge; mark unstated links `inferred` with
a reason, and never invent a number the material does not contain.

### Step 1 — Extract the four elements

- **Question**: the research question or objective (text panel).
- **Method**: the entities and the causal/spatial relations between them
  (diagram panel).
- **Result**: the key quantitative finding (chart panel from source data).
- **Conclusion**: the takeaway, including conditions/limits (text panel).

Every entity, relation, bar and text point carries `source.file` + `source.quote`.

### Step 2 — Choose panel kinds and write the spec

Diagram panels for the mechanism; chart panels for numbers; text panels for the
question and conclusion. Keep labels short; move long lists into `quote`.

### Step 3 — Render + self-check

```bash
python /skills/weekly-skill/scripts/run_case.py --spec spec.json --out /app/output --name figure1 --case-id CASE
```

The driver renders SVG/PDF/PNG, writes the glyph map, runs the real-evidence
self-check (28–31 checks for a graphical abstract, depending on the panels), and
assembles `result.json`.

### Step 4 — Read the verification and fix any fail

Fails mean: missing source, invalid entity/relation type, dangling edge,
direction missing, a panel with no content, a reading-order element missing,
placeholder text, legend missing, data-encoding undeclared, label not drawn, or
a blank/corrupt export. Fix the spec and re-run.

### Step 5 — Output contract

Read `/input/case.json` for its `output_contract` and copy it into the spec; the
driver echoes every field. `result.json` always carries `case_id`, `status`,
`sources`, `source_versions` (sha256), `verification`, `checkpoints`,
`changes`, `uncertainty`, `limitations`.

### Step 6 — Source-preserving edit

Edit the saved `<name>_spec.json` (the source of truth) and re-run — do not
hand-edit the PNG. Two paths:

**A. Plain re-render** (a label/colour/layout change you are sure is legal):

```bash
python /skills/weekly-skill/scripts/run_case.py --spec OUT/figure1_spec.json --out OUT --name figure1 --case-id SAME_CASE_ID
```

`result.json` then carries `auto_changes` (the driver's own diff against the
previously saved spec) as a safety net.

**B. Reviewed edit with fact-change rejection** (preferred when the case asks
for an *edit*): keep the original spec and the edited spec, and let
`edit_abstract.py` classify every change — visual edits (label, colour, position,
size, shape, title, layout) are **applied**; scientific-fact edits (a source
quote, a number, an entity/relation type, a direction, a unit) are **rejected**
and reverted, so the figure never silently changes its meaning:

```bash
python /skills/weekly-skill/scripts/edit_abstract.py \
    --original orig_spec.json --edited edited_spec.json \
    --out-dir /app/output --name figure1 --case-id CASE
```

This re-renders the legal subset and writes `edit_report.json` (applied /
rejected / legal lists), `revision_diff.json` (old→new), and a `revisions/`
snapshot. Verify: the new label is in the SVG, the old one is gone, the glyph
count is unchanged, and any refused fact change is listed under
`rejected_edits`.

## Error handling

- **Missing numeric value**: the chart records the cell as `null` and the
  self-check fails `no_null_glyphs`; do not silently plot 0.
- **Column absent from data**: a clear `ValueError` names the missing column and
  the available ones.
- **Entity ambiguity / dangling edge / wrong direction**: the self-check fails
  `relations_resolve_entities` / `relations_have_direction`; resolve against the
  material, not a guess.
- **Text overflow / long label**: wrap to the node width and cap at 4 lines; keep
  labels short and put long lists in the quote. A long legend extends the canvas
  instead of clipping.
- **Font missing / CJK**: the library falls back through YaHei/SimHei/Noto CJK;
  PDF font is embedded (`pdf.fonttype=42`).
- **A material is missing or a value cannot be read**: return a `partial` status
  with the limit named in `limitations`; do not fabricate software state or data.

## Self-check checklist

See `checklists/verification.md` for the full check list (28–31 checks), negative
controls (empty data, missing column, null value, dangling edge, missing source,
placeholder text, blank export), and the determinism check.

## Resources

- `scripts/abstractlib.py` — `render_graphical_abstract`, `render_figure`,
  `render_bar_chart`, `render_line_chart`, `validate_abstract`,
  `validate_figure`, `validate_chart`, `verify_rendered_outputs`, `apply_rubric`,
  `build_panel_plan`, `build_provenance`, `build_encoding_map`,
  `color_accessibility`.
- `scripts/run_case.py` — one-command driver (writes `result.json` +
  `panel_plan.json` + `provenance.json` + `encoding_map.json`); pre-flights the
  spec with `validate_spec` and exits nonzero with a named reason on a malformed
  spec.
- `scripts/extract_text.py` — PDF/txt/md → plain text via `pdftotext` (mechanical
  step only; the semantic extraction stays with the Agent).
- `scripts/harbor_run.py` — Harbor/Playground runtime entry: probes
  `/input/case.json`, fills `output_contract` with artifact paths + status, and
  flattens the contract fields into `result.json` (use this on the platform).
- `scripts/edit_abstract.py` — source-preserving edit with fact-change
  rejection: diffs original vs edited spec, applies visual edits, reverts
  scientific-fact edits, writes `edit_report.json` + `revision_diff.json`.
- `scripts/stability_test.py` — determinism (byte-identical) + order-free
  structure under shuffled input (`--spec ... --json`).
- `scripts/baseline_compare.py` — eight-dimension gain vs a naive one-page dump,
  with numerator/denominator (`compare_report.json`).
- `references/abstract-panels.md` — panel layout, reading order, panel kinds.
- `references/biological-entities.md` — entity type table and label rules.
- `references/causal-relations.md` — relation type table and direction rules.
- `references/legend-coding.md` — color/size/width → data mapping rules.
- `references/extraction-example.md` — sentence-by-sentence text→spec walkthrough.
- `references/failures-and-lessons.md` — defects found on real materials and fixes.
- `assets/layout_templates.md` — bands / 2×2 / flow layouts.
- `assets/glyph_library.md` — shape/colour/endpoint/line visual grammar.
- `docs/innovation_evidence.md` — boundary and value vs a generic/naive pipeline.
- `examples/case_bank/` — minimal specs covering the six rubric aspects.
- `schemas/result.schema.md` — `result.json` contract.
- `checklists/verification.md` — the self-check and negative controls.
- `templates/style_default.json`, `templates/rubric16.json`,
  `templates/spec_skeleton.json` (empty spec skeleton to fill in).
