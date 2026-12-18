"""Radar chart of governance dimension scores."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def plot_radar(res, path, title: str | None = None) -> None:
    d = res.dimensions
    labels = list(d["dimension"])
    vals = d["score"].fillna(0).to_numpy(float)
    ang = np.linspace(0, 2 * np.pi, len(labels), endpoint=False)
    ang_c = np.r_[ang, ang[:1]]
    v_c = np.r_[vals, vals[:1]]
    fig, ax = plt.subplots(figsize=(6.2, 6.0), subplot_kw=dict(polar=True))
    ax.plot(ang_c, v_c, color="#08519c", lw=2)
    ax.fill(ang_c, v_c, color="#6baed6", alpha=0.35)
    if res.target is not None:
        ax.plot(ang_c, np.full_like(ang_c, res.target / 4 * 100), color="#e6550d", ls="--", lw=1,
                label=f"target level {res.target:g}")
        ax.legend(loc="lower right", bbox_to_anchor=(1.15, -0.08), fontsize=8)
    for a, v, inc in zip(ang, vals, d["score"].isna()):
        if inc:
            ax.annotate("incomplete", (a, 8), ha="center", fontsize=7, color="#a63603")
    ax.set_xticks(ang, labels)
    ax.set_ylim(0, 100)
    ax.set_yticks([20, 40, 60, 80, 100])
    o = res.overall
    head = f"overall {o['score']:.1f}/100 ({o['band']})" if o["score"] is not None else "overall incomplete"
    ax.set_title((title or "ESG governance maturity by dimension") + f"\n{head}", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
