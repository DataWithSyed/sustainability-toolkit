import math

import pandas as pd
import pytest

from sustainkit.cli import main as cli_main
from sustainkit.kpis import TargetError, assess_targets, build_report, load_log, load_targets, plot_targets
from sustainkit.kpis.cli import example_log_path, example_targets_path
from sustainkit.kpis.targets import pathway_value, sbti_required_rate


@pytest.fixture(scope="module")
def rep():
    return build_report(load_log(example_log_path()))


@pytest.fixture(scope="module")
def example(rep):
    return assess_targets(rep, load_targets(example_targets_path()))


def _t(**kw):
    base = {"target_id": "X", "kpi_id": "energy_total_mwh", "base_year": 2022, "target_year": 2030,
            "target_value": None, "change_pct": -20}
    base.update(kw)
    return pd.DataFrame([base])


def test_pathway_shapes():
    assert pathway_value(100, 60, 2020, 2030, 2025) == pytest.approx(80)
    assert pathway_value(100, 25, 2020, 2030, 2025, "compound") == pytest.approx(50)
    assert pathway_value(100, 60, 2020, 2030, 2035) == pytest.approx(60)  # clamped after target year
    with pytest.raises(ValueError):
        pathway_value(0, 10, 2020, 2030, 2025, "compound")


def test_sbti_rule():
    assert sbti_required_rate(2019) == pytest.approx(0.042)
    assert sbti_required_rate(2020) == pytest.approx(0.042)
    assert sbti_required_rate(2022) == pytest.approx(0.42 / 8)
    assert math.isnan(sbti_required_rate(2030))


def test_example_numbers(example):
    t = example.targets.set_index("target_id")
    base = 455.2 + 598.4
    assert t.loc["T01", "base_value"] == pytest.approx(base)
    assert t.loc["T01", "target_value"] == pytest.approx(base * 0.58)
    assert t.loc["T01", "pathway_latest"] == pytest.approx(base * (1 - 0.42 * 3 / 8))
    assert t.loc["T01", "latest"] == pytest.approx(392.36 + 486.75)
    assert t.loc["T01", "status"] == "on track"
    assert "pass" in t.loc["T01", "screen"]
    # share KPI: linear in pp, target value given
    assert t.loc["T04", "pathway_latest"] == pytest.approx(18 + (60 - 18) * 3 / 8)
    assert t.loc["T04", "required_text"] == "+5.10 pp/yr"
    assert t.loc["T07", "status"] == "off track"
    assert t.loc["T08", "status"] == "off track"            # direction override on a neutral KPI
    assert t.loc["T06", "status"] == "incomplete"           # base year 2023 is a gap in the log
    assert any("T06" in m for m in example.incomplete)
    # TRIR on track now, but the OLS trend misses the target
    assert t.loc["T09", "status"] == "on track" and t.loc["T09", "projection_status"] == "misses target"
    assert t.loc["T03", "progress"] == pytest.approx((4380 - 4850) / (4850 * 0.8 - 4850))
    assert any(m.startswith("ESRS E1 para 34(d): a 2030 target") for m in example.checks)


def test_validation_lists_all_problems(rep):
    bad = pd.DataFrame([
        {"target_id": "A", "kpi_id": "nope", "base_year": 2022, "target_year": 2030, "change_pct": -10},
        {"target_id": "B", "kpi_id": "energy_total_mwh", "base_year": 2030, "target_year": 2025, "change_pct": -10,
         "target_value": 5},
        {"target_id": "B", "kpi_id": "women_management_share_pct", "base_year": 2022, "target_year": 2028,
         "target_value": 40, "pathway": "s-curve"},
        {"target_id": "C", "kpi_id": "ghg_scope1_t+energy_total_mwh", "base_year": 2022, "target_year": 2030,
         "change_pct": -10, "framework": "sbti_aca_s12"},
    ])
    with pytest.raises(TargetError) as e:
        assess_targets(rep, bad)
    msg = str(e.value)
    for frag in ("unknown kpi_id", "must be after", "exactly one", "duplicate target_id", "neutral direction",
                 "pathway 's-curve'", "different units", "Scope 1 and/or Scope 2"):
        assert frag in msg


def test_sbti_fail_and_esrs_missing_2030(rep):
    t = _t(kpi_id="ghg_scope1_t+ghg_scope2_lb_t", target_year=2028, change_pct=-25, framework="sbti_aca_s12")
    out = assess_targets(rep, t)
    assert "FAIL" in out.targets["screen"].iloc[0]
    assert any("no GHG target" in c for c in out.checks)


def test_register_base_value_and_mismatch_warning(rep):
    out = assess_targets(rep, _t(base_value=5000))
    r = out.targets.iloc[0]
    assert r["base_value"] == 5000 and r["target_value"] == pytest.approx(4000)
    assert any("differs from the log" in w for w in out.warnings)
    # base value from the register fills a gap year
    out = assess_targets(rep, _t(kpi_id="water_consumption_m3", base_year=2023, base_value=6000, target_year=2027))
    assert out.targets.iloc[0]["status"] in ("on track", "off track")


def test_target_met_and_not_an_improvement(rep):
    out = assess_targets(rep, _t(target_year=2026, change_pct=-5))
    assert out.targets.iloc[0]["status"] == "target met"
    out = assess_targets(rep, _t(change_pct=10))
    assert any("not an improvement" in w for w in out.warnings)


def test_compound_rate_required(rep):
    out = assess_targets(rep, _t(pathway="compound"))
    r = out.targets.iloc[0]
    assert r["required_rate"] == pytest.approx((4850 * 0.8 / 4380) ** (1 / 5) - 1)


def test_cli_and_plot(tmp_path, example):
    assert cli_main(["kpis", "targets-example", str(tmp_path / "ex")]) == 0
    md = tmp_path / "t.md"
    png = tmp_path / "t.png"
    assert cli_main(["kpis", "targets", str(tmp_path / "ex" / "kpi_log.csv"), str(tmp_path / "ex" / "targets.csv"),
                     "--markdown", str(md), "--chart", str(png), "--trajectory", str(tmp_path / "tr.csv")]) == 0
    assert "SBTi ACA pass" in md.read_text() and png.stat().st_size > 10_000
    assert len(pd.read_csv(tmp_path / "tr.csv")) > 40
    bad = tmp_path / "bad.csv"
    bad.write_text("target_id,kpi_id,base_year,target_year\nA,nope,2022,2030\n")
    assert cli_main(["kpis", "targets", str(tmp_path / "ex" / "kpi_log.csv"), str(bad)]) == 2
