"""``sustainkit energy ...`` commands."""

from __future__ import annotations

import json
from importlib import resources
from pathlib import Path

from sustainkit.energy.appraisal import MeasureError, appraise, load_measures
from sustainkit.energy.baseline import MeterDataError, avoided_energy, fit_baseline, load_meter, savings_summary

EXAMPLE_PRICES = {"electricity": 0.22, "natural_gas": 0.055}  # FICTIONAL EUR/kWh for the example


def example_path(name: str) -> Path:
    return Path(str(resources.files("sustainkit.energy") / "data" / "example" / name))


def _prices(text: str | None) -> dict[str, float]:
    if not text:
        return dict(EXAMPLE_PRICES)
    out = {}
    for part in text.split(","):
        k, v = part.split("=")
        out[k.strip().lower().replace(" ", "_")] = float(v)
    return out


def cmd_baseline(args) -> int:
    df = load_meter(args.meter)
    model = fit_baseline(df, args.site, args.carrier, [v for v in args.variables.split("+") if v],
                         start=args.baseline_start, end=args.baseline_end)
    s = model.summary()
    print(json.dumps({k: (round(v, 6) if isinstance(v, float) else v) for k, v in s.items()}, indent=2))
    report = None
    if args.report_start:
        report = avoided_energy(model, df, args.report_start, args.report_end)
        ss = savings_summary(model, report)
        print(f"avoided {ss['avoided_kwh']:,.0f} kWh ({ss['avoided_pct']:.1f} % of adjusted baseline) over "
              f"{ss['months']} months; ASHRAE G14 baseline criteria {'met' if ss['g14']['passes'] else 'NOT met'} "
              f"(CV(RMSE) {100 * model.cv_rmse:.1f} % vs {100 * ss['g14']['cv_rmse_limit']:.0f} %)")
        if args.csv:
            Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
            report.to_csv(args.csv, index=False)
            print(f"wrote {args.csv}")
    if args.chart:
        from sustainkit.energy.plot import plot_baseline

        plot_baseline(model, report, args.chart)
        print(f"wrote {args.chart}")
    return 0


def cmd_appraise(args) -> int:
    m = load_measures(args.measures)
    res = appraise(m, _prices(args.prices), args.discount_rate, currency=args.currency)
    if args.markdown:
        Path(args.markdown).parent.mkdir(parents=True, exist_ok=True)
        Path(args.markdown).write_text(res.to_markdown(), encoding="utf-8")
        print(f"wrote {args.markdown}")
    if args.csv:
        Path(args.csv).parent.mkdir(parents=True, exist_ok=True)
        res.table.to_csv(args.csv, index=False, float_format="%.4f")
        print(f"wrote {args.csv}")
    if args.chart:
        from sustainkit.energy.plot import plot_macc

        plot_macc(res, args.chart)
        print(f"wrote {args.chart}")
    if not (args.markdown or args.csv):
        print(res.to_markdown())
    return 0


def cmd_example(args) -> int:
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    df = load_meter(example_path("meter_monthly.csv"))
    model = fit_baseline(df, "Plant North", "natural_gas", ["hdd"], start="2023-01", end="2024-12")
    report = avoided_energy(model, df, "2025-01", "2025-12")
    from sustainkit.energy.plot import plot_baseline, plot_macc

    plot_baseline(model, report, out / "energy_example_baseline.png",
                  title="FICTIONAL Example Manufacturing Co. - Plant North gas: baseline 2023-24 vs 2025")
    ss = savings_summary(model, report)
    base = {("Plant North", "natural_gas"): float(df[(df.carrier == "natural_gas") & (df.period.astype(str) < "2025")].kwh.sum() / 2),
            ("Plant North", "electricity"): float(df[(df.carrier == "electricity") & (df.period.astype(str) < "2025")].kwh.sum() / 2)}
    res = appraise(load_measures(example_path("measures.csv")), EXAMPLE_PRICES, 0.08, baseline_kwh=base)
    plot_macc(res, out / "energy_example_macc.png", title="FICTIONAL Example Manufacturing Co. - Plant North MACC (8 % real)")
    res.table.to_csv(out / "energy_example_measures.csv", index=False, float_format="%.4f")
    md = [res.to_markdown("FICTIONAL example: Plant North saving measures"), "",
          "## Gas baseline (FICTIONAL meter data)", "",
          f"kWh = {model.coef['intercept']:,.0f} + {model.coef['hdd']:,.1f} x HDD per month "
          f"(2023-01..2024-12, n = {model.n}, R2 {model.r2:.3f}, CV(RMSE) {100 * model.cv_rmse:.1f} %, "
          f"net determination bias {100 * model.net_determination_bias:.4f} %).", "",
          f"2025 adjusted baseline {ss['adjusted_baseline_kwh']:,.0f} kWh, actual {ss['actual_kwh']:,.0f} kWh, "
          f"avoided {ss['avoided_kwh']:,.0f} kWh ({ss['avoided_pct']:.1f} %). ASHRAE Guideline 14 baseline criteria "
          f"{'met' if ss['g14']['passes'] else 'not met'}."]
    (out / "energy_example_summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


def add_parser(sub) -> None:
    p = sub.add_parser("energy", help="energy baseline (degree days), saving-measure appraisal, MACC")
    s = p.add_subparsers(dest="energy_cmd", required=True)
    b = s.add_parser("baseline", help="fit a degree-day / production baseline and compute avoided energy")
    b.add_argument("meter", help="monthly meter CSV/Excel: site, carrier, period (YYYY-MM), kwh, + drivers")
    b.add_argument("--site", required=True)
    b.add_argument("--carrier", required=True)
    b.add_argument("--variables", default="hdd", help="independent variables joined by '+', e.g. hdd+production_units")
    b.add_argument("--baseline-start"); b.add_argument("--baseline-end")
    b.add_argument("--report-start"); b.add_argument("--report-end")
    b.add_argument("--csv"); b.add_argument("--chart")
    b.set_defaults(func=cmd_baseline)
    a = s.add_parser("appraise", help="payback, NPV, IRR and abatement cost per measure (+ MACC chart)")
    a.add_argument("measures", help="measure register CSV/Excel with saving_<carrier>_kwh columns")
    a.add_argument("--prices", help="carrier=price per kWh, comma separated, e.g. electricity=0.22,natural_gas=0.055")
    a.add_argument("--discount-rate", type=float, default=0.08)
    a.add_argument("--currency", default="EUR")
    a.add_argument("--markdown"); a.add_argument("--csv"); a.add_argument("--chart")
    a.set_defaults(func=cmd_appraise)
    e = s.add_parser("example", help="run the FICTIONAL Plant North example")
    e.add_argument("--out", default="energy_example")
    e.set_defaults(func=cmd_example)


__all__ = ["MeasureError", "MeterDataError", "add_parser", "example_path"]
