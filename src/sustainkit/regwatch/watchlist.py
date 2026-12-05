"""Regulatory watchlist: obligations with deadlines, applicability tests and calendar export.

One row per *obligation* (a regulation can have several rows, e.g. one per size tier or per
step). Each row carries a citation (``source_ref``, ``source_url``) and the date it was last
checked against that source (``verified_on``). The tool never invents dates: it only computes
the next occurrence of what the row says and how close it is.

Statuses (tool choices, all overridable):

* ``not_applicable``: the applicability rule is False for the profile, or ``status`` says so
* ``applicability_unknown``: the rule needs a profile value that is missing; reported, never guessed
* ``done``: one-off obligation marked done, or a recurring one whose latest past occurrence is
  covered by ``last_done``
* ``overdue``: a due date before ``as_of`` that is not covered
* ``due_soon``: next due date within ``lead_days`` (default 90)
* ``upcoming``: later than that
* ``stale_source``: a warning (not a status) when ``verified_on`` is older than ``stale_days``
  (default 180), because regulations change. EUDR, for example, was postponed twice.

Recurrence: ``none`` (default), ``annual`` / ``1y``, ``triennial`` / ``3y``, or any ``<n>y``.
Occurrences fall on the same calendar day as ``due_date``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from sustainkit.regwatch.rules import RuleError, evaluate, parse_rule, rule_keys

REQUIRED = ["item_id", "regulation", "obligation", "due_date"]
OPTIONAL = ["jurisdiction", "topic", "applies_if", "recurrence", "status", "last_done", "owner", "lead_days",
            "source_ref", "source_url", "verified_on", "notes"]
STATUSES_IN = ("open", "in_progress", "done", "not_applicable")
STATUSES_OUT = ("overdue", "due_soon", "upcoming", "done", "applicability_unknown", "not_applicable")


class WatchlistError(ValueError):
    """Raised with every problem found in a watchlist."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("watchlist has problems:\n- " + "\n- ".join(problems))


@dataclass
class WatchConfig:
    lead_days: int = 90  # due_soon window (tool choice)
    stale_days: int = 180  # verified_on older than this -> warning (tool choice)
    horizon_years: int = 6  # how far recurring obligations are expanded for upcoming() / ics


def recurrence_years(v) -> int:
    s = "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v).strip().lower()
    if s in ("", "none", "once", "one-off"):
        return 0
    if s in ("annual", "yearly"):
        return 1
    if s == "triennial":
        return 3
    m = re.fullmatch(r"(\d+)\s*y", s)
    if m and int(m.group(1)) > 0:
        return int(m.group(1))
    raise ValueError(f"unknown recurrence {v!r} (use none, annual, triennial or <n>y)")


def _date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
        return None
    s = str(v).strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?", s):
        raise ValueError(f"{v!r} is not an ISO date (YYYY-MM-DD)")
    return pd.Timestamp(s[:10]).date()


def _add_years(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year + n)
    except ValueError:  # 29 Feb -> 28 Feb
        return d.replace(year=d.year + n, day=28)


def occurrences(first: date, every_years: int, until: date) -> list[date]:
    if every_years == 0:
        return [first]
    out, d, k = [], first, 0
    while d <= until:
        out.append(d)
        k += 1
        d = _add_years(first, every_years * k)
    return out or [first]


def load_watchlist(path, sheet: str | None = None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        xl = pd.ExcelFile(p)
        name = sheet or next((s for s in xl.sheet_names if "watch" in s.lower() or "reg" in s.lower()), xl.sheet_names[0])
        df = xl.parse(name, dtype=str)
    else:
        df = pd.read_csv(p, comment="#", dtype=str, keep_default_na=False)
    df.columns = [str(c).strip().lower() for c in df.columns]
    return df


def _clean(df: pd.DataFrame) -> pd.DataFrame:
    """Lower-case column names; blanks/NaN -> '' so hand-built frames behave like loaded CSVs."""
    out = df.copy()
    out.columns = [str(c).strip().lower() for c in out.columns]
    return out.astype(object).where(out.notna(), "").astype(str)


def validate_watchlist(df: pd.DataFrame) -> list[str]:
    """Return every problem found (empty list = valid)."""
    df = _clean(df)
    probs = []
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        return [f"missing required column(s): {', '.join(missing)}"]
    ids = df["item_id"].astype(str).str.strip()
    for d in sorted(set(ids[ids.duplicated()])):
        probs.append(f"duplicate item_id {d!r}")
    for i, r in df.iterrows():
        rid = str(r["item_id"]).strip() or f"row {i + 2}"
        for c in REQUIRED:
            if str(r.get(c, "")).strip() == "":
                probs.append(f"{rid}: {c} is empty")
        for c in ("due_date", "last_done", "verified_on"):
            v = r.get(c, "")
            if str(v).strip():
                try:
                    _date(v)
                except (ValueError, TypeError):
                    probs.append(f"{rid}: {c} {v!r} is not a date (YYYY-MM-DD)")
        try:
            recurrence_years(r.get("recurrence", ""))
        except ValueError as exc:
            probs.append(f"{rid}: {exc}")
        st = str(r.get("status", "")).strip().lower()
        if st and st not in STATUSES_IN:
            probs.append(f"{rid}: status {st!r} not in {', '.join(STATUSES_IN)}")
        rule = str(r.get("applies_if", "")).strip()
        if rule:
            try:
                parse_rule(rule)
            except RuleError as exc:
                probs.append(f"{rid}: {exc}")
        ld = str(r.get("lead_days", "")).strip()
        if ld and not re.fullmatch(r"\d+", ld):
            probs.append(f"{rid}: lead_days {ld!r} must be a whole number of days")
        url = str(r.get("source_url", "")).strip()
        if url and not url.startswith(("http://", "https://")):
            probs.append(f"{rid}: source_url must start with http(s)://")
    return probs


@dataclass
class WatchResult:
    table: pd.DataFrame
    as_of: date
    profile: dict
    config: WatchConfig
    warnings: list[str] = field(default_factory=list)

    def counts(self) -> pd.Series:
        return self.table["state"].value_counts().reindex(list(STATUSES_OUT), fill_value=0)

    def missing_profile_keys(self) -> list[str]:
        keys = set()
        for rule in self.table.loc[self.table["state"] == "applicability_unknown", "applies_if"]:
            keys |= {k for k in rule_keys(rule) if self.profile.get(k) is None}
        return sorted(keys)

    def upcoming(self, years: int | None = None) -> pd.DataFrame:
        """Every dated occurrence of applicable, not-done obligations from ``as_of`` within ``years``."""
        years = self.config.horizon_years if years is None else years
        until = _add_years(self.as_of, years)
        rows = []
        for _, r in self.table.iterrows():
            if r["state"] in ("not_applicable", "done"):
                continue
            for d in occurrences(r["first_due"], r["every_years"], until):
                if d < self.as_of and not (r["state"] == "overdue" and d == r["next_due"]):
                    continue
                if r["state"] == "applicability_unknown":
                    st = "applicability_unknown"
                elif d < self.as_of:
                    st = "overdue"
                else:
                    st = "due_soon" if (d - self.as_of).days <= int(r["lead_days"]) else "upcoming"
                rows.append({"date": d, "item_id": r["item_id"], "regulation": r["regulation"],
                             "obligation": r["obligation"], "state": st})
        return pd.DataFrame(rows, columns=["date", "item_id", "regulation", "obligation", "state"]).sort_values(
            ["date", "item_id"]).reset_index(drop=True)

    def to_markdown(self) -> str:
        c = self.counts()
        lines = [f"# Regulatory watchlist ({self.as_of:%Y-%m-%d})", "",
                 "Counts: " + ", ".join(f"{k} {int(v)}" for k, v in c.items()), ""]
        if self.missing_profile_keys():
            lines += ["Missing profile values (applicability unknown): " + ", ".join(self.missing_profile_keys()), ""]
        lines += ["| Item | Regulation | Obligation | Applies | Next due | Days | State | Source |",
                  "|---|---|---|---|---|---:|---|---|"]
        t = self.table.sort_values(["state_rank", "next_due"])
        for _, r in t.iterrows():
            app = {True: "yes", False: "no", None: "unknown"}[r["applies"]]
            days = "" if pd.isna(r["days_to_due"]) else int(r["days_to_due"])
            lines.append(f"| {r['item_id']} | {r['regulation']} | {r['obligation']} | {app} | {r['next_due']:%Y-%m-%d} | "
                         f"{days} | {r['state']} | {r['source_ref']} |")
        if self.warnings:
            lines += ["", "Warnings:", ""] + [f"- {w}" for w in self.warnings]
        lines += ["", "Not legal advice. Dates come from the cited sources as of `verified_on`; check national "
                  "transposition and later amendments."]
        return "\n".join(lines) + "\n"

    def to_ics(self, path=None, include_unknown: bool = True, prodid: str = "-//sustainkit//regwatch//EN") -> str:
        """RFC 5545 calendar: one all-day VEVENT per applicable, open obligation (RRULE for recurring)
        with a display alarm ``lead_days`` before. Returns the text and writes it if ``path`` is given."""
        now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{prodid}", "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
        keep = ("overdue", "due_soon", "upcoming") + (("applicability_unknown",) if include_unknown else ())
        for _, r in self.table[self.table["state"].isin(keep)].iterrows():
            d = r["next_due"]
            title = f"{r['regulation']}: {r['obligation']}"
            if r["state"] == "applicability_unknown":
                title = "[check applicability] " + title
            desc = f"{r['obligation']}\nSource: {r['source_ref']} {r['source_url']}\nVerified on: {r['verified_on']}"
            ev = ["BEGIN:VEVENT", f"UID:{_ics_uid(r['item_id'])}@sustainkit-regwatch", f"DTSTAMP:{now}",
                  f"DTSTART;VALUE=DATE:{d:%Y%m%d}", f"DTEND;VALUE=DATE:{(pd.Timestamp(d) + pd.Timedelta(days=1)):%Y%m%d}",
                  f"SUMMARY:{_ics_escape(title)}", f"DESCRIPTION:{_ics_escape(desc)}"]
            if r["source_url"]:
                ev.append(f"URL:{r['source_url']}")
            if r["every_years"]:
                ev.append(f"RRULE:FREQ=YEARLY;INTERVAL={int(r['every_years'])}")
            ev += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_ics_escape(title)}",
                   f"TRIGGER:-P{int(r['lead_days'])}D", "END:VALARM", "END:VEVENT"]
            out += ev
        out.append("END:VCALENDAR")
        text = "\r\n".join(_fold(line) for line in out) + "\r\n"
        if path is not None:
            Path(path).write_bytes(text.encode("utf-8"))
        return text


def _ics_uid(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "-", str(s))


def _ics_escape(s: str) -> str:
    """TEXT escaping (RFC 5545 section 3.3.11): backslash, semicolon, comma, newline."""
    s = str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
    return s.replace("\r\n", "\n").replace("\n", "\\n")


def _fold(line: str, limit: int = 75) -> str:
    """Fold content lines longer than 75 octets (RFC 5545 section 3.1), never splitting a UTF-8 character."""
    b = line.encode("utf-8")
    if len(b) <= limit:
        return line
    parts, cur, size, first = [], "", 0, True
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > (limit if first else limit - 1):
            parts.append(cur)
            cur, size, first = "", 0, False
        cur += ch
        size += n
    parts.append(cur)
    return "\r\n ".join(parts)


def check(df: pd.DataFrame, profile: dict, as_of=None, config: WatchConfig | None = None) -> WatchResult:
    """Evaluate applicability and deadline status for every obligation."""
    probs = validate_watchlist(df)
    if probs:
        raise WatchlistError(probs)
    df = _clean(df)
    cfg = config or WatchConfig()
    today = _date(as_of) if as_of is not None else date.today()
    rows, warns = [], []
    for _, r in df.iterrows():
        g = lambda c: str(r.get(c, "")).strip()  # noqa: E731
        rule = g("applies_if")
        applies = evaluate(rule, profile)
        every = recurrence_years(g("recurrence"))
        first = _date(g("due_date"))
        lead = int(g("lead_days")) if g("lead_days") else cfg.lead_days
        last_done = _date(g("last_done"))
        st_in = g("status").lower() or "open"
        occ = occurrences(first, every, _add_years(today, 1)) if every else [first]
        past = [d for d in occ if d < today]
        future = [d for d in occ if d >= today]
        latest_past = past[-1] if past else None
        nxt = future[0] if future else latest_past
        def covered(occ_date: date) -> bool:
            if every == 0:
                return st_in == "done" or last_done is not None
            # done for an occurrence = last_done after the previous occurrence (within that cycle)
            return last_done is not None and last_done > _add_years(occ_date, -every)

        if st_in == "not_applicable" or applies is False:
            state = "not_applicable"
        elif applies is None:
            state = "applicability_unknown"
        elif every == 0 and covered(first):
            state = "done"
        elif latest_past is not None and not covered(latest_past):
            state, nxt = "overdue", latest_past
        else:
            nxt = future[0]
            state = "due_soon" if (nxt - today).days <= lead else "upcoming"
        if state == "applicability_unknown" and nxt < today:
            warns.append(f"{g('item_id')}: applicability unknown and the date {nxt} has passed; if it applies, it applies now")
        ver = _date(g("verified_on"))
        if ver is None:
            warns.append(f"{g('item_id')}: no verified_on date; check the source")
        elif (today - ver).days > cfg.stale_days:
            warns.append(f"{g('item_id')}: source last verified {ver} (> {cfg.stale_days} days ago); re-check")
        if st_in == "done" and every:
            warns.append(f"{g('item_id')}: status 'done' on a recurring obligation is ignored; use last_done")
        rows.append({"item_id": g("item_id"), "regulation": g("regulation"), "obligation": g("obligation"),
                     "jurisdiction": g("jurisdiction"), "topic": g("topic"), "applies_if": rule, "applies": applies,
                     "first_due": first, "every_years": every, "next_due": nxt,
                     "days_to_due": (nxt - today).days if state not in ("not_applicable",) else float("nan"),
                     "state": state, "state_rank": STATUSES_OUT.index(state), "status_input": st_in,
                     "last_done": last_done, "lead_days": lead, "owner": g("owner"), "source_ref": g("source_ref"),
                     "source_url": g("source_url"), "verified_on": g("verified_on"), "notes": g("notes")})
    return WatchResult(pd.DataFrame(rows), today, profile, cfg, warns)
