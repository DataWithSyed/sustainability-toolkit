# Governance: ESG governance maturity scoring

`sustainkit governance` scores an ESG governance **self-assessment** on a 0-4 maturity scale and draws a radar chart of the dimension scores. It is a self-assessment aid, not an audit, rating or assurance.

## Criteria and dimensions

The bundled catalogue (`src/sustainkit/governance/data/criteria.csv`) has 21 criteria in six dimensions. The dimensions follow the governance disclosure requirements of ESRS 2 and ESRS G1 (Delegated Regulation (EU) 2023/2772, ESRS Set 1; DR titles as listed in the bundled `disclosure` index):

| Dimension | ESRS reference | Criteria |
|---|---|---|
| GOV-1 | ESRS 2 GOV-1, The role of the administrative, management and supervisory bodies | 4 |
| GOV-2 | ESRS 2 GOV-2, Information provided to and sustainability matters addressed by the bodies | 3 |
| GOV-3 | ESRS 2 GOV-3, Integration of sustainability-related performance in incentive schemes | 3 |
| GOV-4 | ESRS 2 GOV-4, Statement on due diligence | 3 |
| GOV-5 | ESRS 2 GOV-5, Risk management and internal controls over sustainability reporting | 3 |
| G1 | ESRS G1 business conduct (G1-1 policies and culture, G1-2 suppliers, G1-3 corruption and bribery, G1-5 political influence) | 5 |

The criterion texts are short paraphrases written for this toolkit, not quotations, and the mapping to DRs is a **tool choice**. Use your own catalogue with `--criteria` (columns `criterion_id, dimension, criterion[, esrs_ref, weight]`).

## Scale and scoring (tool choices)

| Level | Anchor |
|---|---|
| 0 | not in place |
| 1 | initial / ad hoc |
| 2 | defined |
| 3 | implemented and monitored |
| 4 | embedded and reviewed |

Half steps (0.5) are allowed. ESRS does not define a maturity scale.

- **Assessment file**: `criterion_id, level, evidence, owner, note`. A blank level is **unassessed**: it is reported as incomplete and left out of the score, never counted as 0. `n/a` marks a criterion that does not apply and removes it from the dimension.
- **Dimension score** = weighted mean of the assessed levels / 4 x 100. **Overall score** = mean of the dimension scores (equal dimension weights by default).
- **Bands** (tool choice): 0-20 initial, 20-40 developing, 40-60 defined, 60-80 managed, 80-100 embedded.
- **Gaps**: assessed criteria below level 2 (`--gap-below`) are listed as improvement priorities with the gap to the target level (default 3, `--target`).
- **Evidence check**: a level of 2 or higher without an evidence reference raises a warning.
- Validation lists every problem at once: unknown or duplicate criterion ids, levels outside 0-4, non-numeric levels, steps other than 0.5.

## Usage

```bash
sustainkit governance example governance_example      # fictional example assessment
sustainkit governance criteria                        # bundled catalogue
sustainkit governance score governance_example/assessment.csv --csv dims.csv --markdown gov.md --chart radar.png
```

## Fictional example

Example Manufacturing Co. (fictional; levels and evidence invented). 21 criteria: 19 assessed, 1 unassessed (GOV4-03), 1 not applicable (G1-05).

| Dimension | Assessed / applicable | Mean level | Score | Band |
|---|---|---|---|---|
| GOV-1 | 4 / 4 | 2.25 | 56.3 | defined |
| GOV-2 | 3 / 3 | 2.33 | 58.3 | defined |
| GOV-3 | 3 / 3 | 0.67 | 16.7 | initial |
| GOV-4 | 2 / 3 | 1.50 | 37.5 | developing |
| GOV-5 | 3 / 3 | 1.83 | 45.8 | defined |
| G1 | 4 / 4 | 3.00 | 75.0 | managed |

Overall **48.3 / 100 (defined)**, completeness 95 %. The weakest dimension is incentive schemes (GOV-3); GOV3-02 (sustainability metrics and share of variable pay) is at level 0. GOV2-02 is at level 2 without evidence and is flagged.

![Governance radar, fictional example](../assets/governance_example_radar.png)

## Limitations

- Scores depend on the self-assessed levels and on the tool-choice scale, anchors, bands and weights.
- The catalogue is generic; sector rules, national corporate-governance codes and the revised ESRS are not mapped.
- Not modelled: weighting by external benchmarks, year-on-year comparison, assessor disagreement.
