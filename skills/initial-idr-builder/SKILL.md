---
name: initial-idr-builder
description: Drafts the initial Form 4564 request(s) for an exam case from the data on hand, following the IRM sequence of mandatory steps for the organization the case is assigned to (SB/SE, IRM 4.10.2; LB&I, IRM 4.46.3 and 4.46.4). Checks the mandatory steps, picks the letters and timing, and tailors each request to findings from the other skills. Use after the preliminary Cash T and any uploaded-document analyses.
---

# Initial IDR builder

The examiner reviews, edits and approves every IDR. This skill issues nothing.

## Organization switch

`case.org` in the packet selects the rules:

| | SB/SE (`SBSE`) | LB&I (`LBI`) |
|---|---|---|
| Steps | `reference/irm_steps.json` SB/SE list: statute, screening, pre-contact analysis (LUQ, minimum income probes, filing checks), audit potential, planning, initial contact, Form 4564 timing and content | LB&I list: risk analysis (statute, policy statements, related returns, issues), Letter 2205-L, opening conference, initial books-and-records IDR, issue-focused IDRs, enforcement, no AOF IDR |
| Letters | Office: 2202 or 3572/3572-A. Field: 2205/2205-A; Form 4564 with confirmation Letter 3253/3254. Publication 1 and Notice 609 to the taxpayer, not the representative | Letter 2205-L |
| IDRs | One focused Form 4564 tailored to the return, listing records for the initial interview, with a submission date and the statement that more records may be requested | IDR 1: basic books and records, no statement of issue. Then one IDR per issue, each with a statement of the issue, drafted for discussion, response date agreed, review date committed |

`case.exam_type` (`OFFICE` or `FIELD`) selects the SB/SE letters and timing.

## Where requests come from

Only from evidence: `idr_hints` in the other skills' results, the case's classification issues, and the uploads already on hand. Nothing is copied from a template wholesale (IRM 4.10.2.10.1(5)). Statements or books already uploaded are not requested again. Each request carries an examiner-only note: why it is asked, which finding it came from, and the citation. Item text is in `reference/idr_item_library.json`.

## How to run

```
python scripts/build_idr.py <case_dir> --inputs <dir with other skills' results> [--as-of YYYY-MM-DD] [--markdown]
```

## SME to confirm

The step table in `reference/irm_steps.json` paraphrases IRM 4.10.2 (rev. 08-28-2025), IRM 4.46.3 (rev. 08-28-2025), IRM 4.46.4 and LB&I interim guidance LB&I-04-0616-003 and LB&I-04-0725-0008. Check each cited provision before relying on it, and confirm where Letter 2205-L guidance now sits in IRM 4.46.3.
