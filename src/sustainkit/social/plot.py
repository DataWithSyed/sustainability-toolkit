"""Pillar score / coverage chart for the HRDD checklist."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def plot_pillars(res, path, title=None):
    p = res.pillars.iloc[::-1]
    labels = [f"{r.pillar}  {r.name}" for r in p.itertuples()]
    fig, ax = plt.subplots(figsize=(9, 4.8))
    y = range(len(p))
    ax.barh(y, [100] * len(p), color="#eeeeee", height=0.6)
    colors = ["#bbbbbb" if r.status == "incomplete" else "#2e7d5b" for r in p.itertuples()]
    ax.barh(y, p["score"].fillna(0), color=colors, height=0.6, label="score (answered criteria)")
    ax.scatter(p["coverage"] * 100, list(y), marker="D", color="#c0392b", zorder=3, label="coverage %")
    for yi, r in zip(y, p.itertuples()):
        txt = "incomplete" if r.status == "incomplete" else f"{r.score:.0f}"
        if r.red_flags:
            txt += f"  ({r.red_flags} red flag{'s' if r.red_flags > 1 else ''})"
        ax.text(104, yi, txt, va="center", fontsize=8)
    ax.set_yticks(list(y), labels, fontsize=8)
    ax.set_xlim(0, 140)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_xlabel("score / coverage (%)")
    ax.set_title(title or "Human-rights due diligence by pillar (OECD DDG 2018 steps)", fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2, fontsize=7, frameon=False)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
