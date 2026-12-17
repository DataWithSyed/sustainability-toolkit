import pandas as pd
import pytest

from sustainkit.cli import main
from sustainkit.water import WaterDataError, compute
from sustainkit.water.cli import example_dir


def _example():
    d = example_dir()
    return pd.read_csv(d / "flows.csv"), pd.read_csv(d / "sites.csv"), pd.read_csv(d / "revenue.csv")


def test_example_balance_and_e3_4_totals():
    f, s, r = _example()
    res = compute(f, s, r)
    t = res.totals.set_index("year")
    assert t.loc[2024, "withdrawal_m3"] == 91_500 and t.loc[2024, "discharge_m3"] == 66_500
    assert t.loc[2024, "consumption_m3"] == 25_000 and t.loc[2025, "consumption_m3"] == 25_800
    assert t.loc[2025, "consumption_at_risk_m3"] == 15_300  # SITE-ES is 'high' stress
    assert t.loc[2025, "storage_change_m3"] == 200
    assert t.loc[2025, "intensity_m3_per_eur_m"] == pytest.approx(25_800 / 88.5)
    assert t.loc[2025, "recycling_rate"] == pytest.approx(14_700 / (84_800 + 14_700))
    sb = res.site_balance.set_index(["site_id", "year"])
    assert sb.loc[("SITE-DE", 2024), "unaccounted_m3"] == pytest.approx(200)
    assert sb.loc[("SITE-ES", 2025), "unaccounted_share"] == pytest.approx(3_850 / 29_300)
    assert any("SITE-ES 2025: balance does not close" in w for w in res.warnings)
    assert not any("SITE-DE" in w and "does not close" in w for w in res.warnings)


def test_data_basis_and_freshwater_shares():
    f, s, r = _example()
    t = compute(f, s, r).totals.set_index("year")
    assert t.loc[2024, "freshwater_share_of_withdrawal"] == pytest.approx(1.0)
    assert t.loc[2024, "measured_share"] == pytest.approx((91_500 - 1_500 + 66_500) / (91_500 + 66_500))


def test_validation_errors_and_warnings():
    bad = pd.DataFrame({"site_id": ["A"], "year": [2025], "flow": ["withdrawl"], "volume_m3": [10]})
    with pytest.raises(WaterDataError):
        compute(bad)
    with pytest.raises(WaterDataError):
        compute(pd.DataFrame({"site_id": ["A"], "year": [2025], "flow": ["withdrawal"], "volume_m3": [-1]}))
    with pytest.raises(WaterDataError):
        compute(pd.DataFrame({"site_id": ["A"], "year": [2025], "flow": ["withdrawal"], "volume_m3": [1]}),
                pd.DataFrame({"site_id": ["A"], "water_stress": ["very high"]}))
    res = compute(pd.DataFrame({"site_id": ["A", "A"], "year": [2025, 2025], "flow": ["withdrawal", "discharge"],
                                "volume_m3": [10, 12]}))
    joined = " ".join(res.warnings)
    assert "negative consumption" in joined and "no site table" in joined and "intensity not computed" in joined


def test_at_water_risk_flag_counts_even_with_low_stress():
    f, s, r = _example()
    s = s.assign(at_water_risk=[True, False])
    t = compute(f, s, r).totals.set_index("year")
    assert t.loc[2025, "consumption_at_risk_m3"] == 25_800


def test_cli_example_and_balance(tmp_path, capsys):
    assert main(["water", "example", str(tmp_path)]) == 0
    md, chart = tmp_path / "w.md", tmp_path / "w.png"
    rc = main(["water", "balance", str(tmp_path / "flows.csv"), "--sites", str(tmp_path / "sites.csv"),
               "--revenue", str(tmp_path / "revenue.csv"), "--markdown", str(md), "--chart", str(chart),
               "--csv", str(tmp_path / "t.csv")])
    assert rc == 0 and chart.stat().st_size > 1000
    assert "ESRS E3-4" in md.read_text() and "25,800" in md.read_text()
