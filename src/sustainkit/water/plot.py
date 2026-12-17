"""Water balance chart."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from sustainkit.water.balance import WaterResult  # noqa: E402


def plot_balance(res: WaterResult, path, title: str | None = None) -> None:
    """Per site-year: withdrawal by source (left bar) vs discharge + consumption (right bar)."""
    sb = res.site_balance.sort_values(["site_id", "year"]).reset_index(drop=True)
    ws = res.withdrawal_by_source.set_index(["site_id", "year"])
    cats = [c for c in ws.columns]
    x = np.arange(len(sb))
    fig, ax = plt.subplots(figsize=(max(6.5, 1.4 * len(sb) + 2), 4.6))
    bottom = np.zeros(len(sb))
    colors = plt.get_cmap("Blues")(np.linspace(0.45, 0.9, max(1, len(cats))))
    for c, col in zip(cats, colors):
        v = np.array([ws.loc[(r.site_id, r.year), c] if (r.site_id, r.year) in ws.index else 0.0 for r in sb.itertuples()])
        ax.bar(x - 0.2, v / 1e3, 0.38, bottom=bottom / 1e3, color=col, label=f"withdrawal: {c}")
        bottom += v
    ax.bar(x + 0.2, sb["discharge_m3"] / 1e3, 0.38, color="#9ecae1", hatch="//", edgecolor="white", label="discharge")
    ax.bar(x + 0.2, sb["consumption_m3"].clip(lower=0) / 1e3, 0.38, bottom=sb["discharge_m3"] / 1e3, color="#e6550d", label="consumption")
    for i, r in sb.iterrows():
        if r["area_at_risk"]:
            ax.annotate("water stress", (x[i] + 0.2, (r["discharge_m3"] + max(r["consumption_m3"], 0)) / 1e3), ha="center", va="bottom", fontsize=7, color="#a63603")
    ax.set_xticks(x, [f"{r.site_id}\n{r.year}" for r in sb.itertuples()])
    ax.set_ylabel("Thousand m3 (megalitres)")
    ax.set_title(title or "Water balance by site and year", fontsize=10)
    ax.legend(fontsize=7, ncol=2)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
