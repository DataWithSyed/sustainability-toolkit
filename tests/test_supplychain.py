import json

import pandas as pd
import pytest

from sustainkit.supplychain import (SupplyChainDataError, country_risk, load_register, load_wgi, parse_weights,
                                    screen)
from sustainkit.supplychain.cli import example_dir


REG = example_dir() / "supplier_register.csv"


def _write(tmp_path, rows, cols=None):
    df = pd.DataFrame(rows)
    p = tmp_path / "reg.csv"
    df.to_csv(p, index=False)
    return p


def test_wgi_bundled_2024_and_country_risk():
    w = load_wgi()
    assert set(w.year) == {2024} and len(w) == 215
    cr = country_risk().set_index("iso3")
    deu = w.set_index("iso3").loc["DEU", ["va", "pv", "ge", "rq", "rl", "cc"]].astype(float)
    assert cr.loc["DEU", "country_risk"] == pytest.approx(100 - deu.mean())
    assert ((cr.country_risk.dropna() >= 0) & (cr.country_risk.dropna() <= 100)).all()
    cc = country_risk(dims=["cc"]).set_index("iso3")
    assert cc.loc["DEU", "country_risk"] == pytest.approx(100 - float(w.set_index("iso3").loc["DEU", "cc"]))
    with pytest.raises(SupplyChainDataError):
        country_risk(dims=["xx"])


def test_example_screening_summary():
    res = screen(load_register(REG), company="Example")
    s = res.summary
    assert s["n_suppliers"] == 14 and s["n_screened"] == 13 and s["n_unscreened"] == 1
    assert res.suppliers.iloc[0].supplier_id == "S05" and res.suppliers.iloc[0].band == "very high"
    x = res.suppliers[res.suppliers.supplier_id == "S13"].iloc[0]
    assert x.status == "unscreened" and x.priority == "collect data"
    assert any("XXX" in w for w in res.warnings)
    assert s["n_critical_high"] == 3


def test_composite_is_weighted_mean_of_known_dimensions():
    res = screen(load_register(REG))
    r = res.suppliers.set_index("supplier_id").loc["S10"]      # only country + sector known
    assert r.coverage == pytest.approx(0.6)
    assert r.composite_risk == pytest.approx((0.4 * r.risk_country + 0.2 * r.risk_sector) / 0.6)
    r5 = res.suppliers.set_index("supplier_id").loc["S05"]
    assert r5.composite_risk == pytest.approx(0.4 * r5.risk_country + 0.2 * 90 + 0.25 * 100 + 0.15 * 50)


def test_incomplete_when_coverage_low(tmp_path):
    p = _write(tmp_path, [{"supplier_id": "A", "country_iso3": "QQQ", "sector_risk": "40"}])
    res = screen(load_register(p))
    r = res.suppliers.iloc[0]
    assert r.status == "incomplete" and r.composite_risk == pytest.approx(40)
    assert res.summary["n_incomplete"] == 1


def test_validation_lists_problems(tmp_path):
    p = _write(tmp_path, [
        {"supplier_id": "A", "country_iso3": "DE", "annual_spend_eur": "abc", "sector_risk": "140",
         "audit_result": "great", "critical": "maybe"},
        {"supplier_id": "A", "country_iso3": "DEU"}])
    with pytest.raises(SupplyChainDataError) as e:
        load_register(p)
    msg = str(e.value)
    for frag in ("duplicate", "3-letter", "not numeric", "sector_risk", "audit_result", "critical"):
        assert frag in msg
    with pytest.raises(SupplyChainDataError):
        load_register(_write(tmp_path, [{"supplier_id": "A"}]))


def test_weights_parsing_and_effect():
    assert parse_weights(None)["country"] == 0.4
    w = parse_weights("country=1,sector=0,audit=0,conduct=0")
    res = screen(load_register(REG), w)
    r = res.suppliers.set_index("supplier_id").loc["S05"]
    assert r.composite_risk == pytest.approx(r.risk_country)
    for bad in ("foo=1", "country=-1", "country=0,sector=0,audit=0,conduct=0", "country=x"):
        with pytest.raises(SupplyChainDataError):
            parse_weights(bad)


def test_spend_weighted_and_high_share():
    res = screen(load_register(REG))
    df = res.suppliers
    ok = df.status.eq("screened")
    exp = (df.loc[ok, "composite_risk"] * df.loc[ok, "annual_spend_eur"]).sum() / df.loc[ok, "annual_spend_eur"].sum()
    assert res.summary["spend_weighted_risk"] == pytest.approx(exp)
    high = ok & df.band.isin(["high", "very high"])
    assert res.summary["spend_high_or_very_high_eur"] == pytest.approx(df.loc[high, "annual_spend_eur"].sum())
    assert res.countries.spend_eur.sum() == pytest.approx(df.annual_spend_eur.sum())


def test_markdown_json_and_chart(tmp_path):
    from sustainkit.supplychain.plot import plot_suppliers

    res = screen(load_register(REG), company="Example Manufacturing Co. (FICTIONAL)")
    md = res.to_markdown()
    assert "FICTIONAL" in md and "S05" in md and "Worldwide Governance Indicators" in md
    json.dumps(res.to_dict(), default=str)
    out = plot_suppliers(res, tmp_path / "c.png")
    assert out.exists() and out.stat().st_size > 5000


def test_cli(tmp_path, capsys):
    from sustainkit.cli import main

    assert main(["supplychain", "screen", str(REG), "--csv", str(tmp_path / "s.csv"),
                 "--markdown", str(tmp_path / "s.md"), "--chart", str(tmp_path / "s.png")]) == 0
    assert (tmp_path / "s.csv").exists() and (tmp_path / "s.png").exists()
    assert main(["supplychain", "countries", "--wgi-dims", "rl,cc"]) == 0
    assert main(["supplychain", "example", str(tmp_path / "ex")]) == 0
    assert (tmp_path / "ex" / "supplier_register.csv").exists()
    bad = tmp_path / "bad.csv"
    bad.write_text("supplier_id,country_iso3\nA,DE\n")
    assert main(["supplychain", "screen", str(bad)]) == 2
    assert "modules" and main(["modules"]) == 0
    assert "supplychain" in capsys.readouterr().out
