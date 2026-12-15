---
name: required-filing-checks
description: Required filing checks for an SB/SE exam case before contact (IRM 4.10.2.3.3 and IRM 4.10.5) - which prior and subsequent returns must be checked and whether they are filed, the comparative analysis with horizontal and vertical ratios, employment tax returns, information returns, health coverage returns, related returns and the sphere of influence. Use at case assignment, after the filing history is pulled.
---

# Required filing checks

Works from the filing history in the packet (`filing_history`: what IDRS/CFOL, INOLE, PMFOL, BMFOLU and the return
transcripts show). Each section has its own status, summary and citation; the pre-contact package reads them.

| Section | What it checks | IRM |
|---|---|---|
| `years` | Prior years with an open statute (and unfiled prior years), the immediate prior year even if closed, and subsequent returns filed or due; each filed or not | 4.10.2.3.3(2); 4.10.5.3(1) |
| `comparative_analysis` | The return against each required year: line items that changed significantly, lines or schedules in one year only, loss patterns (IRC 183 reminder), years to consider examining | 4.10.2.3.3(3), (4); 4.10.5.3.1 |
| `ratios` | Horizontal and vertical analyses: each line as a share of gross receipts, year by year (the business-ratio probe) | 4.10.2.3.2; 4.10.5.3.1(3) |
| `employment_tax` | Forms 941 and 940 for the year when the return shows wages or the account has the requirement; W-2 wages against the return | 4.10.5.5; 4.10.5.5.1 |
| `information_returns` | Expenses that usually need Forms 1099 (contract labor and professional fees: 1099-NEC box 1; rents: 1099-MISC box 1) against the Forms 1099 the taxpayer filed, from the payer master file: none filed, fewer filed than deducted, filed with no matching expense line (where were the payments deducted?), and forms to related parties. The examiner still asks about reporting procedures | 4.10.5.6.1 |
| `health_coverage` | Whether the employer could be an applicable large employer on its W-2 count | 4.10.5.13 |
| `related_returns` | Related and owner returns filed; related-party transactions to check on both sides (for example shareholder loans) | 4.10.5.4; 4.10.5.4.1 |
| `sphere_of_influence` | Every category of return: income, related, employment, information, gift, excise and pension | 4.10.5.2.1 |

Unfiled returns, missing employment tax returns and expenses with no Forms 1099 become `idr_hints`
(`DELINQUENT_RETURNS`, `EMPLOYMENT_TAX_FILINGS`, `INFORMATION_RETURN_FILINGS`) for the initial IDR builder.

```
python scripts/filing_checks.py <case_dir> [--as-of YYYY-MM-DD]
```

## Rules

- "Significant change" is a bench rule: at least $5,000 and 25% (SME to confirm). The IRM asks the examiner to
  address any line items that significantly changed between years and sets no figure.
- The skill lists years to consider examining; the examiner decides, and if the audit is not expanded, explains why
  in the narrative (IRM 4.10.5.2.4(2)).
- Information-return expectations are only indications: payee rules decide (corporate payees are generally exempt),
  so the examiner confirms at the interview.
- These are the SB/SE checks. LB&I uses the required compliance checks in IRM Exhibit 4.46.3-5, not loaded yet.
