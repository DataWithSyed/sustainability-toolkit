"""Saving-measure appraisal (payback, NPV, IRR) and a marginal abatement cost curve (MACC).

Each measure row gives capex, the change in annual O&M cost, a lifetime and annual energy
savings per carrier in columns ``saving_<carrier>_kwh`` (negative = extra use, e.g. the
electricity a heat pump draws). Energy is valued at user-supplied prices per carrier; CO2e is
valued with the ghg module's emission factors (default: UK Government GHG Conversion Factors
2025, location-based electricity ``Electricity: UK`` 0.177 kg CO2e/kWh and ``Natural gas``
0.18296 kg CO2e/kWh gross CV; Scope 1 and 2 only).

Conventions (tool choices, stated in docs/ENERGY.md):

* real discount rate, constant real prices, end-of-year cash flows, no residual value, no tax;
* constant emission factors over the lifetime (a falling grid factor would lower the abatement
  of electricity-saving measures and raise it for measures that add electricity use);
* abatement cost = equivalent annual cost / annual t CO2e, with
  EAC = capex x CRF(r, L) + O&M change - annual energy cost saving (negative = saves money),
  the usual MACC metric;
* measures are appraised independently: savings of measures on the same end use are **not**
  additive. ``interaction_warnings`` flags carriers where the combined savings exceed a share
  of the site's baseline use (default 30 %, tool choice).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from sustainkit.ghg.factors import FactorSet, load_factors

#: carrier -> (ghg activity, unit) in the bundled UK 2025 factor table
DEFAULT_CARRIER_FACTORS = {
    "electricity": ("Electricity: UK", "kWh"),
    "natural_gas": ("Natural gas", "kWh (Gross CV)"),
}
REQUIRED = ["id", "name", "capex", "lifetime_years"]


class MeasureError(ValueError):
    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("measure register problems:\n- " + "\n- ".join(problems))


def saving_columns(df: pd.DataFrame) -> dict[str, str]:
    return {c[len("saving_"):-len("_kwh")]: c for c in df.columns if c.startswith("saving_") and c.endswith("_kwh")}


def load_measures(path: str | Path, sheet: str | int | None = None) -> pd.DataFrame:
    p = Path(path)
    df = pd.read_excel(p, sheet_name=sheet or 0) if p.suffix.lower() in (".xlsx", ".xls") else pd.read_csv(p)
    return validate_measures(df)


def validate_measures(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d.columns = [str(c).strip().lower() for c in d.columns]
    problems = [f"missing column '{c}'" for c in REQUIRED if c not in d.columns]
    sav = saving_columns(d)
    if not sav:
        problems.append("no saving_<carrier>_kwh column")
    if problems:
        raise MeasureError(problems)
    if "annual_om_change" not in d.columns:
        d["annual_om_change"] = 0.0
    if "site" not in d.columns:
        d["site"] = ""
    d["id"] = d["id"].astype(str).str.strip()
    for c in ["capex", "lifetime_years", "annual_om_change", *sav.values()]:
        num = pd.to_numeric(d[c], errors="coerce")
        bad = num.isna() & d[c].notna() & (d[c].astype(str).str.strip() != "")
        for i in d.index[bad]:
            problems.append(f"row {i + 2} ({d.at[i, 'id']}): {c} = {d.at[i, c]!r} is not a number")
        d[c] = num
    for c in sav.values():
        d[c] = d[c].fillna(0.0)
    d["annual_om_change"] = d["annual_om_change"].fillna(0.0)
    for i in d.index:
        mid = d.at[i, "id"]
        if pd.isna(d.at[i, "capex"]) or d.at[i, "capex"] < 0:
            problems.append(f"row {i + 2} ({mid}): capex must be >= 0")
        L = d.at[i, "lifetime_years"]
        if pd.isna(L) or L < 1 or float(L) != int(L):
            problems.append(f"row {i + 2} ({mid}): lifetime_years must be a whole number >= 1")
        if all(d.at[i, c] == 0 for c in sav.values()):
            problems.append(f"row {i + 2} ({mid}): no energy saving on any carrier")
    for mid in d.loc[d["id"].duplicated(), "id"]:
        problems.append(f"duplicate measure id {mid!r}")
    if problems:
        raise MeasureError(problems)
    d["lifetime_years"] = d["lifetime_years"].astype(int)
    return d.reset_index(drop=True)


def crf(rate: float, years: int) -> float:
    """Capital recovery factor."""
    if rate == 0:
        return 1.0 / years
    return rate * (1 + rate) ** years / ((1 + rate) ** years - 1)


def npv(rate: float, capex: float, annual: float, years: int) -> float:
    t = np.arange(1, years + 1)
    return float(-capex + (annual / (1 + rate) ** t).sum())


def irr(capex: float, annual: float, years: int) -> float | None:
    """IRR of -capex followed by ``years`` equal annual flows; None if undefined (no sign change)."""
    if capex <= 0 or annual <= 0:
        return None
    f = lambda r: npv(r, capex, annual, years)  # noqa: E731 - monotone decreasing in r
    lo, hi = -0.99, 10.0
    if f(lo) < 0 or f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def discounted_payback(rate: float, capex: float, annual: float, years: int) -> float | None:
    if capex == 0:
        return 0.0
    if annual <= 0:
        return None
    cum = 0.0
    for t in range(1, years + 1):
        pv = annual / (1 + rate) ** t
        if cum + pv >= capex:
            return t - 1 + (capex - cum) / pv
        cum += pv
    return None


@dataclass
class Appraisal:
    table: pd.DataFrame
    discount_rate: float
    prices: dict[str, float]
    factors_kg_per_kwh: dict[str, float]
    currency: str = "EUR"
    warnings: list[str] = field(default_factory=list)

    def macc(self) -> pd.DataFrame:
        """Measures with positive abatement, sorted by abatement cost (MACC order)."""
        t = self.table[self.table["annual_tco2e"] > 0].sort_values("abatement_cost_per_tco2e")
        t = t.assign(cum_tco2e=t["annual_tco2e"].cumsum())
        return t.reset_index(drop=True)

    def summary(self) -> dict:
        t = self.table
        m = self.macc()
        neg = m[m["abatement_cost_per_tco2e"] < 0]
        return {"measures": int(len(t)), "capex": float(t["capex"].sum()),
                "annual_tco2e_if_all_independent": float(t["annual_tco2e"].sum()),
                "npv_positive": int((t["npv"] > 0).sum()),
                "negative_cost_tco2e": float(neg["annual_tco2e"].sum()),
                "total_npv": float(t["npv"].sum())}

    def to_markdown(self, title: str = "Energy saving measures") -> str:
        c = self.currency
        lines = [f"# {title}", "",
                 f"Real discount rate {100 * self.discount_rate:.1f} %, constant real prices "
                 + ", ".join(f"{k} {v:.3f} {c}/kWh" for k, v in self.prices.items())
                 + "; emission factors " + ", ".join(f"{k} {v:.5f} kg CO2e/kWh" for k, v in self.factors_kg_per_kwh.items()) + ".", "",
                 f"| id | measure | capex ({c}) | net annual saving ({c}) | simple payback (y) | NPV ({c}) | IRR | t CO2e/yr | {c}/t CO2e |",
                 "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
        f = lambda v, fmt: "n/a" if v is None or (isinstance(v, float) and not np.isfinite(v)) else format(v, fmt)  # noqa: E731
        for _, r in self.table.sort_values("abatement_cost_per_tco2e").iterrows():
            lines.append(f"| {r['id']} | {r['name']} | {r['capex']:,.0f} | {r['net_annual_saving']:,.0f} | "
                         f"{f(r['simple_payback_years'], '.1f')} | {r['npv']:,.0f} | "
                         f"{'n/a' if r['irr'] is None or pd.isna(r['irr']) else format(100 * r['irr'], '.1f') + ' %'} | "
                         f"{r['annual_tco2e']:.1f} | {f(r['abatement_cost_per_tco2e'], ',.0f')} |")
        s = self.summary()
        lines += ["", f"Total capex {s['capex']:,.0f} {c}; {s['npv_positive']} of {s['measures']} measures have NPV > 0; "
                  f"{s['negative_cost_tco2e']:.1f} t CO2e/yr abated at negative cost; "
                  f"{s['annual_tco2e_if_all_independent']:.1f} t CO2e/yr if all were independent (they may not be)."]
        if self.warnings:
            lines += ["", "Warnings:"] + [f"- {w}" for w in self.warnings]
        return "\n".join(lines) + "\n"


def carrier_factors(carriers, factors: FactorSet | None = None,
                    mapping: dict[str, tuple[str, str]] | None = None,
                    overrides: dict[str, float] | None = None) -> dict[str, float]:
    """kg CO2e per kWh for each carrier (override > mapping lookup in the ghg factor set)."""
    mapping = {**DEFAULT_CARRIER_FACTORS, **(mapping or {})}
    overrides = overrides or {}
    out, problems = {}, []
    fs = None
    for c in carriers:
        if c in overrides:
            out[c] = float(overrides[c])
            continue
        if c not in mapping:
            problems.append(f"no emission factor mapping for carrier {c!r}; pass factor_overrides or mapping")
            continue
        fs = fs or factors or load_factors()
        row, mult = fs.lookup(*mapping[c])
        out[c] = float(row["kg_co2e"]) * mult
    if problems:
        raise MeasureError(problems)
    return out


def appraise(measures: pd.DataFrame, prices: dict[str, float], discount_rate: float = 0.08, *,
             factors: FactorSet | None = None, mapping: dict[str, tuple[str, str]] | None = None,
             factor_overrides: dict[str, float] | None = None, currency: str = "EUR",
             baseline_kwh: dict[tuple[str, str], float] | None = None,
             interaction_share: float = 0.30) -> Appraisal:
    """Appraise every measure; ``baseline_kwh[(site, carrier)]`` enables the interaction check."""
    m = validate_measures(measures)
    sav = saving_columns(m)
    missing = [c for c in sav if c not in prices]
    if missing:
        raise MeasureError([f"no energy price for carrier(s) {missing}"])
    kg = carrier_factors(sav, factors, mapping, factor_overrides)
    rows = []
    for _, r in m.iterrows():
        energy_value = sum(r[col] * prices[c] for c, col in sav.items())
        annual_t = sum(r[col] * kg[c] for c, col in sav.items()) / 1000.0
        net = energy_value - r["annual_om_change"]
        L, capex = int(r["lifetime_years"]), float(r["capex"])
        eac = capex * crf(discount_rate, L) - net
        rows.append({
            "id": r["id"], "name": r["name"], "site": r["site"], "capex": capex, "lifetime_years": L,
            **{f"saving_{c}_kwh": float(r[col]) for c, col in sav.items()},
            "annual_energy_value": energy_value, "annual_om_change": float(r["annual_om_change"]),
            "net_annual_saving": net,
            "simple_payback_years": capex / net if net > 0 else (0.0 if capex == 0 else float("nan")),
            "discounted_payback_years": discounted_payback(discount_rate, capex, net, L),
            "npv": npv(discount_rate, capex, net, L), "irr": irr(capex, net, L),
            "equivalent_annual_cost": eac, "annual_tco2e": annual_t, "lifetime_tco2e": annual_t * L,
            "abatement_cost_per_tco2e": eac / annual_t if annual_t > 0 else float("nan"),
        })
    t = pd.DataFrame(rows)
    warnings = []
    for _, r in t[t["annual_tco2e"] <= 0].iterrows():
        warnings.append(f"{r['id']}: no net CO2e reduction with these factors; left out of the MACC")
    if baseline_kwh:
        for (site, carrier), base in baseline_kwh.items():
            col = f"saving_{carrier}_kwh"
            if col not in t.columns or not base:
                continue
            tot = t.loc[t["site"] == site, col].clip(lower=0).sum()
            if tot > interaction_share * base:
                ids = ", ".join(t.loc[(t["site"] == site) & (t[col] > 0), "id"])
                warnings.append(f"{site} / {carrier}: measures {ids} together save {tot:,.0f} kWh = "
                                f"{100 * tot / base:.0f} % of the {base:,.0f} kWh baseline; savings on the same end use "
                                "are not additive - appraise the combination")
    return Appraisal(t, discount_rate, dict(prices), kg, currency, warnings)
