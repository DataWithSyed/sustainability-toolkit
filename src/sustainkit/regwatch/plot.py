"""Deadline timeline for the applicable, open obligations (matplotlib)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from sustainkit.regwatch.watchlist import WatchResult

STATE_COLOURS = {"overdue": "#d9534f", "due_soon": "#f0ad4e", "upcoming": "#5b9bd5", "applicability_unknown": "#9e9e9e"}


def plot_timeline(res: WatchResult, path, years: int = 5, title: str | None = None) -> Path:
    up = res.upcoming(years)
    unknown = res.table[res.table["state"] == "applicability_unknown"]
    labels = list(dict.fromkeys(list(up["item_id"]) + list(unknown["item_id"])))
    fig, ax = plt.subplots(figsize=(10, 0.45 * max(len(labels), 3) + 1.6))
    ypos = {k: i for i, k in enumerate(reversed(labels))}
    for _, r in up.iterrows():
        ax.scatter(pd.Timestamp(r["date"]), ypos[r["item_id"]], s=60, color=STATE_COLOURS.get(r["state"], "k"), zorder=3)
    for _, r in unknown.iterrows():
        ax.scatter(pd.Timestamp(r["next_due"]), ypos[r["item_id"]], s=60, facecolors="none",
                   edgecolors=STATE_COLOURS["applicability_unknown"], zorder=3)
    names = res.table.set_index("item_id")
    ax.set_yticks(list(ypos.values()), [f"{k}  {names.loc[k, 'regulation'].split(' (')[0]}" for k in ypos], fontsize=8)
    ax.axvline(pd.Timestamp(res.as_of), color="k", lw=0.8, ls="--")
    ax.set_ylim(-0.6, len(labels) - 0.1)
    ax.text(pd.Timestamp(res.as_of), len(labels) - 0.45, f" as of {res.as_of:%Y-%m-%d}", fontsize=8, va="center")
    for st, c in STATE_COLOURS.items():
        ax.scatter([], [], color=c if st != "applicability_unknown" else "none",
                   edgecolors=c, label=st.replace("_", " "))
    ax.legend(fontsize=7, loc="lower right")
    ax.grid(alpha=0.3, axis="x")
    ax.set_title(title or "Regulatory deadlines (applicable and open; hollow = applicability unknown)", fontsize=10)
    fig.tight_layout()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=130)
    plt.close(fig)
    return out
