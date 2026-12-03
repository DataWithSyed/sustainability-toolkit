# kpis: targets and trajectories (v0.9.0)

`sustainkit.kpis.targets` checks KPI targets against the multi-year data log of
[`sustainkit kpis`](KPIS.md): for every target it draws a pathway from the base year to the target
year, compares each reported year with it, and says how much change is still needed.

```bash
sustainkit kpis targets-example ex                    # FICTIONAL kpi_log.csv + targets.csv
sustainkit kpis targets ex/kpi_log.csv ex/targets.csv \
    --markdown targets.md --csv targets.csv --trajectory trajectory.csv --chart targets.png
```

```python
from sustainkit.kpis import build_report, load_log, load_targets, assess_targets, plot_targets

rep = build_report(load_log("kpi_log.csv"))
tr = assess_targets(rep, load_targets("targets.csv"))
tr.targets, tr.trajectory, tr.checks, tr.incomplete
```

## Target register

| Column | Required | Meaning |
|---|---|---|
| `target_id` | yes | unique id |
| `kpi_id` | yes | a library KPI, or a `+` sum of additive KPIs with the same unit (`ghg_scope1_t+ghg_scope2_lb_t`) |
| `base_year`, `target_year` | yes | calendar years, target after base |
| `target_value` **or** `change_pct` | one of them | absolute target value, or change from the base value in % (for share KPIs: in percentage points) |
| `base_value` | no | overrides / fills the base value from the log (warning if it differs by more than 0.5 %) |
| `pathway` | no | `linear` (default) or `compound` |
| `direction` | no | `lower_better` / `higher_better`; required for KPIs that are neutral in the library |
| `framework` | no | `sbti_aca_s12` runs the SBTi screen below |
| `site` | no | defaults to "All sites" when the log has sites, else "Entity" |

Derived ratio KPIs (GHG intensity, energy intensity, TRIR) can carry targets; their values come from
the data-log report. Validation lists every problem at once (unknown KPIs, bad years, both or neither
of target value / change, duplicate ids, mixed units in a sum, unknown pathway or framework).

## Method (tool choices are marked)

* **Pathway** (tool choice): `linear` moves in equal absolute steps; `compound` at a constant annual
  rate (needs positive values). Share KPIs (%) always use linear steps in percentage points. After
  the target year the pathway stays at the target.
* **On track** (tool choice): the actual value is at or better than the pathway value of that year,
  "better" meaning the library direction (or the register `direction`). A target whose latest value
  already beats the target value is **target met**.
* **Progress** = (latest - base) / (target - base); shown next to the share of time elapsed.
* **Required per year**: from the latest value to the target, as %/yr (constant rate) or pp/yr for shares.
* **Trend projection** (tool choice): ordinary least squares through all actual values from base to
  latest year (at least 3 points) extended to the target year. A trend is not a forecast; it says
  whether continuing the past rate of change would be enough.
* **Incomplete, never guessed**: no base value (log gap and no `base_value`) -> not assessed; years
  without values are listed; a `+` sum is only formed for years where every part is reported.

## Framework screens

* **SBTi cross-sector absolute reduction** (`framework = sbti_aca_s12`). The SBTi Corporate Manual
  (TVT-INF-002, version 2.1, April 2023, p. 16; the document is now marked "retired" on the SBTi site)
  describes the minimum ambition for scope 1 and 2 targets under this approach: a 4.2 % linear annual
  reduction for base years of 2020 or earlier; for later base years the ambition is ratcheted so that
  the target still reaches at least 42 % below the base year by 2030, i.e. 42 % / (2030 - base year)
  per year. The screen compares the target's linear annual reduction, (1 - target / base) / years,
  with that minimum. It is **a screen only**: SBTi validation has further criteria (scope coverage,
  timeframe C13, base-year rules, the SBTi Corporate Near-Term Criteria V5.2 of March 2024 and any
  later revision), which are not checked.
* **ESRS E1 para 34(d)** (Delegated Regulation (EU) 2023/2772, ESRS Set 1): GHG emission reduction
  targets "shall at least include target values for the year 2030 and, if available, for the year
  2050". The report states whether any GHG target in the register has 2030 as its target year. Para
  34(c) and AR 25 (base-year representativeness, recent base year) are not checked automatically; the
  simplified ESRS were not checked.

## Fictional example

`targets.csv` belongs to the fictional "Example Manufacturing Co." (all values invented), on the same
2022-2025 data log as `sustainkit kpis example`. Results ([full table](../assets/kpis_targets_example_summary.md)):

| Target | Latest (2025) | Pathway 2025 | Status | Still needed | OLS trend at target year |
|---|---|---|---|---|---|
| T01 Scope 1 + 2 (LB) -42 % by 2030 from 1,053.6 t | 879.1 t | 887.7 t | on track (SBTi screen pass, 5.25 %/yr) | -7.0 %/yr | 580.0 t (meets) |
| T02 GHG intensity -55 % by 2030 (compound) | 13.22 t/EUR m | 13.37 | on track | -9.3 %/yr | 5.17 (meets) |
| T03 Energy -20 % by 2030 (compound) | 4,380 MWh | 4,461 | on track | -2.4 %/yr | 3,652 (meets) |
| T04 Renewable share 60 % by 2030 | 34.5 % | 33.8 % | on track | +5.10 pp/yr | 64.2 % (meets) |
| T05 Water withdrawal -15 % by 2027 | 19,100 m3 | 19,474 | on track | -2.4 %/yr | 17,495 (meets) |
| T06 Water consumption -10 % by 2027 (base 2023) | - | - | **incomplete** (no 2023 value) | - | - |
| T07 Waste diverted 80 % by 2028 | 70.2 % | 70.5 % | off track | +3.27 pp/yr | 78.5 % (misses) |
| T08 Women in management 40 % by 2028 | 27.3 % | 31.1 % | off track | +4.23 pp/yr | 31.8 % (misses) |
| T09 TRIR 4.0 by 2027 | 6.84 | 7.62 | on track | -23.5 %/yr | 4.10 (misses) |
| T10 Training 24 h by 2026 | 17.4 h | 21.6 h | off track | +37.9 %/yr | 19.2 h (misses) |

T09 shows why the trend matters next to the on-track test: the injury rate is under the pathway in
2025 after a good year, but the four-year trend does not reach the target.

![KPI targets, fictional example](../assets/kpis_targets_example.png)

## Limitations

* No interim milestones inside one target (enter them as separate targets), no sector pathways
  (SBTi sectoral decarbonisation approach), no scope 3 or FLAG screens, no intensity-convergence method.
* The trend is a straight line through few annual points; it carries no uncertainty band.
* No restatement / base-year recalculation handling (GHG Protocol chapter 5): change the register
  `base_value` and keep a note.
* Framework screens reproduce published rules as quoted above; they do not replace a validation or an
  assurance engagement.
