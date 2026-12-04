"""``sustainkit risk ...`` commands."""

from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.risk.register import RiskConfig, RiskRegisterError, assess, load_register


def example_register_path() -> Path:
    return Path(str(resources.files("sustainkit.risk") / "data" / "example" / "risks.csv"))


def cmd_assess(args) -> int:
    cfg = RiskConfig(appetite=args.appetite)
    ra = assess(load_register(args.input, args.sheet), cfg, as_of=args.as_of)
    for w in ra.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: ra.table.to_csv(p, index=False, date_format="%Y-%m-%d")),
            (args.pestle, lambda p: ra.pestle_table().to_csv(p, index=False)),
            (args.iros, lambda p: ra.to_iros(view=args.iro_view).to_csv(p, index=False)),
            (args.markdown, lambda p: Path(p).write_text(ra.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.heatmap or args.pestle_chart:
        from sustainkit.risk.plot import plot_heatmap, plot_pestle

        if args.heatmap:
            plot_heatmap(ra, args.heatmap, title=args.title)
            print(f"wrote {args.heatmap}")
        if args.pestle_chart:
            plot_pestle(ra, args.pestle_chart)
            print(f"wrote {args.pestle_chart}")
    print(ra.top(10)[["risk_id", "title", "inherent_score", "current_score", "current_rating", "review_status"]]
          .to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(example_register_path().read_bytes())
    print(f"wrote {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("risk", help="sustainability risk register, heatmap, PESTLE trend table")
    s = p.add_subparsers(dest="risk_command", required=True)
    a = s.add_parser("assess", help="score a risk register (likelihood x impact), appetite, reviews, PESTLE table")
    a.add_argument("input", help="register CSV or Excel")
    a.add_argument("--sheet", default=None)
    a.add_argument("--appetite", type=float, default=9.0, help="current score above this is above appetite (default 9)")
    a.add_argument("--as-of", default=None, help="date for the review status (default today)")
    a.add_argument("--csv", default=None, help="write the scored register")
    a.add_argument("--pestle", default=None, help="write the PESTLE trend table (CSV)")
    a.add_argument("--iros", default=None, help="write risks with a topic_id as IRO rows for `sustainkit materiality iros`")
    a.add_argument("--iro-view", default="current", choices=["current", "inherent"],
                   help="ratings used for --iros: current (residual where given) or inherent")
    a.add_argument("--markdown", default=None)
    a.add_argument("--heatmap", default=None, help="write inherent vs current heatmaps (PNG)")
    a.add_argument("--pestle-chart", default=None, help="write the PESTLE bar chart (PNG)")
    a.add_argument("--title", default=None)
    a.set_defaults(func=cmd_assess)
    e = s.add_parser("example", help="write the fictional example risk register")
    e.add_argument("dest", nargs="?", default="risks.csv")
    e.set_defaults(func=cmd_example)


__all__ = ["RiskRegisterError", "add_parser"]
