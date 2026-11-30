"""IRO register: impacts, risks and opportunities, scored one by one and rolled up to topics.

ESRS 1 (Delegated Regulation (EU) 2023/2772, Set 1) defines materiality per sustainability
matter through its impacts (para 43: a matter is material from an impact perspective when it
pertains to the undertaking's *material* actual or potential, positive or negative impacts over
the short-, medium- or long-term) and its risks and opportunities (para 49: material from a
financial perspective when it generates risks or opportunities with a material financial
influence over those horizons). Time horizons follow ESRS 1 para 77 (short = the financial
statements' reporting period, medium = up to 5 years, long = more than 5 years); the simplified
ESRS 1 (2026) renumbers these as paras 79-82. Value-chain location: own operations, upstream,
downstream (ESRS 1 section 5).

Each IRO row is scored with the same formulas as a topic row (``scoring.impact_assessment`` /
``financial_assessment``). The roll-up to a topic is a **tool choice** (ESRS prescribes no
formula): the default ``"max"`` makes a topic as material as its most material IRO, which is
the reading of paras 43 and 49 ("material impacts" / "risks or opportunities that have a
material influence"). ``"mean"`` is offered for comparison and is less conservative: it can
hide one severe IRO behind several minor ones. A topic with impacts but no risk or opportunity
assessed gets a *missing* financial score (reported as incomplete), never zero.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from sustainkit.materiality.schema import IMPACT_TYPES, TIME_HORIZONS, VALUE_CHAIN, ValidationError
from sustainkit.materiality.scoring import SCALE_MAX, ScoringConfig, financial_assessment, impact_assessment

IRO_TYPES = ("impact", "risk", "opportunity")
IRO_REQUIRED = ("iro_id", "topic_id", "iro_type", "description")
ROLLUPS = ("max", "mean")
_TRUE = {"true", "1", "yes", "y", "x"}


@dataclass
class IROReport:
    errors: list[str]
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def _norm(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    out = out.dropna(how="all").reset_index(drop=True)
    for c in ("iro_id", "topic_id"):
        if c in out.columns:
            out[c] = out[c].astype("string").str.strip()
    for c in ("iro_type", "impact_type"):
        if c in out.columns:
            out[c] = out[c].astype("string").str.strip().str.lower()
    if "human_rights" in out.columns:
        out["human_rights"] = out["human_rights"].map(lambda v: str(v).strip().lower() in _TRUE).astype(bool)
    else:
        out["human_rights"] = False
    return out


def _split(v) -> list[str]:
    if v is None or (isinstance(v, float) and np.isnan(v)) or pd.isna(v):
        return []
    return [p.strip().lower().replace(" ", "_") for p in str(v).replace(",", ";").split(";") if p.strip()]


def load_iros(path: str | Path) -> pd.DataFrame:
    """Read an IRO register from CSV or Excel (sheet named ``iros`` or the first sheet)."""
    path = Path(path)
    if path.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
        xls = pd.ExcelFile(path)
        names = {n.strip().lower(): n for n in xls.sheet_names}
        df = xls.parse(names.get("iros", xls.sheet_names[0]))
    else:
        df = pd.read_csv(path)
    return _norm(df)


def validate_iros(iros: pd.DataFrame, topic_ids=None) -> IROReport:
    """Check an IRO register; collects *all* problems (row numbers as in the spreadsheet)."""
    t = _norm(iros)
    errors, warnings = [], []
    missing = [c for c in IRO_REQUIRED if c not in t.columns]
    if missing:
        return IROReport([f"iros: missing required column(s) {missing}"])
    for i, r in t.iterrows():
        row = f"iros row {i + 2}"
        for c in IRO_REQUIRED:
            if pd.isna(r[c]) or str(r[c]).strip() == "":
                errors.append(f"{row}: {c} is missing")
        kind = r["iro_type"]
        if pd.notna(kind) and kind not in IRO_TYPES:
            errors.append(f"{row}: iro_type={kind!r} not one of {IRO_TYPES}")
            continue
        num = {}
        for c in ("scale", "scope", "irremediability", "fin_magnitude"):
            v = r.get(c, np.nan)
            num[c] = pd.to_numeric(pd.Series([v]), errors="coerce").iloc[0]
            if pd.notna(v) and pd.isna(num[c]):
                errors.append(f"{row}: {c}={v!r} is not a number")
            elif pd.notna(num[c]) and not 1 <= num[c] <= SCALE_MAX:
                errors.append(f"{row}: {c}={num[c]:g} outside [1, {SCALE_MAX:g}]")
        for c in ("impact_likelihood", "fin_likelihood"):
            v = r.get(c, np.nan)
            num[c] = pd.to_numeric(pd.Series([v]), errors="coerce").iloc[0]
            if pd.notna(v) and pd.isna(num[c]):
                errors.append(f"{row}: {c}={v!r} is not a number")
            elif pd.notna(num[c]) and not 0 <= num[c] <= 1:
                errors.append(f"{row}: {c}={num[c]:g} outside [0, 1]")
        if kind == "impact":
            it = r.get("impact_type", pd.NA)
            if pd.isna(it) or it not in IMPACT_TYPES:
                errors.append(f"{row}: impact needs impact_type in {IMPACT_TYPES}, got {it!r}")
            else:
                for c in ("scale", "scope"):
                    if pd.isna(num[c]):
                        errors.append(f"{row}: impact needs {c}")
                if it.endswith("negative") and pd.isna(num["irremediability"]):
                    errors.append(f"{row}: negative impact needs irremediability (ESRS 1 para 45)")
                if it.startswith("potential") and pd.isna(num["impact_likelihood"]):
                    errors.append(f"{row}: potential impact needs impact_likelihood")
                if it.startswith("actual") and pd.notna(num["impact_likelihood"]):
                    warnings.append(f"{row}: impact_likelihood ignored for an actual impact (likelihood 1)")
            if pd.notna(num["fin_magnitude"]):
                warnings.append(f"{row}: fin_magnitude on an impact row is ignored; enter the related "
                                "risk/opportunity as its own row")
        elif kind in ("risk", "opportunity"):
            for c in ("fin_magnitude", "fin_likelihood"):
                if pd.isna(num[c]):
                    errors.append(f"{row}: {kind} needs {c}")
            if pd.notna(num["scale"]):
                warnings.append(f"{row}: severity columns on a {kind} row are ignored")
        for c, allowed in (("time_horizon", TIME_HORIZONS), ("value_chain", VALUE_CHAIN)):
            if c in t.columns:
                bad = [p for p in _split(r[c]) if p not in allowed]
                if bad:
                    errors.append(f"{row}: {c} {bad} not in {allowed} (separate several with ';')")
                if not _split(r[c]):
                    warnings.append(f"{row}: {c} not given")
    dup = t["iro_id"][t["iro_id"].duplicated(keep=False) & t["iro_id"].notna()]
    for v in sorted(set(dup)):
        errors.append(f"iros: duplicate iro_id {v!r}")
    if topic_ids is not None:
        known = {str(x) for x in topic_ids}
        for i, v in t["topic_id"].items():
            if pd.notna(v) and str(v) not in known:
                errors.append(f"iros row {i + 2}: topic_id {v!r} not in the topic list")
    return IROReport(errors, warnings)


def score_iros(iros: pd.DataFrame, config: ScoringConfig | None = None) -> pd.DataFrame:
    """Score every IRO: ``impact_score`` for impacts, ``financial_score`` for risks/opportunities."""
    cfg = config or ScoringConfig()
    t = _norm(iros)
    rep = validate_iros(t)
    if not rep.ok:
        raise ValidationError(rep.errors)
    for c in ("scale", "scope", "irremediability", "impact_likelihood", "fin_magnitude", "fin_likelihood"):
        if c not in t.columns:
            t[c] = np.nan
    imp_rows = t["iro_type"].eq("impact")
    ti = t.copy()
    ti["impact_type"] = ti.get("impact_type", pd.Series(pd.NA, index=t.index)).fillna("actual_negative")
    ia = impact_assessment(ti, cfg.human_rights_precedence)
    t["severity"] = ia["severity"].where(imp_rows)
    t["impact_score"] = ia["impact_assessed"].where(imp_rows)
    t["financial_score"] = financial_assessment(t).where(~imp_rows)
    t["material"] = np.where(imp_rows, t["impact_score"] >= cfg.impact_threshold,
                             t["financial_score"] >= cfg.financial_threshold)
    return t


def rollup(scored: pd.DataFrame, method: str = "max") -> pd.DataFrame:
    """One row per topic from scored IROs.

    Columns: ``impact_assessed`` / ``financial_assessed`` (max or mean over the topic's impact /
    risk+opportunity rows; NaN when none was assessed), counts, the driving IRO on each axis,
    covered value-chain locations and time horizons, and ``incomplete`` notes."""
    if method not in ROLLUPS:
        raise ValueError(f"method must be one of {ROLLUPS}")
    rows = []
    for tid, g in scored.groupby("topic_id", sort=False):
        imp = g[g.iro_type == "impact"].dropna(subset=["impact_score"])
        fin = g[g.iro_type != "impact"].dropna(subset=["financial_score"])
        agg = (lambda s: float(s.max())) if method == "max" else (lambda s: float(s.mean()))
        r = {"topic_id": tid,
             "impact_assessed": agg(imp.impact_score) if len(imp) else np.nan,
             "financial_assessed": agg(fin.financial_score) if len(fin) else np.nan,
             "n_impacts": int(len(imp)), "n_risks": int((fin.iro_type == "risk").sum()),
             "n_opportunities": int((fin.iro_type == "opportunity").sum()),
             "n_material_iros": int(g["material"].sum()),
             "impact_driver": imp.loc[imp.impact_score.idxmax(), "iro_id"] if len(imp) else None,
             "financial_driver": fin.loc[fin.financial_score.idxmax(), "iro_id"] if len(fin) else None}
        for c in ("value_chain", "time_horizon"):
            parts = sorted({p for v in g.get(c, pd.Series(dtype=object)) for p in _split(v)})
            r[c] = ";".join(parts)
        notes = []
        if not len(imp):
            notes.append("no impact assessed")
        if not len(fin):
            notes.append("no risk or opportunity assessed")
        r["incomplete"] = "; ".join(notes)
        rows.append(r)
    return pd.DataFrame(rows)


def topics_from_iros(data, scored: pd.DataFrame, method: str = "max",
                     fallback: str = "topic") -> pd.DataFrame:
    """Per-topic assessed scores for :func:`scoring.score` (``assessed=``).

    ``fallback="topic"`` keeps the topic row's own assessment for topics (or axes) without IROs;
    ``fallback="none"`` leaves them missing. Column ``assessment_source`` records which was used."""
    if fallback not in ("topic", "none"):
        raise ValueError("fallback must be 'topic' or 'none'")
    ru = rollup(scored, method).set_index("topic_id")
    t = data.topics
    own = impact_assessment(t, True)["impact_assessed"]
    own_f = financial_assessment(t)
    out = pd.DataFrame({"topic_id": t["topic_id"].values})
    src_i, src_f, vi, vf = [], [], [], []
    for k, tid in enumerate(out.topic_id):
        ri = ru.impact_assessed.get(tid, np.nan) if tid in ru.index else np.nan
        rf = ru.financial_assessed.get(tid, np.nan) if tid in ru.index else np.nan
        if pd.notna(ri):
            vi.append(ri); src_i.append("iro")
        elif fallback == "topic" and pd.notna(own.iloc[k]):
            vi.append(float(own.iloc[k])); src_i.append("topic")
        else:
            vi.append(np.nan); src_i.append("none")
        if pd.notna(rf):
            vf.append(rf); src_f.append("iro")
        elif fallback == "topic" and pd.notna(own_f.iloc[k]):
            vf.append(float(own_f.iloc[k])); src_f.append("topic")
        else:
            vf.append(np.nan); src_f.append("none")
    out["impact_assessed"] = vi
    out["financial_assessed"] = vf
    out["assessment_source"] = [f"impact:{a} financial:{b}" for a, b in zip(src_i, src_f)]
    out = out.merge(ru.drop(columns=["impact_assessed", "financial_assessed"]).reset_index(),
                    on="topic_id", how="left")
    absent = ~out["topic_id"].isin(ru.index)
    out.loc[absent, "incomplete"] = "no IROs in the register"
    for c in ("n_impacts", "n_risks", "n_opportunities", "n_material_iros"):
        out[c] = out[c].fillna(0).astype(int)
    unknown = sorted(set(ru.index) - set(out["topic_id"]))
    out.attrs["unknown_topics"] = unknown
    return out


def compare(base: pd.DataFrame, with_iros: pd.DataFrame) -> pd.DataFrame:
    """Topic-row vs IRO-based scores side by side, with a ``changed`` flag on the quadrant."""
    cols = ["topic_id", "topic", "impact_score", "financial_score", "quadrant", "material"]
    m = base[cols].merge(with_iros[cols[:1] + cols[2:] + ["assessment_source", "incomplete",
                                                          "impact_driver", "financial_driver"]],
                         on="topic_id", suffixes=("_topic", "_iro"))
    m["changed"] = m["quadrant_topic"] != m["quadrant_iro"]
    n_mat = with_iros.set_index("topic_id").get("n_material_iros")
    m["n_material_iros"] = m["topic_id"].map(n_mat).fillna(0).astype(int) if n_mat is not None else 0
    # ESRS 1 paras 43/49 tie topic materiality to material IROs; a survey blend can pull a topic
    # with a material IRO below the threshold. Flag it rather than silently overriding the blend.
    m["material_iro_not_material_topic"] = (m["n_material_iros"] > 0) & ~m["material_iro"].astype(bool)
    return m


def to_markdown(scored_iros: pd.DataFrame, cmp: pd.DataFrame, method: str, title: str = "IRO roll-up") -> str:
    """Markdown summary: changed topics, incomplete topics, material IROs."""
    lines = [f"# {title}", "",
             f"{len(scored_iros)} IROs ({int((scored_iros.iro_type == 'impact').sum())} impacts, "
             f"{int((scored_iros.iro_type == 'risk').sum())} risks, "
             f"{int((scored_iros.iro_type == 'opportunity').sum())} opportunities) on "
             f"{scored_iros.topic_id.nunique()} topics; roll-up `{method}` (tool choice). "
             f"Material topics: {int(cmp.material_topic.sum())} with topic-row scores -> "
             f"{int(cmp.material_iro.sum())} with IRO roll-up.", "",
             "## Topics whose quadrant changes", "",
             "| Topic | Topic-row (impact / financial) | IRO roll-up (impact / financial) | Quadrant | Drivers |",
             "|---|---|---|---|---|"]
    for _, r in cmp[cmp.changed].iterrows():
        lines.append(f"| {r.topic_id} {r.topic} | {r.impact_score_topic:.2f} / {r.financial_score_topic:.2f} | "
                     f"{r.impact_score_iro:.2f} / {r.financial_score_iro:.2f} | {r.quadrant_topic} -> {r.quadrant_iro} | "
                     f"{r.impact_driver or '-'} / {r.financial_driver or '-'} |")
    flag = cmp[cmp.material_iro_not_material_topic]
    lines += ["", "## Material IRO, but topic below threshold after the survey blend", ""]
    lines += [f"- {r.topic_id} {r.topic}: {r.n_material_iros} material IRO(s), topic impact "
              f"{r.impact_score_iro:.2f} / financial {r.financial_score_iro:.2f} ({r.quadrant_iro}). "
              "Review: ESRS 1 paras 43/49 link materiality to material IROs." for _, r in flag.iterrows()] or ["- none"]
    inc = cmp[cmp.incomplete.fillna("") != ""]
    lines += ["", "## Incomplete coverage", ""]
    lines += [f"- {r.topic_id}: {r.incomplete} ({r.assessment_source})" for _, r in inc.iterrows()] or ["- none"]
    mat = scored_iros[scored_iros.material]
    lines += ["", "## Material IROs", "", "| IRO | Topic | Type | Score | Horizon | Value chain |", "|---|---|---|---|---|---|"]
    for _, r in mat.iterrows():
        sc = r.impact_score if r.iro_type == "impact" else r.financial_score
        lines.append(f"| {r.iro_id} {r.description} | {r.topic_id} | {r.iro_type} | {sc:.2f} | "
                     f"{r.get('time_horizon', '') if pd.notna(r.get('time_horizon', '')) else ''} | "
                     f"{r.get('value_chain', '') if pd.notna(r.get('value_chain', '')) else ''} |")
    return "\n".join(lines) + "\n"
