---
name: book-to-tax-reconciliation
description: Reconciles an uploaded trial balance or general ledger to the return - Form 1120 Schedule M-1 or M-3 (book income tie, footing, line tests, account-to-line comparison, nondeductible-expense scan, retained earnings roll, Schedule L tie, related-party balances) and Form 1040 Schedule C ledgers. Use when the books are uploaded for an exam case.
---

# Book-to-tax reconciliation

## Upload

Add the books to the packet's `uploads` list:

```json
{"kind": "TRIAL_BALANCE", "path": "uploads/trial_balance_2023.csv"}
```

CSV columns: `account, description, type, tax_line, balance` with debits positive and `type` one of ASSET, LIAB, EQUITY, REV, EXP. `tax_line` says where the account is reported: `1120:26`, `M1:2`, `M3:III-31`, `L:7`, `M2:5a`, `SCH_C:22`. A blank `tax_line` means the account is not mapped; the skill reports unmapped income-statement accounts when book income does not tie.

## What it checks

**Schedule M-1 filers**
- Trial-balance net income = M-1 line 1; M-1 foots and line 10 = Form 1120 line 28; federal tax per books = M-1 line 2.
- Mapped accounts against each return line.
- Account names that suggest nondeductible expenses (`reference/nondeductible_keywords.json`) against the add-backs on M-1 line 5. A gap is reported with the account and the authority to consider.
- Retained earnings roll (beginning + net income - distributions) against Schedule L; balance sheet accounts against Schedule L.
- Ledger balances with owners (related-party loans).

**Schedule M-3 filers**
- Trial-balance net income = Part I line 11, listing unmapped accounts when it does not.
- Each Part II/III row foots (book + temporary + permanent = tax); totals foot; the tax column equals Form 1120 line 28.
- Line tests from `reference/m3_line_notes.json` (for example meals added back at 50%, penalties and income taxes added back in full).
- The largest differences, ranked, excluding routine add-backs that passed their test.

**Form 1040 Schedule C**: ledger accounts mapped `SCH_C:<line>` against the return, plus the nondeductible scan.

## How to run

```
python scripts/book_to_tax.py <case_dir>
```

## SME to confirm

Schedule M-3 line references (`reference/m3_line_notes.json`) against the form revision for the year; the nondeductible keyword list and the authorities it points to.
