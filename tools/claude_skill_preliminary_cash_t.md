---
name: preliminary-cash-t
description: Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2): staged Cash T for Form 1040 (pre-contact, reassessed, with records) or balance sheet analysis for Form 1120.
---

# Preliminary Cash T (Examiner in a Box)

Use when an examiner (or a workflow) needs the minimum income probes for a case: at case assignment (pre-contact), after the initial interview, or once bank statements are in. Source repo for the full bench: `examiner_bench` (skills/preliminary-cash-t). This file is generated from that skill by `tools/build_claude_skill.py`; do not edit it by hand.

## What it produces

**Form 1040** (IRM 4.10.2.3.2 before contact; IRM 4.10.4.2.3.1, financial status analysis, throughout)
- Preliminary T-account: sources of funds (wages, interest and dividends, Schedule C gross receipts, Schedule E rents, gross retirement and Social Security amounts, Form 8949 proceeds) against applications (Schedule C and E expenses paid excluding depreciation, estimated tax, withholding, and an estimate of personal living expenses).
- Personal living expenses are **estimated** from BLS Consumer Expenditure Survey data for the household size and Census region (IRM 4.10.4.2.3.1(3)). They are an estimate, never an allowance.
- Optional, only when the examiner asks: the IRS Collection Financial Standards for the same household (national standards, out-of-pocket health care, county housing and utilities, vehicle costs), annualized and shown next to the BLS estimate for comparison. They are not used in the Cash T totals.
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C line 1.
- Three stages, each kept as its own version:
  - **PRE_CONTACT**: return and augmentation data only (information returns, related-return search). Packaged at case assignment, marked system-prepared and pending examiner review. Information-return income not on the return is added to sources (IRM 4.10.4.2.3.1(6)). Data is refreshed every 30 days, on demand, or when an account event posts; a flag is raised when it is more than 30 days old on the run date or an account event postdates it.
  - **REASSESSED**: interview facts (nontaxable sources, asset purchases, cash on hand) as lines with basis INTERVIEW. Living expenses the taxpayer states (Form 4822 or interview) replace the BLS estimate: in full if every category is accounted for, otherwise category by category with BLS kept for the rest, using the BLS major-category means for the household size (a category not on the list is shown as a memo and the full BLS estimate stays).
  - **RECORDS**: increases or decreases in bank balances (stated statement balances only) and the net deposits comparison, from the bank deposits analysis result or from `records` entered in the packet. The deposits comparison cites IRM 4.10.4.2.3.7. Lists the findings that could support a reasonable indication for a formal indirect method (IRM 4.10.4.2.3.1(7), (11); IRM 4.10.4.5.1); the examiner decides.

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
    "augmentation": {"data_as_of": "2026-10-28", "review_status": "PENDING_EXAMINER_REVIEW", "sources": ["..."],
                     "account_events": [{"date": "2026-11-10", "type": "Amended return posted"}]},
    "interview": {"date": "...", "cash_on_hand_begin": 300, "cash_on_hand_end": 300,
                  "asset_purchases": [{"description": "...", "amount": 6000}], "nontaxable_sources": [],
                  "ple_stated": {"source": "FORM_4822", "date": "...", "complete": true,
                                 "categories": [{"category": "Housing", "amount": 22800}]}},
    "records": {"bank_accounts": [{"account": "CHECKING-4417", "begin": 3100, "end": 5900, "source": "..."}],
                "deposits": {"total": 84300, "nonincome": 1900, "source": "..."}}}
   ```
   Living-expense categories: Food, Housing, Apparel and services, Transportation, Healthcare, Entertainment, Personal care, Education, Cash contributions, Other. `case.assigned_date` (else `opened_date`) is compared with `augmentation.data_as_of`.
   Form codes: `1040`, `SCH_B`, `SCH_C`, `SCH_E`, `F8949`, `1120`, `SCH_L` (sub_id `BOY` or `EOY`), `SCH_M-1`, `SCH_M-2`, `SCH_M-3` (with an `m3` object of book, temporary, permanent, tax). Tax period is YYYYMM.
4. Save the script below as `cash_t.py` and run it: `python cash_t.py <case_dir> --all-stages` writes `cash_t_<STAGE>.json` for each stage the inputs support; `--stage PRE_CONTACT|REASSESSED|RECORDS` runs one (`--preliminary` = PRE_CONTACT). Pass `--bank-deposits <file.json>` if a bank deposits analysis result is available, and `--as-of YYYY-MM-DD` to check data freshness as of another date (default today). Add `--compare-cfs` only if the examiner asked for the comparison.
5. Report the result: the headline finding, each stage as a T-account (sources on the left, applications on the right, totals and the excess of applications over sources), each finding with its citation, and the items to confirm. Show tax periods as YYYYMM. Keep the stages separate. If the comparison was asked for, show it as a separate table labeled "for comparison only".

## Rules

- A Cash T (the IRM's T-account) is a minimum income probe and a screening tool, not a formal indirect method, and does not itself trigger IRC 7602(e) (IRM 4.10.4.2.3.1(7)). A material imbalance is an indication to develop, never proof of unreported income. A formal method needs a documented reasonable indication first (IRM 4.10.4.5.1).
- Personal living expenses are a BLS estimate (all-income averages for the household size and region) until the taxpayer states them. Stated amounts, and actual amounts disclosed on the return (for example Schedule A mortgage interest), replace the BLS share (IRM 4.10.4.2.3.1(3)). A stated amount well below BLS is a point to develop, not a reason to substitute the BLS figure. Statistical data cannot be used to increase income to the national average (IRM 4.10.4.5.1.3), and income reconstructed only from BLS data shifts the burden of proof (IRC 7491(b)).
- The Collection Financial Standards measure ability to pay; collection allows them, exam does not. Show them only as a comparison, and say so.
- Materiality (bench rule, SME to confirm): an excess of at least $10,000 and 10% of the base. HIGH = material or does not tie, MEDIUM = an exception below that, INFO = none. The IRM sets no dollar threshold; IRM 4.10.4.2.3.1(2) weighs size, several years, ratios and the imbalance relative to the tax liability.
- The pre-contact version is a system-prepared draft: the examiner reviews, adopts or revises, and documents it.
- Bank balance changes use only balances stated on the statement: a transaction extract may not hold every withdrawal.
- The examiner decides what the result means, including whether there is a reasonable indication under IRC 7602(e); the skill only computes and flags.

## Script (`cash_t.py`, standard library only, reference data built in)

```python
{{SCRIPT}}```
