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

All applicants with at least 20 **international** families in the window (families filed at 2 or
more offices, WO not counted), up to the 50 largest by fractional count. Fewer than 50 reach 20, so
the cap does not bind and the deck states the rule as "all firms with 20+ international families".
Plus the 5 largest of each segment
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

**Influence departs from the slide on purpose.** The slide counts forward citations within 5 years.
In the window 2016-2022 a 5-year count is only defined up to 2017, so it would leave out most of the
families. Influence therefore counts all citations received so far and divides them by the mean of
the cohort. This is the *fixed-effects approach* of Hall, Jaffe & Trajtenberg (2001, NBER WP 8498,
section on truncation): a family is compared only with families of the same priority year (and
subclass), which have had the same time to be cited, so the truncation cancels out within each
cohort. The price is that younger cohorts rest on fewer citations and are noisier.

## From areas to one score

- Each area becomes a **percentile** among the target firms (mid-rank for ties): close to 1 = best.
  Percentiles, not min-max, because one giant (the Chinese Academy of Sciences in volume) would flatten
  the others; the price is that distances are lost, only the order counts.
- The **score** is the mean of the four percentiles, equal weights (25% each). An area that is
  undefined (no family old enough for the grant rate) gives its weight to the other three, and
  `areas_scored` says so.
- **Sensitivity** (`present_score_sensitivity.csv`): the ranking is recomputed with each area dropped
  or doubled; the table reports the rank correlation with the base ranking and how many of the top 10
  stay. Ties at rank 10 are kept on both sides (`top10_size` says how many firms the base top 10
  holds), so the overlap does not depend on row order. If the top 10 changes a lot with one area, the
  deck must say which.
- **Rank intervals** (`present_score_bootstrap.csv`): each firm's families are resampled with
  replacement, 1000 times (seed 31), and the score and rank recomputed. Cohort means and the sector
  total stay fixed, so the interval measures how much a firm's rank rests on a few of its families.
  The file gives the 90% interval of rank and score and the share of replicates in the top 5 and 10.
  The median rank of the leaders is usually a little worse than their observed rank: a firm ranked
  first is partly first by luck, and the resampling takes that luck away.

## What the team validates

1. The rules above: window, size threshold, types, equal weights.
2. On TIP: run the command and read the top 15 and the J&J line. Do the names make sense? Any name
   variant left unmerged (two lines for one firm)?
3. The sensitivity line: the worst Spearman and the worst top-10 overlap.
4. The rank intervals: which firms are clearly ahead, and where the order stops meaning anything.

## Final run, query v7 (PROD, 9 Dec 2026)

The ranking Steps 4-6 and the deck use: query v7, the LLM filter with the majority labels of the
robustness test, EP-only families counted as international in the selection. How it was reached: the
reviews, the checks of 2 Dec and the LLM tests of 9 Dec below; the earlier runs are in the History at
the end.

150 families of the scored firms left out, 3M out of the quadrant, 22 firms (Evonik enters by the EP-only
rule: 23 families, 61% bioplastics under the majority labels, flagged; stable under the three prompts).
Nestlé 0.80, Teknor Apex 0.78, SKC 0.69, BD 0.65, Kaneka 0.64, CJ CheilJedang 0.62, BASF 0.56; Evonik
15th (0.41); J&J 0.61. The robustness test rerun with Evonik: kappa 0.90 and 0.88, 43 families change,
same verdict changes (3M, BASF, Nestlé). Ranking robust to the weights: Spearman 0.79 at worst.

## Review, 21 Nov 2026 (Alper): owners, ties, rank intervals

Each change below was run on TIP (PROD) on its own before the next one.

**Today's owners.** Groups follow today's ownership, and four firms of the fifth run had a larger
owner. The variants were read from the raw PATSTAT names first; only names found there were added.

| Group | PATSTAT names grouped | Effect on PROD |
|---|---|---|
| BECTON DICKINSON | TEPHA; BECTON, DICKINSON & COMPANY; C. R. Bard, Inc.; C.R. BARD; BARD PERIPHERAL VASCULAR; BARD SHANNON | BD bought Tepha (2021) and C. R. Bard (2017). 25 families (21 intl), 0.70: Tepha, 5th, is no longer a standalone firm |
| SKC | ECOVANCE CO., LTD.; SK LEAVEO (three spellings); SKC COMPANY | Ecovance, renamed SK Leaveo in 2024, is 57.8% SKC. 50 families (33 intl), as some are co-filed; 6th (0.65), Ecovance was 10th |
| CELANESE | TICONA; CELANESE INTERNATIONAL CORPORATION | Ticona is Celanese's engineered materials business. 33 families (27 intl), 14th (0.54), Ticona was 11th |
| MEDTRONIC | adds SOFRADIM PRODUCTION | Sofradim (surgical meshes) is Covidien's French unit. 19 families (17 intl), 18th, was 19th |

Celanese also moved BASF from 5th to 2nd without any change in BASF's own families: Ticona sat just
above BASF in influence and globalisation, Celanese sits below. Percentiles keep only the order, so
a neighbour's change moves a firm; the rank intervals below show how much that matters.

BD is a direct competitor of J&J in MedTech. It stays in the scoring (the slide leaves the choice of
firms to the team, and it is the strongest player in the client's own field); Step 6 marks it as a
competitor, not a target.

**Ties at rank 10.** `sensitivity` took the top 10 with `nlargest`, which broke the three way tie at
rank 10 of the fifth run (Ecovance, Ticona, Huhtamaki) by row order. Fixed; with the groups above
there is no tie at rank 10 and the result is Spearman 0.84 at worst, 6 of the top 10 kept.

**Do the areas measure the same thing?** Spearman between the four percentiles, after the BD group:
success and globalisation 0.15, influence and globalisation 0.48, volume and success -0.47 (large
portfolios are granted less often), volume and globalisation -0.29, the other two pairs below 0.1. With 30 firms, values
below about 0.36 cannot be told from zero. Equal weights do not count anything twice. Success is
defined per family (granted at any office), adapted from the slide's per application ratio.

**Rank intervals, PROD, after the groups.** 30 firms: the 21 largest by international families plus
9 segment leaders (BD now enters by size). Spearman 0.84 at worst, 6 of the top 10 kept.

| Rank | Firm | Score | 90% rank interval | Top 5 in |
|---|---|---|---|---|
| 1 | Nestle | 0.80 | 1-5 | 97% |
| 2 | BASF | 0.71 | 1-10 | 73% |
| 2 | Danimer Scientific | 0.71 | 1-8 | 80% |
| 4 | Procter & Gamble | 0.70 | 1-9 | 73% |
| 5 | Becton Dickinson | 0.70 | 2-7 | 83% |
| 6 | SKC | 0.65 | 2-11 | 42% |
| 7 | CJ CheilJedang | 0.60 | 2-15 | 22% |
| 8 | Sumitomo Chemical | 0.59 | 4-15 | 10% |
| 9 to 15 | Kaneka, Kuraray, Novamont, Huhtamaki, Eastman, Celanese, Kingfa | 0.57 or less | from 5-6 to 15-23 | 7% or less |
| - | Johnson & Johnson (benchmark) | 0.71 | | |

J&J (60 families, 42 international) would share 2nd place with BASF and Danimer.

**Robust influence, tried and not adopted.** Citations are skewed: in BASF, P&G and BD the 3 most
cited families give 41-43% of the firm's relative citations. Influence was recomputed as the median,
the mean of log(1 + relative citations) and the mean winsorised at the firm's 90th percentile, the
other areas unchanged. Spearman with the current ranking: 0.955, 0.980 and 0.991; the same top 5
with the log and the winsorised mean, 4 of 5 with the median (BASF 7th). The decision rule, set
before the run, was to keep the mean if every variant stayed above 0.9 and kept 4 of the top 5: kept.
BASF moves most (5th under log and winsorised) and CJ CheilJedang falls under the median (14th): its
mean rests on a minority of well cited families.

To say in the deck: five firms are clearly ahead today (Nestle, BD, Danimer, BASF, P&G), and the
order among them cannot be told apart; SKC, CJ CheilJedang and Sumitomo follow; from the 9th place on
the order carries no information.

## Review, 26 Nov 2026 (Zare Maivan): Danimer belongs to Teknor Apex

Danimer Scientific filed for Chapter 11 in March 2025; Teknor Apex, the stalking-horse bidder, bought
its assets, including the patent portfolio, for about $19 million (court approval May 2025, announced
June 2025). Danimer runs on under its own name as part of Teknor Apex. By the rule of today's owner its
families now count as `TEKNOR APEX` (with Meredian and any Teknor Apex families). For Step 6: the
second-strongest portfolio of the sector changed hands out of bankruptcy at a low price, and it can
no longer be bought on its own.

## Checks, 2 Dec 2026: how to run them and the rules set before the run

Three open points of the review now have code. On TIP, for checks 1 and 2:

```
python src/01_extract.py tables citing_applicants   # applicants of the families citing ours (new table only)
python src/02_clean.py                              # families get fwd_cites_table, self_cites, fwd_cites_noself
python src/04_present_score.py checks               # the checks, no bootstrap (check 3 once its labels exist)
```

1. **Self-citations** (`present_score_selfcites.csv`). The lecture on patent valuation warns that
   citations from the same firm say more about the firm than about the field, and Hall, Jaffe &
   Trajtenberg (2001) treat them apart. A citation is a self-citation when the citing family shares an
   owner with the cited one after our harmonisation (Ethicon citing J&J is J&J citing itself);
   individuals are left out on both sides. The check recomputes influence without them, the other
   areas unchanged, and compares the two rankings; both come from the citations table, so they differ
   only by the self-citations. **Rule, set before the run** (the same as for robust influence): keep
   the current influence if the Spearman is at least 0.9 and 4 of the top 5 stay; otherwise influence
   without self-citations becomes the main one, and the deck says why.
2. **EP-only families** (`present_score_ep_only.csv`). A family filed only at the EPO (WO aside) has
   `n_offices = 1`, so it is not international for the selection and counts 1 in globalisation,
   although the EP covers about 39 countries; Harhoff, Scherer & Vopel (2003) count jurisdictions.
   The check counts them per scored firm and lists the firms that would enter or leave the selection
   if they counted as international. **Rule**: if no firm enters or leaves and EP-only families are
   under 10% of the window, one sentence in the deck; otherwise count EP-only families as
   international (a change to `select_firms`) and rerun.
3. **Do the scored firms patent bioplastics? An LLM check** (`present_score_llm.csv`). The query's
   precision is 58-78% depending on the labels (Step 0). Noise spread evenly barely moves trends, but
   noise concentrated on a few firms moves this ranking and the quadrant. GPT-4.1-mini labels every
   family of the 30 firms and J&J in the window (about 1,460), with Grillo's method of 13-20 Nov
   (`notebooks/step3_llm_check.ipynb`, built on `angelo_llm_labelling.ipynb`): the prompt is the
   labelling guide plus four rules proposed by Grillo on 20 Nov and **not yet approved by the team**, and a fifth added on 2 Dec (PBAT-type polyesters, PBS and PBSA are 1: the query already counts "aliphatic-aromatic polyester" as a keyword)
   (`validation/llm/rules_grillo_20nov.md`), temperature 0, seed 31, every answer cached. The professor
   allowed sending these abstracts to the OpenAI API (2 Dec 2026). Only the labels are committed, not
   the abstracts. Validation: 5 families per firm, shuffled and without the firm's name, labelled blind
   by two team members (`validation/step3_llm_sheet.csv`); kappa human-human and human-LLM.
   **Rules, set before the run** (`present_score.llm_check` in the config): a firm is flagged if fewer
   than 70% of its labelled families are bioplastics, and leaves the quadrant below 50%; the families
   labelled 0 are removed and the same firms scored again; the filter goes into Step 0, and every step
   is rerun, if that ranking has a Spearman below 0.9 with the current one or more than 1 of the top 5
   changes. Otherwise it is a robustness check for the appendix.

```
# on TIP, after the notebook has written validation/step3_llm_labels.csv
python src/04_present_score.py checks
```

### Results, PROD, 2 Dec 2026 (Grillo, with Claude)

**LLM check on query v6** (1,441 families of 30 firms and J&J; prompt `fb18b0da61`): 401 not bioplastics
(28%). Spearman 0.80, 2 of the top 5 changed: the rule sent the filter into Step 0. By route, `core` was
the noisiest (64% bioplastics), `keyword` the cleanest (89%). By code, among the families entering by
`core`: C08G63/06 64%, C08L67/04 72%, A61L31/148 38%, B65D65/466 57%. Ten dropped titles per code, read
by hand, agreed with the LLM in 37 of 40: liquid crystal polyesters (aromatic hydroxy acids), iron and
zinc implants, packaging with no material. The three disagreements were aliphatic-aromatic polyesters
(PBAT) and polyester capsules labelled 0.

**Query v7** (config comments; its section: `docs/sector_query.md`): C08G63/06, C08L67/04 and B65D65/466 moved to
`broad`, A61L31/148 removed. 80,168 → 72,415 families; recall on the known players 67.2% → 64.3%
(most of the families lost are Novamont's biorefinery chemicals, not bioplastics, and resorbable
devices of Tepha and Poly-Med whose abstracts do not name the polymer). Of the families the LLM had
labelled on v6, v7 drops 187 of the 401 zeros and 41 of the 1,040 ones: precision on the scored firms'
families 72% → 82%. Step 3 on v7: 22 firms (P&G, Sumitomo, Celanese, Kuraray, Huhtamaki, Medtronic,
Biotyx and Lifetech leave); top 5 Nestle, Teknor Apex, BASF, BD, SKC; Spearman 0.84 at worst.

**Fifth labelling rule.** The LLM labelled 0 the production and purification of aliphatic-aromatic
polyesters (BASF). The query already counts "aliphatic-aromatic polyester" as a keyword, so the
prompt now says so (`rules_grillo_20nov.md`, rule 5; prompt `d68832c374`).

**LLM check on v7** (1,114 families of 22 firms and J&J): 146 not bioplastics, precision 87%. Out of
the quadrant: 3M (49%). Flagged: BASF (67%: detergents and coatings), Fujifilm (60%). Spearman 0.92,
but 2 of the top 5 changed (BASF 3rd → 7th, BD 4th → 6th): the rule triggered again. **Decision**: no
query v8; the main Step 3 ranking leaves out the families the LLM labels 0
(`present_score.llm_check.use_in_score`), and the blind sheet (`validation/step3_llm_sheet.csv`, 154
families, two labellers) must show that the LLM agrees with humans before the deck relies on it. Firms are
selected on the v7 families and scored on the kept ones: selecting on the kept families dropped BD,
Toray, Ricoh and CNRS (all above 70% bioplastics) only because they fell under the size thresholds. Firms
"out of the quadrant" (3M) are left out of the scoring, so they are not a reference for the others'
percentiles either; `present_score.csv` carries every firm's `llm_bioplastic_share` and `llm_verdict`,
and Steps 4 and 5 score the same kept families (Step 4's backtest keeps all families: no labels for past
years).

**Self-citations** (v7): 15.8% of all forward citations. Influence without them: Spearman 0.92, 4 of the
top 5 kept: the rule keeps the current influence. To say in the deck: Kaneka (66%), LG Chem (72%),
Nestle (62%) and SKC (63%) cite themselves most; Kaneka would fall from 7th to 12th.

**EP-only families** (v7): 147 of 25,039 in the window (0.6%), but Evonik would enter the selection if
they counted as international: by the rule, `select_firms` counts them as international from 9 Dec 2026
(`present_score.ep_only_international`; globalisation still counts the EP as one office). Evonik's
families get LLM labels with the same prompts before the rerun (`step3_llm_check.ipynb`, then
`step3_llm_robustness.ipynb`: only the new families are asked).

## Is the LLM filter reliable? Two tests, rules set before the run (9 Dec 2026)

Steps 3-5 rest on the filter, so it gets two checks. Both rules were written here before any result.

**1. Rewording** (`notebooks/step3_llm_robustness.ipynb`). An LLM can change its answer when a prompt is
reworded with the same meaning, and the template moves the output more than the question (Liu & Chu, ACL
2026). Every labelled family is asked again with two prompts that keep the rules word for word and change
only the wrapper: (A) reworded instructions and input, (B) another output format and input layout.
Temperature 0, as the original. Rule: the filter is robust if (a) both rewordings have a Cohen's kappa of at
least 0.8 with the original labels, and (b) no scored firm enters or leaves "out of the quadrant" (moves
between ok and flagged are reported). Otherwise the filter uses the majority label of the three prompts and
Steps 3-5 are rerun; firms whose verdict changes are shown as uncertain in the deck. Also reported, deciding
nothing: 150 families asked 5 times at temperature 1, the share whose answers disagree (semantic entropy,
Kuhn, Gal & Farquhar, ICLR 2023).

**2. Blind labels** (`validation/step3_llm_sheet.csv`, 154 families, without the firm's name or the
LLM's answer). Labelled by one team member (Grillo), the other team members being busy with Steps 5-6;
the labeller does not look at the LLM labels while filling the sheet. Rule (changed on 9 Dec 2026 from two
labellers to one, before any label): the LLM is credible on these firms if its kappa with the human is at
least 0.6, the lower end of the agreement between team members on the Step 0 sample (0.60 to 0.79).
Otherwise the main ranking goes back to the unfiltered v7 families (option B of 2 Dec), and the filtered
one is shown as a check.

**Results of the rewording test** (PROD, 9 Dec 2026, 1,112 families, gpt-4.1-mini, no unparsed answer):

| Prompts | Agreement | Kappa | 1 → 0 | 0 → 1 |
|---|---|---|---|---|
| Original vs A | 97.7% | 0.90 | 9 | 17 |
| Original vs B | 97.4% | 0.88 | 9 | 20 |
| A vs B | 97.4% | 0.88 | 13 | 16 |

- **Rule (a) met**: both rewordings agree with the original well above 0.8. 42 families (3.8%) change
  under at least one rewording, spread over all routes; they are borderline cases of the guide (a
  biodegradable polyester as one ingredient, polyalkylene carbonate, bio-PET, bio-based plasticisers,
  tissue scaffolds), not format errors.
- **Rule (b) not met, by one firm on the threshold**: 3M is at 49% with the original prompt and A, 51%
  with B, so it would leave "out of the quadrant" under B. Moves between ok and flagged: BASF 67% → 74%
  (ok under A and B), Nestlé 72% → 69% (flagged under B).
- **Sampling** (150 families, 5 answers at temperature 1): 6 families (4%) get different answers, mean
  entropy 0.03 bits; 4 of those 6 also change with the wording. The model is sure of almost every label,
  and its doubts sit on the same few borderline families.

**Decision, by the rule**: the filter uses the majority of the three prompts
(`present_score.llm_check.labels_majority`; families it does not cover keep their original label), and
Steps 3-5 are rerun. Under the majority 3M stays out (49%), BASF becomes ok (74%), Nestlé flagged (69%).
In the deck, 3M, BASF and Nestlé are marked as firms whose verdict depends on the wording of the prompt.

The rerun gives the final ranking: section "Final run, query v7" above.

**Blind labels: results** (9 Dec 2026). Grillo labelled the 154 families of the sheet by hand, with the
guide and the five extra rules, without the firm's name or the LLM's answer, and marked the borderline
cases with a note (`validation/step3_llm_sheet_labels_grillo.csv`: ids, labels and notes). The sheet was
drawn on 2 Dec from the firms scored on v6; 48 of its families belong to firms that left with v7 and had
no LLM label, so they were asked afterwards with the same three prompts
(`validation/step3_llm_sheet_extra_labels.csv`, `validation/llm/step3_llm_sheet_missing.py`); the human
labels were already filled. Kappa from `validation/llm/step3_kappa.py`:

| LLM labels | Families | Agreement | Kappa | Human 1, LLM 0 | Human 0, LLM 1 |
|---|---|---|---|---|---|
| Majority of three prompts (the filter) | 154 | 86.4% | **0.71** | 5 | 16 |
| Original prompt | 154 | 87.0% | 0.73 | 5 | 15 |
| Majority, families of the firms scored on v7 only | 106 | 85.8% | 0.63 | 3 | 12 |

- **Rule met**: kappa 0.71 with the human on the labels the filter uses, inside the agreement between team
  members on the Step 0 sample (0.60 to 0.79). The filter stays; Steps 3-6 do not change.
- **Where they disagree**: 13 of the 21 disagreements are cases the labeller had marked as borderline
  before seeing any LLM answer (biodegradable objects with no polymer named, blends with a fossil
  polymer in majority, bioplastics in non-plastic uses such as cosmetics or bioremediation, coated
  degradable metals).
- **In which direction**: the LLM is more inclusive than the human (16 families it keeps and the human
  drops, 5 the other way). The filter is therefore conservative: it removes clear noise and keeps some
  borderline families the human would drop, so the firms' bioplastic shares are, if anything, too high.
- On the 106 families of the firms scored today the kappa is lower (0.63, still above 0.6): those firms
  hold more of the borderline cases.
- One labeller: the human side has no second opinion; the comparison is with the range of the team's
  own agreement, as set in the rule.
- Not fully independent of an AI: the labeller never saw GPT-4.1-mini's answers, but on some families
  asked Claude to explain technical terms (polymer names, chemistry).
  The kappa measures agreement with a human helped by another LLM on some of the hardest cases.

## Open points

- **Success has a ceiling**: BD, SKC, Medtronic and Biotyx are at 1.00, so the area does not separate
  the leaders. One sentence in the deck.
- **SKC's type is `unknown`**: a group takes its most frequent type, and the Ecovance rows have none.
  The score is not affected (unknown is a scored type); the label in the table is.
- **Glued legal forms**: "GmbH & Co. KG" cleans to "... GMBH AND COKG" and "Co.Ltd." to "COLTD". On
  PROD, 8 names and 21 families; one match is a person (ANDJELIC SASA = SA + SA), so the legal form
  list is left as it is. Bio-Tec Biologische Naturverpackungen is split in four names (about 7
  families), too small for any table; group it by hand if it appears in Step 2.
- Mixed-script names in general: a name with Latin and CJK characters keeps only the Latin part.
  Harmless when the Latin part is the firm's name (LG); to check on the top applicants of Step 2.
- Influence counts all citations to date (`fwd_cites`), relative to the cohort; the 5-year count
  (`fwd_cites_5y`) is undefined after 2017 and would leave out most of the window (see "Influence
  departs from the slide on purpose" above).

## History: earlier runs

Earlier runs, kept as the record of how the method and the numbers got here. Their numbers are superseded by the final run on query v7 above; firm and topic names may differ.

### First run, PROD, 20 Nov 2026, and what changed after it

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

### Second run, PROD, 20 Nov 2026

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

### Third run, PROD, 20 Nov 2026

33 firms: only 22 have 20 or more international families, plus 11 segment leaders. 30 firms, CNRS
and two of unknown type; 10 Japanese, 7 American, 4 Korean, 3 Chinese. The pure players and the
client's field are in: Danimer (2nd), Tepha (6th), Novamont, Bio-on, Furanix (Avantium), Medtronic,
Gunze. Nestle first (0.78); J&J at 0.70 would rank 4th. Spearman 0.86 at worst, 7 of the top 10 kept.
No university reaches 20 international families: partners among universities come from Step 4 or
from the segment tables, not from this list.

Name fixes found in this run (rerun `02_clean.py`):

- **Accents.** `clean_name` turned "SOCIÉTÉ DES PRODUITS NESTLÉ" into "SOCI T DES PRODUITS NESTL":
  accented letters were dropped as non-letters. Accents are now removed and the letters kept; this
  changes every accented name, not only Nestle.
- **Nestle** was listed twice (the firm and its IP holding): grouped with Nestec.
- **Fujifilm and Fuji Xerox** are one owner since 2019: grouped.
- **LG and LG Chem** were two lines. The PATSTAT names under "LG" are LG Chem in Japanese
  ("LG化学株式会社", "株式会社LG化学"): the Japanese characters are dropped and a bare "LG" is left.
  `applicant_aliases` now maps the exact name LG to LG CHEM (LG Electronics and LG Display stay apart).

### Fourth run, PROD, 20 Nov 2026 (accents fixed, Nestle and Fujifilm grouped)

31 firms (21 largest plus 10 segment leaders); 42,270 applicants after harmonisation (42,567 before
the accent fix); J&J on 260 families. Nestle first (0.81), Danimer, BASF, P&G, Tepha; J&J 0.70.
Spearman 0.84 at worst, 7 of the top 10 kept. LG Chem was still split: fixed after this run.

### Fifth run, PROD, 20 Nov 2026: the results for validation

LG Chem merged: its families did not change (188, 78 international), because the Japanese name sat on
the JP filings of families LG Chem already owned. "LG", 6th in the fourth run, was a phantom firm.

30 firms: the 20 largest by international families plus 10 segment leaders; 9 Japanese, 7 American,
3 Korean, 3 Chinese, 2 Italian, 2 French. Spearman 0.83 at worst, 6 of the top 10 kept.

| Rank | Firm | Country | Families (intl) | Score | Why it is strong |
|---|---|---|---|---|---|
| 1 | Nestle | CH | 49 (49) | 0.81 | 8 offices per family, 89% granted |
| 2 | Danimer Scientific | US | 36 (32) | 0.72 | PHA pure player, 7 offices per family |
| 3 | BASF | DE | 55 (46) | 0.69 | most cited of the large firms (2.27) |
| 4 | Procter & Gamble | US | 31 (26) | 0.68 | influence 4.00 |
| 5 | Tepha | US | 18 (17) | 0.68 | resorbable PHA for medicine: influence 4.26, all granted |
| 6 | CJ CheilJedang | KR | 63 (43) | 0.60 | PHA |
| 6 | Sumitomo Chemical | JP | 40 (38) | 0.60 | |
| 8 | Kaneka | JP | 142 (94) | 0.58 | largest international portfolio |
| 8 | Kuraray | JP | 30 (23) | 0.58 | |
| 10 | Ecovance, Ticona, Huhtamaki | KR, US, NL | | 0.57 | |
| - | Johnson & Johnson (benchmark) | US | 60 (42) | 0.71 | would rank 2nd |

In the medical-resorbable segment, the client's own field: Tepha 5th, Medtronic 19th, Biotyx 22nd,
Gunze 28th, Lifetech 29th.

### Run of 26 Nov 2026 (query v6): the first numbers of Steps 5 and 6

With the owners of Alper's and Saba's reviews. 42,256 applicants after harmonisation; J&J on 260
families. 30 firms: 21 largest by international families plus 9 segment leaders; 9 Japanese,
7 American, 3 Korean, 3 Chinese.

| Rank | Firm | Score | 90% rank interval | Top 5 in |
|---|---|---|---|---|
| 1 | Nestle | 0.80 | 1-5 | 97% |
| 2 | BASF | 0.71 | 1-10 | 73% |
| 2 | Teknor Apex (Danimer) | 0.71 | 1-8 | 80% |
| 4 | Procter & Gamble | 0.70 | 1-9 | 73% |
| 5 | Becton Dickinson (Tepha, Bard) | 0.70 | 2-7 | 83% |
| 6 | SKC (Ecovance) | 0.65 | 2-11 | 42% |
| 7 | CJ CheilJedang | 0.60 | 2-15 | 22% |
| 8 | Sumitomo Chemical | 0.59 | 4-15 | 10% |
| 9 | Kaneka, Kuraray | 0.57 | 6-15, 6-20 | 3%, 4% |
| - | Johnson & Johnson (benchmark) | 0.71 | | would share 2nd |

Teknor Apex has the same families as Danimer (36): Teknor Apex had none of its own in the window.
Medtronic, with Sofradim, is 18th (19 families). Weights: Spearman 0.84 at worst, 6 of the top 10
kept. To say in the deck: five firms are ahead (Nestle, BASF, Teknor Apex, P&G, BD), each in the top 5
in 73-97% of the replicates, and the order among them cannot be told apart.
