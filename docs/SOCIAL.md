# Social: human-rights due-diligence (HRDD) checklist scoring

`sustainkit social hrdd` scores a human-rights due-diligence **self-assessment checklist**, reports coverage, red flags and critical gaps, and draws a pillar chart. It is a self-assessment aid, not an audit, certification, rating or legal advice.

## Sources

The checklist follows these public documents. Criterion texts are short paraphrases written for this toolkit, not quotations; the mapping is a **tool choice**.

- United Nations, *Guiding Principles on Business and Human Rights: Implementing the United Nations "Protect, Respect and Remedy" Framework*, OHCHR, HR/PUB/11/04, 2011 (endorsed by Human Rights Council resolution 17/4, 2011). Principles 16-24 (policy commitment, due diligence, communication, remediation) and 29-31 (grievance mechanisms, effectiveness criteria).
- OECD, *OECD Due Diligence Guidance for Responsible Business Conduct*, 2018. The six pillars are its six due-diligence steps.
- OECD, *OECD Guidelines for Multinational Enterprises on Responsible Business Conduct*, 2023 edition (Chapter IV, Human Rights), which refers to the same due-diligence process.
- ESRS S1 Own workforce, S2 Workers in the value chain, S3 Affected communities, S4 Consumers and end-users (Commission Delegated Regulation (EU) 2023/2772, ESRS Set 1): DRs x-1 policies, x-2 engagement, x-3 remediation and channels, x-4 actions; ESRS 2 GOV-4 and SBM-3.

## Pillars

| Pillar | OECD DDG 2018 step | UNGP | Criteria | Critical |
|---|---|---|---|---|
| POL | 1 Embed responsible business conduct into policies and management systems | 16 | 5 | 1 |
| IDA | 2 Identify and assess adverse impacts | 17-18 (14, 24 for severity) | 4 | 2 |
| PRV | 3 Cease, prevent or mitigate adverse impacts | 19 | 4 | 1 |
| TRK | 4 Track implementation and results | 20 | 3 | 1 |
| COM | 5 Communicate how impacts are addressed | 21 | 3 | 1 |
| REM | 6 Provide for or cooperate in remediation when appropriate | 22, 29, 31 | 5 | 2 |

24 criteria in total (`src/sustainkit/social/data/hrdd_criteria.csv`, columns `criterion_id, pillar, criterion, ungp_ref, oecd_ref, esrs_ref, weight, critical`). Use your own checklist with `--criteria`.

## Scoring (tool choices)

None of the sources defines a scoring method. This module uses:

- answers `yes` = 1, `partial` = 0.5, `no` = 0; `n/a` excludes a criterion;
- **blank = unanswered**: reported as incomplete and left out of the score, never counted as 0; criteria missing from the file are unanswered too (with a warning);
- pillar score = weighted points / weighted answered criteria x 100; coverage = answered / applicable;
- a pillar below `--min-coverage` (default 50 %) is **incomplete**; if any pillar is incomplete the overall band is incomplete;
- bands: < 25 absent, < 50 emerging, < 75 developing, else established;
- **red flag**: a critical criterion answered `no`; **critical gap**: a critical criterion left unanswered;
- warning for `yes` / `partial` without an evidence reference.

## CLI

```bash
sustainkit social example social_example
sustainkit social hrdd social_example/hrdd_assessment.csv --company "Example Manufacturing Co." \
    --markdown hrdd.md --json hrdd.json --csv pillars.csv --criteria-csv criteria.csv --chart hrdd.png
sustainkit social criteria
```

## Fictional example

Example Manufacturing Co. is FICTIONAL. Result: overall 39.0 / 100, band **incomplete** (TRK coverage 33 %); 19 of 23 applicable criteria answered (83 %); red flags IDA-3 (no stakeholder engagement in the impact assessment) and REM-1 (no remediation process); critical gap TRK-1 (unanswered). Strongest pillar POL 80.0, weakest scored pillar IDA 16.7.

![HRDD pillar chart, fictional example](../assets/social_hrdd_example_pillars.png)

Files: assets/social_hrdd_example_{pillars.png,pillars.csv,summary.md}.

## Not covered (open)

Salient-issue lists by right, sector or country risk data, supplier-level roll-up, year-on-year comparison, mapping to national due-diligence laws.
