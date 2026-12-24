"""Supplier register and country-risk screening (supplychain module).

The register lists suppliers with country, category, annual spend, tier and criticality. Screening combines
four risk dimensions, each scored 0-100 (higher = more risk):

* ``country``  - governance risk of the supplier's country from the World Bank *Worldwide Governance Indicators*
                 (2025 revision, year 2024, CC BY 4.0): 100 - mean of the available 0-100 governance scores of the
                 chosen dimensions (default: all six). A country missing from the WGI, or without any score in the
                 chosen dimensions, is *unscreened*, never assigned a guessed value.
* ``sector``   - a sector / category risk the user supplies per supplier (0-100). The toolkit bundles no sector
                 index; leave blank if unknown.
* ``audit``    - from the supplier's last audit result: ``pass`` 0, ``minor`` 33, ``major`` 67, ``fail`` 100,
                 ``none`` / blank = not audited (unknown).
* ``conduct``  - from the supplier's code-of-conduct status: ``signed`` 0, ``requested`` 50, ``refused`` 100,
                 blank = unknown.

The composite is the weighted mean over the dimensions that are known for that supplier. Weights are a tool
choice (default country 0.4, sector 0.2, audit 0.25, conduct 0.15). A supplier is *incomplete* when less than
``min_coverage`` of the total weight is known (default 0.5); its composite is still shown but flagged.
Risk bands (tool choice): low < 25, medium 25-50, high 50-75, very high >= 75.

Context: supplier due diligence is part of the OECD Due Diligence Guidance for Responsible Business Conduct
(2018, steps 2-4) and is reported under ESRS S2 (workers in the value chain) and ESRS G1-2 (management of
relationships with suppliers). Those documents do not define a scoring method; the weights, bands and audit
points above are tool choices.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import numpy as np
import pandas as pd

DIMENSIONS = ("country", "sector", "audit", "conduct")
DEFAULT_WEIGHTS = {"country": 0.40, "sector": 0.20, "audit": 0.25, "conduct": 0.15}
WGI_DIMENSIONS = {"va": "Voice and Accountability", "pv": "Political Stability and Absence of Violence/Terrorism",
                  "ge": "Government Effectiveness", "rq": "Regulatory Quality", "rl": "Rule of Law",
                  "cc": "Control of Corruption"}
AUDIT_POINTS = {"pass": 0.0, "minor": 33.0, "major": 67.0, "fail": 100.0}
CONDUCT_POINTS = {"signed": 0.0, "requested": 50.0, "refused": 100.0}
UNKNOWN_TOKENS = {"", "none", "not audited", "unknown", "n/a", "na", "pending"}
BANDS = ((25.0, "low"), (50.0, "medium"), (75.0, "high"), (100.0001, "very high"))
REGISTER_COLS = ["supplier_id", "name", "country_iso3", "category", "tier", "annual_spend_eur", "critical",
                 "sector_risk", "audit_result", "code_of_conduct", "notes"]
TRUE = {"yes", "y", "true", "1", "critical"}
FALSE = {"no", "n", "false", "0", ""}


class SupplyChainDataError(ValueError):
    """Raised when the supplier register or screening options cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_wgi() -> pd.DataFrame:
    """Bundled WGI 2024 governance scores (0-100) by economy."""
    with resources.as_file(resources.files("sustainkit.supplychain") / "data" / "wgi_2024.csv") as p:
        return pd.read_csv(p)


def country_risk(wgi: pd.DataFrame | None = None, dims=None) -> pd.DataFrame:
    """Country governance risk = 100 - mean of the available chosen WGI scores."""
    wgi = load_wgi() if wgi is None else wgi
    dims = list(WGI_DIMENSIONS) if not dims else [d.strip().lower() for d in dims]
    bad = [d for d in dims if d not in WGI_DIMENSIONS]
    if bad:
        raise SupplyChainDataError(f"unknown WGI dimension(s) {bad}; choose from {list(WGI_DIMENSIONS)}")
    out = wgi[["iso3", "economy", "year"]].copy()
    vals = wgi[dims].apply(pd.to_numeric, errors="coerce")
    out["wgi_dims_used"] = vals.notna().sum(axis=1)
    out["wgi_mean_score"] = vals.mean(axis=1, skipna=True)
    out["country_risk"] = 100.0 - out["wgi_mean_score"]
    for d in dims:
        out[d] = vals[d]
    return out


def load_register(path, sheet=None) -> pd.DataFrame:
    df = _read(path, sheet)
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in ("supplier_id", "country_iso3") if c not in df.columns]
    if missing:
        raise SupplyChainDataError(f"supplier register is missing column(s) {missing}; expected {REGISTER_COLS}")
    for c in REGISTER_COLS:
        if c not in df.columns:
            df[c] = ""
    df = df[REGISTER_COLS].apply(lambda s: s.astype(str).str.strip())
    problems = []
    if df["supplier_id"].eq("").any():
        problems.append("blank supplier_id")
    dup = df.loc[df["supplier_id"].duplicated(), "supplier_id"].tolist()
    if dup:
        problems.append(f"duplicate supplier_id {sorted(set(dup))}")
    df["country_iso3"] = df["country_iso3"].str.upper()
    bad_iso = df.loc[~df["country_iso3"].str.fullmatch(r"[A-Z]{3}"), "supplier_id"].tolist()
    if bad_iso:
        problems.append(f"country_iso3 must be a 3-letter code for {bad_iso}")
    spend = pd.to_numeric(df["annual_spend_eur"].str.replace(",", "").replace("", np.nan), errors="coerce")
    bad_spend = df.loc[spend.isna() & df["annual_spend_eur"].ne(""), "supplier_id"].tolist()
    if bad_spend:
        problems.append(f"annual_spend_eur not numeric for {bad_spend}")
    if (spend < 0).any():
        problems.append("negative annual_spend_eur")
    df["annual_spend_eur"] = spend
    sr = pd.to_numeric(df["sector_risk"].replace("", np.nan), errors="coerce")
    bad_sr = df.loc[(sr.isna() & df["sector_risk"].ne("")) | (sr < 0) | (sr > 100), "supplier_id"].tolist()
    if bad_sr:
        problems.append(f"sector_risk must be blank or 0-100 for {bad_sr}")
    df["sector_risk"] = sr
    for col, allowed in (("audit_result", set(AUDIT_POINTS) | UNKNOWN_TOKENS),
                         ("code_of_conduct", set(CONDUCT_POINTS) | UNKNOWN_TOKENS)):
        vals = df[col].str.lower()
        bad = df.loc[~vals.isin(allowed), "supplier_id"].tolist()
        if bad:
            problems.append(f"{col} has unknown value(s) for {bad}; allowed {sorted(allowed - UNKNOWN_TOKENS)} or blank")
        df[col] = vals
    crit = df["critical"].str.lower()
    bad = df.loc[~(crit.isin(TRUE) | crit.isin(FALSE)), "supplier_id"].tolist()
    if bad:
        problems.append(f"critical must be yes/no for {bad}")
    df["critical"] = crit.isin(TRUE)
    if problems:
        raise SupplyChainDataError("supplier register: " + "; ".join(problems))
    return df


def band(x: float) -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "unscreened"
    for lim, name in BANDS:
        if x < lim:
            return name
    return "very high"


def _map_points(s: pd.Series, table: dict) -> pd.Series:
    return s.map(lambda v: table.get(v, np.nan)).astype(float)


def parse_weights(text: str | None) -> dict:
    if not text:
        return dict(DEFAULT_WEIGHTS)
    w = dict(DEFAULT_WEIGHTS)
    for part in text.split(","):
        if not part.strip():
            continue
        k, _, v = part.partition("=")
        k = k.strip().lower()
        if k not in DIMENSIONS:
            raise SupplyChainDataError(f"unknown weight dimension {k!r}; choose from {list(DIMENSIONS)}")
        try:
            w[k] = float(v)
        except ValueError as exc:
            raise SupplyChainDataError(f"weight for {k} is not a number: {v!r}") from exc
    if any(v < 0 for v in w.values()) or sum(w.values()) <= 0:
        raise SupplyChainDataError("weights must be >= 0 and not all zero")
    return w


@dataclass
class ScreeningResult:
    suppliers: pd.DataFrame
    countries: pd.DataFrame
    summary: dict
    weights: dict
    warnings: list = field(default_factory=list)
    company: str = ""

    def to_dict(self) -> dict:
        return {"company": self.company, "weights": self.weights, "summary": self.summary,
                "warnings": self.warnings,
                "suppliers": self.suppliers.replace({np.nan: None}).to_dict(orient="records"),
                "countries": self.countries.replace({np.nan: None}).to_dict(orient="records")}

    def to_markdown(self) -> str:
        s = self.summary
        lines = [f"# Supplier risk screening{' - ' + self.company if self.company else ''}", "",
                 "FICTIONAL example data unless your own register was used. Country risk: Worldwide Governance "
                 "Indicators, World Bank, 2025 revision, year 2024 (CC BY 4.0). Weights, bands and audit points are "
                 "tool choices.", "",
                 f"* Suppliers: {s['n_suppliers']} ({s['n_critical']} critical); screened {s['n_screened']}, "
                 f"incomplete {s['n_incomplete']}, unscreened {s['n_unscreened']}",
                 f"* Spend: {s['total_spend_eur']:,.0f} EUR; spend in high / very high risk: "
                 f"{s['spend_high_or_very_high_eur']:,.0f} EUR ({s['spend_share_high_or_very_high']:.1%}); "
                 f"spend of unscreened or incomplete suppliers: {s['spend_unknown_eur']:,.0f} EUR",
                 f"* Spend-weighted composite risk (screened suppliers): "
                 + ("n/a" if s["spend_weighted_risk"] is None else f"{s['spend_weighted_risk']:.1f}"),
                 f"* Critical suppliers in high / very high risk: {s['n_critical_high']}",
                 f"* Weights: " + ", ".join(f"{k} {v:g}" for k, v in self.weights.items()), ""]
        if self.warnings:
            lines += ["## Warnings", ""] + [f"* {w}" for w in self.warnings] + [""]
        lines += ["## Suppliers", "",
                  "| Supplier | Country | Category | Spend (EUR) | Critical | Country | Sector | Audit | Conduct | Composite | Band | Status | Priority |",
                  "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        f = lambda v: "" if pd.isna(v) else f"{v:.0f}"  # noqa: E731
        for r in self.suppliers.itertuples():
            lines.append(f"| {r.supplier_id} {r.name} | {r.country_iso3} | {r.category} | "
                         f"{'' if pd.isna(r.annual_spend_eur) else format(r.annual_spend_eur, ',.0f')} | "
                         f"{'yes' if r.critical else 'no'} | {f(r.risk_country)} | {f(r.risk_sector)} | "
                         f"{f(r.risk_audit)} | {f(r.risk_conduct)} | {f(r.composite_risk)} | {r.band} | {r.status} | "
                         f"{r.priority} |")
        lines += ["", "## Countries", "",
                  "| Country | Suppliers | Spend (EUR) | WGI governance score | Country risk | Band |",
                  "|---|---|---|---|---|---|"]
        for r in self.countries.itertuples():
            lines.append(f"| {r.country_iso3} {r.economy} | {r.n_suppliers} | {r.spend_eur:,.0f} | "
                         f"{f(r.wgi_mean_score)} | {f(r.country_risk)} | {r.country_band} |")
        return "\n".join(lines) + "\n"


def screen(register: pd.DataFrame, weights: dict | None = None, dims=None, min_coverage: float = 0.5,
           company: str = "", wgi: pd.DataFrame | None = None) -> ScreeningResult:
    weights = dict(DEFAULT_WEIGHTS) if weights is None else dict(weights)
    if not 0 <= min_coverage <= 1:
        raise SupplyChainDataError("min_coverage must be between 0 and 1")
    cr = country_risk(wgi, dims)
    df = register.copy()
    df = df.merge(cr[["iso3", "economy", "wgi_mean_score", "country_risk"]], left_on="country_iso3",
                  right_on="iso3", how="left").drop(columns="iso3")
    df["economy"] = df["economy"].fillna("")
    df["risk_country"] = df["country_risk"]
    df["risk_sector"] = df["sector_risk"].astype(float)
    df["risk_audit"] = _map_points(df["audit_result"], AUDIT_POINTS)
    df["risk_conduct"] = _map_points(df["code_of_conduct"], CONDUCT_POINTS)
    wsum = sum(weights.values())
    num = np.zeros(len(df))
    known = np.zeros(len(df))
    for d in DIMENSIONS:
        v = df[f"risk_{d}"].to_numpy(float)
        ok = ~np.isnan(v)
        num += np.where(ok, v, 0.0) * weights[d]
        known += ok * weights[d]
    df["coverage"] = known / wsum
    df["composite_risk"] = np.where(known > 0, num / np.where(known > 0, known, 1.0), np.nan)
    status = np.where(known <= 0, "unscreened", np.where(df["coverage"] < min_coverage - 1e-12, "incomplete", "screened"))
    df["status"] = status
    df["band"] = [band(x) if st != "unscreened" else "unscreened" for x, st in zip(df["composite_risk"], status)]
    spend = df["annual_spend_eur"].fillna(0.0)
    total = float(spend.sum())
    df["spend_share"] = spend / total if total > 0 else 0.0
    prio = []
    for r in df.itertuples():
        if r.status != "screened":
            prio.append("collect data")
        elif r.band in ("high", "very high"):
            prio.append("priority" if r.critical else "review")
        elif r.critical and r.band == "medium":
            prio.append("monitor")
        else:
            prio.append("routine")
    df["priority"] = prio
    df = df.sort_values(["composite_risk"], ascending=False, na_position="last", kind="mergesort").reset_index(drop=True)

    countries = (df.groupby("country_iso3", sort=False)
                 .agg(economy=("economy", "first"), n_suppliers=("supplier_id", "size"),
                      spend_eur=("annual_spend_eur", lambda s: float(s.fillna(0).sum())),
                      wgi_mean_score=("wgi_mean_score", "first"), country_risk=("risk_country", "first"))
                 .reset_index())
    countries["country_band"] = [band(x) for x in countries["country_risk"]]
    countries = countries.sort_values("spend_eur", ascending=False, kind="mergesort").reset_index(drop=True)

    spend = df["annual_spend_eur"].fillna(0.0)
    high = df["band"].isin(["high", "very high"]) & df["status"].eq("screened")
    unknown = df["status"].ne("screened")
    ok = df["status"].eq("screened") & df["annual_spend_eur"].notna()
    sw = float((df.loc[ok, "composite_risk"] * df.loc[ok, "annual_spend_eur"]).sum() / df.loc[ok, "annual_spend_eur"].sum()) \
        if ok.any() and df.loc[ok, "annual_spend_eur"].sum() > 0 else None
    summary = {
        "n_suppliers": int(len(df)), "n_critical": int(df["critical"].sum()),
        "n_screened": int(df["status"].eq("screened").sum()),
        "n_incomplete": int(df["status"].eq("incomplete").sum()),
        "n_unscreened": int(df["status"].eq("unscreened").sum()),
        "band_counts": {b: int((df["band"].eq(b) & df["status"].eq("screened")).sum())
                        for b in ("low", "medium", "high", "very high")},
        "total_spend_eur": float(spend.sum()),
        "spend_high_or_very_high_eur": float(spend[high].sum()),
        "spend_share_high_or_very_high": float(spend[high].sum() / spend.sum()) if spend.sum() > 0 else 0.0,
        "spend_unknown_eur": float(spend[unknown].sum()),
        "spend_weighted_risk": sw,
        "n_critical_high": int((high & df["critical"]).sum()),
        "n_not_audited": int(df["risk_audit"].isna().sum()),
    }
    warnings = []
    miss = sorted(set(df.loc[df["risk_country"].isna(), "country_iso3"]))
    if miss:
        warnings.append(f"no WGI country score for {miss}; those suppliers have no country-risk dimension")
    if df["annual_spend_eur"].isna().any():
        warnings.append(f"{int(df['annual_spend_eur'].isna().sum())} supplier(s) without annual spend; counted as 0 in spend totals")
    if summary["n_incomplete"]:
        warnings.append(f"{summary['n_incomplete']} supplier(s) incomplete: less than {min_coverage:.0%} of the weight is known")
    cols = ["supplier_id", "name", "country_iso3", "economy", "category", "tier", "annual_spend_eur", "spend_share",
            "critical", "risk_country", "risk_sector", "risk_audit", "risk_conduct", "coverage", "composite_risk",
            "band", "status", "priority", "audit_result", "code_of_conduct", "notes"]
    return ScreeningResult(df[cols], countries, summary, weights, warnings, company)
