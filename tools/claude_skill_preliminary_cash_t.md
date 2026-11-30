---
name: preliminary-cash-t
description: Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2): preliminary Cash T for Form 1040 or balance sheet analysis for Form 1120, reassessed with interview facts.
---

# Preliminary Cash T (Examiner in a Box)

Use when an examiner (or a workflow) needs the pre-contact minimum income probes for a case: at intake, before the initial IDR, or after the initial interview to reassess. Source repo for the full bench: `examiner_bench` (skills/preliminary-cash-t). This file is generated from that skill by `tools/build_claude_skill.py`; do not edit it by hand.

## What it produces

**Form 1040** (IRM 4.10.2.3.2, individual business and nonbusiness returns)
- Preliminary T-account: sources of funds (wages, interest and dividends, Schedule C gross receipts, Schedule E rents, gross retirement and Social Security amounts, Form 8949 proceeds) against applications (Schedule C and E expenses paid excluding depreciation, estimated tax, withholding, and an estimate of personal living expenses).
- Personal living expenses are **estimated** from BLS Consumer Expenditure Survey data for the household size and Census region (IRM 4.10.4.2.3.1(3)). They are an estimate, never an allowance.
- Optional, only when the examiner asks: the IRS Collection Financial Standards for the same household (national standards, out-of-pocket health care, county housing and utilities, vehicle costs), annualized and shown next to the BLS estimate for comparison. They are not used in the Cash T totals.
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C line 1.
- Reassessment: interview facts (nontaxable sources, asset purchases, cash on hand at the beginning and end of the year) are added as their own lines with basis INTERVIEW.

**Form 1120** (IRM 4.10.2.3.2, corporations)
- Balance sheet analysis: Schedule L must balance; sources and uses of funds (net income per books, book depreciation, changes in Schedule L lines, Schedule M-2 distributions) must reconcile to the change in cash; retained earnings must roll forward.
- Loans to shareholders (Schedule L line 7) that increased.
- Ratios (gross profit, officer compensation, other deductions, taxable income as a share of receipts).
- Owners over 20% for related-return review; Schedule M-3 filing threshold ($10 million total assets).

## Steps

1. Gather the inputs from the user or the case files: the return lines (form, line, amount), information returns, taxpayer facts (filing status, household size, state, county, business), Schedule L/M-1/M-2 (or M-3) for corporations, and any interview facts. Ask only for what is missing and needed.
2. Ask whether the examiner wants the Collection Financial Standards comparison. Default: no.
3. Write the inputs as `packet.json` in a case folder, in this shape (fields not needed may be left out):
   ```json
   {"case_id": "...", "case": {"org": "SBSE", "exam_type": "FIELD", "show_cfs_comparison": false},
    "taxpayer": {"name": "...", "tin_token": "...", "entity_type": "INDIVIDUAL", "household_size": 3, "state": "WA", "county": "Pierce",
                 "vehicles": 1, "vehicle_loans": 0, "persons_65_and_over": 0},
    "return": {"form": "1040", "tax_period": "202312",
               "lines": [{"form": "SCH_C", "line": "1", "sub_id": "", "desc": "Gross receipts", "amount": 72400}]},
    "information_returns": [{"form": "1099-K", "payer": "...", "box": "1a", "amount": 61900}],
    "owners": [{"name": "...", "tin_token": "...", "pct": 100}],
    "interview": {"date": "...", "cash_on_hand_begin": 300, "cash_on_hand_end": 300,
                  "asset_purchases": [{"description": "...", "amount": 6000}], "nontaxable_sources": []}}
   ```
   Form codes: `1040`, `SCH_B`, `SCH_C`, `SCH_E`, `F8949`, `1120`, `SCH_L` (sub_id `BOY` or `EOY`), `SCH_M-1`, `SCH_M-2`, `SCH_M-3` (with an `m3` object of book, temporary, permanent, tax). Tax period is YYYYMM.
4. Save the script below as `cash_t.py` and run it: `python cash_t.py <case_dir> --preliminary` for intake data only, or without `--preliminary` to include interview facts. Add `--compare-cfs` only if the examiner asked for the comparison.
5. Report the result: the headline finding, the sources and applications (or sources and uses of funds) as a table, each finding with its citation, and the items to confirm. Show tax periods as YYYYMM. Keep the preliminary and reassessed versions separate when both exist. If the comparison was asked for, show it as a separate table labeled "for comparison only".

## Rules

- A Cash T is a minimum income probe, not a formal indirect method. A material imbalance is an indication to develop at the interview, never proof of unreported income. A formal method needs a documented reasonable indication first (IRC 7602(e)).
- Personal living expenses are a BLS estimate (all-income averages for the household size and region). Where the return discloses an actual amount (for example Schedule A mortgage interest), that amount replaces the BLS share (IRM 4.10.4.2.3.1(3)). Statistical data cannot be used to increase income to the national average (IRM 4.10.4.5.1.3), and income reconstructed only from BLS data shifts the burden of proof (IRC 7491(b)).
- The Collection Financial Standards measure ability to pay; collection allows them, exam does not. Show them only as a comparison, and say so.
- Materiality (SME to confirm): applications exceed sources by at least $10,000 and 10% of sources.
- The examiner decides what the result means; the skill only computes and flags.

## Script (`cash_t.py`, standard library only, reference data built in)

```python
{{SCRIPT}}```
