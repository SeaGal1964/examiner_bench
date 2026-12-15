# Examiner in a Box: skill bench

A set of exam skills that a workflow (or an examiner) calls when a case warrants it. Each skill is a Claude Skills
folder: instructions (`SKILL.md`), code (`scripts/`) and reference tables (`reference/`). A Python test bench runs
any skill against any case.

**All data is synthetic.** Every taxpayer, TIN token, bank and amount is fictional.

## The skills

| Skill | Stage | What it does |
|---|---|---|
| [`preliminary-cash-t`](skills/preliminary-cash-t/SKILL.md) | Case assignment, then reassessed, then with records | Minimum income probes (IRM 4.10.2.3.2): staged Cash T for Form 1040 (pre-contact package; reassessed with interview facts and Form 4822 living expenses; with bank balances and the deposits comparison); balance sheet analysis for Form 1120. |
| [`required-filing-checks`](skills/required-filing-checks/SKILL.md) | Case assignment | Required filing checks (IRM 4.10.2.3.3, 4.10.5): prior and subsequent years required and filed, comparative analysis with horizontal and vertical ratios, employment tax, information returns, health coverage returns, related returns and the sphere of influence. Unfiled returns and missing Forms 1099 become IDR requests. |
| [`bank-deposits-analysis`](skills/bank-deposits-analysis/SKILL.md) | Bench | Reads uploaded bank statements (CSV or PDF), classifies deposits, runs the bank account analysis probe and drafts the bank deposits and cash expenditures computation, held until the 7602(e) indication is documented. |
| [`book-to-tax-reconciliation`](skills/book-to-tax-reconciliation/SKILL.md) | Bench | Reconciles an uploaded trial balance to Form 1120 Schedule M-1 or M-3 (or a Schedule C ledger). |
| [`initial-idr-builder`](skills/initial-idr-builder/SKILL.md) | Bench | Drafts the initial Form 4564 request(s) following the IRM steps for the case's organization: SB/SE (IRM 4.10.2) or LB&I (IRM 4.46.3, 4.46.4). |
| [`pre-contact-package`](skills/pre-contact-package/SKILL.md) | Case assignment, runs last | One IRM-mapped checklist of the mandatory pre-contact steps for the case's organization, from a playbook (SB/SE: IRM 4.10.2, 4.10.5): which steps a skill did, which the examiner must do or attest, which are open. LB&I playbook to follow. |

One bench serves every organization: the skills do the same arithmetic for every case, and the rules that differ
(which steps are required, citations, thresholds, letters) live in per-organization reference files that the skills
read from `case.org`.

Every skill returns the same shape:

```
skill, case_id, org, form, tax_period, status, summary,
findings[]          code, severity (HIGH | MEDIUM | INFO), title, detail, amount, citation
workpaper{}         the computation, for the examiner's workpapers
items_to_confirm[]  what the examiner must check or decide
idr_hints[]         requests the IDR builder can draft from this result
citations[]
```

Severity means the same thing in every skill:

| Severity | Meaning |
|---|---|
| `HIGH` | A material exception (it meets the skill's materiality test; for the Cash T, information returns and deposits: an excess of at least $10,000 and 10% of the base), or a schedule or reconciliation that does not tie. Develop it at the next contact. |
| `MEDIUM` | An exception below the materiality test, or an item to raise with the taxpayer. |
| `INFO` | No exception; context for the examiner. |

The IRM sets no dollar threshold for materiality: IRM 4.10.4.2.3.1(2) weighs the size of the imbalance, results over several
years, ratios and industry figures, and the imbalance relative to the tax liability. The bench rule stands in for that judgment
until an SME sets it.

Code does the arithmetic; the examiner decides. Nothing is issued or posted by a skill.

### Claude account version

[`claude_skills/preliminary-cash-t`](claude_skills/README.md) is the single-file version of the Cash T skill saved to a Claude
account (all three stages; in a chat, the records stage takes bank figures entered in the packet). It is generated from the bench skill by
`tools/build_claude_skill.py`, with the reference data built into the script, and a test checks the two give identical results.

## Run it

Python 3.10 or later. The skills use only the standard library, except PDF statements, which need `pdfplumber`.

```
pip install -r requirements.txt        # pdfplumber, reportlab (reportlab only to rebuild the sample PDF)
python tools/make_cases.py             # rebuild the synthetic cases (already in the repo)
python bench/run.py --as-of 2026-11-24 # every skill on every case; results in outputs/
python bench/run.py EB-1040-01 bank-deposits-analysis
python bench/run.py --compare-cfs      # Cash T also shows the Collection Financial Standards, for comparison only
python tools/build_claude_skill.py     # regenerate the single-file Claude skill after changing the Cash T skill
python -m unittest discover -s tests -v
```

Results: `outputs/<case>/<skill>.json` and a readable `.md`; the IDR draft is `outputs/<case>/initial-idr-draft.md`; the
pre-contact checklist is `outputs/<case>/pre-contact-package.md`. The Cash T
stages are `outputs/<case>/preliminary-cash-t.json` (pre-contact), `reassessed/` and `records/`.

## The cases

| Case | Org | Return | Uploads | What it shows |
|---|---|---|---|---|
| `EB-1040-01` Rowan T. Kessler | SB/SE field | 1040, Schedule C | Checking (CSV), savings (PDF) | Pre-contact Cash T does not balance (68%, with living expenses estimated from BLS 2023 data); reassessed with a cash van purchase from the interview; with records, savings balance increase from the PDF and checking balances still needed; optional Collection Financial Standards comparison; deposits exceed receipts; BDCE draft $29,600 understatement, waiting on the 7602(e) gate; one focused IDR |
| `EB-1120-S01` Harbor Lane Millwork Inc. | SB/SE field | 1120, Schedule M-1 | Trial balance | Officer life insurance deducted with no M-1 add-back; loans to the 100% shareholder up $85,000; one focused IDR |
| `EB-1120-L01` Cascadia Freight Holdings Inc. | LB&I | 1120, Schedule M-3 | Trial balance | Book income does not tie to M-3 Part I line 11 (an unmapped $150,000 accrual); largest differences ranked; initial books-and-records IDR plus issue-focused IDRs |

## Adding a case

Create `cases/<case_id>/packet.json` (see [`schema/case_packet.md`](schema/case_packet.md)) and put uploads under
`cases/<case_id>/uploads/`. Then `python bench/run.py <case_id>`.

## SME to confirm

- The BLS living-expense method (household-size spending less personal insurance and pensions, scaled by region; all-income averages), the BLS years loaded (2022, 2023), and the grouping of BLS rows into the Form 4822 categories (`category_map`).
- Whether the optional Collection Financial Standards comparison is useful to examiners, and adding the counties and standards years needed.
- The materiality rule behind `HIGH`: an excess of at least $10,000 and 10% of the base (Cash T, information returns, deposits).
- Deposit classification patterns and the BDCE line 8 treatment.
- Schedule M-3 line references and the nondeductible-expense keyword list.
- The "significant change" rule in the comparative analysis (at least $5,000 and 25%) and the list of Schedule C and Form 1120 lines that usually need Forms 1099.
- The SB/SE pre-contact playbook (`skills/pre-contact-package/reference/playbook_SBSE.json`): the steps, their must/should status and the after-contact steps.
- The IRM step table in `skills/initial-idr-builder/reference/irm_steps.json`, which paraphrases IRM 4.10.2, 4.46.3, 4.46.4 and LB&I interim guidance; check each cited provision.
