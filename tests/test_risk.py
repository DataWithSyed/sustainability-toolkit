import pandas as pd
import pytest

from sustainkit.cli import main as cli_main
from sustainkit.materiality.iro import load_iros
from sustainkit.risk import RiskConfig, RiskRegisterError, assess, load_register, validate_register
from sustainkit.risk.cli import example_register_path
from sustainkit.risk.plot import plot_heatmap, plot_pestle

AS_OF = "2026-12-04"


@pytest.fixture(scope="module")
def ra():
    return assess(load_register(example_register_path()), as_of=AS_OF)


def _reg(**kw):
    base = {"risk_id": "A", "title": "t", "pestle": "economic", "likelihood": 3, "impact": 4}
    base.update(kw)
    return pd.DataFrame([base])


def test_scores_bands_and_current_view():
    cfg = RiskConfig()
    assert [cfg.rating(s) for s in (1, 4, 5, 9, 10, 16, 20, 25)] == ["low", "low", "medium", "medium", "high",
                                                                     "high", "critical", "critical"]
    r = assess(_reg(residual_likelihood=2, residual_impact=2), as_of=AS_OF).table.iloc[0]
    assert (r["inherent_score"], r["current_score"], r["reduction"]) == (12, 4, 8)
    assert (r["inherent_rating"], r["current_rating"]) == ("high", "low")
    r = assess(_reg(), as_of=AS_OF).table.iloc[0]  # no residual -> current = inherent
    assert r["current_score"] == 12 and not r["has_residual"]
    with pytest.raises(ValueError):
        RiskConfig(bands={"low": 1, "medium": 10, "high": 5, "critical": 20})


def test_validation_lists_every_problem():
    bad = pd.DataFrame([
        {"risk_id": "A", "title": "x", "pestle": "cosmic", "likelihood": 6, "impact": "high",
         "treatment": "ignore", "trend": "up", "time_horizon": "short;forever", "last_review": "soon",
         "residual_likelihood": 2, "residual_impact": None, "value_chain": "midstream"},
        {"risk_id": "A", "title": None, "pestle": "P", "likelihood": 1, "impact": 1},
    ])
    errors, _ = validate_register(bad)
    text = "\n".join(errors)
    for needle in ("pestle 'cosmic'", "likelihood 6 outside", "impact must be a number", "treatment 'ignore'",
                   "trend 'up'", "time_horizon ['forever']", "not a date", "both be given", "duplicate risk_id",
                   "title is missing", "value_chain ['midstream']"):
        assert needle in text, needle
    assert "pestle 'P'" not in text  # single-letter alias accepted
    with pytest.raises(RiskRegisterError):
        assess(bad)
    errors, _ = validate_register(_reg(residual_likelihood=2))
    assert any("without its pair" in e for e in errors)
    _, warnings = validate_register(_reg(residual_likelihood=5, residual_impact=5))
    assert any("above inherent" in w for w in warnings)


def test_appetite_acceptance_and_opportunities():
    df = pd.concat([_reg(risk_id="A", likelihood=4, impact=4, treatment="accept"),
                    _reg(risk_id="B", likelihood=4, impact=4),
                    _reg(risk_id="C", likelihood=5, impact=5, iro_type="opportunity", treatment="pursue")])
    a = assess(df, as_of=AS_OF)
    t = a.table.set_index("risk_id")
    assert t.loc["A", "accepted_above_appetite"] and t.loc["B", "above_appetite"]
    assert not t.loc["C", "above_appetite"]  # appetite applies to risks only
    assert any("accepted while above" in w for w in a.warnings)
    assert any("without a treatment: B" in w for w in a.warnings)
    a2 = assess(df, RiskConfig(appetite=16), as_of=AS_OF)
    assert not a2.table["above_appetite"].any()


def test_review_status():
    df = pd.concat([_reg(risk_id="A", last_review="2026-11-30"),                 # high -> 90 d -> ok
                    _reg(risk_id="B", last_review="2026-09-10"),                 # next 2026-12-09 -> due soon
                    _reg(risk_id="C", last_review="2026-01-01"),                 # overdue
                    _reg(risk_id="D"),                                           # never
                    _reg(risk_id="E", last_review="2026-01-01", review_days=400)])  # per-row interval -> ok
    t = assess(df, as_of=AS_OF).table.set_index("risk_id")
    assert t["review_status"].to_dict() == {"A": "ok", "B": "due soon", "C": "overdue", "D": "never reviewed", "E": "ok"}
    assert t.loc["A", "review_interval_days"] == 90


def test_example_results(ra):
    t = ra.table
    assert len(t) == 18 and set(t["notes"]) == {"FICTIONAL"}
    assert ra.rating_counts("inherent").to_dict() == {"critical": 1, "high": 9, "medium": 8, "low": 0}
    assert ra.rating_counts("current").to_dict() == {"critical": 0, "high": 2, "medium": 14, "low": 2}
    assert sorted(t.loc[t["above_appetite"], "risk_id"]) == ["R01", "R02"]
    assert (t["review_status"] == "overdue").sum() == 6 and (t["review_status"] == "never reviewed").sum() == 1
    hm = ra.heatmap("inherent")
    assert hm.to_numpy().sum() == 18 and hm.loc[4, 5] == 1  # R01 at L5 x I4
    p = ra.pestle_table().set_index("pestle")
    assert p["risks"].sum() == 18 and p.loc["environmental", "increasing"] == 3
    ties = ra.score_ties()
    assert set(ties["score"]) == {4, 6, 8}
    md = ra.to_markdown()
    assert "PESTLE trend table" in md and "Cox 2008" in md


def test_iro_handoff(ra, tmp_path):
    cur, inh = ra.to_iros(), ra.to_iros(view="inherent")
    assert len(cur) == 18
    r01c, r01i = cur.set_index("iro_id").loc["R01"], inh.set_index("iro_id").loc["R01"]
    assert (r01c["fin_magnitude"], r01c["fin_likelihood"]) == (3.0, 0.8)
    assert (r01i["fin_magnitude"], r01i["fin_likelihood"]) == (4.0, 0.95)
    assert cur.set_index("iro_id").loc["R16", "iro_type"] == "opportunity"
    p = tmp_path / "iros.csv"
    cur.to_csv(p, index=False)
    assert len(load_iros(p)) == 18  # readable by the materiality IRO register
    with pytest.raises(ValueError):
        ra.to_iros(view="worst")


def test_plots_and_cli(ra, tmp_path):
    plot_heatmap(ra, tmp_path / "h.png")
    plot_pestle(ra, tmp_path / "p.png")
    assert (tmp_path / "h.png").stat().st_size > 10_000 and (tmp_path / "p.png").stat().st_size > 10_000
    reg = tmp_path / "risks.csv"
    assert cli_main(["risk", "example", str(reg)]) == 0
    md, iros = tmp_path / "r.md", tmp_path / "iros.csv"
    assert cli_main(["risk", "assess", str(reg), "--as-of", AS_OF, "--markdown", str(md), "--iros", str(iros),
                     "--pestle", str(tmp_path / "pestle.csv")]) == 0
    assert md.read_text().startswith("# Sustainability risk register")
    bad = tmp_path / "bad.csv"
    _reg(pestle="cosmic").to_csv(bad, index=False)
    assert cli_main(["risk", "assess", str(bad)]) == 2
