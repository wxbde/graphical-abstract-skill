# Extraction walkthrough (text → graphical-abstract spec)

This walks a short research passage into a spec, sentence by sentence. It shows
how every extracted element gets a `source.quote`, and how the four reading-order
elements are chosen.

## Source passage (illustrative)

> "Because HTLV-1 infection drives constitutive Jak-Stat signaling, we asked
> whether the Jak inhibitor AG490 could suppress ATL cell growth. ATL cells were
> treated with AG490 and analyzed by western blot for phosphorylated Stat3. AG490
> reduced phospho-Stat3 and increased the G1 fraction from 51% to 83% in HUT-102
> cells. We conclude that Jak-Stat activation sustains ATL proliferation and that
> its inhibition is a candidate therapy."

## Step 1 — the four elements

| element | panel kind | extracted content | quote |
|---|---|---|---|
| question | text | "Does the Jak inhibitor AG490 suppress ATL cell growth?" | "we asked whether the Jak inhibitor AG490 could suppress ATL cell growth" |
| method | diagram | HTLV-1 → Jak → Stat3 → proliferation; AG490 ⊣ Jak | "HTLV-1 infection drives constitutive Jak-Stat signaling"; "treated with AG490" |
| result | chart | G1 fraction HUT-102: 51% → 83% | "increased the G1 fraction from 51% to 83% in HUT-102 cells" |
| conclusion | text | "Jak-Stat sustains ATL proliferation; its inhibition is a candidate therapy" | "Jak-Stat activation sustains ATL proliferation and that its inhibition is a candidate therapy" |

## Step 2 — entities (method panel)

Each entity is a node; pick the type from `biological-entities.md`:

- HTLV-1 → `molecule` (virus). Quote: "HTLV-1 infection".
- Jak → `protein`. Quote: "constitutive Jak-Stat signaling".
- Stat3 → `protein`. Quote: "phosphorylated Stat3".
- proliferation → `phenotype`. Quote: "sustains ATL proliferation".
- AG490 → `molecule` (inhibitor). Quote: "the Jak inhibitor AG490".

## Step 3 — relations (method panel)

- HTLV-1 → Jak: `activation` (the virus drives signaling). Quote: "drives
  constitutive Jak-Stat signaling".
- Jak → Stat3: `activation` (phosphorylation). Quote: "phosphorylated Stat3".
- Stat3 → proliferation: `activation`. Quote: "Jak-Stat activation sustains ATL
  proliferation".
- AG490 → Jak: `inhibition` (T-bar). Quote: "the Jak inhibitor AG490".

Every edge gets `direction: forward` (the arrow follows the sentence) and the
exact `source.quote`.

## Step 4 — result (chart panel)

The single quantitative claim is the G1 fraction. Chart the treated value (83)
with the before value (51) kept in the quote so it is not lost:

```json
{"data": {"rows": [["line", "G1"], ["HUT-102", 83]]},
 "x": {"column": "line", "label": "Cell line"},
 "y": {"column": "G1", "label": "G1 fraction with AG490", "unit": "%"},
 "source": {"file": "materials.txt", "quote": "increased the G1 fraction from 51% to 83% in HUT-102 cells"}}
```

## Step 5 — what NOT to do

- Do not invent a number the passage lacks (e.g. a viability value) to "fill" the
  result panel; if there is no number, use a text panel or mark the result
  `partial`.
- Do not merge "Jak phosphorylates Stat3" and "Stat3 enters the nucleus" into one
  node; the passage does not say the latter, so do not draw it.
- Do not reverse AG490 ⊣ Jak to Jak → AG490 to make the layout neater; direction
  is science.
