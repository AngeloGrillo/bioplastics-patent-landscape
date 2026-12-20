# Step 6 · Recommendation

Draft for the deck, to be validated by the team. Evidence: `src/07_recommend.py`
(`outputs/tables/recommendation_profile.csv`), run on PROD on 9 Dec 2026 with Steps 3-5 of the same day
(query v7, LLM filter with the majority labels, EP-only families international: 22 firms and J&J).
First draft by D'Ettorre on 5 Dec (query v6); numbers updated to v7 on 9 Dec, the recommendation unchanged.

## The client's position

J&J sits with the **Challengers**, in 92% of the 1,000 replicates of the joint bootstrap: a strong
portfolio today (present score 0.61, above the median of the 22 firms) but a weak signal in its newest
filings (future score 0.23). Of all 23 firms, its future score falls furthest below what its present
score predicts (-0.34; Gunze -0.30, BD -0.15). Its competence is narrow and deep: medical resorbables,
with a revealed technological advantage (RTA) of 12.4. It has no advantage in any other segment, and
none at all in PHA (polyhydroxyalkanoates made by fermentation).

Its closest competitor has already moved. **Becton Dickinson** bought Tepha in 2021, the maker of P4HB,
a resorbable PHA for sutures and meshes. BD is now specialised in both medical resorbables (RTA 7.6)
and PHA (RTA 8.2), with a present score of 0.65 (4th; top 5 in 70% of the bootstrap replicates).
J&J and BD cite each other's patents (7 and 16 citations): they compete for the same technology.

## The pick: Teknor Apex (Danimer Scientific's PHA business)

| | Teknor Apex | J&J |
|---|---|---|
| Quadrant | **Leader** (in all 1,000 replicates) | Challenger |
| Present score | 0.78 (2nd; top 5 in 96% of replicates) | 0.61 |
| Future score | **0.75 (2nd of 22, after Eastman)** | 0.23 |
| PHA specialisation (RTA) | **9.4** | none |
| Breadth | 29 CPC subclasses, 6 of 7 segments | 22 subclasses, 4 segments |
| Citation centrality | cited by 588 other applicants | |
| Persistence | 16 years with filings | 23 |
| Proximity to J&J (cosine) | 0.15: far | 1 |
| Complementarity | 100% of its families in segments where J&J has no advantage | |

Teknor Apex bought Danimer Scientific's assets and patents out of Chapter 11 in June 2025, for about
$19 million. Danimer runs on as a separate entity under its own name. Its newest filings carry one of
the two strongest forward signals of the sector. The 2025 price is a known reference for the value of
the assets, not evidence that Teknor Apex would sell cheaply today.

## Recommendation: partner now, with an option to acquire

**A strategic partnership with Teknor Apex for medical-grade PHA, with an option to buy the Danimer
business:**
- an exclusive field-of-use licence for medical devices;
- co-development of a medical-grade resin;
- a supply agreement;
- a minority stake with a call option to buy the Danimer business on a valuation formula agreed now
  (a right of first refusal alone would set neither the timing nor the price).

Why partner and not acquire outright (Teece, 1986):
- **J&J could not absorb the business yet.** Proximity is 0.15: Danimer's competences (fermentation,
  polymer production) are far from J&J's (device design, clinical and regulatory). Absorptive capacity
  is low (Cohen & Levinthal, 1990).
- **J&J already holds the complementary assets PHA needs to reach patients:** clinical evidence,
  regulatory approval, the Ethicon and DePuy Synthes sales channels. With those, J&J captures much of
  the value through a contract, without owning the plant.
- **The know-how J&J needs is tacit (lecture of 28 Oct).** A licence transfers the codified knowledge in
  the patents; fermentation and processing know-how moves only with people working together, hence
  co-development and not a licence alone.
- **The owner bought it in mid-2025 and keeps it separate:** an outright purchase now is unlikely and
  would be priced up. An option keeps the acquisition open once medical-grade PHA is proven.

## Three arguments, from the data

1. **It is strong on both axes, and the most stable Leader.** Present score 0.78, 2nd of 22 (top 5 in
   96% of the bootstrap replicates); future score 0.75, 2nd after Eastman. It is a Leader in all 1,000
   replicates of the joint bootstrap (both scores resampled together, Step 5), the only firm that is;
   Nestlé (99.8%) and SKC (99.4%) are close behind. Its future score is 0.08 above what its present
   score predicts.
   In the backtest the future score ranks the firms whose new filings will be cited: it beats size and
   trend there and ties past impact, and added to past impact it improves on it
   (`docs/step4_future_score.md`). Read x as the value of new filings, not as a growth forecast
   (`docs/step5_quadrant.md`).
2. **Its competence is hard to imitate.** It is specialised in PHA (RTA 9.4), broad (29 subclasses,
   6 of 7 segments), cited by 588 other applicants and filing for 16 years. Patel & Pavitt (1997):
   specialisation that persists is the signature of a core competence.
3. **It brings what J&J lacks, PHA, where J&J's own segment shrinks and its competitor already moved.**
   - Medical resorbables, J&J's one specialisation, decline: -6.3% a year since 2016, -6.1% outside
     China (Step 1); outside China every medical CPC group but 3D-printed products shrinks, implant
     materials (A61L31) by 13.8% a year and sutures (A61L17) by 12.6% (Step 2); the resorbable
     implants topic, which J&J leads, shrinks 6.3% a year outside China. PHA grows: +7.0% a year,
     +19.1% outside China; the PHA topic +18.5% outside China (Step 2).
   - All of Teknor Apex's families sit in segments where J&J has no advantage (complementarity 100%),
     and J&J has none in PHA.
   - It brings PHA, not medical PHA: it has no families in medical resorbables, and no other PHA
     specialist has an advantage there except BD, J&J's competitor (CJ CheilJedang, Bio-on and
     L'Oréal no families, Kaneka RTA 0.1). Turning its PHA into a grade cleared for implants is J&J's part
     (clinical, regulatory), hence co-development and not a supply contract alone (risk 1).
   - BD has PHA through Tepha. Without its own access to PHA, J&J's leadership in resorbables rests on
     older materials (PLA, PGA, PDO) in a shrinking segment.

## Two risks

1. **Freedom to operate in medical PHA.** BD and Tepha hold the medical PHA (P4HB) patents.
   - J&J and BD cite each other: their claims overlap.
   - Danimer's portfolio is in packaging and general PHA (no RTA in medical resorbables), so a
     medical-grade resin has to be developed and cleared around Tepha's claims.
   - In chemistry and pharma, patent suits are mostly between competitors (Ascione, 2026, lecture of
     19 Oct, citing Fusco & Sterzi, 2024, Darts-IP data), and BD
     is J&J's direct competitor.
   - Mitigation: a freedom-to-operate opinion on Tepha's P4HB family before any exclusive licence,
     starting with the offices where the Tepha families are filed; focus on PHA grades that are not
     P4HB (P3HB-co-HHx).
2. **Commercial and valuation risk.**
   - Danimer went bankrupt in 2025: its patents are strong, its business model was not.
   - The partnership depends on one supplier whose owner is a private compounder, and scaling
     medical-grade production may take years.
   - PHA is the most concentrated segment of the sector (the four largest hold 27.7% of its families
     outside China, Step 2): few sources, so dependency cuts both ways.
   - Valuation is not pricing (lecture of 4 Nov): the $19 million came from a distressed sale in a
     thin market, so it is likely a floor for the value of the assets, not a price J&J could pay today.
   - Mitigation: milestones in the contract; the call option on a valuation formula agreed now, by
     the income method on the co-development milestones; in the licence, performance clauses,
     minimum royalties and a right to terminate (lecture of 19 Oct); and a second source. CJ CheilJedang is a Leader with an even higher PHA specialisation (RTA 11.9);
     Kaneka has 7.7.

## Alternatives considered

| Firm | Quadrant (present, future) | Why not the pick |
|---|---|---|
| Eastman | Leader (0.53, 0.79) | the highest future score and the most forward signal beyond its present (+0.28), but its strength is natural polymers (cellulose esters, RTA 9.4), with a weak advantage in PHA (RTA 1.3), none in medicine, and a proximity to J&J of 0.08, the lowest of the Leaders after Nestlé (0.03): it does not bring PHA |
| Daicel | Leader (0.49, 0.74) | the same profile (natural polymers, cellulose acetate, RTA 11.1), and on the line between Leaders and Visionaries (51% of replicates) |
| Nestlé, SKC, BASF, Novamont | Leaders (Nestlé 0.80, 0.68; SKC 0.69, 0.70; BASF 0.56, 0.55; Novamont 0.49, 0.52) | packaging and monomer specialists: packaging (Nestlé RTA 8.5, Novamont 5.0) and bio-sourced monomers (SKC 7.3, Novamont 6.0, BASF 5.4). In PHA they are weaker than Teknor Apex (Nestlé 5.6, Novamont 4.7, BASF 1.2, SKC 1.0, against 9.4) and none has an advantage in medical resorbables (BASF 0.4). Nestlé is a brand owner that buys packaging, and its verdict depends on the wording of the LLM prompt (69% bioplastics); BASF and Novamont sit on the line (Leaders in 58% and 56% of the replicates) |
| CJ CheilJedang | Leader (0.62, 0.56) | strongest PHA specialist among the Leaders (RTA 11.9), but a large Korean conglomerate: a second-source supplier, not a target |
| Kaneka | Leader (0.64, 0.51) | PHBH (RTA 7.7), largest international portfolio; a Japanese chemical group, partner at most; a Leader in 77% of replicates |
| Evonik | Niche player (0.41, 0.31) | the materials supplier closest to J&J's field (medical resorbables RTA 8.2, proximity 0.25), but a weak forward signal and only 61% of its families are bioplastics: it would add more of what J&J has |
| Gunze | Niche player (0.36, 0.11) | the closest medical specialist (RTA 11.2; 9 and 19 citations with J&J), but the weakest forward signal (0.11): it would add more of what J&J has |
| Bio-on | Challenger (0.50, 0.27) | PHA specialist (RTA 15.7), but the company failed in 2019 |
| Becton Dickinson | Challenger (0.65, 0.43) | owns Tepha; J&J's competitor, not a target |
| Fujifilm, Toray | Visionaries (Fujifilm 0.36, 0.63; Toray 0.28, 0.54) | the quadrant's box for a partnership or an early stake, but neither brings PHA as Teknor Apex does. Fujifilm's strength is natural polymers (RTA 7.6; PHA 3.9) and only 63% of its families are bioplastics. Toray is spread thin (no RTA above 2.2), with a weak medical advantage (1.8) and citations with J&J both ways (3 and 5), and it is a Niche player in 22% of the replicates (Fujifilm a Visionary in 87%). Both are large Japanese groups, not young firms |
| L'Oréal | Niche player (0.39, 0.50) | more specialised in PHA than Teknor Apex (RTA 13.6 against 9.4), but on 24 families, with no advantage in any other segment; a cosmetics brand owner, a buyer of materials rather than a supplier; proximity to J&J 0.01; a Visionary in 27% of the replicates |
| Chinese universities and academies (CAS first) | not scored (not targets) | 10 of the 15 largest applicants (Step 2). Like non-practising entities, universities earn through licences and spin-offs, not by making the material (lecture of 19 Oct): the route to them is a licence, not a deal |
| Ultra V, 206 Ortho, Axogen | not on the quadrant | emerging medical players (Step 2), 4 to 7 families in 2020-2022: too small to score; worth a watch list |

Medtronic, Biotyx and Lifetech, alternatives in the draft of 5 Dec, are no longer among the firms with
query v7.

## The client's three questions

1. **How is the sector doing?** It grows 4.3% a year since 2016 (log-linear trend). China, two thirds
   of the families, is nearly flat (+1.7%); the rest of the world grows 11.3% a year. Five firms lead
   today: Nestlé, Teknor Apex, SKC, BD and Kaneka (Step 3).
2. **Which segments grow, which fade?**
   - Growing: bio-packaging (+36.0% a year, +61.2% in China, +18.5% outside China; v7 counts the
     packaging families that name a bioplastic, and the jump from v6, +23.2%, comes from China:
     outside China v6 had +19.1%, Step 1), bio-sourced monomers (+12.3%, +25.6% outside China),
     natural polymers (+7.4%, +27.5% outside China) and PHA (+7.0%, +19.1% outside China).
   - Mature: PLA (+2.9%).
   - Fading: medical resorbables (-6.3%, -6.1% outside China), where J&J is strong and BD has added
     PHA (Steps 1-2).
3. **Who are the emerging players to buy or partner with?** Teknor Apex (Danimer), as a partner with
   an option to acquire; CJ CheilJedang and Kaneka as second sources (Steps 4-6). These are established
   firms: none of the emerging players of Step 2 is among the 22 firms scored. For a watch list: Ultra V,
   206 Ortho and Axogen in medical resorbables (4 to 7 families in 2020-2022); outside China LX Hausys
   and SK TBMGeostone; Wanhua Chemical, the largest by far (PLA, lactide and FDCA) (Step 2).

Sources on the Danimer sale: SpecialChem and Plastics News (June 2025); SC&H Capital (adviser to
Teknor Apex). Steps 1-2 numbers from the final run of 9 Dec 2026 on query v7 (topics frozen the same
day; `docs/step1_landscape.md`, `docs/step2_competition.md`).
