# Failures and lessons (graphical abstract Skill)

Each entry is a defect that a real material or a targeted self-check exposed,
and the fix. The list is the evidence base for the "reliability" and "innovation"
rubric items.

| # | failure | symptom | fix |
|---|---|---|---|
| 1 | title longer than the panel row | the legend at upper-right covered the title | wrap the title to the panel width and center it over the panels, not the full canvas |
| 2 | chart value label collided with the y-label | the tallest bar's "92" overlapped "Viability (%)" | give the chart a top margin and put the y-label above it, vertically separated from the value labels |
| 3 | long chart category label overflowed its slot | "ED-40515(-)" clipped/overlapping the next label | truncate to the slot width with "…" (full name kept in the glyph source) and add a right margin |
| 4 | long gene label overflowed its node | a 60-char gene list made a tall node that overlapped neighbours | wrap to the node width, cap at 4 lines, and keep node labels ≤ ~24 chars; long lists go in `source.quote` |
| 5 | panel with no content passed silently | a declared panel could be empty | `panels_have_content` fails a panel with no entities/relations/data/points/text |
| 6 | reading-order element undeclared | no signal that the "conclusion" was missing | `element_question/method/result/conclusion` fail when the keyword is absent from panel titles/ids |
| 7 | relation checks were not panel-aware | checkpoints showed `n/a` for abstracts | validate direction, dangling endpoints and arrow encoding per panel, so the relations checkpoint is real |
| 8 | driver imported the old module name | `ModuleNotFoundError: apparatuslib` | the graphical-abstract library is `abstractlib.py`; the driver imports it by that name |
| 9 | `data_encoding_declared` was a fake pass | it checked the spec declared `legend.data_encoding` but the legend never drew the strings | render the mapping strings in the legend and check the first 8 chars are actually in the SVG |
| 10 | panel chart had no error bars | a result panel with mean±SD dropped the uncertainty | draw error bars scaled to the axis and record `error` + `error_kind` in the glyph source |
| 11 | rubric16 point "numbers trace to source" was n/a | `bar_heights_match_source` was not produced for abstract chart panels | add a per-bar consistency check (drawn value == recorded source value) so the point resolves to pass/fail |
| 12 | a bar's number existed only in the glyph map | the value was never printed on the figure, so a reader could not see it | print the value above every bar and add `bar_values_in_svg` (value string must be in the SVG) |
| 13 | `svg_content` was read after the checks that need it | `UnboundLocalError` on the bar-value check | read the SVG once, before the first check that uses it, and reuse |
| 14 | `kind: "point"` was overloaded by text bullets and line-chart data | the chart checks picked up text bullets and flagged them as null data | rename text bullets to `kind: "bullet"`; reserve `point` for line-chart data points |
| 15 | SVG/PDF embedded a wall-clock timestamp | `<dc:date>` (SVG) and `/CreationDate` (PDF) broke byte-for-byte reproducibility | save SVG with `metadata={"Date": None}` and PDF with `metadata={"CreationDate": None}` |
| 16 | a short data-encoding string wrapped mid-token | `s[:8]` spanned a line break, so a rendered mapping was reported missing | verify the first rendered (wrapped) line of each mapping, not a fixed prefix |
| 17 | a long legend could clip at the canvas bottom | the canvas height ignored the legend, so 12+ types overflowed | estimate the legend height and extend the canvas before sizing the figure |
| 18 | no check that text stays inside the canvas | a legend/panel could clip without any check flagging it | add `text_within_canvas`: every `<text>` y must be inside the SVG viewBox height |
| 19 | a dense line panel printed every value and every x label | 12 points produced overlapping value and category labels | thin value + x labels to first / every ceil(n/6)-th / last, and record `value_label` so the check only requires the printed values |
| 20 | the completeness dimension lists a scale bar (比例尺) but the skill had none | spatial panels (cell/tissue anatomy) could not state a physical scale | add a per-panel `scale` bar + `scale_rendered` check; causal pathways omit it |
| 21 | source-preserving edits relied on the agent remembering to fill `changes` | a forgotten `changes` entry made the edit unverifiable | the driver auto-diffs the spec against the previously saved `<name>_spec.json` and writes `auto_changes` |
| 22 | `source_versions` only scanned top-level sources | panel-level sources (graphical-abstract) and multi-figure sources were never hashed | recurse `scan()` through `panels` and `figures` so every source file is versioned |
| 23 | the SVG was editable but not semantically layered | matplotlib emitted flat `patch_1`/`text_2` groups, so no layer could be selected by name | set `gid` on entities/relations/panels → `entity:<panel>:<id>:shape/label` etc., and check `layers_present` |
| 24 | a long legend gloss (`phenotype / outcome`) overflowed the canvas right edge | the gloss text was drawn unwrapped at a fixed column width, so 19 chars at 6 pt ran past the canvas | wrap legend glosses to the column width (`_label_lines`), account for the wrapped height, and add `text_x_within_canvas` |
| 25 | a long Chinese sentence in a text panel overflowed the panel (ran across borders) | `_label_lines` wrapped on spaces only, but CJK has no spaces, so the whole sentence stayed on one line | break a space-less token wider than one line character-by-character (greedy), and add `cjkwrap_test.py` |
| 26 | text kept overflowing panels even after wrapping | `_text_width` calibrated `em = fs*dpi/72`, but matplotlib's default axes box is ~77.5% of the figure, so text rendered ~29% wider than estimated | `fig.subplots_adjust(left=0,bottom=0,right=1,top=1)` so 1 data unit == 1 px == 1/dpi inch, making the heuristic exact |
| 27 | the legend looked cramped (`converts to` / `phenotype / outcome` wrapped to two lines; last arrow grazed the "Node shapes" heading) | the graphical-abstract legend column was 260 units and compound glosses (`X / Y`) were too wide for one line | widen the column to 300, shorten compound/multi-word glosses to single words, and add breathing room before the "Node shapes" heading |
| 28 | a Chinese figure showed an English legend (and vice versa was impossible) | the legend glosses and section headers were hard-coded English | auto-detect CJK in the title/panels and localize the legend (`GLOSS_ZH`), keeping English for English figures |
| 29 | an asymmetric confidence interval (e.g. 0.41 to 10.05) could not be drawn | error bars only accepted one symmetric `column` (± offset) | add `lower_column`/`upper_column` (absolute bounds) → per-point offsets, wired through `_panel_chart`, `render_bar_chart`, `render_line_chart`, and the glyph `source` |
| 30 | a group comparison (p-value / asterisk) could not be annotated in a panel chart | significance brackets existed only in the standalone chart, not the graphical-abstract panel | port bracket drawing to `_panel_chart` (above the highest error bar), record `significance` glyphs, and add `significance_recorded` |
| 31 | a line chart with a confidence interval showed only bars, not the spread | asymmetric lower/upper bounds were drawn as whiskers but not as a continuous band | `fill_between` the lower/upper bounds on both the panel and standalone line charts |
| 32 | `auto_repair_spec` fabricated a causal direction for unstated relations | a relation whose orientation the material did not state was defaulted to `forward`, drawing a one-way arrow and asserting a false cause→effect | default missing `direction` to `unknown` and draw a neutral dashed line with no one-way arrowhead; both renderer paths handle the `unknown` branch |
| 33 | a missing reading-order element demoted to a warning | a graphical abstract missing question/method/result/conclusion still passed (`success`), so the 完整性 dimension silently lost points | restore `element_question/method/result/conclusion` as hard failures (`partial`); mechanism-only figures use `apparatus`/`flowchart`/`chart`, not `graphical_abstract` |
| 34 | panel node labels wrapped mid-word into fragments | `_panel_diagram` passed `max_w = w - 8` while `_label_lines` subtracts another 30 internally, and `fs2` was truncated/clamped, so "Survival" rendered as "Surv"/"ival" | pass `max_w = w + 30` so the text area equals the node width the layout already reserved; compare labels against the SVG's flattened text (`_svg_text_flat`) so a wrapped label is not reported missing |
| 35 | `entity_labels_in_svg` was a fake pass for a blank label | an entity with an empty `label` produced an empty token that the substring check skipped | treat an empty token as a failure, so a box with no label is flagged |
| 36 | same-shape entity colours collapsed under colour blindness | `molecule` vs `process` (both hexagon, both purple) and `protein` vs `gene` (both rounded_rect) became indistinguishable under deuteranopia/grayscale | reassign the biological stroke colours to be luminance-separated within each shape group, and add `colors_distinguishable` (Machado deuteranopia + grayscale simulation, flagged per type pair) |
| 37 | a long standalone chart title overflowed the canvas | `text_x_within_canvas` failed on a 47-char title | wrap the bar/line chart title with `textwrap` (width 42) before `set_title` |

Inherited from the apparatus/roadmap Skill (already fixed and carried over):
arrow endpoint offset (ray–rect), CJK width underestimation (0.57 em vs 1.0 em),
diamond radius blowing up on wide boxes, significance-bracket fixed offset,
legend spacing in points vs pixels, step-badge overlap, group vertical centering,
empty-iterable crash, `source_versions` empty (file/path key + absolute paths),
missing chart column silently rendering empty, null value silently plotted as 0.
