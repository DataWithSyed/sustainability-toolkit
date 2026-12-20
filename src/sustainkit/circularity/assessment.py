"""Circular-economy self-assessment scoring by life-cycle stage.

The assessment is a self-assessment on a 0-4 maturity scale (the same scale as ``governance``). The
criteria are grouped into five life-cycle stages:

- DES  Design and material selection
- SRC  Sourcing and circular inputs
- PRD  Production and resource efficiency
- USE  Use phase and lifetime extension
- EOL  End of life and recovery

Each criterion is mapped to one disclosure requirement of ESRS E5 Resource use and circular economy
(Delegated Regulation (EU) 2023/2772): E5-1 policies, E5-2 actions and resources, E5-3 targets,
E5-4 resource inflows, E5-5 resource outflows; and to ISO 59004:2024 (circular economy - vocabulary,
principles and guidance for implementation) or ISO 59020:2024 (circular economy - measuring and
assessing circularity performance) at standard level (no clause numbers are claimed). Criteria texts
are paraphrases written for this toolkit, and the mapping, scale, anchors, bands and weights are tool
choices; neither ESRS nor ISO defines a maturity scale.

  0 not in place   1 initial / ad hoc   2 defined   3 implemented and monitored   4 embedded and reviewed

Levels may be given in 0.5 steps. A blank level is *unassessed*: reported as incomplete and left out
of the score (never counted as 0). ``n/a`` marks a criterion that does not apply. Stage score =
weighted mean of assessed levels / 4 x 100; overall = weighted mean of stage scores. Coverage =
assessed / applicable criteria; a stage below ``min_coverage`` is flagged incomplete, and then the
overall band is ``incomplete`` too (the numeric score is still shown). Target: per-criterion ``target``
column, else a per-stage target, else the default target (3). Gap = max(target - level, 0); priority
= gap x weight.
"""
from __future__ import annotations

import json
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
STAGES = {
    "DES": "Design and material selection",
    "SRC": "Sourcing and circular inputs",
    "PRD": "Production and resource efficiency",
    "USE": "Use phase and lifetime extension",
    "EOL": "End of life and recovery",
}
BANDS = ((20, "initial"), (40, "developing"), (60, "defined"), (80, "managed"), (100.0001, "embedded"))
ASSESS_COLS = ["criterion_id", "level", "target", "evidence", "owner", "note"]


class CircularityDataError(ValueError):
    """Raised when the circularity assessment cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def bundled_criteria() -> pd.DataFrame:
    """The bundled catalogue (criterion_id, stage, criterion, esrs_ref, iso_ref, weight)."""
    with resources.as_file(resources.files("sustainkit.circularity") / "data" / "criteria.csv") as p:
        return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_criteria(path=None) -> pd.DataFrame:
    c = bundled_criteria() if path is None else _read(path)
    need = ["criterion_id", "stage", "criterion"]
    missing = [x for x in need if x not in c.columns]
    if missing:
        raise CircularityDataError(f"criteria table is missing columns: {', '.join(missing)}")
    c = c.copy()
    for col in ("esrs_ref", "iso_ref", "weight"):
        if col not in c.columns:
            c[col] = "1" if col == "weight" else ""
    for col in ("criterion_id", "stage", "criterion", "esrs_ref", "iso_ref"):
        c[col] = c[col].fillna("").astype(str).str.strip()
    problems = []
    if c["criterion_id"].duplicated().any():
        problems.append(f"duplicate criterion_id {sorted(c.loc[c['criterion_id'].duplicated(), 'criterion_id'])}")
    w = pd.to_numeric(c["weight"].astype(str).replace("", "1"), errors="coerce")
    if w.isna().any() or (w <= 0).any():
        problems.append("criterion weights must be positive numbers")
    c["weight"] = w
    if (c["criterion_id"] == "").any() or (c["stage"] == "").any():
        problems.append("empty criterion_id or stage")
    if problems:
        raise CircularityDataError("; ".join(problems))
    return c


def load_assessment(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def _levels(s: pd.Series, name: str, problems: list, allow_na: bool):
    lv = s.str.lower()
    na = lv.isin(["n/a", "na", "not applicable"]) if allow_na else pd.Series(False, index=s.index)
    blank = lv == ""
    num = pd.to_numeric(lv.where(~na & ~blank), errors="coerce")
    bad = ~na & ~blank & num.isna()
    if bad.any():
        problems.append(f"{name} must be numbers 0-4{' or n/a' if allow_na else ''}; bad values {sorted(set(s[bad]))}")
    ok = num.notna()
    if ((num[ok] < 0) | (num[ok] > 4)).any():
        problems.append(f"{name} must be between 0 and 4")
    if (np.abs(num[ok] * 2 - np.round(num[ok] * 2)) > 1e-9).any():
        problems.append(f"{name} must be in steps of 0.5")
    return num, na


def validate_assessment(a: pd.DataFrame, criteria: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    if "criterion_id" not in a.columns:
        raise CircularityDataError("assessment is missing column: criterion_id")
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
    num, na = _levels(a["level"], "levels", problems, True)
    tnum, _ = _levels(a["target"], "targets", problems, False)
    if problems:
        raise CircularityDataError("; ".join(problems))
    a["level_num"] = num
    a["target_num"] = tnum
    a["not_applicable"] = na
    a["assessed"] = num.notna()
    noev = a["assessed"] & (a["level_num"] >= 2) & (a["evidence"] == "")
    if noev.any():
        warnings.append(f"{int(noev.sum())} criteria at level 2 or higher without an evidence reference: "
                        + ", ".join(a.loc[noev, "criterion_id"]))
    return a, warnings


def band(score: float | None) -> str:
    if score is None or (isinstance(score, float) and np.isnan(score)):
        return "incomplete"
    for hi, name in BANDS:
        if score < hi:
            return name
    return "embedded"


def _num(x):
    if isinstance(x, (np.integer, np.floating, np.bool_)):
        x = x.item()
    if isinstance(x, float) and np.isnan(x):
        return None
    return x


def _fmt(x, f="{:.1f}") -> str:
    return "-" if x is None or (isinstance(x, float) and np.isnan(x)) else f.format(x)


@dataclass
class CircularityResult:
    criteria: pd.DataFrame
    stages: pd.DataFrame
    overall: dict
    gaps: pd.DataFrame
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        def rec(df):
            return [{k: _num(v) for k, v in r.items()} for r in df.to_dict(orient="records")]
        return dict(overall={k: _num(v) for k, v in self.overall.items()}, stages=rec(self.stages),
                    gaps=rec(self.gaps), criteria=rec(self.criteria), warnings=list(self.warnings))

    def to_json(self, path=None) -> str:
        s = json.dumps(self.to_dict(), indent=2, default=str)
        if path:
            Path(path).write_text(s, encoding="utf-8")
        return s

    def to_markdown(self) -> str:
        o = self.overall
        lines = ["# Circular-economy self-assessment by life-cycle stage", "",
                 f"Overall score: **{o['score']:.1f} / 100** ({o['band']})" if o["score"] is not None
                 else "Overall score: **incomplete** (no assessed criteria)", "",
                 f"Criteria: {o['n_criteria']} in catalogue, {o['n_assessed']} assessed, "
                 f"{o['n_unassessed']} unassessed, {o['n_na']} not applicable. Coverage {o['coverage']:.1%}.", ""]
        if o["incomplete_stages"]:
            lines += [f"Incomplete stages (coverage below {o['min_coverage']:.0%}): "
                      + ", ".join(o["incomplete_stages"]), ""]
        lines += ["| Stage | Title | Assessed / applicable | Coverage | Mean level | Target | Gap | Score | Band |",
                  "|---|---|---|---|---|---|---|---|---|"]
        for r in self.stages.itertuples():
            lines.append(f"| {r.stage} | {r.title} | {r.n_assessed} / {r.n_applicable} | {_fmt(r.coverage, '{:.0%}')} | "
                         f"{_fmt(r.mean_level, '{:.2f}')} | {_fmt(r.mean_target, '{:.2f}')} | {_fmt(r.gap, '{:.2f}')} | "
                         f"{_fmt(r.score)} | {r.band} |")
        lines += ["", "## Priority gaps (gap to target x weight)", ""]
        if self.gaps.empty:
            lines.append("None.")
        else:
            lines += ["| Rank | Criterion | Stage | Level | Target | Gap | Priority | ESRS | Evidence |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for r in self.gaps.itertuples():
                lines.append(f"| {r.rank} | {r.criterion_id}: {r.criterion} | {r.stage} | {r.level_num:g} | "
                             f"{r.target_level:g} | {r.gap_to_target:g} | {r.priority:g} | {r.esrs_ref} | {r.evidence or '-'} |")
        if o["unassessed"]:
            lines += ["", "Unassessed criteria (incomplete, excluded from the score, never 0): " + ", ".join(o["unassessed"])]
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "Scale 0-4, bands, weights and targets are tool choices; criteria are paraphrases mapped to "
                  "ESRS E5-1..E5-5 and to ISO 59004:2024 / ISO 59020:2024 at standard level (tool mapping). "
                  "Scores are a self-assessment, not an audit, a circularity measurement or assurance."]
        return "\n".join(lines) + "\n"


def score(assessment: pd.DataFrame, criteria: pd.DataFrame | None = None, target: float = 3.0,
          stage_targets: dict | None = None, stage_weights: dict | None = None,
          min_coverage: float = 0.5) -> CircularityResult:
    """Score an assessment by life-cycle stage.

    ``target`` is the default target level; ``stage_targets`` overrides it per stage and a ``target``
    column in the assessment overrides both per criterion.
    """
    if not 0 <= target <= 4:
        raise CircularityDataError("target must be between 0 and 4")
    for k, v in (stage_targets or {}).items():
        if not 0 <= float(v) <= 4:
            raise CircularityDataError(f"stage target for {k} must be between 0 and 4")
    crit = load_criteria() if criteria is None else criteria
    a, warnings = validate_assessment(assessment, crit)
    df = crit.merge(a, on="criterion_id", how="left")
    df["assessed"] = df["assessed"].fillna(False).astype(bool)
    df["not_applicable"] = df["not_applicable"].fillna(False).astype(bool)
    for col in ("evidence", "owner", "note"):
        df[col] = df[col].fillna("")
    missing_rows = sorted(df.loc[df["level"].isna(), "criterion_id"])
    if missing_rows:
        warnings.append(f"{len(missing_rows)} catalogue criteria have no row in the assessment (treated as unassessed): "
                        + ", ".join(missing_rows))
    df["level"] = df["level"].fillna("")
    st = df["stage"].map({k: float(v) for k, v in (stage_targets or {}).items()}).astype(float).fillna(target)
    df["target_level"] = df["target_num"].astype(float).fillna(st)
    df["gap_to_target"] = np.where(df["assessed"], (df["target_level"] - df["level_num"].astype(float)).clip(lower=0),
                                   np.nan)
    df["priority"] = df["gap_to_target"] * df["weight"]
    applicable = ~df["not_applicable"]
    rows = []
    order = list(dict.fromkeys([s for s in STAGES if s in set(df["stage"])] + list(df["stage"])))
    for stg in order:
        g = df[df["stage"] == stg]
        ga = g[g["assessed"]]
        napp = int((~g["not_applicable"]).sum())
        if len(ga):
            ml = float(np.average(ga["level_num"].astype(float), weights=ga["weight"]))
            mt = float(np.average(ga["target_level"], weights=ga["weight"]))
            sc = ml / 4 * 100
        else:
            ml = mt = sc = np.nan
        cov = len(ga) / napp if napp else np.nan
        inc = bool(napp) and cov < min_coverage - 1e-12
        rows.append(dict(stage=stg, title=STAGES.get(stg, stg), n_criteria=len(g), n_applicable=napp,
                         n_assessed=len(ga), n_unassessed=napp - len(ga), coverage=cov, mean_level=ml,
                         mean_target=mt, gap=max(mt - ml, 0) if len(ga) else np.nan, score=sc,
                         incomplete=bool(inc or (napp and not len(ga))), band="incomplete" if inc else band(sc)))
    stages = pd.DataFrame(rows)
    sw = stages["stage"].map(stage_weights or {}).fillna(1.0).astype(float)
    ok = stages["score"].notna()
    overall_score = float(np.average(stages.loc[ok, "score"], weights=sw[ok])) if ok.any() else None
    unassessed = sorted(df.loc[applicable & ~df["assessed"], "criterion_id"])
    n_app = int(applicable.sum())
    inc_st = list(stages.loc[stages["incomplete"], "stage"])
    if inc_st:
        warnings.append(f"stages below {min_coverage:.0%} coverage (incomplete): " + ", ".join(inc_st))
    overall = dict(score=None if overall_score is None else round(overall_score, 2),
                   band="incomplete" if overall_score is None or inc_st else band(overall_score),
                   n_criteria=len(df), n_assessed=int(df["assessed"].sum()), n_unassessed=len(unassessed),
                   n_na=int(df["not_applicable"].sum()),
                   coverage=(n_app - len(unassessed)) / n_app if n_app else float("nan"),
                   min_coverage=min_coverage, incomplete_stages=inc_st, unassessed=unassessed, default_target=target)
    gaps = df[df["assessed"] & (df["gap_to_target"] > 1e-9)].copy()
    gaps = gaps.sort_values(["priority", "level_num", "criterion_id"], ascending=[False, True, True])
    gaps.insert(0, "rank", range(1, len(gaps) + 1))
    cols = ["rank", "criterion_id", "stage", "criterion", "esrs_ref", "iso_ref", "weight", "level_num", "target_level",
            "gap_to_target", "priority", "evidence", "owner"]
    ccols = ["criterion_id", "stage", "criterion", "esrs_ref", "iso_ref", "weight", "level", "level_num", "assessed",
             "not_applicable", "target_level", "gap_to_target", "priority", "evidence", "owner", "note"]
    return CircularityResult(df[ccols].reset_index(drop=True), stages, overall, gaps[cols].reset_index(drop=True), warnings)
