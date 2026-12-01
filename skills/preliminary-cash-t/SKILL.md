---
name: preliminary-cash-t
description: Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2). Builds a staged Cash T for Form 1040 (pre-contact at case assignment, reassessed with the taxpayer's interview facts and Form 4822, then with bank records) or a balance sheet analysis for Form 1120. Use when a case is assigned, after the initial interview, or once bank statements are in.
---

# Preliminary Cash T

Runs at data augmentation (packaged with the case at assignment), again after the initial interview, and again once bank statements are in.

| Stage | Inputs | Output (bench) |
|---|---|---|
| `PRE_CONTACT` | Return, information returns, augmentation data | `outputs/<case>/preliminary-cash-t.json`: system-prepared, pending examiner review |
| `REASSESSED` | Adds `interview` (cash on hand, asset purchases, nontaxable sources, `ple_stated` from Form 4822 or the interview) | `outputs/<case>/reassessed/` |
| `RECORDS` | Adds bank balances and net deposits from the `bank-deposits-analysis` result (or `records` in the packet) | `outputs/<case>/records/` |

Each stage drops later-stage data, so every version can be rerun from the final packet.

## What it does

**Form 1040** (IRM 4.10.2.3.2, individual business and nonbusiness returns)
- Preliminary T-account: sources of funds (wages, interest, Schedule C gross receipts, rents, retirement and Social Security gross amounts, sale proceeds) against applications (business and rental expenses paid, estimated tax, withholding, and an estimate of personal living expenses).
- Personal living expenses are **estimated** from BLS Consumer Expenditure Survey data for the household size and Census region (IRM 4.10.4.2.3.1(3)): `reference/bls_ces_ple.json`, currently 2022 and 2023. They are an estimate, never an allowance.
- **Optional comparison** (off unless the examiner asks: `--compare-cfs`, or `case.show_cfs_comparison: true` in the packet): the IRS Collection Financial Standards for the same household (national standards, out-of-pocket health care, county housing and utilities, vehicle costs), annualized and shown next to the BLS estimate. They are not used in the Cash T totals. Data: `reference/collection_financial_standards_2026-06-29.json` (the county table holds only the counties the test cases use).
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C gross receipts.
- Reassessment: interview facts in the packet (`interview.nontaxable_sources`, `interview.asset_purchases`, cash on hand at the beginning and end of the year) are added as their own lines with basis `INTERVIEW`.
- Stated living expenses (`interview.ple_stated`, from Form 4822 or the interview, by BLS category) replace the BLS estimate: in full when `complete` is true; otherwise category by category, with BLS kept for the rest using `category_shares` in `reference/bls_ces_ple.json`. Until the shares are loaded, partial amounts are shown as a memo and the full BLS estimate stays, so nothing is counted twice.
- Records: increases or decreases in bank balances (basis `RECORDS`) from balances stated on the statements, or entered in `records.bank_accounts`, which take precedence. A transaction extract without stated balances is not used for the balance change, because it may not hold every withdrawal. Net deposits are compared with reported receipts using the bank deposits skill's own figures. The result lists the findings that could support a reasonable indication (IRC 7602(e)) for the examiner's determination.
- Package information on every run: `prepared_by`, `review_status`, `data_as_of`, and a refresh flag when the augmentation data is more than 90 days old at assignment (SME to confirm).

**Form 1120** (IRM 4.10.2.3.2, corporations)
- Balance sheet analysis: Schedule L must balance; sources and uses of funds (net income per books, book depreciation, changes in Schedule L lines, Schedule M-2 distributions) must reconcile to the change in cash; retained earnings must roll forward.
- Loans to shareholders (Schedule L line 7) that increased.
- Ratio analysis (gross profit, officer compensation, other deductions, taxable income as a share of receipts).
- Owners over 20% (Schedule G) for related-return review.
- Schedule M-3 filing threshold check (total assets of $10 million or more).

## How to run

```
python scripts/cash_t.py <case_dir> --stage PRE_CONTACT          # return and augmentation data only (--preliminary also works)
python scripts/cash_t.py <case_dir>                              # furthest stage the inputs support
python scripts/cash_t.py <case_dir> --bank-deposits <result.json> --all-stages   # one cash_t_<STAGE>.json per stage
python scripts/cash_t.py <case_dir> --compare-cfs     # also show the Collection Financial Standards, for comparison only
```

The result follows the bench contract (see the repo README): `findings`, `workpaper`, `items_to_confirm`, `idr_hints`, `citations`.

## Rules the examiner should know

- A Cash T is a **minimum income probe**, not a formal indirect method. A material imbalance is an indication to develop at the interview, not proof of unreported income.
- Materiality (SME to confirm): applications exceed sources by at least $10,000 **and** 10% of sources.
- The BLS estimate uses all-income averages for the household size, scaled by region, excluding personal insurance and pensions (method in `reference/bls_ces_ple.json`; SME to confirm). Where the return discloses an actual amount (for example Schedule A mortgage interest) or the taxpayer states one (Form 4822), that amount replaces the BLS share (IRM 4.10.4.2.3.1(3)). A stated amount far below BLS is a point to develop, not a reason to substitute the BLS figure.
- The pre-contact version is a system-prepared draft. The examiner reviews, adopts or revises, and documents it.
- Statistical data cannot be used to increase income to the national average (IRM 4.10.4.5.1.3); income reconstructed only from BLS data shifts the burden of proof (IRC 7491(b)).
- The Collection Financial Standards measure ability to pay; collection allows them, exam does not. The comparison is there to show the range, not to set the estimate.
- `claude_skills/preliminary-cash-t/SKILL.md` is generated from this skill by `tools/build_claude_skill.py`; rerun it after any change here.

## What the examiner decides

Whether the imbalance warrants questions at the initial interview, and whether, after the interview, there is a reasonable indication of unreported income that would justify a formal method (IRC 7602(e)).
