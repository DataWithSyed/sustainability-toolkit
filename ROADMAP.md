# Roadmap

`sustainkit` grows by one feature at a time, each a self-contained release
with tests and docs. Order may change with feedback; suggestions are welcome
in issues. Planned modules are listed in the README.

## ghg (available: Scope 1 and 2; Scope 3 categories 3, 6, 7)
1. Scope 3 categories 1-15 scaffolding with spend- and activity-based methods (sourced factors only).
2. ~~Scope 3 business travel and employee commuting (UK 2025 Scope 3 factors).~~ Done in 0.5.0 (incl. hotels, homeworking, commuting survey).
3. ~~Well-to-tank and transmission-and-distribution factors (UK 2025).~~ Done in 0.5.0 (category 3 derived from the Scope 1-2 inventory).
4. Multi-year factor sets (2023-2025) and automatic year selection by period.
5. Intensity metrics (t CO2e per revenue, FTE, unit produced) and base-year recalculation.
6. Data-quality scores per activity row and an uncertainty range for totals.
7. Custom country grid factors from cited public sources.
8. Excel inventory export with factor audit trail.

## materiality (available)
9. ~~IRO register (impacts, risks, opportunities) rolled up to topics.~~ Done in 0.7.0 (max/mean roll-up, value chain and horizons recorded, coverage gaps and survey-blend conflicts flagged).
10. ~~Monte-Carlo sensitivity: probability each topic is material.~~ Done in 0.13.0 (rating, survey, threshold and blend shocks; P(material), P(same quadrant), P(crosses), fragile flag, one-channel drivers, chart, CLI). Open: correlated rater bias, survey respondent bootstrap, IRO-level shocks.
11. Alternative severity rules (ESRS 1 AR 11), time-horizon and value-chain views.
12. Simplified ESRS taxonomy option; year-over-year movement arrows.
13. Survey importers (wide format, Google/Microsoft Forms exports) and quality checks.
14. Rule-based (LLM-free) mapping of free-text topics to ESRS topics.

## stakeholders (available)
15. ~~Stakeholder register and influence x interest map (plot + quadrant strategies).~~ Done in 0.3.0.
16. Engagement plan and communication plan tables with schedule export. (Engagement status and next-due dates done in 0.3.0; communication plan and .ics export open.)
17. ~~Link stakeholder groups to materiality survey weights.~~ Done in 0.3.0 (`--weights`, `link_survey`).

## kpis (available)
18. ~~KPI library (E/S/G) with units, definitions and ESRS/GRI references.~~ Done in 0.4.0 (24 KPIs; simplified-ESRS mapping open).
19. ~~Multi-year data log with year-on-year change, validation and charts.~~ Done in 0.4.0.
20. ~~Targets and trajectories (linear and science-based-style paths, labelled as tool choices).~~ Done in 0.9.0 (linear / compound pathways, progress, required rate, OLS trend, SBTi cross-sector absolute-reduction screen, ESRS E1 34(d) check; interim milestones and sector pathways (SDA) open).
21. KPI selection scoring (relevance, measurability, data availability).

## energy (available)
22. ~~Energy baseline from meter/bill data, normalised by degree days.~~ Done in 0.8.0 (OLS on degree days and production, ASHRAE G14 CV(RMSE) and net-bias checks, avoided energy; fractional savings uncertainty open).
23. ~~Saving-measure appraisal: simple payback, NPV, IRR.~~ Done in 0.8.0 (plus discounted payback and equivalent annual cost).
24. ~~Marginal abatement cost curve combining energy and GHG modules.~~ Done in 0.8.0 (measures appraised independently; interaction warnings; combined-package appraisal open).

## water (available)
25. ~~Site water balance (withdrawal, consumption, discharge) and intensity.~~ Done in 0.14.0 (storage, losses and closure check, ESRS E3-4 totals, per-revenue and per-unit intensity; monthly balances and discharge quality open).
26. ~~Water-stress flagging from user-supplied, cited basin data.~~ Done in 0.14.0 (WRI Aqueduct categories per site + explicit at-risk flag; no Aqueduct data bundled, import open).

## circularity, impact, social, governance, checklists (all available)
27. ~~Generic checklist engine (status, evidence, owner, completeness, gap list).~~ Done in 0.6.0 (with a circular-economy starter checklist; life-cycle scoring for `circularity` is item 28).
28. ~~Circular-economy self-assessment scoring by life-cycle stage.~~ Done in 0.17.0 (22 criteria in five life-cycle stages mapped to ESRS E5-1..E5-5 and ISO 59004 / 59020, 0-4 scale, unassessed = incomplete with coverage, per-criterion / per-stage targets, ranked gaps, stage chart; open: quantitative E5-4 / E5-5 inflow and outflow metrics, ISO 59020 indicators, product-level and sector catalogues, year-on-year comparison).
29. ~~Environmental impact screening (inputs/outputs, severity, improvement priorities).~~ Done in 0.20.0 (aspects register of inputs / outputs, severity x likelihood x extent, legal override, incomplete handling, category summary, inventory by unit, ranked priorities, aspect chart).
30. ~~Social / human-rights due-diligence checklist scoring.~~ Done in 0.16.0 (24 criteria in the six OECD DDG 2018 steps, UNGP and ESRS S1-S4 refs, unanswered = incomplete, red flags, pillar chart; open: salient-issue lists, country/sector risk data, supplier roll-up, year-on-year comparison).
31. ~~ESG governance maturity score with radar chart.~~ Done in 0.15.0 (21 criteria mapped to ESRS 2 GOV-1..GOV-5 and ESRS G1, 0-4 scale, gaps to target, radar chart; open: year-on-year comparison, national governance codes).

## supplychain
32. ~~Supplier register with risk screening by country and commodity (cited indices only).~~ Done in 0.18.0 (WGI 2024 country governance risk, user sector risk, audit and code-of-conduct status, weighted composite, bands, spend exposure, priorities; open: commodity-level cited risk data, tier-n tracing, year-on-year comparison).
33. Supplier engagement tracker.

## actions, risk, regwatch (risk and regwatch available)
34. ~~Action plan / initiative tracker with owners, deadlines and expected impact.~~ Done in 0.19.0 (ESRS 2 MDR-A fields, overdue / at-risk / blocked flags, ESRS 1 para 77 horizons, CapEx/OpEx budget vs actual, impact delivery, completeness, attention list, timeline chart; open: cross-check of linked risks and targets, period-over-period progress).
35. ~~Sustainability risk register with likelihood x impact heatmap.~~ Done in 0.10.0 (inherent and residual, appetite, review status, score-tie flags, hand-off to the materiality IRO register).
36. ~~Trend (PESTLE-style) analysis table and chart.~~ Done in 0.10.0 (from the register's `pestle`, `trend` and `time_horizon` columns; a separate trend register without risks is open).
37. ~~Regulatory watchlist with deadlines, applicability tests and calendar export.~~ Done in 0.11.0 (three-valued applicability rules, EU size class, recurring deadlines, stale-source warnings, .ics). Open: national transposition table per Member State, change log of amended dates, link to the risk register (legal risks).

## disclosure and reporting (disclosure available)
38. ~~ESRS disclosure-requirement index with completeness tracking.~~ Done in 0.12.0 (ESRS Set 1, 104 DRs, applicability from material standards, status register, gaps, content index, KPI cross-reference). Open: index for the revised ESRS of Delegated Regulation (EU) 2026/1563 (FY 2027 on), datapoint-level tracking, phase-in eligibility checks.
39. GRI content index generator.
40. Word (.docx) report export across modules.
41. PDF and slide export.
42. Excel workbook export with all module outputs.

## app and engineering
43. Streamlit app over all modules.
44. YAML/TOML project config to run every module in one command.
45. Docs site with tutorials and notebook gallery.
46. JSON Schemas for all inputs.
47. PyPI release.
