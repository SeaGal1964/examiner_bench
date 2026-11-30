---
name: bank-deposits-analysis
description: Reads examiner-uploaded bank statements (CSV or text PDF), classifies every deposit, runs the bank account analysis minimum income probe (IRM 4.10.4.2.3.7), and drafts the 11-line bank deposits and cash expenditures computation (IRM 4.10.4.5.4.6), held as a draft until the IRC 7602(e) reasonable indication is documented. Use when statements are uploaded for an exam case.
---

# Bank deposits analysis

## Uploading statements

Add each statement to the case packet's `uploads` list:

```json
{"kind": "BANK_STATEMENT", "path": "uploads/checking_4417_2023.csv", "account": "CHECKING-4417"}
```

- **CSV:** columns `date, description, withdrawal, deposit` (or `date, description, amount` with deposits positive).
- **PDF:** statements with a text layer. The parser finds the Withdrawal/Deposit (or Debit/Credit) column headings and places each amount by position. If the statement states beginning and ending balances, the parser checks that the transactions roll the balance forward and flags missing pages. Scanned images need OCR first. PDF reading needs `pdfplumber`.

`scripts/parse_statements.py <file>` shows what was read from a statement before running the analysis.

## What it does

1. **Classifies deposits** with `reference/classification_rules.json`: transfers between the taxpayer's own accounts (matched by date and amount across the uploaded accounts), tax refunds, interest, card-processor settlements, check deposits, cash deposits, person-to-person payments and loan proceeds. Unmatched transfers, person-to-person payments and loans are **CONFIRM** items, treated as receipts until the examiner says otherwise.
2. **Bank account analysis** (minimum income probe, allowed without a 7602(e) determination): deposits less identified nontaxable items, compared with gross receipts reported.
3. **Bank deposits and cash expenditures**, 11 lines plus the comparison with reported receipts. Cash expenditures, cash on hand and receivable/payable changes come from `interview` in the packet. Status:
   - `DRAFT_NEEDS_INTERVIEW_FACTS`: cash lines missing.
   - `DRAFT_GATE_NOT_DOCUMENTED`: computed, but the formal method may not be used until the examiner documents the reasonable indication (`gate_7602e.documented_date`).
   - `COMPUTED`: the gate is documented.

## Examiner confirmations

```json
"interview": {"deposit_confirmations": [{"match": "ZELLE FROM M KESSLER", "treatment": "NONTAXABLE", "reason": "Gift from parent, confirmed with donor"}]}
```

## How to run

```
python scripts/bdce.py <case_dir>
```

## SME to confirm

Classification patterns, the treatment of interest deposits (reported separately, excluded from gross receipts), and the line 8 rule (cash withdrawn from the accounts and used for cash expenditures is not counted twice).
