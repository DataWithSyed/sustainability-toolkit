"""Energy baseline from monthly meter or bill data, normalised by degree days and production.

Model: ordinary least squares ``kWh = b0 + b1*x1 + ... `` per site and carrier over a baseline
period, with user-chosen independent variables (typically heating/cooling degree days and a
production driver). Savings in a reporting period are *avoided energy use* in the IPMVP sense:
the baseline model run with reporting-period conditions minus metered use (EVO, IPMVP Core
Concepts, 2022; Option C whole-facility approach).

Goodness-of-fit is reported with the ASHRAE Guideline 14-2014 statistics, using n - p degrees of
freedom (p = number of model parameters):

* CV(RMSE) = sqrt(sum((y - yhat)^2) / (n - p)) / mean(y)
* NMBE = sum(y - yhat) / ((n - p) * mean(y))
* net determination bias = sum(yhat - y) / sum(y) (Guideline 14 clause 5.2.10: <= 0.005 %)

Guideline 14-2014 clause 5.3.2.1(e) caps the baseline CV(RMSE) for energy use at 20 % when fewer
than 12 months of post-retrofit data are used, 25 % for 12-60 months and 30 % beyond (as quoted
by Granderson & Price, LBNL-6962E, 2013). The fractional-savings-uncertainty test of the
guideline is **not** implemented. Degree days are an input; the toolkit does not bundle weather
data. ``degree_days_from_temperatures`` uses the simple daily-mean method (tool choice; the
default 15.5 degC base is the traditional UK convention described in CIBSE TM41:2006).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

REQUIRED = ["site", "carrier", "period", "kwh"]
G14_NET_BIAS_LIMIT = 0.00005  # 0.005 %


class MeterDataError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("meter data problems:\n- " + "\n- ".join(problems))


def load_meter(path: str | Path, sheet: str | int | None = None) -> pd.DataFrame:
    p = Path(path)
    df = pd.read_excel(p, sheet_name=sheet or 0) if p.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(p)
    return validate_meter(df)


def validate_meter(df: pd.DataFrame) -> pd.DataFrame:
    """Normalise columns, parse periods (YYYY-MM) and list every problem at once."""
    d = df.copy()
    d.columns = [str(c).strip().lower() for c in d.columns]
    problems = [f"missing column '{c}'" for c in REQUIRED if c not in d.columns]
    if problems:
        raise MeterDataError(problems)
    d["site"] = d["site"].astype(str).str.strip()
    d["carrier"] = d["carrier"].astype(str).str.strip().str.lower().str.replace(" ", "_")
    per = pd.to_datetime(d["period"].astype(str).str.strip(), format="%Y-%m", errors="coerce")
    for i in d.index[per.isna()]:
        problems.append(f"row {i + 2}: period {d.at[i, 'period']!r} is not YYYY-MM")
    d["period"] = per.dt.to_period("M")
    for c in [c for c in d.columns if c not in ("site", "carrier", "period", "note", "unit")]:
        num = pd.to_numeric(d[c], errors="coerce")
        bad = num.isna() & d[c].notna() & (d[c].astype(str).str.strip() != "")
        for i in d.index[bad]:
            problems.append(f"row {i + 2}: {c} = {d.at[i, c]!r} is not a number")
        d[c] = num
    for i in d.index[d["kwh"] < 0]:
        problems.append(f"row {i + 2}: kwh is negative")
    for c in ("hdd", "cdd"):
        if c in d.columns:
            for i in d.index[d[c] < 0]:
                problems.append(f"row {i + 2}: {c} is negative")
    dup = d.duplicated(["site", "carrier", "period"], keep=False) & d["period"].notna()
    for (s, c, p), _ in d[dup].groupby(["site", "carrier", "period"]):
        problems.append(f"duplicate period {p} for {s} / {c}")
    if problems:
        raise MeterDataError(problems)
    return d.sort_values(["site", "carrier", "period"]).reset_index(drop=True)


def degree_days_from_temperatures(daily: pd.DataFrame, base_heating: float = 15.5,
                                  base_cooling: float = 22.0) -> pd.DataFrame:
    """Monthly HDD/CDD from daily mean temperatures (columns ``date``, ``t_mean``), simple mean method."""
    d = daily.copy()
    d["date"] = pd.to_datetime(d["date"])
    t = pd.to_numeric(d["t_mean"], errors="coerce")
    d["hdd"] = np.maximum(base_heating - t, 0.0)
    d["cdd"] = np.maximum(t - base_cooling, 0.0)
    d["period"] = d["date"].dt.to_period("M")
    g = d.groupby("period")
    out = g[["hdd", "cdd"]].sum()
    out["days"] = g.size()
    return out.reset_index()


@dataclass
class BaselineModel:
    site: str
    carrier: str
    variables: list[str]
    coef: dict[str, float]
    n: int
    p: int
    r2: float
    cv_rmse: float
    nmbe: float
    net_determination_bias: float
    baseline_start: str
    baseline_end: str
    residuals: pd.DataFrame = field(repr=False, default_factory=pd.DataFrame)

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        missing = [v for v in self.variables if v not in df.columns]
        if missing:
            raise MeterDataError([f"prediction data lacks variable(s) {missing}"])
        y = np.full(len(df), self.coef["intercept"], dtype=float)
        for v in self.variables:
            y = y + self.coef[v] * df[v].to_numpy(float)
        return y

    def g14_check(self, post_months: int = 12) -> dict:
        """ASHRAE Guideline 14-2014 baseline criteria (CV(RMSE) by post-retrofit data length; net bias)."""
        if post_months < 12:
            limit = 0.20
        elif post_months <= 60:
            limit = 0.25
        else:
            limit = 0.30
        return {
            "cv_rmse": self.cv_rmse, "cv_rmse_limit": limit, "cv_rmse_ok": bool(self.cv_rmse <= limit),
            "net_determination_bias": self.net_determination_bias,
            "net_bias_ok": bool(abs(self.net_determination_bias) <= G14_NET_BIAS_LIMIT),
            "enough_data": bool(self.n >= 12),
            "passes": bool(self.cv_rmse <= limit and abs(self.net_determination_bias) <= G14_NET_BIAS_LIMIT and self.n >= 12),
        }

    def summary(self) -> dict:
        return {"site": self.site, "carrier": self.carrier, "variables": "+".join(self.variables) or "(mean only)",
                **{f"b_{k}": v for k, v in self.coef.items()}, "n": self.n, "r2": self.r2,
                "cv_rmse": self.cv_rmse, "nmbe": self.nmbe, "net_determination_bias": self.net_determination_bias,
                "baseline": f"{self.baseline_start}..{self.baseline_end}"}


def _select(df: pd.DataFrame, site: str, carrier: str, start: str | None, end: str | None) -> pd.DataFrame:
    d = df[(df["site"] == site) & (df["carrier"] == carrier.lower().replace(" ", "_"))]
    if start:
        d = d[d["period"] >= pd.Period(start, "M")]
    if end:
        d = d[d["period"] <= pd.Period(end, "M")]
    return d


def fit_baseline(df: pd.DataFrame, site: str, carrier: str, variables: list[str] | tuple[str, ...] = ("hdd",),
                 start: str | None = None, end: str | None = None) -> BaselineModel:
    """OLS baseline for one site and carrier over [start, end] (YYYY-MM, inclusive)."""
    d = _select(df, site, carrier, start, end)
    variables = list(variables)
    problems = [f"variable '{v}' not in meter data" for v in variables if v not in d.columns]
    if problems:
        raise MeterDataError(problems)
    d = d.dropna(subset=["kwh", *variables])
    n, p = len(d), len(variables) + 1
    if n <= p:
        raise MeterDataError([f"{site} / {carrier}: {n} baseline months for {p} parameters"])
    X = np.column_stack([np.ones(n)] + [d[v].to_numpy(float) for v in variables])
    y = d["kwh"].to_numpy(float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ beta
    res = y - yhat
    ybar = y.mean()
    ss_tot = float(((y - ybar) ** 2).sum())
    r2 = 1 - float((res**2).sum()) / ss_tot if ss_tot > 0 else float("nan")
    cv = float(np.sqrt((res**2).sum() / (n - p)) / ybar) if ybar else float("nan")
    nmbe = float(res.sum() / ((n - p) * ybar)) if ybar else float("nan")
    ndb = float((yhat - y).sum() / y.sum()) if y.sum() else float("nan")
    coef = {"intercept": float(beta[0]), **{v: float(b) for v, b in zip(variables, beta[1:])}}
    resid = pd.DataFrame({"period": d["period"].astype(str).to_numpy(), "actual_kwh": y, "model_kwh": yhat})
    return BaselineModel(site, d["carrier"].iloc[0], variables, coef, n, p, r2, cv, nmbe, ndb,
                         str(d["period"].min()), str(d["period"].max()), resid)


def avoided_energy(model: BaselineModel, df: pd.DataFrame, start: str | None = None,
                   end: str | None = None) -> pd.DataFrame:
    """Per-month adjusted baseline, actual and avoided energy (baseline - actual) in a reporting period."""
    d = _select(df, model.site, model.carrier, start, end).dropna(subset=["kwh", *model.variables])
    out = pd.DataFrame({"period": d["period"].astype(str).to_numpy(), "actual_kwh": d["kwh"].to_numpy(float),
                        "adjusted_baseline_kwh": model.predict(d)})
    out["avoided_kwh"] = out["adjusted_baseline_kwh"] - out["actual_kwh"]
    return out


def savings_summary(model: BaselineModel, report: pd.DataFrame) -> dict:
    tot_b = float(report["adjusted_baseline_kwh"].sum())
    tot_a = float(report["actual_kwh"].sum())
    return {"months": int(len(report)), "adjusted_baseline_kwh": tot_b, "actual_kwh": tot_a,
            "avoided_kwh": tot_b - tot_a, "avoided_pct": 100 * (tot_b - tot_a) / tot_b if tot_b else float("nan"),
            "g14": model.g14_check(post_months=len(report))}
