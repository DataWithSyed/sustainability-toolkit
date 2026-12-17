"""``sustainkit water ...`` commands."""

from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.water.balance import WaterConfig, WaterDataError, compute, load_flows, load_revenue, load_sites

EXAMPLE_FILES = ("flows.csv", "sites.csv", "revenue.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.water") / "data" / "example"))


def cmd_balance(args) -> int:
    sites = load_sites(args.sites) if args.sites else None
    rev = load_revenue(args.revenue) if args.revenue else None
    res = compute(load_flows(args.input, args.sheet), sites, rev, WaterConfig(unaccounted_tolerance=args.tolerance))
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.totals.to_csv(p, index=False)),
            (args.sites_csv, lambda p: res.site_balance.to_csv(p, index=False)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.water.plot import plot_balance

        plot_balance(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    cols = ["year", "withdrawal_m3", "discharge_m3", "consumption_m3", "consumption_at_risk_m3", "recycled_m3",
            "storage_change_m3", "intensity_m3_per_eur_m"]
    print(res.totals[cols].round(1).to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("water", help="site water balance, ESRS E3-4 / GRI 303 metrics, water intensity")
    s = p.add_subparsers(dest="water_command", required=True)
    b = s.add_parser("balance", help="water balance per site and year, E3-4 totals and intensity")
    b.add_argument("input", help="flows CSV or Excel (site_id, year, flow, category, quality, volume_m3, basis)")
    b.add_argument("--sheet", default=None)
    b.add_argument("--sites", default=None, help="site register with water_stress (WRI Aqueduct category)")
    b.add_argument("--revenue", default=None, help="year, net_revenue_eur_m[, production, production_unit]")
    b.add_argument("--tolerance", type=float, default=0.10, help="unaccounted share of withdrawal that triggers a warning")
    b.add_argument("--csv", default=None, help="write yearly totals")
    b.add_argument("--sites-csv", default=None, help="write the site balance")
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None, help="write the balance chart (PNG)")
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_balance)
    e = s.add_parser("example", help="write the fictional example files")
    e.add_argument("dest", nargs="?", default="water_example")
    e.set_defaults(func=cmd_example)


__all__ = ["WaterDataError", "add_parser"]
