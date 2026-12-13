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
   map links each drawn element back to the material.
2. **Determinism** — the same spec renders byte-identical PNG, SVG and PDF; the
   layout has a fixed hash salt and Agg backend.
3. **Editability** — the SVG keeps text as `<text>`; edit the saved spec and
   re-run, never hand-edit the PNG. The `changes` field records the edit.
4. **Real self-check** — 28–31 machine checks read the rendered SVG/PDF/PNG back
   (non-blank, font-embedded, labels present, arrows match types, data numbers
   trace to source, scale bars rendered, no placeholders, no dangling edges,
   no canvas overflow).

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

## v1.20.0

- `run_case.py` auto-repairs recoverable mechanical gaps before rendering
  (missing relation `direction`, unknown/miscased `type`, uninherited `source`,
  placeholder labels) and records each fix in `result.json` `auto_repairs`;
  only genuine defects still yield `partial`.
- Structural-element and entity/relation-presence checks are warnings, not hard
  failures, so a mechanism-only or chart-only abstract is not mis-scored as
  incomplete. Panel letters `a)`–`d)` are added to multi-panel headers
  automatically (suppress with `"panel_labels": false`).
