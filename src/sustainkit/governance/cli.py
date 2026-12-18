"""``sustainkit governance ...`` commands."""
from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.governance.maturity import GovernanceDataError, load_assessment, load_criteria, score

EXAMPLE_FILES = ("assessment.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.governance") / "data" / "example"))


def cmd_score(args) -> int:
    crit = load_criteria(args.criteria)
    res = score(load_assessment(args.input, args.sheet), crit, target=args.target, gap_threshold=args.gap_below)
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.dimensions.to_csv(p, index=False)),
            (args.criteria_csv, lambda p: res.criteria.to_csv(p, index=False)),
            (args.gaps_csv, lambda p: res.gaps.to_csv(p, index=False)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.governance.plot import plot_radar

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_radar(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    print(res.dimensions[["dimension", "n_assessed", "n_applicable", "mean_level", "score", "band"]]
          .round(2).to_string(index=False))
    o = res.overall
    print(f"overall: {o['score']} ({o['band']}); completeness {o['completeness']:.1%}")
    return 0


def cmd_criteria(args) -> int:
    c = load_criteria(args.criteria)
    print(c.to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("governance", help="ESG governance maturity scoring (0-4 scale, radar chart)")
    s = p.add_subparsers(dest="governance_command", required=True)
    b = s.add_parser("score", help="score a governance self-assessment")
    b.add_argument("input", help="assessment CSV or Excel (criterion_id, level, evidence, owner, note)")
    b.add_argument("--sheet", default=None)
    b.add_argument("--criteria", default=None, help="custom criteria catalogue (default: bundled)")
    b.add_argument("--target", type=float, default=3.0, help="target level for gap-to-target (default 3)")
    b.add_argument("--gap-below", type=float, default=2.0, help="list assessed criteria below this level as gaps")
    b.add_argument("--csv", default=None, help="write dimension scores")
    b.add_argument("--criteria-csv", default=None, help="write criterion-level results")
    b.add_argument("--gaps-csv", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None, help="write the radar chart (PNG)")
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_score)
    c = s.add_parser("criteria", help="list the criteria catalogue")
    c.add_argument("--criteria", default=None)
    c.set_defaults(func=cmd_criteria)
    e = s.add_parser("example", help="write the fictional example assessment")
    e.add_argument("dest", nargs="?", default="governance_example")
    e.set_defaults(func=cmd_example)


__all__ = ["GovernanceDataError", "add_parser"]
