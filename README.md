# sustainability-toolkit (`sustainkit`)

**An open-source Python toolkit for sustainability management: double
materiality, GHG accounting, stakeholder mapping, KPI data logs and targets, energy baselines and saving measures, a risk register and, step by step, the rest of a company's
sustainability workflow, from data in Excel or CSV to charts and report tables.**

Most sustainability work still lives in disconnected spreadsheets: a
materiality sheet here, an emissions calculator there, a KPI log, a
checklist, a regulatory watchlist. `sustainkit` puts these into one tested
Python package with one CLI. Every rule is written down, every number can be
traced to an input row and a cited source, and the same inputs give the same
outputs every year.

| Double materiality matrix | Scope 1 and 2 inventory |
|---|---|
| ![Double materiality matrix, fictional example](assets/example_matrix.png) | ![GHG breakdown, fictional example](assets/ghg_example_breakdown.png) |

*Both charts use the bundled **fictional** example company ("Example
Manufacturing Co." does not exist). Only the GHG emission factors are real.*

## Modules

| Module | Status | What it does |
|---|---|---|
| [`materiality`](docs/MATERIALITY.md) | **available** (v0.1; IRO register v0.7; sensitivity v0.13) | Double materiality (ESRS 1 impact + financial), stakeholder survey weighting, thresholds, matrix PNG + interactive HTML, classic two-axis sheets; [IRO register](docs/MATERIALITY_IRO.md) (impacts, risks, opportunities with value chain and time horizon) rolled up to topics, coverage gaps and survey-blend conflicts flagged; [Monte-Carlo sensitivity](docs/MATERIALITY_SENSITIVITY.md): P(material) per topic under rating, survey, threshold and blend shocks, fragile topics and their drivers |
| [`ghg`](docs/GHG.md) | **available** (v0.2; Scope 3 v0.5) | Scope 1 and 2 inventory with the UK Government 2025 conversion factors (970 factors bundled), CO2/CH4/N2O split, location- and market-based Scope 2, biogenic CO2 kept outside the scopes; [Scope 3](docs/GHG_SCOPE3.md) categories 3 (WTT + T&D from the Scope 1-2 inventory), 6 (business travel, hotels) and 7 (commuting survey, homeworking) with 967 UK 2025 Scope 3 factors, flight radiative forcing as a memo item |
| [`stakeholders`](docs/STAKEHOLDERS.md) | **available** (v0.3) | Stakeholder register with validation, influence x interest map and strategies, ESRS 1 affected/user categories, engagement plan (overdue / due soon), group weights for the materiality survey |
| [`kpis`](docs/KPIS.md) | **available** (v0.4; targets v0.9) | KPI library (24 E/S/G indicators with ESRS disclosure-requirement and GRI references), multi-year data log (long or wide), validation, derived intensities, year-on-year change with gap and data-check flags, charts; [targets and trajectories](docs/KPIS_TARGETS.md) (linear / constant-rate pathways, on/off track, progress, required rate, OLS trend projection, SBTi cross-sector absolute-reduction screen, ESRS E1 para 34(d) 2030 check) |
| [`checklists`](docs/CHECKLISTS.md) | **available** (v0.6) | Generic checklist engine: yes / partial / no / n/a answers with evidence, owners and due dates, weighted completeness and scores (unanswered = 0, evidence-backed), critical gaps, overdue actions, prioritised gap list, section chart; circular-economy starter checklist citing ESRS E5, ESPR Art. 5 and the waste hierarchy |
| [`energy`](docs/ENERGY.md) | **available** (v0.8) | Monthly energy baseline by degree days and production (OLS, ASHRAE Guideline 14 CV(RMSE) / net-bias checks), avoided energy in a reporting period (IPMVP Option C), saving-measure appraisal (simple and discounted payback, NPV, IRR), abatement cost per t CO2e with the `ghg` factors, marginal abatement cost curve, interaction warnings |
| [`risk`](docs/RISK.md) | **available** (v0.10) | Sustainability risk register: likelihood x impact scoring (inherent and residual), configurable rating bands and risk appetite, ISO 31000 treatment options, review status, inherent vs current heatmaps, PESTLE trend table, TCFD transition/physical types, score-tie flags (Cox 2008), hand-off of risks to the materiality IRO register |
| [`water`](docs/WATER.md) | **available** (v0.14) | Site water balance (withdrawal by GRI 303 source, discharge, consumption, storage, losses) with a closure check, ESRS E3-4 totals (consumption, areas at water risk via user-supplied WRI Aqueduct categories, recycled, stored), intensity per EUR m net revenue and per unit, freshwater and measured shares, chart |
| [`circularity`](docs/CIRCULARITY.md) | **available** (v0.17) | Circular-economy self-assessment by life-cycle stage on a 0-4 scale: 22 criteria in five stages (design, sourcing, production, use, end of life) mapped to ESRS E5-1..E5-5 and ISO 59004:2024 / ISO 59020:2024, unassessed = incomplete with coverage %, per-criterion / per-stage targets, ranked priority gaps, JSON/CSV/Markdown, stage chart |
| [`impact`](docs/IMPACT.md) | **available** (v0.20) | Environmental impact screening: aspects and impacts register of inputs and outputs, significance = severity x likelihood x extent (tool-choice criteria), bands, legal-compliance override, incomplete ratings left unscored, category summary, inputs/outputs inventory by unit, ranked improvement priorities, aspect chart |
| [`supplychain`](docs/SUPPLYCHAIN.md) | **available** (v0.18) | Supplier register and risk screening: country governance risk from the World Bank Worldwide Governance Indicators 2024 (CC BY 4.0), user-supplied sector risk, audit result and code-of-conduct status, weighted composite 0-100, risk bands, unknown = left out with coverage and incomplete status, spend exposure by band and country, follow-up priorities, supplier chart |
| [`social`](docs/SOCIAL.md) | **available** (v0.16) | Human-rights due-diligence checklist: 24 criteria in six pillars following the OECD Due Diligence Guidance (2018) steps and the UN Guiding Principles (2011), mapped to ESRS S1-S4; yes/partial/no, unanswered = incomplete with coverage %, red flags and critical gaps, JSON/CSV/Markdown, pillar chart |
| [`governance`](docs/GOVERNANCE.md) | **available** (v0.15) | ESG governance maturity self-assessment on a 0-4 scale: 21 criteria in six dimensions mapped to ESRS 2 GOV-1..GOV-5 and ESRS G1, dimension and overall scores with bands, unassessed = incomplete, n/a excluded, evidence warnings, gaps to target, radar chart |
| [`actions`](docs/ACTIONS.md) | **available** (v0.19) | Action plan / initiative tracker aligned with ESRS 2 MDR-A: status, owners, overdue / at-risk / blocked flags, time horizons per ESRS 1 para 77, CapEx/OpEx budget vs actual, impact delivery, record completeness, ranked attention list, timeline chart |
| [`regwatch`](docs/REGWATCH.md) | **available** (v0.11) | Regulatory watchlist: one row per obligation with a citation and `verified_on` date, applicability rules over a company profile with three-valued logic (missing data = unknown, never "does not apply"), EU size class (Directive 2013/34/EU Art. 3), overdue / due soon / upcoming status, recurring deadlines, `.ics` reminders (RFC 5545), timeline chart |
| [`disclosure`](docs/DISCLOSURE.md) | **available** (v0.12) | ESRS disclosure-requirement index (all 104 DRs of ESRS Set 1, Delegated Regulation (EU) 2023/2772) with applicability from the material topical standards (ESRS 1 paras 29-30; can read a `materiality` result), DR status register with validation, completeness by standard, prioritised gap list, content index with locations, KPI cross-reference, chart; GRI content index still planned |
| `reporting` | planned | Word / PDF / Excel / slide export |
| `app` | planned | Streamlit app over all modules |

`sustainkit modules` prints this list from the installed version. The
planned order is in [ROADMAP.md](ROADMAP.md); see
[docs/MODULE_MAP.md](docs/MODULE_MAP.md) for how the modules cover a typical
sustainability-management workbook.

## Install

```bash
pip install "sustainkit[interactive] @ git+https://github.com/DataWithSyed/sustainability-toolkit.git"
```

From a clone:

```bash
git clone https://github.com/DataWithSyed/sustainability-toolkit.git
cd sustainability-toolkit
pip install -e ".[dev]"
pytest
```

Python 3.10+. Core dependencies: pandas, numpy, matplotlib, openpyxl. Plotly is optional (`[interactive]`).

## Quickstart

### GHG inventory (Scope 1 and 2)

```bash
sustainkit ghg example activities.csv          # fictional example activity data
sustainkit ghg factors natural gas             # search the factor table
sustainkit ghg calc activities.csv --markdown ghg.md --csv ghg_rows.csv --chart ghg.png
```

An activity file is one row per activity: `activity, quantity, unit`, plus
optional `site, period, level1, level2, level4, variant, market_factor, note`.

```csv
site,activity,quantity,unit,level2,variant,market_factor
Plant North,Natural gas,1200000,kWh (Gross CV),,,
Plant North,Electricity: UK,2100,MWh,,,0
Fleet,Medium car,85000,km,Cars (by size),Diesel,
```

Fictional example result (factor values are the published 2025 ones):

| Item | t CO2e |
|---|---|
| Scope 1 | 392.36 |
| Scope 2 (location-based) | 486.75 |
| Scope 2 (market-based) | incomplete: one site has no contractual factor |
| Scope 1 + 2 (location-based) | 879.11 |
| Biogenic CO2 (outside of scopes) | 69.61 |

```python
import pandas as pd
from sustainkit.ghg import calculate, load_factors
from sustainkit.ghg.plot import plot_breakdown

inv = calculate(pd.read_csv("activities.csv"), load_factors())
print(inv.summary())          # Scope 1, Scope 2 location/market, biogenic
print(inv.by("site"))         # t CO2e by site and scope
print(inv.gases())            # CO2 / CH4 / N2O split
plot_breakdown(inv, "ghg.png", by="level2")
```

### Scope 3: fuel and energy upstream, business travel, commuting

```bash
sustainkit ghg scope3-example ex     # fictional trips, commuting survey and activities
sustainkit ghg scope3 --trips ex/trips.csv --commuting ex/commuting_survey.csv \
    --homeworking-hours 41250 --inventory ex/activities.csv --chart scope3.png
```

Category 3 is derived from the Scope 1-2 activity file (well-to-tank and T&D
factors matched to each fuel and electricity row); categories 6 and 7 come from
trip rows or a commuting survey (employees x one-way km x 2 x office days).
Flight factors already include the 8 % great-circle uplift; radiative forcing
is shown as a memo item, not in the totals. Fictional example (2025): category 3
263.31 t, category 6 18.09 t, category 7 491.74 t, total 773.14 t CO2e (memo:
flights with RF 10.10 t vs 6.68 t without). Method: [docs/GHG_SCOPE3.md](docs/GHG_SCOPE3.md).

![Scope 1, 2 and 3, fictional example](assets/ghg_scope3_example.png)

### KPI data log (year-on-year)

```bash
sustainkit kpis example kpi_log.csv          # fictional 2022-2025 data log
sustainkit kpis report kpi_log.csv --markdown kpis.md --chart kpis.png
```

One row per KPI and year (`kpi_id, year, value`, optional `site, unit, source`) or one column per year.
The report validates the log, computes derived intensities (GHG and energy per EUR m revenue, injury
rate per 1 000 000 hours), year-on-year change (percentage points for shares), gaps and "check data"
flags. Fictional example: GHG intensity 13.22 t CO2e per EUR m in 2025 (-10.1 %), water consumption
incomplete (no 2023 value), hazardous waste flagged in 2024 (+59 %).

![KPI chart, fictional example](assets/kpis_example_chart.png)

### KPI targets and trajectories

```bash
sustainkit kpis targets-example ex                    # fictional data log + target register
sustainkit kpis targets ex/kpi_log.csv ex/targets.csv --markdown targets.md --chart targets.png
```

A target row names a KPI (or a `+` sum such as `ghg_scope1_t+ghg_scope2_lb_t`), base year, target year
and `target_value` or `change_pct`, with an optional `linear` / `compound` pathway, `direction` and
`framework` (`sbti_aca_s12`). Each target gets the pathway value for every year, on/off track, progress,
the annual change still needed and an OLS trend projection. Fictional example (10 targets): 6 on track,
3 off track, 1 incomplete (no base-year value); Scope 1 + 2 at 879.1 t vs 887.7 t on the -42 % by 2030
path (passes the SBTi cross-sector screen at 5.25 %/yr); TRIR is on track now but its trend misses the
2027 target. Method and caveats: [docs/KPIS_TARGETS.md](docs/KPIS_TARGETS.md).

![KPI targets, fictional example](assets/kpis_targets_example.png)

### Checklists (status, evidence, gaps)

```bash
sustainkit checklists templates                       # bundled starter checklists
sustainkit checklists example ce                      # circular-economy template + fictional answers
sustainkit checklists score ce/circular_economy.csv ce/circular_economy_responses.csv \
    --as-of 2026-11-29 --markdown checklist.md --gaps gaps.csv --chart checklist.png
```

A checklist is `item_id, section, requirement` (optional `weight, critical, evidence_required,
reference`); answers are `item_id, status` (yes / partial / no / n/a, blank = unanswered) with optional
`evidence, owner, due_date`. The headline score counts unanswered items as 0, and a second score
withholds credit for claims without evidence. Fictional example (23-item circular-economy starter):
score 59.7 %, evidence-backed 53.2 %, completeness 93.5 %, 13 gaps of which 2 critical and 2 overdue.
Method: [docs/CHECKLISTS.md](docs/CHECKLISTS.md).

![Checklist sections, fictional example](assets/checklists_example_sections.png)

### Risk register and PESTLE trends

```bash
sustainkit risk example risks.csv                 # fictional example register
sustainkit risk assess risks.csv --markdown risk.md --heatmap heatmap.png --pestle-chart pestle.png --iros risk_iros.csv
```

Scores likelihood x impact before and after treatment, flags risks above the appetite (and risks
accepted above it), shows review status, a PESTLE trend table and score ties, and writes risks as
financial IRO rows for `sustainkit materiality iros`. See [docs/RISK.md](docs/RISK.md).

![Risk heatmap, fictional example](assets/risk_example_heatmap.png)

### Regulatory watchlist

```bash
sustainkit regwatch example regwatch_example/        # cited example watchlist + FICTIONAL profile
sustainkit regwatch check regwatch_example/watchlist.csv --profile regwatch_example/profile.csv \
    --markdown watch.md --ics deadlines.ics --chart timeline.png
```

Tests each obligation's applicability rule against a company profile (a missing value gives
"unknown", not "does not apply"), computes the next due date of one-off and recurring obligations,
flags overdue / due soon items and stale sources, and exports calendar reminders. The example
cites real EU acts (CSRD after Omnibus I, CBAM, EUDR, Pay Transparency, ESPR), checked on 2026-12-05.
Not legal advice. See [docs/REGWATCH.md](docs/REGWATCH.md).

![Regulatory deadline timeline, example](assets/regwatch_example_timeline.png)

### ESRS disclosure index and completeness

```bash
sustainkit disclosure example disclosure_example/     # FICTIONAL DR status register
sustainkit disclosure index disclosure_example/status.csv --material E1,S1,S2,E5 \
    --markdown disclosure.md --gaps gaps.csv --chart completeness.png
```

Joins a DR status register to the bundled index of the 104 ESRS Set 1 Disclosure Requirements and
works out which are required: ESRS 2 and the topical IRO-1 DRs always, other topical DRs only for
material standards. Reports completeness per standard, a gap list (mandatory-irrespective DRs first),
the list of DRs reported with their location, and consistency warnings. Fictional example: 53 of 65
required DRs reported (81.5 %), 5 partial, 2 phase-in omissions, 5 open. The revised ESRS of Delegated
Regulation (EU) 2026/1563 (from FY 2027) are not bundled yet. See [docs/DISCLOSURE.md](docs/DISCLOSURE.md).

![ESRS DR completeness, fictional example](assets/disclosure_example_completeness.png)

### Stakeholder map and survey weights

```bash
sustainkit stakeholders example stakeholders.csv     # fictional example register
sustainkit stakeholders map stakeholders.csv --as-of 2026-11-26 --chart map.png --markdown map.md --weights weights.csv
```

A register is one row per stakeholder: `stakeholder, group, influence, interest`, plus optional
`category` (affected / user / both, ESRS 1 para 22), `owner, channel, last_engaged, frequency_days, notes`.
The command classifies each stakeholder (Manage closely / Keep satisfied / Keep informed / Monitor),
flags overdue engagement and writes `weights.csv` for the materiality survey.
Fictional example: 7 / 2 / 5 / 1 stakeholders per quadrant, 10 of 15 overdue as of 2026-11-26.

![Stakeholder map, fictional example](assets/stakeholders_example_map.png)

### Double materiality

```bash
sustainkit materiality example assessment.xlsx
sustainkit materiality build assessment.xlsx --out matrix.png --html matrix.html --csv scores.csv
```

```python
from sustainkit import materiality as mm
from sustainkit.materiality.plot import plot_matrix

scored = mm.score(mm.load("assessment.xlsx"), mm.ScoringConfig(impact_threshold=3.0))
plot_matrix(scored, "matrix.png")
```

IRO register (0.7.0): assess each impact, risk and opportunity on its own row and roll them up
to the topics (`max` by default, a tool choice; see [docs/MATERIALITY_IRO.md](docs/MATERIALITY_IRO.md)):

```bash
sustainkit materiality iro-example iro_example
sustainkit materiality iros iro_example iro_example/iros.csv --chart iro_chart.png --iro-markdown iro.md --out matrix.png
```

Fictional example: 35 IROs on 16 topics; material topics 6 -> 8 with the IRO roll-up (product safety and
substances of concern change quadrant), one topic with a material IRO pulled below the threshold by the
survey blend is flagged, and five topics with incomplete IRO coverage are listed.

![IRO strip chart, fictional example](assets/materiality_iro_example.png)

Sensitivity (0.13.0): how often does each topic stay material when ratings, survey answers,
thresholds and the survey blend move? See [docs/MATERIALITY_SENSITIVITY.md](docs/MATERIALITY_SENSITIVITY.md).
The shock ranges are tool choices, so this is a screen, not an inference:

```bash
sustainkit materiality sensitivity assessment.xlsx --draws 1000 --drivers --csv sens.csv --out sens.png
```

Fictional example (1,000 draws): 7 of 19 topics are fragile (0.1 ≤ P(material) ≤ 0.9). The training topic,
material at baseline by 0.02 points, has P = 0.54. Physical climate risk, not material at baseline, has
P = 0.43.

![P(material), fictional example](assets/materiality_sensitivity_example.png)

Upgrading from `materiality-matrix` 0.1? `import materiality` and the
`materiality` command still work and point to `sustainkit.materiality`.

### Water balance and ESRS E3-4

```bash
sustainkit water example water_example          # fictional example: flows, sites, revenue
sustainkit water balance water_example/flows.csv --sites water_example/sites.csv --revenue water_example/revenue.csv --markdown water.md --chart water.png
```

Consumption = withdrawal - discharge (GRI 303-5), split into areas at water risk, recycled and stored water, and m3 per EUR m net revenue (ESRS E3-4). Each site's balance is checked against storage change and reported losses. Fictional example: 25,800 m3 consumed in 2025 (15,300 m3 in a high-stress area), 291.5 m3 per EUR m. One site's balance misses 13.1 % and is flagged. See [docs/WATER.md](docs/WATER.md).

![Water balance, fictional example](assets/water_example_balance.png)

### Governance maturity

```bash
sustainkit governance example governance_example   # fictional example assessment
sustainkit governance score governance_example/assessment.csv --markdown gov.md --chart radar.png
```

Self-assessment on a 0-4 scale over 21 criteria grouped by ESRS 2 GOV-1..GOV-5 and ESRS G1. Blank levels are incomplete, not zero. Fictional example: overall 48.3 / 100 (defined); weakest dimension incentive schemes (GOV-3, 16.7), strongest business conduct (G1, 75.0). See [docs/GOVERNANCE.md](docs/GOVERNANCE.md).

![Governance radar, fictional example](assets/governance_example_radar.png)

### Human-rights due diligence

```bash
sustainkit social example social_example   # fictional example assessment
sustainkit social hrdd social_example/hrdd_assessment.csv --markdown hrdd.md --json hrdd.json --chart hrdd.png
```

24 criteria in the six OECD due-diligence steps (UNGP 16-24, 29-31; ESRS S1-S4). Unanswered items are incomplete, not zero. Fictional example: 39.0 / 100 but band incomplete (tracking pillar 33 % answered), 2 red flags, 1 critical gap. See [docs/SOCIAL.md](docs/SOCIAL.md).

![HRDD pillar chart, fictional example](assets/social_hrdd_example_pillars.png)

### Circular economy by life-cycle stage

```bash
sustainkit supplychain example supplychain_example   # fictional supplier register
sustainkit supplychain screen supplychain_example/supplier_register.csv --markdown sc.md --chart sc.png
sustainkit circularity example circularity_example   # fictional example assessment
sustainkit circularity score circularity_example/assessment.csv --markdown circ.md --json circ.json --chart circ.png
```

22 criteria in five life-cycle stages mapped to ESRS E5-1..E5-5 and ISO 59004 / ISO 59020, scored 0-4 against a target per criterion or stage. Blank levels are incomplete, not zero. Fictional example: overall 40.5 / 100 (defined), coverage 86 %; weakest stage end of life (EOL, mean level 0.50, 50 % assessed), top gap EOL-1 take-back scheme. See [docs/CIRCULARITY.md](docs/CIRCULARITY.md).

![Circularity stage chart, fictional example](assets/circularity_example_stages.png)

### Action plan / initiative tracker

```
sustainkit actions example actions_example   # fictional action plan
sustainkit actions track actions_example/action_plan.csv --as-of 2026-12-25 --period-end 2025-12-31 --markdown actions.md --chart actions.png
```

Tracks sustainability actions as of a status date: overdue, at-risk and blocked actions, ESRS 1 time horizons, CapEx/OpEx budget vs actual, impact delivery and missing fields (never filled in). Fictional example: 12 actions, 4 overdue, 5 at risk, 4 incomplete records, CapEx budget 1,407,000 EUR vs 830,000 EUR spent; the attention list is led by A08 (overdue and on hold). See [docs/ACTIONS.md](docs/ACTIONS.md).

![Action plan tracker, fictional example](assets/actions_example_timeline.png)

### Environmental impact screening (v0.20)

```bash
sustainkit impact example impact_example     # fictional aspects register
sustainkit impact screen impact_example/aspects_register.csv --markdown impact.md --chart impact.png
```

Screens environmental aspects recorded as inputs or outputs: significance = severity x likelihood x extent, significant at a score of 18 or more, or when a legal requirement is not confirmed compliant. Missing ratings stay incomplete, never 0. Fictional example: 20 aspects (7 inputs, 13 outputs), 11 significant (1 by legal override), 1 incomplete. See [docs/IMPACT.md](docs/IMPACT.md).

![Environmental impact screening, fictional example](assets/impact_example_aspects.png)

### Energy baseline, saving measures, MACC

```bash
sustainkit energy example --out energy_example          # FICTIONAL Plant North meter data + 7 measures
sustainkit energy baseline meter.csv --site "Plant North" --carrier natural_gas --variables hdd \
    --baseline-end 2024-12 --report-start 2025-01 --chart baseline.png
sustainkit energy appraise measures.csv --prices electricity=0.22,natural_gas=0.055 --chart macc.png
```

Monthly `site, carrier, period, kwh` + drivers (`hdd`, `production_units`, ...) give an OLS baseline with
ASHRAE Guideline 14 fit statistics and avoided energy for a reporting period; a measure register with
`saving_<carrier>_kwh` columns gives payback, NPV, IRR and EUR per t CO2e (UK 2025 factors from `ghg`).
Fictional example: gas baseline R2 0.993, CV(RMSE) 3.8 %, 2025 avoided 126,001 kWh (8.9 %); 5 of 7
measures NPV-positive, 149.3 t CO2e/yr at negative cost, heat pump 730 EUR/t. Method: [docs/ENERGY.md](docs/ENERGY.md).

![MACC, fictional example](assets/energy_example_macc.png)

## Principles

- **Sourced or labelled.** Factors and rules cite real documents with year
  and version. Where a standard leaves a choice open (scales, thresholds),
  the docs say it is a choice of this tool.
- **Honest gaps.** If something can't be computed from the inputs (e.g. a
  market-based Scope 2 total without contractual factors), it is reported as
  incomplete, not filled with a guess.
- **Fictional examples only.** Example companies and numbers are invented
  and labelled as such.
- **Not advice.** The toolkit supports assessments and inventories; it is not
  legal, assurance or verification advice.

## Sources

- UK Government GHG Conversion Factors for Company Reporting 2025, flat file v1 (DESNZ), Open Government Licence v3.0. <https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2025>
- WRI/WBCSD, *The Greenhouse Gas Protocol: A Corporate Accounting and Reporting Standard*, revised edition (2004).
- WRI, *GHG Protocol Scope 2 Guidance* (2015).
- WRI/WBCSD, *Corporate Value Chain (Scope 3) Accounting and Reporting Standard* (2011) and *Technical Guidance for Calculating Scope 3 Emissions* v1.0 (2013).
- Commission Delegated Regulation (EU) 2023/2772 (ESRS Set 1), ESRS 1. <https://eur-lex.europa.eu/eli/reg_del/2023/2772/oj>
- Directive (EU) 2022/2464 (CSRD). <https://eur-lex.europa.eu/eli/dir/2022/2464/oj>
- EFRAG, *IG 1: Materiality Assessment Implementation Guidance* (2024).
- GRI 3: Material Topics 2021.
- EFRAG Knowledge Hub, simplified ESRS 1 (version labelled 2026-09-21 Official Journal; Omnibus I Directive (EU) 2026/470). <https://knowledgehub.efrag.org/eng/interactive/simplified-esrs/esrs-1/2026-09-21-official-journal>

- ASHRAE Guideline 14-2014, *Measurement of Energy, Demand, and Water Savings* (baseline criteria as quoted in Granderson & Price, LBNL-6962E, 2013); EVO, *IPMVP Core Concepts* (2022); CIBSE TM41:2006, *Degree-days: theory and application* (energy module).

- GRI Standards: GRI 2 (2021), 205 (2016), 302 (2016), 303 (2018), 305 (2016), 306 (2020), 403 (2018), 404 (2016), 405 (2016) (KPI library references).

- Mendelow, A. L. (1981). Environmental Scanning: The Impact of the Stakeholder Concept. *Proceedings of the Second International Conference on Information Systems (ICIS 1981)*. <https://aisel.aisnet.org/icis1981/20/> (origin of the power grid; the influence x interest variant is a later textbook adaptation).

Module-level method notes: [docs/MATERIALITY.md](docs/MATERIALITY.md), [docs/MATERIALITY_SENSITIVITY.md](docs/MATERIALITY_SENSITIVITY.md), [docs/GHG.md](docs/GHG.md), [docs/GHG_SCOPE3.md](docs/GHG_SCOPE3.md), [docs/STAKEHOLDERS.md](docs/STAKEHOLDERS.md), [docs/KPIS.md](docs/KPIS.md), [docs/ENERGY.md](docs/ENERGY.md).

## Contributing

Issues and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
A CI workflow example is in [docs/ci-example.yml](docs/ci-example.yml).
New features land regularly; see [CHANGELOG.md](CHANGELOG.md).

## License

MIT, see [LICENSE](LICENSE). The bundled UK emission factors are
Crown copyright, reused under the Open Government Licence v3.0.
