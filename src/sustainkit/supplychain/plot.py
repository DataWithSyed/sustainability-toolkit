"""Supplier risk chart: composite risk per supplier, coloured by band, with spend share."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"low": "#2e7d5b", "medium": "#e0b000", "high": "#e07b00", "very high": "#c0392b",
          "unscreened": "#999999"}


def plot_suppliers(res, path, title=None):
    df = res.suppliers.iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.5, 0.38 * len(df) + 1.8))
    y = np.arange(len(df))
    vals = df["composite_risk"].fillna(0).to_numpy()
    cols = [COLORS[b] if s != "unscreened" else COLORS["unscreened"] for b, s in zip(df["band"], df["status"])]
    hatch = ["///" if s == "incomplete" else None for s in df["status"]]
    bars = ax.barh(y, vals, color=cols, height=0.65)
    for b, h in zip(bars, hatch):
        if h:
            b.set_hatch(h)
    for yi, r in zip(y, df.itertuples()):
        txt = "unscreened" if r.status == "unscreened" else f"{r.composite_risk:.0f} ({r.band}{', incomplete' if r.status == 'incomplete' else ''})"
        if r.critical:
            txt += " *critical"
        ax.text(max(vals[yi], 0) + 1.5, yi, txt, va="center", fontsize=7.5)
    for x in (25, 50, 75):
        ax.axvline(x, color="#666666", lw=0.6, ls=":")
    ax.set_yticks(y, [f"{r.supplier_id} {r.name} ({r.country_iso3})" for r in df.itertuples()], fontsize=7.5)
    ax.set_xlim(0, 135)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xlabel("composite supplier risk (0-100, higher = more risk); dotted lines = band limits")
    ax.set_title(title or "Supplier risk screening (WGI 2024 country risk + sector, audit, code of conduct)", fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
