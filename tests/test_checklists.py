import datetime as dt

import pandas as pd
import pytest

from sustainkit.checklists import (ChecklistError, ScoreConfig, example_responses_path, load_checklist,
                                   load_responses, normalise_status, score_checklist, template_path, validate)
from sustainkit.checklists.plot import plot_sections
from sustainkit.cli import main as cli_main


@pytest.fixture
def cl():
    return pd.DataFrame({
        "item_id": ["A", "B", "C", "D", "E"],
        "section": ["S1", "S1", "S1", "S2", "S2"],
        "requirement": ["a", "b", "c", "d", "e"],
        "weight": ["2", "1", "", "1", "1"],
        "critical": ["yes", "no", "no", "yes", "no"],
        "evidence_required": ["yes", "no", "no", "yes", "no"],
    })


def test_status_aliases():
    assert normalise_status("Done") == "yes"
    assert normalise_status(" in progress ") == "partial"
    assert normalise_status("Not applicable") == "n/a"
    assert normalise_status("") == "unanswered"
    assert normalise_status(None) == "unanswered"
    assert normalise_status("maybe") is None


def test_scores_by_hand(cl):
    rs = pd.DataFrame({"item_id": ["A", "B", "C", "D", "E"],
                       "status": ["yes", "partial", "", "n/a", "no"],
                       "evidence": ["", "", "", "", ""],
                       "due_date": ["", "2026-01-10", "", "", "2026-03-01"]})
    res = score_checklist(cl, rs, as_of="2026-02-01")
    s = res.summary()
    # applicable A(2) B(1) C(1) E(1) = 5; answered A B E = 4; points 2 + 0.5 + 0 = 2.5
    assert s["applicable"] == 4 and s["n/a"] == 1
    assert s["completeness"] == pytest.approx(4 / 5)
    assert s["score"] == pytest.approx(2.5 / 5)
    assert s["score_answered"] == pytest.approx(2.5 / 4)
    # A is a critical 'yes' without evidence -> 0 evidenced points and a critical gap
    assert s["score_evidenced"] == pytest.approx(0.5 / 5)
    assert s["unevidenced"] == 1 and s["critical_gaps"] == 1
    g = res.gaps()
    assert g["item_id"].tolist()[0] == "A" and g["gap"].iloc[0] == "unevidenced"
    assert set(g["item_id"]) == {"A", "B", "C", "E"}
    acts = dict(zip(g["item_id"], g["action"]))
    assert acts["B"] == "overdue" and acts["E"] == "due soon" and acts["C"] == "no due date"
    sec = res.by_section().set_index("section")
    assert sec.loc["S2", "applicable"] == 1 and sec.loc["S2", "score"] == 0.0


def test_partial_points_config(cl):
    rs = pd.DataFrame({"item_id": list("ABCDE"), "status": ["partial"] * 5, "evidence": ["x"] * 5})
    full = score_checklist(cl, rs, ScoreConfig(partial_points=1.0)).summary()
    none = score_checklist(cl, rs, ScoreConfig(partial_points=0.0)).summary()
    assert full["score"] == pytest.approx(1.0) and none["score"] == 0.0
    with pytest.raises(ValueError):
        ScoreConfig(partial_points=1.5)


def test_validation_lists_every_problem(cl):
    bad = cl.copy()
    bad.loc[1, "item_id"] = "A"
    bad.loc[2, "weight"] = "-1"
    bad.loc[3, "critical"] = "sometimes"
    rs = pd.DataFrame({"item_id": ["A", "Z", "E"], "status": ["yes", "no", "perhaps"], "due_date": ["", "", "soon"]})
    errors, _ = validate(bad, rs)
    text = "\n".join(errors)
    for needle in ("duplicate item_id", "weight must be > 0", "critical 'sometimes'", "not in the checklist ['Z']",
                   "unknown status 'perhaps'", "due_date 'soon'"):
        assert needle in text
    with pytest.raises(ChecklistError) as e:
        score_checklist(bad, rs)
    assert "duplicate" in str(e.value) and "perhaps" in str(e.value)


def test_missing_rows_and_na_critical_warn(cl):
    rs = pd.DataFrame({"item_id": ["A", "D"], "status": ["yes", "n/a"], "evidence": ["doc", ""]})
    res = score_checklist(cl, rs)
    assert any("count as unanswered" in w for w in res.warnings)
    assert any("critical item(s) marked n/a ['D']" in w for w in res.warnings)
    assert res.summary()["unanswered"] == 3


def test_single_file_with_status_column(cl):
    one = cl.assign(status=["yes", "yes", "yes", "yes", "yes"], evidence=["e"] * 5)
    s = score_checklist(one).summary()
    assert s["score"] == 1.0 and s["score_evidenced"] == 1.0
    with pytest.raises(ChecklistError):
        score_checklist(cl)


def test_bundled_template_and_fictional_example(tmp_path):
    tpl = load_checklist(template_path())
    assert tpl["item_id"].is_unique and len(tpl) == 23
    assert (tpl["reference"].str.strip() != "").all()        # every starter item cites a document
    res = score_checklist(tpl, load_responses(example_responses_path()), as_of=dt.date(2026, 11, 29))
    s = res.summary()
    assert (s["yes"], s["partial"], s["no"], s["n/a"], s["unanswered"]) == (10, 6, 4, 1, 2)
    assert round(100 * s["score"], 1) == 59.7 and round(100 * s["score_evidenced"], 1) == 53.2
    assert round(100 * s["completeness"], 1) == 93.5
    assert len(res.gaps()) == 13 and s["critical_gaps"] == 2 and s["overdue"] == 2
    out = plot_sections(res, tmp_path / "c.png")
    assert out.stat().st_size > 10_000


def test_excel_roundtrip(tmp_path, cl):
    rs = pd.DataFrame({"item_id": list("ABCDE"), "status": ["yes", "no", "no", "no", "no"], "evidence": ["d", "", "", "", ""]})
    x = tmp_path / "cl.xlsx"
    with pd.ExcelWriter(x) as w:
        cl.to_excel(w, sheet_name="Checklist", index=False)
        rs.to_excel(w, sheet_name="Responses", index=False)
    res = score_checklist(load_checklist(x), load_responses(x))
    assert res.summary()["score"] == pytest.approx(2 / 6)


def test_cli(tmp_path, capsys):
    assert cli_main(["checklists", "example", str(tmp_path / "ex")]) == 0
    assert cli_main(["checklists", "validate", str(tmp_path / "ex" / "circular_economy.csv"),
                     str(tmp_path / "ex" / "circular_economy_responses.csv")]) == 0
    md, gaps = tmp_path / "r.md", tmp_path / "g.csv"
    assert cli_main(["checklists", "score", "circular_economy", str(example_responses_path()), "--as-of", "2026-11-29",
                     "--markdown", str(md), "--gaps", str(gaps)]) == 0
    assert "score 59.7 %" in capsys.readouterr().out
    assert "## Gap list (13 items" in md.read_text()
    assert len(pd.read_csv(gaps)) == 13
    bad = tmp_path / "bad.csv"
    bad.write_text("item_id,status\nCE-X9,yes\n")
    assert cli_main(["checklists", "score", "circular_economy", str(bad)]) == 2
