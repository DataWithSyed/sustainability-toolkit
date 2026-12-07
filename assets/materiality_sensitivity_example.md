# Materiality sensitivity, fictional Example Manufacturing Co.

Monte-Carlo sensitivity of the material / not-material classification. This is a **sensitivity screen**, not a statistical inference and not a method prescribed by ESRS 1. Default shock and threshold ranges are **tool choices**.

- Draws: 1000 accepted / 1000 requested (0 rejected).
- Rating shock: integer ±1 on 1-5 ratings and on the survey.
- Threshold range: [2.5, 3.5] (baseline impact 3.0, financial 3.0).
- Survey-blend range: [0.1, 0.5].
- Fragile topics (0.1 ≤ P(material) ≤ 0.9): **7**. Stable material (P > 0.9): 3. Stable not-material (P < 0.1): 9.

| topic_id | topic | baseline | P(material) | P(same quadrant) | P(crosses) | fragile |
|---|---|---|---:|---:|---:|---|
| S1-TRN | Training and skills development | impact / material | 0.54 | 0.47 | 0.46 | yes |
| E1-ADA | Physical climate risk to plants | not material / not material | 0.43 | 0.57 | 0.43 | yes |
| E3-WAT | Water withdrawal in water-stressed sites | not material / not material | 0.23 | 0.77 | 0.23 | yes |
| S1-EQ | Gender equality and equal pay | not material / not material | 0.23 | 0.77 | 0.23 | yes |
| E5-INF | Virgin metal and plastic inputs | impact / material | 0.79 | 0.54 | 0.21 | yes |
| S4-SAF | Product safety for end-users | not material / not material | 0.20 | 0.80 | 0.20 | yes |
| E1-ENE | Energy consumption and efficiency | financial / material | 0.85 | 0.64 | 0.14 | yes |
| E2-AIR | Air emissions from coating lines | not material / not material | 0.08 | 0.92 | 0.08 |  |
| E2-SOC | Substances of concern in products | not material / not material | 0.06 | 0.94 | 0.06 |  |
| E5-WST | Production waste and scrap | not material / not material | 0.01 | 0.99 | 0.01 |  |
| G1-SUP | Supplier relationships and payment practices | not material / not material | 0.01 | 0.99 | 0.01 |  |
| E1-MIT | GHG emissions from operations and energy use | double / material | 0.99 | 0.88 | 0.01 |  |
| S3-COM | Local community nuisance (noise, traffic) | not material / not material | 0.00 | 1.00 | 0.00 |  |
| G1-COR | Corruption and bribery | not material / not material | 0.00 | 1.00 | 0.00 |  |
| S2-FOR | Forced labour risk in raw-material supply | impact / material | 1.00 | 1.00 | 0.00 |  |
| E4-LND | Land use and biodiversity near sites | not material / not material | 0.00 | 1.00 | 0.00 |  |
| G1-WHB | Protection of whistle-blowers | not material / not material | 0.00 | 1.00 | 0.00 |  |
| S1-HS | Occupational health and safety | impact / material | 1.00 | 0.98 | 0.00 |  |
| S4-PRI | Customer data privacy | not material / not material | 0.00 | 1.00 | 0.00 |  |
