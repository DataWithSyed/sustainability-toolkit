# Impact: environmental impact screening

`sustainkit impact` screens an **environmental aspects and impacts register**. Each row is one
aspect of an activity, recorded as an **input** (energy, water, materials, hazardous substances) or an
**output** (emissions to air, greenhouse gases, discharges to water, waste, noise, products), with the
environmental impact it can cause and screening ratings. The module scores significance, flags
significant aspects, summarises by aspect category, builds an inputs / outputs inventory from the
reported quantities and ranks improvement priorities.

It is a screening aid. It is not a life-cycle assessment (ISO 14040/14044), not an environmental
impact assessment under EIA legislation, and not a compliance determination.

## Register columns

| Column | Required | Meaning |
|---|---|---|
| `aspect_id` | yes | unique ID |
| `activity` | yes | activity or process |
| `flow_type` | yes | `input` or `output` |
| `aspect` | yes | environmental aspect (the interaction with the environment) |
| `impact` | yes | environmental impact the aspect can cause |
| `site`, `category` | no | site; aspect category (see below), blank = uncategorised |
| `operating_condition` | no | `normal`, `abnormal` (start-up, shut-down, maintenance) or `emergency`; blank = normal |
| `condition` | no | `actual` or `potential`; blank = actual |
| `severity`, `likelihood`, `extent` | no | ratings 1-5 in steps of 0.5 |
| `legal_requirement` | no | `yes` / `no` |
| `compliance_status` | no | `compliant`, `non-compliant`, `unknown`, `not applicable`; blank = unknown if legal, else not applicable |
| `existing_controls`, `improvement`, `owner`, `evidence`, `notes` | no | free text |
| `quantity`, `unit` | no | inventory quantity and its unit (a quantity without a unit is rejected) |

Categories: `energy`, `water`, `materials`, `air`, `ghg`, `water_discharge`, `waste`, `hazardous`,
`noise`, `land`, `product` (aliases such as "wastewater" or "climate" are accepted; `sustainkit impact categories`).

The register follows the aspects-and-impacts approach of environmental management systems
(ISO 14001:2015 clause 6.1.2 asks organisations to determine their environmental aspects, the impacts
and the significance criteria, and to consider normal, abnormal and emergency conditions). ISO 14001
does not prescribe a scoring formula, so the formula, bands, threshold and legal override below are
**tool choices** that users should adapt to their own criteria.

## Significance

```
score = severity x likelihood x extent        (1-125)
```

| Rating | 1 | 5 |
|---|---|---|
| severity | negligible | severe or irreversible |
| likelihood | rare | continuous or certain |
| extent | local, within the site | global |

* A blank `extent` is treated as 1 (local) and flagged in the warnings.
* A blank `severity` or `likelihood` makes the aspect **incomplete**: it is listed, not scored and not
  ranked, and never counted as 0. `n/a` also leaves the rating unscored.
* Bands: score < 8 low, 8 to < 18 medium, 18 to < 45 high, >= 45 very high.
* An aspect is **significant** if its score is at least `--threshold` (default 18), or if it has a legal
  or permit requirement whose compliance status is not `compliant` (non-compliant or unknown). This
  legal override can be switched off with `--no-legal-override`.
* Priorities: significant aspects ranked by score (descending), then by ID.

Validation lists **all** problems at once: missing columns, blank required fields, duplicate IDs,
unknown flow types, categories, conditions or compliance values, ratings outside 1-5 or not in half
steps, non-numeric or negative quantities, and quantities without units.

## Outputs

* aspect table (`--csv`): ratings, score, band, significance and reason, legal status.
* ranked priorities (`--priorities-csv`).
* inputs / outputs inventory (`--inventory-csv`): quantities summed by flow type, category and unit.
  Units are never converted and aspects without a quantity are not estimated.
* `--json`, `--markdown`, and a bar chart of aspect scores coloured by band (`--chart`).

## Usage

```bash
sustainkit impact example impact_example
sustainkit impact screen impact_example/aspects_register.csv --markdown impact.md --chart impact.png \
    --csv aspects.csv --priorities-csv priorities.csv --inventory-csv inventory.csv
sustainkit impact screen register.xlsx --sheet Register --threshold 24 --no-legal-override
sustainkit impact categories
```

## Fictional example

The bundled example (`src/sustainkit/impact/data/example/`) is **FICTIONAL**: a made-up
"Example Manufacturing Co.", Plant North, with 20 aspects. Results:

* 20 aspects (7 inputs, 13 outputs); 19 scored, 1 incomplete (E17, boiler NOx, likelihood not rated).
* 11 significant at threshold 18: 10 by score and 1 by legal override (E18, WEEE waste, score 12,
  legal requirement non-compliant).
* Bands: 1 low, 8 medium, 7 high, 3 very high, 1 incomplete. Mean score of scored aspects 26.4.
* Top priorities: E03 CO2 from furnace flue gas (100), E02 natural gas combustion (80),
  E01 electricity use by machine tools (45).
* 13 aspects have a legal or permit requirement; 2 non-compliant (E06, E18), 1 unknown (E14).
* E15 has no extent rating (treated as 1, flagged). E03 and E18 are significant but have no recorded improvement.
* Inventory (as reported): energy inputs 22,700 MWh/yr, water input 31,000 m3/yr, discharges
  26,500 m3/yr, waste outputs 655 t/yr, GHG 3,700 t CO2e/yr.

![Environmental impact screening, fictional example](../assets/impact_example_aspects.png)

## Limitations

* Ratings are subjective expert judgements; results depend on the chosen scales, bands and threshold.
* No characterisation factors or life-cycle inventory data are bundled; quantities are only summed as reported.
* Significance does not weight abnormal or emergency conditions differently; record them and review them separately.
* Legal status is user-supplied; the tool does not check permits or legislation.
