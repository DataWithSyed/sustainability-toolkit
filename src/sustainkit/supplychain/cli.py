"""``sustainkit supplychain ...`` commands."""
from __future__ import annotations

import json
import sys
from importlib import resources
from pathlib import Path

from sustainkit.supplychain.suppliers import (WGI_DIMENSIONS, SupplyChainDataError, country_risk, load_register,
                                              parse_weights, screen)

EXAMPLE_FILES = ("supplier_register.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.supplychain") / "data" / "example"))


def cmd_screen(args) -> int:
    dims = args.wgi_dims.split(",") if args.wgi_dims else None
    res = screen(load_register(args.input, args.sheet), parse_weights(args.weights), dims,
                 min_coverage=args.min_coverage, company=args.company or "")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.suppliers.to_csv(p, index=False)),
            (args.countries_csv, lambda p: res.countries.to_csv(p, index=False)),
            (args.json, lambda p: Path(p).write_text(json.dumps(res.to_dict(), indent=2, default=str), encoding="utf-8")),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.supplychain.plot import plot_suppliers

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_suppliers(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    print(res.suppliers[["supplier_id", "country_iso3", "annual_spend_eur", "critical", "risk_country", "risk_sector",
                         "risk_audit", "risk_conduct", "coverage", "composite_risk", "band", "status", "priority"]]
          .round(1).to_string(index=False))
    s = res.summary
    sw = "n/a" if s["spend_weighted_risk"] is None else f"{s['spend_weighted_risk']:.1f}"
    print(f"suppliers {s['n_suppliers']}; screened {s['n_screened']}, incomplete {s['n_incomplete']}, "
          f"unscreened {s['n_unscreened']}; bands {s['band_counts']}; spend in high/very high "
          f"{s['spend_share_high_or_very_high']:.1%}; spend-weighted risk {sw}; critical high {s['n_critical_high']}")
    return 0


def cmd_countries(args) -> int:
    dims = args.wgi_dims.split(",") if args.wgi_dims else None
    cr = country_risk(dims=dims).sort_values("country_risk", ascending=False)
    if args.csv:
        cr.round(2).to_csv(args.csv, index=False)
        print(f"wrote {args.csv}")
    print(cr[["iso3", "economy", "year", "wgi_dims_used", "wgi_mean_score", "country_risk"]].round(1).to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("supplychain", help="supplier register and risk screening (WGI country risk)")
    s = p.add_subparsers(dest="supplychain_command", required=True)
    b = s.add_parser("screen", help="screen a supplier register")
    b.add_argument("input", help="supplier register CSV or Excel")
    b.add_argument("--sheet", default=None)
    b.add_argument("--weights", default=None, help="e.g. country=0.5,sector=0.2,audit=0.2,conduct=0.1")
    b.add_argument("--wgi-dims", default=None,
                   help="WGI dimensions for country risk, comma-separated: " + ",".join(WGI_DIMENSIONS))
    b.add_argument("--min-coverage", type=float, default=0.5, help="share of weight that must be known")
    b.add_argument("--company", default=None)
    b.add_argument("--csv", default=None, help="write supplier results")
    b.add_argument("--countries-csv", default=None, help="write country summary")
    b.add_argument("--json", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None)
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_screen)
    c = s.add_parser("countries", help="list bundled WGI country risk")
    c.add_argument("--wgi-dims", default=None)
    c.add_argument("--csv", default=None)
    c.set_defaults(func=cmd_countries)
    e = s.add_parser("example", help="write the fictional example supplier register")
    e.add_argument("dest", nargs="?", default="supplychain_example")
    e.set_defaults(func=cmd_example)


__all__ = ["SupplyChainDataError", "add_parser"]
