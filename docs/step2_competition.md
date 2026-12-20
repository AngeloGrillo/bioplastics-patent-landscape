# Step 2 · Competitive landscape

Draft for the deck and the technical appendix. Code: `src/03_landscape.py` (`step2`, `step2_topics`);
the PEST table is in [step2_pest.md](step2_pest.md).

```
python src/02_clean.py                # after any change to the name rules in config/sector.yaml
python src/03_landscape.py step2      # -> outputs/tables/s2_*.csv, outputs/figures/s2_*.png
python src/03_landscape.py topics     # needs data/raw/text_*.parquet and sentence-transformers
```

## What the slide asks and where it is

| Slide question | Table | Figure |
|---|---|---|
| How concentrated is the field, is it consolidating? (HHI) | `s2_concentration`, `s2_concentration_segments` | `s2_concentration_entry.png` (top) |
| Incumbents vs new entrants: entry, share of entrants, disappearance | `s2_entry`, `s2_entry_without_china` | `s2_concentration_entry.png` (bottom) |
| Top applicants with type and country | `s2_top_applicants`, `s2_top_applicants_without_china` | (table in the deck) |
| Who is new and rising | `s2_emerging`, `s2_emerging_without_china`, `s2_emerging_segments` | (table in the deck) |
| Fastest growing subfields: CPC groups | `s2_subfields`, `s2_subfields_medical` | `s2_subfield_map.png`, `s2_subfield_growth.png` |
| Fastest growing subfields: topics of the abstracts | `s2_topics`, `s2_topics_k` | `s2_topic_growth.png` |
| PEST | [step2_pest.md](step2_pest.md) | (table in the deck) |

## Rules

- **Unit and counting**: DOCDB families, fractional counting (a family with k applicants gives 1/k to
  each). Individuals are left out of concentration and entry: most are inventors named as applicants
  (US filings before 2012), not competitors.
- **Windows**: 3 complete years, the last one 2020-2022 (`window`, `years.last_complete`); the partial
  window at the start is dropped, so the first is 2002-2004.
- **Concentration**: HHI on the 0-10,000 scale (below 1,500 is unconcentrated, above 2,500 highly
  concentrated in the US merger guidelines), CR4 and CR10 in % of fractional families.
- **Outside China**: for concentration, top applicants and subfields, families whose main applicant
  country is not CN; for entry, applicants whose own country is not CN. China is two thirds of the
  families since 2016 and jumps at the 2016 CPC break, so every result is also given without it.
- **Entry and exit**: an entrant is an applicant with its first family in the sector that year; *gone*
  means no further family in the sector in the next 3 years (not observable for the last 3 complete
  years). The first 5 years of data (2000-2004) are left out, as every applicant looks new there.
  *New to patenting*: no patent in any field before (table `first_patent`).
- **Incumbents vs entrants**: split at `split_year` 2015. Emerging players: at most 2 families before
  2015, families in at least 2 distinct years, at least one international family (2+ offices), ranked
  by families in 2020-2022.
- **Applicant type**: the most frequent PATSTAT sector of the applicant; when PATSTAT has none, a guess
  from name keywords (`type_from_name` = True), to check by hand.
- **CPC subfields**: main groups, technology codes only (indexing codes of the 2000 series and the Y
  section are left out, they tag rather than classify); growth is the log-linear trend over 2016-2022,
  overall, in China and outside China.
- **Topics of the abstracts**: English title and abstract of the families of 2016-2025 (36,513 on query
  v7; 41,025 on v6; 98% of the families have one, 94.8% outside China on v6), embedded with `all-MiniLM-L6-v2` (sentence-transformers,
  cached in `data/processed`), grouped by KMeans and named from their c-TF-IDF terms and typical titles.
  **k = 30**: the cosine silhouette is low and flat over 10-30 (0.043 to 0.053 on v6, no peak),
  so it does not choose k; 30 topics each read as one technology or use. Names are in `topics.names` of
  `config/sector.yaml`. In the chart, trends on fewer than 100 families are drawn hollow.
- **Frozen topics and their stability** (6 Dec 2026). KMeans at k = 30 is not stable on these
  embeddings: two runs on the same 40,576 families (on two TIP accounts, after the degradable
  metals went) gave different topics, because the embeddings differ slightly between machines (torch
  build, CPU or GPU) and that is enough to move the split. Measured on one machine (v6 without the
  metals, 40,576 families), 5 KMeans seeds each:

  | k | 10 | 15 | 20 | 25 | 30 | 35 | 40 |
  |---|---|---|---|---|---|---|---|
  | Silhouette (cosine) | 0.043 | 0.052 | 0.050 | 0.052 | 0.048 | 0.051 | 0.060 |
  | Adjusted Rand index between seeds, mean | 0.92 | 0.65 | 0.66 | 0.66 | 0.59 | 0.65 | 0.64 |

  The inertia falls smoothly (24,490 at k = 10 to 21,993 at k = 40), with no elbow. No criterion picks
  k: only k = 10 is stable, and it is too coarse to show the small subfields (PHA, lactide, FDCA). So
  k = 30 stays, the reference run is frozen (`config/topic_centres_prod.npz`: its 30 centres and labels;
  every machine assigns each family to the nearest centre, so the numbers and the names in config hold
  everywhere), and each topic gets a stability score: the Jaccard index with the closest topic of 4
  other KMeans runs, averaged (`stability` in `s2_topics.csv`). Arguments rest on stable topics only.
  `python src/03_landscape.py topics freeze` clusters again and replaces the reference.
  **Reference run frozen on 9 Dec 2026** on query v7 (Grillo's TIP, embeddings recomputed): 36,513
  families 2016-2025 with an English abstract, stability median 0.77, 21 of 30 topics at 0.7 or more
  (v6: 12). Families go to the nearest frozen centre in Euclidean distance, as KMeans assigns them: the
  first version used the cosine, which put 3.2% of the reference run's own families in another topic
  because the centres are not unit length; with the fix the reference run is reproduced at 100%.
  **Second machine, 10 Dec 2026** (Alper's TIP, another torch build, same 36,513 families): **98.9% of
  the families land in the same topic** as in the reference run, so the frozen topics hold across
  machines. The stability score itself is recomputed on each machine with new KMeans runs and moves for
  a few topics (median 0.77 on the reference run, 0.73 on the second; PLA and PBAT blends 0.43 against
  0.81). Rule: **a topic is argued on only if its stability is 0.6 or more on both runs**. Table below,
  in the final-run section.

## Final run, query v7 (PROD, 9 Dec 2026)

`03_landscape.py step2` and `topics` on query v7, topics frozen (Rules, above) and renamed: the T numbers of
the earlier runs (History, below) no longer match. Trends 2016-2022, % a year; "outside China" by the main applicant's
country. The deck uses this section.

**Concentration.** Still very fragmented: HHI at most 134 in any window (all applicants), 13 in
2020-2022; outside China at most 152 (2002-2007), 33 in 2020-2022: below 1,500 everywhere. Outside China the last window turns, more than with v6: CR4 from 4.7% (2017-2019) to 8.8%
(2020-2022), HHI from 18 to 33, LG Chem first with 3.5%. PHA is the most concentrated segment: HHI 92
(288 outside China), CR4 14.0% (27.7% outside China).

**Entry.** 55-69% of the active applicants each year are entrants, and 75-87% of each year's entrants
file nothing more in the sector within 3 years. Outside China entry rises from 2019: 627, 662 and 738
entrants in 2019-2021, against 359-460 a year in 2015-2018. Applicants that entered from 2015 hold
67.1% of the 2022 families (52.3% outside China).

**Top applicants and emerging players.** Outside China: LG Chem, Kaneka, Mitsubishi Chemical, CJ
CheilJedang, Toray, KRICT, BASF, SKC, then **J&J 9th** (36.2 families 2016-2022). 12 of the top 15 are
scored in Step 3; KRICT and Lotte Chemical file only at home, 3M is out by the LLM check. Emerging:
Wanhua Chemical leads by far (78 families in 2020-2022, PLA, lactide and FDCA); outside China LX Hausys,
ExxonMobil, SK TBMGeostone, Ultra V, TBM; in medical resorbables Ultra V, 206 Ortho and Axogen, all
small (4 to 7 families in 2020-2022).

**CPC subfields outside China.** Cellulose (C08L1) +31.2, starch (C08L3) +27.8, natural polymers
(C08L97) +20.9, unspecified polymers (C08L101) +21.2, extrusion (B29C48) +19.8, packaging materials
(B65D65) +15.2. Within the medical segment every main group declines outside China except 3D-printed
products (B33Y80, +1.2): A61L31 -13.8, A61K9 -14.4, A61L17 (sutures) -12.6, A61F2 -10.9, A61B17 -9.0,
A61L27 -7.5.

**Topics** (stability on the reference run and on the second machine in brackets; below 0.6 on either
run a topic is not argued on):

- **Fastest outside China**: biodegradable resin compositions and films (T02, +31.4; LG Chem, SKC,
  Mitsubishi Chemical; 0.74, 0.72), cellulose, bamboo and plant fibre composites (T06, +20.9; Eastman,
  Daicel; 0.76, 0.69), **PHA by fermentation (T18, +18.5; Kaneka, CJ CheilJedang; 0.95, 0.95)**,
  degradable plastics, general (T05, +17.7), fibres, fabrics and nonwovens (T09, +16.9; 0.93, 0.83),
  packaging and barrier films (T04, +14.8; 0.86, 0.75), resin compositions and moulded articles (T11,
  +13.6; Kaneka, Mitsubishi Chemical, Fujifilm). Thermoplastic starch (+21.0) and FDCA (+12.3) grow
  too, on fewer than 100 families outside China. Packaging bags (T17, +20.9; 0.64, 0.57) and
  compostable containers and capsules (T14, +12.1; 0.53, 0.43) grow as well but are below 0.6 on one
  run: not argued on.
- **Medical outside China, declining**: bone scaffolds and repair (T20, -12.3; 0.93, 0.91), **resorbable
  implants, sutures and stents (T08, -6.3; J&J first with 31.7 families, then Gunze 20.8 and BD 15.5;
  0.77, 0.74)**, drug nanoparticles (T12, -6.2; 0.89, 0.88), drug-release microspheres (T19, -2.6). The exception:
  wound dressings and hydrogels (T10, +7.6 outside China, on 193 families). Stents no longer form a topic
  of their own: they are in T08.
- **In China the growth is upstream and in films**: lactide (T27, +27.3; Sinopec, CAS, Wanhua), PHA
  (T18, +20.4), FDCA (T28, +19.9), packaging and barrier films (T04, +11.6); mulch films are flat (T29,
  -0.2). PLA and PBAT blends (T22, +16.3; 0.43, 0.81) and ring-opening catalysts (T25; 0.58, 0.76)
  are not argued on.
- 3D printing filaments fall (T24, -16.9 overall, -20.0 in China, -8.5 outside).

**Stability of each topic on the two runs** (Jaccard with the closest topic of 4 other KMeans runs;
reference run from Grillo's `s2_topics.csv` of 9 Dec, second machine from Alper's of 10 Dec). Six topics
fall below 0.6 on at least one run; none of them carries an argument of the deck:

| Topic | Name | Reference run | Second machine | |
|---|---|---|---|---|
| T00 | PLA composites, modified PLA | 0.78 | 0.83 |  |
| T01 | Polyester and copolyester synthesis | 0.69 | 0.61 |  |
| T02 | Biodegradable resin compositions and films | 0.74 | 0.72 |  |
| T03 | Functional composites (graphene, rubber, foams) | 0.68 | 0.60 |  |
| T04 | Packaging and barrier films | 0.86 | 0.75 |  |
| T05 | Degradable plastics, general | 0.72 | 0.72 |  |
| T06 | Cellulose, bamboo and plant fibre composites | 0.76 | 0.69 |  |
| T07 | Slow-release fertilisers and soil agents | 0.74 | 0.67 |  |
| T08 | Resorbable implants, sutures and stents | 0.77 | 0.74 |  |
| T09 | Fibres, fabrics and nonwovens | 0.93 | 0.83 |  |
| T10 | Wound dressings and hydrogels | 0.72 | 0.61 |  |
| T11 | Resin compositions and moulded articles | 0.79 | 0.69 |  |
| T12 | Drug nanoparticles (PLGA) | 0.89 | 0.88 |  |
| T13 | Processing equipment and cigarette filters | 0.50 | 0.39 | **not argued on** |
| T14 | Compostable containers and capsules | 0.53 | 0.43 | **not argued on** |
| T15 | Antibacterial films | 0.89 | 0.64 |  |
| T16 | Paper, coatings and adhesives | 0.68 | 0.30 | **not argued on** |
| T17 | Packaging bags | 0.64 | 0.57 | **not argued on** |
| T18 | PHA by fermentation | 0.95 | 0.95 |  |
| T19 | Drug-release microspheres | 0.77 | 0.76 |  |
| T20 | Bone scaffolds and repair | 0.93 | 0.91 |  |
| T21 | Electrospun nanofibre membranes | 0.65 | 0.72 |  |
| T22 | PLA and PBAT blends | 0.43 | 0.81 | **not argued on** |
| T23 | Thermoplastic starch | 0.73 | 0.73 |  |
| T24 | 3D printing filaments | 0.91 | 0.88 |  |
| T25 | Ring-opening polymerisation catalysts | 0.58 | 0.76 | **not argued on** |
| T26 | Flame retardant PLA | 0.97 | 0.97 |  |
| T27 | Lactide production | 0.89 | 0.94 |  |
| T28 | FDCA (PEF monomer) | 0.95 | 0.97 |  |
| T29 | Biodegradable mulch films | 0.98 | 0.98 |  |

What changes for the deck against v6: the medical decline outside China is a little less steep (T08
-6.3 against -7.9), wound dressings are the one medical topic that grows outside China, and in China
packaging films grow.

## Data fixes made in Step 2

Found while reading the applicant lists; all are rules in `config/sector.yaml` or `02_clean.py`, so
every step gets them.

- **Donghua University**: "National Dong Hwa University" (Taiwan) was Donghua University, Shanghai: 188
  of its 189 families were first filed in China, and one Taiwanese row out of 202 set its country. Fixed
  with an alias. Step 1 shares move by 0.4 points at most, so the Step 1 doc is unchanged.
- **Chinese names with "（CN）"**: the cleaning turned them into "CN" and merged 15 applicants into one.
  `clean_name` now drops country codes in brackets and never returns a single letter.
- **ExxonMobil** (5 names) and **Michelin** (2 names) grouped.
- **Northeastern University**: one PSN name for Northeastern University in Boston and Northeastern
  University in Shenyang; all 19 families had country US. Families first filed in China now go to
  "NORTHEASTERN UNIVERSITY SHENYANG", country CN (`applicant_homonyms`).

## Caveats and open points

- **J&J files many parallel families** on the same invention line: the title "Compressible non-fibrous
  adjunct(s)" recurs in at least 13 families of 2019 (Ethicon staple line adjuncts). Its
  lead in the resorbable implants topic (T08 on v7) partly reflects a filing strategy; its families
  there are adjuncts, sutures and staples, not stents.
- ~~Scope question: resorbable magnesium and zinc alloys~~: decided, degradable metals are dropped
  (PR #14, `exclude_metals`).
- To check by hand: whether SK TBMGeostone and SK Microworks belong to SKC (not grouped); individuals of
  unknown type in the emerging lists; the Chinese Academy of Sciences, labelled university by PATSTAT;
  leftover name artefacts ("DAWIN AND", "P AND G PROCTER AND GAMBLE"); the short titles in
  `cpc_group_titles` against the official CPC titles.
- `first_year` 2000 means "2000 or earlier": the data start in 2000.

## Bridge to Step 3

Step 2 says who is competing and where the action is; Step 3 scores the players that deserve it. The
top applicants outside China are almost all in the Step 3 set (12 of 15 on v7); KRICT and Lotte
Chemical file only in their home country, and 3M is out by the LLM check. The emerging players and the leaders of the growing topics (LG Chem, SKC, Kaneka,
CJ CheilJedang, Wanhua Chemical) are the ones to watch when reading the Step 3 scores.

## History: earlier runs

Earlier runs, kept as the record of how the method and the numbers got here. Their numbers are superseded by the final run on query v7 above; firm and topic names may differ.

### Findings (PROD, query v6, 28 Nov 2026)

> **Superseded.** Query v6, before the degradable metals went; topic numbers of 28 Nov. Kept as the
> record of the first run: the deck uses the final run (query v7) above.

#### Concentration: very fragmented, slightly reconsolidating outside China

- HHI is at most 140 in any window, far below the 1,500 threshold: there is no market leader in
  patenting. Over two decades the field deconcentrates (CR4 of all applicants from 17.0% in
  2002-2004 to 4.5% in 2020-2022; HHI from 124 to 12). The early windows are high partly because the field was small.
- Outside China the last window turns: CR4 from 4.3% (2017-2019) to 8.0% (2020-2022), HHI from 16
  to 29; among firms only, CR4 from 5.8% to 10.0%. Still very low, but the largest players pull ahead.
- By segment, PHA is the most concentrated, close to a duopoly of CJ CheilJedang (11.4%) and Kaneka (9.5%).

#### Entry: a wave of short-lived entrants

- 55-68% of the active applicants each year are entrants, and 75-87% of each year's entrants file nothing
  more in the sector within 3 years, in and outside China: most entrants are one-shot players.
- All applicants: a jump in 2016, the year of the CPC break and of the Chinese wave, partly a measurement
  effect. Outside China entry is flat until 2018, then rises from 2019 to 757-852 entrants a year in
  2019-2021.
- Applicants that entered from 2015 hold 66.8% of the 2022 families (52.9% outside China).

#### Top applicants and emerging players

- Outside China, J&J is 7th among the applicants of 2016-2022. 13 of the top 15 are scored in Step 3; KRICT and Lotte Chemical are not, as they file only at home
  (no international family).
- Emerging players: Wanhua Chemical leads (81 families in 2020-2022); then LX Hausys, SK TBMGeostone,
  Nan Ya Plastics, Chang Chun and TBM. In `medical_resorbable`: Ultra V, 206 Ortho, Axogen, Bone
  Solutions, eFemoral, Dermeco.

#### Subfields: packaging and natural polymers up, medical down

- CPC groups outside China: cellulose compositions (C08L1) +27.3%/yr, starch (C08L3) +25.7%, unspecified
  polymers (C08L101) +22.1%, extrusion (B29C48) +19.7%, packaging materials (B65D65) +17.0%;
  every medical group declines (A61L31 −11.6%, A61F2 −12.5%). In China, polyolefin compositions (C08L23)
  −19.9%.
- Topics confirm it with a method that does not depend on how offices assign CPC codes. Fastest outside
  China: biodegradable polyester resin compositions (T02, +29.7%; LG Chem, SKC, Mitsubishi Chemical),
  food packaging bags (T07, +21.9%), cellulose and plant fibre composites (T11, +19.8%), PHA by
  fermentation (T19, +17.8%; Kaneka, CJ), copolyesters and PBAT (T01, +15.9%; LG Chem first).
  Declining: bone scaffolds (T18, −11.9%), resorbable implants (T10, −7.9%), drug nanoparticles (T17,
  −6.9%), 3D printing filaments (T20, −16.3% overall).
- In China the growth is upstream: lactide (T27, +24.9%), FDCA (T28, +19.6%), PHA (+20.2%).
- **J&J leads the resorbable implants topic (T10)** outside China with 41.7 families, three times
  Becton Dickinson, in a topic that shrinks by 7.9% a year.

### Rerun without degradable metals (PROD, 5 Dec 2026)

> **Superseded.** Query v6 without the metals; topic numbers of 5 Dec, before the freeze. Kept as the
> record of what the metals changed: the deck uses the final run (query v7) above.

`03_landscape.py step2` on the data of PR #14, which dropped 731 metal-implant families (695 of
them medical resorbable). The concentration, entry and top-applicant tables barely move: the metals
were 1.1% of the sector. What changes is the medical segment:

- **Every medical CPC group declines outside China, faster than before**: within the segment, A61L31
  -14.9% a year, A61F2 -13.7%, A61B17 -12.1%, A61L27 -7.8%; only 3D-printed products (B33Y80) grow.
- **Emerging medical players**: Ultra V (KR), 206 Ortho (US), Axogen (US) and Bone Solutions (US),
  all small (3 to 7 families in 2020-2022). University of Science and Technology Beijing is still
  listed, with 4 families left after its magnesium alloys went.
- **PHA remains the most concentrated segment**: HHI 92 (288 outside China), the four largest hold
  14.0% of its families (27.7% outside China).

**Topics, rerun the same day** (D'Ettorre; `01_extract.py text`, then `03_landscape.py topics`,
embeddings recomputed): 40,576 families 2016-2025 with an English abstract, k = 30. Without the metal
families KMeans numbers the topics differently, so they were renamed from their terms and typical
titles (`topics.names` in `sector.yaml`); the T numbers above, from 28 Nov, no longer match. The
metal-alloy topic is gone; stents now form a topic of their own. Trends 2016-2022, % a year, outside
China:

- **Fastest**: biodegradable polyester resin compositions (T02, +29.6; LG Chem, SKC, CJ), thermoplastic
  starch (T23, +22.4), degradable plastics and films (T01, +22.0), cellulose and plant fibre composites
  (T10, +21.1; Eastman, Daicel), food packaging bags (T08, +19.6), **PHA by fermentation (T20, +19.4;
  Kaneka, CJ CheilJedang)**, mulch films (T29, +16.2).
- **Medical, all declining**: drug-eluting and resorbable stents (T28, -21.1; Boston Scientific),
  bone scaffolds (T18, -11.6), drug nanoparticles (T19, -7.4), **resorbable implants and sutures (T14,
  -5.3; J&J first outside China with 41.2 families, then Gunze and BD)**, drug microspheres (T16, -4.8).
- The topics confirm the segment figures with a method that does not depend on CPC codes: PHA grows
  about 19% a year outside China while every medical topic shrinks.
