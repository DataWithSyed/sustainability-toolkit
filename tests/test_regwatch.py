import pandas as pd
import pytest

from sustainkit.cli import main as cli_main
from sustainkit.regwatch import (
    RuleError,
    WatchlistError,
    check,
    enterprise_size,
    evaluate,
    load_profile,
    load_watchlist,
    occurrences,
    recurrence_years,
    rule_keys,
    validate_watchlist,
)
from sustainkit.regwatch.cli import example_paths
from sustainkit.regwatch.plot import plot_timeline
from sustainkit.regwatch.watchlist import _fold

AS_OF = "2026-12-05"


@pytest.fixture(scope="module")
def res():
    wl, prof = example_paths()
    return check(load_watchlist(wl), load_profile(prof), as_of=AS_OF)


def _wl(**kw):
    base = {"item_id": "A", "regulation": "Reg", "obligation": "Do it", "due_date": "2027-01-31"}
    base.update(kw)
    return pd.DataFrame([base])


def test_rules_three_valued_and_safe():
    p = {"employees": 438.0, "turnover_eur_m": 66.5, "size": "large", "flag": False}
    assert evaluate("employees > 1000 and turnover_eur_m > 450", p) is False
    assert evaluate("employees >= 250", p) is True
    assert evaluate("size in ['large', 'medium']", p) is True
    assert evaluate("150 <= employees <= 449", p) is True
    assert evaluate("missing_key and employees > 1", p) is None          # unknown, never silently False
    assert evaluate("missing_key and size == 'small'", p) is False       # Kleene: False and unknown = False
    assert evaluate("missing_key or employees > 1", p) is True           # True or unknown = True
    assert evaluate("not flag", p) is True and evaluate("not missing_key", p) is None
    assert evaluate("", p) is True
    assert rule_keys("a > 1 or b in ['x'] and not true") == {"a", "b"}
    for bad in ("__import__('os').system('x')", "employees + 1 > 2", "employees.real > 1", "lambda: 1", "a >"):
        with pytest.raises(RuleError):
            evaluate(bad, p)


def test_enterprise_size_and_profile_loading(tmp_path):
    # Directive 2013/34/EU Art. 3 limits (Delegated Directive (EU) 2023/2775): two of three not exceeded
    assert enterprise_size(41.0, 66.5, 438) == "large"
    assert enterprise_size(20.0, 60.0, 200) == "medium"   # only turnover exceeds the medium limit
    assert enterprise_size(6.0, 12.0, 40) == "medium"     # default small limits 5 / 10
    assert enterprise_size(6.0, 12.0, 40, small_limits=(7.5, 15.0)) == "small"
    assert enterprise_size(0.3, 0.5, 5) == "micro"
    with pytest.raises(ValueError):
        enterprise_size(1, 1, 1, small_limits=(8.0, 15.0))
    f = tmp_path / "p.csv"
    f.write_text("key,value\nemployees,120\nturnover_eur_m,20\nbalance_sheet_eur_m,9\nlisted,yes\nnote,\n")
    prof = load_profile(f)
    assert prof["employees"] == 120.0 and prof["listed"] is True and prof["note"] is None
    assert prof["enterprise_size"] == "medium" and prof["_enterprise_size_derived"]
    with pytest.raises(ValueError):
        load_profile({"enterprise_size": "huge"})


def test_recurrence_and_occurrences():
    assert [recurrence_years(v) for v in ("", "none", "annual", "triennial", "2y")] == [0, 0, 1, 3, 2]
    with pytest.raises(ValueError):
        recurrence_years("monthly")
    occ = occurrences(pd.Timestamp("2024-02-29").date(), 1, pd.Timestamp("2026-03-01").date())
    assert [str(d) for d in occ] == ["2024-02-29", "2025-02-28", "2026-02-28"]


def test_validation_lists_every_problem():
    df = pd.concat([_wl(), _wl(due_date="31/12/2027", recurrence="weekly", status="maybe", applies_if="a +",
                              lead_days="ten", source_url="eur-lex")], ignore_index=True)
    probs = validate_watchlist(df)
    text = "\n".join(probs)
    for needle in ("duplicate item_id", "not a date", "unknown recurrence", "status 'maybe'", "cannot parse rule",
                   "lead_days", "source_url"):
        assert needle in text
    with pytest.raises(WatchlistError):
        check(df, {}, as_of=AS_OF)
    assert validate_watchlist(pd.DataFrame({"item_id": ["x"]}))[0].startswith("missing required column")


def test_states_overdue_done_recurring_and_stale():
    prof = {"employees": 300.0}
    df = pd.concat([
        _wl(item_id="one_off_past", due_date="2026-11-01"),
        _wl(item_id="one_off_done", due_date="2026-11-01", status="done"),
        _wl(item_id="soon", due_date="2027-01-31", lead_days="90"),
        _wl(item_id="later", due_date="2027-06-30"),
        _wl(item_id="rec_covered", due_date="2025-06-07", recurrence="annual", last_done="2026-05-20"),
        _wl(item_id="rec_missed", due_date="2025-06-07", recurrence="annual", last_done="2025-06-01"),
        _wl(item_id="na", applies_if="employees > 1000"),
        _wl(item_id="unk", applies_if="sector == 'textiles'", due_date="2026-07-19"),
        _wl(item_id="manual_na", status="not_applicable"),
    ], ignore_index=True)
    df["verified_on"] = "2026-12-01"
    df.loc[df["item_id"] == "later", "verified_on"] = "2025-01-01"
    r = check(df, prof, as_of=AS_OF)
    st = dict(zip(r.table["item_id"], r.table["state"]))
    assert st == {"one_off_past": "overdue", "one_off_done": "done", "soon": "due_soon", "later": "upcoming",
                  "rec_covered": "upcoming", "rec_missed": "overdue", "na": "not_applicable",
                  "unk": "applicability_unknown", "manual_na": "not_applicable"}
    nd = dict(zip(r.table["item_id"], r.table["next_due"].astype(str)))
    assert nd["rec_covered"] == "2027-06-07" and nd["rec_missed"] == "2026-06-07"
    assert r.missing_profile_keys() == ["sector"]
    w = "\n".join(r.warnings)
    assert "later: source last verified" in w and "unk: applicability unknown and the date" in w


def test_example_watchlist_results(res):
    st = dict(zip(res.table["item_id"], res.table["state"]))
    assert st == {"W01": "not_applicable", "W02": "done", "W03": "upcoming", "W04": "due_soon",
                  "W05": "not_applicable", "W06": "upcoming", "W07": "not_applicable", "W08": "not_applicable",
                  "W09": "applicability_unknown", "W10": "not_applicable", "INT01": "overdue"}
    assert res.profile["enterprise_size"] == "large"
    days = dict(zip(res.table["item_id"], res.table["days_to_due"]))
    assert (days["W04"], days["W06"], days["W03"]) == (25, 184, 299)
    assert res.missing_profile_keys() == ["sells_apparel_footwear"]
    assert (res.table.loc[res.table["item_id"] != "INT01", "source_url"] != "").all()
    up = res.upcoming(2)
    assert list(up["item_id"][:4]) == ["INT01", "W04", "W06", "W03"]
    assert up.loc[up["item_id"] == "INT01", "state"].tolist() == ["overdue", "upcoming", "upcoming"]


def test_ics_export_is_rfc5545_shaped(res, tmp_path):
    text = res.to_ics(tmp_path / "w.ics")
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    raw_lines = text.split("\r\n")[:-1]
    assert all(len(line.encode("utf-8")) <= 75 for line in raw_lines)
    unfolded = text.replace("\r\n ", "")
    assert unfolded.count("BEGIN:VEVENT") == 5  # INT01, W03, W04, W06 + W09 (unknown, flagged)
    assert "RRULE:FREQ=YEARLY;INTERVAL=1" in unfolded and "TRIGGER:-P120D" in unfolded
    assert "DTSTART;VALUE=DATE:20261230" in unfolded and "[check applicability]" in unfolded
    assert "\\;" in unfolded  # TEXT escaping of ';' in the CBAM source reference
    only = res.to_ics(include_unknown=False).replace("\r\n ", "")
    assert only.count("BEGIN:VEVENT") == 4
    assert _fold("é" * 60).split("\r\n ")[0].encode("utf-8").__len__() <= 75


def test_cli_and_chart(tmp_path, res):
    assert cli_main(["regwatch", "example", str(tmp_path / "ex")]) == 0
    out = tmp_path / "out"
    rc = cli_main(["regwatch", "check", str(tmp_path / "ex" / "watchlist.csv"), "--profile",
                   str(tmp_path / "ex" / "profile.csv"), "--as-of", AS_OF, "--markdown", str(out / "w.md"),
                   "--ics", str(out / "w.ics"), "--csv", str(out / "w.csv"), "--chart", str(out / "w.png")])
    assert rc == 0 and (out / "w.png").stat().st_size > 1000
    md = (out / "w.md").read_text()
    assert "Not legal advice" in md and "sells_apparel_footwear" in md
    bad = tmp_path / "bad.csv"
    bad.write_text("item_id,regulation,obligation,due_date\nA,R,O,someday\n")
    assert cli_main(["regwatch", "check", str(bad)]) == 2
    assert plot_timeline(res, tmp_path / "t.png").exists()
