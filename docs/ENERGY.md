# energy: baseline, avoided energy, measure appraisal and MACC (v0.8.0)

Three things a site energy review needs, in one module:

1. a **baseline** that explains monthly use by weather (degree days) and activity (production),
2. **avoided energy** in a reporting period (what use would have been without the measures),
3. an **appraisal** of saving measures (payback, NPV, IRR) and a **marginal abatement cost curve**
   that uses the emission factors of the `ghg` module.

```bash
sustainkit energy example --out energy_example         # FICTIONAL Plant North example
sustainkit energy baseline meter.csv --site "Plant North" --carrier natural_gas --variables hdd \
    --baseline-start 2023-01 --baseline-end 2024-12 --report-start 2025-01 --report-end 2025-12 \
    --csv avoided.csv --chart baseline.png
sustainkit energy appraise measures.csv --prices electricity=0.22,natural_gas=0.055 \
    --discount-rate 0.08 --markdown measures.md --chart macc.png
```

## 1. Baseline

Input: one row per site, carrier and month: `site, carrier, period (YYYY-MM), kwh` plus any
drivers (`hdd`, `cdd`, `production_units`, ...). Validation lists every problem at once (bad
periods, non-numeric values, negative kWh or degree days, duplicate months).

Model: ordinary least squares `kWh = b0 + b1 x1 + ...` over the baseline months, with the variables
you choose (`--variables hdd+production_units`). Fit statistics follow **ASHRAE Guideline 14-2014**
and use n - p degrees of freedom (p = parameters incl. intercept):

| Statistic | Definition | Guideline 14-2014 criterion |
|---|---|---|
| CV(RMSE) | sqrt(sum((y - yhat)^2) / (n - p)) / mean(y) | <= 20 % with < 12 months of post-retrofit data, 25 % for 12-60 months, 30 % beyond (clause 5.3.2.1(e)) |
| NMBE | sum(y - yhat) / ((n - p) mean(y)) | reported only |
| Net determination bias | sum(yhat - y) / sum(y) | <= 0.005 % (clause 5.2.10) |
| R2 | 1 - SSres / SStot | reported only |

`g14_check()` applies the two criteria plus "at least 12 baseline months". The clause numbers and
limits are as quoted by Granderson & Price (LBNL-6962E, 2013); the guideline's fractional savings
uncertainty test is **not implemented**, so passing `g14_check()` is necessary, not sufficient, for a
Guideline 14 claim. An OLS fit with an intercept has zero net bias by construction.

Degree days are an **input**; no weather data are bundled. `degree_days_from_temperatures()` turns
daily mean temperatures into monthly HDD / CDD with the simple daily-mean method (tool choice; more
precise methods using daily max/min exist). The default heating base of 15.5 degC is the traditional
UK convention described in CIBSE TM41:2006 *Degree-days: theory and application*; the 22 degC cooling
base is a tool default. Choose the base that fits the building.

## 2. Avoided energy

`avoided_energy(model, data, start, end)` runs the baseline model with the reporting period's
drivers (the *adjusted baseline*) and subtracts metered use, month by month. This is the "avoided
energy use" approach of the IPMVP (EVO, *IPMVP Core Concepts*, 2022), Option C (whole facility).
Non-routine changes (a new production line, a building extension) must be adjusted for by the user;
the tool does not detect them.

## 3. Measure appraisal and MACC

Measure register: `id, name, capex, lifetime_years` + one or more `saving_<carrier>_kwh` columns
(negative = extra use, e.g. a heat pump's electricity) + optional `site, annual_om_change` (positive =
extra cost). Validation lists every problem (negative capex, non-integer lifetimes, rows with no
saving, duplicate ids). Prices per carrier are an input.

Per measure: annual energy value, net annual saving (energy value - O&M change), simple payback,
discounted payback, NPV, IRR (bisection; `n/a` when no sign change), annual and lifetime t CO2e,
equivalent annual cost `EAC = capex x CRF(r, L) + O&M change - energy value` and abatement cost
`EAC / annual t CO2e` (negative = the measure saves money while cutting emissions).

Emission factors come from `sustainkit.ghg` (UK Government GHG Conversion Factors 2025, OGL v3.0):
`electricity` -> `Electricity: UK` 0.17700 kg CO2e/kWh (Scope 2, location-based), `natural_gas` ->
`Natural gas` 0.18296 kg CO2e/kWh (gross CV, Scope 1). Other carriers need a `mapping` to a factor in
the table or a `factor_overrides` value; unmapped carriers are an error, never a silent zero.

Conventions (tool choices): real discount rate (default 8 %), constant real prices, end-of-year cash
flows, no residual value, no tax, no financing; constant emission factors over the lifetime (a falling
grid factor would reduce the abatement of electricity savings and of PV, and raise it for heat pumps);
Scope 1 and 2 only (no WTT / T&D); measures appraised **independently**. Measures that save the same
end use are not additive; with `baseline_kwh`, a warning is raised when a site's measures on one
carrier together exceed 30 % of its baseline use (threshold is a tool choice). Measures with no net
CO2e reduction are left out of the MACC with a warning.

The MACC (`plot_macc`) draws each measure as a bar: width = annual t CO2e, height = cost per t CO2e,
sorted from cheapest to dearest.

## FICTIONAL example (Plant North, Example Manufacturing Co.)

All data are invented (see `src/sustainkit/energy/data/example/README.md`; generator
`examples/make_energy_example.py`). Prices electricity 0.22, gas 0.055 EUR/kWh, 8 % real.

**Gas baseline** 2023-01..2024-12: kWh = 41,671 + 401.4 x HDD per month, n = 24, R2 0.993,
CV(RMSE) 3.8 % (limit 25 % for a 12-month reporting period), net bias 0.0000 %: criteria met.
2025: adjusted baseline 1,419,601 kWh, actual 1,293,600 kWh, **avoided 126,001 kWh (8.9 %)**. The
generator applied an 8.5 % cut from January 2025, so the estimate is 0.4 points high from noise. The
electricity baseline (production + HDD, CV(RMSE) 2.6 %) shows avoided -10,208 kWh (-0.5 %), i.e. no
saving, which is right: no electricity measure was installed.

![Gas baseline, fictional](../assets/energy_example_baseline.png)

**Measures** (independent appraisal):

| id | measure | capex (EUR) | simple payback (y) | NPV (EUR) | IRR | t CO2e/yr | EUR/t CO2e |
|---|---|---:|---:|---:|---:|---:|---:|
| M3 | Variable-speed drives on pumps and fans | 70,000 | 1.5 | 325,448 | 66.0 % | 37.2 | -1,023 |
| M2 | Compressed-air leak detection and repair | 12,000 | 0.5 | 85,422 | 202.5 % | 21.2 | -1,007 |
| M1 | LED lighting retrofit with presence control | 95,000 | 2.3 | 214,733 | 42.7 % | 31.9 | -894 |
| M6 | Rooftop PV 250 kWp (self-consumed) | 230,000 | 5.0 | 259,972 | 19.7 % | 38.9 | -625 |
| M4 | Boiler controls and pipe insulation (done 2025) | 40,000 | 7.2 | 7,505 | 11.0 % | 20.1 | -44 |
| M5 | Compressor heat recovery to process water | 60,000 | 9.4 | -5,647 | 6.4 % | 26.6 | 25 |
| M7 | Air-source heat pump for space heating | 280,000 | n/a | -359,527 | n/a | 50.2 | 730 |

5 of 7 measures have NPV > 0; 149.3 t CO2e/yr is abated at negative cost. The heat pump cuts the most
CO2e but costs money at these prices: it saves 400,000 kWh of gas (22,000 EUR) but buys 130,000 kWh of
electricity (28,600 EUR), so the net annual saving is negative before capex. Both interaction warnings
fire: gas measures M4, M5 and M7 claim 48 % of the gas baseline, electricity measures 36 % - the sum
of 226.1 t CO2e/yr is not a valid combined figure.

![MACC, fictional](../assets/energy_example_macc.png)

## Sources

- ASHRAE Guideline 14-2014, *Measurement of Energy, Demand, and Water Savings* (clauses 5.2.10 and
  5.3.2.1(e) as quoted in J. Granderson and P. N. Price, *Development and Application of a Statistical
  Methodology to Evaluate the Predictive Accuracy of Building Energy Baseline Models*, LBNL-6962E, 2013).
- Efficiency Valuation Organization (EVO), *International Performance Measurement and Verification
  Protocol: IPMVP Core Concepts* (2022).
- CIBSE TM41:2006, *Degree-days: theory and application*.
- UK Government GHG Conversion Factors for Company Reporting 2025, flat file v1 (DESNZ), OGL v3.0.
