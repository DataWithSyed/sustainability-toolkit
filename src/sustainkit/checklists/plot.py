"""Section chart: score (unanswered = 0), evidence-backed score and completeness per section."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from sustainkit.checklists.engine import ChecklistResult


def plot_sections(result: ChecklistResult, path: str | Path, title: str | None = None) -> Path:
    sec = result.by_section()
    if sec.empty:
        raise ValueError("nothing to plot")
    y = np.arange(len(sec))[::-1]
    h = 0.26
    fig, ax = plt.subplots(figsize=(8.5, 0.75 * len(sec) + 1.6))
    bars = [("completeness", "Completeness", "#b0bec5"), ("score", "Score (unanswered = 0)", "#4f8f6b"),
            ("score_evidenced", "Evidence-backed score", "#2e5d43")]
    for k, (col, label, color) in enumerate(bars):
        vals = 100 * sec[col].fillna(0).to_numpy()
        ax.barh(y + (1 - k) * h, vals, height=h, color=color, label=label)
        for yy, v in zip(y + (1 - k) * h, vals):
            ax.text(v + 1, yy, f"{v:.0f}", va="center", fontsize=7)
    labels = [f"{r.section}" + (f"  ({r.critical_gaps} critical gap{'s' if r.critical_gaps != 1 else ''})"
                                if r.critical_gaps else "") for r in sec.itertuples()]
    ax.set_yticks(y, labels)
    ax.set_xlim(0, 110)
    ax.set_xlabel("%")
    s = result.summary()
    ax.set_title(f"{title or result.title}\nscore {100 * s['score']:.0f} %, evidence-backed "
                 f"{100 * s['score_evidenced']:.0f} %, completeness {100 * s['completeness']:.0f} %", fontsize=10)
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
