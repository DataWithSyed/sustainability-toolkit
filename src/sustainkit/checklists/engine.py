"""Generic checklist engine: status, evidence, owner, completeness, scores and a prioritised gap list.

A *checklist* is a table of items (``item_id, section, requirement`` plus optional ``weight``,
``critical``, ``evidence_required``, ``reference``, ``guidance``). *Responses* record one answer per
item (``item_id, status`` plus optional ``evidence, owner, due_date, notes``). Both can live in one
file (a checklist with a ``status`` column) or in two files, so the same checklist can be answered
year after year or by several sites.

Scoring rules (all are **tool choices**; no standard prescribes them):

* points: ``yes`` = 1, ``partial`` = 0.5 (configurable), ``no`` = 0; ``n/a`` items are removed from
  the applicable set; blank / ``unknown`` answers are *unanswered*.
* ``completeness`` = answered weight / applicable weight.
* ``score_answered`` = points / answered weight (how good are the answers given so far).
* ``score`` (conservative) = points / applicable weight (unanswered items count as 0), the headline
  figure, so an unfinished checklist never looks better than it is.
* ``score_evidenced``: as ``score`` but a ``yes``/``partial`` without evidence on an item that
  requires evidence earns 0 points (claims are not credited until they are backed).
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

CHECKLIST_REQUIRED = ["item_id", "section", "requirement"]
CHECKLIST_OPTIONAL = ["weight", "critical", "evidence_required", "reference", "guidance"]
RESPONSE_REQUIRED = ["item_id", "status"]
RESPONSE_OPTIONAL = ["evidence", "owner", "due_date", "notes"]
STATUSES = ("yes", "partial", "no", "n/a", "unanswered")

_ALIASES = {
    "yes": "yes", "y": "yes", "done": "yes", "complete": "yes", "completed": "yes", "compliant": "yes",
    "in place": "yes", "true": "yes", "1": "yes",
    "partial": "partial", "partly": "partial", "partially": "partial", "in progress": "partial",
    "ongoing": "partial", "0.5": "partial",
    "no": "no", "n": "no", "not started": "no", "missing": "no", "false": "no", "0": "no",
    "n/a": "n/a", "na": "n/a", "not applicable": "n/a", "not relevant": "n/a",
    "": "unanswered", "unanswered": "unanswered", "unknown": "unanswered", "?": "unanswered",
    "tbd": "unanswered", "nan": "unanswered", "none": "unanswered",
}
_TRUE = {"yes", "y", "true", "1", "x"}
_FALSE = {"no", "n", "false", "0", "", "nan", "none"}
# gap priority: lower sorts first
_GAP_ORDER = {"no": 0, "unanswered": 1, "partial": 2, "unevidenced": 3}


class ChecklistError(ValueError):
    """Raised when a checklist or its responses fail validation; message lists every problem."""


@dataclass
class ScoreConfig:
    partial_points: float = 0.5
    due_soon_days: int = 30

    def __post_init__(self) -> None:
        if not 0 <= self.partial_points <= 1:
            raise ValueError("partial_points must be between 0 and 1")


def _norm_cols(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip().lower().replace(" ", "_") for c in out.columns]
    if "id" in out.columns and "item_id" not in out.columns:
        out = out.rename(columns={"id": "item_id"})
    return out


def _read(path: str | Path, sheet: str | None, hint: str) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        xls = pd.ExcelFile(path)
        name = sheet or next((s for s in xls.sheet_names if hint in s.lower()), xls.sheet_names[0])
        df = xls.parse(name, dtype=str)
    else:
        df = pd.read_csv(path, dtype=str, keep_default_na=False)
    df = _norm_cols(df)
    df = df.replace({np.nan: ""})
    df = df[~(df.astype(str).apply(lambda c: c.str.strip()) == "").all(axis=1)]
    return df.reset_index(drop=True)


def load_checklist(path: str | Path, sheet: str | None = None) -> pd.DataFrame:
    """Read a checklist (CSV or Excel). Cells are kept as text; validation converts them."""
    return _read(path, sheet, "checklist")


def load_responses(path: str | Path, sheet: str | None = None) -> pd.DataFrame:
    return _read(path, sheet, "response")


def normalise_status(value) -> str | None:
    """Map a free-text status to one of STATUSES; None if it is not recognised."""
    key = "" if value is None or (isinstance(value, float) and np.isnan(value)) else str(value).strip().lower()
    return _ALIASES.get(key)


def _flag(value) -> bool | None:
    key = "" if value is None or (isinstance(value, float) and np.isnan(value)) else str(value).strip().lower()
    if key in _TRUE:
        return True
    if key in _FALSE:
        return False
    return None


def _date(value):
    s = "" if value is None else str(value).strip()
    if s in ("", "nan", "NaT", "None"):
        return None
    try:
        return pd.Timestamp(s).date()
    except (ValueError, TypeError):
        return "bad"


def validate(checklist: pd.DataFrame, responses: pd.DataFrame | None = None) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a checklist and (optionally) its responses.

    Row numbers are spreadsheet rows (header = row 1).
    """
    errors: list[str] = []
    warnings: list[str] = []
    cl = _norm_cols(checklist)
    missing = [c for c in CHECKLIST_REQUIRED if c not in cl.columns]
    if missing:
        return [f"checklist: missing required column(s) {missing}"], warnings
    if cl.empty:
        return ["checklist: no items"], warnings
    for col in CHECKLIST_REQUIRED:
        blank = cl[col].astype(str).str.strip() == ""
        for i in cl.index[blank]:
            errors.append(f"checklist row {i + 2}: blank {col}")
    ids = cl["item_id"].astype(str).str.strip()
    dup = sorted(set(ids[ids.duplicated() & (ids != "")]))
    if dup:
        errors.append(f"checklist: duplicate item_id(s) {dup}")
    if "weight" in cl.columns:
        for i, v in cl["weight"].items():
            s = str(v).strip()
            if s == "":
                continue
            try:
                w = float(s)
            except ValueError:
                errors.append(f"checklist row {i + 2}: weight {s!r} is not a number")
                continue
            if not np.isfinite(w) or w <= 0:
                errors.append(f"checklist row {i + 2}: weight must be > 0 (got {s})")
    for col in ("critical", "evidence_required"):
        if col in cl.columns:
            for i, v in cl[col].items():
                if _flag(v) is None:
                    errors.append(f"checklist row {i + 2}: {col} {v!r} is not yes/no")
    extra = [c for c in cl.columns if c not in CHECKLIST_REQUIRED + CHECKLIST_OPTIONAL + RESPONSE_OPTIONAL + ["status"]]
    if extra:
        warnings.append(f"checklist: ignored column(s) {extra}")

    if responses is None:
        return errors, warnings
    rs = _norm_cols(responses)
    missing = [c for c in RESPONSE_REQUIRED if c not in rs.columns]
    if missing:
        errors.append(f"responses: missing required column(s) {missing}")
        return errors, warnings
    rid = rs["item_id"].astype(str).str.strip()
    dup = sorted(set(rid[rid.duplicated() & (rid != "")]))
    if dup:
        errors.append(f"responses: more than one answer for item_id(s) {dup}")
    unknown = sorted(set(rid) - set(ids) - {""})
    if unknown:
        errors.append(f"responses: item_id(s) not in the checklist {unknown}")
    for i, v in rs["status"].items():
        if normalise_status(v) is None:
            errors.append(f"responses row {i + 2}: unknown status {v!r} (use yes / partial / no / n/a, blank = unanswered)")
    if "due_date" in rs.columns:
        for i, v in rs["due_date"].items():
            if _date(v) == "bad":
                errors.append(f"responses row {i + 2}: due_date {v!r} is not a date")
    not_answered = [x for x in ids if x not in set(rid) and x != ""]
    if not_answered:
        warnings.append(f"responses: {len(not_answered)} item(s) have no row and count as unanswered: {not_answered}")
    if "critical" in cl.columns:
        crit = set(ids[cl["critical"].map(_flag).fillna(False).astype(bool)])
        na_crit = sorted(set(rid[rs["status"].map(normalise_status) == "n/a"]) & crit)
        if na_crit:
            warnings.append(f"responses: critical item(s) marked n/a {na_crit}; check that they really do not apply")
    return errors, warnings


def merge(checklist: pd.DataFrame, responses: pd.DataFrame | None = None) -> pd.DataFrame:
    """Validate and return one typed table (one row per checklist item). Raises ChecklistError."""
    cl = _norm_cols(checklist)
    if responses is None:
        if "status" not in cl.columns:
            raise ChecklistError("no responses: give a responses file or a 'status' column in the checklist")
        resp_cols = [c for c in ["item_id", "status"] + RESPONSE_OPTIONAL if c in cl.columns]
        responses = cl[resp_cols].copy()
        cl = cl.drop(columns=[c for c in resp_cols if c != "item_id"])
    errors, warnings = validate(cl, responses)
    if errors:
        raise ChecklistError("checklist validation failed:\n  - " + "\n  - ".join(errors))
    rs = _norm_cols(responses)
    cl = cl.copy()
    cl["item_id"] = cl["item_id"].astype(str).str.strip()
    rs["item_id"] = rs["item_id"].astype(str).str.strip()
    out = pd.DataFrame({
        "item_id": cl["item_id"],
        "section": cl["section"].astype(str).str.strip(),
        "requirement": cl["requirement"].astype(str).str.strip(),
        "weight": cl["weight"].map(lambda v: float(v) if str(v).strip() else 1.0) if "weight" in cl else 1.0,
        "critical": cl["critical"].map(_flag).astype(bool) if "critical" in cl else False,
        "evidence_required": cl["evidence_required"].map(_flag).astype(bool) if "evidence_required" in cl else False,
        "reference": cl["reference"].astype(str).str.strip() if "reference" in cl else "",
    })
    keep = ["item_id", "status"] + [c for c in RESPONSE_OPTIONAL if c in rs.columns]
    out = out.merge(rs[keep], on="item_id", how="left")
    for c in RESPONSE_OPTIONAL:
        if c not in out.columns:
            out[c] = ""
        out[c] = out[c].fillna("").astype(str).str.strip()
    out["status"] = out["status"].map(lambda v: normalise_status("" if pd.isna(v) else v))
    out["due_date"] = out["due_date"].map(_date)
    out.attrs["warnings"] = warnings
    return out


@dataclass
class ChecklistResult:
    items: pd.DataFrame
    config: ScoreConfig
    as_of: dt.date
    title: str = "Checklist"
    warnings: list[str] = field(default_factory=list)

    # ---- aggregates -------------------------------------------------
    def _agg(self, df: pd.DataFrame) -> dict:
        app = df[df["status"] != "n/a"]
        ans = app[app["status"] != "unanswered"]
        w_app, w_ans = app["weight"].sum(), ans["weight"].sum()
        pts, pts_ev = (app["weight"] * app["points"]).sum(), (app["weight"] * app["points_evidenced"]).sum()
        nan = float("nan")
        return {
            "items": len(df), "applicable": len(app), "answered": len(ans),
            "yes": int((df.status == "yes").sum()), "partial": int((df.status == "partial").sum()),
            "no": int((df.status == "no").sum()), "n/a": int((df.status == "n/a").sum()),
            "unanswered": int((df.status == "unanswered").sum()),
            "completeness": w_ans / w_app if w_app else nan,
            "score_answered": pts / w_ans if w_ans else nan,
            "score": pts / w_app if w_app else nan,
            "score_evidenced": pts_ev / w_app if w_app else nan,
            "unevidenced": int(df["unevidenced"].sum()),
            "critical_gaps": int((df["critical"] & df["is_gap"]).sum()),
            "overdue": int((df["action"] == "overdue").sum()),
        }

    def by_section(self) -> pd.DataFrame:
        order = list(dict.fromkeys(self.items["section"]))
        rows = [{"section": s, **self._agg(self.items[self.items.section == s])} for s in order]
        return pd.DataFrame(rows)

    def summary(self) -> dict:
        return self._agg(self.items)

    def gaps(self) -> pd.DataFrame:
        g = self.items[self.items["is_gap"]].copy()
        g["gap"] = np.where(g["status"] == "yes", "unevidenced",
                            np.where(g["unevidenced"] & (g["status"] == "partial"), "partial", g["status"]))
        g["_o"] = g["gap"].map(_GAP_ORDER)
        g["_d"] = g["due_date"].map(lambda d: d if isinstance(d, dt.date) else dt.date.max)
        g = g.sort_values(["critical", "_o", "weight", "_d", "item_id"], ascending=[False, True, False, True, True])
        cols = ["item_id", "section", "requirement", "gap", "critical", "weight", "owner", "due_date", "action",
                "evidence", "reference"]
        return g[cols].reset_index(drop=True)

    # ---- export -----------------------------------------------------
    def to_markdown(self, max_gaps: int = 50) -> str:
        s = self.summary()
        pct = lambda x: "n/a" if pd.isna(x) else f"{100 * x:.1f} %"
        lines = [f"# {self.title}", "", f"As of {self.as_of.isoformat()}.", "",
                 f"- Items: {s['items']} ({s['applicable']} applicable, {s['n/a']} not applicable)",
                 f"- Answered: {s['answered']} of {s['applicable']} (completeness {pct(s['completeness'])}, weighted)",
                 f"- Score (unanswered = 0): **{pct(s['score'])}**; evidence-backed: {pct(s['score_evidenced'])}; "
                 f"over answered items only: {pct(s['score_answered'])}",
                 f"- Status: {s['yes']} yes, {s['partial']} partial, {s['no']} no, {s['unanswered']} unanswered",
                 f"- Critical gaps: {s['critical_gaps']}; claims without evidence: {s['unevidenced']}; "
                 f"overdue actions: {s['overdue']}", "",
                 "## By section", "",
                 "| Section | Applicable | Answered | Completeness | Score | Evidence-backed | Critical gaps |",
                 "|---|---|---|---|---|---|---|"]
        for _, r in self.by_section().iterrows():
            lines.append(f"| {r['section']} | {r['applicable']} | {r['answered']} | {pct(r['completeness'])} | "
                         f"{pct(r['score'])} | {pct(r['score_evidenced'])} | {r['critical_gaps']} |")
        g = self.gaps()
        lines += ["", f"## Gap list ({len(g)} items, highest priority first)", ""]
        if g.empty:
            lines.append("No gaps.")
        else:
            lines += ["| Item | Section | Requirement | Gap | Critical | Owner | Due | Action |", "|---|---|---|---|---|---|---|---|"]
            for _, r in g.head(max_gaps).iterrows():
                due = r["due_date"].isoformat() if isinstance(r["due_date"], dt.date) else ""
                lines.append(f"| {r['item_id']} | {r['section']} | {r['requirement']} | {r['gap']} | "
                             f"{'yes' if r['critical'] else ''} | {r['owner'] or '(none)'} | {due} | {r['action']} |")
            if len(g) > max_gaps:
                lines.append(f"\n... {len(g) - max_gaps} more in the CSV gap list.")
        if self.warnings:
            lines += ["", "## Warnings", ""] + [f"- {w}" for w in self.warnings]
        return "\n".join(lines) + "\n"


def score_checklist(checklist: pd.DataFrame, responses: pd.DataFrame | None = None,
                    config: ScoreConfig | None = None, as_of: dt.date | str | None = None,
                    title: str = "Checklist") -> ChecklistResult:
    """Validate, merge and score a checklist. Raises ChecklistError listing every problem."""
    config = config or ScoreConfig()
    as_of = pd.Timestamp(as_of).date() if as_of is not None else dt.date.today()
    items = merge(checklist, responses)
    pts_map = {"yes": 1.0, "partial": config.partial_points, "no": 0.0, "n/a": 0.0, "unanswered": 0.0}
    items["points"] = items["status"].map(pts_map)
    has_ev = items["evidence"].str.len() > 0
    items["unevidenced"] = items["evidence_required"] & ~has_ev & items["status"].isin(["yes", "partial"])
    items["points_evidenced"] = np.where(items["unevidenced"], 0.0, items["points"])
    items["is_gap"] = items["status"].isin(["no", "partial", "unanswered"]) | items["unevidenced"]

    def action(r) -> str:
        if not r["is_gap"]:
            return ""
        d = r["due_date"]
        if not isinstance(d, dt.date):
            return "no due date"
        if d < as_of:
            return "overdue"
        if (d - as_of).days <= config.due_soon_days:
            return "due soon"
        return "planned"

    items["action"] = items.apply(action, axis=1)
    return ChecklistResult(items=items, config=config, as_of=as_of, title=title,
                           warnings=list(items.attrs.get("warnings", [])))
