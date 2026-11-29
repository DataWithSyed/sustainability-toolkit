"""``sustainkit checklists ...`` commands."""

from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from sustainkit.checklists.engine import (ChecklistError, ScoreConfig, load_checklist, load_responses,
                                          score_checklist, validate)

TEMPLATES = {"circular_economy": "Circular economy starter checklist (ESRS E5, ESPR Art. 5, waste hierarchy)"}


def template_path(name: str = "circular_economy") -> Path:
    if name not in TEMPLATES:
        raise ChecklistError(f"unknown template {name!r}; available: {sorted(TEMPLATES)}")
    return Path(str(resources.files("sustainkit.checklists") / "data" / "templates" / f"{name}.csv"))


def example_responses_path(name: str = "circular_economy") -> Path:
    return Path(str(resources.files("sustainkit.checklists") / "data" / "example" / f"{name}_responses.csv"))


def _checklist_arg(value: str) -> Path:
    return template_path(value) if value in TEMPLATES and not Path(value).exists() else Path(value)


def cmd_score(args) -> int:
    cl = load_checklist(_checklist_arg(args.checklist), args.sheet)
    rs = load_responses(args.responses) if args.responses else None
    res = score_checklist(cl, rs, ScoreConfig(partial_points=args.partial_points, due_soon_days=args.due_soon_days),
                          as_of=args.as_of, title=args.title or "Checklist")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    outs = [(args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8")),
            (args.csv, lambda p: res.items.drop(columns=["points", "points_evidenced"]).to_csv(p, index=False)),
            (args.gaps, lambda p: res.gaps().to_csv(p, index=False)),
            (args.sections, lambda p: res.by_section().to_csv(p, index=False, float_format="%.4f"))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.checklists.plot import plot_sections

        plot_sections(res, args.chart)
        print(f"wrote {args.chart}")
    s = res.summary()
    print(f"score {100 * s['score']:.1f} % (evidence-backed {100 * s['score_evidenced']:.1f} %, "
          f"answered-only {100 * s['score_answered']:.1f} %), completeness {100 * s['completeness']:.1f} %, "
          f"{len(res.gaps())} gaps ({s['critical_gaps']} critical, {s['overdue']} overdue)")
    return 0


def cmd_validate(args) -> int:
    cl = load_checklist(_checklist_arg(args.checklist), args.sheet)
    rs = load_responses(args.responses) if args.responses else None
    errors, warnings = validate(cl, rs)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        return 2
    print("ok")
    return 0


def cmd_templates(args) -> int:
    for k, v in TEMPLATES.items():
        print(f"{k}  {v}")
    return 0


def cmd_template(args) -> int:
    dest = Path(args.dest or f"{args.name}.csv")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(template_path(args.name).read_bytes())
    print(f"wrote {dest}")
    return 0


def cmd_example(args) -> int:
    d = Path(args.dest)
    d.mkdir(parents=True, exist_ok=True)
    (d / "circular_economy.csv").write_bytes(template_path().read_bytes())
    (d / "circular_economy_responses.csv").write_bytes(example_responses_path().read_bytes())
    print(f"wrote {d}/circular_economy.csv and {d}/circular_economy_responses.csv (responses are fictional)")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("checklists", help="checklist engine: status, evidence, completeness, scores, gap list")
    s = p.add_subparsers(dest="checklists_command", required=True)
    sc = s.add_parser("score", help="score a checklist and list gaps")
    sc.add_argument("checklist", help="checklist CSV/XLSX or a bundled template name")
    sc.add_argument("responses", nargs="?", default=None, help="responses CSV/XLSX (omit if the checklist has a status column)")
    sc.add_argument("--sheet", default=None)
    sc.add_argument("--as-of", default=None, help="date for overdue / due-soon actions (default today)")
    sc.add_argument("--partial-points", type=float, default=0.5)
    sc.add_argument("--due-soon-days", type=int, default=30)
    sc.add_argument("--title", default=None)
    sc.add_argument("--markdown", default=None)
    sc.add_argument("--csv", default=None, help="write the scored item table")
    sc.add_argument("--gaps", default=None, help="write the prioritised gap list")
    sc.add_argument("--sections", default=None, help="write section scores")
    sc.add_argument("--chart", default=None, help="write the section chart (PNG)")
    sc.set_defaults(func=cmd_score)
    v = s.add_parser("validate", help="check a checklist (and responses) and list every problem")
    v.add_argument("checklist")
    v.add_argument("responses", nargs="?", default=None)
    v.add_argument("--sheet", default=None)
    v.set_defaults(func=cmd_validate)
    s.add_parser("templates", help="list bundled templates").set_defaults(func=cmd_templates)
    t = s.add_parser("template", help="write a bundled template to edit")
    t.add_argument("name", choices=sorted(TEMPLATES))
    t.add_argument("dest", nargs="?", default=None)
    t.set_defaults(func=cmd_template)
    e = s.add_parser("example", help="write the starter template and fictional example responses")
    e.add_argument("dest", nargs="?", default="checklist_example")
    e.set_defaults(func=cmd_example)


__all__ = ["ChecklistError", "TEMPLATES", "add_parser", "example_responses_path", "template_path"]
