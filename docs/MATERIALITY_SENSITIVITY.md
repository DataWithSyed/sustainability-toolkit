# Materiality sensitivity: Monte-Carlo P(material)

`sustainkit.materiality.sensitivity` (v0.13.0) asks one question: **how often does a topic stay material when the inputs and settings move?**

A double materiality result depends on integer 1-5 ratings, survey answers, a survey blend share and two thresholds. ESRS 1 asks for impact and financial materiality assessments (section 3.4, paras 43-46; section 3.5, para 49). It does not prescribe numeric thresholds, a scoring formula or a way to treat rating uncertainty, so a topic that sits near a threshold can flip with a one-point change in one rating. This module makes that visible.

> This is a **sensitivity screen** with tool-choice ranges. It is not a statistical inference, and it is not a method prescribed by ESRS. The numbers below come from the **fictional** Example Manufacturing Co. assessment bundled with the package.

## Method

For each of `n_draws` draws (default 1,000, seeded):

1. **Ratings.** Each numeric topic rating (`scale`, `scope`, `irremediability`, `fin_magnitude`) gets an independent integer shock from {−d, …, +d} (default d = 1) and is clipped to [1, 5]. Likelihoods (`impact_likelihood`, `fin_likelihood`) move in steps of 0.1 × d and are clipped to [0, 1]. Actual impacts keep likelihood 1, and human-rights precedence (ESRS 1 para 45) is applied after the draw, exactly as in `score()`.
2. **Survey.** Each survey rating gets the same integer shock, clipped to [1, rating_scale].
3. **Settings.** The impact and financial thresholds are drawn independently from U(2.5, 3.5). The impact and financial survey-blend shares are drawn from U(0.1, 0.5). Both ranges are tool choices around the defaults of 3.0 and 0.3.
4. The perturbed inputs are re-validated. Invalid draws are discarded and counted. The draw is scored with the unchanged `score()` function.

Per topic the output reports:

| column | meaning |
|---|---|
| `p_material` | share of draws in which the topic is material (either axis at or above its threshold) |
| `p_material_se` | Monte-Carlo standard error √(p(1−p)/n), the sampling noise of the screen itself |
| `p_same_quadrant` | share of draws in the baseline quadrant (double / impact / financial / not material) |
| `p_crosses` | share of draws whose classification differs from the baseline |
| `fragile` | 0.1 ≤ p_material ≤ 0.9 (tool choice) |
| `mean_impact`, `mean_financial` | mean scores over the draws |

`drivers()` repeats the run with **one channel at a time** (ratings, survey, thresholds, blends) and returns `p_ratings`, `p_survey`, `p_thresholds` and `p_blends`. These show *why* a topic is fragile.

With every channel switched off, each draw equals the deterministic `score()` result (tested). With only the threshold channel on, the share matches the analytic uniform probability (tested).

The Monte-Carlo propagation follows the general approach of JCGM 101:2008, *Evaluation of measurement data — Supplement 1 to the "Guide to the expression of uncertainty in measurement" — Propagation of distributions using a Monte Carlo method*. The input distributions here are not measured; they are screening choices.

## Usage

```bash
sustainkit materiality example assessment.xlsx
sustainkit materiality sensitivity assessment.xlsx --draws 1000 --drivers \
    --csv sensitivity.csv --markdown sensitivity.md --out sensitivity.png
# options: --rating-delta 0|1|2, --no-survey-shock, --threshold-range 2.75 3.25,
#          --blend-range 0.2 0.4, --fixed-thresholds, --fixed-blends, --seed
```

```python
from sustainkit.materiality import load_example
from sustainkit.materiality import sensitivity as sens

data = load_example()
res = sens.run(data, config=sens.SensitivityConfig(n_draws=1000, seed=0))
res["topics"][["topic_id", "p_material", "p_crosses", "fragile"]]
sens.drivers(data)                     # one channel at a time
sens.plot_probability(res, "sensitivity.png")
```

## Fictional example result (1,000 draws, seed 0, defaults)

![P(material), fictional example](../assets/materiality_sensitivity_example.png)

All 1,000 draws were accepted. Of the 19 topics, **7 are fragile**, 3 are stable material (P > 0.9) and 9 are stable not material (P < 0.1). Three of the six topics material at baseline are fragile:

| topic | baseline | P(material) | ratings only | survey only | thresholds only | blends only |
|---|---|---:|---:|---:|---:|---:|
| S1-TRN training and skills | impact (3.02 / 2.23) | **0.54** | 0.68 | 0.58 | 0.50 | 1.00 |
| E5-INF virgin metal and plastic inputs | impact (3.31 / 2.63) | 0.79 | 0.90 | 1.00 | 0.83 | 1.00 |
| E1-ENE energy consumption | financial (2.66 / 3.63) | 0.86 | 0.90 | 1.00 | 1.00 | 1.00 |
| E1-ADA physical climate risk | not material (1.74 / 2.97) | **0.43** | 0.44 | 0.02 | 0.49 | 0.45 |
| E3-WAT water in stressed sites | not material (2.67 / 1.11) | 0.23 | 0.14 | 0.00 | 0.17 | 0.00 |
| S1-EQ gender equality and equal pay | not material (2.68 / 1.30) | 0.23 | 0.14 | 0.00 | 0.18 | 0.00 |
| S4-SAF product safety | not material (1.61 / 2.72) | 0.20 | 0.22 | 0.00 | 0.23 | 0.21 |

Reading the example:

- **S1-TRN** is material at baseline by 0.02 points. It is effectively a coin flip (P = 0.54, MC s.e. 0.016), and its own ratings, the survey and the threshold can each flip it. The blend share cannot.
- **E1-ADA** is *not* material at baseline but is material in 43 % of draws. Its financial score of 2.97 sits 0.03 points below the threshold, so the rating, threshold and blend channels each move it about half the time. The survey alone almost never does (0.02).
- **E1-MIT** (double, 3.94 / 3.89), **S1-HS** and **S2-FOR** stay material in at least 99.5 % of draws. Nine topics are never or almost never material.
- A practical use is to send the fragile topics back for a second rating round or an expert review, and to document the threshold choice for them.

Full table: [`assets/materiality_sensitivity_example.csv`](../assets/materiality_sensitivity_example.csv). Summary: [`assets/materiality_sensitivity_example.md`](../assets/materiality_sensitivity_example.md).

## Limitations

- Shocks are independent across ratings and respondents. Correlated rater bias (one analyst rating everything one point high) is not modelled. Use a larger `rating_delta` as a crude stress.
- The IRO register roll-up (`assessed=`) is passed through unperturbed. Only the topic-table ratings and the survey are shocked. Shocking IRO-level ratings is not implemented yet (incomplete).
- Survey answers are shocked but not resampled. A respondent bootstrap is not implemented.
- The fragile band (0.1-0.9), the shock size and the threshold and blend ranges are tool choices. Report them alongside any result.
