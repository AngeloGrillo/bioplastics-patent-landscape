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

The 50 largest applicants by fractional families in the window, with at least 20 families (full count),
of any type that can be bought or partnered with: firms, universities, public research bodies,
hospitals, and applicants whose type PATSTAT leaves blank (some firms, e.g. "ETHICON INC."). Individuals
are left out. Johnson & Johnson is added as a benchmark: scored with the same rules, placed against
the targets, never ranked among them.

## Four areas

| Area | Indicator | Why this one |
|---|---|---|
| Influence | mean forward citations of the firm's families, each divided by the mean of its cohort (same main CPC subclass and priority year) | Hall, Jaffe & Trajtenberg (2001): the cohort removes the age and field effects, so a 2021 family is compared with other 2021 families |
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

## Open points

- Results on PROD: to be filled after the first run.
- Influence counts all citations to date (`fwd_cites`), relative to the cohort; the 5-year count
  (`fwd_cites_5y`) is undefined after 2017 and would leave out most of the window.
