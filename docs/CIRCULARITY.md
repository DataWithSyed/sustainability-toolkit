# Circularity: circular-economy self-assessment by life-cycle stage

`sustainkit circularity` scores a circular-economy **self-assessment** on a 0-4 maturity scale, stage by stage along the product life cycle, ranks the gaps to target and draws a stage chart. It is a self-assessment aid, not an audit, a circularity measurement or assurance.

## Criteria and stages

The bundled catalogue (`src/sustainkit/circularity/data/criteria.csv`) has 22 criteria in five life-cycle stages:

| Stage | Title | Criteria |
|---|---|---|
| DES | Design and material selection | 5 |
| SRC | Sourcing and circular inputs | 4 |
| PRD | Production and resource efficiency | 5 |
| USE | Use phase and lifetime extension | 4 |
| EOL | End of life and recovery | 4 |

Each criterion carries an `esrs_ref` to one disclosure requirement of **ESRS E5 Resource use and circular economy** (Commission Delegated Regulation (EU) 2023/2772): E5-1 policies, E5-2 actions and resources, E5-3 targets, E5-4 resource inflows, E5-5 resource outflows; and an `iso_ref` to **ISO 59004:2024** (Circular economy - Vocabulary, principles and guidance for implementation) or **ISO 59020:2024** (Circular economy - Measuring and assessing circularity performance). The ISO references are at standard level only; no clause numbers are claimed. Criteria are short paraphrases written for this toolkit, and the mapping is a tool choice. Use `--criteria` for a custom catalogue (`criterion_id, stage, criterion, esrs_ref, iso_ref, weight`).

## Scale and scoring

| Level | Anchor |
|---|---|
| 0 | not in place |
| 1 | initial / ad hoc |
| 2 | defined |
| 3 | implemented and monitored |
| 4 | embedded and reviewed |

Neither ESRS nor ISO defines a maturity scale; the scale (the same as `governance`), anchors, bands and weights are tool choices.

- Levels in 0.5 steps. **Blank = unassessed**: incomplete, excluded from the score, never counted as 0. A catalogue criterion without a row is unassessed too (warning). `n/a` = not applicable (excluded from coverage).
- Stage score = weighted mean assessed level / 4 x 100; overall = (optionally weighted) mean of stage scores. Bands: < 20 initial, < 40 developing, < 60 defined, < 80 managed, else embedded.
- Coverage = assessed / applicable criteria, per stage and overall. A stage below `--min-coverage` (default 50 %) is flagged incomplete, and then the overall band is `incomplete` (the numeric score is still reported).
- Target level: per-criterion `target` column, else `--stage-targets DES=4,EOL=2`, else `--target` (default 3). Gap = max(target - level, 0); priority = gap x weight; gaps ranked by priority, then lowest level.
- Warning for any level >= 2 without an evidence reference. Validation lists all problems at once (unknown or duplicate ids, levels or targets out of range or not in 0.5 steps).

## Usage

```bash
sustainkit circularity example circularity_example     # FICTIONAL example assessment
sustainkit circularity score circularity_example/assessment.csv \
    --json circ.json --csv stages.csv --gaps-csv gaps.csv --criteria-csv criteria.csv \
    --markdown circ.md --chart circ.png
sustainkit circularity criteria
```

```python
from sustainkit.circularity import load_assessment, score
from sustainkit.circularity.plot import plot_stages
res = score(load_assessment("assessment.csv"), stage_targets={"DES": 4})
res.stages, res.gaps, res.overall
res.to_json("circ.json")
plot_stages(res, "circ.png")
```

## Fictional example

Example Manufacturing Co. (FICTIONAL): overall **40.5 / 100 (defined)**, coverage 86 % (18 of 21 applicable criteria; SRC-3 n/a; USE-3, EOL-3, EOL-4 unassessed). Strongest stage production (PRD, mean level 2.70), weakest end of life (EOL, 0.50, 50 % assessed). Top priority gaps: EOL-1 take-back scheme (level 0, gap 3), USE-2 reuse / remanufacturing routes (0.5, gap 2.5), EOL-2 recyclable content (1, gap 2). DES-5 is at level 2 without evidence and is flagged. Outputs: [assets/circularity_example_summary.md](../assets/circularity_example_summary.md), [assets/circularity_example_stages.csv](../assets/circularity_example_stages.csv).

![Circularity stage chart, fictional example](../assets/circularity_example_stages.png)

## Limitations

- Scores depend on self-assessed levels and the tool-choice scale, bands, weights and targets; they are not the ISO 59020 circularity indicators and not ESRS E5 data points.
- Quantitative E5-4 / E5-5 metrics (material inflows by weight, recycled content %, waste by treatment) are not computed here.
- Not modelled: product-level assessment, sector catalogues, year-on-year comparison, assessor disagreement.
