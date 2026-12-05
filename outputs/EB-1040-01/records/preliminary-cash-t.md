# preliminary-cash-t - EB-1040-01 (SBSE, Form 1040, 202312)

**Status:** COMPLETE  |  **Summary:** Cash T (with records): applications exceed sources

## Findings

| Severity | Finding | Detail | Amount | Citation |
|---|---|---|---|---|
| HIGH | Cash T (with records): applications exceed sources | Sources 72,540; applications 135,105; difference 62,565 (86% of sources). | 62,565 | IRM 4.10.4.2.3.1(4), (6) (T-account updated through the interview and the examination) |
| INFO | Information returns are within reported gross receipts | Forms 1099-K/NEC/MISC total 70,900 against Schedule C line 1 of 72,400; 1,500 of receipts has no information return (cash, checks or unreported payers). | 1,500 | IRM 4.10.4.2.3.1(6) (add information-return income not on the return); IRM 4.10.2.3.2 |
| HIGH | Net deposits exceed reported receipts | Net deposits 95,200 against 72,400 reported; difference 22,800. Source: bank-deposits-analysis (deposits less identified nontaxable items, against Schedule C gross receipts). | 22,800 | IRM 4.10.4.2.3.7(4), (5), (8) (bank account analysis: deposits against reported gross income) |

## Items for the examiner to confirm

- Form 1098 shows mortgage interest of 11,200. The BLS estimate already includes housing; where an actual amount is on the return (Schedule A), replace the BLS share with it (IRM 4.10.4.2.3.1(3)).
- Account CHECKING-4417: beginning and ending balances are not on the statement; get them (statement or bank) and enter them in records.bank_accounts. Not in the T.
- Living expenses (all or in part) are a BLS estimate (all-income averages for the household size and region), not an allowance and not proof of spending. Statistical data cannot be used to increase income to the national average (IRM 4.10.4.5.1.3). SME to confirm the method in reference/bls_ces_ple.json.
- Materiality (bench rule, SME to confirm): an excess of at least $10,000 and 10% of the base. The IRM sets no dollar threshold: IRM 4.10.4.2.3.1(2) weighs the size of the imbalance, results over several years, ratios and industry figures, and the imbalance relative to the tax liability.
- The T-account is a screening tool and does not itself trigger IRC 7602(e) (IRM 4.10.4.2.3.1(7)). Before any formal indirect method (IRM 4.10.4.5), document the reasonable indication of unreported income; none is recorded.
