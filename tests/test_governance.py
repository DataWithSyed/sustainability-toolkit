import pandas as pd
import pytest

from sustainkit.cli import main
from sustainkit.governance import GovernanceDataError, bundled_criteria, load_criteria, score
from sustainkit.governance.cli import example_dir
from sustainkit.governance.maturity import band


def _ex():
    return pd.read_csv(example_dir() / "assessment.csv", dtype=str, keep_default_na=False)


def test_catalogue_covers_six_dimensions():
    c = load_criteria()
    assert len(c) == 21
    assert set(c["dimension"]) == {"GOV-1", "GOV-2", "GOV-3", "GOV-4", "GOV-5", "G1"}
    assert len(bundled_criteria()) == 21


def test_example_scores():
    r = score(_ex())
    d = r.dimensions.set_index("dimension")
    assert d.loc["GOV-1", "score"] == pytest.approx(56.25)
    assert d.loc["GOV-3", "score"] == pytest.approx(100 * 2 / 3 / 4)
    assert d.loc["G1", "n_applicable"] == 4 and d.loc["G1", "score"] == pytest.approx(75.0)  # n/a excluded
    assert r.overall["n_na"] == 1 and r.overall["unassessed"] == ["GOV4-03"]
    exp = (56.25 + 58.333333 + 16.666667 + 37.5 + 45.833333 + 75.0) / 6
    assert r.overall["score"] == pytest.approx(exp, abs=0.01)
    assert r.overall["band"] == "defined"
    assert r.overall["completeness"] == pytest.approx(19 / 20)
    assert any("GOV2-02" in w for w in r.warnings)
    assert r.gaps.iloc[0]["criterion_id"] == "GOV3-02"


def test_unassessed_is_not_zero_and_missing_rows_warn():
    a = _ex()
    base = score(a).dimensions.set_index("dimension").loc["GOV-4", "score"]
    b = a.copy()
    b.loc[b.criterion_id == "GOV4-03", "level"] = "0"
    worse = score(b).dimensions.set_index("dimension").loc["GOV-4", "score"]
    assert worse < base
    c = a[a.criterion_id != "GOV1-01"]
    r = score(c)
    assert any("no row in the assessment" in w for w in r.warnings)
    assert "GOV1-01" in r.overall["unassessed"]


def test_weights():
    crit = load_criteria()
    crit.loc[crit.criterion_id == "GOV3-02", "weight"] = 3.0
    r = score(_ex(), crit)
    # GOV-3 levels 1, 0, 1 with weights 1, 3, 1 -> mean 0.4
    assert r.dimensions.set_index("dimension").loc["GOV-3", "mean_level"] == pytest.approx(0.4)


@pytest.mark.parametrize("bad,msg", [("7", "between 0"), ("-1", "between 0"), ("2.3", "steps of 0.5"), ("high", "bad values")])
def test_invalid_levels_are_rejected(bad, msg):
    a = _ex()
    a.loc[0, "level"] = bad
    with pytest.raises(GovernanceDataError, match=msg):
        score(a)


def test_validation_lists_all_problems():
    a = _ex()
    a.loc[0, "criterion_id"] = "NOPE"
    a = pd.concat([a, a.iloc[[1]]], ignore_index=True)
    with pytest.raises(GovernanceDataError) as e:
        score(a)
    assert "unknown criterion_id" in str(e.value) and "duplicate" in str(e.value)
    with pytest.raises(GovernanceDataError, match="criterion_id"):
        score(pd.DataFrame({"level": ["1"]}))


def test_bands():
    assert band(0) == "initial" and band(19.9) == "initial" and band(20) == "developing"
    assert band(48.26) == "defined" and band(60) == "managed" and band(80) == "embedded" and band(100) == "embedded"


def test_all_unassessed_is_incomplete():
    a = _ex()
    a["level"] = ""
    r = score(a)
    assert r.overall["score"] is None and r.overall["band"] == "incomplete"
    assert "incomplete" in r.to_markdown()


def test_cli_example_and_outputs(tmp_path, capsys):
    assert main(["governance", "example", str(tmp_path / "ex")]) == 0
    rc = main(["governance", "score", str(tmp_path / "ex" / "assessment.csv"),
               "--csv", str(tmp_path / "dims.csv"), "--markdown", str(tmp_path / "gov.md"),
               "--chart", str(tmp_path / "radar.png"), "--gaps-csv", str(tmp_path / "gaps.csv")])
    assert rc == 0
    assert (tmp_path / "radar.png").stat().st_size > 5000
    assert "Overall score" in (tmp_path / "gov.md").read_text()
    assert len(pd.read_csv(tmp_path / "dims.csv")) == 6
    assert main(["governance", "criteria"]) == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("criterion_id,level\nGOV1-01,7\n")
    assert main(["governance", "score", str(bad)]) == 2


def test_modules_lists_governance(capsys):
    main(["modules"])
    out = capsys.readouterr().out
    assert any(line.startswith("governance") and "available" in line for line in out.splitlines())
