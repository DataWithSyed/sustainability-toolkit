"""KPI targets and trajectories: pathways from a base year to a target year, progress, gaps and projections.

A target register row names a KPI (or a ``+`` sum of additive KPIs, e.g. ``ghg_scope1_t+ghg_scope2_lb_t``),
a base year, a target year and either ``target_value`` or ``change_pct`` (relative to the base value).
Actual values come from a KPI data log processed by :func:`sustainkit.kpis.build_report`, so derived
ratios (intensities, TRIR) can carry targets too.

Rules that no standard prescribes are **tool choices** and are named as such:

* Pathway shape: ``linear`` (equal absolute steps, the default) or ``compound`` (constant annual rate).
  Share KPIs (percent) always use linear steps in percentage points.
* Neutral-direction library KPIs (e.g. women in management) need a ``direction`` column in the register.
* A year is ``on track`` when the actual value is at or better than the pathway value for that year
  (better = the library direction, or the register ``direction`` override).
* ``progress`` = achieved change / required change from base to target (1.0 = target met).
* The projection is an ordinary least-squares line through all actual values from the base year to the
  latest year (needs at least 3 points), extended to the target year. It is a trend, not a forecast.
* Missing base or latest values are reported as **incomplete**, never filled.

Framework screens (optional ``framework`` column):

* ``sbti_aca_s12``: the cross-sector absolute reduction rule as described in the SBTi Corporate Manual
  v2.1 (TVT-INF-002, April 2023, p. 16; document since marked "retired"): scope 1+2 targets with a
  base year of 2020 or earlier need at least a 4.2 % linear annual reduction; with a later base year
  the ambition is ratcheted so the target still reaches at least 42 % below the base year by 2030,
  i.e. at least 42 % / (2030 - base year) per year. This is a screen only, not an SBTi validation, and
  the current SBTi criteria may differ.
* GHG targets (KPIs whose id starts with ``ghg_``): ESRS E1 para 34(d) (Delegated Regulation (EU)
  2023/2772, Set 1) requires GHG reduction targets to include target values for at least 2030; the
  report lists a check when no GHG target has 2030 as a target year. The simplified ESRS were not
  checked.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from sustainkit.kpis.datalog import ALL_SITES, ENTITY, KPIReport

PATHWAYS = ("linear", "compound")
FRAMEWORKS = ("", "sbti_aca_s12")
SBTI_RATE_PRE2021 = 0.042   # SBTi Corporate Manual v2.1 p. 16
SBTI_CUT_2030 = 0.42
BASE_TOLERANCE = 0.005      # tool choice: register base value vs log value


class TargetError(ValueError):
    """Raised when a target register fails validation; the message lists every problem."""


def load_targets(path: str | Path, sheet: str | None = None) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        xls = pd.ExcelFile(path)
        df = xls.parse(sheet or next((s for s in xls.sheet_names if "target" in s.lower()), xls.sheet_names[0]))
    else:
        df = pd.read_csv(path, comment="#")
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df.dropna(how="all").reset_index(drop=True)


def _parts(kpi: str) -> list[str]:
    return [p.strip() for p in str(kpi).split("+") if p.strip()]


def _blank(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v)) or (isinstance(v, str) and not v.strip())


def validate_targets(targets: pd.DataFrame, library: pd.DataFrame) -> list[str]:
    errors: list[str] = []
    need = ["target_id", "kpi_id", "base_year", "target_year"]
    miss = [c for c in need if c not in targets.columns]
    if miss:
        return [f"missing columns: {miss} (need target_id, kpi_id, base_year, target_year and target_value or change_pct)"]
    lib = library.set_index("kpi_id")
    if targets["target_id"].duplicated().any():
        errors.append(f"duplicate target_id: {sorted(set(targets.loc[targets['target_id'].duplicated(), 'target_id']))}")
    for i, r in targets.iterrows():
        row = f"row {i + 2} ({r['target_id']})"
        parts = _parts(r["kpi_id"])
        unknown = [p for p in parts if p not in lib.index]
        if unknown:
            errors.append(f"{row}: unknown kpi_id {unknown}")
            continue
        if len(parts) > 1:
            kinds = {lib.at[p, "kind"] for p in parts}
            units = {lib.at[p, "unit"] for p in parts}
            if not kinds <= {"sum", "last"}:
                errors.append(f"{row}: only additive KPIs (kind sum/last) can be summed with '+'")
            if len(units) > 1:
                errors.append(f"{row}: summed KPIs have different units {sorted(units)}")
        dr = "" if "direction" not in targets.columns or _blank(r.get("direction")) else str(r["direction"]).strip().lower()
        if dr and dr not in ("lower_better", "higher_better"):
            errors.append(f"{row}: direction {dr!r} must be lower_better or higher_better")
        if not dr and any(lib.at[p, "direction"] == "neutral" for p in parts):
            errors.append(f"{row}: {r['kpi_id']} has a neutral direction in the library; add a direction column "
                          "(lower_better / higher_better) to state which way the target points")
        by, ty = pd.to_numeric(r["base_year"], errors="coerce"), pd.to_numeric(r["target_year"], errors="coerce")
        if pd.isna(by) or pd.isna(ty) or by % 1 or ty % 1:
            errors.append(f"{row}: base_year and target_year must be calendar years")
        elif ty <= by:
            errors.append(f"{row}: target_year {int(ty)} must be after base_year {int(by)}")
        tv = r.get("target_value") if "target_value" in targets.columns else None
        cp = r.get("change_pct") if "change_pct" in targets.columns else None
        if _blank(tv) == _blank(cp):
            errors.append(f"{row}: give exactly one of target_value or change_pct")
        for name, v in (("target_value", tv), ("change_pct", cp), ("base_value", r.get("base_value"))):
            if not _blank(v) and pd.isna(pd.to_numeric(v, errors="coerce")):
                errors.append(f"{row}: {name} {v!r} is not a number")
        if not _blank(cp) and pd.notna(pd.to_numeric(cp, errors="coerce")) and float(cp) <= -100:
            errors.append(f"{row}: change_pct {cp} would take the KPI to or below zero")
        pw = str(r.get("pathway", "") if not _blank(r.get("pathway", "")) else "linear").strip().lower()
        if pw not in PATHWAYS:
            errors.append(f"{row}: pathway {pw!r} not in {PATHWAYS}")
        fw = "" if _blank(r.get("framework", "")) else str(r.get("framework")).strip().lower()
        if fw not in FRAMEWORKS:
            errors.append(f"{row}: framework {fw!r} not in {[f for f in FRAMEWORKS if f]}")
        if fw == "sbti_aca_s12" and not all(p.startswith("ghg_scope1") or p.startswith("ghg_scope2") for p in parts):
            errors.append(f"{row}: framework sbti_aca_s12 needs Scope 1 and/or Scope 2 KPIs")
    return errors


def pathway_value(base: float, target: float, base_year: int, target_year: int, year: int,
                  shape: str = "linear") -> float:
    """Pathway value in ``year`` (clamped to the target after the target year)."""
    f = min(max((year - base_year) / (target_year - base_year), 0.0), 1.0)
    if shape == "compound":
        if base <= 0 or target <= 0:
            raise ValueError("compound pathway needs positive base and target values")
        return float(base * (target / base) ** f)
    return float(base + (target - base) * f)


def sbti_required_rate(base_year: int) -> float:
    """Minimum linear annual reduction (share of base) under the SBTi cross-sector absolute rule."""
    if base_year <= 2020:
        return SBTI_RATE_PRE2021
    if base_year >= 2030:
        return float("nan")
    return SBTI_CUT_2030 / (2030 - base_year)


@dataclass
class TargetReport:
    targets: pd.DataFrame      # one row per target
    trajectory: pd.DataFrame   # target_id, year, actual, pathway, gap, status
    checks: list[str] = field(default_factory=list)
    incomplete: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_markdown(self) -> str:
        lines = ["## KPI targets", "",
                 "| Target | KPI | Base | Target | Latest | Pathway (latest yr) | Status | Progress | Required /yr | Trend at target yr | Screen |",
                 "|---|---|---|---|---|---|---|---|---|---|---|"]
        for _, r in self.targets.iterrows():
            lines.append(
                f"| {r['target_id']} | {r['name']} [{r['unit']}] | {_f(r['base_value'])} ({r['base_year']}) | "
                f"{_f(r['target_value'])} ({r['target_year']}, {r['pathway']}) | {_f(r['latest'])} ({_y(r['latest_year'])}) | "
                f"{_f(r['pathway_latest'])} | {r['status']} | {_p(r['progress'])} | {r['required_text']} | "
                f"{_f(r['projected'])} ({r['projection_status']}) | {r['screen']} |")
        out = lines
        for title, items in (("Framework checks", self.checks), ("Incomplete", self.incomplete),
                             ("Warnings", self.warnings)):
            if items:
                out += ["", f"### {title}", "", *[f"- {m}" for m in items]]
        out += ["", "Pathways, on-track rule, progress and the OLS trend projection are tool choices (see docs/KPIS_TARGETS.md)."]
        return "\n".join(out) + "\n"


def _f(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "n/a"
    a = abs(v)
    return f"{v:,.0f}" if a >= 1000 else (f"{v:,.1f}" if a >= 10 else f"{v:,.2f}")


def _p(v) -> str:
    return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.0%}"


def _y(v) -> str:
    return "n/a" if v is None or (isinstance(v, float) and math.isnan(v)) else str(int(v))


def _series(values: pd.DataFrame, parts: list[str], site: str) -> tuple[dict, list[str]]:
    """Year -> value for a KPI or a '+' sum; years with only some parts are listed as partial."""
    v = values[(values["site"] == site) & values["kpi_id"].isin(parts)]
    out, partial = {}, []
    for y, g in v.groupby("year"):
        if set(g["kpi_id"]) == set(parts):
            out[int(y)] = float(g["value"].sum())
        else:
            partial.append(f"{int(y)} (missing {sorted(set(parts) - set(g['kpi_id']))})")
    return out, partial


def _better(direction: str, a: float, b: float) -> bool:
    """a is at or better than b."""
    return a <= b + 1e-9 if direction == "lower_better" else a >= b - 1e-9


def assess_targets(report: KPIReport, targets: pd.DataFrame) -> TargetReport:
    lib = report.library.set_index("kpi_id")
    errors = validate_targets(targets, report.library)
    if errors:
        raise TargetError("target register problems:\n- " + "\n- ".join(errors))
    rows, traj, checks, incomplete, warnings = [], [], [], [], []
    for _, r in targets.iterrows():
        tid, parts = str(r["target_id"]), _parts(r["kpi_id"])
        info = lib.loc[parts[0]]
        name = info["name"] if len(parts) == 1 else " + ".join(lib.loc[p, "name"] for p in parts)
        kind, direction, unit = info["kind"], info["direction"], info["unit"]
        if "direction" in targets.columns and not _blank(r.get("direction")):
            direction = str(r["direction"]).strip().lower()
        site = r.get("site") if "site" in targets.columns and not _blank(r.get("site")) else None
        if site is None:
            sites = set(report.values["site"])
            site = ALL_SITES if ALL_SITES in sites else ENTITY
        by, ty = int(r["base_year"]), int(r["target_year"])
        shape = "linear" if kind == "share" else (
            "linear" if _blank(r.get("pathway", "")) else str(r["pathway"]).strip().lower())
        if kind == "share" and not _blank(r.get("pathway", "")) and str(r["pathway"]).strip().lower() == "compound":
            warnings.append(f"{tid}: share KPI uses a linear pathway in percentage points (compound ignored)")
        series, partial = _series(report.values, parts, site)
        for p in partial:
            incomplete.append(f"{tid}: {r['kpi_id']} {site} year {p} not summed")
        base_log = series.get(by)
        base_reg = None if "base_value" not in targets.columns or _blank(r.get("base_value")) else float(r["base_value"])
        base = base_reg if base_reg is not None else base_log
        if base_reg is not None and base_log is not None and base_log != 0 and \
                abs(base_reg - base_log) / abs(base_log) > BASE_TOLERANCE:
            warnings.append(f"{tid}: register base value {_f(base_reg)} differs from the log {_f(base_log)} "
                            f"for {by} by more than {BASE_TOLERANCE:.1%}; the register value is used")
        fw = "" if "framework" not in targets.columns or _blank(r.get("framework")) else str(r["framework"]).strip().lower()
        row = {"target_id": tid, "kpi_id": r["kpi_id"], "name": name, "unit": unit, "site": site, "direction": direction,
               "base_year": by, "base_value": base, "target_year": ty, "pathway": shape, "framework": fw,
               "target_value": float("nan"), "latest_year": float("nan"), "latest": float("nan"),
               "pathway_latest": float("nan"), "gap": float("nan"), "status": "incomplete",
               "progress": float("nan"), "time_elapsed": float("nan"), "required_text": "n/a",
               "required_per_year": float("nan"), "required_rate": float("nan"), "trend_per_year": float("nan"),
               "trend_intercept": float("nan"), "projected": float("nan"), "projection_status": "n/a", "screen": ""}
        if base is None:
            incomplete.append(f"{tid}: no {by} base value for {r['kpi_id']} ({site}) in the log or register; not assessed")
            rows.append(row)
            continue
        tv = r.get("target_value") if "target_value" in targets.columns else None
        target = float(tv) if not _blank(tv) else (base * (1 + float(r["change_pct"]) / 100) if kind != "share"
                                                   else base + float(r["change_pct"]))
        row["target_value"] = target
        if _better(direction, base, target) and base != target:
            warnings.append(f"{tid}: target {_f(target)} is not an improvement on the base {_f(base)} "
                            f"for a {direction.replace('_', ' ')} KPI")
        if shape == "compound" and (base <= 0 or target <= 0):
            warnings.append(f"{tid}: compound pathway needs positive values; linear used")
            shape = row["pathway"] = "linear"
        for y in range(by, ty + 1):
            pv = pathway_value(base, target, by, ty, y, shape)
            act = series.get(y)
            st = "base" if y == by else ("" if act is None else
                                         ("on track" if _better(direction, act, pv) else "off track"))
            traj.append({"target_id": tid, "year": y, "pathway": pv, "actual": act if act is not None else np.nan,
                         "gap": (act - pv) if act is not None else np.nan, "status": st})
        obs = {y: v for y, v in series.items() if by <= y <= ty}
        later = sorted(y for y in obs if y > by)
        if not later:
            incomplete.append(f"{tid}: no value after the base year {by}; progress not assessed")
            rows.append(row | {"status": "no data yet"})
            continue
        ly = later[-1]
        lv = obs[ly]
        missing = [y for y in range(by + 1, ly + 1) if y not in obs]
        if missing:
            incomplete.append(f"{tid}: no value for {missing}; on-track status shown for reported years only")
        pv = pathway_value(base, target, by, ty, ly, shape)
        row.update(latest_year=ly, latest=lv, pathway_latest=pv, gap=lv - pv,
                   time_elapsed=(ly - by) / (ty - by),
                   progress=(lv - base) / (target - base) if target != base else float("nan"))
        if _better(direction, lv, target):
            row["status"] = "target met"
        else:
            row["status"] = "on track" if _better(direction, lv, pv) else "off track"
        if ly < ty and row["status"] != "target met":
            n = ty - ly
            row["required_per_year"] = (target - lv) / n
            if kind == "share":
                row["required_text"] = f"{row['required_per_year']:+.2f} pp/yr"
            elif lv > 0 and target > 0:
                row["required_rate"] = (target / lv) ** (1 / n) - 1
                row["required_text"] = f"{row['required_rate']:+.1%}/yr"
        elif row["status"] == "target met":
            row["required_text"] = "met"
        xs = sorted(obs)
        if len(xs) >= 3:
            slope, icpt = np.polyfit(xs, [obs[x] for x in xs], 1)
            proj = float(icpt + slope * ty)
            row.update(trend_per_year=float(slope), trend_intercept=float(icpt), projected=proj,
                       projection_status="meets target" if _better(direction, proj, target) else "misses target")
        else:
            row["projection_status"] = "too few points"
        if fw == "sbti_aca_s12":
            req = sbti_required_rate(by)
            got = (1 - target / base) / (ty - by) if base > 0 else float("nan")
            if math.isnan(req):
                row["screen"] = "SBTi ACA: base year >= 2030 not covered"
            else:
                ok = got >= req - 1e-9
                row["screen"] = f"SBTi ACA {'pass' if ok else 'FAIL'} ({got:.2%}/yr vs >= {req:.2%}/yr)"
                checks.append(f"{tid}: SBTi cross-sector absolute reduction screen {'passed' if ok else 'not met'}: "
                              f"linear {got:.2%} of base per year vs minimum {req:.2%} for base year {by} "
                              "(SBTi Corporate Manual v2.1 p. 16; screen only, not a validation)")
        rows.append(row)
    tdf = pd.DataFrame(rows)
    ghg = tdf[tdf["kpi_id"].astype(str).str.startswith("ghg_") & ~tdf["kpi_id"].astype(str).str.contains("intensity")]
    if len(ghg) and not (ghg["target_year"] == 2030).any():
        checks.append("ESRS E1 para 34(d): GHG emission reduction targets shall include target values for 2030; "
                      "no GHG target in the register has 2030 as its target year")
    elif len(ghg):
        checks.append("ESRS E1 para 34(d): a 2030 target value exists for "
                      + ", ".join(ghg.loc[ghg["target_year"] == 2030, "target_id"]) + " (2050 'if available' not checked)")
    return TargetReport(targets=tdf, trajectory=pd.DataFrame(traj), checks=checks, incomplete=incomplete,
                        warnings=warnings)


def plot_targets(rep: TargetReport, path: str | Path, ncols: int = 3, title: str | None = None) -> Path:
    import textwrap

    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    t = rep.targets[rep.targets["status"] != "incomplete"]
    if not len(t):
        raise ValueError("no assessable targets to plot")
    nrows = math.ceil(len(t) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.6 * ncols, 2.7 * nrows), squeeze=False)
    col = {"on track": "#2e7d32", "target met": "#1b5e20", "off track": "#c62828"}
    for ax, (_, r) in zip(axes.flat, t.iterrows()):
        tr = rep.trajectory[rep.trajectory["target_id"] == r["target_id"]]
        ax.plot(tr["year"], tr["pathway"], color="#555", lw=1.2, label="pathway")
        a = tr.dropna(subset=["actual"])
        ax.plot(a["year"], a["actual"], "-", color="#4f6f9f", lw=1, alpha=0.6)
        ax.scatter(a["year"], a["actual"], c=[col.get(s, "#9e9e9e") for s in a["status"]], zorder=3, s=22)
        ax.scatter([r["target_year"]], [r["target_value"]], marker="*", s=90, color="#ef6c00", zorder=4, label="target")
        if not math.isnan(r["projected"]):
            xs = [r["base_year"], r["target_year"]]
            ax.plot(xs, [r["trend_intercept"] + r["trend_per_year"] * x for x in xs], "--", color="#4f6f9f",
                    lw=1, label="OLS trend")
        ax.set_title("\n".join(textwrap.wrap(f"{r['target_id']}: {r['name']} [{r['unit']}] - {r['status']}", 46)[:3]),
                     fontsize=8, color=col.get(r["status"], "#333"))
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.3)
    for ax in list(axes.flat)[len(t):]:
        ax.axis("off")
    axes.flat[0].legend(fontsize=6, loc="lower left")
    fig.suptitle(title or "KPI targets: pathway (grey line), actuals (green on track / red off track / grey base), "
                 "target (star), OLS trend (dashed)", fontsize=9)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=140)
    plt.close(fig)
    return path


__all__ = ["PATHWAYS", "TargetError", "TargetReport", "assess_targets", "load_targets", "pathway_value",
           "plot_targets", "sbti_required_rate", "validate_targets"]
