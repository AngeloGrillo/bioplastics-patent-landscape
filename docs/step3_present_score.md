# Step 3 · Present score

Draft for the deck and the technical appendix. Code: `src/04_present_score.py`; settings:
`present_score` in `config/sector.yaml`. The score is the y-axis of the Magic Quadrant (Step 5).

```
python src/04_present_score.py    # on TIP, after 02_clean.py -> outputs/tables/present_score*.csv
```

## The question

How strong is each firm in bioplastics **today**? "Today" is the window 2016-2022: from 2016 the Chinese
office classifies in CPC, so earlier years are not comparable, and 2023-2025 are incomplete.

## Which firms

The 50 largest applicants by **international** fractional families in the window (families filed at
2 or more offices, WO not counted), with at least 20 such families, plus the 5 largest of each segment
(at least 10 international families in it), of any type that can be bought or partnered with: firms, universities, public research bodies,
hospitals, and applicants whose type PATSTAT leaves blank (some firms, e.g. "ETHICON INC."). Individuals
are left out. Johnson & Johnson is added as a benchmark: scored with the same rules, placed against
the targets, never ranked among them.

## Four areas

| Area | Indicator | Why this one |
|---|---|---|
| Influence | mean forward citations of the firm's families, each divided by the mean of its cohort (same main CPC subclass, priority year, and first filed in China or not) | Hall, Jaffe & Trajtenberg (2001): the cohort removes the age and field effects, so a 2021 family is compared with other 2021 families; Chinese families apart, because Chinese examiners cite mostly Chinese patents |
| Volume | the firm's fractional families / all sector families in the window | size of the portfolio; fractional, so co-filed families are not counted twice |
| Success | share of granted families among those at least 5 years old (`indicators.grant_rate`) | Guellec & van Pottelsberghe (2000): a grant is an external check on quality; young families are still under examination |
| Globalisation | mean number of distinct filing offices per family, WO not counted | protection bought abroad is a costly signal of expected value (Putnam, 1996; Harhoff et al., 2003) |

## From areas to one score

- Each area becomes a **percentile** among the target firms (mid-rank for ties): 1 = best of the 50.
  Percentiles, not min-max, because one giant (the Chinese Academy of Sciences in volume) would flatten
  the others; the price is that distances are lost, only the order counts.
- The **score** is the mean of the four percentiles, equal weights (25% each). An area that is
  undefined (no family old enough for the grant rate) gives its weight to the other three, and
  `areas_scored` says so.
- **Sensitivity** (`present_score_sensitivity.csv`): the ranking is recomputed with each area dropped
  or doubled; the table reports the rank correlation with the base ranking and how many of the top 10
  stay. If the top 10 changes a lot with one area, the deck must say which.

## What the team validates

1. The rules above: window, size threshold, types, equal weights.
2. On TIP: run the command and read the top 15 and the J&J line. Do the names make sense? Any name
   variant left unmerged (two lines for one firm)?
3. The sensitivity line: the worst Spearman and the worst top-10 overlap.

## First run, PROD, 20 Nov 2026, and what changed after it

50 firms plus J&J. Kaneka first (0.88), then Zhejiang University, BASF, CJ CheilJedang, Sichuan
University; J&J at 0.84 would rank second. The ranking held when an area was dropped or doubled
(Spearman 0.93 at worst, 7 of the top 10 kept). Three problems, fixed:

- **38 of the 50 were Chinese, 37 universities**, and no medical-resorbable player was in. The 50
  largest are still in, but now the 5 largest of each segment join them (`segment_top`), so medical,
  PHA and packaging have their own players; `selected_by` says why each firm is there.
- **Chinese influence was inflated.** Chinese universities had influence 1.4-2.0 with globalisation
  close to 1: Chinese examiners cite mostly Chinese patents. Families first filed in China now form
  their own citation cohort (`cohort_offices: [CN]`), so they are compared with each other.
- **3M was not grouped** ("3M INNOVATIVE PROPERTIES COMPANY ..." stood alone): `applicant_groups`
  now has 3M. Rerun `02_clean.py` for it.

Low grant rates flag mass filers: Shandong University of Technology (215 families, 3% granted),
Heilongjiang Xinda (8%), Chengdu New Keli (14%). The score already puts them at the bottom.

## Second run, PROD, 20 Nov 2026

57 firms: the 50 largest plus 7 segment leaders (Eastman, Huhtamaki, Ecovance, Daicel, DNP, Gunze,
Kyungpook). Kaneka first (0.85), then CJ CheilJedang, BASF, Zhejiang University, Nestle; J&J 0.81.
Spearman 0.90 at worst, 6 of the top 10 kept. Still 40 of 57 Chinese and 37 universities, and the
medical-resorbable leaders were Chinese universities too: the citation cohort changed little, because
Chinese universities are more cited than the rest of the Chinese cohort (many small firms and
individuals nobody cites).

**Change: firms are selected by international families.** A family filed at one office only
protects the invention in one country: it cannot protect the client in its markets, and an acquirer
does not buy a portfolio it cannot use. International families are the usual quality-adjusted count
(OECD triadic families; de Rassenfosse et al., 2013). The four areas and the score are unchanged; only
who enters the comparison changes. To say in the deck: Chinese players that file abroad stay; those
that file only at home leave the selection, by choice and not by the data.

## Open points

- Results of the third run: to be filled.
- Influence counts all citations to date (`fwd_cites`), relative to the cohort; the 5-year count
  (`fwd_cites_5y`) is undefined after 2017 and would leave out most of the window.
