import json

import pandas as pd
import pytest

from sustainkit.actions import ActionsDataError, derive_horizon, load_actions, track
from sustainkit.actions.cli import example_dir
from sustainkit.cli import main

PLAN = example_dir() / "action_plan.csv"
AS_OF = "2026-12-25"
PERIOD_END = "2025-12-31"

BASE = {"action_id": "X1", "title": "Test action", "topic": "Climate change", "esrs_reference": "E1-3",
        "pillar": "", "owner": "Owner", "status": "in progress", "start_date": "2026-01-01",
        "due_date": "2026-12-31", "completion_date": "", "time_horizon": "", "scope": "Site",
        "capex_budget_eur": "100", "opex_budget_eur": "10", "capex_actual_eur": "50", "opex_actual_eur": "5",
        "kpi": "k", "impact_unit": "MWh/yr", "expected_impact": "10", "achieved_impact": "4",
        "progress_pct": "40", "dependencies": "", "linked_risk_ids": "", "linked_target_ids": "",
        "remedy": "no", "verification": "report", "notes": "FICTIONAL test row"}


def _write(tmp_path, rows, name="plan.csv"):
    df = pd.DataFrame([{**BASE, **r} for r in rows])
    p = tmp_path / name
    df.to_csv(p, index=False)
    return p


def _one(tmp_path, as_of=AS_OF, period_end=PERIOD_END, **kw):
    res = track(load_actions(_write(tmp_path, [kw])), as_of, period_end=period_end)
    return res, res.actions.iloc[0]


@pytest.fixture(scope="module")
def example():
    return track(load_actions(PLAN), AS_OF, period_end=PERIOD_END, company="Example Manufacturing Co. (FICTIONAL)")


def test_example_summary(example):
    s = example.summary
    assert s["n_actions"] == 12
    assert s["status_counts"] == {"planned": 3, "in progress": 5, "on hold": 1, "completed": 2, "cancelled": 0,
                                  "(incomplete)": 1}
    assert s["overdue_ids"] == ["A02", "A03", "A04", "A08"]
    assert s["at_risk_ids"] == ["A05", "A06", "A08", "A09", "A12"]
    assert s["n_blocked"] == 0 and s["n_completed_late"] == 1
    assert s["n_incomplete"] == 4 and s["completeness"] == pytest.approx(0.9166667, abs=1e-6)
    assert s["horizon_counts"] == {"short": 8, "medium": 3, "long": 1, "(incomplete)": 0}
    assert s["capex_budget_eur"] == 1407000 and s["opex_budget_eur"] == 163000
    assert s["capex_actual_eur"] == 830000 and s["opex_actual_eur"] == 89000
    assert s["capex_variance_eur"] == -125000 and s["opex_variance_eur"] == -43000
    assert s["mean_progress_open_pct"] == pytest.approx(41.25)
    assert s["n_remedy_actions"] == 1


def test_example_attention_and_gaps(example):
    att = example.attention
    assert list(att.action_id[:3]) == ["A08", "A06", "A04"]
    assert att.iloc[0].attention_score == pytest.approx(90.0)
    a = example.actions.set_index("action_id")
    assert a.loc["A08", "days_overdue"] == 55 and a.loc["A04", "days_overdue"] == 86
    assert a.loc["A08", "missing_fields"] == "budget;verification"
    assert a.loc["A11", "missing_fields"] == "owner;scope;progress;verification"
    assert a.loc["A12", "missing_fields"] == "status;progress"
    assert a.loc["A12", "status"] == ""  # blank status is not guessed
    assert bool(a.loc["A07", "completed_late"])
    assert a.loc["A04", "pillar_effective"] == "E" and a.loc["A04", "pillar_basis"] == "derived from esrs_reference"
    assert set(example.attention.action_id).isdisjoint({"A01", "A07"})


def test_example_impact_by_unit(example):
    imp = example.impact_by_unit.set_index("impact_unit")
    assert imp.loc["MWh/yr", "delivery_ratio"] == pytest.approx(565 / 660)
    assert imp.loc["m3/yr", "delivery_ratio"] == pytest.approx(9500 / 18000)
    assert pd.isna(imp.loc["t/yr", "delivery_ratio"])


def test_horizon_esrs1_para77():
    pe = pd.Timestamp("2025-12-31")
    assert derive_horizon(pd.Timestamp("2026-12-31"), pe) == "short"
    assert derive_horizon(pd.Timestamp("2027-01-01"), pe) == "medium"
    assert derive_horizon(pd.Timestamp("2030-12-31"), pe) == "medium"
    assert derive_horizon(pd.Timestamp("2031-01-01"), pe) == "long"
    assert derive_horizon(pd.NaT, pe) == ""
    assert derive_horizon(pd.Timestamp("2027-01-01"), None) == ""


def test_given_horizon_kept_and_no_period_end_warns(tmp_path):
    _, r = _one(tmp_path, time_horizon="long-term")
    assert r.horizon == "long" and r.horizon_basis == "given"
    res = track(load_actions(_write(tmp_path, [{}])), AS_OF)
    assert res.actions.iloc[0].horizon == ""
    assert any("no period_end" in w for w in res.warnings)


def test_overdue_only_for_open_actions(tmp_path):
    _, r = _one(tmp_path, status="completed", completion_date="2027-01-15", due_date="2026-12-01")
    assert not r.overdue and r.completed_late and r.attention_score == 0
    _, r = _one(tmp_path, status="cancelled", due_date="2026-01-01")
    assert not r.overdue
    _, r = _one(tmp_path, due_date=AS_OF)
    assert not r.overdue  # due on the status date is not yet overdue


def test_due_soon_and_behind_schedule(tmp_path):
    _, r = _one(tmp_path, due_date="2027-01-10", progress_pct="90", start_date="2026-12-01")
    assert r.at_risk and "due in 16 d" in r["flags"]
    _, r = _one(tmp_path, due_date="2027-12-31", start_date="2026-01-01", progress_pct="10")
    assert r.at_risk and "behind schedule" in r["flags"]
    _, r = _one(tmp_path, due_date="2027-12-31", start_date="2026-01-01", progress_pct="60")
    assert not r.at_risk


def test_dependencies_block_and_cycles_warn(tmp_path):
    p = _write(tmp_path, [{"action_id": "X1", "status": "in progress"},
                          {"action_id": "X2", "dependencies": "X1;X9"},
                          {"action_id": "X3", "status": "completed", "dependencies": "X1"}])
    res = track(load_actions(p), AS_OF, period_end=PERIOD_END)
    a = res.actions.set_index("action_id")
    assert bool(a.loc["X2", "blocked"]) and a.loc["X2", "open_dependencies"] == "X1"
    assert not a.loc["X3", "blocked"]  # closed actions are not blocked
    assert any("unknown action id" in w for w in res.warnings)
    p = _write(tmp_path, [{"action_id": "X1", "dependencies": "X2"}, {"action_id": "X2", "dependencies": "X1"}])
    res = track(load_actions(p), AS_OF)
    assert any("circular" in w for w in res.warnings)


def test_blank_values_stay_incomplete(tmp_path):
    _, r = _one(tmp_path, capex_budget_eur="", opex_budget_eur="", progress_pct="", expected_impact="")
    assert pd.isna(r.budget_total_eur) and pd.isna(r.progress_effective_pct)
    assert "budget" in r.missing_fields and "progress" in r.missing_fields
    assert r.record_status == "incomplete"
    _, r = _one(tmp_path, status="completed", progress_pct="")
    assert r.progress_effective_pct == 100 and r.progress_basis == "completed status"


def test_budget_variance_needs_both(tmp_path):
    _, r = _one(tmp_path, capex_actual_eur="")
    assert pd.isna(r.budget_variance_eur) and pd.isna(r.spend_ratio)
    _, r = _one(tmp_path)
    assert r.budget_variance_eur == pytest.approx(-55)


@pytest.mark.parametrize("bad,msg", [
    ({"status": "maybe"}, "unknown status"),
    ({"due_date": "31/12/2026"}, "not a YYYY-MM-DD"),
    ({"progress_pct": "120"}, "progress_pct"),
    ({"capex_budget_eur": "-5"}, "negative"),
    ({"remedy": "perhaps"}, "remedy"),
    ({"start_date": "2027-06-01", "due_date": "2026-01-01"}, "due_date before start_date"),
    ({"dependencies": "X1"}, "depends on itself"),
    ({"time_horizon": "soon"}, "unknown time_horizon"),
    ({"opex_actual_eur": "abc"}, "not numeric"),
])
def test_validation_problems(tmp_path, bad, msg):
    with pytest.raises(ActionsDataError, match=msg):
        load_actions(_write(tmp_path, [bad]))


def test_validation_lists_all_problems(tmp_path):
    p = _write(tmp_path, [{"action_id": "X1"}, {"action_id": "X1", "status": "maybe", "progress_pct": "150"}])
    with pytest.raises(ActionsDataError) as e:
        load_actions(p)
    text = str(e.value)
    assert "duplicate action_id" in text and "unknown status" in text and "progress_pct" in text


def test_options_checked(tmp_path):
    df = load_actions(_write(tmp_path, [{}]))
    with pytest.raises(ActionsDataError, match="as_of"):
        track(df, None)
    with pytest.raises(ActionsDataError, match="unknown attention weight"):
        track(df, AS_OF, weights={"nope": 1})
    with pytest.raises(ActionsDataError, match="not found"):
        load_actions(tmp_path / "missing.csv")


def test_outputs_and_chart(tmp_path, example):
    d = example.to_dict()
    json.dumps(d, default=str)
    md = example.to_markdown()
    assert "FICTIONAL" in md and "MDR-A" in md and "A08" in md
    from sustainkit.actions.plot import plot_actions
    out = plot_actions(example, tmp_path / "chart.png")
    assert out.stat().st_size > 10000


def test_cli(tmp_path, capsys):
    rc = main(["actions", "track", str(PLAN), "--as-of", AS_OF, "--period-end", PERIOD_END,
               "--company", "Example Manufacturing Co. (FICTIONAL)", "--json", str(tmp_path / "o.json"),
               "--markdown", str(tmp_path / "o.md"), "--csv", str(tmp_path / "o.csv"),
               "--attention-csv", str(tmp_path / "att.csv"), "--summary-csv", str(tmp_path / "sum.csv"),
               "--chart", str(tmp_path / "c.png")])
    assert rc == 0
    data = json.loads((tmp_path / "o.json").read_text())
    assert data["summary"]["n_overdue"] == 4
    assert (tmp_path / "c.png").exists()
    assert main(["actions", "example", str(tmp_path / "ex")]) == 0
    assert (tmp_path / "ex" / "action_plan.csv").exists()
    assert main(["actions", "track", str(tmp_path / "nope.csv"), "--as-of", AS_OF]) == 2
    assert "not found" in capsys.readouterr().err


def test_modules_registry_lists_actions():
    from sustainkit.modules import MODULES
    assert dict((n, s) for n, s, _ in MODULES)["actions"] == "available"
