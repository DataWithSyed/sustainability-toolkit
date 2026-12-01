# FICTIONAL example: Plant North saving measures

Real discount rate 8.0 %, constant real prices electricity 0.220 EUR/kWh, natural_gas 0.055 EUR/kWh; emission factors electricity 0.17700 kg CO2e/kWh, natural_gas 0.18296 kg CO2e/kWh.

| id | measure | capex (EUR) | net annual saving (EUR) | simple payback (y) | NPV (EUR) | IRR | t CO2e/yr | EUR/t CO2e |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| M3 | Variable-speed drives on pumps and fans | 70,000 | 46,200 | 1.5 | 325,448 | 66.0 % | 37.2 | -1,023 |
| M2 | Compressed-air leak detection and repair | 12,000 | 24,400 | 0.5 | 85,422 | 202.5 % | 21.2 | -1,007 |
| M1 | LED lighting retrofit with presence control | 95,000 | 41,100 | 2.3 | 214,733 | 42.7 % | 31.9 | -894 |
| M6 | Rooftop PV 250 kWp (self-consumed) | 230,000 | 45,900 | 5.0 | 259,972 | 19.7 % | 38.9 | -625 |
| M4 | Boiler controls and pipe insulation (done 2025) | 40,000 | 5,550 | 7.2 | 7,505 | 11.0 % | 20.1 | -44 |
| M5 | Compressor heat recovery to process water | 60,000 | 6,350 | 9.4 | -5,647 | 6.4 % | 26.6 | 25 |
| M7 | Air-source heat pump for space heating | 280,000 | -8,100 | n/a | -359,527 | n/a | 50.2 | 730 |

Total capex 787,000 EUR; 5 of 7 measures have NPV > 0; 149.3 t CO2e/yr abated at negative cost; 226.1 t CO2e/yr if all were independent (they may not be).

Warnings:
- Plant North / natural_gas: measures M4, M5, M7 together save 660,000 kWh = 48 % of the 1,378,601 kWh baseline; savings on the same end use are not additive - appraise the combination
- Plant North / electricity: measures M1, M2, M3, M6 together save 730,000 kWh = 36 % of the 2,036,628 kWh baseline; savings on the same end use are not additive - appraise the combination


## Gas baseline (FICTIONAL meter data)

kWh = 41,671 + 401.4 x HDD per month (2023-01..2024-12, n = 24, R2 0.993, CV(RMSE) 3.8 %, net determination bias 0.0000 %).

2025 adjusted baseline 1,419,601 kWh, actual 1,293,600 kWh, avoided 126,001 kWh (8.9 %). ASHRAE Guideline 14 baseline criteria met.
