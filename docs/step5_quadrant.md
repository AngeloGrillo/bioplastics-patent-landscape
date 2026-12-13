# Step 5 · Magic Quadrant

Draft for the deck. Code: `src/06_quadrant.py`; settings: `quadrant` in `config/sector.yaml`.

```
python src/06_quadrant.py    # on TIP, after 04 and 05 -> outputs/figures/quadrant.png, outputs/tables/quadrant.csv
```

## How it is built

Gartner's Magic Quadrant places vendors on ability to execute and completeness of vision (Gartner,
Magic Quadrant research methodology). We replace analyst judgement with patent indicators, in the
tradition of patent portfolio matrices (Brockhoff, 1992; Ernst, 1998):

- **y, ability to execute**: the present score of Step 3. It covers influence, volume, success and
  globalisation over 2016-2022.
- **x, completeness of vision**: the future score of Step 4, built from the newest filings. In the
  backtest it ranks the firms whose new filings will be cited (value, 0.44 on v7), beats size and trend
  there and ties past impact (`docs/step4_future_score.md`, final run and Step 4 review). It does not beat trend on
  firm growth, so x reads as the value of the new filings, not as a growth forecast.
- **Lines**: the medians of the 22 target firms (query v7). A quadrant says where a firm stands against its
  peers, not against an absolute bar.
- **J&J**, the client, is a black diamond with dotted lines at its two scores. It is a benchmark and
  does not move the lines. **Squares**: the client's MedTech competitors (`quadrant.competitors`: BD; Medtronic left with query v7).
- **Bubble size**: families in 2016-2022. **Colour**: segment group (`quadrant.segment_groups`; Step 5 review, in the History). **Hollow**: on the line,
  in its quadrant in fewer than 75% of the bootstrap replicates. **Bars**: 90% bootstrap intervals of
  both scores (full figure only). **\***: scored on fewer than six Step 4 signals (Bio-on).
- `quadrant_pitch.png`: the same figure without bars, naming only the firms of the pitch
  (`quadrant.pitch_labels`).
- **Orange**: the firm recommended in Step 6 (`quadrant.recommended`).

| Quadrant | Present | Future | Reading for the client |
|---|---|---|---|
| Leaders | high | high | strong today and still growing: acquisition targets, expensive |
| Challengers | high | low | strong portfolios that are slowing: licensing or a mature acquisition |
| Visionaries | low | high | small or young, with forward signals: partnership or an early stake |
| Niche players | low | low | narrow or fading portfolios |

## Final run, query v7 (9 Dec 2026)

The run the deck uses: query v7, the LLM filter with the majority labels of the robustness test (Step 3),
EP-only families counted as international in the selection (Step 3: Evonik enters), science at weight 0
in the future score (Step 4). 22 firms; lines at future score 0.51 and present score 0.49 (medians).

- **Leaders (9)**: Nestlé, Teknor Apex (Danimer), SKC (Ecovance), Kaneka, CJ CheilJedang, BASF, Eastman,
  Novamont, Daicel.
- **Challengers (3)**: BD (Tepha, Bard), Bio-on, Kingfa.
- **Visionaries (2)**: Fujifilm, Toray.
- **Niche players (8)**: Furanix (Avantium), LG Chem, Evonik, CNRS, L'Oréal, Mitsubishi Chemical, Gunze,
  Ricoh.
- **J&J** (benchmark, not scored among the targets): present 0.61, future 0.23, with the Challengers
  (92% of the replicates).
- Flagged by the LLM check (under 70% bioplastics): Nestlé (69%), Evonik (61%), Fujifilm (63%). 3M (49%)
  is out. Nestlé, BASF and 3M change verdict with the wording of the prompt: marked as uncertain in the
  deck.

Against 5 Dec: P&G, Celanese, Kuraray, Sumitomo Chemical, Huhtamaki, Medtronic, Biotyx and Lifetech are
no longer among the firms (query v7: their families were mostly outside bioplastics); Evonik is new;
Daicel moves from Visionaries to Leaders, L'Oréal from Visionaries to Niche players. `competitors` and
`pitch_labels` in the config follow.

**The two axes.** Spearman of present and future score over the 22 targets: **0.51** (5 Dec: 0.59);
with 22 firms, values below about 0.42 cannot be told from zero, so the axes still agree, a little less.
17 firms sit on the diagonal (Leaders and Niche players) against 11 if the axes were independent. The
overlaps of 5 Dec remain: early impact with influence (0.67), global intent with globalisation (0.86).

**Beyond the diagonal** (`vision_beyond_present`):

| Highest | Present | Future | Beyond | | Lowest | Present | Future | Beyond |
|---|---|---|---|---|---|---|---|---|
| Eastman | 0.53 | 0.79 | +0.28 | | J&J (client) | 0.61 | 0.23 | -0.34 |
| Daicel | 0.49 | 0.74 | +0.25 | | Gunze | 0.36 | 0.11 | -0.30 |
| Fujifilm | 0.36 | 0.63 | +0.22 | | Bio-on | 0.50 | 0.27 | -0.22 |
| Toray | 0.28 | 0.54 | +0.18 | | Furanix (Avantium) | 0.46 | 0.27 | -0.20 |
| Teknor Apex | 0.78 | 0.75 | +0.08 | | BD (Tepha, Bard) | 0.65 | 0.43 | -0.15 |
| SKC | 0.69 | 0.70 | +0.08 | | Evonik | 0.41 | 0.31 | -0.13 |

The finding of 5 Dec holds: **the client's field is at the bottom**. J&J has the lowest value of all
firms, and the three medical resorbable players are all below zero (J&J, Gunze, BD): strong portfolios
today, weak new filings. Eastman and Daicel have the most forward signal beyond their present score.

**Stability** (1,000 replicates of each firm's families, both scores together). Always or almost always
in their quadrant: Nestlé, Teknor Apex, SKC (Leaders), Gunze, Mitsubishi Chemical, Ricoh (Niche players);
J&J in 92%. On a line (under 75%): LG Chem (36%, spread over all four), Daicel (51%, Leaders or
Visionaries), Bio-on (53%), Novamont (56%), L'Oréal, Kingfa and BASF (58%), Furanix (67%), Evonik (71%),
BD (74%). Kaneka is a Leader in 77%.

## Cautions for the deck

- Firms near a line can change quadrant with a small change in either score: in the final run LG Chem
  (36%), Daicel (51%), Bio-on (53%), Novamont (56%), L'Oréal, Kingfa and BASF (58%) are in their quadrant
  in fewer than 60% of the replicates. Name the quadrant together with how often the bootstrap puts
  the firm there (`quadrant_bootstrap.csv`; Stability, in the final run above).
- x is the value of the new filings, not growth: after the Step 4 review the score does not beat
  trend on growth. Do not call the Visionaries "the firms that will grow".
- The axes agree (Spearman 0.51 on v7, 0.59 on 5 Dec): a firm on the diagonal is mostly one ranking read twice. The
  off-diagonal firms and `vision_beyond_present` carry what the second axis adds.
- The reading table above calls the Visionaries "small or young". Here they are large groups
  (Fujifilm and Toray on v7; Daicel and L'Oréal too on 5 Dec) with a small bioplastics portfolio: for the client a partnership
  or a licence on that portfolio, not the purchase of the firm.
- Medical resorbables, the client's field, are few and small (on v7 Gunze and Evonik, and BD as
  Tepha; on 5 Dec also Medtronic, Biotyx and Lifetech). A quadrant of that segment alone was weighed and
  left out (Step 5 review): so few firms cannot be split at a median. The main figure colours them instead.

## History: earlier runs

Earlier runs, kept as the record of how the method and the numbers got here. Their numbers are superseded by the final run on query v7 above; firm and topic names may differ.

### First run on PROD, 26 Nov 2026 (before the Step 4 review)

Lines at future score 0.50 and present score 0.48 (medians of the 30 firms).

- **Leaders (12)**: Nestle, BASF, Teknor Apex (Danimer), P&G, SKC (Ecovance), CJ CheilJedang, Kaneka,
  Kuraray, Novamont, Huhtamaki, Eastman, Celanese.
- **Challengers (3)**: BD (Tepha, Bard), Sumitomo Chemical, Kingfa.
- **Visionaries (3)**: Daicel, Fujifilm, 3M.
- **Niche players (12)**: Bio-on, Medtronic, Furanix (Avantium), Biotyx, CNRS, LG Chem, Mitsubishi
  Chemical, L'Oreal, Toray, Gunze, Lifetech, Ricoh.

Bio-on is just under the present-score line: with the rounded scores of the preview it was a
Challenger, with the exact ones it is a Niche player. That is the first caution for the deck, above, in practice.
- **J&J** sits with the Challengers: the second-strongest portfolio today (0.71), little growth signal
  (0.29). That is the client's own reason to buy or partner.

### Step 5 review, 5 Dec 2026 (Alper)

Each change was run on TIP (PROD) on its own. The branch also carries the Step 4 review, so the
future score is the one with hot fields as the kickoff defines it.

**Rerun after the Step 4 review.** Lines at future score 0.52 and present score 0.48.

- **Leaders (11)**: Nestle, BASF, Teknor Apex (Danimer), P&G, SKC (Ecovance), CJ CheilJedang, Kaneka,
  Kuraray, Novamont, Eastman, Celanese.
- **Challengers (4)**: BD (Tepha, Bard), Sumitomo Chemical, Huhtamaki, Kingfa.
- **Visionaries (4)**: Daicel, Fujifilm, L'Oreal, Toray.
- **Niche players (11)**: Bio-on, Medtronic, Furanix (Avantium), 3M, Biotyx, CNRS, LG Chem, Mitsubishi
  Chemical, Gunze, Lifetech, Ricoh.
- **J&J** stays with the Challengers: present 0.71, future 0.31.

Against the first run: L'Oreal and Toray become Visionaries, 3M falls to the Niche players, Huhtamaki
moves to the Challengers. Bio-on is scored on 3 of the 6 signals (no family recent enough for hot
fields, novelty and originality), so its future score rests on momentum, early impact and global intent.

**Do the two axes measure the same thing?** Over the 30 targets the Spearman of present and future
score is **0.59**; with 30 firms, values below about 0.36 cannot be told from zero. 22 firms sit on the
diagonal (Leaders and Niche players) against 15 if the axes were independent, 4 and 4 off it against
7.5 each. Spearman of each Step 4 signal with each Step 3 area, on the targets:

| Signal | Influence | Volume | Success | Globalisation |
|---|---|---|---|---|
| Momentum | 0.19 | 0.44 | -0.20 | 0.01 |
| Hot fields | 0.15 | 0.48 | -0.24 | 0.07 |
| Novelty | 0.44 | -0.01 | -0.08 | 0.46 |
| Originality | 0.36 | 0.21 | -0.23 | 0.24 |
| Early impact | **0.67** | 0.35 | -0.06 | 0.23 |
| Global intent | 0.38 | -0.31 | 0.29 | **0.78** |

Two signals repeat two areas, on overlapping families: early impact (citations within two years,
families of 2018-2020) and influence (citations, families of 2016-2022); global intent (offices within
a year, 2019-2021) and globalisation (offices per family, 2016-2022). Three ways out were weighed:

1. **Keep x as validated, report the agreement** (chosen). Early impact is the strongest single signal
   on value in the backtest (0.42) and global intent comes next with originality (0.24, 0.23), so the
   two overlapping signals are part of why the axis is validated. The agreement is itself a finding:
   among these 30 firms the strongest portfolios today also score highest on the signals of their new
   filings, in line with Step 4, where past impact was the best baseline.
2. Residualise x on y and draw the residual: fills the off-diagonal quadrants, but the axis would mean
   something new that was never backtested.
3. Drop the two signals from x: a reason independent of the results (counting the same thing twice),
   but the four signals left are weak on value (0.11 to 0.23) and the axis would lose its validation.

**What the diagonal hides: `vision_beyond_present`.** The future score minus the one a least squares
line on the targets predicts from the present score (`quadrant.csv`). Above 0: more forward signal
than firms equally strong today.

| Highest | Present | Future | Beyond | | Lowest | Present | Future | Beyond |
|---|---|---|---|---|---|---|---|---|
| Daicel | 0.48 | 0.73 | +0.25 | | J&J (client) | 0.71 | 0.31 | -0.35 |
| Eastman | 0.55 | 0.77 | +0.24 | | Lifetech | 0.27 | 0.05 | -0.28 |
| Celanese | 0.54 | 0.73 | +0.20 | | BD (Tepha, Bard) | 0.70 | 0.40 | -0.24 |
| L'Oreal | 0.33 | 0.57 | +0.20 | | Gunze | 0.29 | 0.13 | -0.21 |
| Toray | 0.33 | 0.53 | +0.17 | | Biotyx | 0.40 | 0.24 | -0.18 |
| Fujifilm | 0.46 | 0.60 | +0.14 | | Bio-on | 0.48 | 0.31 | -0.17 |

1. The four Visionaries are all in the top six: whatever the lines, they have more forward signal
   than their strength today predicts. Their quadrant itself still rests on a line for two of them:
   Daicel is 0.006 below the present-score median, Toray 0.010 above the future-score one.
2. Eastman and Celanese are Leaders with the most forward signal beyond their present score of any
   Leader (+0.24 and +0.20; the next is Teknor Apex, +0.12).
3. **The client's field sits at the bottom.** J&J has the lowest value of all, and every medical
   resorbable player is below 0 (BD, Biotyx, Gunze, Lifetech, Medtronic -0.08): strong past
   portfolios, weak new filings. That matches the decline of the medical segment in Step 1, and it is
   a reason for Step 6 to consider a partner outside medicine as well (for instance a material
   supplier for J&J's resorbables), not only inside it.

**How sure is each quadrant? Both scores bootstrapped together** (`quadrant_bootstrap.csv`). In each of
1000 replicates every firm's families are resampled with replacement, and the four areas and the six
signals are recomputed from the same draw, so a family that lifts influence also lifts early impact.
Then the percentiles, both scores, the medians of that replicate and the quadrants. Sector references
stay fixed, as in the Step 3 bootstrap. The future windows at 2022 (2017-2022) lie inside the Step 3
window (2016-2022), so one draw feeds both. Check on PROD: without resampling the code gives the saved
scores of Steps 3 and 4 exactly (largest gap 0.000 on both).

Share of replicates in the observed quadrant, PROD, 5 Dec 2026:

| Stable (0.95 or more) | Fairly stable (0.75-0.94) | Uncertain (below 0.75) |
|---|---|---|
| Nestle, P&G, Teknor Apex, SKC (Leaders); BD, J&J (Challengers); Biotyx, Mitsubishi Chemical, Gunze, Lifetech, Ricoh (Niche players) | BASF, Kaneka, Eastman, Celanese (Leaders); L'Oreal (Visionary); LG Chem, Medtronic, CNRS (Niche players) | Kingfa 0.40, Huhtamaki 0.41, Toray 0.45, 3M 0.51, Sumitomo 0.54, Daicel 0.54, Kuraray 0.63, Bio-on 0.67, Novamont 0.68, Fujifilm 0.69, CJ CheilJedang 0.71, Furanix 0.72 |

1. **Two firms sit more often in another quadrant than in their own.** Kingfa, drawn as a Challenger,
   is a Niche player in 60% of the replicates; Toray, drawn as a Visionary, in 54%. Both are on a line.
2. **The Visionaries, one by one.** On the future side alone (Leaders plus Visionaries) Daicel is above
   the line in every replicate, Fujifilm in 97%, L'Oreal in 84%, Toray in 46%. Daicel's doubt is on the
   present side (Leader in 46%): its forward signal is certain, whether it is also strong today is not.
   L'Oreal and Fujifilm are the Visionaries most often in their quadrant (0.76, 0.69); Toray is not a
   Visionary the deck can rely on.
3. **Above the future line in every replicate**: Daicel, Eastman, Celanese, Nestle, P&G and Teknor
   Apex (SKC in 99%). Eastman and Celanese are only sometimes Visionaries (17%, 21%) because their
   present score sometimes falls below the line, not because their forward signal is in doubt.
4. **The client's field is stable**: BD a Challenger in 95% of the replicates, Biotyx, Gunze and
   Lifetech Niche players in 96-100%; Medtronic a Niche player in 75% (Challenger in 24%). J&J is a
   Challenger in every replicate.
5. 13 of the 30 firms keep their quadrant in 80% or more of the replicates, 6 in less than 60%. The
   quadrant is a reading aid: for Step 6 the firm's score and its share in the bootstrap carry the
   argument, not the label alone.

**Figure, colour by segment.** Instead of a second quadrant for the medical segment (five firms
cannot be split at a median, and the scores would turn into steps of 0.2), the main figure colours
each firm by its segment group: the group with most of its families in 2016-2022, families counted
once per group (`quadrant.segment_groups`). Four groups, three colours and grey, the most a bubble
chart can keep apart (palette checked for colour blindness): Medical resorbables, PLA and PHA,
Bio-based monomers, Packaging and natural polymers. The two tags that cut across materials
(`biodegradable_general`, `unspecified`) do not count.

A first version counted only three groups and ignored the monomers; the share of each firm's families
per segment showed that it coloured Furanix (100% monomers, PEF), SKC (80%) and Mitsubishi Chemical
(52%) by a minor group, so the monomers became a group. PLA and PHA stay together: C08L67/04, a code of
the PLA segment, covers every polyester of hydroxy acids, PHA compositions too (Kaneka, a PHA maker,
has 67% of its families there).

| Group | Firms |
|---|---|
| Medical resorbables | J&J, BD, Medtronic, Biotyx, Gunze, Lifetech |
| PLA and PHA | BASF, Teknor Apex, CJ CheilJedang, Sumitomo, Kaneka, Kuraray, Novamont, Eastman, Celanese, Kingfa, Bio-on, Fujifilm, 3M, CNRS, LG Chem, L'Oreal, Toray, Ricoh |
| Bio-based monomers | SKC, Furanix, Mitsubishi Chemical |
| Packaging and natural polymers | Nestle, P&G, Huhtamaki, Daicel |

Close calls, decided by the data: Eastman (PLA 52%, natural polymers 48%), Novamont (monomers 64%,
PLA 60%), BASF (PLA 51%, monomers 47%). Most of the sector works on hydroxy-acid polyesters, so green
dominates. For Step 6: 83% of L'Oreal's families and 40% of BD's are in the PHA segment (Tepha makes
P4HB, a PHA): a PHA portfolio outside medicine is one route to the materials of J&J's resorbables.
