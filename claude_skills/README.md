# Claude account skills

Single-file versions of bench skills, as saved to a Claude account. Each `SKILL.md` carries its instructions and
its script inside the file, so it works in a Claude chat on its own: give Claude a return's lines (pasted or
uploaded) and it builds the case packet, runs the script and reports the findings with citations.

| Skill | Bench version | Difference |
|---|---|---|
| [`preliminary-cash-t`](preliminary-cash-t/SKILL.md) | [`skills/preliminary-cash-t`](../skills/preliminary-cash-t/SKILL.md) | The living-expense table is built into the script instead of read from `reference/living_expense_table.csv`. Results are the same: `tests/test_skills.py` checks both versions against the same cases. |

To install: in Claude, open the skills settings and upload the `SKILL.md` (or save it from a skill proposal card).
If you change the bench version, update this copy too so the two stay in step.
