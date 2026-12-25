"""``sustainkit actions ...`` commands."""
from __future__ import annotations

import json
import sys
from importlib import resources
from pathlib import Path

from sustainkit.actions.tracker import ActionsDataError, load_actions, track

EXAMPLE_FILES = ("action_plan.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.actions") / "data" / "example"))


def _weights(text):
    if not text:
        return None
    out = {}
    for part in text.split(","):
        if not part.strip():
            continue
        k, _, v = part.partition("=")
        try:
            out[k.strip()] = float(v)
        except ValueError as exc:
            raise ActionsDataError(f"attention weight {part!r} is not a number") from exc
    return out


def cmd_track(args) -> int:
    res = track(load_actions(args.input, args.sheet), args.as_of, period_end=args.period_end,
                due_soon_days=args.due_soon_days, short_months=args.short_months, weights=_weights(args.weights),
                company=args.company or "")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.actions.to_csv(p, index=False, date_format="%Y-%m-%d")),
            (args.attention_csv, lambda p: res.attention.to_csv(p, index=False, date_format="%Y-%m-%d")),
            (args.summary_csv, lambda p: _summary_csv(res, p)),
            (args.json, lambda p: Path(p).write_text(json.dumps(res.to_dict(), indent=2, default=str), encoding="utf-8")),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.actions.plot import plot_actions

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_actions(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    show = res.actions[["action_id", "status", "owner", "due_date", "horizon", "progress_effective_pct",
                        "budget_total_eur", "actual_total_eur", "record_status", "flags", "attention_score"]].copy()
    show["due_date"] = show["due_date"].dt.strftime("%Y-%m-%d").fillna("")
    print(show.round(1).to_string(index=False))
    s = res.summary
    print(f"as of {s['as_of']}: actions {s['n_actions']}; status {s['status_counts']}; overdue {s['n_overdue']} "
          f"{s['overdue_ids']}; at risk {s['n_at_risk']} {s['at_risk_ids']}; blocked {s['n_blocked']}; "
          f"incomplete {s['n_incomplete']}; completeness {s['completeness']:.1%}")
    return 0


def _summary_csv(res, path):
    import pandas as pd

    parts = []
    for name, table, key in (("status", res.by_status, "status"), ("topic", res.by_topic, "topic"),
                             ("time_horizon", res.by_horizon, "time_horizon")):
        t = table.rename(columns={key: "group"}).copy()
        t.insert(0, "grouping", name)
        parts.append(t)
    pd.concat(parts, ignore_index=True).to_csv(path, index=False)


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("actions", help="action plan / initiative tracker (ESRS 2 MDR-A)")
    s = p.add_subparsers(dest="actions_command", required=True)
    b = s.add_parser("track", help="track an action plan as of a date")
    b.add_argument("input", help="action register CSV or Excel")
    b.add_argument("--as-of", required=True, help="status date YYYY-MM-DD (required)")
    b.add_argument("--period-end", default=None, help="end of the reporting period, for ESRS 1 para 77 horizons")
    b.add_argument("--sheet", default=None)
    b.add_argument("--due-soon-days", type=int, default=90)
    b.add_argument("--short-months", type=int, default=12, help="length of the short-term horizon in months")
    b.add_argument("--weights", default=None, help="attention weights, e.g. overdue=50,at_risk=20")
    b.add_argument("--company", default=None)
    b.add_argument("--csv", default=None, help="write action results")
    b.add_argument("--attention-csv", default=None, help="write ranked attention list")
    b.add_argument("--summary-csv", default=None, help="write counts and budgets by status, topic and horizon")
    b.add_argument("--json", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None)
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_track)
    e = s.add_parser("example", help="write the fictional example action plan")
    e.add_argument("dest", nargs="?", default="actions_example")
    e.set_defaults(func=cmd_example)


__all__ = ["ActionsDataError", "add_parser"]
