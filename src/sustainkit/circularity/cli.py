"""``sustainkit circularity ...`` commands."""
from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.circularity.assessment import CircularityDataError, load_assessment, load_criteria, score

EXAMPLE_FILES = ("assessment.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.circularity") / "data" / "example"))


def _stage_targets(text):
    if not text:
        return None
    out = {}
    for part in text.split(","):
        k, _, v = part.partition("=")
        try:
            out[k.strip()] = float(v)
        except ValueError:
            raise CircularityDataError(f"bad --stage-targets entry {part!r} (use STAGE=LEVEL,...)") from None
    return out


def cmd_score(args) -> int:
    crit = load_criteria(args.criteria)
    res = score(load_assessment(args.input, args.sheet), crit, target=args.target,
                stage_targets=_stage_targets(args.stage_targets), min_coverage=args.min_coverage)
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.stages.to_csv(p, index=False)),
            (args.criteria_csv, lambda p: res.criteria.to_csv(p, index=False)),
            (args.gaps_csv, lambda p: res.gaps.to_csv(p, index=False)),
            (args.json, lambda p: res.to_json(p)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.circularity.plot import plot_stages

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_stages(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    print(res.stages[["stage", "n_assessed", "n_applicable", "coverage", "mean_level", "mean_target", "score", "band"]]
          .round(2).to_string(index=False))
    o = res.overall
    print(f"overall: {o['score']} ({o['band']}); coverage {o['coverage']:.1%}; priority gaps {len(res.gaps)}")
    return 0


def cmd_criteria(args) -> int:
    print(load_criteria(args.criteria).to_string(index=False))
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("circularity", help="circular-economy self-assessment by life-cycle stage (0-4 scale)")
    s = p.add_subparsers(dest="circularity_command", required=True)
    b = s.add_parser("score", help="score a circularity self-assessment")
    b.add_argument("input", help="assessment CSV or Excel (criterion_id, level, target, evidence, owner, note)")
    b.add_argument("--sheet", default=None)
    b.add_argument("--criteria", default=None, help="custom criteria catalogue (default: bundled)")
    b.add_argument("--target", type=float, default=3.0, help="default target level (default 3)")
    b.add_argument("--stage-targets", default=None, help="per-stage targets, e.g. DES=4,EOL=2")
    b.add_argument("--min-coverage", type=float, default=0.5, help="stages below this coverage are incomplete")
    b.add_argument("--csv", default=None, help="write stage scores")
    b.add_argument("--criteria-csv", default=None, help="write criterion-level results")
    b.add_argument("--gaps-csv", default=None, help="write the ranked priority gaps")
    b.add_argument("--json", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None, help="write the stage chart (PNG)")
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_score)
    c = s.add_parser("criteria", help="list the criteria catalogue")
    c.add_argument("--criteria", default=None)
    c.set_defaults(func=cmd_criteria)
    e = s.add_parser("example", help="write the fictional example assessment")
    e.add_argument("dest", nargs="?", default="circularity_example")
    e.set_defaults(func=cmd_example)


__all__ = ["CircularityDataError", "add_parser"]
