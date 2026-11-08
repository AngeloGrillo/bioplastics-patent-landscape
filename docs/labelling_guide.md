# Labelling guide · precision sample

How to fill `is_bioplastic` in `validation/sample_to_label.csv`. Everyone labels with the same rules,
so the precision figure measures the query, not the labeller.

## The question

> Is this invention **about a bioplastic**: a plastic that is bio-based, biodegradable, or both (EPO, 2021)?

Read the title and the abstract only. Do not look the patent up elsewhere: the query only sees this text.

## 1 = bioplastic

- **Bio-based or biodegradable polymers** and their compositions, blends and composites: PLA, PHA/PHB,
  PBS, PBAT, PCL, PGA/PLGA, thermoplastic starch, modified cellulose used as a plastic, PEF, bio-PE.
- **Articles whose material is the point**: films, bags, tableware, straws, fibres, foams, 3D-printing
  filament made of one of the above.
- **Processes to make, process or recover them**: polymerisation, compounding, extrusion, PHA extraction
  from biomass, chemical recycling back to lactide.
- **Medical devices made of resorbable polymers**: sutures, screws, stents, membranes, drug-release
  microspheres in PLA/PLGA/PCL/PHA. This is the client's own field: label them 1.

## 0 = not a bioplastic

- **The bioplastic is only one option in a list**: "the polymer may be PE, PP, PET, PLA..." while the
  invention is about something else (a battery, a cigarette filter, a coating machine).
- **Machinery and packaging with no material claim**: cutting devices, sealing equipment, dispensers,
  cartons, even if tagged as bio-packaging.
- **Fossil, non-degradable plastics**: PET, PBT, PE, PVC, polyamides, silicones.
- **Chemicals with mainly non-plastic uses**: lactic acid and lactates for food, fuels, solvents,
  surfactants, lubricants (even "biodegradable" ones).
- **Biology without a polymer product**: enzymes, cells, plants, unless the output is the polymer itself
  (PHA fermentation is 1).

## Borderline cases: decided by the team

Decided on 8 Nov 2026 (D'Ettorre, with Claude's proposals), before the calibration. Labels follow them.

| Case | Example from the sample | Decision |
|---|---|---|
| Monomer whose main use is a bioplastic | lactide, glycolide, FDCA | **1** |
| Natural biomaterials in medicine | chitosan film, crosslinked hyaluronate, oxidised cellulose | **1 if modified or crosslinked** (EPO counts modified natural polymers); cells, ceramics, calcium **0** |
| Natural-polymer hydrogels, aerogels, superabsorbents | flaxseed gum/cellulose hydrogel | **0** unless used as a plastic material |
| Bio-based adhesives and binders | biobased binder for airlaid nonwovens | **0** |
| Degradable metals | magnesium alloy stent | **0**; **1** only if the claimed part is the resorbable polymer |
| Bio-based plasticisers and additives | colour masterbatch for biodegradable plastics | **1** if made for bioplastics, else 0 |
| Machinery made to produce bioplastics | extruder for biodegradable film, line for compostable pods | **1** if dedicated to bioplastics; a composter or a generic machine **0** |
| A bioplastic as the material of a component | PLA cooling tube of a cigarette, PLA capsule, PLA microspheres | **1** if the bioplastic is named as the material of the key part |
| Paper-based packaging with a bio layer | paper with a PLA/starch coating; paperboard box with a generic liner | **1** if the bio layer's material is described; **0** if it is a side detail of the design |

## The sheet

`python src/01b_validate_query.py split` turns `sample_to_label.csv` into
`validation/labelling_sheet.csv`: import it into a shared spreadsheet (e.g. Google Sheets).

| Column | Meaning |
|---|---|
| `labellers` | who labels the row: `all`, one name, or two names (`Mim + Grillo`) |
| `label_<surname>` | your column: `1` or `0` on every row that names you or says `all`. Never blank: if unsure, choose and explain in `note` |
| `note` | required when the case is borderline or the text is unclear: one short line, with your name |

Route and segment are **not** in the sheet on purpose: knowing that a family came in by a keyword
would push the label one way. Judge the text only.

## Procedure (5 labellers, 99 families, 31 labels each)

1. **Calibration.** The 9 `all` rows (3 per route) first, each on your own, without talking. Then compare:
   every disagreement is a rule that is not clear yet. Fix it in this guide before going on.
2. **Own block.** 18 rows each.
3. **Cross-check.** 4 rows of a neighbour's block (the rows with two names).
4. **Agreement.** Download the sheet as `validation/labelling_sheet.csv` and run
   `python src/01b_validate_query.py agree`. It reports agreement and Cohen's kappa over all pairs of
   labels, lists the families without a shared label, and writes `validation/sample_labelled.csv`.
5. **Resolve.** Decide the open families together and fill `is_bioplastic` in `sample_labelled.csv`,
   with the reason in `note`. Then `python src/01b_validate_query.py evaluate`.

Report agreement and kappa in the appendix: they show the labels are reproducible. As a rule of thumb,
a kappa above 0.6 is substantial agreement; below 0.4, the rules need rewriting before the numbers count.

## Calibration, 8 Nov 2026

D'Ettorre labelled the 9 `all` rows blind; Claude had labelled the whole sample. Agreement 6 of 9,
**Cohen's kappa 0.00**: D'Ettorre gave 1 to all nine rows, so the agreement is what chance alone gives.
The three disagreements (a glass-wool sound absorber, a composter, a paperboard box with a generic liner)
were discussed and resolved as 0, as the rules above say.

Grillo then labelled the same 9 rows blind, with the decided rules: identical to Claude's labels on all
nine (reported by D'Ettorre). Agreement per pair, from `01b_validate_query.py agree`:

| Pair | Rows | Agreement | Kappa |
|---|---|---|---|
| Grillo - Claude | 9 | 100% | 1.00 |
| D'Ettorre - Claude | 9 | 67% | 0.00 |
| Grillo - D'Ettorre | 9 | 67% | 0.00 |
| All pairs pooled | 27 | 78% | 0.36 |

How to report it: D'Ettorre's round was the calibration, run while the rules were being fixed, and its
three disagreements led to the written rules; Grillo's round, after the rules, agrees fully with the
labels used. Nine rows are few, so kappa 1.00 has a wide margin: state both rounds and the sample size.
