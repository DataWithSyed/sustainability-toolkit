"""Human-rights due-diligence (HRDD) checklist scoring.

The checklist is a self-assessment. Its six pillars follow the six steps of the due-diligence
process in the *OECD Due Diligence Guidance for Responsible Business Conduct* (OECD, 2018), which
also underlies the *OECD Guidelines for Multinational Enterprises on Responsible Business Conduct*
(2023 edition), and the corresponding *UN Guiding Principles on Business and Human Rights*
(OHCHR, HR/PUB/11/04, 2011):

- POL  Embed responsible business conduct into policies and management systems (OECD step 1; UNGP 16)
- IDA  Identify and assess actual and potential adverse impacts (OECD step 2; UNGP 17-18)
- PRV  Cease, prevent and mitigate adverse impacts (OECD step 3; UNGP 19)
- TRK  Track implementation and results (OECD step 4; UNGP 20)
- COM  Communicate how impacts are addressed (OECD step 5; UNGP 21)
- REM  Provide for or cooperate in remediation, incl. grievance mechanisms (OECD step 6; UNGP 22, 29, 31)

Criteria also carry the related ESRS social disclosure requirements (ESRS S1-S4, Delegated
Regulation (EU) 2023/2772). Criterion texts are short paraphrases written for this toolkit, not
quotations, and the mapping is a tool choice. None of these documents defines a scoring method, so
the answer points, weights, critical flags and bands are tool choices too.

Answers: ``yes`` = 1, ``partial`` = 0.5, ``no`` = 0. A blank answer is *unanswered*: reported as
incomplete and left out of the score (never counted as 0). ``n/a`` excludes a criterion. Pillar score
= weighted points / weighted answered criteria x 100; coverage = answered / applicable. A pillar
whose coverage is below ``min_coverage`` is marked incomplete. Red flags: a *critical* criterion
answered ``no``; critical gaps: a critical criterion left unanswered.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import pandas as pd

ANSWERS = {"yes": 1.0, "partial": 0.5, "no": 0.0}
PILLARS = {
    "POL": "Policy commitment and management systems",
    "IDA": "Identify and assess adverse human-rights impacts",
    "PRV": "Cease, prevent and mitigate",
    "TRK": "Track implementation and effectiveness",
    "COM": "Communicate and report",
    "REM": "Remediation and grievance mechanisms",
}
BANDS = ((25, "absent"), (50, "emerging"), (75, "developing"), (100.0001, "established"))
ASSESS_COLS = ["criterion_id", "answer", "evidence", "owner", "note"]
_ALIASES = {"y": "yes", "true": "yes", "n": "no", "false": "no", "p": "partial", "na": "n/a",
            "not applicable": "n/a"}


class HRDDDataError(ValueError):
    """Raised when the HRDD checklist or assessment cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def bundled_criteria() -> pd.DataFrame:
    """The bundled checklist (criterion_id, pillar, criterion, ungp_ref, oecd_ref, esrs_ref, weight, critical)."""
    with resources.as_file(resources.files("sustainkit.social") / "data" / "hrdd_criteria.csv") as p:
        return pd.read_csv(p, dtype=str, keep_default_na=False)


def load_criteria(path=None) -> pd.DataFrame:
    c = bundled_criteria() if path is None else _read(path)
    missing = [x for x in ("criterion_id", "pillar", "criterion") if x not in c.columns]
    if missing:
        raise HRDDDataError(f"criteria table is missing columns: {', '.join(missing)}")
    c = c.copy()
    for col in ("ungp_ref", "oecd_ref", "esrs_ref"):
        if col not in c.columns:
            c[col] = ""
    problems = []
    c["weight"] = pd.to_numeric(c.get("weight", "1").replace("", "1"), errors="coerce")
    if c["weight"].isna().any() or (c["weight"] <= 0).any():
        problems.append("weights must be positive numbers")
    crit = c.get("critical", pd.Series([""] * len(c))).astype(str).str.strip().str.lower()
    c["critical"] = crit.isin(["1", "yes", "true", "y"])
    dup = c["criterion_id"][c["criterion_id"].duplicated()].unique()
    if len(dup):
        problems.append(f"duplicate criterion_id: {', '.join(dup)}")
    if problems:
        raise HRDDDataError("; ".join(problems))
    return c


def load_assessment(path, sheet=None) -> pd.DataFrame:
    return _read(path, sheet)


def validate_assessment(a: pd.DataFrame, criteria: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    if "criterion_id" not in a.columns or "answer" not in a.columns:
        raise HRDDDataError("assessment needs columns criterion_id and answer")
    a = a.copy()
    for col in ASSESS_COLS:
        if col not in a.columns:
            a[col] = ""
        a[col] = a[col].fillna("").astype(str).str.strip()
    problems, warnings = [], []
    known = set(criteria["criterion_id"])
    unknown = sorted(set(a["criterion_id"]) - known)
    if unknown:
        problems.append(f"unknown criterion_id: {', '.join(unknown)}")
    dup = a["criterion_id"][a["criterion_id"].duplicated()].unique()
    if len(dup):
        problems.append(f"duplicate answers for: {', '.join(dup)}")
    ans = a["answer"].str.lower().replace(_ALIASES)
    bad = a.loc[~ans.isin(list(ANSWERS) + ["n/a", ""]), "criterion_id"].tolist()
    if bad:
        problems.append(f"answer must be yes / partial / no / n/a / blank: {', '.join(bad)}")
    if problems:
        raise HRDDDataError("; ".join(problems))
    a["answer"] = ans
    absent = sorted(known - set(a["criterion_id"]))
    if absent:
        warnings.append(f"{len(absent)} criteria not in the assessment, treated as unanswered: {', '.join(absent)}")
    noev = a.loc[a["answer"].isin(["yes", "partial"]) & (a["evidence"] == ""), "criterion_id"].tolist()
    if noev:
        warnings.append(f"answered yes/partial without evidence: {', '.join(noev)}")
    return a, warnings


def band(score: float | None) -> str:
    if score is None or pd.isna(score):
        return "incomplete"
    for upper, name in BANDS:
        if score < upper:
            return name
    return BANDS[-1][1]


@dataclass
class HRDDResult:
    criteria: pd.DataFrame
    pillars: pd.DataFrame
    red_flags: pd.DataFrame
    critical_gaps: pd.DataFrame
    overall: dict
    warnings: list[str] = field(default_factory=list)
    company: str = ""

    def to_dict(self) -> dict:
        rec = lambda df: df.astype(object).where(df.notna(), None).to_dict(orient="records")  # noqa: E731
        return {"overall": self.overall, "pillars": rec(self.pillars), "red_flags": rec(self.red_flags),
                "critical_gaps": rec(self.critical_gaps), "criteria": rec(self.criteria),
                "warnings": self.warnings}

    def to_markdown(self) -> str:
        o = self.overall
        head = f"# Human-rights due-diligence checklist{' - ' + self.company if self.company else ''}\n\n"
        lines = [head, "Self-assessment aid, not an audit or assurance. Scoring method is a tool choice.\n\n",
                 f"- Overall score: {_fmt(o['score'])} / 100 ({o['band']})\n",
                 f"- Coverage: {o['n_answered']} of {o['n_applicable']} applicable criteria answered "
                 f"({o['coverage']:.0%}); {o['n_unanswered']} unanswered (incomplete)\n",
                 f"- Red flags: {o['n_red_flags']}; critical gaps (unanswered): {o['n_critical_gaps']}\n\n",
                 "| Pillar | Name | Answered | Applicable | Coverage | Score | Status |\n",
                 "|---|---|---|---|---|---|---|\n"]
        for r in self.pillars.itertuples():
            lines.append(f"| {r.pillar} | {r.name} | {r.n_answered} | {r.n_applicable} | {r.coverage:.0%} | "
                         f"{_fmt(r.score)} | {r.status} |\n")
        if len(self.red_flags):
            lines.append("\n## Red flags (critical criteria answered no)\n\n")
            for r in self.red_flags.itertuples():
                lines.append(f"- **{r.criterion_id}** {r.criterion} ({r.ungp_ref}; {r.oecd_ref})\n")
        if len(self.critical_gaps):
            lines.append("\n## Critical gaps (critical criteria unanswered, incomplete)\n\n")
            for r in self.critical_gaps.itertuples():
                lines.append(f"- **{r.criterion_id}** {r.criterion}\n")
        if self.warnings:
            lines.append("\n## Warnings\n\n" + "".join(f"- {w}\n" for w in self.warnings))
        return "".join(lines)


def _fmt(x) -> str:
    return "incomplete" if x is None or pd.isna(x) else f"{x:.1f}"


def score(assessment: pd.DataFrame, criteria: pd.DataFrame | None = None, min_coverage: float = 0.5,
          company: str = "") -> HRDDResult:
    """Score an HRDD checklist self-assessment."""
    criteria = load_criteria() if criteria is None else criteria
    a, warnings = validate_assessment(assessment, criteria)
    df = criteria.merge(a[ASSESS_COLS], on="criterion_id", how="left")
    for col in ASSESS_COLS[1:]:
        df[col] = df[col].fillna("")
    df["status"] = df["answer"].map(lambda x: "n/a" if x == "n/a" else ("unanswered" if x == "" else "answered"))
    df["points"] = df["answer"].map(ANSWERS)
    df["red_flag"] = df["critical"] & (df["answer"] == "no")
    df["critical_gap"] = df["critical"] & (df["status"] == "unanswered")
    rows = []
    for pid in list(dict.fromkeys(criteria["pillar"])):
        g = df[df["pillar"] == pid]
        app = g[g["status"] != "n/a"]
        ans = app[app["status"] == "answered"]
        cov = len(ans) / len(app) if len(app) else 0.0
        sc = float((ans["points"] * ans["weight"]).sum() / ans["weight"].sum() * 100) if len(ans) else None
        status = "incomplete" if (sc is None or cov < min_coverage) else band(sc)
        rows.append({"pillar": pid, "name": PILLARS.get(pid, pid), "n_criteria": len(g), "n_applicable": len(app),
                     "n_answered": len(ans), "n_unanswered": len(app) - len(ans), "coverage": cov, "score": sc,
                     "status": status, "red_flags": int(g["red_flag"].sum()),
                     "critical_gaps": int(g["critical_gap"].sum())})
    pillars = pd.DataFrame(rows)
    scored = pillars.dropna(subset=["score"])
    overall_score = float(scored["score"].mean()) if len(scored) else None
    n_app = int(pillars["n_applicable"].sum())
    n_ans = int(pillars["n_answered"].sum())
    cov = n_ans / n_app if n_app else 0.0
    incomplete_p = int((pillars["status"] == "incomplete").sum())
    overall = {"score": None if overall_score is None else round(overall_score, 1),
               "band": "incomplete" if overall_score is None or incomplete_p else band(overall_score),
               "coverage": cov, "n_applicable": n_app, "n_answered": n_ans, "n_unanswered": n_app - n_ans,
               "n_red_flags": int(df["red_flag"].sum()), "n_critical_gaps": int(df["critical_gap"].sum()),
               "incomplete_pillars": incomplete_p}
    if incomplete_p:
        warnings.append(f"{incomplete_p} pillar(s) below {min_coverage:.0%} coverage: overall band reported as incomplete")
    cols = ["criterion_id", "pillar", "criterion", "ungp_ref", "oecd_ref", "esrs_ref", "owner"]
    return HRDDResult(criteria=df, pillars=pillars, red_flags=df.loc[df["red_flag"], cols].reset_index(drop=True),
                      critical_gaps=df.loc[df["critical_gap"], cols].reset_index(drop=True), overall=overall,
                      warnings=warnings, company=company)
