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
- **x, completeness of vision**: the future score of Step 4. It is made of signals known today, and
  in the backtest it predicted growth better than past impact.
- **Lines**: the medians of the 30 target firms. A quadrant says where a firm stands against its
  peers, not against an absolute bar.
- **J&J**, the client, is a black diamond. It is a benchmark and does not move the lines.
- **Bubble size**: families in 2016-2022. **Bars**: the 90% bootstrap interval of the present score.
- **Orange**: the firm recommended in Step 6 (`quadrant.recommended`).

| Quadrant | Present | Future | Reading for the client |
|---|---|---|---|
| Leaders | high | high | strong today and still growing: acquisition targets, expensive |
| Challengers | high | low | strong portfolios that are slowing: licensing or a mature acquisition |
| Visionaries | low | high | small or young, with forward signals: partnership or an early stake |
| Niche players | low | low | narrow or fading portfolios |

## First run on PROD, 26 Nov 2026

Lines at future score 0.50 and present score 0.48 (medians of the 30 firms).

- **Leaders (12)**: Nestle, BASF, Teknor Apex (Danimer), P&G, SKC (Ecovance), CJ CheilJedang, Kaneka,
  Kuraray, Novamont, Huhtamaki, Eastman, Celanese.
- **Challengers (3)**: BD (Tepha, Bard), Sumitomo Chemical, Kingfa.
- **Visionaries (3)**: Daicel, Fujifilm, 3M.
- **Niche players (12)**: Bio-on, Medtronic, Furanix (Avantium), Biotyx, CNRS, LG Chem, Mitsubishi
  Chemical, L'Oreal, Toray, Gunze, Lifetech, Ricoh.

Bio-on is just under the present-score line: with the rounded scores of the preview it was a
Challenger, with the exact ones it is a Niche player. That is the caution below, in practice.
- **J&J** sits with the Challengers: the second-strongest portfolio today (0.71), little growth signal
  (0.29). That is the client's own reason to buy or partner.

## Cautions for the deck

- Firms near a line can change quadrant with a small change in either score: Kingfa, Bio-on and Daicel
  are within 0.02 of the present-score median. Name the quadrant together with the score.
- The future score ties past impact on the combined outcome and beats it only on growth
  (`docs/step4_future_score.md`): x reads as "growth potential", not as a forecast of quality.
- Medical resorbables, the client's field, are few and small (Medtronic, Biotyx, Gunze, Lifetech;
  BD as Tepha). A quadrant of that segment alone could be a second figure for Step 6.
