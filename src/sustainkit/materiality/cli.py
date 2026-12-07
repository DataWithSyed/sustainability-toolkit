"""Command-line interface: ``materiality build|validate|classic|example|template|iros|iro-example|sensitivity``."""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from sustainkit.materiality import __version__
from sustainkit.materiality.io import example_path, load, load_classic_matrix
from sustainkit.materiality.report import to_markdown, write_outputs
from sustainkit.materiality.schema import ValidationError
from sustainkit.materiality.scoring import ScoringConfig, score, score_classic


def _add_scoring_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--impact-threshold", type=float, default=3.0)
    p.add_argument("--financial-threshold", type=float, default=3.0)
    p.add_argument("--survey-blend", type=float, default=None, help="share of survey in both scores (0-1)")
    p.add_argument("--survey-blend-impact", type=float, default=0.3)
    p.add_argument("--survey-blend-financial", type=float, default=0.3)
    p.add_argument("--aggregation", choices=["mean", "median"], default="mean")
    p.add_argument("--rating-scale", type=int, default=5, help="max of survey rating scale (e.g. 5 or 10)")
    p.add_argument(
        "--weight", action="append", default=[], metavar="GROUP=W",
        help="override a stakeholder group weight, repeatable",
    )


def _add_output_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--out", "-o", type=Path, help="static matrix image (.png, .svg, .pdf)")
    p.add_argument("--html", type=Path, help="interactive Plotly HTML")
    p.add_argument("--csv", type=Path, help="scored topic table as CSV")
    p.add_argument("--markdown", type=Path, help="Markdown summary")
    p.add_argument("--title", default=None)


def _config(args) -> ScoringConfig:
    weights = {}
    for item in args.weight:
        if "=" not in item:
            raise SystemExit(f"--weight expects GROUP=W, got {item!r}")
        g, w = item.split("=", 1)
        weights[g.strip()] = float(w)
    bi = args.survey_blend if args.survey_blend is not None else args.survey_blend_impact
    bf = args.survey_blend if args.survey_blend is not None else args.survey_blend_financial
    return ScoringConfig(
        impact_threshold=args.impact_threshold,
        financial_threshold=args.financial_threshold,
        survey_blend_impact=bi,
        survey_blend_financial=bf,
        group_weights=weights,
        aggregation=args.aggregation,
    )


def _emit(scored, args, default_title: str) -> None:
    title = args.title or default_title
    if args.out:
        from sustainkit.materiality.plot import plot_matrix

        plot_matrix(scored, args.out, title=title)
        print(f"wrote {args.out}")
    if args.html:
        from sustainkit.materiality.plot import plot_interactive

        plot_interactive(scored, args.html, title=title)
        print(f"wrote {args.html}")
    write_outputs(scored, csv=args.csv, markdown=args.markdown, title=title)
    for p in (args.csv, args.markdown):
        if p:
            print(f"wrote {p}")
    if not any((args.out, args.html, args.csv, args.markdown)):
        sys.stdout.write(to_markdown(scored, title))


def cmd_build(args) -> int:
    data = load(args.input, rating_scale=args.rating_scale)
    for w in data.warnings:
        print(f"warning: {w}", file=sys.stderr)
    scored = score(data, _config(args))
    _emit(scored, args, "Double materiality matrix")
    return 0


def cmd_validate(args) -> int:
    data = load(args.input, rating_scale=args.rating_scale)
    n_s = 0 if data.survey is None else len(data.survey)
    print(f"OK: {len(data.topics)} topics, {n_s} survey answers")
    for w in data.warnings:
        print(f"warning: {w}")
    return 0


def cmd_classic(args) -> int:
    classic = load_classic_matrix(args.input, sheet=args.sheet, scale_max=args.scale_max)
    scored = score_classic(classic, threshold=args.threshold)
    _emit(scored, args, "Materiality matrix")
    return 0


def cmd_example(args) -> int:
    dest = Path(args.dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(example_path(), dest)
    print(f"wrote {dest} (fictional example data)")
    return 0


def cmd_template(args) -> int:
    import pandas as pd

    dest = Path(args.dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    topics = pd.DataFrame(
        columns=[
            "topic_id", "topic", "esrs", "subtopic", "impact_type", "scale", "scope",
            "irremediability", "impact_likelihood", "human_rights", "fin_magnitude",
            "fin_likelihood", "time_horizon", "value_chain", "description",
        ]
    )
    survey = pd.DataFrame(columns=["respondent_id", "stakeholder_group", "topic_id", "impact_rating", "financial_rating"])
    weights = pd.DataFrame(columns=["stakeholder_group", "weight"])
    with pd.ExcelWriter(dest) as xw:
        topics.to_excel(xw, sheet_name="topics", index=False)
        survey.to_excel(xw, sheet_name="survey", index=False)
        weights.to_excel(xw, sheet_name="weights", index=False)
    print(f"wrote empty template {dest}")
    return 0


def cmd_iros(args) -> int:
    from sustainkit.materiality import iro

    data = load(args.input, rating_scale=args.rating_scale)
    iros = iro.load_iros(args.iros)
    rep = iro.validate_iros(iros, data.topics["topic_id"])
    for w in rep.warnings:
        print(f"warning: {w}", file=sys.stderr)
    if not rep.ok:
        raise ValidationError(rep.errors)
    cfg = _config(args)
    sc = iro.score_iros(iros, cfg)
    assessed = iro.topics_from_iros(data, sc, args.rollup, args.fallback)
    base = score(data, cfg)
    scored = score(data, cfg, assessed=assessed)
    cmp = iro.compare(base, scored)
    if args.iro_csv:
        sc.to_csv(args.iro_csv, index=False)
        print(f"wrote {args.iro_csv}")
    if args.compare_csv:
        cmp.to_csv(args.compare_csv, index=False)
        print(f"wrote {args.compare_csv}")
    if args.chart:
        from sustainkit.materiality.plot import plot_iros

        plot_iros(sc, scored, args.chart, threshold=(cfg.impact_threshold, cfg.financial_threshold))
        print(f"wrote {args.chart}")
    md = iro.to_markdown(sc, cmp, args.rollup)
    if args.iro_markdown:
        Path(args.iro_markdown).write_text(md, encoding="utf-8")
        print(f"wrote {args.iro_markdown}")
    _emit(scored, args, "Double materiality matrix (IRO roll-up)")
    if not any((args.out, args.html, args.csv, args.markdown, args.iro_markdown)):
        sys.stdout.write("\n" + md)
    return 0


def cmd_iro_example(args) -> int:
    from sustainkit.materiality.io import example_path as _ep

    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    src = Path(_ep()).parent / "csv"
    for name in ("topics.csv", "survey.csv", "weights.csv", "iros.csv"):
        shutil.copyfile(src / name, dest / name)
    print(f"wrote {dest}/topics.csv, survey.csv, weights.csv, iros.csv (fictional example data)")
    return 0


def cmd_sensitivity(args) -> int:
    from sustainkit.materiality import sensitivity as sens

    data = load(args.input, rating_scale=args.rating_scale)
    for w in data.warnings:
        print(f"warning: {w}", file=sys.stderr)
    base = _config(args)
    cfg = sens.SensitivityConfig(
        n_draws=args.draws, seed=args.seed, rating_delta=args.rating_delta,
        perturb_survey=not args.no_survey_shock,
        threshold_lo=args.threshold_range[0], threshold_hi=args.threshold_range[1],
        blend_lo=args.blend_range[0], blend_hi=args.blend_range[1],
        perturb_thresholds=not args.fixed_thresholds, perturb_blends=not args.fixed_blends)
    res = sens.run(data, base, cfg)
    title = args.title or "Materiality sensitivity"
    table = res["topics"]
    if args.drivers:
        table = table.merge(sens.drivers(data, base, cfg), on="topic_id", how="left")
    if args.csv:
        table.to_csv(args.csv, index=False, float_format="%.4f")
        print(f"wrote {args.csv}")
    md = sens.to_markdown(res, title)
    if args.markdown:
        Path(args.markdown).write_text(md, encoding="utf-8")
        print(f"wrote {args.markdown}")
    if args.out:
        sens.plot_probability(res, args.out)
        print(f"wrote {args.out}")
    if not any((args.csv, args.markdown, args.out)):
        sys.stdout.write(md)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="materiality", description="Double materiality matrices from Excel/CSV (sustainkit.materiality).")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="score an assessment and draw the matrix")
    b.add_argument("input", type=Path, help=".xlsx workbook, folder of CSVs, or topics.csv")
    _add_scoring_args(b)
    _add_output_args(b)
    b.set_defaults(func=cmd_build)

    v = sub.add_parser("validate", help="check an input file against the schema")
    v.add_argument("input", type=Path)
    v.add_argument("--rating-scale", type=int, default=5)
    v.set_defaults(func=cmd_validate)

    c = sub.add_parser("classic", help="plot a classic stakeholder-vs-business matrix sheet")
    c.add_argument("input", type=Path)
    c.add_argument("--sheet", default=None)
    c.add_argument("--scale-max", type=float, default=None)
    c.add_argument("--threshold", type=float, default=3.0)
    _add_output_args(c)
    c.set_defaults(func=cmd_classic)

    e = sub.add_parser("example", help="copy the fictional example workbook")
    e.add_argument("dest", nargs="?", default="example_assessment.xlsx")
    e.set_defaults(func=cmd_example)

    t = sub.add_parser("template", help="write an empty input workbook")
    t.add_argument("dest", nargs="?", default="materiality_template.xlsx")
    t.set_defaults(func=cmd_template)
    i = sub.add_parser("iros", help="score an IRO register and roll it up to topics")
    i.add_argument("input", type=Path, help="assessment (.xlsx, CSV folder or topics.csv)")
    i.add_argument("iros", type=Path, help="IRO register (.csv or .xlsx)")
    i.add_argument("--rollup", choices=["max", "mean"], default="max")
    i.add_argument("--fallback", choices=["topic", "none"], default="topic",
                   help="topics/axes without IROs: keep the topic-row assessment or leave missing")
    i.add_argument("--iro-csv", type=Path, help="scored IRO table")
    i.add_argument("--compare-csv", type=Path, help="topic-row vs IRO roll-up comparison")
    i.add_argument("--iro-markdown", type=Path, help="IRO summary (changed, incomplete, material IROs)")
    i.add_argument("--chart", type=Path, help="IRO strip chart (.png)")
    _add_scoring_args(i)
    _add_output_args(i)
    i.set_defaults(func=cmd_iros)

    sp = sub.add_parser("sensitivity", help="Monte-Carlo P(material) under rating, threshold and blend shocks")
    sp.add_argument("input", type=Path, help=".xlsx workbook, folder of CSVs, or topics.csv")
    _add_scoring_args(sp)
    sp.add_argument("--draws", type=int, default=1000)
    sp.add_argument("--seed", type=int, default=0)
    sp.add_argument("--rating-delta", type=int, default=1, help="integer shock half-width on 1-5 ratings (0 = off)")
    sp.add_argument("--no-survey-shock", action="store_true", help="do not shock survey ratings")
    sp.add_argument("--threshold-range", type=float, nargs=2, default=(2.5, 3.5), metavar=("LO", "HI"))
    sp.add_argument("--blend-range", type=float, nargs=2, default=(0.1, 0.5), metavar=("LO", "HI"))
    sp.add_argument("--fixed-thresholds", action="store_true")
    sp.add_argument("--fixed-blends", action="store_true")
    sp.add_argument("--drivers", action="store_true", help="add one-channel-at-a-time P(material) columns")
    sp.add_argument("--out", "-o", type=Path, help="P(material) bar chart (.png)")
    sp.add_argument("--csv", type=Path)
    sp.add_argument("--markdown", type=Path)
    sp.add_argument("--title", default=None)
    sp.set_defaults(func=cmd_sensitivity)

    ie = sub.add_parser("iro-example", help="copy the fictional CSV assessment incl. iros.csv")
    ie.add_argument("dest", nargs="?", default="iro_example")
    ie.set_defaults(func=cmd_iro_example)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ValidationError as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
