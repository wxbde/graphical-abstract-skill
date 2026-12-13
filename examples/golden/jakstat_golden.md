# Golden standard: JAK-STAT in ATL (PMC1483830)

Source: Tomita et al., *Retrovirology* 2006 — "Inhibition of constitutively
active Jak-Stat pathway suppresses cell growth of human T-cell leukemia virus
type 1-infected T-cell lines and primary adult T-cell leukemia cells."
<https://pmc.ncbi.nlm.nih.gov/articles/PMC1483830/>

This is the reference answer for the `jakstat_abstract.json` case. It is a real
primary biological source, so it exercises the two things the challenge checks
hardest: biological entities and causal relations with source traceability, and
a quantitative result with source data.

## Four elements

1. **Question** — whether constitutive Jak-Stat activation drives ATL cell
   proliferation/survival and whether inhibiting it kills the cells (from the
   Background).
2. **Method** — the pathway HTLV-1 → Jak1/2/3 → Stat3/5 → target genes →
   proliferation / survival, with AG490 inhibiting Jak (from Results: Western
   blot, EMSA, cell-cycle).
3. **Result** — G1 arrest: MT-2 52%→72%, HUT-102 51%→83%, ED-40515(-) 35%→44%
   (from Results, "AG490 induces cell-cycle arrest").
4. **Conclusion** — Jak-Stat activation is responsible for ATL growth; inhibition
   is a new therapeutic approach; normal PBMCs are spared (from Conclusion).

## Acceptance

- Every entity (7) and relation (6) carries `source.file` + `source.quote` from
  the paper.
- The result panel's three bars trace to the G1 percentages in the text; the
  "before" values are kept in the quote.
- `run_selfcheck` must return all-pass (28–31 checks, panels-dependent), and
  re-rendering must be byte-identical.

## Notes on judgement (not machine-checkable)

- The entity types here are `molecule` (HTLV-1, AG490), `protein` (Jak, Stat),
  `gene` (target genes), `phenotype` (proliferation, survival) — the model must
  choose these from the material's level of description, not by rote.
- The arrow HTLV-1→Jak→Stat→genes→{proliferation, survival} and AG490⊣Jak encode
  causality and must match the text; reversing one is a scientific error that the
  LLM judge (not the self-check) settles.
