# Actions: action plan / initiative tracker

`sustainkit actions track` reads an action register (one row per sustainability action or initiative) and evaluates it **as of an explicit status date**. It reports status, overdue, at-risk and blocked actions, time horizons, CapEx and OpEx budget against actual spend, impact delivery, record completeness and a ranked attention list, and draws a timeline chart. It is a management tracker, not a disclosure, assurance or legal opinion.

## Sources

- Commission Delegated Regulation (EU) 2023/2772, **ESRS 2, Minimum Disclosure Requirement - Actions MDR-A - Actions and resources in relation to material sustainability matters**, paras 66-69 and AR 22-23. The register columns follow the content MDR-A asks for:
  - para 68(a) list of key actions taken and planned and their expected outcomes: `title`, `expected_impact`
  - para 68(b) scope of the key actions: `scope`
  - para 68(c) time horizons under which each key action is to be completed: `time_horizon`, `due_date`
  - para 68(d) remedy actions: `remedy`
  - para 68(e) progress of actions disclosed in prior periods: `status`, `progress_pct`, `achieved_impact`
  - para 69 and AR 23 resources, split into CapEx and OpEx, current and future: `capex_*`, `opex_*`
- Same Regulation, **ESRS 1 para 77**, time horizons counted from the end of the reporting period: short-term = the reporting period (one year by default), medium-term = from the end of the short-term horizon up to 5 years, long-term = more than 5 years.
- MDR-A and ESRS 1 do not define a tracker format, statuses, an overdue rule, a progress measure or a priority score. Those are **tool choices** and are listed below.

## Register columns

| Column | Meaning |
|---|---|
| `action_id`, `title` | unique id and title (required) |
| `topic`, `esrs_reference` | sustainability topic and ESRS disclosure reference, e.g. `E1-3` |
| `pillar` | `E`, `S`, `G` or `cross-cutting`; blank = derived from the first letter of `esrs_reference` (ESRS 2 = cross-cutting) |
| `owner` | responsible person or function |
| `status` | `planned`, `in progress`, `on hold`, `completed`, `cancelled` (aliases such as `ongoing`, `paused`, `done` accepted); blank = missing |
| `start_date`, `due_date`, `completion_date` | `YYYY-MM-DD` |
| `time_horizon` | `short`, `medium`, `long`; blank = derived from `due_date` and `--period-end` |
| `scope` | coverage (sites, value chain, geographies, stakeholders) |
| `capex_budget_eur`, `opex_budget_eur`, `capex_actual_eur`, `opex_actual_eur` | resources planned and spent, EUR, >= 0 |
| `kpi`, `impact_unit`, `expected_impact`, `achieved_impact` | expected outcome and result so far, in the action's own unit |
| `progress_pct` | reported progress 0-100 |
| `dependencies` | action ids this action depends on, separated by `;` |
| `linked_risk_ids`, `linked_target_ids` | references to the risk register and targets (kept, not evaluated) |
| `remedy` | yes/no: action provides or supports remedy (MDR-A para 68(d)) |
| `verification` | evidence or source of the reported progress |
| `notes` | free text |

All problems are listed together: blank or duplicate ids, blank titles, unknown status / horizon / pillar values, dates not in `YYYY-MM-DD`, non-numeric or negative amounts, progress outside 0-100, remedy not yes/no, a due date before the start date, and an action that depends on itself. Dependencies on unknown ids and circular dependencies are reported as warnings.

## Rules (tool choices unless marked otherwise)

- **Status date.** `--as-of` is required; the tracker never uses today's date implicitly, so a run can be reproduced.
- **Overdue**: open action (planned, in progress, on hold, or blank status) whose due date is before the status date. An action due on the status date is not yet overdue. Completed and cancelled actions are never overdue; a completed action whose completion date is after its due date is flagged *completed late*.
- **At risk**: an open action that is not overdue and is either due within `--due-soon-days` (default 90) with progress below 100 %, behind schedule, or on hold.
- **Behind schedule**: progress is more than 10 percentage points below the share of time elapsed between start and due date.
- **Blocked**: an open action with at least one dependency that is not completed or cancelled.
- **Progress**: the reported `progress_pct`; a completed action without reported progress counts as 100 % (basis recorded in `progress_basis`). Otherwise blank progress stays blank.
- **Time horizon**: the given `time_horizon`, otherwise derived from `due_date` and `--period-end` per ESRS 1 para 77 (`--short-months`, default 12). Without `--period-end` no horizon is derived and a warning is printed.
- **Completeness**: nine tracked fields (owner, topic or ESRS reference, status, due date or horizon, scope, budget, expected impact, progress, verification). Missing fields are listed in `missing_fields`; nothing is filled in. An action with any missing field is *incomplete*.
- **Budgets**: totals sum the reported values. A variance (actual - budget) is only computed where both budget and actual are reported for that cost type; blank actuals are not treated as zero spend.
- **Impact delivery**: `achieved_impact / expected_impact` per action, and summed only within the same `impact_unit` over actions that report both. The ratio is as reported: for indicators where a lower value is better (for example injury cases), read it together with the KPI definition.
- **Attention score** (open actions only; completed and cancelled = 0): overdue 40, at risk 25, on hold 15, blocked 15, behind schedule 10, incomplete record 10, plus up to 10 x (budget / largest budget). Change with `--weights overdue=50,at_risk=20`. The score ranks follow-up; it is not a measure of sustainability impact.

## Outputs

- `--csv`: every action with derived columns (horizon, progress, days to due, flags, missing fields, completeness, variances, attention score)
- `--attention-csv`: ranked attention list of open actions
- `--summary-csv`: counts, budgets and mean progress by status, topic and time horizon
- `--json`, `--markdown`: full result
- `--chart`: timeline by status with progress and completion markers, budget vs actual by pillar, impact delivery ratio per action

## Fictional example

`src/sustainkit/actions/data/example/action_plan.csv` is the action plan of **Example Manufacturing Co.**, a fictional company. All actions, owners, dates, budgets and impacts are invented. Status date 2026-12-25, reporting period end 2025-12-31. Some fields are blank on purpose (A08 budget, A11 owner and scope, A12 status).

```bash
sustainkit actions example actions_example
sustainkit actions track actions_example/action_plan.csv --as-of 2026-12-25 --period-end 2025-12-31 \
    --company "Example Manufacturing Co. (FICTIONAL)" --markdown actions.md --chart actions.png
```

Results:

- 12 actions: 3 planned, 5 in progress, 1 on hold, 2 completed, 1 with blank status.
- 4 overdue: A04 (86 days), A08 (55), A03 (25), A02 (10). 5 at risk: A05, A06, A08, A09, A12. None blocked; A07 completed late.
- Time horizons (derived from due dates): 8 short, 3 medium, 1 long.
- 4 actions incomplete (A06, A08, A11, A12); 91.7 % of tracked fields filled.
- CapEx budget 1,407,000 EUR, actual 830,000 EUR; OpEx budget 163,000 EUR, actual 89,000 EUR. Variance over the 8 actions with both budget and actual: CapEx -125,000 EUR, OpEx -43,000 EUR.
- Mean progress of open actions 41.2 %. One remedy action (A08).
- Attention list led by A08 (score 90.0: overdue, on hold, no budget), then A06 (47.1) and A04 (46.4).
- Impact delivery where both values are reported: energy 565 of 660 MWh/yr (85.6 %), water 9,500 of 18,000 m3/yr (52.8 %).

![Action plan tracker, fictional example](../assets/actions_example_timeline.png)

Files: [assets/actions_example_summary.md](../assets/actions_example_summary.md), [assets/actions_example_actions.csv](../assets/actions_example_actions.csv).

## Limitations and open items

- Progress is self-reported; the tracker does not verify it beyond recording the `verification` field.
- Linked risks and targets are carried through but not yet cross-checked against the `risk` and `kpis` modules.
- No period-over-period comparison of progress yet (MDR-A para 68(e) across reporting periods).
