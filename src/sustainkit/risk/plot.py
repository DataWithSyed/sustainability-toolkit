"""Likelihood x impact heatmaps (inherent vs current) and a PESTLE bar chart (matplotlib)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

from sustainkit.risk.register import PESTLE, RATINGS, RiskAssessment

RATING_COLOURS = {"low": "#cfe8cf", "medium": "#fbe7a1", "high": "#f6b77f", "critical": "#e8787a"}


def _panel(ax, ra: RiskAssessment, which: str) -> None:
    s, cfg = ra.config.scale, ra.config
    cells = np.array([[RATINGS.index(cfg.rating(l * i)) for l in range(1, s + 1)] for i in range(s, 0, -1)])
    ax.imshow(cells, cmap=ListedColormap([RATING_COLOURS[r] for r in RATINGS]), vmin=0, vmax=len(RATINGS) - 1,
              extent=(0.5, s + 0.5, 0.5, s + 0.5))
    t = ra.table
    lc, ic = ("likelihood", "impact") if which == "inherent" else ("current_likelihood", "current_impact")
    for (l, i), g in t.groupby([lc, ic]):
        ids = list(g["risk_id"])
        txt = "\n".join(", ".join(ids[k:k + 3]) for k in range(0, len(ids), 3))
        ax.text(l, i, txt, ha="center", va="center", fontsize=6.5, color="#222")
    for x in np.arange(0.5, s + 1):
        ax.axhline(x, color="white", lw=1.5)
        ax.axvline(x, color="white", lw=1.5)
    ax.set_xticks(range(1, s + 1))
    ax.set_yticks(range(1, s + 1))
    ax.set_xlabel("Likelihood")
    ax.set_ylabel("Impact")
    label = "Inherent (before treatment)" if which == "inherent" else "Current (residual where assessed)"
    risks = t[t["iro_type"] != "opportunity"] if "iro_type" in t else t
    n_above = int((risks["inherent_score" if which == "inherent" else "current_score"] > cfg.appetite).sum())
    ax.set_title(f"{label}\n{n_above} of {len(risks)} risks above appetite (score > {cfg.appetite:g})", fontsize=10)


def plot_heatmap(ra: RiskAssessment, path: str | Path | None = None, title: str | None = None):
    fig, axes = plt.subplots(1, 2, figsize=(12, 5.8))
    _panel(axes[0], ra, "inherent")
    _panel(axes[1], ra, "current")
    handles = [plt.Rectangle((0, 0), 1, 1, color=RATING_COLOURS[r]) for r in RATINGS]
    fig.legend(handles, RATINGS, loc="lower center", ncol=4, fontsize=9, frameon=False)
    fig.suptitle(title or "Risk heatmap (likelihood x impact)")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return fig


def plot_pestle(ra: RiskAssessment, path: str | Path | None = None, title: str | None = None):
    t = ra.table
    fig, ax = plt.subplots(figsize=(9, 4.8))
    y = np.arange(len(PESTLE))
    left = np.zeros(len(PESTLE))
    for r in RATINGS:
        n = np.array([int(((t["pestle"] == c) & (t["current_rating"] == r)).sum()) for c in PESTLE])
        ax.barh(y, n, left=left, color=RATING_COLOURS[r], edgecolor="#555", lw=0.5, label=f"current {r}")
        left += n
    for k, c in enumerate(PESTLE):
        g = t[t["pestle"] == c]
        if len(g):
            up, down = int((g.get("trend") == "increasing").sum()), int((g.get("trend") == "decreasing").sum())
            ax.text(left[k] + 0.1, k, f"trend: {up} up, {down} down", va="center", fontsize=8, color="#444")
    ax.set_yticks(y)
    ax.set_yticklabels([c.capitalize() for c in PESTLE])
    ax.invert_yaxis()
    ax.set_xlabel("Risks (by current rating)")
    ax.set_xlim(0, max(left.max() + 3, 4))
    ax.legend(loc="lower right", fontsize=8)
    ax.set_title(title or "Risks by PESTLE category")
    fig.tight_layout()
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=150)
        plt.close(fig)
    return fig
