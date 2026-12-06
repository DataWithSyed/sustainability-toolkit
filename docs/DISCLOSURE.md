# `sustainkit.disclosure` - ESRS disclosure-requirement index and completeness

Tracks which ESRS Disclosure Requirements (DRs) an undertaking must report, given the topical
standards its double materiality assessment found material, and how far the sustainability
statement has got: reported, partial, omitted under a phase-in, or still open. It also produces the
list of DRs complied with and where they are (the content ESRS 2 IRO-2 asks for).

## Which ESRS version

The bundled index is the **first set of ESRS**, Annex I of Commission Delegated Regulation (EU)
2023/2772 ([EUR-Lex, CELEX 32023R2772](https://eur-lex.europa.eu/eli/reg_del/2023/2772/oj)):
104 DRs = ESRS 2 (12 DRs + 4 Minimum Disclosure Requirements) and the ten topical standards
E1-E5, S1-S4, G1, including the topical DRs that ESRS 2 Appendix C applies jointly with ESRS 2
(e.g. `E1.SBM-3`, `S1.SBM-2`, `G1.GOV-1`). DR codes and titles were taken from the regulation's
table of contents (read via a mirror of the Official Journal text, 2026-12-06, because EUR-Lex refuses
automated downloads).

Commission Delegated Regulation (EU) 2026/1563 of 3 July 2026
([EUR-Lex](https://eur-lex.europa.eu/eli/reg_del/2026/1563/oj/eng), OJ L 21.9.2026) replaces Annex I with
simplified ESRS for financial years beginning on or after 1 January 2027; for financial years starting
in 2026 undertakings may use either set. **The revised set is not bundled yet** - its DR structure is
different. Pass any index with the same columns via `--index` / `load_index(path)`.

## Applicability rules

| applicability | DRs | rule |
|---|---|---|
| `always` | all 12 ESRS 2 DRs (BP, GOV, SBM, IRO) and the six topical `IRO-1` DRs (E1-E5, G1) | reported irrespective of the outcome of the materiality assessment (ESRS 1 para 29; topical IRO-1 DRs as listed in ESRS 2 Appendix C) |
| `material_topic` | all other topical DRs, incl. the other ESRS 2-related ones | required when the topical standard has a material sustainability matter (ESRS 1 para 30) |
| `with_material_topics` | MDR-P, MDR-A, MDR-M, MDR-T | **tool rule**: required as soon as at least one topical standard is material, because the MDRs apply to the policies, actions, metrics and targets of material matters |

If E1 climate change is **not** material the tool warns unless you record where the detailed
explanation of that conclusion is (`--climate-explanation`), as ESRS 1 para 32 requires one,
including a forward-looking analysis.

The rule references were checked against EFRAG's explanation ID 177 (December 2024), which quotes ESRS 1 para 30 and
refers to para 29, and against secondary summaries for para 32; the full ESRS 1 text could not be
downloaded automatically. Treat the rules as a starting point and check them against the regulation.

**Not modelled:** materiality of information at datapoint level (ESRS 1 para 31) - the register is per
DR, so "reported" means the DR is addressed, not that every datapoint is; phase-in eligibility
(ESRS 1 Appendix C - record `omitted_phase_in` and name the provision in `note`); sector-specific and
entity-specific disclosures; whether the content is adequate or assured.

## Status register

One row per DR you track, CSV or Excel:

| column | required | meaning |
|---|---|---|
| `dr_id` | yes | as in `sustainkit disclosure drs` (`BP-1`, `MDR-P`, `E1-6`, `E1.SBM-3`, ...) |
| `status` | yes | `reported`, `partial`, `not_reported`, `omitted_phase_in`, `not_material` (aliases: yes/done, in_progress, no/missing/open, phase-in, n/a) |
| `location` | for reported/partial | section or page in the sustainability statement |
| `owner`, `note` | no | free text; `note` should name the phase-in provision for `omitted_phase_in` |

DRs missing from the register count as `not_reported`. Validation lists every problem at once
(unknown or duplicate `dr_id`, unknown status, unknown material standard). Consistency findings are
warnings: `not_material` on a DR that is required (counted as open), reported DRs without a location,
phase-in omissions without a note, voluntary reporting on non-material standards.

Completeness = reported / required. `completeness()` also gives the share incl. partial and incl.
phase-in omissions. Each DR row carries the KPIs of the `sustainkit.kpis` library tagged with that DR.

## Usage

```bash
sustainkit disclosure drs --standard E1                   # browse the index
sustainkit disclosure example ex                          # FICTIONAL status register
sustainkit disclosure index ex/status.csv --material E1,S1,S2,E5 --entity "Example Manufacturing Co." \
    --markdown disclosure.md --csv dr_table.csv --gaps gaps.csv --summary summary.csv --chart completeness.png
# or derive the material standards from a materiality assessment:
sustainkit disclosure index ex/status.csv --materiality assessment.xlsx
```

```python
from sustainkit.disclosure import assess, load_status
res = assess(load_status("status.csv"), ["E1", "S1"])
res.completeness(); res.gaps(); res.content_index(); res.to_markdown()
```

## Fictional example

Example Manufacturing Co. (made up) with the four standards the fictional materiality example marks
material (E1, E5, S1, S2):

| standard | required | reported | partial | phase-in | open | complete |
|---|---:|---:|---:|---:|---:|---:|
| ESRS 2 | 16 | 13 | 2 | 0 | 1 | 81.2 % |
| E1 | 12 | 10 | 1 | 1 | 0 | 83.3 % |
| E2 / E3 / E4 (IRO-1 only) | 3 | 3 | 0 | 0 | 0 | 100 % |
| E5 | 7 | 5 | 1 | 1 | 0 | 71.4 % |
| S1 | 19 | 16 | 1 | 0 | 2 | 84.2 % |
| S2 | 7 | 6 | 0 | 0 | 1 | 85.7 % |
| G1 (IRO-1 only) | 1 | 0 | 0 | 0 | 1 | 0 % |
| **Total** | **65** | **53** | **5** | **2** | **5** | **81.5 %** |

Warnings: G1.IRO-1 is marked `not_material` although it is reported irrespective of materiality;
S1-16 is reported without a location. S3 and S4 need nothing (not material, no IRO-1 DR).

![DR completeness, fictional example](../assets/disclosure_example_completeness.png)

## Not included yet

- GRI content index generator (ROADMAP 39).
- Index for the revised ESRS of Delegated Regulation (EU) 2026/1563.
- Datapoint-level tracking (EFRAG IG 3 datapoint list).

Not legal or assurance advice.
