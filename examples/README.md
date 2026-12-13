# Examples

- `cases/signaling_abstract.json` — a minimal 4-panel graphical abstract
  (synthetic, marked as an example).
- `cases/ed_meta_abstract.json` — a real published example built end-to-end from
  a PDF (Faria et al. 2026, global prevalence of eating disorders in CYP) with
  `pdftotext`; a non-biological domain (epidemiology / meta-analysis).
- `golden/jakstat_abstract.json` + `golden/jakstat_golden.md` — a real published
  example built from PMC1483830 (Tomita 2006, JAK-STAT in ATL), used as the
  golden standard; every quote is from the paper's abstract/results.

Run one:

```bash
python scripts/run_case.py --spec examples/cases/signaling_abstract.json \
  --out /tmp/out --name figure1 --case-id demo
```

The `source.file` in the examples is a label (e.g. `PMC1483830`); at evaluation
time the agent writes the real `/input/...` path so `source_versions` records the
sha256.
