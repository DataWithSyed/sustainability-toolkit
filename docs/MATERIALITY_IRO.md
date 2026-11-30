# `sustainkit.materiality.iro` - IRO register rolled up to topics

Added in 0.7.0. A topic row in a materiality assessment often hides several different things: an
actual emissions impact in own operations, a potential impact upstream, a carbon-price risk and a
low-carbon product opportunity. The IRO register lets you assess each **impact, risk and
opportunity (IRO)** on its own row, with its value-chain location and time horizon, and then rolls
the IROs up to the topics of the assessment so the existing matrix, survey blend and reports work
unchanged.

```bash
sustainkit materiality iro-example iro_example         # topics/survey/weights + iros.csv (fictional)
sustainkit materiality iros iro_example iro_example/iros.csv \
    --chart iro_chart.png --iro-markdown iro_summary.md --compare-csv compare.csv \
    --iro-csv iros_scored.csv --out matrix.png          # --rollup max|mean, --fallback topic|none
```

```python
from sustainkit.materiality import load, score
from sustainkit.materiality.iro import load_iros, validate_iros, score_iros, topics_from_iros, compare

data = load("iro_example")
iros = load_iros("iro_example/iros.csv")
print(validate_iros(iros, data.topics.topic_id).errors)   # [] or every problem, with row numbers
scored_iros = score_iros(iros)
assessed = topics_from_iros(data, scored_iros, method="max", fallback="topic")
matrix = score(data, assessed=assessed)                  # same output as score(data), IRO-based
cmp = compare(score(data), matrix)                       # topic-row vs IRO roll-up
```

## Register columns

| Column | Required | Meaning |
|---|---|---|
| `iro_id` | yes | Unique id |
| `topic_id` | yes | Topic of the assessment the IRO belongs to (checked against the topic list) |
| `iro_type` | yes | `impact`, `risk` or `opportunity` |
| `description` | yes | What the IRO is |
| `impact_type` | impacts | `actual_negative`, `potential_negative`, `actual_positive`, `potential_positive` |
| `scale`, `scope` | impacts | 1-5 |
| `irremediability` | negative impacts | 1-5 (ESRS 1 para 45) |
| `impact_likelihood` | potential impacts | 0-1 (ignored for actual impacts, which have likelihood 1) |
| `human_rights` | no | yes/no; potential negative human-rights impacts ignore likelihood (para 45 severity precedence, as in the topic scoring) |
| `fin_magnitude`, `fin_likelihood` | risks, opportunities | 1-5 and 0-1 (para 49 magnitude x likelihood) |
| `time_horizon` | no (warned) | `short`, `medium`, `long`; several separated by `;` |
| `value_chain` | no (warned) | `upstream`, `own_operations`, `downstream`; several separated by `;` |
| `owner` | no | Free text |

Validation collects every problem at once: missing required fields, unknown types, scores outside
their range or not numeric, missing irremediability / likelihood for the impact type, risks without
magnitude or likelihood, unknown horizons or value-chain locations, duplicate ids and IROs pointing
at unknown topics. Severity columns on a risk row, or `fin_magnitude` on an impact row, are ignored
with a warning (enter the related risk as its own row).

## Rules and what is a tool choice

* **IRO scores** use the same formulas as topic rows (`scoring.impact_assessment`,
  `scoring.financial_assessment`): severity = mean of scale, scope and irremediability for negative
  impacts (mean of scale and scope for positive ones), x likelihood for potential impacts
  (ESRS 1 paras 45-46); financial = magnitude x likelihood (para 49 and AR 10-11 style).
* **What ESRS says.** ESRS 1 (Delegated Regulation (EU) 2023/2772) para 43: a sustainability matter
  is material from an impact perspective when it *pertains to the undertaking's material actual or
  potential, positive or negative impacts* over the short, medium or long term; para 49: material
  from a financial perspective when it *generates risks or opportunities* with a material financial
  influence over those horizons. Time horizons: para 77 (short = the reporting period of the
  financial statements, medium = up to 5 years, long = more than 5 years); the simplified ESRS 1
  (2026) carries the same horizons as paras 79-82. Paragraph texts checked against the EFRAG
  Knowledge Hub Q&A pages (IDs 473 and 480), which quote them.
* **Roll-up (tool choice).** ESRS prescribes no formula for turning IRO scores into a topic score.
  The default `max` follows the reading of paras 43 and 49: a topic is as material as its most
  material IRO. `mean` is available for comparison; it is less conservative because several minor
  IROs can dilute one severe one.
* **Missing is not zero.** A topic with impacts but no risk or opportunity has no IRO-based
  financial score. With `--fallback topic` (default) the topic row's own assessment is used and
  `assessment_source` records it (`impact:iro financial:topic`); with `--fallback none` the axis
  stays missing and only the survey (if any) fills it. Topics without any IRO are listed as
  "no IROs in the register".
* **Survey blend conflict.** The survey blend of `score()` still applies after the roll-up. It can
  pull a topic that has a material IRO below the threshold. The tool does not override the blend;
  it flags the topic (`material_iro_not_material_topic`) for review.

## Fictional example (Example Manufacturing Co.)

`iros.csv` in the example data: 35 IROs (17 impacts, 14 risks, 4 opportunities) on 16 of the 19
example topics; S3-COM, E4-LND and G1-WHB are left without IROs on purpose. **All values are
invented.** With the default thresholds (3 / 3), survey blend 0.3 and `max` roll-up:

* Material topics: **6 with the topic rows -> 8 with the IRO roll-up**.
* Two topics change quadrant: **S4-SAF** product safety (not material -> impact, 1.60 -> 3.42),
  because the IRO "product failure injuring end-users" is flagged as a human-rights impact, so its
  low likelihood no longer discounts it; **E2-SOC** substances of concern (not material ->
  financial, 2.17 -> 3.15), because the restriction risk R06 is assessed on its own (magnitude 4,
  likelihood 0.8).
* **S4-PRI** customer data privacy has a material IRO (I15, 3.00) but ends at 2.89 after the
  survey blend: flagged for review.
* Coverage gaps: S1-EQ has no risk/opportunity, G1-SUP no impact; three topics have no IROs.
* `mean` instead of `max` changes four scores (E1-MIT financial 3.89 -> 3.16, S1-HS impact
  4.37 -> 4.02, E1-ENE financial 3.63 -> 3.25, E1-ADA financial 2.97 -> 2.65) but no quadrant here.

![IRO strip chart, fictional example](../assets/materiality_iro_example.png)

Summary: [`assets/materiality_iro_example_summary.md`](../assets/materiality_iro_example_summary.md),
comparison table: [`assets/materiality_iro_example_compare.csv`](../assets/materiality_iro_example_compare.csv).

## Limitations

* Scores are analyst judgements on 1-5 / 0-1 scales; the module checks consistency, not truth.
* One IRO belongs to one topic. Cross-cutting IROs must be split or duplicated with distinct ids.
* Time horizon and value chain are recorded and summarised, not used in the score. Horizon- or
  value-chain-specific matrices are roadmap item 11.
* No link yet to the KPI, GHG or stakeholder modules (for example, using the GHG inventory to
  support an E1 impact's scale).
