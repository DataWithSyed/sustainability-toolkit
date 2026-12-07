"""v0.13.0: Monte-Carlo sensitivity of the materiality classification."""
import numpy as np
import pandas as pd
import pytest

from sustainkit.materiality import ScoringConfig, score
from sustainkit.materiality.cli import main
from sustainkit.materiality.io import MaterialityData, load_example
from sustainkit.materiality.schema import normalise_topics
from sustainkit.materiality import sensitivity as S


def _data(rows):
    return MaterialityData(normalise_topics(pd.DataFrame(rows)))


def _row(tid, scale, scope, irr, mag, flik, itype="actual_negative", ilik=None):
    return dict(topic_id=tid, topic=f"Topic {tid}", esrs="E1", impact_type=itype, scale=scale, scope=scope,
                irremediability=irr, impact_likelihood=ilik, fin_magnitude=mag, fin_likelihood=flik)


def test_no_shock_reproduces_the_deterministic_classification():
    d = load_example()
    cfg = S.SensitivityConfig(n_draws=5, rating_delta=0, perturb_survey=False, perturb_thresholds=False,
                              perturb_blends=False)
    r = S.run(d, config=cfg)
    base = score(d).set_index("topic_id")["material"]
    got = r["topics"].set_index("topic_id")["p_material"]
    assert set(got.unique()) <= {0.0, 1.0}
    assert (got.astype(bool) == base.reindex(got.index)).all()
    assert (r["topics"]["p_crosses"] == 0).all() and r["n_fragile"] == 0
    assert r["n_accepted"] == 5 and r["n_rejected"] == 0


def test_far_from_threshold_is_stable_and_on_threshold_is_fragile():
    d = _data([_row("HIGH", 5, 5, 5, 5, 1.0), _row("LOW", 1, 1, 1, 1, 0.1), _row("EDGE", 3, 3, 3, 1, 0.1)])
    r = S.run(d, config=S.SensitivityConfig(n_draws=400, seed=1))
    p = r["topics"].set_index("topic_id")["p_material"]
    assert p["HIGH"] == 1.0 and p["LOW"] == 0.0
    assert 0.3 < p["EDGE"] < 0.9  # severity 3.0 sits exactly on the baseline threshold
    assert r["topics"].set_index("topic_id").loc["EDGE", "fragile"]
    # fragile topics are listed first
    assert r["topics"].iloc[0]["topic_id"] == "EDGE"


def test_threshold_channel_alone_matches_uniform_probability():
    # impact score exactly 3.0, financial 1 x 0.1: material iff impact threshold <= 3.0
    d = _data([_row("EDGE", 3, 3, 3, 1, 0.1)])
    cfg = S.SensitivityConfig(n_draws=2000, seed=3, rating_delta=0, perturb_survey=False, perturb_blends=False,
                              threshold_lo=2.0, threshold_hi=4.0)
    p = S.run(d, config=cfg)["topics"]["p_material"].iloc[0]
    assert p == pytest.approx(0.5, abs=0.04)  # P(U(2,4) <= 3) = 0.5
    se = S.run(d, config=cfg)["topics"]["p_material_se"].iloc[0]
    assert se == pytest.approx(np.sqrt(p * (1 - p) / 2000), rel=1e-9)


def test_shocks_respect_ranges_and_seed_is_reproducible():
    rng = np.random.default_rng(0)
    s = pd.Series([1.0, 5.0, np.nan, 3.0] * 50)
    out = S._shock_numeric(s, rng, 2, 1.0, 5.0)
    assert out.min() >= 1.0 and out.max() <= 5.0 and out.isna().sum() == s.isna().sum()
    d = load_example()
    a = S.run(d, config=S.SensitivityConfig(n_draws=30, seed=7))["topics"]
    b = S.run(d, config=S.SensitivityConfig(n_draws=30, seed=7))["topics"]
    pd.testing.assert_frame_equal(a, b)
    with pytest.raises(ValueError):
        S.SensitivityConfig(threshold_lo=4, threshold_hi=3)
    with pytest.raises(ValueError):
        S.SensitivityConfig(rating_delta=-1)


def test_drivers_attribute_fragility_to_the_right_channel():
    d = _data([_row("EDGE", 3, 3, 3, 1, 0.1), _row("HIGH", 5, 5, 5, 5, 1.0)])
    cfg = S.SensitivityConfig(n_draws=300, seed=2, threshold_lo=2.0, threshold_hi=4.0)
    dr = S.drivers(d, config=cfg).set_index("topic_id")
    assert list(dr.columns) == ["p_ratings", "p_survey", "p_thresholds", "p_blends"]
    assert dr.loc["HIGH"].min() == 1.0
    # no survey -> survey and blend channels leave the baseline (material) untouched
    assert dr.loc["EDGE", "p_survey"] == 1.0 and dr.loc["EDGE", "p_blends"] == 1.0
    assert 0.3 < dr.loc["EDGE", "p_thresholds"] < 0.7
    assert dr.loc["EDGE", "p_ratings"] < 1.0


def test_cli_and_markdown(tmp_path):
    from sustainkit.materiality.io import example_path
    csv, md, png = tmp_path / "s.csv", tmp_path / "s.md", tmp_path / "s.png"
    rc = main(["sensitivity", str(example_path()), "--draws", "20", "--csv", str(csv), "--markdown", str(md),
               "--out", str(png)])
    assert rc == 0 and csv.exists() and png.stat().st_size > 1000
    t = pd.read_csv(csv)
    assert {"topic_id", "p_material", "p_crosses", "fragile"} <= set(t.columns) and len(t) == 19
    text = md.read_text()
    assert "sensitivity screen" in text and "tool choices" in text and "20 accepted" in text
