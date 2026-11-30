---
name: preliminary-cash-t
description: Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2). Builds a preliminary Cash T for Form 1040 or a balance sheet analysis for Form 1120 from data on hand at intake, then reassesses it with the examiner's interview facts. Use when a case is assigned, before the initial IDR, or after the initial interview.
---

# Preliminary Cash T

Runs at data augmentation (intake) and again when the examiner adds interview facts.

## What it does

**Form 1040** (IRM 4.10.2.3.2, individual business and nonbusiness returns)
- Preliminary T-account: sources of funds (wages, interest, Schedule C gross receipts, rents, retirement and Social Security gross amounts, sale proceeds) against applications (business and rental expenses paid, estimated tax, withholding, personal living expenses from the living-expense table).
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C gross receipts.
- Reassessment: interview facts in the packet (`interview.nontaxable_sources`, `interview.asset_purchases`, cash on hand at the beginning and end of the year) are added as their own lines with basis `INTERVIEW`.

**Form 1120** (IRM 4.10.2.3.2, corporations)
- Balance sheet analysis: Schedule L must balance; sources and uses of funds (net income per books, book depreciation, changes in Schedule L lines, Schedule M-2 distributions) must reconcile to the change in cash; retained earnings must roll forward.
- Loans to shareholders (Schedule L line 7) that increased.
- Ratio analysis (gross profit, officer compensation, other deductions, taxable income as a share of receipts).
- Owners over 20% (Schedule G) for related-return review.
- Schedule M-3 filing threshold check (total assets of $10 million or more).

## How to run

```
python scripts/cash_t.py <case_dir> --preliminary     # intake data only
python scripts/cash_t.py <case_dir>                   # includes interview facts if the packet has them
```

The result follows the bench contract (see the repo README): `findings`, `workpaper`, `items_to_confirm`, `idr_hints`, `citations`.

## Rules the examiner should know

- A Cash T is a **minimum income probe**, not a formal indirect method. A material imbalance is an indication to develop at the interview, not proof of unreported income.
- Materiality (SME to confirm): applications exceed sources by at least $10,000 **and** 10% of sources.
- `reference/living_expense_table.csv` is **synthetic**, shaped like BLS Consumer Expenditure data. Replace it with the real table before any real use.
- Housing paid through a mortgage (Form 1098) is assumed to sit inside the living-expense figure; replace the table figure with actual expenses once known.

## What the examiner decides

Whether the imbalance warrants questions at the initial interview, and whether, after the interview, there is a reasonable indication of unreported income that would justify a formal method (IRC 7602(e)).
