# Water: site balance, ESRS E3-4 / GRI 303 metrics, intensity (v0.14)

`sustainkit.water` turns a simple table of metered or estimated water flows into a site water balance, the ESRS E3-4 quantities and GRI 303 breakdowns. It checks whether each site's balance closes.

## Inputs

**Flows** (CSV or Excel), one row per flow:

| Column | Meaning |
|---|---|
| `site_id`, `year` | site and reporting year |
| `flow` | `withdrawal`, `discharge`, `recycled` (recycled and reused), `storage_start`, `storage_end`, `loss` |
| `category` | withdrawal / discharge: `surface`, `groundwater`, `seawater`, `produced`, `third_party`, `rainwater` (GRI 303-3/303-4 categories; rainwater is a tool addition). Loss: `evaporation`, `product`, `other` |
| `quality` | `freshwater` (<= 1,000 mg/L total dissolved solids, GRI 303) or `other` |
| `volume_m3` | positive volume in m3 |
| `basis` | `measured`, `estimated` or `modelled` (ESRS E3 AR 29 asks how much is measured) |

**Sites** (optional): `site_id`, `water_stress` (WRI Aqueduct baseline water stress category: low, low-medium, medium-high, high, extremely high, arid and low water use, unknown) and `at_water_risk` (optional true/false). No Aqueduct data is bundled. Look up each site yourself and record the source.

**Revenue** (optional): `year`, `net_revenue_eur_m`, and optionally `production`, `production_unit`.

## Calculations

- **Consumption** = withdrawal - discharge (GRI 303-5; ESRS E3-4 para 28(a)).
- **Areas at water risk** (para 28(b)): sites with Aqueduct baseline water stress *high* (40-80 %) or *extremely high* (> 80 %), or flagged `at_water_risk`. Per AR 28, only areas identified as material belong here. That judgement stays with the user (the flag).
- **Recycled and reused** (28(c)), **stored at year end and change in storage** (28(d)).
- **Intensity** (para 29): consumption in m3 per EUR million net revenue. An optional second intensity per production unit (AR 31).
- **Balance closure (tool choice):** unaccounted = consumption - change in storage - reported losses. Above a tolerance (default 10 % of withdrawal, `--tolerance`) a warning is raised, because this usually means a missing meter, an unrecorded loss or a leak.
- Freshwater share of withdrawal, recycling rate (recycled / (withdrawal + recycled), a tool definition), share of measured volumes and year-on-year change.
- Validation: unknown flow types, negative volumes and unknown stress categories are errors. Negative consumption, missing quality, missing site or revenue data and a half-reported storage pair are warnings. Incomplete metrics are reported as incomplete rather than guessed.

## Example (FICTIONAL Example Manufacturing Co., two sites)

```bash
sustainkit water example water_example
sustainkit water balance water_example/flows.csv --sites water_example/sites.csv --revenue water_example/revenue.csv \
    --markdown water.md --chart water.png --csv water_totals.csv
```

| Year | Withdrawal m3 | Discharge m3 | Consumption m3 | in areas at water risk | Recycled m3 | Change in storage | m3 / EUR m |
|---|---|---|---|---|---|---|---|
| 2024 | 91,500 | 66,500 | 25,000 | 13,500 | 8,500 | +300 | 297.6 |
| 2025 | 84,800 | 59,000 | 25,800 | 15,300 | 14,700 | +200 | 291.5 |

Consumption rises by 3.2 % even though withdrawal falls, because the high-stress plant discharges less. The balance at that plant does not close in 2025: 3,850 m3 (13.1 % of withdrawal) is unaccounted for, and the tool flags it. The plant in the low-medium stress area closes within 1.1 %.

![Water balance, fictional example](../assets/water_example_balance.png)

## Not covered yet

Monthly balances and seasonality, water-quality parameters of discharges (GRI 303-4 substances of concern), a practice checklist score, and an import of Aqueduct values. These are recorded in the ROADMAP.

## Sources

- GRI 303: Water and Effluents 2018 (disclosures 303-3 withdrawal, 303-4 discharge, 303-5 consumption).
- ESRS E3 Water and marine resources, Commission Delegated Regulation (EU) 2023/2772, Annex I: E3-4 paras 26-29 and AR 28-31.
- WRI Aqueduct 4.0 baseline water stress categories (World Resources Institute). Values must be looked up per site by the user.
