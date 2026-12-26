"""``sustainkit impact ...`` commands."""
from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.impact.screening import CATEGORIES, ImpactDataError, load_register, screen

EXAMPLE_FILES = ("aspects_register.csv", "README.md")


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.impact") / "data" / "example"))


def cmd_screen(args) -> int:
    res = screen(load_register(args.input, args.sheet), significant_threshold=args.threshold,
                 legal_override=not args.no_legal_override, label=args.label)
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.csv, lambda p: res.aspects.to_csv(p, index=False)),
            (args.priorities_csv, lambda p: res.priorities.to_csv(p, index=False)),
            (args.inventory_csv, lambda p: res.inventory.to_csv(p, index=False)),
            (args.json, lambda p: res.to_json(p)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.impact.plot import plot_aspects

        Path(args.chart).parent.mkdir(parents=True, exist_ok=True)
        plot_aspects(res, args.chart, title=args.title)
        print(f"wrote {args.chart}")
    print(res.aspects[["aspect_id", "flow_type", "category", "aspect", "score", "band", "significant",
                       "significant_reason"]].round(1).to_string(index=False))
    s = res.summary
    print(f"aspects {s['n_aspects']} ({s['n_inputs']} inputs, {s['n_outputs']} outputs); scored {s['n_scored']}; "
          f"incomplete {s['n_incomplete']}; significant {s['n_significant']} "
          f"(threshold {s['significant_threshold']:g}, legal override {s['n_legal_override']})")
    return 0


def cmd_categories(args) -> int:
    for k, v in CATEGORIES.items():
        print(f"{k:16s} {v}")
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    for name in EXAMPLE_FILES:
        (dest / name).write_bytes((example_dir() / name).read_bytes())
    print(f"wrote {', '.join(EXAMPLE_FILES)} to {dest} (fictional example data)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("impact", help="environmental impact screening: inputs/outputs register and significance")
    s = p.add_subparsers(dest="impact_command", required=True)
    b = s.add_parser("screen", help="screen an aspects and impacts register")
    b.add_argument("input", help="register CSV or Excel")
    b.add_argument("--sheet", default=None)
    b.add_argument("--threshold", type=float, default=18.0, help="score at or above which an aspect is significant")
    b.add_argument("--no-legal-override", action="store_true",
                   help="do not treat legal aspects that are not compliant as significant")
    b.add_argument("--label", default=None, help="label written into the Markdown / JSON output")
    b.add_argument("--csv", default=None, help="write aspect-level results")
    b.add_argument("--priorities-csv", default=None, help="write ranked significant aspects")
    b.add_argument("--inventory-csv", default=None, help="write the inputs/outputs inventory")
    b.add_argument("--json", default=None)
    b.add_argument("--markdown", default=None)
    b.add_argument("--chart", default=None, help="write the aspect chart (PNG)")
    b.add_argument("--title", default=None)
    b.set_defaults(func=cmd_screen)
    c = s.add_parser("categories", help="list the aspect categories")
    c.set_defaults(func=cmd_categories)
    e = s.add_parser("example", help="write the fictional example register")
    e.add_argument("dest", nargs="?", default="impact_example")
    e.set_defaults(func=cmd_example)


__all__ = ["ImpactDataError", "add_parser"]
