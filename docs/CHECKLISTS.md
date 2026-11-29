# `sustainkit.checklists` - checklist engine

Added in 0.6.0. A generic engine for yes / partial / no self-assessment checklists: it validates a
checklist and its answers, scores completeness and progress by section, withholds credit for claims
without evidence, and turns everything that is not done into a prioritised gap list with owners and due
dates. Later modules (circularity, social / human-rights due diligence, water practices) are planned to
ship their own templates on top of it.

```bash
sustainkit checklists templates                      # bundled starter checklists
sustainkit checklists template circular_economy my_checklist.csv
sustainkit checklists example ce                     # template + fictional answers
sustainkit checklists validate ce/circular_economy.csv ce/circular_economy_responses.csv
sustainkit checklists score ce/circular_economy.csv ce/circular_economy_responses.csv --as-of 2026-11-29 \
    --markdown checklist.md --csv items.csv --gaps gaps.csv --sections sections.csv --chart checklist.png
```

```python
from sustainkit.checklists import load_checklist, load_responses, score_checklist, template_path
from sustainkit.checklists.plot import plot_sections

res = score_checklist(load_checklist(template_path("circular_economy")), load_responses("answers.csv"),
                      as_of="2026-11-29", title="Circular economy self-check")
print(res.summary())        # completeness, score, score_evidenced, critical_gaps, overdue ...
print(res.by_section())
print(res.gaps())           # prioritised gap list
plot_sections(res, "checklist.png")
```

## Inputs

**Checklist** (CSV or Excel; sheet name containing "checklist" or the first sheet):

| Column | Required | Meaning |
|---|---|---|
| `item_id` | yes | Unique id (`id` is accepted) |
| `section` | yes | Grouping, e.g. a life-cycle stage |
| `requirement` | yes | What should be in place |
| `weight` | no | > 0, default 1 |
| `critical` | no | yes/no; critical items that are not done are listed first and counted separately |
| `evidence_required` | no | yes/no; a `yes` or `partial` without an `evidence` entry is "unevidenced" |
| `reference` | no | Document the item is based on |
| `guidance` | no | What counts as evidence |

**Answers** (separate file, sheet containing "response", or extra columns of the checklist):

| Column | Required | Meaning |
|---|---|---|
| `item_id` | yes | Must exist in the checklist |
| `status` | yes | `yes`, `partial`, `no`, `n/a`; blank / `unknown` = unanswered. Aliases such as `done`, `in progress`, `not started`, `not applicable` are accepted |
| `evidence` | no | Document name, link or record id |
| `owner` | no | Person or role responsible |
| `due_date` | no | Target date for closing the gap |
| `notes` | no | Free text |

Validation reports every problem at once: missing columns, blank or duplicate ids, answers for items not
in the checklist, more than one answer per item, unknown statuses, non-numeric or non-positive weights,
yes/no flags that are neither, and unreadable dates. Warnings (not errors): checklist items without an
answer row (treated as unanswered) and critical items marked n/a.

## Scoring

No standard prescribes how to score a self-assessment checklist; the rules below are **tool choices**,
stated so that results can be reproduced and challenged.

| Quantity | Definition |
|---|---|
| points | yes 1, partial 0.5 (`--partial-points`), no 0; n/a items leave the applicable set |
| completeness | answered weight / applicable weight |
| **score** (headline) | weighted points / applicable weight: unanswered items count as 0, so an unfinished checklist never scores higher than a finished one |
| score over answered | weighted points / answered weight (quality of the answers given so far) |
| evidence-backed score | as score, but unevidenced claims on items that require evidence earn 0 |

**Gap list**: every applicable item with status no, partial or unanswered, plus unevidenced claims. Sorted
critical first, then no -> unanswered -> partial -> unevidenced, then by weight (high first) and due date.
Action status against `--as-of`: overdue (due date passed), due soon (within `--due-soon-days`, default
30), planned, or no due date.

## Bundled starter: circular economy

`circular_economy` has 23 items in six sections (Management, Design, Sourcing, Production, Use and
distribution, End of life). Every item cites the document it is derived from:

- ESRS E5 *Resource use and circular economy*, disclosure requirements E5-1 (policies), E5-2 (actions),
  E5-3 (targets), E5-4 (resource inflows), E5-5 (resource outflows); Commission Delegated Regulation
  (EU) 2023/2772 (ESRS Set 1).
- Regulation (EU) 2024/1781 (Ecodesign for Sustainable Products Regulation, ESPR), Art. 5(1) product
  aspects (a) durability to (p) expected generation of waste, and Art. 5(2) premature obsolescence
  (repair information, spare parts).
- Directive 2008/98/EC (Waste Framework Directive), Art. 4(1) waste hierarchy: prevention, preparing for
  re-use, recycling, other recovery, disposal.

The items are short paraphrases written for this toolkit, not quotations, and the checklist is a
**self-assessment starter, not a legal compliance check**: ESPR requirements apply only through
product-specific delegated acts, and ESRS E5 applies only where the topic is material. Weights and the
critical flag are tool choices; edit them (`sustainkit checklists template circular_economy`) to fit
the company. A circularity module with life-cycle scoring is planned (ROADMAP item 28).

## Fictional example

`sustainkit checklists example` writes the template and answers for **Example Manufacturing Co.**
(fictional; every status, owner, date and evidence note is invented). Result as of 2026-11-29:

| Metric | Value |
|---|---|
| Items | 23 (22 applicable, 1 n/a) |
| Status | 10 yes, 6 partial, 4 no, 2 unanswered |
| Completeness | 93.5 % |
| Score (unanswered = 0) | 59.7 % |
| Evidence-backed score | 53.2 % (one critical "yes" without evidence) |
| Score over answered items | 63.8 % |
| Gaps | 13: 2 critical (circular-economy policy only in draft; substance list claimed but not evidenced), 2 overdue |

Full output: [assets/checklists_example_summary.md](../assets/checklists_example_summary.md),
[gap list CSV](../assets/checklists_example_gaps.csv).

![Checklist sections, fictional example](../assets/checklists_example_sections.png)
