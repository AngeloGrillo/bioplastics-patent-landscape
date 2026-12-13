# Sector query · Bioplastics

Draft for the technical appendix. The query itself lives in [`config/sector.yaml`](../config/sector.yaml);
this file explains why each piece is there.

## 1. Definition

**Bioplastics are plastics that are bio-based, biodegradable, or both.** This is the definition of the
EPO study on plastics (EPO, 2021), which splits the field into: modified cellulose, modified starch and
other natural polymers; polymers from bio-sourced monomers (e.g. bio-PE, bio-PET); natural polymers
produced industrially (e.g. PHA); fossil-based biodegradable polymers (e.g. PCL, PBAT).

Using the same definition makes our numbers comparable with the EPO study and with patent studies on
biodegradable polymers that track PLA, PHA, PCL, PBS and PBAT (Elvers et al., 2016).

## 2. Method: core classes, broad classes and keywords

As in EPO (2021, Annex 2), CPC classes are split into two kinds:

| Route | Rule | Why |
|---|---|---|
| **core** | every family with the code is in | the code is specific to bioplastics |
| **broad** | in only if the title or abstract also contains a "bio" context keyword | the code also covers non-bio uses |
| **keyword** | in if a standalone keyword matches the title or abstract | catches what the classes miss |

Since query v4, a keyword also names a segment (`keyword_segments` in `sector.yaml`): "lactide" puts a
family in `pla_polyhydroxy_acids`, "polydioxanone" in `medical_resorbable`. Keywords that name no
material ("bioplastic", "biodegradable polyester") go to `unspecified`. Before v4 every keyword family
was `unassigned`, 41% of the sector, so the segments of Step 2 could not be compared.

Codes are matched as prefixes after removing blanks (PATSTAT writes `C08L  67/04`).
Keywords are matched case-insensitively with `LIKE '%term%'`, so short acronyms are excluded:
`%pla%` would match "plate" and "plastic" (tested in `tests/test_extract.py`).

## 3. Segments and codes

All codes checked against the official CPC scheme (cooperativepatentclassification.org, 26 Oct 2026).

| Segment | Route | Codes | Note |
|---|---|---|---|
| PLA and polyhydroxy acids | core | C08L67/04, C08G63/06, C08G63/08, C08G63/823, C08J2367/04, C08J2467/04, B29K2067/046, D01F6/625 | includes PCL and PGA (fossil-based biodegradable) |
| PHA by fermentation | core | C12P7/625 | |
| Biodegradable (general tags) | core | C08L101/16, C08L2201/06, C08G2230/00, C08J2300/16, C08J2400/16, C08K2201/018, B29K2995/006 | indexing codes across chemistry and processing |
| Bio-packaging | core | Y02W90/10, B65D65/466 | B65D65/46 was dropped: it also covers edible and water-soluble packaging (e.g. detergent pods) |
| Medical resorbable | core | A61L17/105, A61L17/12, A61L27/58, A61L31/148, A61L15/62 | the client's own field (sutures, implants) |
| Natural polymers | broad | C08L1/, C08L3/, C08L5/, C08L89/, C08L97/02, C08L99/ | cellulose and starch are also used for pharma excipients, paper, adhesives, optical films |
| Bio-sourced monomers | broad | Y02P20/145, C12P7/56, C08L67/02, C08G63/16 | C08L67/02 and C08G63/16 also cover ordinary PET |

## 4. Validation

`src/01b_validate_query.py`, run on TIP after `01_extract.py`.

1. **Precision.** 100 families drawn at random (seed 31), the same number per route, so the risky routes
   (broad, keyword) are measured, not only the large core route. Each family is labelled 1/0 by hand on
   its title and abstract. Precision is reported per route with a 95% Wilson interval; the overall value
   weights each route by its size in the sector.
2. **Recall.** Pure players (NatureWorks, Novamont, Danimer, Avantium, Futerro, Total Corbion, …) patent
   almost only bioplastics, so the share of their families caught by the query estimates recall.
   The missed families are saved for inspection: each one is either a code or keyword to add, or
   a non-bioplastic patent to ignore.
3. **Iterate.** A route with low precision gets stricter keywords or loses codes; a pattern of misses
   gets new codes or keywords. Report the before/after numbers in the appendix.

### Checks run so far

**TEST, 27 Oct 2026.** 87 families of 256,870 in the TEST sample: 80 core, 13 keyword, 0 broad
(6 families come in by both core and keyword).

The empty broad route was checked by hand. 52 families carry a broad code, 46 of them with an English
abstract, so neither missing data nor language explains it. The context keywords, matched again in
pandas, hit none of them, so the SQL is not at fault either. The titles show why: most are biomass
gasification, biofuels, renewable energy and composting toilets (Y02P20/145 alone gives 24 of the 52),
and the rest are cellulose ethers, PET films and wood composites. Widening the context list was tested and
rejected: `biomass` (7 hits), `renewable` (4), `compost` (3) and `environment` (5) match exactly that noise.

Open points for PROD: Y02P20/145 is the noisiest broad code (it has no polymer anchor), so check its
precision in the labelled sample and, if low, require a C08 co-class; a few real candidates
(starch-bound containers, lignocellulosic composites) are rejected because their abstracts use none of
the context words, which the recall check should size.

**PROD, 27 Oct 2026, first run (all years).** 116,923 families: 90,255 core, 4,922 broad, 38,151 keyword
(about 16,400 families come in by more than one route). Run time 4m54s.

Recall on known players, first pass: 32.3% of 908 families. The figure is misleading for two reasons.
1. *Name matching.* `PURAC%` and `BIO-ON%` also matched PURACATH MEDICAL, PURACAP PHARMACEUTICAL, PURAC
   ENVIRONMENTAL SYSTEMS, a person "PURAC, ADMIR" and BIO-ONE SCIENTIFIC INSTRUMENT: 65 families of noise,
   all missed. Patterns tightened in `sector.yaml`.
2. *Who is a pure player.* Recall is high where the company only makes bioplastics: Danimer 91%,
   Metabolix 79%, NatureWorks 75%, Futerro 74%, Biome 69%. It is low for Novamont (47%), Purac Biochem
   (15%) and Avantium (2%), whose portfolios also hold bio-based chemicals, lactic acid and catalysis.
   Without the noise, Purac and Avantium, recall is 66% (243 of 368).

**Reading the 615 missed families** (titles and abstracts, `validation/known_players_missed.csv`):
- *Out of scope, most of them.* Purac: food preservatives, lactates, lactic acid fermentation.
  Avantium: high-throughput lab equipment, catalysts, CO2 electrochemistry, glycols from sugars.
  Novamont: about 60 of 81 are bio-based chemicals, herbicides, cosmetics, crops. NatureWorks: lactic
  acid yeasts. Metabolix: transgenic plants. Purac and Avantium are dropped from the recall benchmark.
- *Real gaps.* Lactide written apart from "polylact" (14 misses: lactide production, poly-L-lactide with
  a hyphen), FDCA/PEF as "furandicarboxylate" (9), PBAT as "aliphatic-aromatic polyester" (4),
  "biodegradable polyester" and similar (15), glycolide (2). Each is now a candidate keyword, measured
  by `01b_validate_query.py terms` before it enters the query.
- *Language.* A few misses only have a Spanish, Italian or Portuguese title and no English abstract.
  English keywords cannot catch them: a stated limit, not fixed.

**First look at the precision sample** (titles only, before labelling): the core segment
`bio_packaging` gives 17 of the 33 core families, and many are packaging machinery, cartons and bamboo
cutting devices tagged Y02W90/10. `01b_validate_query.py codes` measures, for every core code, the share
of families whose text has a sector or context keyword; a code with a low share should move to broad.
Labelling waits for these two checks: changing the query changes the sample.

**Code support, PROD, 27 Oct 2026** (`validation/code_support.csv`). Share of each core code's families
whose title or abstract has a sector or context word: from 14% (Y02W90/10) to 71% (C08K2201/018).
The share is a lower bound, not a precision: medical texts say "absorbable" or "resorbable" and PLA
texts say "lactide", words the lists did not hold. So a code moves to broad only when a low share
meets a definition that is not specific to bioplastics, or evidence of misuse:
- **Y02W90/10 moves to broad.** 48,336 families, more than half of the core route, only 14% backed by
  the text, and the sample shows cartons, sealing equipment and bamboo cutting devices.
- **B29K2995/006 stays core for now** (16%): its definition is explicitly bio-degradable,
  bioabsorbable or bioresorbable. Check its families in the labelled sample.
- The medical codes (30-42%) stay core: their definitions require resorbable materials.

**Candidate keywords, PROD, 27 Oct 2026** (`validation/candidate_terms.csv`, 8 random new families per
term: a screen, not a precision estimate).

| Term | New families | Verdict |
|---|---|---|
| lactide | 1,969 | added: lactide synthesis, ROP catalysts, PLGA microspheres |
| glycolide | 1,045 | added: PLGA drug release, glycolide production, sutures |
| furandicarboxyl | 1,146 | added: FDCA synthesis, FDCA copolyesters (monomer rule, see the labelling guide) |
| aliphatic-aromatic polyester / copolyester | 77 / 93 | added: PBAT-type copolyesters |
| biodegradable thermoplastic | 194 | added: films, nonwovens, composites |
| furan-2,5-dicarboxyl | 97 | rejected: MOFs, diamides, antibacterials |
| biodegradable poly | 4,645 | rejected: about half tracers, powders, nanomedicine |
| biodegradable film | 701 | rejected: rolling and sealing machines, paperboard |
| biodegradable resin | 1,574 | open: the usual Japanese term for bioplastics, but about half noise |

**Query v2, PROD, 27 Oct 2026** (Y02W90/10 in broad, six keywords added). 80,176 families, down from
116,923: 45,391 core (was 90,255), 9,341 broad (was 4,922), 43,277 keyword (was 38,151). Run time 4m57s.
Recall on the pure players rises from 66% to 69.9% (258 of 369): Futerro 74% → 90%, Novamont 47% → 53%,
NatureWorks 75% → 76%, Metabolix and Danimer unchanged. So moving Y02W90/10 cost no recall. Most of
the 111 remaining misses were read as out of scope in the first pass (Novamont chemicals and crops,
NatureWorks yeasts, Metabolix plants); labelling them 1/0 gives recall on in-scope families only.
The precision sample is drawn again from v2 and is the one to label.

**Precision, query v2, labelled by Claude (8 Nov 2026).** The team asked Claude to label the 99 families
of `validation/labelling_sheet.csv` (column `label_claude`), with the rules and the proposed defaults of
`docs/labelling_guide.md`; 29 borderline cases carry a note. Two limits to state in the appendix: the
labels are not by hand, as the kickoff suggests, and they are not blind, because the same assistant
wrote the query and had seen these titles by route. A check by the team on part of the sample (Cohen's
kappa between team and Claude, `01b_validate_query.py agree`) would answer both.

| Route | Bioplastic | Precision | 95% CI |
|---|---|---|---|
| core | 15 / 33 | 45% | 30-62% |
| broad | 21 / 33 | 64% | 47-78% |
| keyword | 28 / 33 | 85% | 69-93% |

The weighted overall figure needs the route sizes on TIP (`evaluate`). Core is the weak route, against
expectations, and the zeros have two sources:
- `biodegradable_general`, only 5 of 14 are bioplastics: indexing tags (C08L2201/06, B29K2995/006...) sit on LLDPE, tyre
  rubber, pipe linings and generic foams. B29K2995/006 had already shown 16% text support (`codes`).
- `medical_resorbable`, only 3 of 8: "resorbable material" codes also cover stem-cell sheets, hyaluronate
  and calcium granules. They are zeros only because the guide's default calls natural biomaterials
  "not plastics": a team decision that moves this figure.

Broad zeros are paper-based packaging, a beverage capsule, popcorn loose fill and a composter.

**Overall, weighted by route size (`evaluate` on TIP): 61.3%** of the 80,176 families are bioplastics
(core 45,391, keyword only 29,980, broad 4,805 families). Core weighs most and is the weakest route.

Core codes in the sample (every sampled family carrying the code, whatever its route):

| Code | Bioplastic / sampled | Text support (`codes`) | Reading |
|---|---|---|---|
| B29K2995/006 | 0 / 4 | 16% | indexing tag given loosely: move to broad |
| C08L2201/06 | 4 / 8 | 62% | indexing tag, half noise: move to broad |
| A61L27/58 | 0 / 4 | 30% | zeros are cells, hyaluronate, calcium: depends on the natural-biomaterials rule |
| A61L15/62, B29K2067/046, B65D65/466 | 0 / 1 each | 34%, 43%, 48% | one family each: no conclusion |
| A61L31/148 | 3 / 3 | 40% | keep |
| C08G63/08, C08G63/823, C08G2230/00 | 2 / 2 each | 46%, 33%, 57% | keep |
| C08L67/04, C08J2467/04 | 3 / 5, 2 / 3 | 66%, 66% | keep |

Counts per code are small: they confirm what text support had already shown for B29K2995/006, and
are a hint, not a proof, elsewhere. The natural-biomaterials rule matters beyond A61L27/58: the EPO
definition counts modified natural polymers (cellulose, starch, hyaluronate) as bioplastics, so the
guide's default (0 for natural biomaterials in medicine) is stricter than EPO; Ethicon's own oxidised
regenerated cellulose would fall under it. Decide it before a v3.

**Query v3, PROD, 8 Nov 2026** (C08L2201/06 and B29K2995/006 moved from core to broad). 78,219 families:
38,596 core, 7,375 broad, 32,248 keyword only (by most reliable route). Sector and tables: 5m29s.

| | v2 | v3 |
|---|---|---|
| Families in the sector | 80,176 | 78,219 |
| Precision, core | 45% (15/33) | 57% (13/23) |
| Precision, broad | 64% (21/33) | 61% (22/36) |
| Precision, keyword | 85% (28/33) | 85% (28/33) |
| **Precision, overall (weighted)** | **61.3%** | **68.6%** |
| Recall on pure players | 69.9% (258/369) | 69.4% (259/373) |

The labels were not redone: 7 labelled families left the sector, 6 of them non-bioplastics (LLDPE, tyre
rubber, pipe lining...) and 1 bioplastic; 3 moved from core to broad. Core precision rests on 23
families, so its interval is wide (37-74%). Recall holds.

The PATSTAT edition on TIP seems to have changed between 27 October and 8 November: the keyword route
grew from 43,277 to 45,634 families with the same keywords, and the pure players from 369 to 373
families with the same names. So v2-v3 differences in family counts mix the query change with new
data; the precision and the labelled families that left are not affected. Record the run date of the
final numbers in the appendix.

**Rules and calibration, 8 Nov 2026.** The team decided the borderline cases (`docs/labelling_guide.md`).
Under the rule "modified natural biomaterials count", two of Claude's labels changed from 0 to 1
(a chitosan membrane, crosslinked hyaluronate microspheres); the other decisions matched Claude's
labels. D'Ettorre's blind labels on the 9 calibration rows: agreement 67%, kappa 0.00 (all nine given
1); the three disagreements were resolved as 0. Labels now: 66 bioplastics of 99 (core 17/33 in v2
routes).

**Precision of v3 with the team's rules (`evaluate` on TIP, 8 Nov 2026): 72.9%** overall, weighted by
route size: core 65% (15/23, 95% CI 45-81%), broad 61% (22/36), keyword 85% (28/33). This is the figure
for the appendix, with recall 69.4% on the pure players. The SQL of the v3 run is in `queries/`. Grillo's blind
labels on the 9 calibration rows match the labels used on all nine (kappa 1.00; details and the
calibration round in `docs/labelling_guide.md`).

**Query v4, PROD, 11 Nov 2026** (Karayaz). Three changes, each checked on TIP before the next.

*1. Measurement, sector unchanged.* Keyword families get a segment (section 2). The overall precision
gets a 95% interval (normal approximation for a stratified mean): v3 is **72.9% (62.0-83.9%)**. Weighted
by the families the analysis uses (patents of invention, 2000-2025) instead of all those extracted, v3
gives 71.6% (59.6-83.7%): the population mismatch does not move the figure. Recall is shown per
player, with the overall figure if each player left the benchmark: Novamont holds 157 of the 373
families and 76 of the 114 misses, and without it recall is **82.4%**, not 69.4%. As with Purac and
Avantium, most of its misses are chemicals, herbicides and crops. Also fixed: the text shown to
labellers (title and abstract are now chosen apart, English first, so a family with an English abstract
no longer shows a blank or Korean one), a sample seed that did not repeat the sample when the database
returned rows in another order, and a duplicate `client` key in `sector.yaml`.

*2. Benchmark in the client's field.* The pure players were all packaging and commodity firms. Three
makers of resorbable medical polymers, and NatureWorks' former name, were checked with
`01b_validate_query.py names` and added:

| Player | Families | Caught by v3 | Caught by v4 |
|---|---|---|---|
| Tepha (P4HB implants) | 75 | 67% | 80% |
| Bezwada Biomedical | 27 | 52% | 70% |
| Poly-Med | 112 | 45% | 53% |
| Cargill Dow | 5 | 60% | 60% |

`TEPHA%` also caught a person (Tephanie Littell), so Tepha is matched by its own names. `POLY-MED%`
also catches an Italian firm of the same name (rehabilitation machines, seats), which a name pattern
cannot separate: Poly-Med's figure is a lower bound. With these players, v3 recall falls to 63.3% of 589
families. Reading the 100 medical misses showed why: medical texts say "absorbable", not
"bioabsorbable", and Tepha writes its polymer "poly-4-hydroxybutyrate", which "polyhydroxybutyrat"
misses because of the hyphen. Other misses are not bioplastics (bone cement, polypropylene meshes,
sterilisation packs) or have no abstract.

*3. Keywords.* Candidates were screened with `terms` (new families, 8 random titles each), as in v2:

| Term | New families | Verdict |
|---|---|---|
| poly-l-lactic / poly (lactic / poly(l-lactic | 244 / 349 / 35 | added: PLA spelled apart, mostly PLLA and PLGA |
| biodegradable polyester / copolyester | 725 / 79 | added: resin compositions, PBAT-type copolyesters |
| resorbable polymer / absorbable polymer / polydioxanone | 156 / 626 / 76 | added: meshes, stents, sutures |
| poly-4-hydroxybutyrat | 14 | added: all P4HB implants |
| polycaprolactone | 4,832 | rejected: mostly PCL polyols in polyurethanes, and lists |
| polyglycolic | 656 | rejected: gels, pipes, emulsions |
| hydroxybutyrat | 1,417 | rejected: chemistry and drugs |
| biobased plastic | 10 | rejected: all "biobased plasticizer" |
| absorbable polyester | 33 | rejected: water-absorbable fibres |
| biodegradable resin | 1,581 | still open: about half noise |

Known noise: "absorbable polymer" also matches "water(-)absorbable polymer" (superabsorbents), at most
162 of its 626 new families, about 0.2% of the sector. The same kind of risk sits in the v1 keywords
"bio-based plastic", "biodegradable plastic" and "bioplastic", which also match "...plasticizer".
`01b_validate_query.py plasticizers` (11 Nov 2026, on the 34,065 keyword-only families with an English
abstract, of 34,516) finds 171 families that are in the sector only through a plasticizer (128 by
"bio-based plastic"), 0.2% of the sector; `validation/plasticizer_only.csv`. About half of the 20 titles
read are real biodegradable films, sheets and foams that contain a plasticizer, the rest PVC
plasticizers. Excluding "plasticiz" would drop both, for about 0.1% of the sector: the query is left as
it is.

| | v3 | v4 |
|---|---|---|
| Families in the sector | 78,219 | 80,487 (+2,268, all by keyword; core and broad unchanged) |
| Of which `unassigned` / `unspecified` | 32,248 (41%) | 3,734 (4.6%) |
| Recall, original 8 players | 69.4% | 69.7% |
| Recall, original 8 without Novamont | 82.4% | 82.6% |
| Recall, 3 medical players | 53% (114/214) | 64% (138/214) |
| Recall, all 589 families | 63.3% | 67.7% |
| Precision, sector (labels of v2/v3) | 72.9% (62.0-83.9%) | 73.3% (62.5-84.1%) |
| Precision, families analysed | 71.6% (59.6-83.7%) | 71.9% (59.9-83.8%) |
| Johnson & Johnson families | 224 | 280 |

The precision of v4 rests on the same labels: the 2,268 new families are not labelled, and the 8-title
screens are the evidence for them. Precision per route on the families analysed (v4): core 64%
(14/22), broad 75% (18/24), keyword 81% (22/27).

Segments in v4 (one per family, most reliable route first): PLA and polyhydroxy acids 42,795 (17,809
core, 24,986 keyword), medical resorbable 13,070, bio-packaging 7,140, biodegradable general 5,306,
bio-sourced monomers 4,127, unspecified 3,734, PHA 3,243, natural polymers 1,072. More than half of PLA
comes from keywords: state it when Step 2 shows PLA as the largest segment.

**Spot check of v4, by hand, 11 Nov 2026** (`01b_validate_query.py spot`, `validation/spot_check_labelled.csv`).
40 families the analysis uses, with an English abstract, drawn at random (seed 31) in two groups and
shown mixed, without the group: 20 carrying A61L27/58 (the weakest core code, text support 30%) and 20
keyword-only families let in only by the v4 keywords. Karayaz labelled them with the rules of
`docs/labelling_guide.md`. The decisions were fixed before labelling: new keywords kept if at least 14 of
20 are bioplastics, dropped if 9 or fewer; A61L27/58 kept in core if at least 12 of 20, else moved to broad.

| Group | Bioplastics, first answer | Bioplastics, final label | Decision |
|---|---|---|---|
| New v4 keywords | 19 / 20 | 19 / 20 | kept |
| A61L27/58 | 9 / 20 | 8 / 20 | moved to broad |

How it was done, to state in the appendix: the labelling was talked through with Claude, which explained
terms and gave its view after each answer. On 7 of the 40 families the labeller changed his answer after
hearing that view, so the final labels equal Claude's view on all 40; the first answers agree with it on 33.
Both decisions are the same with either set. The A61L27/58 zeros are cells, ceramics, metals, natural gels
and devices whose material is not stated. The labels belong to these families, not to a query version.

**Query v5, PROD, 11 Nov 2026** (A61L27/58 moved to broad). Its families enter only with a context word,
and the medical segment's broad codes also accept "resorbab" and "absorbab" (`broad_context`), which
medical texts use; they are not added to the shared list, where "absorbable" would let superabsorbent
cellulose into C08L1/. On the 20 spot-check families of the code, 7 would stay, 6 of them bioplastics, and
2 of its 8 bioplastics would leave (an in-sample figure: the same families informed the decision).

| | v4 | v5 |
|---|---|---|
| Families in the sector | 80,487 | 76,127 (-4,360, all from A61L27/58) |
| Precision, sector | 73.3% (62.5-84.1%) | 77.3% (67.0-87.5%) |
| Precision, families analysed | 71.9% (59.9-83.8%) | 76.6% (65.2-88.1%) |
| Precision, core | 65% (15/23) | 74% (14/19) |
| Recall, all 589 families | 67.7% | 67.2% |
| Recall, 3 medical players | 64% (138/214) | 63% (135/214) |
| Johnson & Johnson families | 280 | 259 |

The precision gain is partly mechanical: 4 more labelled families of the v2/v3 sample left with the code,
1 of them a bioplastic (11 labelled families are now outside the sector, 2 of them bioplastics). The decision
itself rests on the spot check and on text support, not on these labels.

Segments in v5 (one per family, most reliable route first): PLA and polyhydroxy acids 43,331 (18,037 core,
25,294 keyword), medical resorbable 8,131, bio-packaging 7,143, biodegradable general 5,326, bio-sourced
monomers 4,131, unspecified 3,734, PHA 3,259, natural polymers 1,072. Routes: core 32,110, broad 9,170,
keyword only 34,847.

**Labelling rule to settle.** Crosslinked natural gels are read two ways: the rule for modified natural
biomaterials in medicine says 1, the rule for natural-polymer hydrogels says 0 (the v2 labels gave 1 to
crosslinked hyaluronate microspheres; the spot check gave 0 to a crosslinked collagen and a polynucleotide
gel). Decide which rule wins, and write it in `docs/labelling_guide.md`.

**IPC route, query v6, PROD, 15 Nov 2026** (Karayaz; the IPC point raised by Angelo). PATSTAT gives
CPC codes mostly to filings the EPO or the USPTO classified; national filings, above all Chinese ones
before about 2016 and many Japanese ones, carry only IPC. `01b_validate_query.py ipc` measured it first,
without changing the query (`validation/ipc_by_code.csv`).

- Per code, in 2000-2025 patents of invention, IPC finds 3 to 6 times the families CPC finds for the general
  C08L codes (C08L101/16: 7,605 vs 1,320). Most of these families do have CPC codes, only other ones, so
  the CPC rules already decide them: of 140,134 families our codes catch in IPC, 36,390 have no CPC code.
  CPC-only codes (Y02W, B29K, the 2000 series, C08G63/823, A61L31/148) have no IPC twin.
- Of those 36,390, 5,675 are already in the sector by keyword. With the core codes alone, 5,976 more
  would enter; with a sector or context word required for every code (as for broad), 2,567, mostly JP
  (1,201) and CN (1,121). Random titles: about 16 of 25 bioplastics with the word, about 8 of 20 among
  the core-code families without one. The query uses the stricter rule.
- Recall does not move (67.2% before and after): the benchmark players file at the EPO and their
  families carry CPC codes, so the benchmark cannot see this gap.

The route (`ipc_route: true`) adds a family by the sector's codes in IPC and a word in its title or
abstract, and drops it if any of its applications has a CPC code, so the CPC rules alone decide those.
A family also caught by another route keeps that route.

| | v5 | v6 |
|---|---|---|
| Families in the sector | 76,127 | 80,168 (+4,041 by ipc, 5.0%) |
| Families analysed (2000-2025, invention patents) | 63,462 | 66,154 (+2,692) |
| Applicants after harmonisation | 41,832 | 42,570 |
| Precision, sector | 77.3% (67.0-87.5%), ipc route not labelled | 77.6% (67.8-87.3%) with the ipc route; analysed families 76.9% (65.9-87.9%) |
| Recall, all 589 families | 67.2% | 67.2% |
| Applicant share CN / JP / US | 28.5 / 18.8 / 16.4% | 28.5 / 20.1 / 15.7% |

Only one name enters the top 30 applicants (Tsinghua University, 148 families); the largest applicants
of the ipc route are incumbents already in the sector (Mitsubishi Chemical 82, Toray 66, Chinese Academy
of Sciences 52, Unitika 41). The route matters for time more than for size: its families come mostly
before 2016 (75 to 151 a year in 2008-2015, 25 to 70 after) and Chinese ones fall to almost none after 2016.

| Priority year | 2013 | 2014 | 2015 | 2016 | 2017 |
|---|---|---|---|---|---|
| All families (v6) | 1,911 | 2,150 | 2,481 | 3,812 | 3,852 |
| of which ipc route | 130 | 151 | 150 | 25 | 47 |
| CN applicants, all | 296 | 389 | 377 | 661 | 733 |
| of which ipc route | 32 | 46 | 28 | 0 | 9 |

**Open: the 2016 jump.** From 2015 to 2016 the sector grows 54%, CN 75% with the ipc route, the rest of
the world about 50%. The IPC gap explains only a small part of it; find the cause (a route, a code, a
change in PATSTAT) before Step 1 reads it as growth.

**Hand check of the ipc route (15 Nov 2026).** 30 random families that only the ipc route brings in,
among the analysed families with an English abstract (`validation/ipc_spot_check_labelled.csv`,
random_state 31), labelled by Karayaz with the rules of `labelling_guide.md`. 25 of 30 are bioplastics:
precision 83% (Wilson 95% interval 66-93%), above core (74%) and broad (61%) and close to keyword (85%), so the route stays
as it is. The 5 misses carry "biodegradable" but are no plastic: a gamma PGA derivative, an amylose and
fatty acid complex, a water absorbent crosslinked polymer, a surgical method that names no material and
an antibacterial additive for polyurethane catheters. Claude labelled the same families and differs on
one (a PEG derivative with an oligo hydroxy acid end: Karayaz 1, Claude 0); on 15 families Karayaz
heard Claude's view before deciding (`karayaz_before_claude`), so this agreement is not independent.
On the 15 decided first, both said 1 for all. `evaluate` now reads these labels too, as the ipc stratum.

**Still to do before freezing v6:** families of the ipc route have no CPC code, so CPC-based indicators
(CPC mix, originality, CPC recombination) are empty for them: use their IPC codes there, or leave them
out and say so.

**Query v7 (2 Dec 2026; measured on PROD on 9 Dec 2026).** The LLM check of Step 3 (GPT-4.1-mini with
the labelling guide, `docs/step3_present_score.md`) read every family of the scored firms and showed four
codes that let noise in as core:

| Code | Share of bioplastics among the scored firms' families (LLM) | Why | v7 |
|---|---|---|---|
| C08L67/04, C08G63/06 | 72%, 64% | "hydroxycarboxylic acids" includes aromatic ones: liquid crystal polyesters (Sumitomo, Celanese) entered as PLA; 9 and 10 of 10 titles read confirm | core → broad (context word needed) |
| B65D65/466 | 57% | lids, pods and packaging systems with no material | core → broad |
| A61L31/148 | 38% | "resorbable" includes iron, zinc and magnesium implants, which also say "absorbable": a context word would not keep them out | removed |

Real PLA, PCL and polymer-implant texts name the polymer, so the keyword route keeps them.
`01b_validate_query.py evaluate` and `recall` on v7:

| | v6 | v7 |
|---|---|---|
| Families in the sector | 80,168 | 72,415 (-7,753, -9.7%) |
| Families analysed (2000-2025, invention patents) | 66,154 | 59,666 |
| Labelled families of the precision samples that left | | 18: 12 not bioplastics, 6 bioplastics |
| Precision, sector | 77.6% (67.8-87.3%) | **80.0% (71.2-88.9%)** |
| Precision, families analysed | 76.9% (65.9-87.9%) | **80.4% (70.1-90.7%)** |
| Precision by route, families analysed | | core 80% (8/10), broad 75% (18/24), keyword 82% (23/28), ipc 83% (25/30) |
| Recall, 589 families of known players | 67.2% | 64.3% |

- **v7 takes out mostly noise**: of the labelled families that left, two in three were not bioplastics,
  and precision rises by about 3 points; the intervals overlap, as the labelled samples are small (core
  now rests on 10 families).
- **The price is 2.9 points of recall**: the benchmark families of the moved and removed codes that name
  no polymer word. Novamont (49%) and Poly-Med (44%) are the players least caught.
- **On the firms that matter for Steps 3-6 the check is finer**: the LLM labels every family of the
  scored firms, and the filter of Step 3 leaves out those it calls not bioplastics (150 of 1,135, 87%
  precision on those firms), robust to rewording the prompt (kappa 0.88-0.90) and in agreement with a
  blind human labeller (kappa 0.71).
- Step 1 counts 59,440 families after cleaning (degradable metals dropped, `exclude_metals`).

## 5. Decisions for the team

- **Pharma excipients.** Cellulose derivatives in tablet coatings sit in C08L1/ and in A61K. They are
  "bio-based polymers" but not what a bank client means by bioplastics. The broad route keeps them out
  unless an abstract says "biodegradable"; check in the labelled sample whether that is enough.
- **J&J is an incumbent, not an outsider.** In EPO (2021), Johnson & Johnson is the second applicant in
  healthcare bioplastics (2010-2019), after Medtronic. Exclude J&J and its subsidiaries (Ethicon,
  DePuy Synthes, Janssen) from the target list, but keep them on the quadrant as a benchmark.

## References

The sector studies used for the query. All works cited in the repo: [`references.md`](references.md).

- Borge, L., Wustmans, M., & Bröring, S. (2024). Assessing interdisciplinary research within an emerging
  technology network: A novel approach based on patents in the field of bioplastics. *IEEE Transactions on
  Engineering Management*, 71, 1452-1469. https://doi.org/10.1109/TEM.2022.3146199
- Elvers, D., Song, C. H., Steinbüchel, A., & Leker, J. (2016). Technology trends in biodegradable polymers:
  Evidence from patent analysis. *Polymer Reviews*, 56(4), 584-606. https://doi.org/10.1080/15583724.2015.1125918
- European Patent Office (2021). *Patents for tomorrow's plastics: Global innovation trends in recycling,
  circular design and alternative sources.* https://link.epo.org/web/patents_for_tomorrows_plastics_study_en.pdf
- Lee, C.-J., Ma, H. R., & Kim, Y.-T. (2024). Patent status of biodegradable polymers and identification of new
  application areas by IPC network analysis. *World Patent Information*, 78, 102298.
  https://doi.org/10.1016/j.wpi.2024.102298
- Sarkar, M., & Bandyopadhyay, T. K. (2025). Patenting trends in biodegradable implant: An analysis. *World Patent
  Information*, 82, 102378. https://doi.org/10.1016/j.wpi.2025.102378 (medical segment; not read yet)

**Human check of the labels, 15 Nov 2026.** Zare Maivan labelled 31 families of the precision sample
blind: agreement with the labels in use 71%, kappa 0.37 (0.59 after she re-read the guide). Until now
the final labels equalled Claude's on all 99 families and humans had checked 9 (Grillo's point in his
review); her round triples the human check. The six families still in disagreement, all labelled 1 in use
and 0 by her, open three rules (`docs/labelling_guide.md`, "Rules to settle"). If the team sides with her
on all six, 6 bioplastics of the sample become non-bioplastics: rerun `evaluate` after the decision.
