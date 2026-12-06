"""Completeness chart: required DRs per standard by status (matplotlib)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt

from sustainkit.disclosure.index import DisclosureResult

COLOURS = {"reported": "#5cb85c", "partial": "#f0ad4e", "phase_in": "#5b9bd5", "not_reported": "#d9534f"}


def plot_completeness(res: DisclosureResult, path, title: str | None = None) -> Path:
    s = res.summary()
    s = s[(s["standard"] != "Total") & (s["required"] > 0)].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(s) + 1.8))
    left = [0] * len(s)
    for key, colour in COLOURS.items():
        vals = s[key].tolist()
        ax.barh(s["standard"], vals, left=left, color=colour, label=key.replace("_", " "))
        left = [a + b for a, b in zip(left, vals)]
    for y, (req, pct) in enumerate(zip(s["required"], s["completeness_pct"])):
        ax.text(req + 0.3, y, f"{pct:.0f}%", va="center", fontsize=8)
    c = res.completeness()
    ax.set_xlabel("required Disclosure Requirements")
    ax.set_title(title or f"ESRS DR completeness{(' - ' + res.entity) if res.entity else ''}: "
                 f"{c['reported']}/{c['required']} reported ({c['complete_pct']:.0f}%)", fontsize=10)
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    ax.set_xlim(0, max(s["required"]) * 1.15 + 1)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(p, dpi=150)
    plt.close(fig)
    return p
