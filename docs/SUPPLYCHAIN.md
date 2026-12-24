# Supply chain: supplier register and risk screening

`sustainkit supplychain screen` reads a supplier register and screens each supplier on four risk dimensions. It reports a composite risk, a risk band, a screening status and a follow-up priority, plus spend exposure by band and by country. It is a screening aid for due diligence, not an audit, rating, certification or legal advice.

## Sources

- **Country risk:** World Bank, *Worldwide Governance Indicators*, 2025 revision, year 2024, CC BY 4.0. Six dimensions: Voice and Accountability, Political Stability and Absence of Violence/Terrorism, Government Effectiveness, Regulatory Quality, Rule of Law, Control of Corruption. Governance scores run from 0 to 100, where higher means better governance. See `src/sustainkit/supplychain/data/SOURCES.md`.
- **Context:** OECD, *OECD Due Diligence Guidance for Responsible Business Conduct* (2018), steps 2-4 (identify and assess, cease/prevent/mitigate, track); ESRS S2 *Workers in the value chain* and ESRS G1-2 *Management of relationships with suppliers* (Commission Delegated Regulation (EU) 2023/2772).
- None of these documents defines a scoring method. The weights, bands, audit points and priority rules are **tool choices**.

## Register columns

| Column | Meaning |
|---|---|
| `supplier_id` | unique id (required) |
| `name`, `category`, `tier`, `notes` | free text |
| `country_iso3` | World Bank / ISO 3166-1 alpha-3 code (required) |
| `annual_spend_eur` | annual spend, used for spend exposure |
| `critical` | yes/no: critical supplier |
| `sector_risk` | user-supplied sector/category risk 0-100 (no sector index is bundled) |
| `audit_result` | `pass`, `minor`, `major`, `fail`, or blank / `none` = not audited |
| `code_of_conduct` | `signed`, `requested`, `refused`, or blank = unknown |

All problems are listed together: duplicate ids, codes that are not three letters, non-numeric spend, sector risk outside 0-100, and unknown audit or conduct values.

## Scoring

| Dimension | Risk points (0-100, higher = more risk) | Default weight |
|---|---|---|
| country | 100 - mean of the available WGI 0-100 scores of the chosen dimensions (default all six) | 0.40 |
| sector | user value | 0.20 |
| audit | pass 0, minor 33, major 67, fail 100 | 0.25 |
| conduct | signed 0, requested 50, refused 100 | 0.15 |

- The composite is the weighted mean over the dimensions **known** for that supplier. Unknown dimensions are left out, never counted as 0.
- A supplier with less than 50 % of the total weight known (`--min-coverage`) is **incomplete**. A supplier with nothing known is **unscreened**.
- A country missing from the WGI is reported in a warning, and its suppliers get no country dimension.
- Bands: low < 25, medium 25-50, high 50-75, very high >= 75.
- Priority: `priority` = screened, high/very high and critical; `review` = screened, high/very high, not critical; `monitor` = critical and medium; `routine` otherwise; `collect data` = incomplete or unscreened.

## Fictional example

Example Manufacturing Co. (FICTIONAL): 14 invented suppliers. The countries are real, so the country risk uses real WGI 2024 scores. One row has the invalid code `XXX` on purpose.

- 13 screened, 1 unscreened (`XXX`); bands: 4 low, 4 medium, 4 high, 1 very high.
- Highest: S05 (COD, critical, failed audit) at 79.5, very high.
- 34.1 % of spend is with screened high / very high risk suppliers; 3 critical suppliers are high or very high.
- Spend-weighted composite risk of screened suppliers: 36.5.
- Country risk only (`--weights country=1,sector=0,audit=0,conduct=0`): 5 high, 0 very high, 20.6 % of spend in high/very high.
- Rule of law + control of corruption only (`--wgi-dims rl,cc`): 37.7 % of spend in high/very high.

![Supplier screening, fictional example](../assets/supplychain_example_suppliers.png)

## CLI

```bash
sustainkit supplychain example supplychain_example
sustainkit supplychain screen supplychain_example/supplier_register.csv --csv suppliers.csv --countries-csv countries.csv \
    --markdown screening.md --json screening.json --chart suppliers.png
sustainkit supplychain screen register.xlsx --weights country=0.5,sector=0.2,audit=0.2,conduct=0.1 --wgi-dims rl,cc
sustainkit supplychain countries --csv wgi_country_risk.csv
```

## Limitations

- WGI measures governance at country level. It is not a human-rights, labour or environmental risk index, and it says nothing about an individual supplier.
- Sector risk is whatever the user supplies. Commodity-level risk data is not bundled.
- Supplier tiers below tier 1 are not traced through the chain. Year-on-year comparison and an engagement tracker are not included yet.
