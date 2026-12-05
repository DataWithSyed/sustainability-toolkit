# `sustainkit.regwatch`: regulatory watchlist

A watchlist of regulatory obligations. Each row has a citation, a deadline and an applicability
rule that is tested against a company profile. The module computes the status of every
obligation, expands recurring deadlines, warns about stale sources and exports calendar
reminders (`.ics`). Added in 0.11.0.

**Not legal advice.** The tool never invents a date. It computes the next occurrence of what a
row says and how close that date is. Dates and thresholds come from the cited sources as of each
row's `verified_on` date. Directives apply through national law, and acts get amended (EUDR was
postponed twice), so re-check the sources.

```bash
sustainkit regwatch example regwatch_example/          # cited example watchlist + FICTIONAL profile
sustainkit regwatch check regwatch_example/watchlist.csv --profile regwatch_example/profile.csv \
    --as-of 2026-12-05 --markdown watch.md --csv watch.csv --ics deadlines.ics \
    --upcoming upcoming.csv --chart timeline.png
```

```python
from sustainkit.regwatch import check, load_profile, load_watchlist

res = check(load_watchlist("watchlist.csv"), load_profile("profile.csv"), as_of="2026-12-05")
res.table; res.counts(); res.missing_profile_keys(); res.upcoming(years=5); res.to_ics("deadlines.ics")
```

## Watchlist input

One row per obligation (CSV or Excel). A regulation can have several rows, e.g. one per size tier.

| Column | Required | Meaning |
|---|---|---|
| `item_id`, `regulation`, `obligation` | yes | unique id, the act, what has to be done |
| `due_date` | yes | ISO date `YYYY-MM-DD`; for a recurring obligation, the first occurrence |
| `applies_if` | no | applicability rule (below); empty = applies to everyone |
| `recurrence` | no | `none` (default), `annual`, `triennial` or `<n>y` |
| `status` | no | `open` (default), `in_progress`, `done` (one-off only), `not_applicable` (manual override) |
| `last_done` | no | date the latest occurrence was completed (recurring obligations) |
| `lead_days` | no | reminder lead time and due-soon window for this row (default 90) |
| `source_ref`, `source_url`, `verified_on` | no, but recommended | citation and the date it was last checked; missing or older than 180 days -> warning |
| `jurisdiction`, `topic`, `owner`, `notes` | no | context |

Validation lists every problem at once: duplicate ids, empty required fields, non-ISO dates,
unknown recurrence or status, rules that do not parse, non-integer lead days and non-http URLs.

## Company profile and applicability rules

The profile is a `key,value` CSV (or JSON / dict). Values are typed: `true/false/yes/no` become
booleans and numbers become floats. Blank values are kept as missing.

Rules are a small expression language, parsed with Python's `ast`. Nothing is executed. Only
names, numbers, strings, booleans, lists, the comparisons `== != < <= > >= in not in` (including
chains such as `150 <= employees <= 249`), `and`, `or` and `not` are allowed:

```text
employees > 1000 and turnover_eur_m > 450
cbam_goods_import_t > 50 or imports_hydrogen_or_electricity
eudr_role in ['downstream_operator', 'trader'] or (eudr_role == 'operator' and enterprise_size in ['large', 'medium'])
```

Evaluation is **three-valued** (Kleene logic). A missing profile value makes the result
*unknown*, and the row gets the state `applicability_unknown` instead of silently counting as
"does not apply". `False and unknown` is False, so a rule that already fails on known data is
not applicable. `True or unknown` is True. `missing_profile_keys()` lists what to collect. If an
unknown row's date has already passed, a warning says that it applies *now* if it applies at all.

`enterprise_size` is derived when the profile has `balance_sheet_eur_m`, `turnover_eur_m` and
`employees`. It uses Directive 2013/34/EU Art. 3 with the limits as amended by Commission
Delegated Directive (EU) 2023/2775 (financial years from 1 January 2024): micro 0.45 / 0.9 / 10,
small 5 / 10 / 50, medium 25 / 50 / 250 (EUR m balance sheet / EUR m net turnover / employees). A
company belongs to a class if it does not exceed at least two of the three limits. Member States
may raise the small monetary limits to 7.5 / 15 (`enterprise_size(..., small_limits=(7.5, 15))`).
The directive applies the test on two consecutive balance sheet dates (Art. 3(10)). This helper
looks at one year only, so set `enterprise_size` in the profile to override it.

## Status

| State | Rule (tool choices) |
|---|---|
| `not_applicable` | the rule is False, or `status = not_applicable` |
| `applicability_unknown` | the rule needs a missing profile value |
| `done` | a one-off with `status = done` (or a `last_done` date) |
| `overdue` | a one-off past its date and not done; or a recurring obligation whose latest past occurrence is not covered by `last_done` (`last_done` after the previous occurrence) |
| `due_soon` | next occurrence within `lead_days` (default 90) |
| `upcoming` | later |

Recurring occurrences fall on the same calendar day as `due_date` (29 Feb -> 28 Feb).
`upcoming(years)` lists every dated occurrence of applicable, open obligations within the horizon.

## Calendar export

`to_ics()` / `--ics` writes an RFC 5545 calendar. There is one all-day `VEVENT` per open
obligation (next occurrence), `RRULE:FREQ=YEARLY;INTERVAL=n` for recurring ones and a display
`VALARM` `lead_days` before. Events have stable UIDs (`<item_id>@sustainkit-regwatch`). TEXT
values are escaped (backslash, `;`, `,`, newline) and lines are folded at 75 octets without
splitting UTF-8 characters. Applicability-unknown items are included as
`[check applicability] ...` unless `--ics-applicable-only` is given.

## Example (`sustainkit regwatch example`)

The regulation rows cite real EU acts and were checked against the cited sources on 2026-12-05.
The company profile, owners, statuses and the internal `INT01` row are FICTIONAL ("Example
Manufacturing Co.", 438 employees, EUR 66.5 m turnover, EUR 41 m balance sheet -> large; it
imports 180 t of CBAM goods and is an EUDR downstream operator; whether it sells apparel is
left blank on purpose).

| Rows | Source (as cited in the file) |
|---|---|
| W01 CSRD after Omnibus I: report only if > 1,000 employees **and** > EUR 450 m turnover, from FY 2027 | Directive (EU) 2026/470 amending Dir. 2013/34/EU Art. 19a(1); publication within 12 months of the balance sheet date, Art. 30(1) (calendar year ASSUMED) |
| W02-W03 CBAM: authorised declarant status above the 50 t single mass-based threshold; annual declaration + surrender by 30 Sep (first 2027 for 2026) | Regulation (EU) 2025/2083 amending Reg. (EU) 2023/956 Arts 2a, 4, 6(1); Commission CBAM Q&A |
| W04-W05 EUDR: 30 Dec 2026 (large/medium operators, downstream operators and traders), 30 Jun 2027 (micro/small operators) | Regulation (EU) 2025/2650; Commission Access2Markets note, 28 Jan 2026 |
| W06-W08 Pay transparency reports: 250+ workers yearly from 7 Jun 2027; 150-249 every 3 years from 7 Jun 2027; 100-149 every 3 years from 7 Jun 2031 | Directive (EU) 2023/970 Art. 9(2)-(4); transposition by 7 Jun 2026, Art. 34(1) |
| W09-W10 ESPR ban on destroying unsold apparel and footwear: large enterprises from 19 Jul 2026, medium from 19 Jul 2030 | Regulation (EU) 2024/1781 Art. 25, Annex VII; Commission news, 17 Jul 2026 |

Result as of 2026-12-05: **1 overdue** (INT01, the annual watchlist review of 2026-12-01),
**1 due soon** (W04 EUDR, 25 days), **2 upcoming** (W06 pay gap report in 184 days, W03 CBAM
declaration in 299 days), **1 done** (W02), **1 applicability unknown** (W09; its date has
passed, so it applies now if the company sells apparel or footwear), and **5 not applicable**.
W01 CSRD is not applicable: 438 employees is not above 1,000. W10 is not applicable because
`unknown and False` is False. The `.ics` has 5 events (4 applicable + W09 flagged).

![Regulatory deadline timeline, example](../assets/regwatch_example_timeline.png)

Outputs: `assets/regwatch_example_summary.md`, `assets/regwatch_example_upcoming.csv`,
`assets/regwatch_example.ics`.

## Limits

- The tool does not decide legal applicability. Rules are only as good as the row author's
  reading of the act, and national transposition, exemptions and group structures are not modelled.
- No automatic monitoring of new or amended acts. `verified_on` + `stale_days` only reminds you to re-check.
- Recurrence is yearly-based. Deadlines tied to a company's own financial year must be entered as dates.
