from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sustainkit.materiality import score
from sustainkit.materiality.io import MaterialityData, load_csv_dir
from sustainkit.materiality.iro import (compare, load_iros, rollup, score_iros, to_markdown,
                                        topics_from_iros, validate_iros)
from sustainkit.materiality.schema import ValidationError, normalise_topics

EX = Path(__file__).resolve().parents[1] / "src" / "sustainkit" / "materiality" / "data" / "example" / "csv"


def _iros():
    return pd.DataFrame([
        dict(iro_id="I1", topic_id="A", iro_type="impact", description="x", impact_type="actual_negative",
             scale=4, scope=4, irremediability=4, time_horizon="short", value_chain="own_operations"),
        dict(iro_id="I2", topic_id="A", iro_type="impact", description="y", impact_type="potential_negative",
             scale=5, scope=5, irremediability=5, impact_likelihood=0.2, time_horizon="long", value_chain="upstream"),
        dict(iro_id="R1", topic_id="A", iro_type="risk", description="z", fin_magnitude=4, fin_likelihood=0.5,
             time_horizon="medium", value_chain="own_operations"),
        dict(iro_id="I3", topic_id="B", iro_type="impact", description="hr", impact_type="potential_negative",
             scale=5, scope=4, irremediability=5, impact_likelihood=0.1, human_rights="yes",
             time_horizon="short", value_chain="downstream"),
    ])


def test_validation_lists_every_problem():
    bad = pd.DataFrame([
        dict(iro_id="X", topic_id="A", iro_type="threat", description="d"),
        dict(iro_id="X", topic_id="Z", iro_type="impact", description="d", impact_type="potential_negative",
             scale=7, scope=2),
        dict(iro_id="Y", topic_id="A", iro_type="risk", description="d", fin_magnitude=3, time_horizon="soon"),
    ])
    rep = validate_iros(bad, topic_ids=["A", "B"])
    text = "\n".join(rep.errors)
    for needle in ("not one of", "outside [1, 5]", "needs irremediability", "needs impact_likelihood",
                   "needs fin_likelihood", "'soon'", "duplicate iro_id 'X'", "topic_id 'Z' not in"):
        assert needle in text, needle
    with pytest.raises(ValidationError):
        score_iros(bad)


def test_iro_scores_reuse_esrs_rules():
    sc = score_iros(_iros()).set_index("iro_id")
    assert sc.loc["I1", "impact_score"] == pytest.approx(4.0)          # actual: likelihood 1
    assert sc.loc["I2", "impact_score"] == pytest.approx(1.0)          # 5 x 0.2
    assert sc.loc["R1", "financial_score"] == pytest.approx(2.0)
    assert np.isnan(sc.loc["R1", "impact_score"]) and np.isnan(sc.loc["I1", "financial_score"])
    # potential negative human-rights impact: severity precedence (likelihood ignored)
    assert sc.loc["I3", "impact_score"] == pytest.approx((5 + 4 + 5) / 3)


def test_rollup_max_mean_and_coverage():
    sc = score_iros(_iros())
    mx = rollup(sc, "max").set_index("topic_id")
    mn = rollup(sc, "mean").set_index("topic_id")
    assert mx.loc["A", "impact_assessed"] == pytest.approx(4.0)
    assert mn.loc["A", "impact_assessed"] == pytest.approx(2.5)
    assert mx.loc["A", "impact_driver"] == "I1" and mx.loc["A", "financial_driver"] == "R1"
    assert mx.loc["A", "value_chain"] == "own_operations;upstream"
    assert mx.loc["A", "time_horizon"] == "long;medium;short"
    assert np.isnan(mx.loc["B", "financial_assessed"])               # missing, not zero
    assert mx.loc["B", "incomplete"] == "no risk or opportunity assessed"
    with pytest.raises(ValueError):
        rollup(sc, "median")


def test_topics_from_iros_fallback_and_score_integration(topics):
    data = MaterialityData(normalise_topics(topics))
    sc = score_iros(_iros())
    a = topics_from_iros(data, sc, fallback="topic").set_index("topic_id")
    assert a.loc["A", "assessment_source"] == "impact:iro financial:iro"
    assert a.loc["B", "assessment_source"] == "impact:iro financial:topic"
    assert a.loc["C", "incomplete"] == "no IROs in the register"
    none = topics_from_iros(data, sc, fallback="none").set_index("topic_id")
    assert np.isnan(none.loc["C", "impact_assessed"])
    base = score(data).set_index("topic_id")
    new = score(data, assessed=a.reset_index()).set_index("topic_id")
    assert new.loc["A", "impact_assessed"] == pytest.approx(4.0)
    assert new.loc["C", "impact_score"] == pytest.approx(base.loc["C", "impact_score"])
    assert new.loc["A", "n_impacts"] == 2


def test_example_register_results():
    data = load_csv_dir(EX)
    iros = load_iros(EX / "iros.csv")
    rep = validate_iros(iros, data.topics.topic_id)
    assert rep.ok and len(iros) == 35
    sc = score_iros(iros)
    with_iros = score(data, assessed=topics_from_iros(data, sc))
    cmp = compare(score(data), with_iros)
    assert int(cmp.material_topic.sum()) == 6 and int(cmp.material_iro.sum()) == 8
    assert set(cmp[cmp.changed].topic_id) == {"S4-SAF", "E2-SOC"}
    assert list(cmp[cmp.material_iro_not_material_topic].topic_id) == ["S4-PRI"]
    md = to_markdown(sc, cmp, "max")
    assert "S4-SAF" in md and "no IROs in the register" in md


def test_cli_iros(tmp_path, capsys):
    from sustainkit.materiality.cli import main
    assert main(["iro-example", str(tmp_path / "ex")]) == 0
    out = tmp_path / "out"
    out.mkdir()
    rc = main(["iros", str(tmp_path / "ex"), str(tmp_path / "ex" / "iros.csv"), "--chart", str(out / "c.png"),
               "--iro-csv", str(out / "i.csv"), "--compare-csv", str(out / "cmp.csv"),
               "--iro-markdown", str(out / "i.md"), "--rollup", "mean"])
    assert rc == 0
    for f in ("c.png", "i.csv", "cmp.csv", "i.md"):
        assert (out / f).stat().st_size > 0
    bad = tmp_path / "bad.csv"
    pd.DataFrame([dict(iro_id="1", topic_id="NOPE", iro_type="risk", description="d",
                       fin_magnitude=3, fin_likelihood=0.5)]).to_csv(bad, index=False)
    assert main(["iros", str(tmp_path / "ex"), str(bad)]) == 2
