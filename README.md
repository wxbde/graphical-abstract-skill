# Graphical Abstract Skill (科研图形摘要)

Turn a research material into a **single-page, editable graphical abstract** —
title plus four panels in reading order (question → method → result →
conclusion) — with every glyph traceable to a source quote, deterministic
layout, and layered SVG / embedded-font PDF / high-DPI PNG exports plus a
`result.json` provenance record.

## Requirements

- Python 3.10+ with **numpy**, **matplotlib** (Agg + SVG/PDF backends), and
  **openpyxl** (optional, for `.xlsx` data). The evaluation environment provides
  `scientific-python` (numpy/matplotlib/openpyxl preinstalled). CJK text uses the
  first available of Microsoft YaHei / SimHei / Noto Sans CJK with a DejaVu Sans
  fallback.
- No network, no proprietary binaries, no symlinks; the library is pure text.

## Export parameters

- **SVG**: layered `<text>` (editable) with semantic layer ids —
  `panel:<id>:frame/header/title`, `entity:<panel>:<id>:shape/label`,
  `relation:<panel>:<id>` — so every layer is selectable by name; fixed hash
  salt for deterministic ids, no wall-clock `<dc:date>`.
- **PDF**: embedded TrueType fonts (`pdf.fonttype=42`), no `/CreationDate`.
- **PNG**: `dpi` from `style.figure.dpi` (default 300), white background.
- All three are byte-for-byte reproducible for the same spec.

## What it guarantees

1. **Traceability** — every entity, relation, bar and text point carries
   `source.file` + `source.quote` (or an explicit `inferred` marker); the glyph
   map links each drawn element back to the material. A **verbatim-source gate**
   (`quotes_verbatim_in_source`) additionally checks each `source.quote` appears
   verbatim (after stripping citation brackets / whitespace) in the referenced
   source file — fabricated quotes fail, unreadable sources warn.
2. **Determinism** — the same spec renders byte-identical PNG, SVG and PDF; the
   layout has a fixed hash salt and Agg backend.
3. **Editability** — the SVG keeps text as `<text>`; edit the saved spec and
   re-run, never hand-edit the PNG. The `changes` field records the edit.
4. **Real self-check** — 28–32 machine checks read the rendered SVG/PDF/PNG back
   (non-blank, font-embedded, labels present, arrows match types, data numbers
   trace to source, quotes verbatim in source, scale bars rendered, no
   placeholders, no dangling edges, no canvas overflow).
5. **Honest failure handling** — the six named failure classes (missing key value,
   entity ambiguity, text overflow, missing font, canvas overflow, export failure)
   degrade to a partial result with an explicit diagnosis, never a crash or a fake
   success (`exception_test.py` 6/6; `negative_controls_test.py` 12/12, incl. the
   source-preserving edit red-line and the 16-point rubric mapping).

## Files

- `SKILL.md` — usage, spec schema, workflow, error handling.
- `scripts/abstractlib.py` — the library (v1.20.0).
- `scripts/run_case.py` — one-command driver.
- `references/` — panel layout, biological entity types, causal relation types,
  legend/data encoding, extraction walkthrough, failures-and-lessons.
- `schemas/result.schema.md` — `result.json` contract.
- `checklists/verification.md` — the self-check and negative controls.
- `templates/` — default style + 16-point rubric.
- `examples/` — minimal runnable cases and a golden standard.

## Quick start

```bash
python scripts/run_case.py --spec examples/cases/signaling_abstract.json \
  --out /tmp/out --name figure1 --case-id demo
```

Then open `figure1.svg` / `.png` / `.pdf` and read `result.json`.

## Scope

- Handles **graphical abstracts** (multi-panel composite) and reuses the
  single-diagram forms (apparatus / flowchart / roadmap) and standalone charts.
- Does **not** write the paper, do statistics, or design experiments; it is
  responsible only for the figure's scientific content, layout, editability and
  export quality.
- Scientific judgement (which entity is which, whether an arrow is causal)
  remains with the model; this Skill enforces the mechanical contract and
  surfaces every violation as a machine-checkable fail.

## v1.21.0

- **结构先行**：新增 `build_panel_plan` → `panel_plan.json`（每面板 `role`=problem|method|result|conclusion、`must_show`、`caption_only`），校验四角色齐备 + 实体不跨面板重复；`partial` 布尔字段进入 result.json。
- **三元溯源**：新增 `build_provenance` → `provenance.json`（实体/关系/数值 → 来源 quote + 源文件 sha256）；result.json 平铺 `panel_plan` / `provenance` / `encoding_map`；**SVG 逐图元注入 `data-entity-id`/`data-relation`/`data-value` + `data-source-file`/`data-source-quote`/`data-source-sha256`**（`data_attrs_present` 校验），图稿本身即可独立溯源。
- **数据编码一对一 + 色觉可达性**：新增 `build_encoding_map` → `encoding_map.json`；新增 `color_accessibility`（deuteranopia + 灰度模拟）与 `colors_distinguishable` 校验；生物实体描边配色改为同形状组亮度分离的色盲安全色板。
- **确定性/增益证据**：新增 `stability_test.py`（字节级确定性 + 打乱输入顺序结构稳定）、`baseline_compare.py`（8 维度逐项分子/分母 + 效率对比 → `compare_report.json`）。
- **文字溢出**：单图/折线图标题自动换行（长标题不再越界）。
- **生态**：新增 `assets/layout_templates.md`、`assets/glyph_library.md`、`docs/innovation_evidence.md`、`examples/case_bank/`（六方面覆盖）。
- **Harbor 运行时入口**：新增 `scripts/harbor_run.py`——探测 `/input/case.json` 的 `case_id`/`output_contract`/源材料，把契约逐字段填成实际产物路径 + present/missing 状态并平铺进 `result.json` 顶层。
- **源保留编辑**：新增 `scripts/edit_abstract.py`——原始 vs 编辑后 spec 做 diff，视觉改动（标签/颜色/位置/形状/版式）应用，科学事实改动（来源 quote、数值、类型、方向、单位）拒绝并回退，产出 `edit_report.json` + `revision_diff.json` + `revisions/`。
- **稳健入口**：`run_case.py` 增加 `validate_spec` 前置校验（畸形 spec 报命名错误而非崩溃、非零退出）；新增 `scripts/extract_text.py`（PDF/txt→纯文本）与 `templates/spec_skeleton.json`（可填充的空骨架）；`rubric_path` 支持相对 Skill 目录解析。

## v1.20.1

- **不再臆造关系方向**：`auto_repair_spec` 对缺失 `direction` 的关系此前默认填 `forward`（画单向箭头），材料未说明方向时会画出错误因果方向；现改为 `unknown`，渲染成无箭头虚线并保留中性端点，由 LLM 依材料复核后再定方向（回归 `160226=66.67` 低于 `159739=68.67` 的疑似主因之一）。
- **四要素完整性恢复硬校验**：图形摘要的 question/method/result/conclusion 四要素缺失由 `warn` 恢复为 `fail`（诚实标 `partial`），不再静默通过。

## v1.20.0

- `run_case.py` auto-repairs recoverable mechanical gaps before rendering
  (missing relation `direction`, unknown/miscased `type`, uninherited `source`,
  placeholder labels) and records each fix in `result.json` `auto_repairs`;
  only genuine defects still yield `partial`.
- Structural-element and entity/relation-presence checks are warnings, not hard
  failures, so a mechanism-only or chart-only abstract is not mis-scored as
  incomplete. Panel letters `a)`–`d)` are added to multi-panel headers
  automatically (suppress with `"panel_labels": false`).
