"""Test bench: run any skill (or all of them, in order) against any synthetic case.

  python bench/run.py                         run every skill on every case
  python bench/run.py EB-1040-01              every skill on one case
  python bench/run.py EB-1040-01 bank-deposits-analysis
  python bench/run.py --as-of 2026-11-24 ...  date used for the statute check and the data-freshness check (default today)
  python bench/run.py --compare-cfs ...        also show the Collection Financial Standards next to the BLS living-expense
                                              estimate in the Cash T (comparison only; off unless asked for)

Results go to outputs/<case>/<skill>.json plus a readable outputs/<case>/<skill>.md.
The Cash T is staged. outputs/<case>/preliminary-cash-t.json is the PRE_CONTACT version, from the return and
augmentation data only (what is packaged at case assignment). If the packet has interview facts, the REASSESSED
version is written to outputs/<case>/reassessed/. For Form 1040, once the bank deposits analysis has run, the RECORDS
version (bank balances and the deposits comparison) is written to outputs/<case>/records/. The initial IDR builder
reads the other skills' results from outputs/<case>/. The pre-contact package runs last: it reads every result and
writes the IRM-mapped checklist for the case's organization to outputs/<case>/pre-contact-package.md.
"""
import importlib.util, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {"preliminary-cash-t": ("scripts/cash_t.py", "run"),
          "required-filing-checks": ("scripts/filing_checks.py", "run"),
          "bank-deposits-analysis": ("scripts/bdce.py", "run"),
          "book-to-tax-reconciliation": ("scripts/book_to_tax.py", "run"),
          "initial-idr-builder": ("scripts/build_idr.py", "build"),
          "pre-contact-package": ("scripts/package.py", "build")}
ORDER = list(SKILLS)


def load(skill):
    rel, fn = SKILLS[skill]
    path = ROOT / "skills" / skill / rel
    spec = importlib.util.spec_from_file_location(skill.replace("-", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.parent))
    spec.loader.exec_module(mod)
    return mod, getattr(mod, fn)


def md(res):
    out = [f"# {res['skill']} - {res['case_id']} ({res['org']}, Form {res['form']}, {res['tax_period']})", "",
           f"**Status:** {res['status']}  |  **Summary:** {res['summary']}", "", "## Findings", "",
           "| Severity | Finding | Detail | Amount | Citation |", "|---|---|---|---|---|"]
    for f in res["findings"]:
        a = f"{f['amount']:,}" if isinstance(f.get("amount"), (int, float)) else ""
        out.append(f"| {f['severity']} | {f['title']} | {f['detail']} | {a} | {f['citation']} |")
    if res.get("items_to_confirm"):
        out += ["", "## Items for the examiner to confirm", ""] + [f"- {c}" for c in res["items_to_confirm"]]
    return "\n".join(out) + "\n"


def run_case(case, skills, as_of=None, compare_cfs=None):
    cdir = ROOT / "cases" / case
    odir = ROOT / "outputs" / case
    odir.mkdir(parents=True, exist_ok=True)
    results = {}
    for s in skills:
        mod, fn = load(s)
        if s == "preliminary-cash-t":
            res = fn(cdir, "PRE_CONTACT", compare_cfs, None, as_of)
            packet = json.loads((cdir / "packet.json").read_text())
            if packet.get("interview"):
                write_stage(odir, "reassessed", s, fn(cdir, "REASSESSED", compare_cfs, None, as_of))
        elif s == "pre-contact-package":
            res = fn(cdir, odir, as_of)
            (odir / f"{s}.json").write_text(json.dumps(res, indent=2))
            (odir / f"{s}.md").write_text(mod.to_markdown(res))
            results[s] = res
            print(f"{case:12} {s:28} {res['status']:12} {res['summary']}")
            continue
        elif s == "initial-idr-builder":
            res = fn(cdir, odir, as_of)
            p = json.loads((cdir / "packet.json").read_text())
            (odir / "initial-idr-draft.md").write_text(mod.to_markdown(res, p["taxpayer"]["name"], p["taxpayer"]["tin_token"]))
        elif s == "required-filing-checks":
            res = fn(cdir, as_of)
        else:
            res = fn(cdir)
        (odir / f"{s}.json").write_text(json.dumps(res, indent=2))
        (odir / f"{s}.md").write_text(md(res))
        results[s] = res
        print(f"{case:12} {s:28} {res['status']:12} {res['summary']}")
        bd = results.get("bank-deposits-analysis")
        if s == "bank-deposits-analysis" and res["form"] == "1040" and bd["workpaper"].get("bank_account_analysis"):
            _, cash_t = load("preliminary-cash-t")      # records stage of the Cash T, from the bank deposits result
            rr = cash_t(cdir, "RECORDS", compare_cfs, bd, as_of)
            write_stage(odir, "records", "preliminary-cash-t", rr)
            print(f"{case:12} {'preliminary-cash-t (records)':28} {rr['status']:12} {rr['summary']}")
    return results


def write_stage(odir, folder, skill, res):
    (odir / folder).mkdir(exist_ok=True)
    (odir / folder / f"{skill}.json").write_text(json.dumps(res, indent=2))
    (odir / folder / f"{skill}.md").write_text(md(res))


if __name__ == "__main__":
    args = [a for a in sys.argv[1:]]
    as_of = None
    compare_cfs = True if "--compare-cfs" in args else None
    args = [a for a in args if a != "--compare-cfs"]
    if "--as-of" in args:
        i = args.index("--as-of"); as_of = args[i + 1]; del args[i:i + 2]
    cases = [args[0]] if args else sorted(p.name for p in (ROOT / "cases").iterdir() if (p / "packet.json").exists())
    skills = [args[1]] if len(args) > 1 else ORDER
    for c in cases:
        run_case(c, skills, as_of, compare_cfs)
