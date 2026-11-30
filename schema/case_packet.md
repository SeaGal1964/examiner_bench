# Case packet (`cases/<case_id>/packet.json`)

The one input every skill reads. Fields a skill does not need may be left out.

| Field | Meaning |
|---|---|
| `case_id` | Case identifier |
| `case.org` | `SBSE` or `LBI`: selects the IRM rules in the IDR builder |
| `case.exam_type` | `OFFICE`, `FIELD` (SB/SE) or `LBI` |
| `case.tax_periods` | Tax periods as YYYYMM |
| `case.show_cfs_comparison` | `true` to show the Collection Financial Standards next to the BLS living-expense estimate in the Cash T (comparison only); default `false` |
| `case.classification_issues[]` | `{form, line, label}`: the classification check sheet issues (LUQ starting point) |
| `taxpayer` | `name, tin_token, entity_type (INDIVIDUAL / C_CORP / S_CORP / PARTNERSHIP), filing_status, household_size, city, county, state, business, representative`; for the optional standards comparison: `vehicles`, `vehicle_loans`, `persons_65_and_over` |
| `return.form`, `return.tax_period` | `1040` or `1120`; YYYYMM |
| `return.lines[]` | `{form, line, sub_id, desc, amount}` in canonical e-file form/line terms (`1040`, `SCH_1`, `SCH_B`, `SCH_C`, `SCH_SE`, `1120`, `SCH_L` with sub_id `BOY`/`EOY`, `SCH_M-1`, `SCH_M-2`, `SCH_M-3` with an `m3` object holding `book, temporary, permanent, tax`) |
| `information_returns[]` | `{form, payer, box, amount}` |
| `owners[]` | `{name, tin_token, pct, title}` (Schedule G) |
| `statute` | `{ased, extended}` |
| `prior_audits[]` | `{tax_period, result, issues[]}` |
| `related_returns[]` | `{tin_token, form, relationship, name}` |
| `accounts_known[]` | `{bank, type, last4, source}`: accounts known before contact (IRP, locator data) |
| `interview` | Facts from the initial interview: `date, cash_on_hand_begin, cash_on_hand_end, business_expenses_paid_in_cash, personal_expenses_paid_in_cash, asset_purchases[], nontaxable_sources[], deposit_confirmations[], statements[]` |
| `gate_7602e` | The documented reasonable indication: `{documented_date, method, narrative, manager_concurrence_date}`; null until documented |
| `uploads[]` | `{kind: BANK_STATEMENT / TRIAL_BALANCE / GENERAL_LEDGER, path, account}` |
