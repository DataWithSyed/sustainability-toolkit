"""Tests for sustainkit.energy (baseline, avoided energy, appraisal, MACC, CLI)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sustainkit.cli import main as cli_main
from sustainkit.energy import (MeasureError, MeterDataError, appraise, avoided_energy, crf,
                               degree_days_from_temperatures, discounted_payback, example_path, fit_baseline, irr,
                               load_measures, load_meter, npv, validate_measures, validate_meter)


def _meter(n=24, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    per = pd.period_range("2023-01", periods=n, freq="M").astype(str)
    hdd = np.tile([380, 330, 290, 200, 110, 40, 15, 20, 60, 160, 270, 350], n // 12 + 1)[:n].astype(float)
    kwh = np.clip(20_000 + 400 * hdd + rng.normal(0, noise, n), 0, None)
    return pd.DataFrame({"site": "S", "carrier": "Natural gas", "period": per, "kwh": kwh, "hdd": hdd})


def test_fit_recovers_exact_linear_model_and_g14_stats():
    m = fit_baseline(validate_meter(_meter()), "S", "natural_gas", ["hdd"])
    assert m.coef["intercept"] == pytest.approx(20_000, rel=1e-9)
    assert m.coef["hdd"] == pytest.approx(400, rel=1e-9)
    assert m.r2 == pytest.approx(1.0) and m.cv_rmse == pytest.approx(0.0, abs=1e-9)
    g = m.g14_check(post_months=12)
    assert g["passes"] and g["cv_rmse_limit"] == 0.25
    assert m.g14_check(post_months=6)["cv_rmse_limit"] == 0.20
    assert m.g14_check(post_months=61)["cv_rmse_limit"] == 0.30


def test_cvrmse_uses_n_minus_p_and_fails_noisy_data():
    d = validate_meter(_meter(noise=40_000, seed=1))
    m = fit_baseline(d, "S", "natural_gas", ["hdd"])
    res = m.residuals["actual_kwh"] - m.residuals["model_kwh"]
    expected = np.sqrt((res**2).sum() / (m.n - 2)) / m.residuals["actual_kwh"].mean()
    assert m.cv_rmse == pytest.approx(expected)
    assert abs(m.net_determination_bias) < 1e-9  # OLS with intercept
    assert not m.g14_check(12)["passes"]


def test_avoided_energy_is_baseline_minus_actual():
    d = _meter(n=36)
    d.loc[24:, "kwh"] *= 0.9
    d = validate_meter(d)
    m = fit_baseline(d, "S", "natural_gas", ["hdd"], start="2023-01", end="2024-12")
    rep = avoided_energy(m, d, "2025-01", "2025-12")
    assert len(rep) == 12
    assert rep["avoided_kwh"].sum() == pytest.approx(0.1 * rep["adjusted_baseline_kwh"].sum())


def test_meter_validation_lists_every_problem():
    d = _meter(n=3).astype({"hdd": object})
    d.loc[0, "period"] = "Jan 2023"
    d.loc[1, "kwh"] = -5
    d.loc[2, "hdd"] = "lots"
    d = pd.concat([d, d.iloc[[1]]])
    with pytest.raises(MeterDataError) as e:
        validate_meter(d.reset_index(drop=True))
    msg = str(e.value)
    assert "not YYYY-MM" in msg and "negative" in msg and "not a number" in msg and "duplicate period" in msg
    with pytest.raises(MeterDataError):
        fit_baseline(validate_meter(_meter(n=2)), "S", "natural_gas", ["hdd"])


def test_degree_days_simple_mean_method():
    daily = pd.DataFrame({"date": ["2025-01-01", "2025-01-02", "2025-07-01"], "t_mean": [5.5, 16.0, 25.0]})
    dd = degree_days_from_temperatures(daily, base_heating=15.5, base_cooling=22.0)
    jan = dd[dd["period"].astype(str) == "2025-01"].iloc[0]
    jul = dd[dd["period"].astype(str) == "2025-07"].iloc[0]
    assert jan["hdd"] == pytest.approx(10.0) and jan["cdd"] == 0
    assert jul["cdd"] == pytest.approx(3.0)


def test_finance_helpers():
    assert crf(0.0, 10) == pytest.approx(0.1)
    assert crf(0.08, 10) == pytest.approx(0.149029, rel=1e-5)
    assert npv(0.1, 100, 0, 5) == -100
    r = irr(1000, 300, 5)
    assert npv(r, 1000, 300, 5) == pytest.approx(0, abs=1e-6)
    assert irr(1000, -1, 5) is None and irr(1000, 100, 5) is not None  # 5 x 100 < 1000 -> negative IRR
    assert irr(1000, 100, 5) < 0
    assert discounted_payback(0.0, 1000, 250, 10) == pytest.approx(4.0)
    assert discounted_payback(0.1, 1000, 100, 10) is None


def test_appraisal_numbers_and_macc_order():
    m = pd.DataFrame({"id": ["A", "B", "C"], "name": ["a", "b", "c"], "site": "S", "capex": [1000, 10_000, 500],
                      "annual_om_change": [0, 0, 0], "lifetime_years": [10, 10, 10],
                      "saving_electricity_kwh": [10_000, 10_000, -1_000], "saving_natural_gas_kwh": [0, 0, 0]})
    res = appraise(m, {"electricity": 0.2, "natural_gas": 0.05}, 0.08,
                   factor_overrides={"electricity": 0.2, "natural_gas": 0.18})
    t = res.table.set_index("id")
    assert t.loc["A", "net_annual_saving"] == pytest.approx(2000)
    assert t.loc["A", "simple_payback_years"] == pytest.approx(0.5)
    assert t.loc["A", "annual_tco2e"] == pytest.approx(2.0)
    eac = 1000 * crf(0.08, 10) - 2000
    assert t.loc["A", "abatement_cost_per_tco2e"] == pytest.approx(eac / 2.0)
    assert list(res.macc()["id"]) == ["A", "B"]  # C adds emissions -> excluded, warned
    assert any("C: no net CO2e reduction" in w for w in res.warnings)


def test_uk_factor_lookup_and_interaction_warning():
    m = load_measures(example_path("measures.csv"))
    res = appraise(m, {"electricity": 0.22, "natural_gas": 0.055}, 0.08,
                   baseline_kwh={("Plant North", "natural_gas"): 1_000_000})
    assert res.factors_kg_per_kwh["electricity"] == pytest.approx(0.177)
    assert res.factors_kg_per_kwh["natural_gas"] == pytest.approx(0.18296)
    assert any("not additive" in w for w in res.warnings)
    hp = res.table.set_index("id").loc["M7"]
    assert hp["annual_tco2e"] == pytest.approx((400_000 * 0.18296 - 130_000 * 0.177) / 1000)


def test_measure_validation_lists_every_problem():
    bad = pd.DataFrame({"id": ["X", "X"], "name": ["x", "y"], "capex": [-1, "lots"], "lifetime_years": [0, 2.5],
                        "saving_electricity_kwh": [0, 10]})
    with pytest.raises(MeasureError) as e:
        validate_measures(bad)
    msg = str(e.value)
    for frag in ("capex must be >= 0", "not a number", "whole number", "no energy saving", "duplicate measure id"):
        assert frag in msg
    with pytest.raises(MeasureError):
        appraise(validate_measures(bad.iloc[[1]].assign(capex=1, lifetime_years=3, id="Y")), {"gas": 1.0})


def test_example_and_cli(tmp_path, capsys):
    d = load_meter(example_path("meter_monthly.csv"))
    assert set(d["carrier"]) == {"natural_gas", "electricity"}
    assert cli_main(["energy", "example", "--out", str(tmp_path)]) == 0
    for f in ("energy_example_baseline.png", "energy_example_macc.png", "energy_example_summary.md",
              "energy_example_measures.csv"):
        assert (tmp_path / f).exists()
    assert cli_main(["energy", "baseline", str(example_path("meter_monthly.csv")), "--site", "Plant North",
                     "--carrier", "electricity", "--variables", "production_units+hdd",
                     "--baseline-end", "2024-12", "--report-start", "2025-01"]) == 0
    assert "avoided" in capsys.readouterr().out
    assert cli_main(["energy", "appraise", str(example_path("measures.csv")), "--prices", "electricity=0.2"]) == 2
