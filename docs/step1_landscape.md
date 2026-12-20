# Step 1 · General description of the sector

Draft for the deck and the technical appendix. Code: `src/03_landscape.py` (`step1`); exploration and
choice of figures: `notebooks/angelo_step1_landscape.ipynb`, which calls the same functions.

```
python src/01_extract.py            # on TIP: sector + tables, `offices` included (new in Nov 2026)
python src/02_clean.py
python src/03_landscape.py step1    # -> outputs/tables/s1_*.csv, outputs/figures/s1_*.png
```

## What the kickoff asks and where it is

| Kickoff item | Table | Figure |
|---|---|---|
| Patent volume per priority year, growth | `s1_volume`, `s1_growth` | `s1_volume.png` |
| Technology mix over time (CPC) | `s1_cpc_mix`, `s1_top_subclasses` | `s1_cpc_mix.png` |
| Segments of the sector | `s1_segments` | (table in the deck) |
| Geography: who invents, where protection is sought | `s1_applicant_countries`, `s1_offices` | `s1_applicant_countries.png`, `s1_offices.png` |
| Patents vs secrecy (appropriability) | `s1_appropriability` | (paragraph in the deck) |

## Counting rules

- **Unit**: DOCDB family, earliest priority year, years 2000–`years.max`.
- **Incomplete years**: the last `years.truncated` years are washed out in the figures and left out of
  every growth rate and share table (18-month publication lag: fewer families, not a decline).
- **Growth**: compound annual growth rate (CAGR) over all complete years and over the two halves split at
  `split_year` (the same split as incumbents/entrants in Step 2). Next to it, the **log-linear trend**
  (`trend_*` columns): the yearly growth of a line fitted to the log of every year's count. The CAGR
  uses only the two end years, so one odd year moves it; the trend is the figure to quote when the two
  differ.
- **China vs rest**: each family split by the fractional share of its applicants' countries. Shown apart
  because China dominates recent filings and because part of the Chinese rise is a classification
  artefact (next points).
- **Blank applicant countries** (filled in `02_clean.py`, so every step gets them): PATSTAT has no country
  for about half the applicants after 2015, nearly all on Chinese families. An applicant with no known
  country takes the national office of its families' first filing, the most frequent one (de Rassenfosse
  et al., 2013, count priority filings by office for the same reason). `applicants.ctry_source` says where
  the country comes from (`applicant`, `first_office`, none); `s1_country_source` gives the share by
  source and year. On v6: 66.2% of applicant rows from PATSTAT, 32.4% from the first office, 1.4% none.
- **The 2016 jump, the main cause**: up to 2015, 40-49% of the families have no CPC code at all (v6);
  from 2016, 3-11%. A family without CPC enters only by a keyword or by the ipc route, which needs a word
  too; with a CPC core code it enters without one. When the Chinese office moved to CPC, families of the
  same kind became visible to the core codes.
- **The 2016 jump, numbers**: on v6 families go from 2,481 (2015) to 3,812 (2016), the core route from
  712 to 1,925 while the keyword route stays flat; with blank countries filled, China goes from 1,481 to
  2,757 (+86%) and the rest of the world from 971 to 1,023 (+5%). The Chinese office started classifying in CPC in some fields from January 2014 and aimed
  at all fields by January 2016 (EPO-SIPO agreement, June 2013). The ipc route (v6) brings back
  pre-2016 families with IPC codes only, but only with a sector word in the text, which CPC core codes do
  not require (core codes alone would add 5,976 families instead of 2,567, `docs/sector_query.md`): part of
  the jump stays an artefact. Quote growth within 2016-2022 (`cpc_break_year` in `sector.yaml`, the last
  row of `s1_growth` and the `cagr_2016-2022_pct` column of `s1_segments`) and outside China.
- **Robustness**: growth per route (`route_*` columns of `s1_volume`). A trend present in the core route
  does not come from the noisier broad or keyword routes.
- **CPC mix**: each family weighs 1, split over its distinct subclasses, so shares add up to 100.
  `families_any` is the plain count (families with at least one symbol in the subclass).
  **Families without any CPC code take their IPC codes** (`02_clean.clean_cpc`, column `scheme`). They are
  not only the ipc route: on v6, 12,425 of the 52,526 families of the complete years have no CPC code
  (2,300 ipc route, 10,125 keyword route; 5,948 CN and 5,335 JP), 40-49% of each year up to 2015 and
  3-11% from 2016. Without them the mix before 2016 would show mostly non-Asian families. IPC and CPC share
  their subclasses, so shares stay comparable, but CPC-only schemes (Y02W, B29K, the 2000 series) have no
  IPC twin: their share before 2016 is understated. `s1_cpc_coverage` gives, per year, the families
  classified by CPC, by IPC and by neither.
  Titles come from `cpc_subclass_titles` in `config/sector.yaml`: the ten subclasses of the PROD top 10
  were checked on the official CPC scheme on 13 Nov 2026 (official title in a comment next to each); the
  others are drafts, to check if they enter the top 10.
- **Segments**: full count, a family can belong to several; keyword-only families have none.
- **Applicant countries**: fractional (1/k per applicant), most frequent known country of each applicant.
- **Offices**: full count, share of families filed at each office. WO (PCT route) is a row of its own,
  not a market. The `families.n_offices` column keeps excluding WO.

## Final run, query v7 (PROD, 9 Dec 2026)

`03_landscape.py step1` on query v7 (C08L67/04, C08G63/06 and B65D65/466 moved from core to broad,
A61L31/148 removed; degradable metals dropped). 59,440 families, 47,163 in complete years.

- **Sector**: CAGR 2016-2022 4.0% (China 1.9%, rest 9.6%); log-linear trend **4.3%** (China 1.7%, rest
  **11.3%**). CAGR 2000-2022 8.0%; China is 66.3% of the 2022 families.

| Segment | All | China | Rest | Chinese share of its families |
|---|---|---|---|---|
| Bio-packaging | **+36.0** | +61.2 | +18.5 | 44.7% |
| Bio-sourced monomers | +12.3 | +6.9 | +25.6 | 65.9% |
| Natural polymers | +7.4 | -9.5 | **+27.5** | 44.7% |
| PHA | +7.0 | 0.0 | +19.1 | 59.0% |
| PLA and polyhydroxy acids | +2.9 | +1.5 | +8.1 | 77.5% |
| Biodegradable general | +2.8 | -6.7 | +21.0 | 59.6% |
| **Medical resorbable** | **-6.3** | -6.4 | **-6.1** | 53.1% |

- **The picture of v6 holds**: outside China every segment grows fast except medical, which shrinks;
  PLA is mature; PHA, monomers and natural polymers grow by 19-28% a year outside China.
- **Medical resorbable shrinks a little faster overall (-6.3%, v6 -4.5%) and less steeply outside China
  (-6.1%, v6 -8.5% and -9.3% without the metals).** v7 removed A61L31/148 and needs a context word for
  C08G63/06, so medical families without a bioplastic left: the decline is now as steep in China as
  outside. The check of 23 Nov (History, below) used A61L31/148; its direction holds, its per-code figures are v6.
- **Bio-packaging grows faster (+36.0%), driven by China (+61.2%).** With v7 the segment has no core
  code left (Y02W90/10 and B65D65/466 need a context word), so it counts families that name a
  bioplastic: 110 in 2016, 555 in 2022, about 2,000 in the window, so not a small-number effect. In
  China this fits the 2020 plastics plan (PEST, Step 2).
- **Appropriability on v7** (`appropriability` on the v7 data, read on TIP on 13 Dec 2026; complete years,
  47,163 families): granted 52.2%, filed at 2+ offices 18.9%. Main applicant in China: 41.1% and 2.3%;
  elsewhere: 61.9% and 35.5% (v6: 63% and 38%). Outside China, by segment (granted, 2+ offices): medical
  resorbable 71.4%, 51.1%; PHA 71.3%, 52.9%; bio-sourced monomers 66.0%, 41.8%; natural polymers 63.4%,
  33.5%; PLA 63.0%, 35.2%; biodegradable general 55.4%, 25.0%; bio-packaging 53.3%, 30.2%. The v6 ranking
  holds: medical and PHA protect most, packaging and generic materials least. The deck paragraph below
  uses these numbers.

## Appropriability: what the numbers can and cannot say

`s1_appropriability`, per group (all, main applicant China / not China, each segment), complete years:
share granted among families at least 5 years old at the data year (`indicators.grant_rate`: priority up
to `years.max` minus 5, the same rule as Step 3), share filed at 2+ offices, median family size, fractional share of firms,
universities and individuals.

The paragraph in the deck should place bioplastics in the literature on appropriability (Levin et al.,
1987; Cohen, Nelson & Walsh, 2000; Arundel, 2001; Hall et al., 2014): patents work best in chemicals and
pharma, where an invention is a defined composition or molecule; process know-how (fermentation,
compounding, processing conditions) is more often kept secret. Patent data see only what was patented,
so they cannot measure secrecy: the indicators show *how* the sector uses patents (international
protection, grants, who files), not how much is kept secret.

## Open points

- **Medical resorbable decline**: checked (History, below). Its causes (pandemic, EU MDR) still need
  sources, in the PEST of Step 2.

- Done: rerun on PROD with query v7 (9 Dec 2026), section "Final run, query v7" above.
- If the query changes the top 10, check the titles of any new subclass.
- **Done on v6, repeated on v7 (13 Dec 2026): appropriability by segment without China.** Chinese families are almost all domestic,
  so a segment with many of them looks less international. The ranking holds on non-Chinese families
  (results in the History, below), so the last sentence of the paragraph stays. Rerun the cell below if the query changes.

  ```python
  fam = data["families"]
  not_cn = fam["docdb_family_id"].map(landscape.family_country(data["applicants"])).ne("CN")
  landscape.appropriability(fam[not_cn], data["applicants"], data["segments"], cfg)
  ```
- Individuals are 15% of applicant share (20% in medical): PCT filings named inventors as US applicants
  until 2012. A technical note for the appendix, not a finding.

## Draft paragraph for the deck (query v7 numbers; growth figures: v7 section above)

> **Patents or secrecy?** Survey evidence shows that in most industries firms rely more on secrecy and
> lead time than on patents (Levin et al., 1987; Cohen, Nelson & Walsh, 2000; Arundel, 2001; Hall et al.,
> 2014), with pharmaceuticals and discrete-product chemicals as the main exceptions. Bioplastics sits on
> that boundary: polymer compositions (C08L, C08G) are discrete chemical inventions that patents protect
> well, while fermentation and compounding know-how is the kind of process knowledge firms tend to keep
> secret. Patent data cannot observe secrecy, but they show how the sector uses patents. Outside China,
> 36% of families are filed at two or more patent offices and 62% are granted; Chinese families are almost
> all domestic (2% filed abroad) and granted less often (41%). Among non-Chinese families, medical resorbables
> (71% granted, 51% abroad) and PHA (71%, 53%) protect most, bio-packaging (53%, 30%) and generic
> biodegradable materials (55%, 25%) least. For the client, patents are a strong appropriation tool in the
> medical segment, where competitors protect internationally; in packaging, know-how and speed to market
> are likely to matter more than the patent portfolio.

References: de Rassenfosse, Dernis, Guellec, Picci & van Pottelsberghe de la Potterie (2013), Research
Policy 42(3): 720-737. Levin, Klevorick, Nelson & Winter (1987), Brookings Papers on Economic Activity 3: 783-820.
Cohen, Nelson & Walsh (2000), NBER Working Paper 7552. Arundel (2001), Research Policy 30(4): 611-624.
Hall, Helmers, Rogers & Sena (2014), Journal of Economic Literature 52(2): 375-423.

## History: earlier runs

Earlier runs, kept as the record of how the method and the numbers got here. Their numbers are superseded by the final run on query v7 above; firm and topic names may differ.

### Results on query v6 (PROD, 16 Nov 2026)

66,154 families in 2000-2025, 52,526 in the complete years 2000-2022. Applicant countries: 66.2% of
applicant rows from PATSTAT, 32.4% from the office of first filing, 1.4% unknown (0.5% of 2022 families).

| | Total | China | Rest of the world |
|---|---|---|---|
| CAGR 2000-2022 | 8.2% | 25.2% | 3.3% |
| CAGR 2000-2015 | 7.6% | 32.5% | 1.3% |
| **CAGR 2016-2022** (after the CPC break, the figure to quote) | **3.6%** | **1.7%** | **8.1%** |
| Families 2015 / 2016 | 2,481 / 3,812 (+54%) | 1,481 / 2,757 (+86%) | 971 / 1,023 (+5%) |
| Share of 2022 families | | 64.9% | |

- **Volume.** The rest of the world is almost flat from 2000 to 2015 (about 800 to 970 families a year),
  then grows to 1,630 in 2022. China rises from 2.6% of families (2000) to 59.7% (2015) and 64.9% (2022); its
  2016 jump comes with the core route (712 to 1,925 families) while the keyword route stays flat (1,433 to
  1,387) and the ipc route falls (150 to 25): a classification change, not a jump in invention. After 2016
  China is flat (2,757 to 3,059) and the growth is elsewhere.
- **Applicant countries** (fractional, complete years): CN 48.6%, JP 17.6%, US 10.7%, KR 7.8%, DE 2.4%,
  TW 1.6%. **Filing offices** (% of families filed there): CN 59.9%, JP 24.4%, US 24.0%,
  WO 22.9%, EP 17.2%, KR 13.1%.
- **Technology.** C08L compositions lead every year (12-20% of families, fractional), then C08G, A61L,
  C08K, C08J. Y02W falls before 2016 partly because it is CPC-only (families classified by IPC cannot
  carry it).
- **Segments** (complete years, a family can be in several): PLA and polyhydroxy acids 63.1% of the sector,
  biodegradable general 17.2%, medical resorbable 12.0%, bio-sourced monomers 9.2%, bio-packaging 8.6%,
  natural polymers 7.5%, PHA 5.5%. Growth per segment: next section; the 2015-2022 column of
  `s1_segments` straddles the CPC break.
- **Appropriability** (its own section above; granted shares rerun on 21 Nov 2026 with `indicators.grant_rate`, families
  up to 2020): Chinese families 2.5% filed abroad and 40.9% granted; the others 38.3% and 63.0%. Without
  China the ranking of segments holds: medical resorbable (71.7% granted, 54.9% abroad) and PHA (71.3%,
  52.9%) on top; bio-packaging (55.1%, 35.1%) and biodegradable general (55.4%, 25.0%) at the bottom.
  Before the rerun the shares counted families up to 2017 (medical 72.5%, packaging 50.5%): the ranking
  did not change.

### Segment growth since the CPC break (PROD, 21 Nov 2026)

`s1_segments`, 2016-2022, log-linear trend in % a year. A family belongs to China or the rest by its main
applicant country (`family_country`). Over the whole sector the trend is 3.9% a year: China 1.6%, the
rest 9.6% (CAGR 3.6%, 1.7%, 8.0%).

| Segment | Share of sector | All | China | Rest | Chinese share of its families |
|---|---|---|---|---|---|
| Bio-packaging | 8.6% | **+23.2** | +25.5 | +19.1 | 46.5% |
| Bio-sourced monomers | 9.2% | +12.3 | +7.0 | +25.4 | 65.7% |
| Natural polymers | 7.5% | +7.4 | -9.5 | **+27.5** | 44.6% |
| PHA | 5.5% | +7.0 | 0.0 | +19.2 | 59.1% |
| PLA and polyhydroxy acids | 63.1% | +2.8 | +1.4 | +7.2 | 74.8% |
| Biodegradable general | 17.2% | +2.8 | -6.7 | +21.1 | 59.5% |
| **Medical resorbable** | 12.0% | **-4.5** | -1.9 | **-8.5** | 58.1% |

- **Outside China every segment grows fast, except medical.** From +7% (PLA) to +27.5% (natural
  polymers). The total hides it: China is two thirds of the families and flat after 2016.
- **Medical resorbable shrinks, and most outside China.** 538 families in 2017, 371 in 2022, falling
  every year since 2017; outside China 205 in 2016, 118 in 2022. Not an end year effect (CAGR -4.0%,
  trend -4.5%). Checked below, because it is the client's own field.
- **In China only packaging grows** (+25.5%); natural polymers and biodegradable general shrink.
- **PLA**, the core of the sector, grows slowly everywhere (+2.8%): a mature segment.
- CAGR and trend differ where an end year is odd: packaging outside China, 10.5% with the end years,
  19.1% with the trend; biodegradable general, 0.0% and 2.8%.

### The medical resorbable decline, checked (PROD, 23 Nov 2026)

The decline is real, not a change in classification practice:

- **Every code falls, except dressings.** Trend 2016-2022: A61L31/148 (resorbable surgical articles,
  1,532 families) -3.8% a year, -13.0% outside China; A61L27/58 (broad) -4.4%; the two suture codes
  -11.3% and -22.8%; A61L15/62 (dressings) flat.
- **Every route falls**: core 313 to 242 families, broad 153 to 96, keyword 41 to 23.
- **No move to IPC**: the share of families with IPC codes only stays between 2.5% and 9.7%.

**Outside China the segment is flat until 2019 and falls from 2020**: 205, 233, 203, 229 families
(2016-2019), then 177, 164, 118. The fall is spread over many players, not a few: the largest losses
between 2016-2018 and 2020-2022 are Toray, KIST, Becton Dickinson (8 to 3 fractional families, Tepha and
Bard included), Boston Scientific, Samyang and PolyNovo, 3.5 to 5.3 fractional families each. Small and new
players grow (206 Ortho 0 to 7, Ultra V 1 to 7, Axogen 0 to 4, Purac 0 to 4), and so does the client,
Johnson & Johnson (12.5 to 17). Possible causes for the deck, to check with sources (Step 2, PEST): the
pandemic, and the EU Medical Device Regulation, applied from May 2021, which raised the cost of bringing
implants to market.

**In China** the fall comes from universities and mass filers that stop filing (Shandong University of
Technology, 20 fractional families in 2016-2018, none in 2020-2022).

Two caveats:

- **2022 is the lowest year in every group.** Codes can be added to a family after its first
  publication, so the last complete year may still rise a little in later PATSTAT editions; the other
  segments grow in 2022, so it is not a general lag. In the deck: "declining since 2020", not the
  2022 value alone.
- **Applicant types after 2019 are not reliable.** PATSTAT leaves many recent applicants without a
  sector (`unknown`: 11 fractional families in 2016, 129 in 2022), and they are firms, universities and
  individuals alike (Xi'an Jiaotong University, Zhongshan University, a Brazilian inventor). A fall of
  "firms" after 2019 is partly a fall in labelled firms. Step 2 adds a name-based type for them.
