# Case packet (`cases/<case_id>/packet.json`)

The one input every skill reads. Fields a skill does not need may be left out.

| Field | Meaning |
|---|---|
| `case_id` | Case identifier |
| `case.org` | `SBSE` or `LBI`: selects the IRM rules in the IDR builder |
| `case.exam_type` | `OFFICE`, `FIELD` (SB/SE) or `LBI` |
| `case.tax_periods` | Tax periods as YYYYMM |
| `case.source` | Optional case source that selects a more specific playbook in the pre-contact package (for example `CAMPAIGN`) |
| `case.assigned_date` | Date the case was assigned (YYYY-MM-DD); the Cash T compares it with `augmentation.data_as_of`. Falls back to `case.opened_date` |
| `case.show_cfs_comparison` | `true` to show the Collection Financial Standards next to the BLS living-expense estimate in the Cash T (comparison only); default `false` |
| `case.classification_issues[]` | `{form, line, label}`: the classification check sheet issues (LUQ starting point) |
| `augmentation` | `{data_as_of, review_status, sources[], account_events[]}`: when the pre-contact data was last pulled, its review status (`PENDING_EXAMINER_REVIEW` until the examiner adopts it), and what was pulled. Data is refreshed every 30 days, on demand, or when an account event posts |
| `augmentation.account_events[]` | `{date, type}`: events on the taxpayer's account that the case subscribes to (an information return or amended return posting, for example). An event dated after `data_as_of` means a refresh is pending |
| `taxpayer` | `name, tin_token, entity_type (INDIVIDUAL / C_CORP / S_CORP / PARTNERSHIP), filing_status, household_size, city, county, state, business, representative`; for the optional standards comparison: `vehicles`, `vehicle_loans`, `persons_65_and_over` |
| `return.form`, `return.tax_period` | `1040` or `1120`; YYYYMM |
| `return.lines[]` | `{form, line, sub_id, desc, amount}` in canonical e-file form/line terms (`1040`, `SCH_1`, `SCH_B`, `SCH_C`, `SCH_SE`, `1120`, `SCH_L` with sub_id `BOY`/`EOY`, `SCH_M-1`, `SCH_M-2`, `SCH_M-3` with an `m3` object holding `book, temporary, permanent, tax`) |
| `information_returns[]` | `{form, payer, box, amount}` |
| `owners[]` | `{name, tin_token, pct, title}` (Schedule G) |
| `statute` | `{ased, extended}` |
| `prior_audits[]` | `{tax_period, result, issues[]}` |
| `related_returns[]` | `{tin_token, form, relationship, name}` |
| `accounts_known[]` | `{bank, type, last4, source}`: accounts known before contact (IRP, locator data) |
| `interview` | Facts from the initial interview: `date, cash_on_hand_begin, cash_on_hand_end, business_expenses_paid_in_cash, personal_expenses_paid_in_cash, asset_purchases[], nontaxable_sources[], deposit_confirmations[], statements[]`, and `ple_stated` |
| `interview.ple_stated` | Living expenses the taxpayer states: `{source: FORM_4822 / INTERVIEW, date, complete, categories[{category, amount}]}`. Categories: Food, Housing, Apparel and services, Transportation, Healthcare, Entertainment, Personal care, Education, Cash contributions, Other. `complete: true` means every category is accounted for |
| `records` | For the Cash T records stage when there is no bank deposits analysis result, or to supply balances a statement lacks: `{bank_accounts[{account, begin, end, source}], deposits{total, nonincome, source}}`. Entered balances take precedence over the statements |
| `filing_history` | What IDRS/CFOL and the return transcripts show before contact (synthetic here): `{source, as_of, returns[{form, tax_period, status: FILED / NOT_FILED / NOT_YET_DUE, filed, due, ased, lines[], tin_token?, name?}], filing_requirements[{form, frequency}], payer_filings[{form, box, tax_period, count, amount, payees[{name, tin_token?, amount}]}], employee_count}`. Returns with a `tin_token` belong to related taxpayers; `lines` use the same shape as `return.lines`. `payer_filings` are what the taxpayer filed as a payer (W-2s, Forms 1099 by form and box, with payees where known), from the payer master file (PMFOL) |
| `attestations` | Examiner attestations for pre-contact package steps, by step or item id: `{"P8": {by, date, note}}`, or a waiver `{by, date, waived: true, reason}` (not allowed for `MUST` steps) |
| `gate_7602e` | The documented reasonable indication: `{documented_date, method, narrative, manager_concurrence_date}`; null until documented |
| `uploads[]` | `{kind: BANK_STATEMENT / TRIAL_BALANCE / GENERAL_LEDGER, path, account}` |
