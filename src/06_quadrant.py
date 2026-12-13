"""Step 5 · Magic Quadrant: present score (y) against future score (x). Run after 04 and 05.

    python src/06_quadrant.py     # -> outputs/figures/quadrant.png, outputs/tables/quadrant.csv

Gartner's Magic Quadrant places vendors on ability to execute and completeness of vision; here the
two axes are patent indicators, in the tradition of patent portfolio matrices (Brockhoff, 1992;
Ernst, 1998):
- y, ability to execute: the present score of Step 3 (influence, volume, success, globalisation);
- x, completeness of vision: the future score of Step 4, built from the newest filings; in the
  backtest it ranks the firms whose new filings will be cited (value), beats size and trend there
  and ties past impact. It does not beat trend on firm growth, so x is not a growth forecast.

The lines between quadrants are the medians of the target firms (`quadrant.split`), so a quadrant
says where a firm stands against its peers, not against an absolute bar. J&J, the client, is drawn
as a benchmark (diamond, with dotted lines at its scores) and does not move the lines. Bubble size =
families in the Step 3 window; colour = segment group (`quadrant.segment_groups`); hollow = on the line
(`quadrant.stable_share`); square = a competitor of the client; bars = 90% bootstrap intervals.
`quadrant_pitch.png` names only `quadrant.pitch_labels`.

    Leaders        high present, high future
    Challengers    high present, low future
    Visionaries    low present, high future
    Niche players  low present, low future

The two axes can agree: two Step 4 signals measure what two Step 3 areas measure, on overlapping
families (early impact and influence, global intent and globalisation); `main` prints how much.
x is kept as validated in Step 4; `vision_beyond_present` says how far a firm's future score is
above the one its present score predicts, the information the diagonal hides.

`quadrant_bootstrap` (`quadrant.bootstrap` replicates; needs the data, so run on TIP): each firm's
families are resampled once per replicate and both scores are recomputed from the same draw, so a
family that lifts influence also lifts early impact. The lines are the medians of each replicate.
Output: `quadrant_bootstrap.csv`, the share of replicates each firm spends in each quadrant.
"""

import importlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import FIGURES_DIR, TABLES_DIR, ensure_dirs, load_config

present = importlib.import_module("04_present_score")
future = importlib.import_module("05_future_score")

QUADRANTS = {(True, True): "Leaders", (True, False): "Challengers",
             (False, True): "Visionaries", (False, False): "Niche players"}
COLOURS = {"Leaders": "#2a78d6", "Challengers": "#1baf7a", "Visionaries": "#6250d6", "Niche players": "#b4b3ad"}
ACRONYMS = {"BASF", "CNRS", "SKC", "LG", "CJ", "BD", "3M", "DSM", "DIC", "KRICT"}
RECOMMENDED, CLIENT, INK, MUTED = "#eb6834", "#0b0b0b", "#0b0b0b", "#52514e"
SEGMENT_COLOURS = ["#257de0", "#008a17", "#ee7fac"]   # three colours at most on a bubble chart (validated all-pairs,
OTHER = "#b4b3ad"                                      # colour-blind safe), a fourth group in grey; no orange: it
                                                       # marks the Step 6 firm


def load_scores(tables_dir=TABLES_DIR):
    """Present and future score of the Step 3 firms, one row each, with the bootstrap interval if saved."""
    present = pd.read_csv(tables_dir / "present_score.csv", index_col=0)
    future = pd.read_csv(tables_dir / "future_score.csv", index_col=0)
    df = present[["is_client", "type", "country", "families", "present_score", "selected_by"]].join(
        future[["future_score", "signals_scored"]], how="inner")
    boot = tables_dir / "present_score_bootstrap.csv"
    if boot.exists():
        df = df.join(pd.read_csv(boot, index_col=0)[["score_p05", "score_p95"]])
    return df


def label(name, names):
    """Short label for the figure: the configured one, else the name in title case, at most 22 characters."""
    if name in names:
        return names[name]
    text = " ".join(w if w in ACRONYMS else w.capitalize() for w in str(name).split())
    return text if len(text) <= 22 else text[:21] + "…"


def place(df, cfg):
    """Quadrant of every firm, from the median of the targets on each axis. Returns (table, x line, y line)."""
    q = cfg["quadrant"]
    targets = df[~df["is_client"].astype(bool)]
    if q.get("split", "median") != "median":
        raise ValueError("quadrant.split: only 'median' is implemented")
    x0, y0 = targets["future_score"].median(), targets["present_score"].median()
    out = df.copy()
    out["quadrant"] = [QUADRANTS[(p >= y0, f >= x0)] for p, f in zip(out["present_score"], out["future_score"])]
    out["label"] = [label(n, q.get("names") or {}) for n in out.index]
    out["recommended"] = out.index == q.get("recommended")
    return out, x0, y0


def vision_beyond_present(table):
    """Future score minus the one expected from the present score: residual of a least squares line
    fitted on the targets (the client gets the same line). Above 0: more forward signal than firms
    equally strong today."""
    t = table[~table["is_client"].astype(bool)]
    slope, intercept = np.polyfit(t["present_score"], t["future_score"], 1)
    return (table["future_score"] - (intercept + slope * table["present_score"])).round(3)


def axes_agreement(table):
    """Do the two axes measure the same thing? Over the targets: Spearman of present and future score,
    and the firms in each quadrant against the count expected if the axes were independent (the product
    of the shares above each line). Many firms on the diagonal and empty off-diagonal quadrants mean the
    figure is closer to one ranking than to two."""
    t = table[~table["is_client"].astype(bool)]
    rho = t["present_score"].rank().corr(t["future_score"].rank())          # Pearson on ranks = Spearman
    hi_y = t["quadrant"].isin(["Leaders", "Challengers"]).mean()
    hi_x = t["quadrant"].isin(["Leaders", "Visionaries"]).mean()
    share = {"Leaders": hi_y * hi_x, "Challengers": hi_y * (1 - hi_x),
             "Visionaries": (1 - hi_y) * hi_x, "Niche players": (1 - hi_y) * (1 - hi_x)}
    counts = pd.DataFrame({"firms": t["quadrant"].value_counts().reindex(list(share), fill_value=0),
                           "if_independent": pd.Series(share) * len(t)})
    return rho, counts


def signal_overlap(tables_dir=TABLES_DIR):
    """Spearman, over the targets, of each Step 4 signal with each Step 3 area (both as percentiles):
    which ingredients of x repeat an ingredient of y."""
    present = pd.read_csv(tables_dir / "present_score.csv", index_col=0)
    future = pd.read_csv(tables_dir / "future_score.csv", index_col=0)
    areas = [c for c in present.columns if c.endswith("_pct")]
    signals = [c for c in future.columns if c.endswith("_pct")]
    df = present.loc[~present["is_client"].astype(bool), areas].join(future[signals], how="inner")
    out = pd.DataFrame({a: [df[s].rank().corr(df[a].rank()) for s in signals] for a in areas}, index=signals)
    out.index = [s.removesuffix("_pct") for s in out.index]
    out.columns = [a.removesuffix("_pct") for a in out.columns]
    return out.round(2)


def joint_rows(firms, data, cfg, flags):
    """One row per (firm, family) feeding either score: the Step 3 families of the window and the Step 4
    families of the signal windows at T, with the inputs of both (NaN where a family feeds only one)."""
    T = cfg["years"]["last_complete"]
    f = cfg["future_score"]
    first = min(T - 2 * f["recent_years"] + 1, T - f["early_window"] - 2, T - 3)   # earliest signal window
    pres = present.firm_family_table(firms, data["applicants"], present.window_families(data["families"], cfg),
                                     data["cpc"], cfg)
    fut = future.family_values_at(T, future.firm_rows(data["applicants"], cfg), data["families"], data["cpc"],
                                  flags, data["forward_citations"], cfg)
    fut = fut[fut["applicant"].isin(firms.index) & fut["year"].ge(first)]
    rows = pres.merge(fut, on=["applicant", "docdb_family_id"], how="outer", suffixes=("", "_future"))
    rows["in_present"] = rows["share"].notna()
    rows["in_future"] = rows["share_future"].notna()
    return rows


PRESENT_COLS = ["influence", "share", "is_granted", "n_offices", "eligible"]
FUTURE_COLS = ["year", "share_future", "novel", "originality", "early", "global", "hot", "science"]


def scores_of(values_p, values_f, is_target, cfg):
    """Present and future score of every firm from raw areas and raw signals: percentiles among the
    targets, weighted mean of the available ones, rounded as in Steps 3 and 4."""
    out = []
    for values, weights in ((values_p, [cfg["present_score"]["weights"][a] for a in present.AREAS]),
                            (values_f, [cfg["future_score"]["weights"][s] for s in future.SIGNALS])):
        pct = present.percentile_matrix(values, is_target)
        w = np.array(weights, dtype=float)
        avail = (~np.isnan(pct) * w).sum(axis=1)
        out.append(np.round(np.where(avail > 0, (np.nan_to_num(pct) * w).sum(axis=1) / np.where(avail > 0, avail, 1),
                                     np.nan), 3))
    return out


def quadrant_bootstrap(firms, data, cfg, flags, n=1000, seed=31):
    """Share of replicates each firm spends in each quadrant, both scores resampled together.

    In each replicate every firm (the client too) draws as many rows of `joint_rows` as it has, with
    replacement; the four areas and the six signals are recomputed from the rows drawn, then the
    percentiles, both scores, the medians of the targets and the quadrants. Sector references stay
    fixed, as in the Step 3 bootstrap. Also returns the replay without resampling, which must give the
    scores of present_score.csv and future_score.csv.
    """
    T = cfg["years"]["last_complete"]
    rows = joint_rows(firms, data, cfg, flags)
    n_sector = len(present.window_families(data["families"], cfg))
    names = list(firms.index)
    is_target = ~firms["is_client"].astype(bool).to_numpy()
    by_firm = {}
    for firm in names:
        g = rows[rows["applicant"].eq(firm)]
        d = {c: g[c].to_numpy(dtype=float) for c in PRESENT_COLS + FUTURE_COLS}
        d["eligible"] = g["eligible"].fillna(False).to_numpy(dtype=bool)
        d["in_present"], d["in_future"] = g["in_present"].to_numpy(), g["in_future"].to_numpy()
        by_firm[firm] = d

    def draw(pick):
        values_p = np.full((len(names), len(present.AREAS)), np.nan)
        values_f = np.full((len(names), len(future.SIGNALS)), np.nan)
        for i, firm in enumerate(names):
            d = by_firm[firm]
            k = pick(len(d["year"]))
            mp, mf = d["in_present"][k], d["in_future"][k]
            if mp.any():
                values_p[i] = present.areas_of({c: d[c][k][mp] for c in PRESENT_COLS}, n_sector)
            sample = {c: d[c][k][mf] for c in FUTURE_COLS}
            sample["share"] = sample.pop("share_future")
            values_f[i] = future.signals_of(sample, T, cfg)
        return scores_of(values_p, values_f, is_target, cfg)

    replay = pd.DataFrame(dict(zip(("present_score", "future_score"), draw(np.arange))), index=names)
    rng = np.random.default_rng(seed)
    quads = np.empty((n, len(names)), dtype=object)
    p_all, f_all = np.empty((n, len(names))), np.empty((n, len(names)))
    for b in range(n):
        p, f = draw(lambda m: rng.integers(0, m, m))
        y0, x0 = np.nanmedian(p[is_target]), np.nanmedian(f[is_target])
        quads[b] = [QUADRANTS[(pi >= y0, fi >= x0)] for pi, fi in zip(p, f)]
        p_all[b], f_all[b] = p, f
    out = pd.DataFrame({q: (quads == q).mean(axis=0) for q in QUADRANTS.values()}, index=names)
    for col, arr in (("present", p_all), ("future", f_all)):
        out[f"{col}_p05"], out[f"{col}_p95"] = np.nanpercentile(arr, 5, axis=0), np.nanpercentile(arr, 95, axis=0)
    out.index.name = "applicant"
    return out, replay


def label_positions(table, xlim, ylim, sizes=None, axes_pts=(650, 480), font=7.5, bubbles=None):
    """Label anchors that do not overlap each other or any bubble: each label tries the right of its
    bubble, then the left, moving down and up in small steps until its box is free; if no place is free
    it stays at the right. Boxes are estimated from the text length and the font size. `bubbles`: the
    firms drawn (default: those labelled), with `sizes` in points squared as in scatter."""
    px, py = (xlim[1] - xlim[0]) / axes_pts[0], (ylim[1] - ylim[0]) / axes_pts[1]   # one point, in data units
    w_unit, h = px * font * 0.55, py * font * 1.3
    gap = px * 3
    radius = lambda name: (sizes[name] ** 0.5 / 2 if sizes is not None else 4) * 1.1     # a little margin
    bubbles = table if bubbles is None else bubbles
    obstacles = [(r["future_score"] - radius(n) * px, r["present_score"] - radius(n) * py,
                  2 * radius(n) * px, 2 * radius(n) * py) for n, r in bubbles.iterrows()]
    free = lambda x, y, w: all(x + w < a or a + wa < x or y + h / 2 < b or b + ha < y - h / 2
                               for a, b, wa, ha in obstacles)
    out = {}
    for name, r in table.sort_values("present_score", ascending=False).iterrows():
        width = len(r["label"]) * w_unit
        right = r["future_score"] + radius(name) * px + gap
        left = r["future_score"] - radius(name) * px - gap - width
        spot = None
        for k in [0] + [s * i for i in range(1, 14) for s in (-1, 1)]:
            y = r["present_score"] + k * h * 0.5
            for x in (right, left):
                if xlim[0] <= x and x + width <= xlim[1] and free(x, y, width):
                    spot = (x, y)
                    break
            if spot:
                break
        spot = spot or (right, r["present_score"])
        obstacles.append((spot[0], spot[1] - h / 2, width, h))
        out[name] = spot
    return out


def firm_segments(firms, applicants, families, segments, cfg):
    """Segment group of each firm: the group (`quadrant.segment_groups`) holding most of its families in the
    Step 3 window, families counted once per group; "Other" if none of its families is in a listed group.
    Also the share of the firm's families in each group."""
    groups = cfg["quadrant"]["segment_groups"]
    fam = present.window_families(families, cfg)
    rows = applicants.loc[applicants["applicant"].isin(firms.index)
                          & applicants["docdb_family_id"].isin(fam["docdb_family_id"]),
                          ["applicant", "docdb_family_id"]].drop_duplicates()
    seg = segments[["docdb_family_id", "segment"]].drop_duplicates()
    seg = seg.assign(group=seg["segment"].map(groups)).dropna(subset=["group"])
    member = rows.merge(seg[["docdb_family_id", "group"]].drop_duplicates(), on="docdb_family_id")
    order = list(dict.fromkeys(groups.values()))
    counts = member.groupby(["applicant", "group"]).size().unstack(fill_value=0).reindex(
        index=firms.index, columns=order, fill_value=0)
    out = counts.div(rows.groupby("applicant").size().reindex(firms.index), axis=0).round(3)
    out.columns = [f"share_{c.lower().replace(' ', '_')}" for c in out.columns]
    out.insert(0, "segment", counts.idxmax(axis=1).where(counts.sum(axis=1) > 0, "Other"))
    return out


def plot(table, x0, y0, cfg, path, labelled=None, bars=True):
    """The Magic Quadrant. Colour = segment group (if `segment` is in the table, else the quadrant); hollow =
    on the line (in its quadrant in fewer than `quadrant.stable_share` of the bootstrap replicates); square =
    a competitor of the client; bars = 90% bootstrap intervals; dotted lines = the client's own scores.
    `labelled`: the firms to name (None = all; the client and the recommended firm are always named);
    `bars`: draw the intervals (off for the pitch figure, where the hollow bubbles carry the doubt)."""
    q = cfg["quadrant"]
    fig, ax = plt.subplots(figsize=(10, 8))
    is_client = table["is_client"].astype(bool)
    firms = table[~is_client]
    ybar = ("present_p05", "present_p95") if "present_p05" in table else ("score_p05", "score_p95")
    xs = pd.concat([table["future_score"], table.get("future_p05", table["future_score"]),
                    table.get("future_p95", table["future_score"])])
    ys = pd.concat([table["present_score"], table.get(ybar[0], table["present_score"]),
                    table.get(ybar[1], table["present_score"])])
    pad = 0.04
    xlim = (max(0.0, xs.min() - pad), min(1.0, xs.max() + 2.5 * pad))
    ylim = (max(0.0, ys.min() - pad), min(1.0, ys.max() + pad))

    ax.axvline(x0, color=MUTED, linewidth=0.8, linestyle="--", zorder=1)
    ax.axhline(y0, color=MUTED, linewidth=0.8, linestyle="--", zorder=1)
    for _, r in table[is_client].iterrows():                 # the client's scores, for comparison
        ax.axvline(r["future_score"], color=CLIENT, linewidth=0.7, linestyle=":", alpha=0.6, zorder=1)
        ax.axhline(r["present_score"], color=CLIENT, linewidth=0.7, linestyle=":", alpha=0.6, zorder=1)
    for text, (x, y, ha, va) in {"Challengers": (0.01, 0.99, "left", "top"), "Leaders": (0.99, 0.99, "right", "top"),
                                 "Niche players": (0.01, 0.01, "left", "bottom"),
                                 "Visionaries": (0.99, 0.01, "right", "bottom")}.items():
        ax.text(x, y, text.upper(), ha=ha, va=va, fontsize=10, color=MUTED, fontweight="bold", transform=ax.transAxes)

    bar = dict(color="#d8d7d2", linewidth=1, zorder=2)
    if bars and set(ybar) <= set(table.columns):
        ax.vlines(firms["future_score"], firms[ybar[0]], firms[ybar[1]], **bar)
    if bars and {"future_p05", "future_p95"} <= set(table.columns):
        ax.hlines(firms["present_score"], firms["future_p05"], firms["future_p95"], **bar)

    size = 30 + 900 * table["families"] / table["families"].max()
    groups = list(dict.fromkeys((q.get("segment_groups") or {}).values()))
    if len(groups) > len(SEGMENT_COLOURS) + 1:
        raise ValueError("quadrant.segment_groups: at most four groups (three colours and grey)")
    palette = {**dict(zip(groups, SEGMENT_COLOURS + [OTHER])), "Other": OTHER}
    if "segment" in table:
        colour = table["segment"].map(palette).fillna(OTHER)
    else:
        colour = table["quadrant"].map(COLOURS)
    stable = table["same_quadrant"].ge(q.get("stable_share", 0.75)) if "same_quadrant" in table \
        else pd.Series(True, index=table.index)
    competitor = table.index.isin(q.get("competitors") or [])
    for solid in (True, False):
        for square in (False, True):
            part = firms[(stable[firms.index] == solid) & (competitor[~is_client.to_numpy()] == square)]
            if not len(part):
                continue
            c = colour[part.index].tolist()
            ax.scatter(part["future_score"], part["present_score"], s=size[part.index], marker="s" if square else "o",
                       facecolors=c if solid else "white", edgecolors="white" if solid else c,
                       linewidths=0.8 if solid else 1.8, alpha=0.85, zorder=3)
    rec = table[table["recommended"]]
    if len(rec):
        ax.scatter(rec["future_score"], rec["present_score"], s=size[rec.index] * 1.6, facecolors="none",
                   edgecolors=RECOMMENDED, linewidths=2.5, zorder=4)
    ax.scatter(table.loc[is_client, "future_score"], table.loc[is_client, "present_score"], marker="D", s=70,
               c=CLIENT, zorder=4)

    n_signals = len(future.scored_signals(cfg["future_score"]["weights"]))   # fewer: the label gets a *
    shown = table if labelled is None else table[table.index.isin(labelled) | is_client | table["recommended"]]
    shown = shown.assign(label=[l + ("*" if s < n_signals else "") for l, s in
                                zip(shown["label"], shown.get("signals_scored", pd.Series(n_signals, index=shown.index)))])
    sizes = size.where(~is_client, 70)
    for name, (x, y) in label_positions(shown, xlim, ylim, sizes, axes_pts=(640, 430), bubbles=table).items():
        r = shown.loc[name]
        ink = RECOMMENDED if r["recommended"] else INK
        ax.text(x, y, r["label"], fontsize=7.5, color=ink, va="center", zorder=5,
                fontweight="bold" if r["recommended"] or r["is_client"] else "normal")
        if abs(y - r["present_score"]) > 1e-9:          # moved: a thin leader line back to the bubble
            end = x if x > r["future_score"] else x + len(r["label"]) * (xlim[1] - xlim[0]) / 640 * 7.5 * 0.55
            ax.plot([r["future_score"], end], [r["present_score"], y], color="#d8d7d2", linewidth=0.6, zorder=2)

    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_xlabel("Future score · completeness of vision (Step 4) →", color=MUTED)
    ax.set_ylabel("Present score · ability to execute (Step 3) →", color=MUTED)
    years = f"{cfg['present_score']['first_year']}-{cfg['years']['last_complete']}"
    ax.set_title(f"{cfg['sector']}: Magic Quadrant of the patent portfolios ({years})", loc="left",
                 fontsize=12, color=INK, pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED)

    from matplotlib.lines import Line2D
    dot = lambda **k: Line2D([], [], linestyle="none", markersize=8, **k)
    shown_groups = [g for g in groups + ["Other"] if "segment" in table and table["segment"].eq(g).any()]
    handles = [dot(marker="o", markerfacecolor=palette[g], markeredgecolor="white", label=g) for g in shown_groups]
    if "same_quadrant" in table:
        handles.append(dot(marker="o", markerfacecolor="white", markeredgecolor=MUTED, markeredgewidth=1.5,
                           label=f"on the line: in its quadrant in < {q.get('stable_share', 0.75):.0%} of replicates"))
    if competitor.any():
        handles.append(dot(marker="s", markerfacecolor=MUTED, markeredgecolor="white", label="competitor of the client"))
    handles.append(dot(marker="D", markerfacecolor=CLIENT, markeredgecolor=CLIENT, label="the client (benchmark)"))
    if len(rec):
        handles.append(dot(marker="o", markerfacecolor="none", markeredgecolor=RECOMMENDED, markeredgewidth=2,
                           label="recommended (Step 6)"))
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 0.035))
    few = "; * = scored on fewer than all six Step 4 signals" if shown["label"].str.endswith("*").any() else ""
    drawn = "; bars = 90% bootstrap intervals" if bars and "future_p05" in table else ""
    fig.text(0.01, 0.01, f"Bubble size = families {years}{drawn}; dashed lines = medians of the {len(firms)} firms; "
             f"dotted lines = the client's scores{few}.", fontsize=7, color=MUTED)
    fig.tight_layout(rect=(0, 0.09, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    cfg = load_config()
    q = cfg["quadrant"]
    table, x0, y0 = place(load_scores(), cfg)
    table["vision_beyond_present"] = vision_beyond_present(table)
    data = future.load(cfg)
    # sector-wide flags on all families, as in Step 4; the firms' families as Steps 3 and 4 scored them
    flags = {"novel": future.novel_families(data["cpc"], data["families"]),
             "global": future.global_families(data["offices"], data["families"])}
    data["families"], _ = present.llm_filtered(data["families"], cfg)
    data["segments"] = present.load_processed(cfg, ("segments",))["segments"]
    seg = firm_segments(table, data["applicants"], data["families"], data["segments"], cfg)
    table = table.join(seg)
    ensure_dirs()
    print(f"Step 5 | {cfg['sector']} | {(~table['is_client'].astype(bool)).sum()} firms | "
          f"lines at future {x0:.2f}, present {y0:.2f} (medians)")
    for quad in ("Leaders", "Challengers", "Visionaries", "Niche players"):
        part = table[table["quadrant"].eq(quad) & ~table["is_client"].astype(bool)].sort_values(
            "present_score", ascending=False)
        print(f"{quad:<14} {len(part):>2}: " + ", ".join(part["label"]))
    left_out = pd.read_csv(TABLES_DIR / "present_score.csv", index_col=0)
    if "llm_verdict" in left_out:
        print("flagged by the LLM check (fewer than 70% bioplastics): "
              + (", ".join(table.index[table.index.isin(left_out.index[left_out["llm_verdict"].eq("flagged")])]) or "none"))
    for name, r in table[table["is_client"].astype(bool)].iterrows():
        print(f"client         {r['label']}: present {r['present_score']:.2f}, future {r['future_score']:.2f} "
              f"-> {r['quadrant']}")
    rho, counts = axes_agreement(table)
    print(f"\naxes: Spearman of present and future score over the targets {rho:.2f}; firms per quadrant, "
          "against the count if the axes were independent:")
    print(counts.round(1).to_string())
    print("\nSpearman of each Step 4 signal with each Step 3 area (targets, percentiles):")
    print(signal_overlap().to_string())
    print("\nfuture score beyond what the present score predicts (residual, targets and client):")
    beyond = table.sort_values("vision_beyond_present", ascending=False)
    print(beyond[["label", "quadrant", "present_score", "future_score", "vision_beyond_present"]]
          .to_string(index=False))
    print("\nsegment group of each firm (the group with most of its families in the Step 3 window):")
    for group, part in table.groupby("segment"):
        print(f"{group:<32} " + ", ".join(part.sort_values("present_score", ascending=False)["label"]))
    if q.get("bootstrap", 0):
        boot, replay = quadrant_bootstrap(table, data, cfg, flags, n=q["bootstrap"], seed=q.get("seed", 31))
        gap = (replay - table[["present_score", "future_score"]]).abs().max()
        print(f"\nbootstrap replay without resampling, largest gap to the saved scores: present "
              f"{gap['present_score']:.3f}, future {gap['future_score']:.3f} (0.000 expected)")
        boot.insert(0, "quadrant", table["quadrant"])
        boot.insert(0, "label", table["label"])
        boot["same_quadrant"] = [boot.loc[i, quad] for i, quad in boot["quadrant"].items()]
        boot.round(3).to_csv(TABLES_DIR / "quadrant_bootstrap.csv")
        print(f"share of {q['bootstrap']} replicates in each quadrant (families resampled, both scores together), "
              "least stable first:")
        cols = ["label", "quadrant", "same_quadrant", *QUADRANTS.values()]
        print(boot.sort_values("same_quadrant")[cols].round(2).to_string(index=False))
        table = table.join(boot[["same_quadrant", "present_p05", "present_p95", "future_p05", "future_p95"]])
    cols = ["label", "quadrant", "present_score", "future_score", "vision_beyond_present", "families", "country",
            "type", "segment", *[c for c in table if c.startswith("share_")], "recommended"]
    table[cols].sort_values(["quadrant", "present_score"], ascending=[True, False]).to_csv(TABLES_DIR / "quadrant.csv")
    plot(table, x0, y0, cfg, FIGURES_DIR / "quadrant.png")
    figures = [f"{FIGURES_DIR}/quadrant.png"]
    if q.get("pitch_labels"):
        plot(table, x0, y0, cfg, FIGURES_DIR / "quadrant_pitch.png", labelled=q["pitch_labels"], bars=False)
        figures.append(f"{FIGURES_DIR}/quadrant_pitch.png")
    print("-> " + ", ".join(figures + [f"{TABLES_DIR}/quadrant.csv"]
                            + ([f"{TABLES_DIR}/quadrant_bootstrap.csv"] if q.get("bootstrap", 0) else [])))

if __name__ == "__main__":
    main()
