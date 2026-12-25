"""Action plan / initiative tracker (actions module).

Tracks sustainability actions and initiatives and summarises them as a portfolio. The fields follow the content
that ESRS 2 *Minimum Disclosure Requirement - Actions MDR-A - Actions and resources in relation to material
sustainability matters* asks for (Commission Delegated Regulation (EU) 2023/2772, ESRS 2 paras 66-69 and AR 22-23):

* para 68(a) list of key actions taken and planned, expected outcomes -> ``title``, ``expected_impact``
* para 68(b) scope of the key actions -> ``scope``
* para 68(c) time horizons under which each key action is to be completed -> ``time_horizon`` / ``due_date``
* para 68(d) remedy actions -> ``remedy``
* para 68(e) progress of actions disclosed in prior periods -> ``progress_pct``, ``achieved_impact``, ``status``
* para 69 and AR 23 resources, split into CapEx and OpEx, current and future -> ``capex_*``, ``opex_*``

ESRS 2 MDR-A does not prescribe a tracker format, statuses, an overdue rule or a priority score; those are
**tool choices** and are documented in docs/ACTIONS.md.

Time horizons follow ESRS 1 para 77 (same Regulation), counted from the end of the reporting period
(``period_end``): short-term = up to the end of the next reporting period (one year by default, ``short_months``),
medium-term = from there up to 5 years, long-term = more than 5 years. A horizon given by the user is kept.

Missing values are never filled in: a blank field stays blank, is listed in ``missing_fields`` and lowers the
completeness of the action. Derived values (horizon from the due date, time-elapsed %) are only computed when
their inputs are present and are labelled with their basis.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

STATUSES = ("planned", "in progress", "on hold", "completed", "cancelled")
STATUS_ALIASES = {
    "planned": "planned", "not started": "planned", "not_started": "planned", "proposed": "planned",
    "in progress": "in progress", "in_progress": "in progress", "ongoing": "in progress", "started": "in progress",
    "on hold": "on hold", "on_hold": "on hold", "paused": "on hold", "delayed": "on hold",
    "completed": "completed", "complete": "completed", "done": "completed",
    "cancelled": "cancelled", "canceled": "cancelled", "dropped": "cancelled",
}
OPEN_STATUSES = ("planned", "in progress", "on hold")
HORIZONS = ("short", "medium", "long")
HORIZON_ALIASES = {"short": "short", "short-term": "short", "short term": "short", "short_term": "short",
                   "medium": "medium", "medium-term": "medium", "medium term": "medium", "medium_term": "medium",
                   "long": "long", "long-term": "long", "long term": "long", "long_term": "long"}
PILLAR_ALIASES = {"e": "E", "environmental": "E", "environment": "E", "s": "S", "social": "S",
                  "g": "G", "governance": "G", "cross-cutting": "cross-cutting", "cross cutting": "cross-cutting",
                  "crosscutting": "cross-cutting", "esg": "cross-cutting"}
TRUE = {"yes", "y", "true", "1"}
FALSE = {"no", "n", "false", "0"}

COLUMNS = ["action_id", "title", "topic", "esrs_reference", "pillar", "owner", "status", "start_date", "due_date",
           "completion_date", "time_horizon", "scope", "capex_budget_eur", "opex_budget_eur", "capex_actual_eur",
           "opex_actual_eur", "kpi", "impact_unit", "expected_impact", "achieved_impact", "progress_pct",
           "dependencies", "linked_risk_ids", "linked_target_ids", "remedy", "verification", "notes"]
MONEY = ["capex_budget_eur", "opex_budget_eur", "capex_actual_eur", "opex_actual_eur"]
DATES = ["start_date", "due_date", "completion_date"]
# Fields counted for completeness (tool choice), aligned with MDR-A para 68-69 content.
COMPLETENESS_FIELDS = ["owner", "topic_or_esrs", "status", "due_or_horizon", "scope", "budget", "expected_impact",
                       "progress", "verification"]

DEFAULT_WEIGHTS = {"overdue": 40.0, "at_risk": 25.0, "on_hold": 15.0, "blocked": 15.0, "behind": 10.0,
                   "incomplete": 10.0, "budget_share": 10.0}


class ActionsDataError(ValueError):
    """Raised when the action register or tracker options cannot be used."""


def _read(path, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if not p.is_file():
        raise ActionsDataError(f"action register not found: {p}")
    if p.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(p, sheet_name=sheet or 0, dtype=str).fillna("")
    return pd.read_csv(p, dtype=str, keep_default_na=False)


def _split_ids(text: str) -> list[str]:
    return [t.strip() for t in str(text).replace(",", ";").split(";") if t.strip()]


def _parse_date(value):
    v = str(value).strip()
    if not v:
        return pd.NaT
    v = v[:10] if len(v) > 10 and v[10] in (" ", "T") else v
    try:
        return pd.Timestamp(pd.to_datetime(v, format="%Y-%m-%d"))
    except (ValueError, TypeError):
        return None


def load_actions(path, sheet=None) -> pd.DataFrame:
    """Load and validate an action register (CSV or Excel). Lists every problem found."""
    df = _read(path, sheet)
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = [c for c in ("action_id", "title") if c not in df.columns]
    if missing:
        raise ActionsDataError(f"action register is missing column(s) {missing}; expected columns include {COLUMNS}")
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = ""
    df = df[COLUMNS].apply(lambda s: s.astype(str).str.strip())
    df = df[~(df == "").all(axis=1)].reset_index(drop=True)
    if df.empty:
        raise ActionsDataError("action register has no rows")
    problems: list[str] = []
    if df["action_id"].eq("").any():
        problems.append("blank action_id")
    dup = df.loc[df["action_id"].duplicated() & df["action_id"].ne(""), "action_id"].tolist()
    if dup:
        problems.append(f"duplicate action_id {sorted(set(dup))}")
    if df["title"].eq("").any():
        problems.append(f"blank title for {df.loc[df['title'].eq(''), 'action_id'].tolist()}")

    st = df["status"].str.lower()
    bad = df.loc[st.ne("") & ~st.isin(STATUS_ALIASES), "action_id"].tolist()
    if bad:
        problems.append(f"unknown status for {bad}; allowed {list(STATUSES)} or blank")
    df["status"] = st.map(lambda v: STATUS_ALIASES.get(v, "") if v else "")

    hz = df["time_horizon"].str.lower()
    bad = df.loc[hz.ne("") & ~hz.isin(HORIZON_ALIASES), "action_id"].tolist()
    if bad:
        problems.append(f"unknown time_horizon for {bad}; allowed short, medium, long or blank")
    df["time_horizon"] = hz.map(lambda v: HORIZON_ALIASES.get(v, "") if v else "")

    pl = df["pillar"].str.lower()
    bad = df.loc[pl.ne("") & ~pl.isin(PILLAR_ALIASES), "action_id"].tolist()
    if bad:
        problems.append(f"unknown pillar for {bad}; allowed E, S, G, cross-cutting or blank")
    df["pillar"] = pl.map(lambda v: PILLAR_ALIASES.get(v, "") if v else "")

    for c in DATES:
        parsed = df[c].map(_parse_date)
        bad = df.loc[parsed.map(lambda x: x is None), "action_id"].tolist()
        if bad:
            problems.append(f"{c} is not a YYYY-MM-DD date for {bad}")
        df[c] = pd.to_datetime(parsed.map(lambda x: pd.NaT if x is None else x))

    for c in MONEY + ["expected_impact", "achieved_impact", "progress_pct"]:
        raw = df[c].str.replace(",", "", regex=False).str.replace("%", "", regex=False)
        num = pd.to_numeric(raw.replace("", np.nan), errors="coerce")
        bad = df.loc[num.isna() & raw.ne(""), "action_id"].tolist()
        if bad:
            problems.append(f"{c} not numeric for {bad}")
        df[c] = num.astype(float)
    for c in MONEY:
        bad = df.loc[df[c] < 0, "action_id"].tolist()
        if bad:
            problems.append(f"negative {c} for {bad}")
    bad = df.loc[(df["progress_pct"] < 0) | (df["progress_pct"] > 100), "action_id"].tolist()
    if bad:
        problems.append(f"progress_pct must be 0-100 for {bad}")

    rem = df["remedy"].str.lower()
    bad = df.loc[~(rem.isin(TRUE) | rem.isin(FALSE)), "action_id"].tolist()
    if bad:
        problems.append(f"remedy must be yes/no or blank for {bad}")
    df["remedy"] = rem.map(lambda v: True if v in TRUE else (False if v in FALSE else None)).astype(object)

    both = df["start_date"].notna() & df["due_date"].notna() & (df["due_date"] < df["start_date"])
    if both.any():
        problems.append(f"due_date before start_date for {df.loc[both, 'action_id'].tolist()}")
    for r in df.itertuples():
        if r.action_id in _split_ids(r.dependencies):
            problems.append(f"{r.action_id} depends on itself")
    if problems:
        raise ActionsDataError("action register: " + "; ".join(problems))
    return df


def _pillar_from_esrs(ref: str) -> str:
    r = str(ref).strip().upper().replace("ESRS", "").strip()
    if not r:
        return ""
    if r.startswith("2"):
        return "cross-cutting"
    if r[0] in "ESG" and (len(r) == 1 or r[1].isdigit() or r[1] in " -"):
        return r[0]
    return ""


def _to_date(value, name):
    if value is None or value == "":
        return None
    if isinstance(value, pd.Timestamp):
        return value.normalize()
    ts = _parse_date(value)
    if ts is None or pd.isna(ts):
        raise ActionsDataError(f"{name} must be a YYYY-MM-DD date, got {value!r}")
    return pd.Timestamp(ts).normalize()


def derive_horizon(due, period_end, short_months: int = 12) -> str:
    """ESRS 1 para 77 horizon of a due date, counted from the end of the reporting period."""
    if pd.isna(due) or period_end is None:
        return ""
    if due <= period_end + pd.DateOffset(months=short_months):
        return "short"
    if due <= period_end + pd.DateOffset(years=5):
        return "medium"
    return "long"


def _cycles(graph: dict) -> set:
    state: dict = {}
    found: set = set()

    def visit(node, stack):
        state[node] = 1
        stack.append(node)
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                found.update(stack[stack.index(nxt):])
            elif state.get(nxt, 0) == 0:
                visit(nxt, stack)
        stack.pop()
        state[node] = 2

    for n in graph:
        if state.get(n, 0) == 0:
            visit(n, [])
    return found


def _sum2(a: pd.Series, b: pd.Series) -> np.ndarray:
    return np.where(a.isna() & b.isna(), np.nan, a.fillna(0) + b.fillna(0))


def _group(df: pd.DataFrame, key: str) -> pd.DataFrame:
    rows = []
    for k, g in df.groupby(key, sort=False, dropna=False):
        row = {key: k if k != "" else "(incomplete)", "n_actions": int(len(g)),
               "n_completed": int(g["status"].eq("completed").sum()), "n_overdue": int(g["overdue"].sum())}
        for c in MONEY:
            row[c] = float(g[c].sum()) if g[c].notna().any() else np.nan
            row[f"n_{c}"] = int(g[c].notna().sum())
        pr = g["progress_effective_pct"]
        row["mean_progress_pct"] = float(pr.mean()) if pr.notna().any() else np.nan
        rows.append(row)
    cols = [key, "n_actions", "n_completed", "n_overdue"] + [x for c in MONEY for x in (c, f"n_{c}")] + ["mean_progress_pct"]
    return pd.DataFrame(rows, columns=cols)


def _fmt_date(v) -> str:
    return "" if pd.isna(v) else pd.Timestamp(v).strftime("%Y-%m-%d")


def _num(v, fmt=",.0f") -> str:
    return "incomplete" if v is None or pd.isna(v) else format(v, fmt)


@dataclass
class ActionPlanResult:
    actions: pd.DataFrame
    by_status: pd.DataFrame
    by_topic: pd.DataFrame
    by_horizon: pd.DataFrame
    attention: pd.DataFrame
    impact_by_unit: pd.DataFrame
    summary: dict
    warnings: list = field(default_factory=list)
    company: str = ""
    as_of: str = ""

    def to_dict(self) -> dict:
        def recs(df):
            out = df.copy()
            for c in out.columns:
                if pd.api.types.is_datetime64_any_dtype(out[c]):
                    out[c] = out[c].dt.strftime("%Y-%m-%d")
            out = out.astype(object).where(pd.notna(out), None)
            return out.to_dict(orient="records")

        return {"company": self.company, "as_of": self.as_of, "summary": self.summary, "warnings": self.warnings,
                "actions": recs(self.actions), "by_status": recs(self.by_status), "by_topic": recs(self.by_topic),
                "by_horizon": recs(self.by_horizon), "attention": recs(self.attention),
                "impact_by_unit": recs(self.impact_by_unit)}

    def to_markdown(self) -> str:
        s = self.summary
        lines = [f"# Action plan tracker{' - ' + self.company if self.company else ''}", "",
                 "Aligned with ESRS 2 MDR-A (Actions and resources in relation to material sustainability matters, "
                 "Commission Delegated Regulation (EU) 2023/2772, ESRS 2 paras 66-69, AR 22-23); time horizons per "
                 "ESRS 1 para 77. Statuses, flags and the attention score are tool choices. Example data are "
                 "FICTIONAL unless your own register was used.", "",
                 f"* As of: {self.as_of}; reporting period end: {s['period_end'] or 'not given'}",
                 f"* Actions: {s['n_actions']} - " + ", ".join(f"{k} {v}" for k, v in s["status_counts"].items()),
                 f"* Overdue: {s['n_overdue']}; at risk: {s['n_at_risk']}; blocked by open dependencies: "
                 f"{s['n_blocked']}; completed late: {s['n_completed_late']}",
                 f"* Completeness: {s['completeness']:.1%} of tracked fields filled; {s['n_incomplete']} action(s) "
                 "incomplete",
                 f"* CapEx budget {_num(s['capex_budget_eur'])} EUR, actual {_num(s['capex_actual_eur'])} EUR, variance "
                 f"{_num(s['capex_variance_eur'])} EUR (sum over the {s['n_capex_variance_known']} action(s) with both budget and "
                 "actual; totals above include actions with only one of the two)",
                 f"* OpEx budget {_num(s['opex_budget_eur'])} EUR, actual {_num(s['opex_actual_eur'])} EUR, variance "
                 f"{_num(s['opex_variance_eur'])} EUR (sum over the {s['n_opex_variance_known']} action(s) with both budget and "
                 "actual)",
                 f"* Mean progress of open actions: {_num(s['mean_progress_open_pct'], '.1f')} %",
                 f"* Remedy actions (MDR-A para 68(d)): {s['n_remedy_actions']}", ""]
        if self.warnings:
            lines += ["## Warnings", ""] + [f"* {w}" for w in self.warnings] + [""]
        lines += ["## Attention list", "", "| Rank | Action | Status | Due | Flags | Score | Missing fields |",
                  "|---|---|---|---|---|---|---|"]
        for r in self.attention.itertuples():
            lines.append(f"| {r.rank} | {r.action_id} {r.title} | {r.status or 'incomplete'} | {_fmt_date(r.due_date)} | "
                         f"{r.flags} | {r.attention_score:.1f} | {r.missing_fields} |")
        for title, table, key in (("By status", self.by_status, "status"), ("By topic", self.by_topic, "topic"),
                                  ("By time horizon", self.by_horizon, "time_horizon")):
            lines += ["", f"## {title}", "",
                      f"| {key.replace('_', ' ').capitalize()} | Actions | Completed | Overdue | CapEx budget | "
                      "OpEx budget | CapEx actual | OpEx actual | Mean progress % |",
                      "|---|---|---|---|---|---|---|---|---|"]
            for r in table.itertuples():
                lines.append(f"| {getattr(r, key)} | {r.n_actions} | {r.n_completed} | {r.n_overdue} | "
                             f"{_num(r.capex_budget_eur)} | {_num(r.opex_budget_eur)} | {_num(r.capex_actual_eur)} | "
                             f"{_num(r.opex_actual_eur)} | {_num(r.mean_progress_pct, '.1f')} |")
        lines += ["", "## Impact delivery by unit", "",
                  "| Unit | Actions with expected | Both reported | Expected | Achieved | Delivery |",
                  "|---|---|---|---|---|---|"]
        for r in self.impact_by_unit.itertuples():
            dl = "incomplete" if pd.isna(r.delivery_ratio) else format(r.delivery_ratio, ".1%")
            lines.append(f"| {r.impact_unit} | {r.n_with_expected} | {r.n_both} | {_num(r.expected_impact, ',.1f')} | "
                         f"{_num(r.achieved_impact, ',.1f')} | {dl} |")
        lines += ["", "## Actions", "",
                  "| ID | Title | Topic | Owner | Status | Start | Due | Horizon | Progress % | Budget EUR | "
                  "Actual EUR | Missing fields |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in self.actions.itertuples():
            lines.append(f"| {r.action_id} | {r.title} | {r.topic or r.esrs_reference} | {r.owner or 'incomplete'} | "
                         f"{r.status or 'incomplete'} | {_fmt_date(r.start_date)} | {_fmt_date(r.due_date)} | "
                         f"{r.horizon or 'incomplete'} | {_num(r.progress_effective_pct, '.0f')} | "
                         f"{_num(r.budget_total_eur)} | {_num(r.actual_total_eur)} | {r.missing_fields} |")
        return "\n".join(lines) + "\n"


def track(actions: pd.DataFrame, as_of, period_end=None, due_soon_days: int = 90, short_months: int = 12,
          weights: dict | None = None, company: str = "") -> ActionPlanResult:
    """Evaluate an action register as of an explicit date."""
    as_of_ts = _to_date(as_of, "as_of")
    if as_of_ts is None:
        raise ActionsDataError("as_of is required (YYYY-MM-DD): overdue and at-risk flags need an explicit date")
    pe = _to_date(period_end, "period_end")
    if due_soon_days < 0:
        raise ActionsDataError("due_soon_days must be >= 0")
    if short_months <= 0:
        raise ActionsDataError("short_months must be > 0")
    w = dict(DEFAULT_WEIGHTS)
    if weights:
        bad = [k for k in weights if k not in w]
        if bad:
            raise ActionsDataError(f"unknown attention weight(s) {bad}; choose from {list(w)}")
        if any(float(v) < 0 for v in weights.values()):
            raise ActionsDataError("attention weights must be >= 0")
        w.update({k: float(v) for k, v in weights.items()})
    df = actions.copy().reset_index(drop=True)
    warnings: list[str] = []
    ids = set(df["action_id"])
    status_of = dict(zip(df["action_id"], df["status"]))

    pillars, pbases = [], []
    for r in df.itertuples():
        if r.pillar:
            pillars.append(r.pillar)
            pbases.append("given")
        else:
            p = _pillar_from_esrs(r.esrs_reference)
            pillars.append(p)
            pbases.append("derived from esrs_reference" if p else "")
    df["pillar_effective"] = pillars
    df["pillar_basis"] = pbases

    hz, hb = [], []
    for r in df.itertuples():
        if r.time_horizon:
            hz.append(r.time_horizon)
            hb.append("given")
        else:
            h = derive_horizon(r.due_date, pe, short_months)
            hz.append(h)
            hb.append("derived from due_date (ESRS 1 para 77)" if h else "")
    df["horizon"] = hz
    df["horizon_basis"] = hb
    if pe is None and (df["time_horizon"].eq("") & df["due_date"].notna()).any():
        warnings.append("no period_end given: time horizon not derived from due dates (ESRS 1 para 77 counts from the "
                        "end of the reporting period)")

    prog, pbasis = [], []
    for r in df.itertuples():
        if not pd.isna(r.progress_pct):
            prog.append(float(r.progress_pct))
            pbasis.append("reported")
        elif r.status == "completed":
            prog.append(100.0)
            pbasis.append("completed status")
        else:
            prog.append(np.nan)
            pbasis.append("")
    df["progress_effective_pct"] = prog
    df["progress_basis"] = pbasis

    dep_lists = [_split_ids(x) for x in df["dependencies"]]
    unknown = sorted({d for lst in dep_lists for d in lst if d not in ids})
    if unknown:
        warnings.append(f"dependencies reference unknown action id(s) {unknown}")
    graph = {a: [d for d in lst if d in ids] for a, lst in zip(df["action_id"], dep_lists)}
    cyc = _cycles(graph)
    if cyc:
        warnings.append(f"circular dependencies among {sorted(cyc)}")
    df["open_dependencies"] = [";".join(d for d in lst if d in ids and status_of.get(d) not in ("completed", "cancelled"))
                              for lst in dep_lists]
    df["unknown_dependencies"] = [";".join(d for d in lst if d not in ids) for lst in dep_lists]
    df["blocked"] = [bool(o) and (s in OPEN_STATUSES or s == "") for o, s in zip(df["open_dependencies"], df["status"])]

    closed = df["status"].isin(["completed", "cancelled"])
    df["days_to_due"] = (df["due_date"] - as_of_ts).dt.days
    df["overdue"] = df["due_date"].notna() & (df["due_date"] < as_of_ts) & ~closed
    df["days_overdue"] = np.where(df["overdue"], -df["days_to_due"].fillna(0), 0).astype(int)
    df["completed_late"] = (df["status"].eq("completed") & df["due_date"].notna() & df["completion_date"].notna()
                           & (df["completion_date"] > df["due_date"]))
    elapsed = []
    for r in df.itertuples():
        if pd.notna(r.start_date) and pd.notna(r.due_date):
            span = (r.due_date - r.start_date).days
            if span <= 0:
                elapsed.append(100.0 if as_of_ts >= r.due_date else 0.0)
            else:
                elapsed.append(float(np.clip((as_of_ts - r.start_date).days / span, 0, 1) * 100))
        else:
            elapsed.append(np.nan)
    df["time_elapsed_pct"] = elapsed

    flags, at_risk = [], []
    for r in df.itertuples():
        f = []
        risk = False
        is_open = r.status in OPEN_STATUSES or r.status == ""
        if r.overdue:
            f.append(f"overdue {r.days_overdue} d")
        if is_open and not r.overdue and pd.notna(r.due_date) and 0 <= r.days_to_due <= due_soon_days:
            if pd.isna(r.progress_effective_pct) or r.progress_effective_pct < 100:
                risk = True
                f.append(f"due in {int(r.days_to_due)} d")
        if (is_open and not r.overdue and pd.notna(r.time_elapsed_pct) and pd.notna(r.progress_effective_pct)
                and r.progress_effective_pct + 10 < r.time_elapsed_pct):
            risk = True
            f.append("behind schedule")
        if r.status == "on hold":
            risk = risk or is_open
            f.append("on hold")
        if r.blocked:
            f.append(f"blocked by {r.open_dependencies}")
        if r.completed_late:
            f.append("completed late")
        if r.status == "completed" and pd.isna(r.completion_date):
            f.append("completed without completion date")
        if r.status == "":
            f.append("status missing")
        if r.unknown_dependencies:
            f.append(f"unknown dependency {r.unknown_dependencies}")
        at_risk.append(bool(risk and is_open))
        flags.append(f)
    df["at_risk"] = at_risk

    df["budget_total_eur"] = _sum2(df["capex_budget_eur"], df["opex_budget_eur"])
    df["actual_total_eur"] = _sum2(df["capex_actual_eur"], df["opex_actual_eur"])
    df["capex_variance_eur"] = df["capex_actual_eur"] - df["capex_budget_eur"]
    df["opex_variance_eur"] = df["opex_actual_eur"] - df["opex_budget_eur"]
    partial = ((df["capex_budget_eur"].notna() != df["capex_actual_eur"].notna())
               | (df["opex_budget_eur"].notna() != df["opex_actual_eur"].notna()))
    known_var = df["capex_variance_eur"].notna() | df["opex_variance_eur"].notna()
    df["budget_variance_eur"] = np.where(known_var & ~partial,
                                        df["capex_variance_eur"].fillna(0) + df["opex_variance_eur"].fillna(0), np.nan)
    df["spend_ratio"] = np.where((df["budget_total_eur"] > 0) & df["actual_total_eur"].notna(),
                                 df["actual_total_eur"] / df["budget_total_eur"].where(df["budget_total_eur"] > 0, 1),
                                 np.nan)
    df.loc[partial, "spend_ratio"] = np.nan
    df["impact_delivery_ratio"] = np.where(df["expected_impact"].notna() & df["achieved_impact"].notna()
                                           & (df["expected_impact"] != 0),
                                           df["achieved_impact"] / df["expected_impact"].where(df["expected_impact"] != 0, 1),
                                           np.nan)
    no_unit = df["impact_unit"].eq("") & (df["expected_impact"].notna() | df["achieved_impact"].notna())
    if no_unit.any():
        warnings.append(f"impact value without impact_unit for {df.loc[no_unit, 'action_id'].tolist()}; "
                        "kept out of the delivery-by-unit table")

    miss, comp = [], []
    for i, r in enumerate(df.itertuples()):
        m = []
        if not r.owner:
            m.append("owner")
        if not r.topic and not r.esrs_reference:
            m.append("topic_or_esrs")
        if not r.status:
            m.append("status")
        if pd.isna(r.due_date) and not r.horizon:
            m.append("due_or_horizon")
        if not r.scope:
            m.append("scope")
        if pd.isna(r.capex_budget_eur) and pd.isna(r.opex_budget_eur):
            m.append("budget")
        if pd.isna(r.expected_impact):
            m.append("expected_impact")
        if pd.isna(r.progress_effective_pct):
            m.append("progress")
        if not r.verification:
            m.append("verification")
        miss.append(";".join(m))
        comp.append(1 - len(m) / len(COMPLETENESS_FIELDS))
        if m:
            flags[i].append("incomplete record")
    df["missing_fields"] = miss
    df["completeness"] = comp
    df["record_status"] = np.where(df["missing_fields"].eq(""), "complete", "incomplete")
    df["flags"] = ["; ".join(f) for f in flags]

    budgets = df["budget_total_eur"].fillna(0)
    max_b = float(budgets.max()) if len(budgets) else 0.0
    scores = []
    for r, b in zip(df.itertuples(), budgets):
        if r.status in ("completed", "cancelled"):
            scores.append(0.0)
            continue
        sc = 0.0
        if r.overdue:
            sc += w["overdue"]
        if r.at_risk:
            sc += w["at_risk"]
        if r.status == "on hold":
            sc += w["on_hold"]
        if r.blocked:
            sc += w["blocked"]
        if "behind schedule" in r.flags:
            sc += w["behind"]
        if r.record_status == "incomplete":
            sc += w["incomplete"]
        if max_b > 0:
            sc += w["budget_share"] * b / max_b
        scores.append(round(sc, 2))
    df["attention_score"] = scores

    order = {s: i for i, s in enumerate(STATUSES)}
    by_status = _group(df.assign(status=df["status"].replace("", "(incomplete)")), "status")
    by_status = by_status.sort_values("status", key=lambda s: s.map(lambda v: order.get(v, 99))).reset_index(drop=True)
    topic_key = df["topic"].where(df["topic"].ne(""), df["esrs_reference"])
    by_topic = _group(df.assign(topic=topic_key), "topic").sort_values(
        "n_actions", ascending=False, kind="mergesort").reset_index(drop=True)
    horder = {"short": 0, "medium": 1, "long": 2}
    by_horizon = _group(df, "horizon").rename(columns={"horizon": "time_horizon"})
    by_horizon = by_horizon.sort_values("time_horizon", key=lambda s: s.map(lambda v: horder.get(v, 9))).reset_index(
        drop=True)

    att = df[~df["status"].isin(["completed", "cancelled"])].sort_values(
        ["attention_score", "days_to_due"], ascending=[False, True], na_position="last", kind="mergesort")
    att = att[["action_id", "title", "status", "owner", "due_date", "flags", "attention_score", "missing_fields"]].copy()
    att.insert(0, "rank", range(1, len(att) + 1))
    att = att.reset_index(drop=True)

    imp_rows = []
    for u in [u for u in pd.unique(df["impact_unit"]) if u]:
        g = df[df["impact_unit"].eq(u)]
        both = g["expected_impact"].notna() & g["achieved_impact"].notna()
        e = float(g.loc[both, "expected_impact"].sum()) if both.any() else np.nan
        a = float(g.loc[both, "achieved_impact"].sum()) if both.any() else np.nan
        imp_rows.append({"impact_unit": u, "n_with_expected": int(g["expected_impact"].notna().sum()),
                         "n_both": int(both.sum()), "expected_impact": e, "achieved_impact": a,
                         "delivery_ratio": (a / e) if both.any() and e != 0 else np.nan})
    impact_by_unit = pd.DataFrame(imp_rows, columns=["impact_unit", "n_with_expected", "n_both", "expected_impact",
                                                     "achieved_impact", "delivery_ratio"])

    def tot(c):
        return float(df[c].sum()) if df[c].notna().any() else None

    def var(kind):
        v = df[f"{kind}_variance_eur"]
        return float(v.sum()) if v.notna().any() else None

    open_prog = df.loc[df["status"].isin(OPEN_STATUSES) | df["status"].eq(""), "progress_effective_pct"]
    summary = {
        "as_of": as_of_ts.strftime("%Y-%m-%d"),
        "period_end": pe.strftime("%Y-%m-%d") if pe is not None else None,
        "n_actions": int(len(df)),
        "status_counts": {s: int(df["status"].eq(s).sum()) for s in STATUSES} | (
            {"(incomplete)": int(df["status"].eq("").sum())} if df["status"].eq("").any() else {}),
        "n_overdue": int(df["overdue"].sum()),
        "overdue_ids": df.loc[df["overdue"], "action_id"].tolist(),
        "n_at_risk": int(df["at_risk"].sum()),
        "at_risk_ids": df.loc[df["at_risk"], "action_id"].tolist(),
        "n_blocked": int(df["blocked"].sum()),
        "n_completed_late": int(df["completed_late"].sum()),
        "n_incomplete": int(df["record_status"].eq("incomplete").sum()),
        "completeness": float(df["completeness"].mean()),
        "horizon_counts": {h: int(df["horizon"].eq(h).sum()) for h in HORIZONS} | {
            "(incomplete)": int(df["horizon"].eq("").sum())},
        "capex_budget_eur": tot("capex_budget_eur"), "opex_budget_eur": tot("opex_budget_eur"),
        "capex_actual_eur": tot("capex_actual_eur"), "opex_actual_eur": tot("opex_actual_eur"),
        "capex_variance_eur": var("capex"), "opex_variance_eur": var("opex"),
        "n_capex_variance_known": int(df["capex_variance_eur"].notna().sum()),
        "n_opex_variance_known": int(df["opex_variance_eur"].notna().sum()),
        "mean_progress_open_pct": float(open_prog.mean()) if open_prog.notna().any() else None,
        "n_remedy_actions": int(sum(1 for v in df["remedy"] if v is True)),
        "attention_weights": w,
        "due_soon_days": due_soon_days,
    }
    if summary["n_incomplete"]:
        warnings.append(f"{summary['n_incomplete']} action(s) have missing tracked fields; listed in missing_fields, "
                        "not filled in")
    cols = COLUMNS + ["pillar_effective", "pillar_basis", "horizon", "horizon_basis", "progress_effective_pct",
                      "progress_basis", "time_elapsed_pct", "days_to_due", "overdue", "days_overdue", "at_risk",
                      "blocked", "open_dependencies", "unknown_dependencies", "completed_late", "budget_total_eur",
                      "actual_total_eur", "capex_variance_eur", "opex_variance_eur", "budget_variance_eur",
                      "spend_ratio", "impact_delivery_ratio", "missing_fields", "completeness", "record_status",
                      "flags", "attention_score"]
    return ActionPlanResult(df[cols], by_status, by_topic, by_horizon, att, impact_by_unit, summary, warnings,
                            company, as_of_ts.strftime("%Y-%m-%d"))
