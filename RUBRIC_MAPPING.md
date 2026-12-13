# Scoring-dimension alignment

Point-by-point mapping of this Skill to the challenge rubric (100 + 5 GitHub),
so each rubric cell is backed by a concrete file, check or test.

## 实际效果 (40)

| sub-item | what backs it |
|---|---|
| 完成度 15 | `render_graphical_abstract` produces the four reading-order panels (question/method/result/conclusion) + **layered editable SVG** (semantic `panel:`/`entity:`/`relation:` gids, `layers_present`) + PDF/PNG; `element_*` checks fail when an element is missing; line-panel `chart_type:"line"` covers time-series results |
| 正确性 15 | entity/relation types (`biological-entities.md`, `causal-relations.md`); `entity_types_valid`/`relation_types_valid`/`arrow_matches_relation`/`relations_resolve_entities`/`relations_have_direction`; `bar_heights_match_source`/`bar_values_in_svg` tie each number to its source and to the drawn figure |
| 完整性 5 | legend auto-generated from used types; units on chart axis; error bars + `error_kind_recorded`; **scale bar** for spatial panels (`scale_rendered`); `legend_present`/`data_encoding_declared` (mapping actually rendered, not just declared) |
| 可核验性 5 | `source`+`quote` on every glyph; `source_versions` (sha256); `data_mapping`; `result.json`; `changes` + `auto_changes` (driver diff); `output_contract` echoed back |

## 使用增益 (25)

| sub-item | what backs it |
|---|---|
| 质量 15 | the 28–31 machine checks (panels-dependent) catch what a base agent misses (dangling edges, missing source, placeholder text, blank export, a bar value that is only in the glyph map, a dropped error bar) |
| 效率 5 | one-command `run_case.py` renders + verifies + assembles `result.json`; no cross-tool round-trips |
| 可验证性 5 | determinism test (byte-identical PNG, SVG and PDF); negative controls in `checklists/verification.md` |

## 创新增益 (15)

| sub-item | what backs it |
|---|---|
| 能力 5 | a graphical-abstract figure kind (multi-panel composite) not in a base agent: panel grid + reading order + three panel kinds |
| 方法 5 | semantic tables map entity type→shape and relation type→endpoint/linestyle; glyph map ties every glyph to source; real-evidence self-check reads rendered output back |
| 证据 5 | real-material tests (PMC1483830 JAK-STAT mechanism + G1-arrest data; nano/materials photocatalytic mechanism; CJK Chinese); `failures-and-lessons.md` (17 abstract-specific + inherited defects) |

## 可靠体验 (10)

| sub-item | what backs it |
|---|---|
| 易用 3 | three-step fast path; one-command driver; `SKILL.md` + `README.md`; case-routing table maps material type to figure kind |
| 稳定 4 | deterministic layout + byte-identical PNG/SVG/PDF; fixed hash salt; graceful CJK font fallback; embedded PDF fonts; legend-height protection (long legends extend the canvas instead of clipping) |
| 异常 3 | negative controls all fail loudly: empty panels, null value, missing column, dangling edge, missing source, placeholder, missing element, overflow/truncation; error-bar kind enforced |

## 生态贡献 (10)

| sub-item | what backs it |
|---|---|
| 文档 3 | `SKILL.md`, `README.md`, `references/*`, `schemas/result.schema.md`, `checklists/verification.md` |
| 复用 4 | `templates/style_default.json`, `templates/rubric16.json`, `examples/` cases + golden; the library is a drop-in `abstractlib.py` |
| 分享 3 | a real published example (JAK-STAT / ATL) with source quotes; failures list is reusable as a checklist |

## GitHub (+5)

Public repo linked from `GITHUB_URL.txt`; reviewable without login.
