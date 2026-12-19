"""``sustainkit social ...`` commands."""
from __future__ import annotations

import json
import sys
from importlib import resources
from pathlib import Path

from sustainkit.social.hrdd import HRDDDataError, load_assessment, load_criteria, score

EXAMPLE_FILES = ("hrdd_assessment.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.social") / "data" / "example"))


def cmd_hrdd(args) -> int:
    res = score(load_assessment(args.input, args.sheet), load_criteria(args.criteria),
                min_coverage=args.min_coverage, company=args.company or "")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.pillars.to_csv(p, index=False)),
            (args.criteria_csv, lambda p: res.criteria.to_csv(p, index=False)),
            (args.json, lambda p: Path(p).write_text(json.dumps(res.to_dict(), indent=2), encoding="utf-8")),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.social.plot import plot_pillars

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_pillars(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    print(res.pillars[["pillar", "n_answered", "n_applicable", "coverage", "score", "status", "red_flags"]]
          .round(2).to_string(index=False))
    o = res.overall
    sc = "incomplete" if o["score"] is None else o["score"]
    print(f"overall: {sc} ({o['band']}); coverage {o['coverage']:.1%}; red flags {o['n_red_flags']}; "
          f"critical gaps {o['n_critical_gaps']}")
    return 0


def cmd_criteria(args) -> int:
    print(load_criteria(args.criteria)[["criterion_id", "pillar", "critical", "criterion"]].to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("social", help="human-rights due-diligence checklist scoring")
    s = p.add_subparsers(dest="social_command", required=True)
    b = s.add_parser("hrdd", help="score an HRDD checklist self-assessment")
    b.add_argument("input", help="assessment CSV or Excel (criterion_id, answer, evidence, owner, note)")
    b.add_argument("--sheet", default=None)
    b.add_argument("--criteria", default=None, help="custom checklist (default: bundled)")
    b.add_argument("--min-coverage", type=float, default=0.5, help="pillar coverage below this is incomplete")
    b.add_argument("--company", default=None)
    b.add_argument("--csv", default=None, help="write pillar scores")
    b.add_argument("--criteria-csv", default=None, help="write criterion-level results")
    b.add_argument("--json", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None, help="write the pillar chart (PNG)")
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_hrdd)
    c = s.add_parser("criteria", help="list the HRDD checklist")
    c.add_argument("--criteria", default=None)
    c.set_defaults(func=cmd_criteria)
    e = s.add_parser("example", help="write the fictional example assessment")
    e.add_argument("dest", nargs="?", default="social_example")
    e.set_defaults(func=cmd_example)


__all__ = ["HRDDDataError", "add_parser"]
