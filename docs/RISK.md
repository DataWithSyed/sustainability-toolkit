# `sustainkit.risk`: sustainability risk register

A risk register with likelihood x impact scoring, treatment and risk appetite, review status,
inherent vs current heatmaps, a PESTLE trend table, and a hand-off of risks to the materiality
IRO register. Added in 0.10.0.

```bash
sustainkit risk example risks.csv                       # FICTIONAL example register
sustainkit risk assess risks.csv --as-of 2026-12-04 \
    --markdown risk.md --csv risk_scored.csv --pestle pestle.csv \
    --heatmap heatmap.png --pestle-chart pestle.png \
    --iros risk_iros.csv                                 # rows for `sustainkit materiality iros`
```

```python
from sustainkit.risk import RiskConfig, assess, load_register

ra = assess(load_register("risks.csv"), RiskConfig(appetite=9), as_of="2026-12-04")
ra.top(10); ra.heatmap("current"); ra.pestle_table(); ra.score_ties(); ra.to_iros(view="current")
```

## Input

One row per risk (CSV or Excel; sheet whose name contains "risk", else the first sheet).

| Column | Required | Meaning |
|---|---|---|
| `risk_id`, `title` | yes | unique id, short title |
| `pestle` | yes | political / economic / social / technological / legal / environmental (aliases `P`, `E`, `S`, `T`, `L`, `env`, `tech` ...) |
| `likelihood`, `impact` | yes | inherent ratings 1..scale (default 1-5), before treatment |
| `residual_likelihood`, `residual_impact` | no | ratings after existing treatment; both or neither |
| `iro_type` | no | `risk` (default) or `opportunity`; appetite applies to risks only |
| `tcfd_type` | no | `transition_policy_legal`, `transition_technology`, `transition_market`, `transition_reputation`, `physical_acute`, `physical_chronic` (TCFD 2017, Table 1) |
| `topic_id` | no | sustainability matter it belongs to (e.g. the materiality topic id) |
| `time_horizon` | no | `short;medium;long` (ESRS 1 para 77) |
| `value_chain` | no | `upstream;own_operations;downstream` |
| `treatment` | no | `avoid`, `reduce`, `share`, `accept`, `pursue` (see below) |
| `trend` | no | `increasing`, `stable`, `decreasing` |
| `owner`, `last_review`, `review_days`, `description`, `notes` | no | accountability and review cycle |

Validation lists **every** problem at once (unknown categories, ratings outside the scale, a residual
rating without its pair, duplicate ids, bad dates ...). A residual score above the inherent score is
a warning, not an error.

## Method

* **Score** = likelihood x impact. **Current** = residual ratings where given, else inherent.
* **Bands** (tool choice, configurable): low 1-4, medium 5-9, high 10-16, critical 20-25 on a 5 x 5 grid.
* **Risk appetite** (tool choice, default: current score <= 9). Risks above it are flagged;
  `accept` while above appetite and above-appetite risks without any treatment are warned about,
  because retaining a risk should be an informed decision (ISO 31000:2018, clause 6.5.2).
* **Treatment vocabulary**: ISO 31000:2018 clause 6.5.2 lists the options (avoid the activity, take
  or increase the risk to pursue an opportunity, remove the source, change the likelihood, change the
  consequences, share, retain by informed decision). The register condenses them to `avoid`,
  `reduce` (source / likelihood / consequences), `share`, `accept` (retain) and `pursue` (tool choice).
* **Review status** as of a date: interval by current rating (critical 30, high 90, medium 180, low
  365 days; tool choice) or per-row `review_days`; `overdue`, `due soon` (<= 14 days), `ok`,
  `never reviewed`.
* **PESTLE trend table**: per category the number of risks, mean inherent and current score, the
  highest current risk, trend directions, risks above appetite and time horizons covered. PESTLE is
  a scanning convention (Aguilar 1967), not a standard.
* **Score ties**: risk matrices compress very different risks into one score (Cox 2008). The
  report lists every score shared by different likelihood x impact shapes (e.g. L1 x I4 vs L2 x I2),
  so readers look at both ratings.
* **Hand-off to materiality** (`to_iros`, `--iros`): each risk with a `topic_id` becomes a financial
  IRO row (`fin_magnitude` = impact rating, `fin_likelihood` = likelihood rating mapped 1 -> 0.05,
  2 -> 0.2, 3 -> 0.5, 4 -> 0.8, 5 -> 0.95; tool choice, configurable) for
  [`sustainkit materiality iros`](MATERIALITY_IRO.md). `view="current"` (default) or `"inherent"`;
  which view the materiality assessment uses is a methodology choice to disclose: ESRS 1 does not
  prescribe how a risk register maps to financial materiality.

## Fictional example (Example Manufacturing Co.)

`src/sustainkit/risk/data/example/risks.csv`: 18 **fictional** rows (17 risks, 1 opportunity),
topic ids from the fictional materiality example. As of 2026-12-04:

| Rating | Inherent | Current |
|---|---|---|
| critical | 1 | 0 |
| high | 9 | 2 |
| medium | 8 | 14 |
| low | 0 | 2 |

* 10 of 17 risks are above the appetite before treatment, 2 after (R01 carbon price on oven gas
  20 -> 12, R02 gas price spike 16 -> 12). 6 reviews overdue, 1 never reviewed (R14).
* PESTLE: economic and social hold 4 risks each; every environmental risk (flooding, heat
  stress, drought) is marked increasing.
* Score ties at 4, 6 and 8 (e.g. score 8 = L2 x I4 for R05/R08/R11/R18 but L4 x I2 for R17).
* Hand-off: fed into `sustainkit materiality iros` with the fictional materiality example, the
  current view changes **no** topic quadrant (financial scores mostly fall, e.g. E1-MIT 3.89 -> 3.05,
  still material through impact); the inherent view moves E1-ADA (physical climate risk) from
  not material to financial (2.97 -> 3.04). The choice of view matters at the threshold.

![Inherent vs current heatmap (fictional)](../assets/risk_example_heatmap.png)
![Risks by PESTLE category (fictional)](../assets/risk_example_pestle.png)

## Sources

* ISO 31000:2018 *Risk management - Guidelines*, clauses 6.4 (risk assessment) and 6.5.2 (treatment options).
* IEC 31010:2019 *Risk management - Risk assessment techniques* (consequence/likelihood matrix).
* Cox, L. A. (2008). What's wrong with risk matrices? *Risk Analysis* 28(2), 497-512.
* Aguilar, F. J. (1967). *Scanning the Business Environment*. Macmillan.
* TCFD (2017). *Recommendations of the Task Force on Climate-related Financial Disclosures*, Final Report, Table 1.
* ESRS 1, Commission Delegated Regulation (EU) 2023/2772, para 77 (time horizons).

## Limitations

* Ratings are judgements; the tool makes them traceable, not objective. Bands, appetite, review
  intervals and the probability map are tool choices.
* No quantitative risk model (no loss distributions, no correlation between risks); a heatmap is a
  screening and communication device.
* Opportunities are scored on the same grid but excluded from the appetite test.
