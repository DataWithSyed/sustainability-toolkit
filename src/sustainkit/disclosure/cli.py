"""``sustainkit disclosure ...`` commands."""

from __future__ import annotations

import shutil
import sys
from importlib import resources
from pathlib import Path

from sustainkit.disclosure.index import (
    DisclosureError,
    assess,
    load_index,
    load_status,
    material_standards_from_scores,
    parse_standards,
)


def example_dir() -> Path:
    return Path(str(resources.files("sustainkit.disclosure") / "data" / "example"))


def _material(args) -> list[str]:
    if args.material is not None:
        return parse_standards(args.material)
    if args.materiality:
        import sustainkit.materiality as mat

        return material_standards_from_scores(mat.score(mat.load(args.materiality)))
    raise DisclosureError("say which topical standards are material: --material E1,S1 or --materiality <assessment>")


def cmd_index(args) -> int:
    idx = load_index(args.index)
    res = assess(load_status(args.input, args.sheet), _material(args), idx, entity=args.entity or "",
                 climate_explanation=args.climate_explanation or "")
    for w in res.warnings:
        print(f"warning: {w}", file=sys.stderr)
    cols = ["dr_id", "standard", "code", "title", "applicability", "required", "basis", "status", "location",
            "owner", "note", "in_register"] + (["kpis"] if "kpis" in res.table else [])
    outs = [(args.csv, lambda p: res.table[cols].to_csv(p, index=False)),
            (args.markdown, lambda p: Path(p).write_text(res.to_markdown(), encoding="utf-8")),
            (args.gaps, lambda p: res.gaps()[cols].to_csv(p, index=False)),
            (args.summary, lambda p: res.summary().to_csv(p, index=False))]
    for path, write in outs:
        if path:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            write(path)
            print(f"wrote {path}")
    if args.chart:
        from sustainkit.disclosure.plot import plot_completeness

        plot_completeness(res, args.chart)
        print(f"wrote {args.chart}")
    print(res.summary().to_string(index=False))
    c = res.completeness()
    print(f"\nmaterial: {', '.join(res.material) or 'none'} | required {c['required']} | reported {c['reported']} "
          f"({c['complete_pct']}%) | partial {c['partial']} | phase-in {c['phase_in']} | open {c['open']}")
    return 0


def cmd_drs(args) -> int:
    idx = load_index(args.index)
    if args.standard:
        want = {"ESRS2" if s in ("2", "ESRS2") else s for s in parse_standards(args.standard)}
        idx = idx[idx["topic"].isin(want)]
    if args.csv:
        idx.to_csv(args.csv, index=False)
        print(f"wrote {args.csv}")
    print(idx[["dr_id", "applicability", "title"]].to_string(index=False, max_colwidth=90))
    return 0


def cmd_example(args) -> int:
    out = Path(args.dest)
    out.mkdir(parents=True, exist_ok=True)
    for name in ["status.csv", "README.md"]:
        shutil.copy(example_dir() / name, out / name)
    print(f"copied the fictional example to {out}")
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("disclosure", help="ESRS disclosure-requirement index and completeness tracking")
    s = p.add_subparsers(dest="disclosure_cmd", required=True)
    i = s.add_parser("index", help="check a DR status register against the ESRS index")
    i.add_argument("input", help="status register (.csv/.xlsx): dr_id, status[, location, owner, note]")
    i.add_argument("--sheet", default=None)
    i.add_argument("--material", default=None, help="material topical standards, e.g. E1,S1,S2,E5 (empty string = none)")
    i.add_argument("--materiality", default=None, help="sustainkit.materiality assessment to derive the material standards")
    i.add_argument("--index", default=None, help="custom DR index CSV (default: bundled ESRS Set 1)")
    i.add_argument("--entity", default=None)
    i.add_argument("--climate-explanation", default=None, help="where the E1 non-materiality explanation is (if E1 not material)")
    for flag in ["--csv", "--markdown", "--gaps", "--summary", "--chart"]:
        i.add_argument(flag, default=None)
    i.set_defaults(func=cmd_index)
    d = s.add_parser("drs", help="list the DR index")
    d.add_argument("--standard", default=None, help="filter, e.g. E1,S1 or 2 for ESRS 2")
    d.add_argument("--index", default=None)
    d.add_argument("--csv", default=None)
    d.set_defaults(func=cmd_drs)
    e = s.add_parser("example", help="copy the fictional example status register")
    e.add_argument("dest")
    e.set_defaults(func=cmd_example)


__all__ = ["DisclosureError", "add_parser"]
