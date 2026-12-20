import json

import pandas as pd
import pytest

from sustainkit.circularity import CircularityDataError, STAGES, bundled_criteria, load_criteria, score
from sustainkit.circularity.assessment import band
from sustainkit.circularity.cli import example_dir
from sustainkit.circularity.plot import plot_stages
from sustainkit.cli import main
from sustainkit.modules import MODULES


def _ex():
    return pd.read_csv(example_dir() / "assessment.csv", dtype=str, keep_default_na=False)


def test_catalogue_covers_five_stages_and_e5():
    c = load_criteria()
    assert len(c) == 22 and len(bundled_criteria()) == 22
    assert list(dict.fromkeys(c["stage"])) == list(STAGES)
    assert set(c["esrs_ref"]) == {"ESRS E5-1", "ESRS E5-2", "ESRS E5-3", "ESRS E5-4", "ESRS E5-5"}
    assert set(c["iso_ref"]) == {"ISO 59004:2024", "ISO 59020:2024"}


def test_example_scores():
    r = score(_ex())
    s = r.stages.set_index("stage")
    assert s.loc["DES", "mean_level"] == pytest.approx(2.4)
    assert s.loc["DES", "mean_target"] == pytest.approx(3.2)  # DES-2 own target 4
    assert s.loc["SRC", "n_applicable"] == 3  # SRC-3 n/a
    assert s.loc["EOL", "score"] == pytest.approx(12.5)
    assert r.overall["score"] == pytest.approx(40.5, abs=0.01)
    assert r.overall["band"] == "defined"
    assert r.overall["coverage"] == pytest.approx(18 / 21)
    assert r.overall["unassessed"] == ["EOL-3", "EOL-4", "USE-3"]
    assert any("DES-5" in w for w in r.warnings)


def test_unanswered_is_not_zero():
    a = _ex()
    base = score(a).stages.set_index("stage").loc["USE", "score"]
    b = a.copy()
    b.loc[b.criterion_id == "USE-3", "level"] = "0"
    assert score(b).stages.set_index("stage").loc["USE", "score"] < base
    r = score(a[a.criterion_id != "DES-1"])
    assert any("no row in the assessment" in w for w in r.warnings)
    assert "DES-1" in r.overall["unassessed"]


def test_incomplete_stage_flags_overall_band():
    r = score(_ex(), min_coverage=0.6)
    s = r.stages.set_index("stage")
    assert bool(s.loc["EOL", "incomplete"]) and s.loc["EOL", "band"] == "incomplete"
    assert r.overall["incomplete_stages"] == ["EOL"] and r.overall["band"] == "incomplete"
    assert r.overall["score"] is not None
    re = score(_ex().assign(level=""))
    assert re.overall["score"] is None and re.overall["band"] == "incomplete" and re.gaps.empty
    assert re.stages["incomplete"].all()


def test_gaps_targets_and_priority():
    r = score(_ex())
    g = r.gaps
    assert list(g["rank"]) == list(range(1, len(g) + 1))
    assert g.iloc[0]["criterion_id"] == "EOL-1" and g.iloc[0]["gap_to_target"] == 3
    assert (g["priority"].diff().dropna() <= 0).all()
    assert g.set_index("criterion_id").loc["DES-2", "target_level"] == 4
    assert "PRD-2" not in set(g["criterion_id"])  # 3.5 above target 3
    r2 = score(_ex(), stage_targets={"EOL": 1})
    assert "EOL-2" not in set(r2.gaps["criterion_id"])
    assert r2.stages.set_index("stage").loc["EOL", "mean_target"] == 1
    crit = load_criteria()
    crit.loc[crit.criterion_id == "SRC-2", "weight"] = 3.0
    assert score(_ex(), crit).gaps.iloc[0]["criterion_id"] == "SRC-2"


@pytest.mark.parametrize("col,bad,msg", [("level", "7", "between 0"), ("level", "2.3", "steps of 0.5"),
                                         ("level", "high", "bad values"), ("target", "5", "targets must be between"),
                                         ("target", "n/a", "targets must be numbers")])
def test_invalid_values_are_rejected(col, bad, msg):
    a = _ex()
    a.loc[0, col] = bad
    with pytest.raises(CircularityDataError, match=msg):
        score(a)


def test_validation_lists_all_problems():
    a = _ex()
    a.loc[0, "criterion_id"] = "NOPE"
    a = pd.concat([a, a.iloc[[1]]], ignore_index=True)
    with pytest.raises(CircularityDataError) as e:
        score(a)
    assert "unknown criterion_id" in str(e.value) and "duplicate" in str(e.value)
    with pytest.raises(CircularityDataError, match="criterion_id"):
        score(pd.DataFrame({"level": ["1"]}))
    with pytest.raises(CircularityDataError, match="target"):
        score(_ex(), target=5)


def test_bands():
    assert band(0) == "initial" and band(20) == "developing" and band(40.5) == "defined"
    assert band(60) == "managed" and band(100) == "embedded" and band(None) == "incomplete"


def test_exports(tmp_path):
    r = score(_ex())
    d = json.loads(r.to_json(tmp_path / "o.json"))
    assert d["overall"]["score"] == pytest.approx(40.5, abs=0.01)
    assert len(d["stages"]) == 5 and d["gaps"][0]["criterion_id"] == "EOL-1"
    assert json.loads((tmp_path / "o.json").read_text())["overall"]["n_na"] == 1
    md = r.to_markdown()
    assert "| EOL | End of life and recovery | 2 / 4 | 50% |" in md and "EOL-3" in md and "ESRS E5" in md
    r.stages.to_csv(tmp_path / "s.csv", index=False)
    assert len(pd.read_csv(tmp_path / "s.csv")) == 5


def test_chart(tmp_path):
    p = tmp_path / "c.png"
    plot_stages(score(_ex(), min_coverage=0.6), p)
    assert p.stat().st_size > 5000
    plot_stages(score(_ex().assign(level="")), tmp_path / "e.png")
    assert (tmp_path / "e.png").exists()


def test_module_status():
    assert dict((m[0], m[1]) for m in MODULES)["circularity"] == "available"


def test_cli(tmp_path, capsys):
    assert main(["circularity", "example", str(tmp_path / "ex")]) == 0
    rc = main(["circularity", "score", str(tmp_path / "ex" / "assessment.csv"), "--json", str(tmp_path / "o.json"),
               "--csv", str(tmp_path / "s.csv"), "--gaps-csv", str(tmp_path / "g.csv"),
               "--criteria-csv", str(tmp_path / "c.csv"), "--markdown", str(tmp_path / "o.md"),
               "--chart", str(tmp_path / "o.png"), "--stage-targets", "DES=4"])
    assert rc == 0
    assert (tmp_path / "o.png").stat().st_size > 1000 and (tmp_path / "g.csv").exists()
    assert "priority gaps" in capsys.readouterr().out
    assert main(["circularity", "criteria"]) == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("criterion_id,level\nDES-1,perhaps\n")
    assert main(["circularity", "score", str(bad)]) == 2
    assert main(["circularity", "score", str(tmp_path / "ex" / "assessment.csv"), "--stage-targets", "DES=x"]) == 2
