"""Site water balance and ESRS E3-4 / GRI 303 metrics.

Definitions used (cited; where the standards are silent the tool choice is labelled):

- Withdrawal, discharge and consumption follow GRI 303: Water and Effluents 2018 (303-3, 303-4, 303-5):
  consumption = withdrawal - discharge. GRI 303-3/303-4 break withdrawal and discharge down by source /
  destination (surface water, groundwater, seawater, produced water, third-party water) and freshwater
  (<= 1,000 mg/L total dissolved solids) vs other water.
- ESRS E3-4 (Del. Reg. (EU) 2023/2772, ESRS E3 paras 28-29) asks, for own operations: (a) total water
  consumption in m3, (b) consumption in areas at water risk including areas of high water stress,
  (c) total water recycled and reused, (d) total water stored and changes in storage, and para 29 water
  intensity in m3 per million EUR net revenue. AR 28: (b) covers areas identified as material; AR 29: the
  share obtained from direct measurement vs estimates should be explained (reported here as data basis shares).
- Area at water risk: the user supplies each site's WRI Aqueduct baseline water stress category; "high"
  (40-80 %) and "extremely high" (> 80 %) count as high water stress (the GRI 303 reference), and a site can
  also be flagged at risk explicitly (`at_water_risk`). The toolkit bundles no Aqueduct data.
- Balance closure (tool choice): consumption should be explained by the change in storage plus reported
  losses (evaporation, water in product, other). The rest is "unaccounted"; above a tolerance (default 10 %
  of withdrawal) a warning is raised, because it usually means a missing meter or a leak.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

FLOWS = ("withdrawal", "discharge", "recycled", "storage_start", "storage_end", "loss")
SOURCES = ("surface", "groundwater", "seawater", "produced", "third_party", "rainwater")
LOSS_TYPES = ("evaporation", "product", "other")
QUALITIES = ("freshwater", "other", "")
BASES = ("measured", "estimated", "modelled")
STRESS = ("low", "low-medium", "medium-high", "high", "extremely high", "arid and low water use", "unknown")
STRESS_AT_RISK = ("high", "extremely high")
FLOW_COLS = ["site_id", "year", "flow", "category", "quality", "volume_m3", "basis"]


class WaterDataError(ValueError):
    """Raised when the water input data cannot be used."""


@dataclass
class WaterConfig:
    unaccounted_tolerance: float = 0.10  # share of withdrawal (tool choice)


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0)
    return pd.read_csv(p)


def load_flows(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def load_sites(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def load_revenue(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def validate_flows(flows: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Normalise the flows table; raise on unusable data, return (clean, warnings)."""
    missing = [c for c in ("site_id", "year", "flow", "volume_m3") if c not in flows.columns]
    if missing:
        raise WaterDataError(f"flows table is missing columns: {', '.join(missing)}")
    f = flows.copy()
    for c in ("category", "quality", "basis"):
        if c not in f.columns:
            f[c] = ""
    f = f[FLOW_COLS]
    for c in ("site_id", "flow", "category", "quality", "basis"):
        f[c] = f[c].fillna("").astype(str).str.strip()
    f["flow"] = f["flow"].str.lower()
    f["category"] = f["category"].str.lower()
    f["quality"] = f["quality"].str.lower()
    f["basis"] = f["basis"].str.lower().replace("", "estimated")
    problems = []
    bad = sorted(set(f["flow"]) - set(FLOWS))
    if bad:
        problems.append(f"unknown flow types {bad}; allowed {list(FLOWS)}")
    f["year"] = pd.to_numeric(f["year"], errors="coerce")
    f["volume_m3"] = pd.to_numeric(f["volume_m3"], errors="coerce")
    if f["year"].isna().any():
        problems.append(f"{int(f['year'].isna().sum())} rows without a valid year")
    if f["volume_m3"].isna().any():
        problems.append(f"{int(f['volume_m3'].isna().sum())} rows without a numeric volume_m3")
    if (f["volume_m3"] < 0).any():
        problems.append("negative volumes are not allowed (record discharges as positive 'discharge' rows)")
    if problems:
        raise WaterDataError("; ".join(problems))
    f["year"] = f["year"].astype(int)
    f["volume_m3"] = f["volume_m3"].astype(float)
    warnings = []
    wd = f["flow"].isin(["withdrawal", "discharge"])
    badcat = sorted(set(f.loc[wd, "category"]) - set(SOURCES) - {""})
    if badcat:
        warnings.append(f"unrecognised source/destination categories {badcat} (kept, reported as given)")
    badq = sorted(set(f.loc[wd, "quality"]) - set(QUALITIES))
    if badq:
        warnings.append(f"unrecognised water quality values {badq} (use 'freshwater' or 'other')")
    nq = int((wd & (f["quality"] == "")).sum())
    if nq:
        warnings.append(f"{nq} withdrawal/discharge rows without quality: freshwater share is incomplete")
    badb = sorted(set(f["basis"]) - set(BASES))
    if badb:
        warnings.append(f"unrecognised data basis {badb}; allowed {list(BASES)}")
    badl = sorted(set(f.loc[f["flow"] == "loss", "category"]) - set(LOSS_TYPES) - {""})
    if badl:
        warnings.append(f"unrecognised loss types {badl}")
    return f, warnings


def validate_sites(sites: pd.DataFrame | None, site_ids) -> tuple[pd.DataFrame, list[str]]:
    warnings = []
    if sites is None or sites.empty:
        s = pd.DataFrame({"site_id": sorted(set(site_ids))})
        warnings.append("no site table: water stress unknown for every site, ESRS E3-4 (b) is incomplete")
    else:
        if "site_id" not in sites.columns:
            raise WaterDataError("site table needs a site_id column")
        s = sites.copy()
        s["site_id"] = s["site_id"].astype(str).str.strip()
    if "water_stress" not in s.columns:
        s["water_stress"] = "unknown"
    s["water_stress"] = s["water_stress"].fillna("unknown").astype(str).str.strip().str.lower()
    bad = sorted(set(s["water_stress"]) - set(STRESS))
    if bad:
        raise WaterDataError(f"unknown water_stress categories {bad}; use the WRI Aqueduct labels {list(STRESS)}")
    if "at_water_risk" not in s.columns:
        s["at_water_risk"] = False
    s["at_water_risk"] = s["at_water_risk"].map(lambda v: str(v).strip().lower() in ("true", "1", "yes", "y"))
    s["area_at_risk"] = s["water_stress"].isin(STRESS_AT_RISK) | s["at_water_risk"]
    missing = sorted(set(site_ids) - set(s["site_id"]))
    if missing:
        warnings.append(f"sites missing from the site table (stress unknown): {missing}")
        s = pd.concat([s, pd.DataFrame({"site_id": missing, "water_stress": "unknown", "at_water_risk": False,
                                        "area_at_risk": False})], ignore_index=True)
    unk = sorted(s.loc[s["water_stress"] == "unknown", "site_id"])
    if unk and not (sites is None or sites.empty):
        warnings.append(f"water stress unknown for {unk}: check WRI Aqueduct; E3-4 (b) may be understated")
    return s, warnings


@dataclass
class WaterResult:
    site_balance: pd.DataFrame
    totals: pd.DataFrame
    withdrawal_by_source: pd.DataFrame
    warnings: list[str] = field(default_factory=list)

    def to_markdown(self) -> str:
        t = self.totals
        lines = ["# Water balance and ESRS E3-4 metrics", ""]
        lines.append("| Year | Withdrawal m3 | Discharge m3 | Consumption m3 | ...in areas at water risk m3 | Recycled/reused m3 | Stored (end) m3 | Change in storage m3 | Intensity m3/EUR m | Measured share |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for _, r in t.iterrows():
            inten = "n/a" if pd.isna(r["intensity_m3_per_eur_m"]) else f"{r['intensity_m3_per_eur_m']:,.1f}"
            lines.append(f"| {int(r['year'])} | {r['withdrawal_m3']:,.0f} | {r['discharge_m3']:,.0f} | {r['consumption_m3']:,.0f} | "
                         f"{r['consumption_at_risk_m3']:,.0f} | {r['recycled_m3']:,.0f} | {r['stored_end_m3']:,.0f} | "
                         f"{r['storage_change_m3']:+,.0f} | {inten} | {r['measured_share']:.0%} |")
        lines += ["", "## Site balance", "",
                  "| Site | Year | Stress | Withdrawal | Discharge | Consumption | Storage change | Losses | Unaccounted | Unaccounted % of withdrawal |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for _, r in self.site_balance.iterrows():
            ua = "n/a" if pd.isna(r["unaccounted_share"]) else f"{r['unaccounted_share']:.1%}"
            lines.append(f"| {r['site_id']} | {int(r['year'])} | {r['water_stress']}{' (at risk)' if r['area_at_risk'] else ''} | "
                         f"{r['withdrawal_m3']:,.0f} | {r['discharge_m3']:,.0f} | {r['consumption_m3']:,.0f} | {r['storage_change_m3']:+,.0f} | "
                         f"{r['losses_m3']:,.0f} | {r['unaccounted_m3']:+,.0f} | {ua} |")
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "Definitions: GRI 303-3/4/5 (consumption = withdrawal - discharge); ESRS E3-4 paras 28-29. "
                  "Areas at water risk = WRI Aqueduct baseline water stress 'high' / 'extremely high' or flagged by the user."]
        return "\n".join(lines) + "\n"


def _sum(f: pd.DataFrame, flow: str, by=("site_id", "year")) -> pd.Series:
    return f[f["flow"] == flow].groupby(list(by))["volume_m3"].sum()


def compute(flows: pd.DataFrame, sites: pd.DataFrame | None = None, revenue: pd.DataFrame | None = None,
            config: WaterConfig | None = None) -> WaterResult:
    cfg = config or WaterConfig()
    f, warnings = validate_flows(flows)
    s, w2 = validate_sites(sites, f["site_id"].unique())
    warnings += w2
    keys = f[["site_id", "year"]].drop_duplicates().set_index(["site_id", "year"]).index
    sb = pd.DataFrame(index=keys).sort_index()
    for flow, col in (("withdrawal", "withdrawal_m3"), ("discharge", "discharge_m3"), ("recycled", "recycled_m3"),
                      ("loss", "losses_m3")):
        sb[col] = _sum(f, flow).reindex(sb.index).fillna(0.0)
    st0, st1 = _sum(f, "storage_start"), _sum(f, "storage_end")
    sb["stored_start_m3"] = st0.reindex(sb.index)
    sb["stored_end_m3"] = st1.reindex(sb.index)
    sb["storage_change_m3"] = (sb["stored_end_m3"] - sb["stored_start_m3"]).fillna(0.0)
    sb["consumption_m3"] = sb["withdrawal_m3"] - sb["discharge_m3"]
    sb["unaccounted_m3"] = sb["consumption_m3"] - sb["storage_change_m3"] - sb["losses_m3"]
    sb["unaccounted_share"] = np.where(sb["withdrawal_m3"] > 0, sb["unaccounted_m3"] / sb["withdrawal_m3"].where(sb["withdrawal_m3"] > 0), np.nan)
    sb = sb.reset_index().merge(s[["site_id", "water_stress", "area_at_risk"]], on="site_id", how="left")
    for _, r in sb.iterrows():
        if r["consumption_m3"] < 0:
            warnings.append(f"{r['site_id']} {r['year']}: discharge exceeds withdrawal (negative consumption); check for unmetered inflows such as rainwater")
        if pd.notna(r["unaccounted_share"]) and abs(r["unaccounted_share"]) > cfg.unaccounted_tolerance:
            warnings.append(f"{r['site_id']} {r['year']}: balance does not close, unaccounted {r['unaccounted_m3']:+,.0f} m3 "
                            f"({r['unaccounted_share']:+.1%} of withdrawal > {cfg.unaccounted_tolerance:.0%} tolerance)")
        if pd.isna(r["stored_start_m3"]) != pd.isna(r["stored_end_m3"]):
            warnings.append(f"{r['site_id']} {r['year']}: only one of storage_start / storage_end given, change in storage set to 0")

    fr = f[f["flow"].isin(["withdrawal", "discharge"])]
    fresh = fr[fr["quality"] == "freshwater"].groupby(["year", "flow"])["volume_m3"].sum().unstack(fill_value=0.0)
    years = sorted(sb["year"].unique())
    g = sb.groupby("year")
    t = pd.DataFrame({
        "withdrawal_m3": g["withdrawal_m3"].sum(),
        "discharge_m3": g["discharge_m3"].sum(),
        "consumption_m3": g["consumption_m3"].sum(),
        "consumption_at_risk_m3": sb[sb["area_at_risk"]].groupby("year")["consumption_m3"].sum().reindex(years).fillna(0.0),
        "recycled_m3": g["recycled_m3"].sum(),
        "stored_end_m3": g["stored_end_m3"].sum(min_count=1).fillna(0.0),
        "storage_change_m3": g["storage_change_m3"].sum(),
    }).reindex(years)
    t["freshwater_withdrawal_m3"] = fresh.get("withdrawal", pd.Series(dtype=float)).reindex(years).fillna(0.0)
    t["freshwater_share_of_withdrawal"] = t["freshwater_withdrawal_m3"] / t["withdrawal_m3"].where(t["withdrawal_m3"] > 0)
    t["recycling_rate"] = t["recycled_m3"] / (t["withdrawal_m3"] + t["recycled_m3"]).where((t["withdrawal_m3"] + t["recycled_m3"]) > 0)
    t["consumption_ml"] = t["consumption_m3"] / 1000.0
    basis = f[f["flow"].isin(["withdrawal", "discharge"])].groupby(["year", "basis"])["volume_m3"].sum().unstack(fill_value=0.0)
    tot = basis.sum(axis=1)
    t["measured_share"] = (basis.get("measured", pd.Series(0.0, index=basis.index)) / tot.where(tot > 0)).reindex(years)
    t["net_revenue_eur_m"] = np.nan
    t["intensity_m3_per_eur_m"] = np.nan
    if revenue is not None and not revenue.empty:
        if not {"year", "net_revenue_eur_m"} <= set(revenue.columns):
            raise WaterDataError("revenue table needs year and net_revenue_eur_m")
        rv = revenue.assign(year=pd.to_numeric(revenue["year"], errors="coerce")).dropna(subset=["year"])
        rv = rv.set_index(rv["year"].astype(int))
        t["net_revenue_eur_m"] = pd.to_numeric(rv["net_revenue_eur_m"], errors="coerce").reindex(years)
        bad = t["net_revenue_eur_m"].isna() | (t["net_revenue_eur_m"] <= 0)
        if bad.any():
            warnings.append(f"no positive net revenue for {list(t.index[bad])}: ESRS E3-4 para 29 intensity incomplete")
        t["intensity_m3_per_eur_m"] = t["consumption_m3"] / t["net_revenue_eur_m"].where(~bad)
        if "production" in rv.columns:
            t["production"] = pd.to_numeric(rv["production"], errors="coerce").reindex(years)
            t["consumption_m3_per_production_unit"] = t["consumption_m3"] / t["production"].where(t["production"] > 0)
            t["production_unit"] = rv.get("production_unit", pd.Series("", index=rv.index)).reindex(years)
    else:
        warnings.append("no revenue table: ESRS E3-4 para 29 intensity not computed")
    t["consumption_yoy_pct"] = t["consumption_m3"].pct_change() * 100
    t = t.reset_index().rename(columns={"index": "year"})
    by_src = fr[fr["flow"] == "withdrawal"].assign(category=lambda d: d["category"].replace("", "unspecified")) \
        .pivot_table(index=["site_id", "year"], columns="category", values="volume_m3", aggfunc="sum", fill_value=0.0).reset_index()
    by_src.columns.name = None
    return WaterResult(site_balance=sb, totals=t, withdrawal_by_source=by_src, warnings=warnings)
