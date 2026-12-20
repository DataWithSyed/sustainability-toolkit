"""Horizontal bar chart of current maturity vs target by life-cycle stage."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def plot_stages(res, path, title: str | None = None) -> None:
    d = res.stages.iloc[::-1].reset_index(drop=True)
    y = np.arange(len(d))
    cur = d["mean_level"].fillna(0).to_numpy(float)
    tgt = d["mean_target"].to_numpy(float)
    fig, ax = plt.subplots(figsize=(7.6, 0.62 * len(d) + 1.9))
    colors = ["#bdbdbd" if inc else "#31a354" for inc in d["incomplete"]]
    ax.barh(y, cur, height=0.55, color=colors, label="current mean level")
    ok = ~np.isnan(tgt)
    ax.scatter(tgt[ok], y[ok], marker="|", s=420, color="#e6550d", lw=2.5, zorder=3, label="target", clip_on=False)
    for i, r in d.iterrows():
        txt = "no data" if np.isnan(r["mean_level"]) else f"{r['mean_level']:.2f}"
        txt += f"  ({r['coverage']:.0%} assessed)" if r["n_applicable"] else "  (n/a)"
        if r["incomplete"]:
            txt += " incomplete"
        ax.text(min(cur[i], 4) + 0.05, i + 0.33, txt, va="center", fontsize=7.5,
                color="#a63603" if r["incomplete"] else "#252525")
    ax.set_yticks(y, [f"{s}  {t}" for s, t in zip(d["stage"], d["title"])], fontsize=8)
    ax.set_xlim(0, 4.6)
    ax.set_xticks([0, 1, 2, 3, 4])
    ax.set_xlabel("maturity level (0 not in place ... 4 embedded and reviewed)")
    ax.grid(axis="x", alpha=0.3)
    ax.legend(loc="lower right", fontsize=7.5)
    o = res.overall
    head = (f"overall {o['score']:.1f}/100 ({o['band']}), coverage {o['coverage']:.0%}" if o["score"] is not None
            else "overall incomplete")
    ax.set_title((title or "Circular-economy maturity by life-cycle stage") + f"\n{head}", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
