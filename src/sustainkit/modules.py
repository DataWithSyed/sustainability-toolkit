"""Registry of toolkit modules and their status (shown by ``sustainkit modules``)."""

MODULES = [
    # name, status, summary
    ("materiality", "available", "Double materiality assessment, IRO register rolled up to topics, stakeholder survey weighting, matrix plots, Monte-Carlo P(material) sensitivity"),
    ("ghg", "available", "Scope 1-2 inventory + Scope 3 cat 3/6/7 (WTT, T&D, travel, commuting), UK Gov 2025 factors"),
    ("stakeholders", "available", "Stakeholder register, influence x interest map, engagement plan, survey weights"),
    ("kpis", "available", "KPI library (ESRS/GRI references), multi-year E/S/G data log, year-on-year change, targets and trajectories (SBTi/ESRS screens), charts"),
    ("checklists", "available", "Checklist engine: status, evidence, owners, completeness, scores, prioritised gap list; circular-economy starter"),
    ("energy", "available", "Degree-day energy baseline (ASHRAE G14 fit statistics), avoided energy, measure payback/NPV/IRR, MACC"),
    ("water", "available", "Site water balance (withdrawal, discharge, consumption, storage, losses, closure check), ESRS E3-4 / GRI 303 totals, areas at water risk, recycling rate, intensity per EUR m and per unit"),
    ("circularity", "available", "Circular-economy self-assessment by life-cycle stage: 22 criteria in 5 stages mapped to ESRS E5-1..E5-5 and ISO 59004 / 59020, 0-4 scale, coverage, gaps to target, stage chart"),
    ("impact", "available", "Environmental impact screening: aspects and impacts register (inputs / outputs), severity x likelihood x extent significance, legal-compliance override, incomplete handling, category summary, inputs/outputs inventory by unit, ranked improvement priorities, aspect chart"),
    ("supplychain", "available", "Supplier register and risk screening: WGI 2024 country governance risk (World Bank, CC BY 4.0), user sector risk, audit result and code-of-conduct status, weighted composite, bands, coverage / incomplete handling, spend exposure, priorities, supplier chart"),
    ("social", "available", "Human-rights due-diligence checklist: 24 criteria in six pillars following the OECD Due Diligence Guidance (2018) steps and UNGPs (2011), mapped to ESRS S1-S4, coverage %, unanswered = incomplete, red flags and critical gaps, pillar chart"),
    ("governance", "available", "ESG governance maturity self-assessment on a 0-4 scale, 21 criteria mapped to ESRS 2 GOV-1..GOV-5 and ESRS G1, dimension scores, gaps to target, radar chart"),
    ("actions", "available", "Action plan / initiative tracker aligned with ESRS 2 MDR-A: status, owners, overdue / at-risk / blocked flags, ESRS 1 para 77 time horizons, CapEx/OpEx budget vs actual, impact delivery, completeness, attention score, timeline chart"),
    ("risk", "available", "Sustainability risk register: likelihood x impact, treatment and appetite, review status, heatmaps, PESTLE trend table, hand-off to the materiality IRO register"),
    ("regwatch", "available", "Regulatory watchlist: cited obligations, applicability rules on a company profile (three-valued), deadline status, recurring dates, .ics reminders, timeline"),
    ("disclosure", "available", "ESRS Set 1 disclosure-requirement index (104 DRs), materiality-driven applicability, status register, completeness, gaps, content index; GRI index planned"),
    ("reporting", "planned", "Report export (Word, PDF, Excel, slides)"),
    ("app", "planned", "Streamlit app over all modules"),
]
