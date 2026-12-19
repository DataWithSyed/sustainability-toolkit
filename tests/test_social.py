import json

import pandas as pd
import pytest

from sustainkit.cli import main
from sustainkit.social import HRDDDataError, bundled_criteria, load_assessment, load_criteria, score
from sustainkit.social.cli import example_dir
from sustainkit.social.plot import plot_pillars


def _ex():
    return load_assessment(example_dir() / "hrdd_assessment.csv")


def _all(answer):
    c = bundled_criteria()
    return pd.DataFrame({"criterion_id": c["criterion_id"], "answer": answer, "evidence": "E1"})


def test_bundled_checklist():
    c = load_criteria()
    assert len(c) == 24
    assert list(dict.fromkeys(c["pillar"])) == ["POL", "IDA", "PRV", "TRK", "COM", "REM"]
    assert c["critical"].sum() == 8
    assert (c["ungp_ref"].str.startswith("UNGP")).all()
    assert (c["oecd_ref"].str.startswith("OECD DDG step")).all()


def test_example_scores():
    r = score(_ex())
    p = r.pillars.set_index("pillar")
    assert p.loc["POL", "score"] == pytest.approx(80.0)
    assert p.loc["IDA", "score"] == pytest.approx(100 / 6)
    assert p.loc["TRK", "status"] == "incomplete"
    assert r.overall["n_applicable"] == 23 and r.overall["n_answered"] == 19
    assert r.overall["band"] == "incomplete"
    assert set(r.red_flags["criterion_id"]) == {"IDA-3", "REM-1"}
    assert list(r.critical_gaps["criterion_id"]) == ["TRK-1"]


def test_unanswered_not_zero():
    a = _all("yes")
    a.loc[a["criterion_id"] == "POL-2", "answer"] = ""
    r = score(a)
    pol = r.pillars.set_index("pillar").loc["POL"]
    assert pol["score"] == 100.0 and pol["n_unanswered"] == 1 and pol["coverage"] == pytest.approx(0.8)


def test_all_yes_established():
    r = score(_all("yes"))
    assert r.overall["score"] == 100.0 and r.overall["band"] == "established"
    assert r.overall["n_red_flags"] == 0 and not r.warnings


def test_all_blank_incomplete():
    r = score(_all(""))
    assert r.overall["score"] is None and r.overall["band"] == "incomplete"
    assert r.overall["n_critical_gaps"] == 8
    assert r.pillars["score"].isna().all()


def test_na_excluded_and_aliases():
    a = _all("Y")
    a.loc[a["pillar"] if False else a["criterion_id"].str.startswith("COM"), "answer"] = "na"
    r = score(a)
    com = r.pillars.set_index("pillar").loc["COM"]
    assert com["n_applicable"] == 0 and com["status"] == "incomplete"


def test_partial_half_points():
    r = score(_all("partial"))
    assert r.overall["score"] == 50.0


def test_missing_rows_warn():
    a = _all("yes").iloc[:-2]
    r = score(a)
    assert any("not in the assessment" in w for w in r.warnings)
    assert r.overall["n_unanswered"] == 2


def test_evidence_warning():
    a = _all("yes")
    a["evidence"] = ""
    assert any("without evidence" in w for w in score(a).warnings)


def test_validation_errors():
    a = _all("maybe")
    with pytest.raises(HRDDDataError, match="answer must be"):
        score(a)
    b = pd.concat([_all("yes"), pd.DataFrame({"criterion_id": ["XX-1"], "answer": ["yes"]})])
    with pytest.raises(HRDDDataError, match="unknown criterion_id"):
        score(b)
    with pytest.raises(HRDDDataError, match="needs columns"):
        score(pd.DataFrame({"id": ["POL-1"]}))


def test_custom_criteria_bad_weight(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("criterion_id,pillar,criterion,weight\nA,POL,x,-1\n")
    with pytest.raises(HRDDDataError, match="weights"):
        load_criteria(p)


def test_weighted_custom(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("criterion_id,pillar,criterion,weight,critical\nA,POL,x,3,1\nB,POL,y,1,0\n")
    a = pd.DataFrame({"criterion_id": ["A", "B"], "answer": ["yes", "no"], "evidence": ["e", ""]})
    r = score(a, load_criteria(p))
    assert r.overall["score"] == 75.0


def test_exports_and_chart(tmp_path):
    r = score(_ex(), company="Example Manufacturing Co.")
    md = r.to_markdown()
    assert "Red flags" in md and "incomplete" in md and "Example Manufacturing Co." in md
    d = json.loads(json.dumps(r.to_dict()))
    assert d["overall"]["n_red_flags"] == 2 and len(d["pillars"]) == 6
    out = plot_pillars(r, tmp_path / "c.png")
    assert out.exists() if hasattr(out, "exists") else True


def test_cli(tmp_path, capsys):
    assert main(["social", "example", str(tmp_path / "ex")]) == 0
    rc = main(["social", "hrdd", str(tmp_path / "ex" / "hrdd_assessment.csv"), "--json", str(tmp_path / "o.json"),
               "--csv", str(tmp_path / "p.csv"), "--markdown", str(tmp_path / "o.md"),
               "--chart", str(tmp_path / "o.png")])
    assert rc == 0
    assert (tmp_path / "o.png").stat().st_size > 1000
    assert "red flags 2" in capsys.readouterr().out
    assert main(["social", "criteria"]) == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("criterion_id,answer\nPOL-1,perhaps\n")
    assert main(["social", "hrdd", str(bad)]) == 2
