# Changelog

## 0.20.0 - 2026-12-26

- **New `sustainkit.impact`**: environmental impact screening (backlog 17; ROADMAP 29).
  - Aspects and impacts register (CSV/Excel) of inputs and outputs with validation listing all problems; aspect categories with aliases; normal / abnormal / emergency operating conditions; actual / potential.
  - Significance = severity x likelihood x extent (each 1-5, half steps), a tool choice (ISO 14001:2015 clause 6.1.2 requires significance criteria but prescribes no formula). Bands low / medium / high / very high.
  - Significant if score >= threshold (default 18) or a legal / permit requirement is not confirmed compliant (legal override, `--no-legal-override` to switch off).
  - Blank extent treated as 1 and flagged; missing severity or likelihood = incomplete, listed and never scored as 0.
  - Category summary, inputs / outputs inventory summed by flow type, category and unit (units never converted), ranked improvement priorities, warnings (unknown legal compliance, significant aspects without improvement).
  - CSV / JSON / Markdown export, aspect chart, CLI `sustainkit impact screen | categories | example`.
  - FICTIONAL example (Example Manufacturing Co., Plant North, 20 aspects): 7 inputs, 13 outputs; 19 scored, 1 incomplete; 11 significant (1 by legal override); bands 1 low / 8 medium / 7 high / 3 very high; mean score 26.4; top priority E03 CO2 from furnace flue gas (100).
- docs/IMPACT.md, assets/impact_example_{aspects.png,aspects.csv,summary.md}. 14 new tests.

## 0.19.0 - 2026-12-25

- **New `sustainkit.actions`**: action plan / initiative tracker (backlog 16; ROADMAP 34).
  - Action register loader (CSV/Excel) with validation listing all problems; statuses planned / in progress / on hold / completed / cancelled with aliases.
  - Evaluation as of a required `--as-of` date: overdue, at risk (due within 90 days, behind schedule, on hold), blocked by open dependencies, completed late; circular and unknown dependencies reported.
  - Time horizons per ESRS 1 para 77 from `--period-end`; pillar derived from the ESRS reference when blank.
  - Fields follow ESRS 2 MDR-A para 68-69 and AR 23 content (actions, scope, horizons, remedy, progress, CapEx/OpEx). Statuses, flags and the attention score are tool choices.
  - CapEx/OpEx budget vs actual with variances only where both are reported; impact delivery per action and by unit; nine-field completeness with missing fields listed, never filled in; ranked attention list.
  - CSV / JSON / Markdown export, timeline chart, CLI `sustainkit actions track | example`.
  - FICTIONAL example (Example Manufacturing Co., 12 actions, as of 2026-12-25): 4 overdue, 5 at risk, 4 incomplete, 91.7 % of tracked fields filled; horizons 8 short / 3 medium / 1 long; CapEx budget 1,407,000 EUR, actual 830,000 EUR; top attention A08 (90.0).
- docs/ACTIONS.md, assets/actions_example_{timeline.png,actions.csv,summary.md}. 24 new tests.

## 0.18.0 - 2026-12-24

- **New `sustainkit.supplychain`**: supplier register and risk screening (backlog 15; ROADMAP 32).
  - Country risk from the World Bank *Worldwide Governance Indicators*, 2025 revision, year 2024 (CC BY 4.0; 215 economies, six dimensions, bundled extract `wgi_2024.csv` with source and checksum in `data/SOURCES.md`): 100 - mean of the available governance scores, dimensions selectable with `--wgi-dims`.
  - Plus user-supplied sector risk (0-100), last audit result (pass/minor/major/fail) and code-of-conduct status (signed/requested/refused); weighted mean over known dimensions (default 0.40/0.20/0.25/0.15, tool choice, `--weights`).
  - Unknown dimensions left out, never 0; coverage = known weight share; below `--min-coverage` (50 %) = incomplete; nothing known = unscreened; countries missing from WGI reported as warnings.
  - Bands low/medium/high/very high, priorities (priority/review/monitor/routine/collect data), spend share by band, spend-weighted risk, country summary.
  - CSV / JSON / Markdown export, supplier risk chart, CLI `sustainkit supplychain screen | countries | example`.
  - FICTIONAL example (Example Manufacturing Co., 14 suppliers): 13 screened, 1 unscreened; 4 low, 4 medium, 4 high, 1 very high; 34.1 % of spend with high/very high suppliers; 3 critical suppliers high/very high; spend-weighted risk 36.5.
- docs/SUPPLYCHAIN.md, assets/supplychain_example_{suppliers.png,suppliers.csv,summary.md}. 9 new tests.

## 0.17.0 - 2026-12-20

- **New `sustainkit.circularity`**: circular-economy self-assessment scoring by life-cycle stage (ROADMAP 28).
  - Bundled catalogue of 22 criteria in five stages (DES design and material selection, SRC sourcing and circular inputs, PRD production and resource efficiency, USE use phase and lifetime extension, EOL end of life and recovery), each mapped to ESRS E5-1..E5-5 (Del. Reg. (EU) 2023/2772) and to ISO 59004:2024 or ISO 59020:2024 at standard level; paraphrased criteria, mapping and scoring are tool choices; custom catalogue via `--criteria`.
  - 0-4 scale in half steps (as `governance`); blank or missing = unassessed (incomplete, excluded, never 0); `n/a` excluded; coverage % per stage, stages below `--min-coverage` (50 %) and then the overall band reported as incomplete.
  - Target per criterion (`target` column), per stage (`--stage-targets`) or default (`--target 3`); gap to target, priority = gap x weight, ranked gap list; evidence warnings; validation listing all problems.
  - JSON / CSV (stages, criteria, gaps) / Markdown export, horizontal stage chart (current mean level vs target, incomplete stages greyed), CLI `sustainkit circularity score | criteria | example`.
  - FICTIONAL example: 40.5 / 100 (defined), coverage 86 %, EOL 12.5 (50 % assessed), top gap EOL-1.
- docs/CIRCULARITY.md, assets/circularity_example_{stages.png,stages.csv,summary.md}. 16 new tests (202 passed).

## 0.16.0 - 2026-12-19

- **New `sustainkit.social`**: human-rights due-diligence (HRDD) checklist scoring (ROADMAP 30).
  - Bundled checklist of 24 criteria (8 critical) in six pillars following the six steps of the OECD Due Diligence Guidance for Responsible Business Conduct (2018) and UN Guiding Principles on Business and Human Rights (OHCHR, 2011) Principles 16-24 and 29-31, each mapped to ESRS S1-S4 DRs (Del. Reg. (EU) 2023/2772); paraphrased criteria, mapping and scoring are tool choices; custom checklist via `--criteria`.
  - yes / partial / no / n/a; blank or missing = unanswered (incomplete, excluded, never 0); coverage % per pillar; pillars below `--min-coverage` (50 %) and then the overall band reported as incomplete; red flags (critical answered no), critical gaps (critical unanswered), evidence warnings.
  - JSON / CSV / Markdown export, pillar score + coverage chart, CLI `sustainkit social hrdd | criteria | example`.
  - FICTIONAL example: 39.0 / 100, band incomplete (TRK coverage 33 %), coverage 83 %, red flags IDA-3 and REM-1, critical gap TRK-1.
- docs/SOCIAL.md, assets/social_hrdd_example_{pillars.png,pillars.csv,summary.md}. 14 new tests (186 passed).

## 0.15.0 - 2026-12-18

- **New `sustainkit.governance`**: ESG governance maturity self-assessment (ROADMAP 31).
  - Bundled catalogue of 21 criteria in six dimensions following ESRS 2 GOV-1..GOV-5 and ESRS G1 (paraphrased criteria, DR mapping is a tool choice); custom catalogue via `--criteria`.
  - 0-4 scale in half steps (anchors and bands are tool choices); blank = unassessed (incomplete, excluded, never 0); `n/a` excluded; weighted criteria; dimension score = weighted mean level / 4 x 100, overall = mean of dimension scores; bands initial / developing / defined / managed / embedded.
  - Gaps below level 2 with gap to target (default 3), warning for level >= 2 without evidence, validation listing all problems, Markdown summary, radar chart with target ring, CLI `sustainkit governance score | criteria | example`.
  - FICTIONAL example: overall 48.3 / 100 (defined), GOV-3 16.7, G1 75.0, completeness 95 %.
- docs/GOVERNANCE.md, assets/governance_example_{radar.png,summary.md,dimensions.csv}. 13 new tests (171 passed, 1 skipped).

## 0.14.0 - 2026-12-17

- **New `sustainkit.water`**: site water balance and ESRS E3-4 / GRI 303 metrics (ROADMAP 25-26).
  - Long-format flows table (withdrawal / discharge by GRI 303 source and destination, freshwater vs other, recycled and reused, storage start and end, losses) with a data basis per row (measured / estimated / modelled).
  - Consumption = withdrawal - discharge. Areas at water risk come from user-supplied WRI Aqueduct baseline-water-stress categories (high / extremely high) or an explicit flag. Recycled, stored and change in storage. Intensity in m3 per EUR m net revenue (para 29) and per production unit. Freshwater share, recycling rate, measured share, year-on-year change.
  - Balance closure check: unaccounted = consumption - storage change - losses, with a warning above a tolerance (default 10 % of withdrawal, tool choice). Validation errors and warnings report gaps instead of guessing.
  - Markdown summary, balance chart, CLI `sustainkit water balance | example`.
  - FICTIONAL example (2 sites, 2024-2025): consumption 25,000 -> 25,800 m3 (15,300 in a high-stress area), 297.6 -> 291.5 m3 per EUR m. One site's 2025 balance misses 13.1 % and is flagged.
- docs/WATER.md, assets/water_example_{balance.png,summary.md,totals.csv}. 5 new tests (158 passed, 1 skipped).

## 0.13.0 - 2026-12-07

- **New `sustainkit.materiality.sensitivity`**: Monte-Carlo sensitivity of the material / not-material classification (ROADMAP 10).
  - Shocks with tool-choice ranges, seeded and switchable one by one: integer ±d on every 1-5 topic rating and survey rating (likelihoods in steps of 0.1 × d), clipped to the legal ranges; thresholds drawn from U(2.5, 3.5); survey-blend shares from U(0.1, 0.5). Every draw is re-validated and scored with the unchanged `score()`, so human-rights precedence and the "either" rule apply as usual.
  - Per topic: `p_material` with its Monte-Carlo standard error, `p_same_quadrant`, `p_crosses` (classification differs from the baseline), `fragile` (0.1 ≤ P ≤ 0.9), mean scores. `drivers()` runs one channel at a time (ratings / survey / thresholds / blends).
  - Markdown summary, P(material) bar chart, CLI `sustainkit materiality sensitivity <input> [--drivers --csv --markdown --out ...]`.
  - FICTIONAL example (1,000 draws): 7 of 19 topics fragile, 3 stable material, 9 stable not material. S1-TRN (material by 0.02 points) has P = 0.54. E1-ADA (not material, financial 2.97) has P = 0.43.
  - Not modelled (reported as incomplete): correlated rater bias, survey respondent bootstrap, shocks of IRO-level ratings.
- New doc docs/MATERIALITY_SENSITIVITY.md, assets/materiality_sensitivity_example.{png,csv,md}. 6 new tests (154 in total).

## 0.12.0 - 2026-12-06

- **New module `sustainkit.disclosure`**: ESRS disclosure-requirement index and completeness tracking.
  - Bundled index of all 104 DRs of ESRS Set 1 (Annex I of Delegated Regulation (EU) 2023/2772): ESRS 2 (12 DRs + MDR-P/A/M/T) and E1-E5, S1-S4, G1 incl. the ESRS 2-related topical DRs (`E1.SBM-3`, `S1.SBM-2`, `G1.GOV-1`, ...). Codes and titles from the regulation's table of contents. Custom indexes (same columns) via `--index`.
  - Applicability: ESRS 2 and the six topical IRO-1 DRs always (ESRS 1 para 29); other topical DRs when the standard is material (para 30); MDRs whenever any topical standard is material (tool rule, labelled). Material standards given directly or derived from a `sustainkit.materiality` result.
  - Status register `dr_id, status` + `location, owner, note` (CSV/Excel; statuses reported / partial / not_reported / omitted_phase_in / not_material with aliases). Validation lists every problem; warnings for required DRs marked not material, reported DRs without location, phase-in omissions without a note, voluntary reporting and a missing E1 non-materiality explanation (para 32).
  - Completeness by standard and overall (reported / required, plus incl. partial and incl. phase-in), gap list with mandatory-irrespective DRs first, content index with locations, KPI cross-reference from the `kpis` library, Markdown report, stacked-bar chart; CLI `sustainkit disclosure index|drs|example`.
  - FICTIONAL example (Example Manufacturing Co., material E1/E5/S1/S2): 65 required DRs, 53 reported (81.5 %), 5 partial, 2 phase-in, 5 open; G1.IRO-1 wrongly marked not material is flagged.
  - Not modelled: datapoint materiality (para 31), phase-in eligibility, sector/entity-specific disclosures, the revised ESRS of Delegated Regulation (EU) 2026/1563 (from FY 2027). GRI content index (ROADMAP 39) still open.
- New doc docs/DISCLOSURE.md, assets/disclosure_example_completeness.png. 10 new tests (148 in total).

## 0.11.0 - 2026-12-05

- **New module `sustainkit.regwatch`**: regulatory watchlist.
  - Watchlist `item_id, regulation, obligation, due_date` + optional `applies_if`, `recurrence` (none / annual / triennial / `<n>y`), `status`, `last_done`, `lead_days`, `source_ref`, `source_url`, `verified_on`, owner, notes; CSV or Excel. Validation lists every problem (ISO dates enforced).
  - Applicability rules: a safe expression language parsed with `ast` (comparisons incl. chains, `in`, `and`/`or`/`not`; nothing executed), evaluated with **three-valued logic**, so a missing profile value gives `applicability_unknown` and is never read as "does not apply". `missing_profile_keys()`; warning when an unknown item's date has already passed.
  - Company profile loader (`key,value` CSV / JSON / dict, typed values). `enterprise_size()` per Directive 2013/34/EU Art. 3 with the limits as amended by Delegated Directive (EU) 2023/2775 (two of three criteria; optional Member State small limits up to 7.5 / 15; one-year simplification documented).
  - Status overdue / due soon (lead days, default 90) / upcoming / done / not applicable; recurring deadlines with `last_done` coverage; stale-source warning when `verified_on` is older than 180 days (tool choices).
  - RFC 5545 `.ics` export (all-day events, yearly RRULE, VALARM lead time, TEXT escaping, 75-octet folding), `upcoming()` occurrence list, timeline chart; CLI `sustainkit regwatch check|example`.
  - Example: cited EU rows (CSRD after Directive (EU) 2026/470, CBAM after Reg. (EU) 2025/2083, EUDR after Reg. (EU) 2025/2650, Pay Transparency Dir. (EU) 2023/970 Art. 9, ESPR Reg. (EU) 2024/1781 Art. 25; checked 2026-12-05) with a FICTIONAL profile for Example Manufacturing Co. (large): 1 overdue (internal review), 1 due soon (EUDR, 25 days), 2 upcoming (pay gap report 184 days, CBAM declaration 299 days), 1 done, 1 applicability unknown (ESPR apparel ban), 5 not applicable (incl. CSRD: 438 employees <= 1,000).
- New doc docs/REGWATCH.md, assets/regwatch_example_*. 8 new tests (138 in total).

## 0.10.0 - 2026-12-04

- **New module `sustainkit.risk`**: sustainability risk register.
  - Register `risk_id, title, pestle, likelihood, impact` + optional residual ratings, `iro_type` (risk / opportunity), TCFD 2017 transition / physical type, `topic_id`, ESRS 1 para 77 time horizons, value chain, treatment, trend, owner, review dates; CSV or Excel. Validation lists every problem; PESTLE single-letter aliases.
  - Score = likelihood x impact, inherent and current (residual where given); rating bands low / medium / high / critical and risk appetite (default 9) are configurable tool choices; opportunities excluded from the appetite test; warnings for risks accepted above appetite and above-appetite risks without treatment (ISO 31000:2018 clause 6.5.2 treatment options, condensed to avoid / reduce / share / accept / pursue).
  - Review status (overdue / due soon / ok / never reviewed) with intervals by rating or per row; inherent vs current heatmaps; PESTLE trend table and chart; score ties with different likelihood x impact shapes flagged (Cox 2008).
  - `to_iros(view="current"|"inherent")` / `--iros` writes risks with a topic id as financial IRO rows for `sustainkit materiality iros` (likelihood rating -> probability map, tool choice).
  - CLI `sustainkit risk assess|example`. FICTIONAL 18-row register for Example Manufacturing Co.: inherent 1 critical / 9 high / 8 medium, current 0 / 2 / 14 / 2 low; 10 of 17 risks above appetite before treatment, 2 after; 6 reviews overdue; in the materiality hand-off the current view changes no topic quadrant, the inherent view makes E1-ADA financially material (2.97 -> 3.04).
- New doc docs/RISK.md, assets/risk_example_*. 7 new tests (130 in total).

## 0.9.0 - 2026-12-03

- **New `sustainkit.kpis.targets`**: KPI targets and trajectories on top of the data log.
  - Target register `target_id, kpi_id, base_year, target_year` + `target_value` or `change_pct` (optional `base_value, pathway, framework, direction, site`); CSV or Excel. `kpi_id` may be a `+` sum of additive KPIs with one unit (e.g. Scope 1 + location-based Scope 2); derived ratios (intensities, TRIR) can carry targets. Validation lists every problem.
  - Pathways `linear` (default) or `compound` (constant annual rate); share KPIs always linear in percentage points (tool choices). Year-by-year pathway vs actual with gap and on/off track; status per target (on track / off track / target met / incomplete), progress share, time elapsed, change still needed per year (pp/yr or %/yr), OLS trend through base-to-latest actuals projected to the target year (>= 3 points).
  - Missing base-year values are reported incomplete (a register `base_value` can fill them; differences > 0.5 % from the log are warned). Neutral-direction KPIs need a `direction` column.
  - Screens: `framework = sbti_aca_s12` checks the SBTi cross-sector absolute reduction rule as described in the SBTi Corporate Manual v2.1 (TVT-INF-002, April 2023, p. 16, now marked retired): >= 4.2 %/yr linear for base years <= 2020, else >= 42 % / (2030 - base year); screen only, not a validation. GHG targets are checked for a 2030 target value (ESRS E1 para 34(d), Delegated Regulation (EU) 2023/2772).
  - Markdown / CSV / trajectory CSV, small-multiple trajectory chart; CLI `sustainkit kpis targets|targets-example`.
  - Fictional register for Example Manufacturing Co. (10 targets): 6 on track, 3 off track (waste diverted 70.2 vs 70.5 %, women in management 27.3 vs 31.1 %, training 17.4 vs 21.6 h), 1 incomplete (water consumption, no 2023 base). Scope 1 + 2 879.1 t vs pathway 887.7 t (-42 % by 2030 from 1,053.6 t; SBTi screen pass at 5.25 %/yr; -7.0 %/yr still needed); TRIR on track but its trend misses the 2027 target.
- New doc docs/KPIS_TARGETS.md, assets/kpis_targets_example*. 9 new tests (123 in total).

## 0.8.0 - 2026-12-01

- **New module `sustainkit.energy`**: energy baseline, avoided energy, saving-measure appraisal and MACC.
  - Monthly meter / bill data `site, carrier, period (YYYY-MM), kwh` + drivers (degree days, production); validation lists every problem.
  - OLS baseline per site and carrier with chosen variables; R2, CV(RMSE), NMBE (n - p degrees of freedom) and net determination bias; `g14_check()` with the ASHRAE Guideline 14-2014 limits (CV(RMSE) 20 / 25 / 30 % by post-retrofit data length, net bias <= 0.005 %); fractional savings uncertainty not implemented (documented).
  - Avoided energy (adjusted baseline - actual) per month for a reporting period (IPMVP Option C); `degree_days_from_temperatures()` (simple daily-mean method, 15.5 degC default heating base per CIBSE TM41).
  - Measure register with `saving_<carrier>_kwh` columns (negative = extra use); simple and discounted payback, NPV, IRR, equivalent annual cost, t CO2e/yr with the `ghg` UK 2025 factors (electricity 0.177, natural gas 0.18296 kg CO2e/kWh), EUR per t CO2e; unmapped carriers are an error; interaction warning when measures on one carrier exceed 30 % of the baseline (tool choice); measures without net CO2e reduction left out of the MACC.
  - Charts `plot_baseline`, `plot_macc`; CLI `sustainkit energy baseline|appraise|example`.
  - FICTIONAL Plant North example (generator `examples/make_energy_example.py`): gas baseline R2 0.993, CV(RMSE) 3.8 %, 2025 avoided 126,001 kWh (8.9 %; generator cut 8.5 %); electricity shows no saving (-0.5 %); 7 measures, 5 NPV-positive, 149.3 t CO2e/yr at negative cost, heat pump +730 EUR/t.
- New doc docs/ENERGY.md, assets/energy_example_*. 10 new tests (114 in total).

## 0.7.0 - 2026-11-30

- **New `sustainkit.materiality.iro`**: IRO register (impacts, risks, opportunities) rolled up to topics.
  - Register columns `iro_id, topic_id, iro_type, description` + impact fields (impact type, scale, scope, irremediability, likelihood, human rights) or financial fields (magnitude, likelihood), `time_horizon` and `value_chain` (several values with `;`), owner; CSV or Excel. Validation lists every problem (types, ranges, fields required by the impact type, duplicate ids, unknown topics, horizons and value-chain locations).
  - Each IRO scored with the existing ESRS 1 paras 45-46 / 49 formulas; roll-up `max` (default, reading of ESRS 1 paras 43 and 49) or `mean` (tool choice); drivers per axis, counts, covered horizons (para 77) and value-chain locations; missing axes reported as incomplete, never zero; `fallback` topic/none.
  - `score(data, assessed=...)` takes the roll-up, so the matrix, survey blend and reports work unchanged; `compare()` shows topic-row vs IRO scores and flags topics with a material IRO that the survey blend pulls below the threshold.
  - Strip chart (`plot.plot_iros`), Markdown summary, CLI `sustainkit materiality iros|iro-example`.
  - Fictional `iros.csv` for Example Manufacturing Co. (35 IROs, 16 topics): material topics 6 -> 8; S4-SAF and E2-SOC change quadrant; S4-PRI flagged; 5 topics with incomplete coverage.
- New doc docs/MATERIALITY_IRO.md, assets/materiality_iro_example*. 6 new tests (104 in total).

## 0.6.0 - 2026-11-29

- **New module `sustainkit.checklists`**: a generic checklist engine that later modules (circularity, social, water practices) can reuse.
  - Checklist file `item_id, section, requirement` + optional `weight, critical, evidence_required, reference, guidance`; answers `item_id, status` + optional `evidence, owner, due_date, notes`, in a separate file or as columns of the checklist; CSV or Excel.
  - Status vocabulary yes / partial / no / n/a / unanswered with common aliases (done, in progress, not applicable, blank ...); validation lists every problem (duplicate ids, unknown statuses, answers for unknown items, bad weights, flags or dates) and warns on missing answers and critical items marked n/a.
  - Weighted completeness, conservative score (unanswered = 0), score over answered items, evidence-backed score (claims without required evidence earn 0), by section; all scoring rules documented as tool choices.
  - Prioritised gap list (critical first, then no / unanswered / partial / unevidenced, weight, due date) with overdue / due soon / planned / no due date actions; Markdown, CSV and a section chart.
  - Bundled 23-item circular-economy starter checklist (6 life-cycle sections) citing ESRS E5-1 to E5-5 (Delegated Regulation (EU) 2023/2772), Regulation (EU) 2024/1781 (ESPR) Art. 5 product aspects and the waste hierarchy of Directive 2008/98/EC Art. 4(1); fictional answers for Example Manufacturing Co.: score 59.7 %, evidence-backed 53.2 %, completeness 93.5 %, 13 gaps (2 critical, 2 overdue).
  - CLI `sustainkit checklists score|validate|templates|template|example`.
- New doc docs/CHECKLISTS.md. 9 new tests (98 in total).

## 0.5.0 - 2026-11-28

- **New `sustainkit.ghg.scope3`**: Scope 3 categories 3, 6 and 7 (GHG Protocol Scope 3 Standard 2011, Technical Guidance 2013).
  - Bundled 967 Scope 3 factors from the UK Government GHG Conversion Factors 2025 flat file v1 (OGL v3.0): business travel air/land/sea, hotel stay, homeworking, T&D and well-to-tank (WTT). The rebuild script now writes both tables; the Scope 1-2 table is unchanged byte for byte.
  - Category 3 derived from a Scope 1-2 inventory: (a) WTT of Scope 1 fuels, (b) WTT of purchased electricity/heat, (c) T&D losses and their WTT (incl. district-heat distribution loss); rows without a published upstream factor make the category incomplete; refrigerants skipped.
  - Category 6/7 trip rows with WTT per mode and T&D for electric cars; `travellers` multiplies per-passenger units only; hotel nights by country; homeworking per FTE hour; commuting survey converter (employees x one-way km x 2 x office days, car-sharing occupancy; no default office days).
  - Flights: no extra distance uplift (already in the UK factors, methodology paras 8.38-8.39); Without-RF factors in the inventory, With-RF figure as a memo item (tool choice); `haversine_km` helper.
  - Summary/Markdown/CSV, Scope 1-2-3 stacked chart, `sustainkit ghg scope3|scope3-example`, fictional trips and commuting survey for Example Manufacturing Co. (cat 3 263.31 t, cat 6 18.09 t, cat 7 491.74 t).
- New doc docs/GHG_SCOPE3.md. 9 new tests (89 in total).

## 0.4.0 - 2026-11-27

- **New module `sustainkit.kpis`**: KPI library and multi-year E/S/G data log.
  - Bundled library of 24 KPIs (unit, pillar, direction, kind, allowed range) with ESRS Set 1 disclosure-requirement and GRI disclosure references; three derived ratios (GHG intensity, energy intensity, TRIR per 1 000 000 hours). Custom or extra KPI files supported. Simplified-ESRS mapping reported as not done yet.
  - Data log loader for long or wide CSV/Excel; validation that lists every problem (unknown or derived KPIs entered, bad years, non-numeric values, duplicates, out-of-range values, unit mismatch; no silent unit conversion).
  - Report: year-on-year change only between consecutive years (gaps reported as incomplete), percentage points for shares, direction-aware status, CAGR, "check data" flag above a 25 % change (tool choice), derived KPIs only when all inputs exist, "All sites" totals for additive KPIs only.
  - Small-multiple chart (PNG), Markdown/CSV exports, `sustainkit kpis library|report|example`, fictional 2022-2025 example log for Example Manufacturing Co.
- `sustainkit modules` lists kpis as available. 8 new tests (80 in total).

## 0.3.0 - 2026-11-26

- **New module `sustainkit.stakeholders`**: stakeholder register and map.
  - Register loader (CSV/Excel) with validation that lists every problem (missing columns, duplicates, ratings outside the scale, unknown categories, bad dates).
  - Influence x interest classification into Manage closely / Keep satisfied / Keep informed / Monitor; cut-off, names and review intervals are documented tool choices.
  - Optional ESRS 1 para 22-23 stakeholder category (affected stakeholders, users of sustainability statements, both).
  - Engagement plan: next due date from last engagement and the strategy interval (or a per-row interval), status overdue / due soon / ok / never engaged.
  - Group weights for the materiality survey (`salience`, `influence`, `interest`, `mean`, `equal`; mean over groups = 1; mean not sum, so head-count does not add weight) and a group-name check against a survey.
  - Map chart (PNG), Markdown/CSV export, `sustainkit stakeholders map|example`, fictional example register for Example Manufacturing Co. (15 stakeholders, the 6 survey groups).
- `sustainkit modules` now lists stakeholders as available. 8 new tests (72 in total).

## 0.2.0 - 2026-11-25

The project is now **sustainkit**, a broader sustainability management toolkit
(repository renamed from `materiality-matrix` to `sustainability-toolkit`; GitHub redirects the old URL).

- New umbrella package `sustainkit` with a module registry (`sustainkit modules`) and a single CLI.
- Double materiality moved to `sustainkit.materiality` (unchanged behaviour). `import materiality` and the `materiality` command still work.
- **New module `sustainkit.ghg`**: Scope 1 and 2 inventory.
  - Bundled UK Government GHG Conversion Factors 2025 (flat file v1, OGL v3.0): 970 Scope 1, Scope 2 and outside-of-scopes factors with the CO2/CH4/N2O split, plus a rebuild script.
  - Factor search and lookup with unit aliases, MWh/GWh and kg-to-tonnes conversion, and clear errors for ambiguous matches (e.g. plain kWh vs gross/net CV).
  - Location-based and market-based Scope 2; market-based reported as incomplete when a contractual factor is missing.
  - Biogenic CO2 reported outside the scopes.
  - Summaries by scope, site, period, category and gas; Markdown/CSV export; stacked bar chart; `sustainkit ghg calc|factors|example`.
  - Fictional example activity data.
- New docs: GHG method, module map; README and ROADMAP rewritten for the toolkit.

## 0.1.0 - 2026-11-25

First release (as `materiality-matrix`).

- Loaders for Excel workbooks and CSV folders (`topics`, `survey`, `weights`) with schema validation that reports every problem at once.
- ESRS topical standards taxonomy (E1-E5, S1-S4, G1, sub-topics from ESRS 1 AR 16) and entity-specific topics.
- Double materiality scoring: ESRS 1 severity criteria, likelihood for potential impacts, human-rights severity precedence, financial magnitude x likelihood.
- Stakeholder survey aggregation by group with explicit weights, mean/median, rating-scale rescaling and blending into the assessment.
- Static matrix plot (matplotlib) and interactive Plotly HTML matrix.
- Classic two-axis sheet import and plot; CLI; CSV and Markdown exports; fictional example dataset.
