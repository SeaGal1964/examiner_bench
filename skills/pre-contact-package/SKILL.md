---
name: pre-contact-package
description: Builds the pre-contact package for an exam case at assignment - one IRM-mapped checklist of the mandatory pre-contact steps for the case's organization (SB/SE, IRM 4.10.2 and 4.10.5), showing for each step whether a bench skill did it, the examiner must do or attest it, or it is still open, with evidence and citations. Use after the other skills have run, when a case is assigned or refreshed.
---

# Pre-contact package

One bench, with the organization's rules kept in a playbook. The calculations stay in the skills (Cash T, bank
deposits, book-to-tax, IDR builder); the playbook says which steps the IRM requires for this kind of case, in IRM
order, and what does each one. The package is the draft of the documentation IRM 4.10.2.3(2) requires; the
examiner reviews and adopts it.

## Playbooks

`reference/playbook_<ORG>[_<SOURCE>].json`, picked by `case.org` and, if present, `case.source` (for example
`CAMPAIGN`); the most specific file wins.

| Playbook | Status |
|---|---|
| `playbook_SBSE.json` | Steps P1-P10 from IRM 4.10.2 (initial screening, in-depth pre-contact analysis: LUQ items, minimum income probes, required filing checks; audit potential; survey decision; planning; initial contact) and IRM 4.10.5, plus the after-contact steps the bench covers. SME to confirm. |
| LB&I | Not yet. LB&I cases report `NO_PLAYBOOK` and list the skill results; the LB&I playbook will follow the Compliance Checks Tool (IRM Exhibit 4.46.3-5) and IRM 4.46.3. |

Each step has `requirement` (`MUST`, `SHOULD`, `LISTED`, `INFO`), `citation`, `reviewed` (where the provision was
checked) and `done_by`, which can combine:

| `done_by` | Meaning |
|---|---|
| `skill` | A bench skill's result (optionally a `stage`, a workpaper `view`, a `finding_prefix`, a `workpaper_key` that must be present, or a `section` whose own status is used, as in required-filing-checks) |
| `idr_step` | A step the initial IDR builder already evaluates (S1-S10), so the two never disagree |
| `check` | A check done here (`REPETITIVE_AUDIT`: the same issues audited in either of the two preceding years, IRM 4.10.2.1.5) |
| `skill_planned` | A skill not built yet (`pre-contact-research`): the step is OPEN until it is done by hand |
| `examiner` | The examiner must do or decide it |
| `info` | A limit that applies to the whole package (for example no Title 31 inquiries, IRM 4.10.5.9) |

`applies_to` limits an item to `1040`, `1040_BUSINESS` (a Schedule C or F) or `1120`.

## Statuses

`DONE`, `PARTLY_DONE`, `NEEDS_EXAMINER`, `NEEDS_APPROVAL` (statute under 12 months), `OPEN`, `ATTESTED`, `WAIVED`,
`INFO`, `NOT_APPLICABLE`. A step with items takes the worst status of its items. The package is `COMPLETE` when every
step is done, attested, waived or not applicable; `READY_FOR_EXAMINER_REVIEW` when nothing is open or waiting for
approval; otherwise `INCOMPLETE`.

Examiner attestations go in the packet: `attestations: {"P8": {"by", "date", "note"}}`. A waiver is
`{"by", "date", "waived": true, "reason"}` and is applied only to steps that are not `MUST`; a waiver of a `MUST`
step is refused and reported.

## Output

The common result shape, with `workpaper.checklist` (steps and items, each with status, evidence and citation),
`workpaper.later` (after-contact steps: bank account analysis, the updated T-account, Schedule M analysis),
`workpaper.manifest` (every skill result used, with stage and data date) and a readable `pre-contact-package.md`.

```
python scripts/package.py <case_dir> --inputs <outputs_dir> [--as-of YYYY-MM-DD] [--out result.json] [--md package.md]
```

## Rules

- The package computes nothing new about the taxpayer; it reports what the skills found and what is left.
- A drafted IDR is not a sent IDR: the initial contact step stays with the examiner.
- The playbook paraphrases the IRM. Read the cited provision before relying on it.
