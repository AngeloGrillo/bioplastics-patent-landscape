# Step 4 · Future score

Draft for the deck and the technical appendix. Code: `src/05_future_score.py`; settings:
`future_score` in `config/sector.yaml`. The score is the x-axis of the Magic Quadrant (Step 5); the
y-axis is the present score of Step 3.

```
python src/05_future_score.py    # on TIP, after 02_clean.py and 04_present_score.py
```

## The question

Who will matter in bioplastics tomorrow? Grants and citations do not exist yet for recent filings
(kickoff), so the score reads signals a firm shows **now**, each computed only from what is public at
the year of scoring T.

## Six signals

| Signal | What it measures | Families used | Source |
|---|---|---|---|
| Momentum | growth of the firm's fractional families, T-2..T against T-5..T-3 (log ratio) | T-5..T | trend; also a baseline on its own |
| Hot fields | growth of the sector in the main CPC subclass of each recent family, same two windows | T-2..T | "early filing in hot subfields" (kickoff, tutorial of 9 Nov) |
| Novelty | share of recent families with a pair of CPC main groups no earlier family of the sector had | T-2..T | Fleming (2001); Verhoeven, Bakker & Veugelers (2016) |
| Originality | 1 − Σ s² over the subclasses of the families cited; known at filing | T-2..T | Trajtenberg, Henderson & Jaffe (1997) |
| Early impact | citations within 2 years of priority, relative to the cohort (main subclass × year × CN or not) | T-4..T-2 | the youngest families whose window is closed at T |
| Global intent | share of families filed at WO or at a second office within a year of priority | T-3..T-1 | filing abroad is paid before any grant: a signal of expected value (Putnam, 1996; Harhoff et al., 2003) |

Each signal becomes a percentile among the firms scored; the future score is their mean (equal
weights). Left out on purpose:
- **Generality**: it needs forward citations, which recent families do not have yet.
- **Grants**: they come years after filing.
- **Text novelty**: the extraction has no English abstract for every family; a possible extension
  with the `text` table and the course's tutorial 2.

## Proof that it works: the backtest

The kickoff asks to freeze time at a year T, score with data available at T only, and compare with
what happened next.

- **T** = 2013, 2015, 2017. The outcome needs five complete years after T, so T ≤ 2017.
- **Firms**: those with 10 or more international families in T-5..T-1, international as known at T
  (WO or a second office within a year). The selection itself uses no information from after T.
- **What happened next** (T+1..T+5, today's data):
  - growth: log ratio of the firm's fractional families T+1..T+5 against T-4..T;
  - impact: mean citations of the families it filed in T+1..T+5, relative to their cohort;
  - outcome: the mean of the two percentiles.
- **Baselines**:
  - size at T: big stays big, the Matthew effect;
  - past impact: citations known at T, relative to cohort, families T-9..T-1;
  - momentum alone: trend extrapolation.
- **Measures**:
  - Spearman correlation of each predictor with each outcome;
  - hit rate: the share of the real top 20% found in the predicted top 20% (0.20 by chance).
- **Learned variant**: non-negative weights fitted on T = 2013 only, then tested on 2015 and 2017,
  out of time. If it does not beat equal weights on the later years, equal weights stay: they cannot
  overfit.

The claim the deck can make depends on the numbers: "the future score ranks the firms that grew and
were cited after T better than size, past impact and trend" holds only if its Spearman and hit rate
are above the three baselines in all three backtests.

## Leakage checks (what the code guarantees)

- Families after T do not change any signal at T (tested: moving them changes nothing).
- Citations count only if the citing family was filed by T; the early window must be closed by T.
- Offices count only if filed within a year of priority, and only for families up to T-1.
- Novel pairs are new with respect to earlier families only.
- Known limit: owners are today's (e.g. Tepha already counts as BD at T = 2015). That is the same rule as
  Step 3, and a firm acquired later carries its future buyer's name, not its future patents.

## The score for the quadrant

At T = 2022 (the last complete year), for the 30 firms of Step 3 and J&J as benchmark:
`outputs/tables/future_score.csv`, with each signal, its percentile, the score, the rank and
`signals_scored` (a firm with few recent families can miss a signal, and its score rests on the others).

## First PROD run, 26 Nov 2026

Spearman with the outcome (growth and impact after T), about 50-65 firms per T:

| Predictor | 2013 | 2015 | 2017 |
|---|---|---|---|
| Future score (equal weights) | 0.37 | 0.18 | 0.16 |
| Learned weights (fitted on 2013) | - | 0.20 | 0.09 |
| Baseline: past impact | 0.37 | 0.24 | 0.17 |
| Baseline: size | -0.29 | -0.14 | 0.09 |
| Baseline: trend (momentum) | 0.17 | 0.14 | 0.14 |

The score beats size and trend every year, but not past impact in 2015 and 2017. Global intent and
early impact are the strongest signals (the learned weights pick them: 0.58 and 0.40); hot fields
and novelty are close to noise. With 50-65 firms a correlation has a standard error of about 0.14,
so differences of 0.05-0.10 between predictors cannot be told apart yet.

Live ranking at 2022: Teknor Apex, Eastman, Celanese, P&G, Nestle; BD 25th (strong today, little
momentum); J&J 0.29; Bio-on scores on 3 signals only (no filings after its 2019 bankruptcy).

## Second round (26 Nov 2026): the right test against the best baseline

Changes, all fixed before seeing their results:

- **Larger sample**: 5 international families instead of 10, so each backtest has more firms, and a
  pooled row (the mean over the three T's).
- **Past impact plus our signals** (`past_plus`): past impact and the future score averaged 50/50.
  "Beating the literature" means this: do our signals add anything to the best baseline? If
  `past_plus` ranks the firms better than past impact alone, they do.
- **Intervals on the gap**: the Spearman of each candidate minus that of past impact, with a 90%
  interval from 1,000 resamples of the firms within each T (`future_score_compare.csv`). An interval
  above 0 means better beyond noise; one that straddles 0 means we cannot tell.
- **Growth and impact apart**: the signals may predict one and not the other.

### Results, PROD, 26 Nov 2026 (156, 163 and 173 firms)

Spearman, mean of the three backtests:

| Predictor | Outcome | Growth | Impact | Hit rate top 20% |
|---|---|---|---|---|
| Future score (equal weights) | 0.14 | 0.07 | 0.21 | 0.27 |
| Past impact plus our signals | 0.17 | 0.02 | 0.36 | 0.31 |
| Baseline: past impact | 0.14 | -0.04 | 0.41 | 0.27 |
| Baseline: size | 0.03 | -0.04 | -0.02 | 0.24 |
| Baseline: trend (momentum) | 0.11 | 0.10 | 0.03 | 0.14 |

Gap to past impact, pooled, 90% interval:

| Candidate | Growth | Impact | Outcome |
|---|---|---|---|
| Future score | **+0.10 [+0.03, +0.18]** | -0.20 [-0.28, -0.12] | -0.00 [-0.08, +0.07] |
| Past impact plus our signals | **+0.06 [+0.02, +0.10]** | -0.05 [-0.09, -0.01] | +0.03 [-0.01, +0.06] |
| Learned weights (fitted on 2013) | +0.07 [-0.00, +0.14] | -0.16 [-0.23, -0.08] | -0.03 [-0.10, +0.05] |

What the numbers say:

1. **On the outcome fixed beforehand (growth and impact together) the future score ties the
   best baseline**: the gap is 0.00, interval -0.08 to +0.07. Adding our signals to past impact
   gives +0.03, interval -0.01 to +0.06: a small gain, not beyond noise.
2. **The two parts of the outcome go opposite ways.** Past impact predicts later impact well (0.41),
   because quality persists, but it does not predict growth (-0.04). Our signals predict growth
   better than past impact, beyond noise (+0.10, interval +0.03 to +0.18), and impact worse.
   Momentum and novelty carry the growth signal; early impact and global intent the impact one.
3. **Size predicts nothing**: big firms do not grow or get cited more after T.
4. **2017 is the weakest year for every predictor** (outcome close to 0): its outcome window, 2018-2022,
   ends at the last complete year, so the impact of the newest families rests on few citations.
5. The learned weights do not beat equal weights out of time: equal weights stay.

How to read it for the quadrant: the present score (Step 3) already holds influence, the persistence
of quality; the future score adds what past impact cannot see, which firms will grow. The two axes
measure different things, which is what a quadrant needs.
