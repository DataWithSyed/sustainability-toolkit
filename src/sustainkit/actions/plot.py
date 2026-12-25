"""Action plan chart: timeline by status (left) and budget vs actual spend plus impact delivery ratio (right)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

COLORS = {"planned": "#9aa5b1", "in progress": "#2f6fb2", "on hold": "#e0a100", "completed": "#2e7d5b",
          "cancelled": "#cfcfcf", "": "#bbbbbb"}


def plot_actions(res, path, title=None):
    df = res.actions.copy()
    df["_sort"] = df["start_date"].fillna(df["due_date"])
    df = df.sort_values("_sort", na_position="last", kind="mergesort").iloc[::-1].reset_index(drop=True)
    n = len(df)
    fig = plt.figure(figsize=(14, max(4.5, 0.42 * n + 2.4)))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.55, 1.0], hspace=0.55, wspace=0.28)
    ax = fig.add_subplot(gs[:, 0])
    as_of = pd.Timestamp(res.as_of)
    labels = []
    for y, r in df.iterrows():
        col = COLORS.get(r.status, "#bbbbbb")
        start = r.start_date if pd.notna(r.start_date) else r.due_date
        end = r.due_date if pd.notna(r.due_date) else r.start_date
        if pd.notna(start) and pd.notna(end):
            x0, x1 = mdates.date2num(start), mdates.date2num(end)
            ax.barh(y, max(x1 - x0, 3), left=x0, height=0.55, color=col, edgecolor="#333333", linewidth=0.4,
                    hatch="///" if r.record_status == "incomplete" else None)
            if pd.notna(r.progress_effective_pct) and x1 > x0:
                ax.barh(y, (x1 - x0) * r.progress_effective_pct / 100, left=x0, height=0.18, color="#1b1b1b",
                        alpha=0.75)
            if pd.notna(r.completion_date):
                ax.plot(mdates.date2num(r.completion_date), y, marker="D", color="#1b1b1b", ms=4.5)
            if r.overdue:
                ax.plot(x1, y, marker="|", color="#c0392b", ms=16, mew=2.2)
                # label sits just left of the due-date tick so it never runs into the as-of line
                ax.annotate(f"overdue {int(r.days_overdue)} d", (x1, y), xytext=(-5, 0),
                            textcoords="offset points", va="center", ha="right", fontsize=6.5,
                            color="#c0392b",
                            bbox=dict(facecolor="white", edgecolor="none", alpha=0.75, pad=0.5))
        else:
            ax.text(mdates.date2num(as_of), y, "  dates incomplete", va="center", fontsize=7, color="#777777")
        pr = "" if pd.isna(r.progress_effective_pct) else f" - {r.progress_effective_pct:.0f} %"
        labels.append(f"{r.action_id} {r.title[:38]}{pr}")
    ax.axvline(mdates.date2num(as_of), color="#c0392b", lw=1.0, ls="--")
    ax.set_yticks(range(n), labels, fontsize=7.5)
    ax.set_ylim(-0.7, n - 0.3)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.grid(axis="x", color="#e5e5e5", lw=0.6)
    ax.set_axisbelow(True)
    handles = [Patch(facecolor=COLORS[s], edgecolor="#333333", label=s) for s in
               ("planned", "in progress", "on hold", "completed", "cancelled")]
    handles += [Patch(facecolor="white", edgecolor="#333333", hatch="///", label="incomplete record"),
                Line2D([], [], color="#1b1b1b", lw=3, alpha=0.75, label="progress"),
                Line2D([], [], marker="D", color="#1b1b1b", ls="", ms=4.5, label="completion"),
                Line2D([], [], color="#c0392b", ls="--", label=f"as of {res.as_of}"),
                Line2D([], [], marker="|", color="#c0392b", ls="", ms=10, mew=2.2, label="overdue (due date)")]
    ax.legend(handles=handles, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.07), ncol=4, frameon=False)
    ax.set_title("Timeline by status", fontsize=10, loc="left")

    # budget vs actual by pillar
    ax2 = fig.add_subplot(gs[0, 1])
    pillars = [p for p in ("E", "S", "G", "cross-cutting") if (df["pillar_effective"] == p).any()]
    if (df["pillar_effective"] == "").any():
        pillars.append("")
    x = np.arange(len(pillars))
    series = [("capex_budget_eur", "CapEx budget", "#2f6fb2"), ("capex_actual_eur", "CapEx actual", "#9cc0e4"),
              ("opex_budget_eur", "OpEx budget", "#2e7d5b"), ("opex_actual_eur", "OpEx actual", "#9fd0b8")]
    wdt = 0.2
    for i, (c, lab, col) in enumerate(series):
        vals = []
        for p in pillars:
            g = df.loc[df["pillar_effective"].eq(p), c]
            vals.append(float(g.sum()) / 1000 if g.notna().any() else 0.0)
        ax2.bar(x + (i - 1.5) * wdt, vals, width=wdt, color=col, label=lab)
    names = {"E": "Environment", "S": "Social", "G": "Governance", "cross-cutting": "Cross-cutting", "": "(no pillar)"}
    ax2.set_xticks(x, [names[p] for p in pillars], fontsize=8)
    ax2.set_ylabel("thousand EUR", fontsize=8)
    ax2.legend(fontsize=7, frameon=False, ncol=2)
    ax2.set_title("Budget vs actual spend by pillar\n(sums of reported values; blank values left out)", fontsize=10, loc="left")
    ax2.grid(axis="y", color="#e5e5e5", lw=0.6)
    ax2.set_axisbelow(True)

    # impact delivery as a ratio (units differ per action, so raw values are not comparable)
    ax3 = fig.add_subplot(gs[1, 1])
    imp = df[df["expected_impact"].notna()].iloc[::-1]
    yy = np.arange(len(imp))
    ratio = imp["impact_delivery_ratio"]
    ax3.barh(yy, (ratio.fillna(0) * 100), height=0.6, color="#2f6fb2")
    xmax = max(110.0, float((ratio.fillna(0) * 100).max()) * 1.25 if len(ratio) else 110.0)
    for yi, r in zip(yy, imp.itertuples()):
        if pd.isna(r.impact_delivery_ratio):
            ax3.text(1, yi, "achieved not reported", va="center", fontsize=6.5, color="#777777")
        else:
            ax3.text(r.impact_delivery_ratio * 100 + 1.5, yi, f"{r.impact_delivery_ratio:.0%}", va="center",
                     fontsize=6.5)
    ax3.axvline(100, color="#2e7d5b", lw=0.9, ls=":")
    ax3.set_xlim(0, xmax)
    ax3.set_yticks(yy, [f"{r.action_id} ({r.impact_unit or 'unit missing'})" for r in imp.itertuples()], fontsize=7)
    ax3.set_xlabel("achieved / expected impact, %", fontsize=8)
    ax3.set_title("Impact delivery (achieved vs expected, per action)", fontsize=10, loc="left")
    ax3.grid(axis="x", color="#e5e5e5", lw=0.6)
    ax3.set_axisbelow(True)
    s = res.summary
    fig.suptitle(title or f"Action plan tracker{' - ' + res.company if res.company else ''} (as of {res.as_of}): "
                 f"{s['n_actions']} actions, {s['n_overdue']} overdue, {s['n_at_risk']} at risk, "
                 f"completeness {s['completeness']:.0%}", fontsize=11)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)
    return path
