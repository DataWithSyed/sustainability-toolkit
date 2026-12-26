"""Environmental impact screening: inputs / outputs inventory and aspect significance.

An *aspects and impacts register* lists, for each activity at a site, the environmental aspects
(interactions with the environment) as inputs (energy, water, materials) or outputs (emissions to
air, discharges to water, waste, noise, products), the environmental impact each aspect can cause,
and a screening rating.

Significance (a tool choice; ISO 14001:2015 clause 6.1.2 requires the organisation to determine
significance criteria but does not prescribe a formula):

    score = severity x likelihood x extent        (each rated 1-5, half steps allowed)

* severity   1 negligible ... 5 severe / irreversible
* likelihood 1 rare ... 5 continuous / certain
* extent     1 local (within the site) ... 5 global; blank extent is treated as 1 and flagged

Bands (tool choice): score < 8 low, 8-17.9 medium, 18-44.9 high, >= 45 very high.
An aspect is *significant* if its score >= ``significant_threshold`` (default 18), or if it is
subject to a legal or permit requirement and its compliance status is not ``compliant``
(legal override, enabled by default).

Operating condition: normal, abnormal (start-up, shut-down, maintenance) or emergency.
Condition: actual (occurring) or potential.

Missing ratings are *incomplete*: the aspect is listed, left out of scores and rankings, never
counted as 0. ``n/a`` marks a rating that does not apply.

Quantities are optional inventory data. They are summed by flow type, aspect category and unit;
units are never converted, and aspects without a quantity are counted, not assumed.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

FLOW_TYPES = ("input", "output")
FLOW_ALIASES = {"input": "input", "inputs": "input", "in": "input", "output": "output", "outputs": "output",
                "out": "output"}
CONDITIONS = ("normal", "abnormal", "emergency")
CONDITION_ALIASES = {"normal": "normal", "n": "normal", "routine": "normal", "abnormal": "abnormal",
                     "a": "abnormal", "start-up": "abnormal", "startup": "abnormal", "shutdown": "abnormal",
                     "shut-down": "abnormal", "maintenance": "abnormal", "emergency": "emergency", "e": "emergency"}
ACTUAL_POTENTIAL = ("actual", "potential")
COMPLIANCE = ("compliant", "non-compliant", "unknown", "not applicable")
COMPLIANCE_ALIASES = {"compliant": "compliant", "yes": "compliant", "ok": "compliant",
                      "non-compliant": "non-compliant", "noncompliant": "non-compliant", "non compliant": "non-compliant",
                      "no": "non-compliant", "breach": "non-compliant", "unknown": "unknown", "?": "unknown",
                      "not applicable": "not applicable", "n/a": "not applicable", "na": "not applicable",
                      "none": "not applicable"}
CATEGORIES = {
    "energy": "Energy use",
    "water": "Water use",
    "materials": "Material and resource use",
    "air": "Emissions to air",
    "ghg": "Greenhouse gas emissions",
    "water_discharge": "Discharges to water",
    "waste": "Waste generation",
    "hazardous": "Hazardous substances and spills",
    "noise": "Noise, vibration, odour, light",
    "land": "Land use, soil and biodiversity",
    "product": "Products and end of life",
}
CATEGORY_ALIASES = {
    "energy": "energy", "energy use": "energy", "electricity": "energy", "fuel": "energy",
    "water": "water", "water use": "water", "water consumption": "water",
    "materials": "materials", "material": "materials", "resources": "materials", "raw materials": "materials",
    "air": "air", "emissions to air": "air", "air emissions": "air",
    "ghg": "ghg", "greenhouse gas": "ghg", "greenhouse gases": "ghg", "climate": "ghg", "co2": "ghg",
    "water_discharge": "water_discharge", "water discharge": "water_discharge", "discharge": "water_discharge",
    "wastewater": "water_discharge", "effluent": "water_discharge", "discharges to water": "water_discharge",
    "waste": "waste", "solid waste": "waste", "waste generation": "waste",
    "hazardous": "hazardous", "chemicals": "hazardous", "spills": "hazardous", "hazardous substances": "hazardous",
    "noise": "noise", "vibration": "noise", "odour": "noise", "odor": "noise", "light": "noise",
    "land": "land", "soil": "land", "biodiversity": "land", "land use": "land",
    "product": "product", "products": "product", "end of life": "product",
}
RATING_COLS = ("severity", "likelihood", "extent")
BANDS = ((8.0, "low"), (18.0, "medium"), (45.0, "high"), (float("inf"), "very high"))
REQUIRED = ("aspect_id", "activity", "flow_type", "aspect", "impact")
OPTIONAL = ("site", "category", "operating_condition", "condition", "severity", "likelihood", "extent",
            "legal_requirement", "compliance_status", "existing_controls", "improvement", "quantity", "unit",
            "owner", "evidence", "notes")
NA_TOKENS = {"n/a", "na", "not applicable"}


class ImpactDataError(ValueError):
    """Raised when the aspects register cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if not p.exists():
        raise ImpactDataError(f"file not found: {p}")
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_register(path, sheet=None) -> pd.DataFrame:
    """Load an aspects register (CSV or Excel) as strings."""
    df = _read(path, sheet)
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


def band(score: float | None) -> str:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "incomplete"
    for upper, name in BANDS:
        if score < upper:
            return name
    return BANDS[-1][1]


def _clean(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip()


def _rating(series: pd.Series, name: str, problems: list[str], ids: pd.Series):
    """Return (numeric values with NaN for blank/n-a, is_na mask)."""
    vals, na = [], []
    for aid, raw in zip(ids, _clean(series)):
        low = raw.lower()
        if raw == "":
            vals.append(np.nan)
            na.append(False)
            continue
        if low in NA_TOKENS:
            vals.append(np.nan)
            na.append(True)
            continue
        try:
            v = float(raw.replace(",", "."))
        except ValueError:
            problems.append(f"{aid}: {name} {raw!r} is not a number")
            vals.append(np.nan)
            na.append(False)
            continue
        if not (1.0 <= v <= 5.0) or abs(v * 2 - round(v * 2)) > 1e-9:
            problems.append(f"{aid}: {name} {raw!r} must be between 1 and 5 in steps of 0.5")
            v = np.nan
        vals.append(v)
        na.append(False)
    return np.array(vals, float), np.array(na, bool)


def validate_register(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Validate and normalise a register; raise ImpactDataError listing all problems."""
    problems: list[str] = []
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ImpactDataError("missing required columns: " + ", ".join(missing))
    d = df.copy()
    for c in OPTIONAL:
        if c not in d.columns:
            d[c] = ""
    for c in REQUIRED + OPTIONAL:
        d[c] = _clean(d[c])
    if d.empty:
        raise ImpactDataError("the register has no rows")
    for c in REQUIRED:
        blank = d.index[d[c] == ""]
        for i in blank:
            problems.append(f"row {i + 2}: {c} is blank")
    dup = d.loc[d["aspect_id"].duplicated(keep=False) & (d["aspect_id"] != ""), "aspect_id"].unique()
    for x in dup:
        problems.append(f"duplicate aspect_id {x}")

    ft = d["flow_type"].str.lower().map(FLOW_ALIASES)
    for aid, raw in zip(d["aspect_id"], d["flow_type"]):
        if raw.lower() not in FLOW_ALIASES:
            problems.append(f"{aid}: flow_type {raw!r} must be input or output")
    d["flow_type"] = ft.fillna(d["flow_type"])

    cat = []
    for aid, raw in zip(d["aspect_id"], d["category"]):
        low = raw.lower()
        if low == "":
            cat.append("uncategorised")
        elif low in CATEGORY_ALIASES:
            cat.append(CATEGORY_ALIASES[low])
        else:
            problems.append(f"{aid}: unknown category {raw!r} (known: {', '.join(CATEGORIES)})")
            cat.append("uncategorised")
    d["category"] = cat

    for col, default in (("operating_condition", "normal"), ("condition", "actual")):
        out = []
        for aid, raw in zip(d["aspect_id"], d[col]):
            low = raw.lower()
            if low == "":
                out.append(default)
            elif col == "operating_condition" and low in CONDITION_ALIASES:
                out.append(CONDITION_ALIASES[low])
            elif col == "condition" and low in ACTUAL_POTENTIAL:
                out.append(low)
            else:
                allowed = CONDITIONS if col == "operating_condition" else ACTUAL_POTENTIAL
                problems.append(f"{aid}: {col} {raw!r} must be one of {', '.join(allowed)}")
                out.append(default)
        d[col] = out

    ids = d["aspect_id"]
    for col in RATING_COLS:
        v, na = _rating(d[col], col, problems, ids)
        d[col + "_num"] = v
        d[col + "_na"] = na

    lr = []
    for aid, raw in zip(ids, d["legal_requirement"]):
        low = raw.lower()
        if low in ("", "no", "n", "false", "0"):
            lr.append(False)
        elif low in ("yes", "y", "true", "1"):
            lr.append(True)
        else:
            problems.append(f"{aid}: legal_requirement {raw!r} must be yes or no")
            lr.append(False)
    d["legal_flag"] = lr

    comp = []
    for aid, raw, legal in zip(ids, d["compliance_status"], d["legal_flag"]):
        low = raw.lower()
        if low == "":
            comp.append("unknown" if legal else "not applicable")
        elif low in COMPLIANCE_ALIASES:
            comp.append(COMPLIANCE_ALIASES[low])
        else:
            problems.append(f"{aid}: compliance_status {raw!r} must be one of {', '.join(COMPLIANCE)}")
            comp.append("unknown")
    d["compliance"] = comp

    q = []
    for aid, raw in zip(ids, d["quantity"]):
        if raw == "":
            q.append(np.nan)
            continue
        try:
            v = float(raw.replace(",", ".")) if raw.count(",") <= 1 and "." not in raw else float(raw.replace(",", ""))
        except ValueError:
            problems.append(f"{aid}: quantity {raw!r} is not a number")
            v = np.nan
        if not np.isnan(v) and v < 0:
            problems.append(f"{aid}: quantity {raw!r} is negative")
        q.append(v)
    d["quantity_num"] = q
    for aid, qv, unit in zip(ids, d["quantity_num"], d["unit"]):
        if not np.isnan(qv) and unit == "":
            problems.append(f"{aid}: quantity given without a unit")

    if problems:
        raise ImpactDataError("aspects register has problems:\n- " + "\n- ".join(problems))
    return d, []


@dataclass
class ImpactResult:
    aspects: pd.DataFrame
    by_category: pd.DataFrame
    inventory: pd.DataFrame
    priorities: pd.DataFrame
    summary: dict
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        def rec(df):
            out = df.copy()
            for c in out.columns:
                if out[c].dtype.kind == "f":
                    out[c] = out[c].astype(object).where(out[c].notna(), None)
            return out.to_dict(orient="records")

        return {"summary": self.summary, "by_category": rec(self.by_category), "inventory": rec(self.inventory),
                "priorities": rec(self.priorities), "aspects": rec(self.aspects), "warnings": self.warnings}

    def to_json(self, path=None) -> str:
        txt = json.dumps(self.to_dict(), indent=2, default=str, ensure_ascii=False)
        if path:
            Path(path).write_text(txt + "\n", encoding="utf-8")
        return txt

    def to_markdown(self) -> str:
        s = self.summary
        lines = ["# Environmental impact screening", "",
                 f"*{s['label']}*" if s.get("label") else "", "",
                 f"- Aspects: {s['n_aspects']} ({s['n_inputs']} inputs, {s['n_outputs']} outputs); "
                 f"scored {s['n_scored']}, incomplete {s['n_incomplete']}",
                 f"- Significant aspects: {s['n_significant']} (threshold {s['significant_threshold']:g}; "
                 f"{s['n_legal_override']} by legal override)",
                 f"- Legal / permit requirements: {s['n_legal']}; non-compliant {s['n_non_compliant']}, "
                 f"compliance unknown {s['n_legal_unknown']}",
                 f"- Mean significance score (scored aspects): {_fmt(s['mean_score'])}",
                 "", "## By aspect category", "",
                 "| Category | Aspects | Scored | Significant | Max score | Mean score |", "|---|---|---|---|---|---|"]
        for _, r in self.by_category.iterrows():
            lines.append(f"| {r['category_name']} | {r['n_aspects']} | {r['n_scored']} | {r['n_significant']} | "
                         f"{_fmt(r['max_score'])} | {_fmt(r['mean_score'])} |")
        lines += ["", "## Improvement priorities", "",
                  "| Rank | ID | Activity | Aspect | Impact | Score | Band | Significant because | Improvement |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for _, r in self.priorities.iterrows():
            lines.append(f"| {r['rank']} | {r['aspect_id']} | {r['activity']} | {r['aspect']} | {r['impact']} | "
                         f"{_fmt(r['score'])} | {r['band']} | {r['significant_reason']} | {r['improvement'] or '-'} |")
        if self.inventory is not None and len(self.inventory):
            lines += ["", "## Inputs / outputs inventory (quantities as reported, units not converted)", "",
                      "| Flow | Category | Unit | Aspects with quantity | Total quantity |", "|---|---|---|---|---|"]
            for _, r in self.inventory.iterrows():
                lines.append(f"| {r['flow_type']} | {r['category_name']} | {r['unit']} | {r['n_with_quantity']} | "
                             f"{r['total_quantity']:,.1f} |")
        if s["incomplete_ids"]:
            lines += ["", "Incomplete (missing rating, not scored): " + ", ".join(s["incomplete_ids"])]
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "Screening only: scores use user ratings and tool-choice criteria; this is not a life-cycle "
                  "assessment and not a compliance determination."]
        return "\n".join(x for x in lines if x is not None) + "\n"


def _fmt(x, f="{:.1f}") -> str:
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f.format(x)


def screen(register: pd.DataFrame, significant_threshold: float = 18.0, legal_override: bool = True,
           label: str | None = None) -> ImpactResult:
    """Screen an aspects register: significance scores, significant aspects, priorities, inventory."""
    if significant_threshold <= 0:
        raise ImpactDataError("significant_threshold must be positive")
    d, _ = validate_register(register)
    warnings: list[str] = []

    sev, lik, ext = d["severity_num"], d["likelihood_num"], d["extent_num"]
    ext_default = np.isnan(ext) & ~d["extent_na"].to_numpy(bool)
    ext_used = np.where(np.isnan(ext), 1.0, ext)
    scored = ~np.isnan(sev) & ~np.isnan(lik)
    score = np.where(scored, sev * lik * ext_used, np.nan)
    d["extent_used"] = np.where(scored, ext_used, np.nan)
    d["extent_defaulted"] = ext_default & scored
    d["score"] = score
    d["scored"] = scored
    d["band"] = [band(s) for s in score]

    by_score = scored & (score >= significant_threshold - 1e-9)
    legal_nc = d["legal_flag"].to_numpy(bool) & (d["compliance"] != "compliant").to_numpy(bool)
    override = legal_nc & legal_override & ~by_score
    sig = by_score | (legal_nc & legal_override)
    reasons = []
    for bs, lo, ln, sc in zip(by_score, legal_nc & legal_override, legal_nc, scored):
        parts = []
        if bs:
            parts.append("score")
        if lo:
            parts.append("legal override")
        elif ln and bs:
            parts.append("legal override")
        if not sc and not lo:
            parts.append("incomplete")
        reasons.append(" + ".join(parts) if parts else "")
    d["significant"] = sig
    d["significant_reason"] = reasons
    d["legal_non_compliant_or_unknown"] = legal_nc

    if d["extent_defaulted"].any():
        warnings.append("extent blank for " + ", ".join(d.loc[d["extent_defaulted"], "aspect_id"])
                        + ": treated as 1 (local) and flagged")
    inc = d.loc[~scored, "aspect_id"].tolist()
    if inc:
        warnings.append("incomplete aspects (severity or likelihood missing, not scored): " + ", ".join(inc))
    unk = d.loc[d["legal_flag"] & (d["compliance"] == "unknown"), "aspect_id"].tolist()
    if unk:
        warnings.append("legal requirement with unknown compliance status: " + ", ".join(unk))
    noimp = d.loc[d["significant"] & (d["improvement"] == ""), "aspect_id"].tolist()
    if noimp:
        warnings.append("significant aspects without a recorded improvement: " + ", ".join(noimp))

    d["category_name"] = d["category"].map(lambda c: CATEGORIES.get(c, "Uncategorised"))

    rows = []
    for cat, g in d.groupby("category", sort=False):
        rows.append({"category": cat, "category_name": CATEGORIES.get(cat, "Uncategorised"),
                     "n_aspects": len(g), "n_inputs": int((g["flow_type"] == "input").sum()),
                     "n_outputs": int((g["flow_type"] == "output").sum()), "n_scored": int(g["scored"].sum()),
                     "n_significant": int(g["significant"].sum()),
                     "max_score": float(g["score"].max()) if g["scored"].any() else np.nan,
                     "mean_score": float(g["score"].mean()) if g["scored"].any() else np.nan})
    by_cat = pd.DataFrame(rows).sort_values(["n_significant", "max_score", "category"], ascending=[False, False, True],
                                            na_position="last").reset_index(drop=True)

    inv_src = d[~np.isnan(d["quantity_num"].astype(float))]
    inv_rows = []
    for (ft, cat, unit), g in inv_src.groupby(["flow_type", "category", "unit"], sort=True):
        inv_rows.append({"flow_type": ft, "category": cat, "category_name": CATEGORIES.get(cat, "Uncategorised"),
                         "unit": unit, "n_with_quantity": len(g), "total_quantity": float(g["quantity_num"].sum())})
    inventory = pd.DataFrame(inv_rows, columns=["flow_type", "category", "category_name", "unit", "n_with_quantity",
                                                "total_quantity"])

    pr = d[d["significant"]].copy()
    pr["_legal"] = pr["legal_non_compliant_or_unknown"].astype(int)
    pr = pr.sort_values(["score", "_legal", "aspect_id"], ascending=[False, False, True], na_position="last")
    pr.insert(0, "rank", range(1, len(pr) + 1))
    pcols = ["rank", "aspect_id", "site", "activity", "flow_type", "category_name", "aspect", "impact", "score", "band",
             "significant_reason", "legal_requirement", "compliance", "improvement", "owner"]
    priorities = pr[pcols].reset_index(drop=True)

    summary = {
        "label": label,
        "n_aspects": int(len(d)),
        "n_inputs": int((d["flow_type"] == "input").sum()),
        "n_outputs": int((d["flow_type"] == "output").sum()),
        "n_scored": int(scored.sum()),
        "n_incomplete": len(inc),
        "incomplete_ids": inc,
        "n_significant": int(sig.sum()),
        "n_significant_by_score": int(by_score.sum()),
        "n_legal_override": int(override.sum()),
        "significant_threshold": float(significant_threshold),
        "legal_override": bool(legal_override),
        "n_legal": int(d["legal_flag"].sum()),
        "n_non_compliant": int((d["legal_flag"] & (d["compliance"] == "non-compliant")).sum()),
        "n_legal_unknown": len(unk),
        "bands": {b: int((d["band"] == b).sum()) for b in ("low", "medium", "high", "very high", "incomplete")},
        "mean_score": float(np.nanmean(score)) if scored.any() else None,
        "by_operating_condition": {c: int((d["operating_condition"] == c).sum()) for c in CONDITIONS},
        "significant_without_improvement": noimp,
        "n_with_quantity": int(len(inv_src)),
    }
    cols = ["aspect_id", "site", "activity", "flow_type", "category", "category_name", "aspect", "impact",
            "operating_condition", "condition", "severity_num", "likelihood_num", "extent_num", "extent_used",
            "extent_defaulted", "score", "band", "scored", "significant", "significant_reason", "legal_flag",
            "compliance", "existing_controls", "improvement", "quantity_num", "unit", "owner", "evidence", "notes"]
    aspects = d[cols].rename(columns={"severity_num": "severity", "likelihood_num": "likelihood",
                                      "extent_num": "extent", "legal_flag": "legal_requirement",
                                      "compliance": "compliance_status", "quantity_num": "quantity"})
    return ImpactResult(aspects.reset_index(drop=True), by_cat, inventory, priorities, summary, warnings)
