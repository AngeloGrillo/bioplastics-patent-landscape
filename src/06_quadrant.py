"""Step 5 · Magic Quadrant: present score (y) vs future score (x), bubble size = families."""
import matplotlib.pyplot as plt
import pandas as pd

from utils import load_config, path, save_figure


def plot_quadrant(scores: pd.DataFrame, highlight: str | None = None):
    """scores: columns firm, present, future, n_families (scores in [0, 1])."""
    fig, ax = plt.subplots(figsize=(8, 8))
    mx, my = scores["future"].median(), scores["present"].median()
    ax.axvline(mx, color="grey", lw=1)
    ax.axhline(my, color="grey", lw=1)
    colors = ["tab:orange" if f == highlight else "#002b49" for f in scores["firm"]]
    ax.scatter(scores["future"], scores["present"], s=scores["n_families"] * 5, c=colors, alpha=0.8)
    for _, r in scores.iterrows():
        ax.annotate(r["firm"], (r["future"], r["present"]), fontsize=8, xytext=(4, 4), textcoords="offset points")
    for (x, y, label) in [(0.02, 0.98, "CHALLENGERS"), (0.98, 0.98, "LEADERS"),
                          (0.02, 0.02, "NICHE PLAYERS"), (0.98, 0.02, "VISIONARIES")]:
        ax.text(x, y, label, transform=ax.transAxes, ha="left" if x < 0.5 else "right",
                va="top" if y > 0.5 else "bottom", fontweight="bold", color="grey")
    ax.set_xlabel("Future score · completeness of vision →")
    ax.set_ylabel("Present score · ability to execute →")
    return fig


def main(cfg: dict) -> None:
    scores = pd.read_csv(path(cfg, "tables") / "scores.csv")
    fig = plot_quadrant(scores)
    save_figure(cfg, fig, "magic_quadrant")


if __name__ == "__main__":
    main(load_config())
