"""ESG governance maturity scoring.

The assessment is a self-assessment on a 0-4 maturity scale. The criteria are grouped into six
dimensions that follow the governance disclosures of ESRS 2 (Delegated Regulation (EU) 2023/2772)
and ESRS G1:

- GOV-1  The role of the administrative, management and supervisory bodies
- GOV-2  Information provided to and sustainability matters addressed by those bodies
- GOV-3  Integration of sustainability-related performance in incentive schemes
- GOV-4  Statement on due diligence
- GOV-5  Risk management and internal controls over sustainability reporting
- G1     Business conduct (ESRS G1: policies and corporate culture, corruption and bribery,
         whistleblowing, supplier relationships, political influence)

The criteria texts are short paraphrases written for this toolkit, not quotations from the
standards, and the mapping of criteria to DRs is a tool choice. ESRS does not define a maturity
scale, so the 0-4 scale, the level anchors and the dimension weights are tool choices too:

  0 not in place   1 initial / ad hoc   2 defined   3 implemented and monitored   4 embedded and reviewed

Levels may be given as halves (0.5 steps). A criterion left blank is *unassessed*: it is reported as
incomplete and left out of the score (never counted as 0). ``n/a`` marks a criterion that does not
apply. Dimension score = weighted mean of assessed levels / 4 x 100; overall score = weighted mean of
dimension scores. Evidence: a level >= 2 without an evidence reference raises a warning.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import numpy as np
import pandas as pd

LEVELS = {
    0: "not in place",
    1: "initial / ad hoc",
    2: "defined",
    3: "implemented and monitored",
    4: "embedded and reviewed",
}
DIMENSIONS = {
    "GOV-1": "Role of the administrative, management and supervisory bodies",
    "GOV-2": "Sustainability information and matters addressed by the bodies",
    "GOV-3": "Sustainability performance in incentive schemes",
    "GOV-4": "Due diligence statement and process",
    "GOV-5": "Risk management and internal controls over sustainability reporting",
    "G1": "Business conduct",
}
BANDS = ((20, "initial"), (40, "developing"), (60, "defined"), (80, "managed"), (100.0001, "embedded"))
ASSESS_COLS = ["criterion_id", "level", "evidence", "owner", "note"]


class GovernanceDataError(ValueError):
    """Raised when the governance assessment cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str)
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def bundled_criteria() -> pd.DataFrame:
    """The bundled criteria catalogue (criterion_id, dimension, criterion, esrs_ref, weight)."""
    with resources.as_file(resources.files("sustainkit.governance") / "data" / "criteria.csv") as p:
        return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_criteria(path=None) -> pd.DataFrame:
    c = bundled_criteria() if path is None else _read(path)
    need = ["criterion_id", "dimension", "criterion"]
    missing = [x for x in need if x not in c.columns]
    if missing:
        raise GovernanceDataError(f"criteria table is missing columns: {', '.join(missing)}")
    c = c.copy()
    for col in ("esrs_ref", "weight"):
        if col not in c.columns:
            c[col] = "" if col == "esrs_ref" else "1"
    for col in ("criterion_id", "dimension", "criterion", "esrs_ref"):
        c[col] = c[col].fillna("").astype(str).str.strip()
    problems = []
    if c["criterion_id"].duplicated().any():
        problems.append(f"duplicate criterion_id {sorted(c.loc[c['criterion_id'].duplicated(), 'criterion_id'])}")
    w = pd.to_numeric(c["weight"].replace("", "1"), errors="coerce")
    if w.isna().any() or (w <= 0).any():
        problems.append("criterion weights must be positive numbers")
    c["weight"] = w
    if (c["criterion_id"] == "").any() or (c["dimension"] == "").any():
        problems.append("empty criterion_id or dimension")
    if problems:
        raise GovernanceDataError("; ".join(problems))
    return c


def load_assessment(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def validate_assessment(a: pd.DataFrame, criteria: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    if "criterion_id" not in a.columns:
        raise GovernanceDataError("assessment is missing column: criterion_id")
    a = a.copy()
    for col in ASSESS_COLS:
        if col not in a.columns:
            a[col] = ""
    a = a[ASSESS_COLS]
    for col in ASSESS_COLS:
        a[col] = a[col].fillna("").astype(str).str.strip()
    problems, warnings = [], []
    if (a["criterion_id"] == "").any():
        problems.append("rows without criterion_id")
    dup = sorted(set(a.loc[a["criterion_id"].duplicated(), "criterion_id"]))
    if dup:
        problems.append(f"duplicate assessment rows for {dup}")
    unknown = sorted(set(a["criterion_id"]) - set(criteria["criterion_id"]) - {""})
    if unknown:
        problems.append(f"unknown criterion_id {unknown}")
    lv = a["level"].str.lower()
    na = lv.isin(["n/a", "na", "not applicable"])
    blank = lv == ""
    num = pd.to_numeric(lv.where(~na & ~blank), errors="coerce")
    bad = ~na & ~blank & num.isna()
    if bad.any():
        problems.append(f"levels must be numbers 0-4 or n/a; bad values {sorted(set(a.loc[bad, 'level']))}")
    ok = num.notna()
    if ((num[ok] < 0) | (num[ok] > 4)).any():
        problems.append("levels must be between 0 and 4")
    if (np.abs(num[ok] * 2 - np.round(num[ok] * 2)) > 1e-9).any():
        problems.append("levels must be in steps of 0.5")
    if problems:
        raise GovernanceDataError("; ".join(problems))
    a["level_num"] = num
    a["not_applicable"] = na
    a["assessed"] = ok
    noev = a["assessed"] & (a["level_num"] >= 2) & (a["evidence"] == "")
    if noev.any():
        warnings.append(f"{int(noev.sum())} criteria at level 2 or higher without an evidence reference: "
                        + ", ".join(a.loc[noev, "criterion_id"]))
    return a, warnings


def band(score: float) -> str:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "incomplete"
    for hi, name in BANDS:
        if score < hi:
            return name
    return "embedded"


@dataclass
class GovernanceResult:
    criteria: pd.DataFrame
    dimensions: pd.DataFrame
    overall: dict
    gaps: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    target: float | None = None

    def to_markdown(self) -> str:
        o = self.overall
        lines = ["# ESG governance maturity (self-assessment)", "",
                 f"Overall score: **{o['score']:.1f} / 100** ({o['band']})" if o["score"] is not None
                 else "Overall score: **incomplete** (no assessed criteria)",
                 "",
                 f"Criteria: {o['n_criteria']} in catalogue, {o['n_assessed']} assessed, "
                 f"{o['n_unassessed']} unassessed, {o['n_na']} not applicable. "
                 f"Assessment completeness {o['completeness']:.1%}.", ""]
        lines += ["| Dimension | Title | Assessed / applicable | Score | Band | Mean level |",
                  "|---|---|---|---|---|---|"]
        for r in self.dimensions.itertuples():
            sc = "incomplete" if pd.isna(r.score) else f"{r.score:.1f}"
            ml = "" if pd.isna(r.mean_level) else f"{r.mean_level:.2f}"
            lines.append(f"| {r.dimension} | {r.title} | {r.n_assessed} / {r.n_applicable} | {sc} | {r.band} | {ml} |")
        lines += ["", "## Lowest-scoring criteria (improvement priorities)", ""]
        if self.gaps.empty:
            lines.append("None.")
        else:
            lines += ["| Criterion | Dimension | Level | Gap to target | Evidence |", "|---|---|---|---|---|"]
            for r in self.gaps.itertuples():
                lines.append(f"| {r.criterion_id}: {r.criterion} | {r.dimension} | {r.level_num:g} | "
                             f"{r.gap_to_target:g} | {r.evidence or '-'} |")
        if o["unassessed"]:
            lines += ["", "Unassessed criteria (incomplete, excluded from the score): " + ", ".join(o["unassessed"])]
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "Scale 0-4 and bands are tool choices; criteria are paraphrases mapped to ESRS 2 GOV-1..GOV-5 "
                  "and ESRS G1 (tool mapping). Scores are a self-assessment, not an audit or assurance."]
        return "\n".join(lines) + "\n"


def score(assessment: pd.DataFrame, criteria: pd.DataFrame | None = None, target: float = 3.0,
          dimension_weights: dict | None = None, gap_threshold: float = 2.0) -> GovernanceResult:
    """Score an assessment. ``target`` is the level the gaps are measured against (tool choice)."""
    crit = load_criteria() if criteria is None else criteria
    a, warnings = validate_assessment(assessment, crit)
    df = crit.merge(a, on="criterion_id", how="left")
    df["assessed"] = df["assessed"].fillna(False).astype(bool)
    df["not_applicable"] = df["not_applicable"].fillna(False).astype(bool)
    for col in ("evidence", "owner", "note"):
        df[col] = df[col].fillna("")
    missing_rows = sorted(df.loc[df["level"].isna(), "criterion_id"])
    if missing_rows:
        warnings.append(f"{len(missing_rows)} catalogue criteria have no row in the assessment (treated as unassessed)")
    df["level"] = df["level"].fillna("")
    applicable = ~df["not_applicable"]
    rows = []
    for dim, g in df.groupby("dimension", sort=False):
        ga = g[g["assessed"]]
        napp = int((~g["not_applicable"]).sum())
        if len(ga):
            ml = float(np.average(ga["level_num"], weights=ga["weight"]))
            sc = ml / 4 * 100
        else:
            ml, sc = np.nan, np.nan
        rows.append(dict(dimension=dim, title=DIMENSIONS.get(dim, dim), n_criteria=len(g), n_applicable=napp,
                         n_assessed=len(ga), n_unassessed=int(((~g["not_applicable"]) & ~g["assessed"]).sum()),
                         mean_level=ml, score=sc, band=band(sc)))
    dims = pd.DataFrame(rows)
    dw = dims["dimension"].map(dimension_weights or {}).fillna(1.0).astype(float)
    okd = dims["score"].notna()
    overall_score = float(np.average(dims.loc[okd, "score"], weights=dw[okd])) if okd.any() else None
    unassessed = sorted(df.loc[applicable & ~df["assessed"], "criterion_id"])
    n_app = int(applicable.sum())
    overall = dict(score=None if overall_score is None else round(overall_score, 2),
                   band=band(overall_score) if overall_score is not None else "incomplete",
                   n_criteria=len(df), n_assessed=int(df["assessed"].sum()), n_unassessed=len(unassessed),
                   n_na=int(df["not_applicable"].sum()),
                   completeness=(n_app - len(unassessed)) / n_app if n_app else float("nan"),
                   unassessed=unassessed, target_level=target)
    gaps = df[df["assessed"] & (df["level_num"] < gap_threshold + 1e-9)].copy()
    gaps["gap_to_target"] = (target - gaps["level_num"]).clip(lower=0)
    gaps = gaps.sort_values(["level_num", "weight", "criterion_id"], ascending=[True, False, True])
    cols = ["criterion_id", "dimension", "criterion", "esrs_ref", "weight", "level_num", "gap_to_target",
            "evidence", "owner", "note"]
    return GovernanceResult(df, dims, overall, gaps[cols].reset_index(drop=True), warnings, target)
