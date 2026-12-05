"""``sustainkit regwatch ...`` commands."""

from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.regwatch.profile import load_profile
from sustainkit.regwatch.watchlist import WatchConfig, WatchlistError, check, load_watchlist


def example_paths() -> tuple[Path, Path]:
    base = resources.files("sustainkit.regwatch") / "data" / "example"
    return Path(str(base / "watchlist.csv")), Path(str(base / "profile.csv"))


def cmd_check(args) -> int:
    res = check(load_watchlist(args.input, args.sheet), load_profile(args.profile) if args.profile else {},
                as_of=args.as_of, config=WatchConfig(lead_days=args.lead_days, stale_days=args.stale_days))
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    if res.missing_profile_keys():
        print("applicability unknown: add these profile values: " + ", ".join(res.missing_profile_keys()), file=sys.stderr)
    outs = [(args.csv, lambda p: res.table.drop(columns=["state_rank"]).to_csv(p, index=False)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8")),
            (args.ics, lambda p: res.to_ics(p, include_unknown=not args.ics_applicable_only)),
            (args.upcoming, lambda p: res.upcoming(args.years).to_csv(p, index=False))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.regwatch.plot import plot_timeline

        plot_timeline(res, args.chart, years=args.years)
        print(f"wrote {args.chart}")
    t = res.table.sort_values(["state_rank", "next_due"])
    print(t[["item_id", "next_due", "days_to_due", "state", "obligation"]].to_string(index=False, max_colwidth=60))
    return 0


def cmd_example(args) -> int:
    wl, prof = example_paths()
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "watchlist.csv").write_bytes(wl.read_bytes())
    (dest / "profile.csv").write_bytes(prof.read_bytes())
    print(f"wrote {dest / 'watchlist.csv'} and {dest / 'profile.csv'} (FICTIONAL company; cited regulation rows)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("regwatch", help="regulatory watchlist: deadlines, applicability tests, .ics export")
    s = p.add_subparsers(dest="regwatch_command", required=True)
    c = s.add_parser("check", help="evaluate applicability and deadline status of a watchlist")
    c.add_argument("input", help="watchlist CSV or Excel")
    c.add_argument("--profile", default=None, help="company profile (key,value CSV or JSON)")
    c.add_argument("--sheet", default=None)
    c.add_argument("--as-of", default=None, help="reference date (default today)")
    c.add_argument("--lead-days", type=int, default=90, help="due_soon window in days (default 90)")
    c.add_argument("--stale-days", type=int, default=180, help="warn when verified_on is older (default 180)")
    c.add_argument("--years", type=int, default=5, help="horizon for --upcoming and --chart (default 5)")
    c.add_argument("--csv", default=None)
    c.add_argument("--markdown", default=None)
    c.add_argument("--ics", default=None, help="write an iCalendar (.ics) file with reminders")
    c.add_argument("--ics-applicable-only", action="store_true", help="leave applicability-unknown items out of the .ics")
    c.add_argument("--upcoming", default=None, help="write every dated occurrence within --years (CSV)")
    c.add_argument("--chart", default=None, help="write the deadline timeline (PNG)")
    c.set_defaults(func=cmd_check)
    e = s.add_parser("example", help="write the example watchlist and FICTIONAL profile")
    e.add_argument("dest", nargs="?", default="regwatch_example")
    e.set_defaults(func=cmd_example)


__all__ = ["WatchlistError", "add_parser"]
