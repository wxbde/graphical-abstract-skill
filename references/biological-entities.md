# Biological / scientific entity types

An entity is a node in the abstract. Its `type` selects the shape + fill +
stroke, which is the **visual grammar** the reader uses to tell a molecule from
a cell from an outcome. The type must reflect what the material actually says,
not a guess.

| type | shape | fill / stroke | use for |
|---|---|---|---|
| `molecule` | hexagon | pink / purple | small molecule, drug, virus particle |
| `ligand` | circle | yellow / amber | an extracellular signal, agonist |
| `receptor` | circle | red | a surface receptor |
| `protein` | rounded_rect | blue | kinase, TF, enzyme, channel |
| `gene` | rounded_rect | green | a gene / mRNA / gene list |
| `cell` | ellipse | green | a cell type |
| `tissue` | rounded_rect | yellow | a tissue / organ |
| `organelle` | circle | orange | mitochondria, nucleus, vesicle |
| `sample` | ellipse | red | biopsy, specimen, cohort |
| `device` | rect | green | sensor, implant, instrument |
| `material` | ellipse | red | reagent, nanoparticle, substrate |
| `phenotype` | diamond | orange | a functional outcome (proliferation, survival, arrest) |
| `process` | hexagon | purple | infection, differentiation, uptake |

Also available (apparatus / roadmap reuse): `equipment`, `instrument`,
`component`, `waste`, `energy`, `stage`, `milestone`, `method`, `target`,
`input`, `output`, `decision`, `step`.

## Label rules

- **Short and specific**: "Jak1/2/3" not "the Janus kinase family proteins that
  are constitutively phosphorylated in HTLV-1-infected cells".
- **A long enumeration goes in the quote**: label the node "target genes" and put
  "cyclin D2, Cdk4, Pim-1, c-Myc, survivin, XIAP, c-IAP2, Bcl-2" in
  `source.quote`.
- **One entity = one concept**: do not merge "phosphorylation + translocation +
  transcription" into one node; make them three nodes with `activation` edges.
- **Scale matters**: do not draw a molecule and a tissue as same-size nodes of
  the same type; pick the type that matches the material's level of description.

## Source contract

Every entity must carry `source.file` + `source.quote` (or `inferred: true` with
a reason). The self-check fails `entities_have_source` otherwise. The quote is
the sentence in the material that names or implies the entity; it is recorded in
the glyph map so a reviewer can re-open the source and confirm.
