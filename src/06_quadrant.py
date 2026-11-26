"""Step 5 · Magic Quadrant: present score (y) against future score (x). Run after 04 and 05.

    python src/06_quadrant.py     # -> outputs/figures/quadrant.png, outputs/tables/quadrant.csv

Gartner's Magic Quadrant places vendors on ability to execute and completeness of vision; here the
two axes are patent indicators, in the tradition of patent portfolio matrices (Brockhoff, 1992;
Ernst, 1998):
- y, ability to execute: the present score of Step 3 (influence, volume, success, globalisation);
- x, completeness of vision: the future score of Step 4 (signals known now that predict growth).

The lines between quadrants are the medians of the target firms (`quadrant.split`), so a quadrant
says where a firm stands against its peers, not against an absolute bar. J&J, the client, is drawn
as a benchmark and does not move the lines. Bubble size = families in the Step 3 window; the
vertical bar is the 90% bootstrap interval of the present score (Step 3), when available.

    Leaders        high present, high future
    Challengers    high present, low future
    Visionaries    low present, high future
    Niche players  low present, low future
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import FIGURES_DIR, TABLES_DIR, ensure_dirs, load_config

QUADRANTS = {(True, True): "Leaders", (True, False): "Challengers",
             (False, True): "Visionaries", (False, False): "Niche players"}
COLOURS = {"Leaders": "#2a78d6", "Challengers": "#1baf7a", "Visionaries": "#6250d6", "Niche players": "#b4b3ad"}
ACRONYMS = {"BASF", "CNRS", "SKC", "LG", "CJ", "BD", "3M", "DSM", "DIC", "KRICT"}
RECOMMENDED, CLIENT, INK, MUTED = "#eb6834", "#0b0b0b", "#0b0b0b", "#52514e"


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


def label_positions(table, xlim, ylim, sizes=None, axes_pts=(650, 480), font=7.5):
    """Label anchors that do not overlap: each label starts right of its bubble and moves down (then up)
    in small steps until its box is free. Boxes are estimated from the text length and the font size."""
    w_unit = (xlim[1] - xlim[0]) / axes_pts[0] * font * 0.55     # one character, in data units
    h = (ylim[1] - ylim[0]) / axes_pts[1] * font * 1.3
    dx = (xlim[1] - xlim[0]) * 0.008
    placed, out = [], {}
    for name, r in table.sort_values("present_score", ascending=False).iterrows():
        radius = (sizes[name] ** 0.5 / 2 if sizes is not None else 4) * (xlim[1] - xlim[0]) / axes_pts[0]
        x, y0 = r["future_score"] + dx + radius, r["present_score"]
        width = len(r["label"]) * w_unit
        for k in [0] + [s * i for i in range(1, 12) for s in (-1, 1)]:
            y = y0 + k * h * 0.5
            if all(x + width < a or a + wa < x or y + h < b or b + h < y for a, b, wa in placed):
                break
        placed.append((x, y, width))
        out[name] = (x, y)
    return out


def plot(table, x0, y0, cfg, path):
    fig, ax = plt.subplots(figsize=(10, 7.5))
    pad = 0.05
    xlim = (max(0.0, table["future_score"].min() - pad), min(1.0, table["future_score"].max() + 2.5 * pad))
    ylim = (max(0.0, table["present_score"].min() - pad), min(1.0, table["present_score"].max() + pad))
    lo, hi = 0.0, 1.0
    ax.axvline(x0, color=MUTED, linewidth=0.8, linestyle="--", zorder=1)
    ax.axhline(y0, color=MUTED, linewidth=0.8, linestyle="--", zorder=1)
    for text, (x, y, ha, va) in {"Challengers": (lo + 0.01, hi - 0.01, "left", "top"),
                                 "Leaders": (hi - 0.01, hi - 0.01, "right", "top"),
                                 "Niche players": (lo + 0.01, lo + 0.01, "left", "bottom"),
                                 "Visionaries": (hi - 0.01, lo + 0.01, "right", "bottom")}.items():
        ax.text(x, y, text.upper(), ha=ha, va=va, fontsize=10, color=COLOURS[text], fontweight="bold",
                transform=ax.transAxes)
    size = 30 + 900 * table["families"] / table["families"].max()
    if {"score_p05", "score_p95"} <= set(table.columns):
        ax.vlines(table["future_score"], table["score_p05"], table["score_p95"], color="#d8d7d2", linewidth=1, zorder=2)
    firms = table[~table["is_client"].astype(bool)]
    ax.scatter(firms["future_score"], firms["present_score"], s=size[firms.index],
               c=[COLOURS[q] for q in firms["quadrant"]], alpha=0.75, edgecolors="white", linewidths=0.8, zorder=3)
    rec = table[table["recommended"]]
    if len(rec):
        ax.scatter(rec["future_score"], rec["present_score"], s=size[rec.index], facecolors="none",
                   edgecolors=RECOMMENDED, linewidths=2.5, zorder=4)
    client = table[table["is_client"].astype(bool)]
    ax.scatter(client["future_score"], client["present_score"], marker="D", s=70, c=CLIENT, zorder=4)
    sizes = size.where(~table["is_client"].astype(bool), 70)
    for name, (x, y) in label_positions(table, xlim, ylim, sizes).items():
        r = table.loc[name]
        colour = RECOMMENDED if r["recommended"] else (CLIENT if r["is_client"] else INK)
        ax.text(x, y, r["label"], fontsize=7.5, color=colour, va="center", zorder=5,
                fontweight="bold" if r["recommended"] or r["is_client"] else "normal")
        if abs(y - r["present_score"]) > 1e-9:          # moved: a thin leader line back to the bubble
            ax.plot([r["future_score"], x], [r["present_score"], y], color="#d8d7d2", linewidth=0.6, zorder=2)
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
    fig.text(0.01, 0.01, "Bubble size = families 2016-2022; bar = 90% interval of the present score; "
             f"lines = medians of the {len(firms)} firms; diamond = the client (benchmark).", fontsize=7, color=MUTED)
    fig.tight_layout(rect=(0, 0.02, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    cfg = load_config()
    table, x0, y0 = place(load_scores(), cfg)
    ensure_dirs()
    cols = ["label", "quadrant", "present_score", "future_score", "families", "country", "type", "recommended"]
    table[cols].sort_values(["quadrant", "present_score"], ascending=[True, False]).to_csv(TABLES_DIR / "quadrant.csv")
    plot(table, x0, y0, cfg, FIGURES_DIR / "quadrant.png")
    print(f"Step 5 | {cfg['sector']} | {(~table['is_client'].astype(bool)).sum()} firms | "
          f"lines at future {x0:.2f}, present {y0:.2f} (medians)")
    for quad in ("Leaders", "Challengers", "Visionaries", "Niche players"):
        part = table[table["quadrant"].eq(quad) & ~table["is_client"].astype(bool)].sort_values(
            "present_score", ascending=False)
        print(f"{quad:<14} {len(part):>2}: " + ", ".join(part["label"]))
    for name, r in table[table["is_client"].astype(bool)].iterrows():
        print(f"client         {r['label']}: present {r['present_score']:.2f}, future {r['future_score']:.2f} "
              f"-> {r['quadrant']}")
    print(f"-> {FIGURES_DIR}/quadrant.png, {TABLES_DIR}/quadrant.csv")


if __name__ == "__main__":
    main()
