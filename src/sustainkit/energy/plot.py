"""Charts for the energy module (matplotlib, imported lazily)."""

from __future__ import annotations

from pathlib import Path


def plot_baseline(model, report=None, path: str | Path = "energy_baseline.png", title: str | None = None):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(9, 4))
    r = model.residuals
    ax.plot(r["period"], r["actual_kwh"] / 1e3, "o-", color="tab:blue", label="actual (baseline period)")
    ax.plot(r["period"], r["model_kwh"] / 1e3, "--", color="tab:gray", label="baseline model")
    if report is not None and len(report):
        ax.plot(report["period"], report["actual_kwh"] / 1e3, "o-", color="tab:green", label="actual (reporting period)")
        ax.plot(report["period"], report["adjusted_baseline_kwh"] / 1e3, "--", color="tab:red",
                label="adjusted baseline (reporting conditions)")
    ax.set_ylabel("MWh per month")
    ax.set_title(title or f"{model.site} / {model.carrier}: baseline {'+'.join(model.variables)} "
                 f"(R2 {model.r2:.2f}, CV(RMSE) {100 * model.cv_rmse:.1f} %)", fontsize=10)
    labels = list(r["period"]) + (list(report["period"]) if report is not None else [])
    ax.set_xticks(range(0, len(labels), 3), labels[::3], rotation=45, fontsize=7)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path


def plot_macc(appraisal, path: str | Path = "energy_macc.png", title: str = "Marginal abatement cost curve"):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    m = appraisal.macc()
    fig, ax = plt.subplots(figsize=(9, 4.5))
    x = 0.0
    for _, r in m.iterrows():
        w, h = r["annual_tco2e"], r["abatement_cost_per_tco2e"]
        ax.bar(x, h, width=w, align="edge", color="tab:green" if h < 0 else "tab:orange", edgecolor="k", lw=0.5)
        ax.text(x + w / 2, h + (8 if h >= 0 else -8), r["id"], ha="center", va="bottom" if h >= 0 else "top", fontsize=8)
        x += w
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xlabel("Annual abatement (t CO2e/yr), measures appraised independently")
    ax.set_ylabel(f"Abatement cost ({appraisal.currency}/t CO2e)")
    ax.set_title(title, fontsize=10)
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return path
