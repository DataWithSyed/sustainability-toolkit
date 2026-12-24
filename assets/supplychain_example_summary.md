# Supplier risk screening - Example Manufacturing Co. (FICTIONAL)

FICTIONAL example data unless your own register was used. Country risk: Worldwide Governance Indicators, World Bank, 2025 revision, year 2024 (CC BY 4.0). Weights, bands and audit points are tool choices.

* Suppliers: 14 (6 critical); screened 13, incomplete 0, unscreened 1
* Spend: 8,125,000 EUR; spend in high / very high risk: 2,770,000 EUR (34.1%); spend of unscreened or incomplete suppliers: 45,000 EUR
* Spend-weighted composite risk (screened suppliers): 36.5
* Critical suppliers in high / very high risk: 3
* Weights: country 0.4, sector 0.2, audit 0.25, conduct 0.15

## Warnings

* no WGI country score for ['XXX']; those suppliers have no country-risk dimension

## Suppliers

| Supplier | Country | Category | Spend (EUR) | Critical | Country | Sector | Audit | Conduct | Composite | Band | Status | Priority |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S05 Example Minerals SARL | COD | minerals | 410,000 | yes | 73 | 90 | 100 | 50 | 80 | very high | screened | priority |
| S10 Example Cotton Trading | PAK | textiles | 150,000 | no | 64 | 75 |  |  | 68 | high | screened | review |
| S12 Example Coatings Ltd | TUR | coatings | 260,000 | no | 55 | 60 | 67 | 100 | 66 | high | screened | review |
| S03 Example Textiles Ltd | BGD | textiles | 640,000 | yes | 63 | 75 | 67 | 0 | 57 | high | screened | priority |
| S04 Example Electronics Co. | CHN | electronics | 1,310,000 | yes | 48 | 60 |  | 50 | 52 | high | screened | priority |
| S09 Example Fasteners Ltd | IND | fasteners | 290,000 | no | 47 | 50 |  |  | 48 | medium | screened | routine |
| S14 Example Plastics SA | MEX | plastics | 210,000 | no | 55 | 40 | 33 | 0 | 38 | medium | screened | routine |
| S08 Example Chemicals S.p.A. | ITA | chemicals | 770,000 | yes | 32 | 65 |  | 0 | 35 | medium | screened | monitor |
| S02 Example Castings Sp. z o.o. | POL | castings | 920,000 | yes | 32 | 55 | 33 | 0 | 32 | medium | screened | monitor |
| S11 Example Machining s.r.o. | CZE | machining | 330,000 | no | 24 | 35 | 0 |  | 20 | low | screened | routine |
| S07 Example Logistics BV | NLD | logistics | 560,000 | no | 17 |  | 33 | 0 | 19 | low | screened | routine |
| S01 Example Steel GmbH | DEU | steel | 1,850,000 | yes | 20 | 45 | 0 | 0 | 17 | low | screened | routine |
| S06 Example Packaging AB | SWE | packaging | 380,000 | no | 16 | 20 | 0 | 0 | 10 | low | screened | routine |
| S13 Example Office Supplies | XXX | services | 45,000 | no |  |  |  |  |  | unscreened | unscreened | collect data |

## Countries

| Country | Suppliers | Spend (EUR) | WGI governance score | Country risk | Band |
|---|---|---|---|---|---|
| DEU Germany | 1 | 1,850,000 | 80 | 20 | low |
| CHN China | 1 | 1,310,000 | 52 | 48 | medium |
| POL Poland | 1 | 920,000 | 68 | 32 | medium |
| ITA Italy | 1 | 770,000 | 68 | 32 | medium |
| BGD Bangladesh | 1 | 640,000 | 37 | 63 | high |
| NLD Netherlands | 1 | 560,000 | 83 | 17 | low |
| COD Congo, Dem. Rep. | 1 | 410,000 | 27 | 73 | high |
| SWE Sweden | 1 | 380,000 | 84 | 16 | low |
| CZE Czechia | 1 | 330,000 | 76 | 24 | low |
| IND India | 1 | 290,000 | 53 | 47 | medium |
| TUR Türkiye | 1 | 260,000 | 45 | 55 | high |
| MEX Mexico | 1 | 210,000 | 45 | 55 | high |
| PAK Pakistan | 1 | 150,000 | 36 | 64 | high |
| XXX  | 1 | 45,000 |  |  | unscreened |
