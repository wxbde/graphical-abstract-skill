# Case bank

Minimal, self-contained example specs covering the six rubric aspects. Each is a
real, re-runnable input — not a prepared answer. Run any of them with:

```bash
python scripts/run_case.py --spec examples/case_bank/<file>.json --out /tmp/out --name figure1 --case-id CASE
```

| aspect | example | what it exercises |
|---|---|---|
| 科学实体 (scientific entities) | `examples/golden/jakstat_abstract.json` | 7 typed entities (molecule/protein/gene/phenotype), each with a source quote |
| 空间关系 (spatial relations) | `examples/case_bank/spatial_cell_abstract.json` | receptor→cytosol→nucleus route with a `scale` bar (`µm`) |
| 数据编码 (data encoding) | `examples/case_bank/chart_error_sig.json` | bar height + error bars + significance bracket |
| 图例标注 (legend annotation) | `examples/golden/jakstat_abstract.json` | auto legend of used relation types + node shapes |
| 可编辑源文件 (editable source) | all | layered SVG with `entity:/relation:/panel:` gids, text as `<text>` |
| 导出格式 (export format) | all | 300 dpi PNG + embedded-font PDF + SVG, checked by `verify_rendered_outputs` |

The four reading-order roles are covered by `jakstat_abstract.json` and
`spatial_cell_abstract.json`; the standalone `chart` form is covered by
`chart_error_sig.json`.
