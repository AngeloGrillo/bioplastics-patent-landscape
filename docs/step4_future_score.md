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
| Hot fields | for each CPC main group of a recent family: growth of the group beyond the sector's, T-2..T against T-5..T-3, times how early the firm entered it (Step 4 review) | T-2..T | "enters a fast-growing CPC group ahead of the sector's curve" (kickoff, tutorial of 9 Nov) |
| Novelty | share of recent families with a pair of CPC main groups no earlier family of the sector had | T-2..T | Fleming (2001); Verhoeven, Bakker & Veugelers (2016) |
| Originality | 1 − Σ s² over the subclasses of the families cited; known at filing | T-2..T | Trajtenberg, Henderson & Jaffe (1997) |
| Early impact | citations within 2 years of priority, relative to the cohort (main subclass × year × CN or not) | T-4..T-2 | the youngest families whose window is closed at T |
| Global intent | share of families filed at WO or at a second office within a year of priority | T-3..T-1 | filing abroad is paid before any grant: a signal of expected value (Putnam, 1996; Harhoff et al., 2003) |
| Science (9 Dec) | closeness of the firm's recent families to the bioplastics papers of the 5 years up to their filing (text, Sentence-BERT) | T-2..T | lecture 6, "Rule 3: closeness to science" |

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
  - added in the Step 4 review, the kickoff's own list, on the families each firm filed in T-2..T
    (the families the signals read), each relative to its cohort and reported apart: value
    (citations after T within 5 years of priority), grants (share granted) and family growth
    (offices entered after T within 5 years of priority).
- **Baselines** (the kickoff: "compare with baselines from the literature"):
  - size at T: big stays big, the Matthew effect (Merton, 1968); early patent counts are the
    productivity baseline of Xu et al. (2024);
  - past impact: citations known at T, relative to cohort, families T-9..T-1 (Hall, Jaffe &
    Trajtenberg, 2005; the citation baseline of Xu et al., 2024);
  - momentum alone: trend extrapolation.
- **Measures**:
  - Spearman correlation of each predictor with each outcome;
  - hit rate: the share of the real top 20% found in the predicted top 20% (0.20 by chance). When
    several firms share the score at the cutoff, each gets its chance of entering the top 20%, so the
    result does not depend on the order of the rows (PR #22, 13 Dec 2026).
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

At T = 2022 (the last complete year), for the 21 firms of Step 3 (query v7) and J&J as benchmark:
`outputs/tables/future_score.csv`, with each signal, its percentile, the score, the rank and
`signals_scored` (a firm with few recent families can miss a signal, and its score rests on the others).

## Final run, query v7 (9 Dec 2026)

The run the deck uses: query v7, the LLM filter of Step 3 (the live score reads the kept families; the
backtest keeps all of them, as decided on 2 Dec), science at weight 0. PROD; 128, 132 and 150 firms at
T = 2013, 2015, 2017. Spearman, mean of the three T's:

| Predictor | Outcome | Growth | Impact | Value | Grants | Family growth | Hit rate top 20% |
|---|---|---|---|---|---|---|---|
| Future score (equal weights) | 0.17 | **0.11** | 0.23 | 0.44 | 0.20 | 0.24 | 0.30 |
| Past impact plus our signals | **0.19** | 0.07 | 0.34 | **0.52** | **0.24** | **0.31** | **0.34** |
| Learned weights (2015, 2017 only) | 0.07 | 0.03 | 0.20 | 0.35 | 0.16 | 0.24 | 0.26 |
| Baseline: past impact | 0.16 | 0.00 | **0.37** | 0.46 | 0.22 | 0.29 | 0.30 |
| Baseline: trend (momentum) | 0.10 | 0.09 | 0.05 | 0.19 | 0.13 | 0.17 | 0.15 |
| Baseline: size | -0.05 | -0.13 | -0.04 | -0.12 | -0.04 | 0.11 | 0.24 |

Hit rates with ties at the cutoff shared (13 Dec 2026, recomputed from
`future_score_backtest_firms.csv`; Spearman uses mid-ranks and does not change). Only past impact plus
our signals moves, 0.35 to 0.34, among the rows above. Global intent, a signal not shown here, moves
from 0.31 to 0.23: 61 to 84 firms shared its cutoff each year. The sections below, earlier runs,
keep the old rule.

Gaps, 90% intervals from 1,000 firm resamples pooled over T (bold: the interval clears zero):

| Gap | Growth | Impact | Value | Grants | Family growth |
|---|---|---|---|---|---|
| Future score − size | **+0.24 [+0.06, +0.42]** | **+0.27 [+0.10, +0.45]** | **+0.56 [+0.42, +0.69]** | **+0.24 [+0.06, +0.39]** | +0.13 [+0.00, +0.26] |
| Future score − trend | +0.03 [-0.07, +0.12] | **+0.18 [+0.07, +0.28]** | **+0.25 [+0.15, +0.34]** | +0.07 [-0.03, +0.16] | +0.07 [-0.03, +0.17] |
| Future score − past impact | **+0.11 [+0.01, +0.20]** | **-0.14 [-0.24, -0.04]** | -0.02 [-0.10, +0.05] | -0.02 [-0.11, +0.08] | -0.05 [-0.14, +0.03] |
| Past impact plus our signals − past impact | **+0.07 [+0.01, +0.11]** | -0.03 [-0.08, +0.03] | **+0.06 [+0.02, +0.10]** | +0.02 [-0.03, +0.08] | +0.01 [-0.04, +0.05] |

What changed against 5 Dec (query v6, no filter, no science):
1. **Our signals now add to the best baseline, beyond noise, on value**: past impact plus our signals
   against past impact alone, +0.06 [+0.02, +0.10] (it was +0.04 [-0.00, +0.08]); on growth too,
   +0.07 [+0.01, +0.11].
2. **On growth the future score now beats past impact** (+0.11 [+0.01, +0.20]) and is level with trend
   (+0.03 [-0.07, +0.12]); on later impact past impact stays better (-0.14).
3. On value the future score is level with past impact (-0.02 [-0.10, +0.05], it was -0.07) and well
   above size and trend, as before. Its hit rate in the top 20% is 0.30 against 0.20 by chance, 1.5
   times (the multiple of a random guess of Xu et al., 2024).
4. The learned weights, fitted on 2013 and tested on 2015 and 2017, are worse than equal weights on
   every outcome (value 0.35 against 0.44): equal weights stay. The fit sees all seven signals,
   science included (weight 0.11 on 2013), and still loses out of time.

Live ranking at 2022 (Step 3 firms, `outputs/tables/future_score.csv`; Evonik in by the EP-only rule):
Eastman 0.79, Teknor Apex 0.75, Daicel 0.74, SKC 0.70, Nestlé 0.68, Fujifilm, CJ CheilJedang, BASF, Toray,
Novamont; Becton Dickinson 14th; Evonik 19th; Gunze last. Bio-on rests on 3 of the 6 scored signals (few
recent families: the firm failed in 2019). J&J, the benchmark: 0.23, which would place it 21st of 23.
The backtest does not depend on the Step 3 firms, so its numbers above are unchanged.

## Second round (26 Nov 2026): the right test against the best baseline

Changes, all fixed before seeing their results:

- **Larger sample**: 5 international families instead of 10, so each backtest has more firms, and a
  pooled row (the mean over the three T's).
- **Past impact plus our signals** (`past_plus`): past impact and the future score averaged 50/50.
  "Beating the literature" means this: do our signals add anything to the best baseline? If
  `past_plus` ranks the firms better than past impact alone, they do.
- **Intervals on the gap**: the Spearman of each candidate minus that of past impact, with a 90%
  interval from 1,000 resamples of the firms (`future_score_compare.csv`). A firm drawn twice counts
  twice at every T where it was scored: most firms are in all three backtests and their windows
  overlap, so the three T's are not independent samples (Step 4 review). An interval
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
| Future score | **+0.10 [+0.02, +0.19]** | -0.20 [-0.30, -0.11] | -0.00 [-0.09, +0.09] |
| Past impact plus our signals | **+0.06 [+0.01, +0.10]** | -0.05 [-0.10, -0.00] | +0.03 [-0.02, +0.07] |
| Learned weights (fitted on 2013) | +0.07 [-0.02, +0.15] | -0.16 [-0.24, -0.07] | -0.03 [-0.11, +0.05] |

What the numbers say:

1. **On the outcome fixed beforehand (growth and impact together) the future score ties the
   best baseline**: the gap is 0.00, interval -0.09 to +0.09. Adding our signals to past impact
   gives +0.03, interval -0.02 to +0.07: a small gain, not beyond noise.
2. **The two parts of the outcome go opposite ways.** Past impact predicts later impact well (0.41),
   because quality persists, but it does not predict growth (-0.04). Our signals predict growth
   better than past impact, beyond noise (+0.10, interval +0.02 to +0.19), and impact worse.
   Momentum and novelty carry the growth signal; early impact and global intent the impact one.
3. **Size predicts nothing**: big firms do not grow or get cited more after T.
4. **2017 is the weakest year for every predictor** (outcome close to 0): its outcome window, 2018-2022,
   ends at the last complete year, so the impact of the newest families rests on few citations.
5. The learned weights do not beat equal weights out of time: equal weights stay.

### Step 4 review (1 Dec 2026): what the growth result rests on

Two checks on point 2, run on PROD. Neither changes the code of the outcome.

**Which families make the growth.** Chinese families carry CPC codes from 2016 (docs/sector_query.md),
so a count of all families could jump there for a firm filing in CN. The backtest was run three times,
counting different families in the growth outcome only (`check_growth.py`, not in the repo):

| Growth counts | Future score, gap to past impact | Future score | Past impact | Momentum |
|---|---|---|---|---|
| All families (as above) | +0.10 [+0.03, +0.18] | 0.07 | -0.04 | 0.10 |
| Families not first filed in CN | +0.09 [+0.01, +0.17] | 0.07 | -0.02 | 0.11 |
| International families only | +0.02 [-0.05, +0.12] | -0.03 | -0.05 | -0.02 |

Spearman with growth, mean of the three T's; the gaps from 300 resamples. Without China the result
stays, so the 2016 break does not drive it: the growth outcome is kept as fixed beforehand. But the
advantage is in filings at home, not abroad: **no predictor, baselines included, ranks the firms by how
much more they will file internationally.**

**Which baseline the score must beat on growth.** The growth advantage comes from momentum, which is
also the trend baseline. On growth trend is the baseline to beat, not past impact, and the future score
does not beat it (0.07 against 0.10). On impact past impact is the one to beat, and the score does not
beat it either (0.21 against 0.41).

**The kickoff's test: what happened to the families filed by T.** The kickoff asks to measure
"5-year forward citations" after T. The outcome above looks at families filed after T; this one,
`value` in the code, looks at the families the signals read: for each firm, the citations its families
of T-2..T received after T and within five years of their priority, relative to their cohort.
Citations known at T are left out. The window closes by T+5, so 2017 is as complete as 2013. It is
reported apart and does not change `outcome`. PROD, 1 Dec 2026, Spearman with value:

| Predictor | 2013 | 2015 | 2017 | Mean |
|---|---|---|---|---|
| Future score (equal weights) | 0.31 | 0.39 | 0.34 | 0.34 |
| Learned weights (fitted on 2013) | - | 0.37 | 0.37 | 0.37 |
| Past impact plus our signals | 0.48 | 0.49 | 0.44 | 0.47 |
| Baseline: past impact | 0.51 | 0.50 | 0.41 | 0.47 |
| Baseline: size | -0.23 | -0.10 | -0.17 | -0.16 |
| Baseline: trend (momentum) | 0.01 | 0.21 | 0.24 | 0.15 |
| Early impact | 0.54 | 0.36 | 0.36 | 0.42 |
| Global intent | 0.35 | 0.20 | 0.16 | 0.24 |
| Originality | 0.20 | 0.29 | 0.20 | 0.23 |
| Novelty | 0.19 | 0.20 | 0.10 | 0.16 |
| Hot fields | -0.21 | -0.09 | -0.06 | -0.12 |

Gap to past impact, pooled, 90% interval: future score -0.13 [-0.21, -0.06]; learned weights -0.08
[-0.16, -0.02]; past impact plus our signals +0.00 [-0.04, +0.04].

1. The future score ranks the firms whose new filings will be cited, in every backtest (0.31 to 0.39),
   2017 included. It is the most stable result of Step 4.
2. Past impact ranks them better, beyond noise, and our signals add nothing to it.
3. Equal weights dilute the score: early impact alone (0.42) beats the score (0.34), and hot fields
   is below zero here as on impact.

**Hot fields as the kickoff defines it.** The first version measured how fast the sector grew in
the main CPC subclass of each recent family. It was below zero on value (-0.12) and on impact (-0.10),
and it departed from the kickoff's construct ("enters a fast-growing CPC group ahead of the sector's
curve") in three ways: subclasses are too coarse (the sector sits in a handful), growth was not compared
with the sector's, and when the firm entered was not used. The new version, per CPC main group g of a
recent family of firm a:

- hot(g) = growth of g beyond the sector's, T-2..T against T-5..T-3 (log ratio, 5 added to each count),
  0 if g grows no faster than the sector;
- early(a, g) = share of g's families up to T filed after a's first family in g;
- signal = mean over a's recent families of the mean over their groups of hot x early.

Groups and the sector are counted on the families not first filed in CN, so the 2016 start of CPC codes
on Chinese families does not look like a group taking off. Rule fixed before the run: the new version
stays, since it is the kickoff's; if its mean Spearman with value were still below zero, its weight
would go to 0. PROD, 1 Dec 2026, mean of the three T's:

| | Hot fields, before | Hot fields, now | Future score, before | Future score, now |
|---|---|---|---|---|
| Value | -0.12 | 0.11 (0.05, 0.16, 0.13) | 0.34 | 0.40 |
| Outcome | -0.01 | 0.11 | 0.14 | 0.17 |
| Impact | -0.10 | 0.03 | 0.21 | 0.23 |
| Growth | 0.01 | 0.11 | 0.07 | 0.09 |
| Hit rate top 20% | 0.19 | 0.17 | 0.27 | 0.29 |

Hot fields is now above zero on every outcome, so it stays. The other five signals do not change.
Gap to past impact on value, 90% interval: future score -0.13 [-0.21, -0.06] before, -0.07 [-0.15,
+0.00] now; past impact plus our signals +0.00 [-0.04, +0.04] before, +0.04 [-0.00, +0.08] now. On the
outcome the score's gap is +0.02 [-0.07, +0.12]; on growth trend still leads (0.10 against 0.09).

Live ranking at 2022 after the change: Teknor Apex, Eastman, Celanese, Daicel, P&G; Daicel moves from
8th to 4th, L'Oreal from 21st to 11th, Nestle from 5th to 7th, Huhtamaki from 12th to 19th. Step 5
reads `future_score.csv`, so the quadrant moves with it.

**The rest of the kickoff's list, and all three baselines.** The kickoff names four things to
measure after T: 5-year forward citations (value, above), grants, family growth and the firm's
later activity (growth, above). Grants and family growth are measured on the same families as
value: share granted (today's status: the extraction has no grant date, so a few grants may
precede T), and offices other than WO entered after T and within five years of priority (patents
worth more are extended to more countries: Harhoff, Scherer & Vopel, 2003). Both are relative to
cohort and reported apart; the rule, fixed before the run, was to report them and change nothing in
the score because of them. Gaps are now also computed against size and trend, from the same
resamples. PROD, 5 Dec 2026, mean of the three T's:

| Spearman | Value | Grants | Family growth |
|---|---|---|---|
| Future score | 0.40 | 0.19 | 0.25 |
| Past impact plus our signals | 0.51 | 0.24 | 0.32 |
| Baseline: past impact | 0.47 | 0.23 | 0.29 |
| Baseline: trend (momentum) | 0.15 | 0.08 | 0.15 |
| Baseline: size | -0.16 | -0.09 | 0.09 |

| Future score, gap to the baseline (90% interval) | Value | Grants | Family growth |
|---|---|---|---|
| Size | **+0.56 [+0.44, +0.69]** | **+0.28 [+0.13, +0.42]** | **+0.16 [+0.03, +0.29]** |
| Trend | **+0.25 [+0.17, +0.34]** | **+0.12 [+0.03, +0.20]** | **+0.10 [+0.01, +0.19]** |
| Past impact | -0.07 [-0.15, +0.00] | -0.04 [-0.13, +0.06] | -0.04 [-0.12, +0.04] |

Past impact plus our signals against past impact: +0.04 [-0.00, +0.08], +0.02 [-0.03, +0.07] and
+0.03 [-0.02, +0.07]. On growth no candidate beats trend (future score -0.01 [-0.10, +0.08]).

1. On the three outcomes of the kickoff's list that concern the filings themselves, the score beats
   two of the three literature baselines, size and trend, beyond noise, and ties the third, past
   impact.
2. Our signals added to past impact are above it on all three, the same direction each time, but
   no single interval clears zero.
3. On firm growth nothing beats trend.

**How this compares with the literature.** Xu et al. (2024, *Technological Forecasting & Social
Change* 201, 123208) run the closest exercise: firms' early patents predict their later success,
against early patent counts and citations as baselines, with citations normalised within the year
(our cohorts do the same) and accuracy reported as a multiple of a random guess. In those terms our
hit rate in the top 20% is 0.29 against 0.20 by chance, 1.45 times. Their best early signal, the
stock market's reaction to a patent, needs listed firms and is not available here. Han et al. (2022,
*PLOS ONE* 17, e0278523) predict 3-year citations of single patents with machine learning; their
train and test patents are drawn at random from the same years, so the test is not out of time as
ours is. Signals of theirs we do not use (share of recent patents among those cited, number of
claims) are left for later: adding them after this run would be choosing on the test.

How to read it for the quadrant: the future score sees the value of new filings in every backtest,
on every measure of value the kickoff lists. It clearly beats size and trend, and it ties past
impact, the best baseline, without beating it. The quadrant can use it as the forward axis: it is
right about the future as often as past impact, while being built from the new filings themselves.

## Closeness to science (9 Dec 2026): a seventh signal, rule set before the run

Lecture 6 lists closeness to science among the rule-based ingredients ("Rule 3"), and its example
sector, coffee capsules, names "closeness to biopolymer science". None of the six signals looks at
science. `src/05b_science.py` builds it from the paper corpus of `angelo_paper_similarity.ipynb`
(Step 0 exploration):

- **papers**: the 2,631 bioplastics papers of that corpus (OpenAlex, English journal articles from 2000
  with an abstract; keyword and OpenAlex topic T10661 both required);
- **text link**: title and abstract of each family and of each paper encoded with the multilingual
  MiniLM, the best encoder on the team labels in that notebook;
- **closeness of a family**: mean cosine with its 5 nearest papers published in the 5 years up to its
  priority year (lecture 6, slide 22: "a paper among the 5 closest"; "only papers published before the
  patent count"); no value with fewer than 20 papers in the window or without an English abstract;
- **signal of a firm at T**: mean closeness of its families of T-2..T, like novelty and originality.

Two departures from the lecture, stated here: the lecture asks for the papers "becoming fundamental"
(fastest growing citations); the corpus has no citations per year, so all recent papers of the field
count. And the encoder was trained after the backtest years, so it may already know some later
vocabulary (lecture 6, limitation 2: "use models trained before T"); no older multilingual encoder was
at hand.

**Rule, fixed before the run** (the same as for hot fields): the signal keeps weight 1 if its mean
Spearman with `value` over the three backtests is above zero; otherwise its weight goes to 0. Either
way, the gap of the future score to past impact is reported with and without it, and nothing else in
the score changes because of this run.

```
python src/01_extract.py text      # if data/raw/text_<env>.parquet is missing
python src/05b_science.py          # about 30 minutes on TIP's CPU the first time, then cached
python src/05_future_score.py
```

Results (9 Dec 2026, PROD, query v7). Spearman of the science signal with each outcome, by backtest year:

| Outcome | T=2013 | T=2015 | T=2017 | Mean |
|---|---|---|---|---|
| **value** (the one the rule reads) | -0.12 | 0.09 | -0.00 | **-0.01** |
| outcome (growth + impact) | 0.02 | 0.01 | 0.10 | 0.04 |
| grants | 0.01 | 0.01 | 0.04 | 0.02 |
| family growth | -0.17 | 0.04 | 0.04 | -0.03 |
| hit rate in the top 20% (chance = 0.20) | 0.17 | 0.15 | 0.18 | 0.17 |

Between 397 and 656 papers fall in each 5-year window, so the minimum of 20 never binds; the closeness
of the families sits in a narrow band (yearly means 0.61-0.64).

**Decision, by the rule: weight 0.** The mean Spearman with `value` is -0.01, not above zero, and the
signal is at or below chance on every other outcome, so there is no near miss to argue about.
`config/sector.yaml` sets `science: 0`; the signal is still computed and shown in the backtest tables,
it just does not enter the future score.

Our reading (not measured): closeness to papers tells *what* a patent is about (packaging, medical
devices, PLA synthesis), not *how much* it is worth; this is lecture 6, limitation 4 ("topic, not
value"). The part of the lecture's recipe tied to value, the papers "becoming fundamental", needed
citations per year that the corpus does not have. With weight 1 the future score had a gap to past
impact on `value` of -0.05 [-0.12, +0.03]; without it the gap is -0.02 [-0.10, +0.05]
(final run above).

## History: earlier runs

Earlier runs, kept as the record of how the method and the numbers got here. Their numbers are superseded by the final run on query v7 above; firm and topic names may differ.

### First PROD run, 26 Nov 2026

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
