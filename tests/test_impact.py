"""Tests for sustainkit.impact (environmental impact screening)."""
from __future__ import annotations

import json

import pandas as pd
import pytest

from sustainkit.impact import ImpactDataError, band, load_register, screen
from sustainkit.impact.cli import example_dir


@pytest.fixture
def example():
    return load_register(example_dir() / "aspects_register.csv")


def _reg(rows):
    cols = ["aspect_id", "activity", "flow_type", "aspect", "impact", "category", "severity", "likelihood", "extent",
            "legal_requirement", "compliance_status"]
    return pd.DataFrame(rows, columns=cols).fillna("").astype(str)


def test_example_summary(example):
    r = screen(example)
    s = r.summary
    assert s["n_aspects"] == 20
    assert s["n_inputs"] == 7 and s["n_outputs"] == 13
    assert s["n_scored"] == 19 and s["incomplete_ids"] == ["E17"]
    assert s["n_significant"] == 11
    assert s["n_legal_override"] == 1
    a = r.aspects.set_index("aspect_id")
    assert a.at["E03", "score"] == 100.0
    assert a.at["E18", "significant_reason"] == "legal override"
    assert a.at["E06", "significant_reason"] == "score + legal override"
    assert a.at["E15", "extent_defaulted"] and a.at["E15", "score"] == 8.0
    assert not a.at["E17", "scored"] and pd.isna(a.at["E17", "score"])


def test_priorities_ranked_by_score(example):
    p = screen(example).priorities
    assert list(p["rank"]) == list(range(1, len(p) + 1))
    assert p.iloc[0]["aspect_id"] == "E03"
    scored = p["score"].dropna().tolist()
    assert scored == sorted(scored, reverse=True)
    assert set(p["aspect_id"]) == set(screen(example).aspects.query("significant")["aspect_id"])


def test_inventory_by_unit_not_converted(example):
    inv = screen(example).inventory
    e = inv[(inv.flow_type == "input") & (inv.category == "energy")].iloc[0]
    assert e["unit"] == "MWh/yr" and e["total_quantity"] == pytest.approx(22700.0)
    w = inv[inv.category == "waste"].iloc[0]
    assert w["total_quantity"] == pytest.approx(655.0) and w["n_with_quantity"] == 3


def test_bands():
    assert band(1) == "low" and band(7.9) == "low"
    assert band(8) == "medium" and band(17.5) == "medium"
    assert band(18) == "high" and band(45) == "very high"
    assert band(None) == "incomplete"


def test_threshold_and_legal_override_switch():
    df = _reg([["A", "x", "output", "spill", "soil", "hazardous", "2", "2", "2", "yes", "non-compliant"],
               ["B", "x", "input", "power", "energy", "energy", "3", "3", "3", "no", ""]])
    r = screen(df)
    a = r.aspects.set_index("aspect_id")
    assert a.at["A", "score"] == 8.0 and a.at["A", "significant"] and a.at["A", "significant_reason"] == "legal override"
    assert a.at["B", "score"] == 27.0 and a.at["B", "significant"]
    r2 = screen(df, legal_override=False)
    assert not r2.aspects.set_index("aspect_id").at["A", "significant"]
    r3 = screen(df, significant_threshold=27)
    assert r3.aspects.set_index("aspect_id").at["B", "significant"]


def test_missing_rating_is_incomplete_not_zero():
    df = _reg([["A", "x", "output", "noise", "nuisance", "noise", "", "3", "1", "no", ""],
               ["B", "x", "output", "dust", "air", "air", "n/a", "3", "1", "no", ""]])
    r = screen(df)
    a = r.aspects.set_index("aspect_id")
    assert pd.isna(a.at["A", "score"]) and a.at["A", "band"] == "incomplete"
    assert not a.at["A", "significant"]
    assert r.summary["n_incomplete"] == 2


def test_validation_lists_all_problems():
    df = _reg([["A", "x", "sideways", "noise", "nuisance", "noise", "6", "3", "1", "maybe", ""],
               ["A", "", "input", "power", "energy", "unknown-cat", "2", "x", "1", "no", ""],
               ["C", "x", "input", "water", "use", "water", "2", "2", "1.3", "no", "perhaps"]])
    with pytest.raises(ImpactDataError) as e:
        screen(df)
    msg = str(e.value)
    for frag in ("flow_type", "severity", "duplicate aspect_id", "activity is blank", "unknown category",
                 "likelihood", "legal_requirement", "extent", "compliance_status"):
        assert frag in msg, frag


def test_missing_required_column():
    with pytest.raises(ImpactDataError, match="missing required columns"):
        screen(pd.DataFrame({"aspect_id": ["A"]}))


def test_aliases_and_defaults():
    df = pd.DataFrame({"Aspect ID": ["A"], "activity": ["x"], "flow type": ["Inputs"], "aspect": ["gas"],
                       "impact": ["ghg"], "category": ["Fuel"], "severity": ["2,5"], "likelihood": ["4"],
                       "operating_condition": ["maintenance"]})
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    r = screen(df)
    row = r.aspects.iloc[0]
    assert row["flow_type"] == "input" and row["category"] == "energy"
    assert row["operating_condition"] == "abnormal"
    assert row["score"] == pytest.approx(10.0)


def test_quantity_without_unit_rejected():
    df = _reg([["A", "x", "input", "power", "energy", "energy", "2", "2", "1", "no", ""]])
    df["quantity"] = "10"
    with pytest.raises(ImpactDataError, match="without a unit"):
        screen(df)


def test_exports_and_markdown(example, tmp_path):
    r = screen(example, label="FICTIONAL example")
    js = json.loads(r.to_json(tmp_path / "r.json"))
    assert js["summary"]["n_significant"] == 11
    md = r.to_markdown()
    assert "Improvement priorities" in md and "FICTIONAL" in md and "not a life-cycle" in md
    e17 = [a for a in js["aspects"] if a["aspect_id"] == "E17"][0]
    assert e17["score"] is None


def test_chart(example, tmp_path):
    from sustainkit.impact.plot import plot_aspects

    plot_aspects(screen(example), tmp_path / "c.png")
    assert (tmp_path / "c.png").stat().st_size > 10000


def test_cli(tmp_path, capsys):
    from sustainkit.cli import main

    assert main(["impact", "example", str(tmp_path / "ex")]) == 0
    out = tmp_path / "out"
    rc = main(["impact", "screen", str(tmp_path / "ex" / "aspects_register.csv"), "--csv", str(out / "a.csv"),
               "--priorities-csv", str(out / "p.csv"), "--inventory-csv", str(out / "i.csv"),
               "--json", str(out / "r.json"), "--markdown", str(out / "r.md"), "--chart", str(out / "c.png")])
    assert rc == 0
    for n in ("a.csv", "p.csv", "i.csv", "r.json", "r.md", "c.png"):
        assert (out / n).exists(), n
    assert "significant 11" in capsys.readouterr().out
    assert main(["impact", "categories"]) == 0
    bad = tmp_path / "bad.csv"
    bad.write_text("aspect_id,activity\nA,x\n")
    assert main(["impact", "screen", str(bad)]) == 2


def test_modules_lists_impact(capsys):
    from sustainkit.cli import main

    main(["modules"])
    out = capsys.readouterr().out
    line = [x for x in out.splitlines() if x.strip().startswith("impact")][0]
    assert "available" in line
