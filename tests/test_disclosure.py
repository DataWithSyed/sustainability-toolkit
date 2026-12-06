import pandas as pd
import pytest

from sustainkit.cli import main as cli_main
from sustainkit.disclosure import (
    DisclosureError,
    assess,
    load_index,
    load_status,
    material_standards_from_scores,
)
from sustainkit.disclosure.cli import example_dir


@pytest.fixture
def index():
    return load_index()


@pytest.fixture
def example():
    return load_status(example_dir() / "status.csv")


def test_bundled_index_shape(index):
    assert len(index) == 104
    assert index["dr_id"].is_unique
    counts = index["topic"].value_counts().to_dict()
    assert counts["ESRS2"] == 16 and counts["S1"] == 19 and counts["E1"] == 12
    always = set(index.loc[index["applicability"] == "always", "dr_id"])
    # all 12 non-MDR ESRS 2 DRs + the six topical IRO-1-related DRs
    assert {"BP-1", "GOV-5", "SBM-3", "IRO-2"} <= always
    assert {"E1.IRO-1", "E2.IRO-1", "E3.IRO-1", "E4.IRO-1", "E5.IRO-1", "G1.IRO-1"} <= always
    assert len(always) == 18
    assert "E4.SBM-3" in set(index["dr_id"])


def test_required_set_follows_materiality(index):
    st = pd.DataFrame({"dr_id": [], "status": []})
    none = assess(st, [], index, kpis=False)
    assert none.completeness()["required"] == 12 + 6  # MDRs not required without material topics
    e1 = assess(st, ["E1"], index, kpis=False)
    assert e1.completeness()["required"] == 12 + 6 + 4 + 11  # MDRs + E1.GOV-3, E1.SBM-3, E1-1..9 (E1.IRO-1 already)
    assert e1.completeness()["reported"] == 0
    assert not bool(e1.table.loc[e1.table["dr_id"] == "S1-6", "required"].item())


def test_example_numbers_and_warnings(index, example):
    res = assess(example, ["E1", "S1", "S2", "E5"], index, entity="Example Manufacturing Co.")
    c = res.completeness()
    assert (c["required"], c["reported"], c["partial"], c["phase_in"], c["open"]) == (65, 53, 5, 2, 5)
    assert c["complete_pct"] == pytest.approx(81.5)
    assert any("G1.IRO-1" in w and "irrespective" in w for w in res.warnings)
    assert any(w.startswith("S1-16") and "location" in w for w in res.warnings)
    assert not any("para 32" in w for w in res.warnings)  # E1 is material
    gaps = res.gaps()
    assert gaps["applicability"].iloc[0] == "always"  # mandatory-irrespective gaps listed first
    assert set(gaps["dr_id"]) >= {"G1.IRO-1", "GOV-5", "S1-11", "S1-12", "S2-5"}
    s = res.summary().set_index("standard")
    assert s.loc["Total", "required"] == 65 and s.loc["ESRS S3", "required"] == 0
    md = res.to_markdown()
    assert "Example Manufacturing Co." in md and "| E1-4 |" in md


def test_kpi_crossref(index, example):
    res = assess(example, ["E1"], index)
    k = res.table.set_index("dr_id")["kpis"]
    assert "energy_total_mwh" in k["E1-5"]
    assert k["BP-1"] == ""


def test_climate_not_material_needs_explanation(index):
    st = pd.DataFrame({"dr_id": ["E1-1"], "status": ["not_material"]})
    res = assess(st, ["S1"], index, kpis=False)
    assert any("para 32" in w for w in res.warnings)
    res2 = assess(st, ["S1"], index, kpis=False, climate_explanation="Section 2.9")
    assert not any("para 32" in w for w in res2.warnings)


def test_aliases_and_defaults(index):
    st = pd.DataFrame({"dr_id": ["BP-1", "BP-2", "GOV-1"], "status": ["Yes", "in_progress", "phase-in"],
                       "location": ["s1", "s2", ""]})
    res = assess(st, [], index, kpis=False)
    t = res.table.set_index("dr_id")
    assert t.loc["BP-1", "status"] == "reported" and t.loc["BP-2", "status"] == "partial"
    assert t.loc["GOV-1", "status"] == "omitted_phase_in"
    assert t.loc["GOV-2", "status"] == "not_reported" and not t.loc["GOV-2", "in_register"]
    assert any("GOV-1" in w and "phase-in" in w for w in res.warnings)


def test_validation_lists_every_problem(index):
    st = pd.DataFrame({"dr_id": ["E1-99", "BP-1", "BP-1"], "status": ["reported", "maybe", "reported"]})
    with pytest.raises(DisclosureError) as e:
        assess(st, ["E9"], index)
    msg = str(e.value)
    for frag in ["E1-99", "maybe", "more than once", "E9"]:
        assert frag in msg


def test_material_from_materiality_example():
    import sustainkit.materiality as mat

    assert material_standards_from_scores(mat.score(mat.load_example())) == ["E1", "E5", "S1", "S2"]


def test_custom_index_rejected_when_broken(tmp_path):
    p = tmp_path / "idx.csv"
    p.write_text("dr_id,standard,topic,code,title,applicability\nX,ESRS 2,ESRS2,X,t,sometimes\nX,ESRS 2,ESRS2,X,t,always\n")
    with pytest.raises(DisclosureError) as e:
        load_index(p)
    assert "duplicate" in str(e.value) and "unknown applicability" in str(e.value)


def test_cli(tmp_path):
    assert cli_main(["disclosure", "example", str(tmp_path / "ex")]) == 0
    out = tmp_path / "out"
    rc = cli_main(["disclosure", "index", str(tmp_path / "ex" / "status.csv"), "--material", "E1,S1,S2,E5",
                   "--markdown", str(out / "d.md"), "--csv", str(out / "d.csv"), "--gaps", str(out / "g.csv"),
                   "--summary", str(out / "s.csv"), "--chart", str(out / "c.png")])
    assert rc == 0
    for f in ["d.md", "d.csv", "g.csv", "s.csv", "c.png"]:
        assert (out / f).stat().st_size > 0
    assert len(pd.read_csv(out / "d.csv")) == 104
    assert cli_main(["disclosure", "drs", "--standard", "E1"]) == 0
    assert cli_main(["disclosure", "index", str(tmp_path / "ex" / "status.csv")]) == 2  # no materiality given
    bad = tmp_path / "bad.csv"
    bad.write_text("dr_id,status\nNOPE,reported\n")
    assert cli_main(["disclosure", "index", str(bad), "--material", "E1"]) == 2
