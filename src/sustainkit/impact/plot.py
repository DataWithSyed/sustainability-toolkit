"""Chart of screened aspects: significance score per aspect, coloured by band."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"low": "#74c476", "medium": "#fec44f", "high": "#fd8d3c", "very high": "#de2d26", "incomplete": "#bdbdbd"}


def plot_aspects(res, path, title: str | None = None, top: int = 25) -> None:
    d = res.aspects.copy()
    d["_s"] = d["score"].fillna(-1)
    d = d.sort_values(["_s", "aspect_id"], ascending=[False, True]).head(top).iloc[::-1]
    y = np.arange(len(d))
    vals = d["score"].fillna(0).to_numpy(float)
    fig, ax = plt.subplots(figsize=(9.0, 0.36 * len(d) + 1.8))
    ax.barh(y, vals, color=[COLORS.get(b, "#bdbdbd") for b in d["band"]], edgecolor="k", linewidth=0.3)
    thr = res.summary["significant_threshold"]
    ax.axvline(thr, color="k", ls="--", lw=1, label=f"significant threshold {thr:g}")
    for i, (_, r) in enumerate(d.iterrows()):
        txt = "incomplete" if not r["scored"] else f"{r['score']:.1f}"
        if r["significant"]:
            txt += " *"
        if r["significant_reason"] == "legal override":
            txt += " (legal)"
        ax.text(vals[i] + 0.6, i, txt, va="center", fontsize=7)
    labels = [f"{r.aspect_id}  {r.aspect[:48]} ({r.flow_type})" for r in d.itertuples()]
    ax.set_yticks(y, labels, fontsize=7)
    ax.set_xlabel("significance score = severity x likelihood x extent (1-125)")
    ax.set_xlim(0, max(125 * 0.25, float(np.nanmax(vals)) * 1.18 if len(vals) else 10))
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in COLORS.values()]
    ax.legend(handles + ax.get_legend_handles_labels()[0], list(COLORS) + ["significant threshold"], fontsize=7,
              loc="lower right")
    s = res.summary
    ax.set_title((title or "Environmental impact screening") +
                 f"\n{s['n_aspects']} aspects, {s['n_significant']} significant, {s['n_incomplete']} incomplete"
                 " (* = significant)", fontsize=10)
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
