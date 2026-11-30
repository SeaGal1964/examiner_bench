"""Build the single-file Claude account skill from the bench skill, so the two cannot drift apart.

  python tools/build_claude_skill.py

Reads skills/preliminary-cash-t/scripts/cash_t.py and its reference/*.json, puts the reference data inside the
script (_EMBEDDED), and writes claude_skills/preliminary-cash-t/SKILL.md from tools/claude_skill_preliminary_cash_t.md.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SK = ROOT / "skills" / "preliminary-cash-t"
script = (SK / "scripts" / "cash_t.py").read_text()
data = {p.name: json.loads(p.read_text()) for p in sorted((SK / "reference").glob("*.json"))}
marker = "_EMBEDDED = None  # filled in by tools/build_claude_skill.py"
line = next(l for l in script.splitlines() if l.startswith(marker))
embedded = "_EMBEDDED = json.loads(" + repr(json.dumps(data, separators=(",", ":"))) + ")  # reference data built in"
script = script.replace(line, embedded)
out = (ROOT / "tools" / "claude_skill_preliminary_cash_t.md").read_text().replace("{{SCRIPT}}", script)
dest = ROOT / "claude_skills" / "preliminary-cash-t" / "SKILL.md"
dest.write_text(out)
print("wrote", dest.relative_to(ROOT), f"({len(out):,} characters)")
