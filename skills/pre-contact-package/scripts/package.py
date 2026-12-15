"""Pre-contact package: one IRM-mapped checklist for a case, built from the organization's playbook and the other
skills' results.

The playbook (reference/playbook_<ORG>[_<SOURCE>].json) lists the steps the IRM requires before contact, in IRM order,
and what does each one: a bench skill, a step the initial IDR builder already evaluates, a skill still to be built,
or the examiner. The package marks each step DONE, PARTLY_DONE, NEEDS_EXAMINER, NEEDS_APPROVAL, OPEN, ATTESTED,
WAIVED, INFO or NOT_APPLICABLE, with the evidence and citation, so the case file shows the documentation the IRM
asks for. The calculations stay in the skills; only the rules (which steps, which citations) change by organization.

Inputs
  <case_dir>/packet.json     case.org (SBSE | LBI), optional case.source (for example CAMPAIGN), optional attestations
  --inputs <dir>             the other skills' results (<skill>.json; reassessed/ for later Cash T stages)
  --as-of YYYY-MM-DD         run date (default today)

Usage:  python package.py <case_dir> [--inputs <dir>] [--as-of YYYY-MM-DD] [--out <file.json>] [--md <file.md>]
Stdlib only. Nothing is issued or decided by this skill: the examiner reviews and adopts the package.
"""
import datetime as dt, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "reference"
# Worst first: the status of a step with several parts is the worst of its parts.
RANK = ["NEEDS_APPROVAL", "OPEN", "NEEDS_EXAMINER", "PARTLY_DONE", "DONE", "ATTESTED", "WAIVED", "INFO", "NOT_APPLICABLE"]
FROM_IDR = {"DONE": "DONE", "APPLIED": "DONE", "PARTLY_DONE": "PARTLY_DONE", "TO_DO": "OPEN", "EXAMINER": "NEEDS_EXAMINER",
            "NEEDS_APPROVAL": "NEEDS_APPROVAL", "INFO": "INFO"}
COMPLETE = ("DONE", "ATTESTED", "WAIVED", "INFO", "NOT_APPLICABLE")


def worst(statuses):
    s = [x for x in statuses if x not in ("INFO", "NOT_APPLICABLE")]
    return min(s, key=RANK.index) if s else (statuses[0] if statuses else "INFO")


def find_playbook(org, source=None):
    names = ([f"playbook_{org}_{source}.json"] if source else []) + [f"playbook_{org}.json"]
    for n in names:
        if (REF / n).exists():
            return n, json.loads((REF / n).read_text())
    return None, None


def load_inputs(d):
    out = {}
    if not d or not Path(d).exists():
        return out
    for sub, key in (("", ""), ("reassessed", ":REASSESSED"), ("records", ":RECORDS")):
        for f in (Path(d) / sub).glob("*.json"):
            try:
                j = json.loads(f.read_text())
            except json.JSONDecodeError:
                continue
            if "skill" in j and j.get("skill") != "pre-contact-package":
                out[j["skill"] + key] = j
    return out


def case_tags(p):
    form, lines = p["return"]["form"], p["return"]["lines"]
    if form == "1040":
        return {"1040", "1040_BUSINESS"} if any(l["form"] in ("SCH_C", "SCH_F") for l in lines) else {"1040"}
    return {form}


def repetitive_audit(p):
    """Same issues audited in either of the two preceding years (IRM 4.10.2.1.5). Returns (hit, evidence)."""
    y = int(p["return"]["tax_period"][:4])
    labels = [i["label"].lower() for i in p["case"].get("classification_issues", [])]
    hits = []
    for a in p.get("prior_audits") or []:
        if y - 2 <= int(a["tax_period"][:4]) < y:
            same = [i for i in a.get("issues", []) if any(i.lower() in l or l in i.lower() for l in labels)]
            if same:
                hits.append(f"{a['tax_period']} {a['result']}: {', '.join(same)}")
    if hits:
        return True, "Same issues audited in the two preceding years: " + "; ".join(hits) + ". Apply the repetitive audit rules."
    return False, "No prior audit of the same issues in the two preceding years in the packet."


def evaluate(done_by, ctx):
    """Status and evidence for one step or item from what does it. Several parts give the worst status."""
    parts = []
    inputs, idr = ctx["inputs"], ctx["idr_steps"]
    if "info" in done_by:
        parts.append(("INFO", done_by["info"]))
    if "skill" in done_by:
        key = done_by["skill"] + (":" + done_by["stage"] if done_by.get("stage") else "")
        r = inputs.get(key)
        if not r:
            parts.append(("OPEN", f"No result from {done_by['skill']}" + (f" ({done_by['stage']} stage)" if done_by.get("stage") else "") + "; run it."))
        else:
            wp, ok, ev = r.get("workpaper", {}), True, f"{r['summary']} ({done_by['skill']})"
            if "view" in done_by:
                ok = wp.get("view") == done_by["view"]
            if "finding_prefix" in done_by:
                f = [x for x in r.get("findings", []) if x["code"].startswith(done_by["finding_prefix"])]
                ok, ev = bool(f), ("; ".join(x["title"] for x in f) + f" ({done_by['skill']})") if f else "No information-return comparison in the result."
            if "section" in done_by:
                sec = wp.get(done_by["section"])
                if sec is None:
                    ok, ev = False, f"No {done_by['section']} section in the {done_by['skill']} result."
                else:
                    st_map = {"DONE": "DONE", "NOT_APPLICABLE": "NOT_APPLICABLE", "NEEDS_EXAMINER": "NEEDS_EXAMINER", "OPEN": "OPEN"}
                    parts.append((st_map.get(sec["status"], "OPEN"), sec["summary"] + f" ({done_by['skill']})"))
                    ok = None
            if "workpaper_key" in done_by:
                ok = done_by["workpaper_key"] in wp
                v = wp.get(done_by["workpaper_key"])
                if ok and isinstance(v, list):
                    ev = (", ".join(f"{o.get('name')} ({o.get('pct')}%)" for o in v) or "none over 20%") + f" ({done_by['skill']})"
                elif ok and isinstance(v, dict):
                    ev = ", ".join(f"{k} {val}" for k, val in v.items()) + f" ({done_by['skill']})"
            if ok is not None:
                parts.append(("DONE" if ok else "OPEN", ev))
    if "idr_step" in done_by:
        s = idr.get(done_by["idr_step"])
        if s is None:
            parts.append(("OPEN", "No result from initial-idr-builder; run it."))
        else:
            parts.append((FROM_IDR.get(s["status"], "OPEN"), s["evidence"] or s["rule"]))
    if done_by.get("check") == "REPETITIVE_AUDIT":
        hit, ev = repetitive_audit(ctx["packet"])
        parts.append(("NEEDS_EXAMINER" if hit else "DONE", ev))
        if hit:
            ctx["findings"].append({"code": "POSSIBLE_REPETITIVE_AUDIT", "severity": "MEDIUM", "title": "Possible repetitive audit",
                                    "detail": ev, "amount": None, "citation": "IRM 4.10.2.13; IRM 4.10.2.1.5"})
    if "skill_planned" in done_by:
        parts.append(("OPEN", f"Skill not built yet ({done_by['skill_planned']}); do this step manually."))
    if "examiner" in done_by:
        parts.append(("NEEDS_EXAMINER", done_by["examiner"]))
    status = worst([s for s, _ in parts])
    return status, "; ".join(e.rstrip(".") for _, e in parts if e) + "."


def apply_attestation(entry, requirement, ctx):
    a = (ctx["packet"].get("attestations") or {}).get(entry["id"])
    if not a or entry["status"] == "NOT_APPLICABLE":
        return
    entry["system_status"] = entry["status"]
    if a.get("waived"):
        if requirement == "MUST":
            ctx["findings"].append({"code": "WAIVER_NOT_ALLOWED", "severity": "MEDIUM", "title": f"{entry['id']} cannot be waived",
                                    "detail": f"The IRM says the examiner must do this step; the waiver recorded by {a.get('by', 'the examiner')} was not applied.",
                                    "amount": None, "citation": entry.get("citation", "")})
            return
        entry.update(status="WAIVED", evidence=f"Waived by {a.get('by')} on {a.get('date')}: {a.get('reason', 'no reason given')}")
        if not a.get("reason"):
            ctx["confirm"].append(f"{entry['id']}: a waiver needs a reason.")
    else:
        entry.update(status="ATTESTED", evidence=f"Attested by {a.get('by')} on {a.get('date')}: {a.get('note', '')}".rstrip(": "))


def build(case_dir, inputs_dir=None, as_of=None):
    case_dir = Path(case_dir)
    p = json.loads((case_dir / "packet.json").read_text())
    case = p["case"]
    org, source = case["org"], case.get("source")
    run_date = as_of or dt.date.today().isoformat()
    inputs = load_inputs(inputs_dir)
    idr = {s["id"]: s for s in (inputs.get("initial-idr-builder", {}).get("workpaper", {}).get("mandatory_steps") or [])}
    pb_file, pb = find_playbook(org, source)
    manifest = [{"skill": k.split(":")[0], "stage": r.get("stage") or (k.split(":")[1] if ":" in k else None), "status": r.get("status"),
                 "summary": r.get("summary"), "data_as_of": (r.get("package") or {}).get("data_as_of")} for k, r in sorted(inputs.items())]
    base = {"skill": "pre-contact-package", "case_id": p["case_id"], "org": org, "form": p["return"]["form"],
            "tax_period": p["return"]["tax_period"], "idr_hints": []}
    if not pb:
        return {**base, "status": "NO_PLAYBOOK", "summary": f"No pre-contact playbook for {org}" + (f" ({source})" if source else "") + " yet",
                "findings": [{"code": "NO_PLAYBOOK", "severity": "INFO", "title": f"No playbook for {org}",
                              "detail": f"Add reference/playbook_{org}.json. The other skills' results are listed in the manifest.",
                              "amount": None, "citation": ""}],
                "workpaper": {"playbook": None, "run_date": run_date, "checklist": [], "later": [], "manifest": manifest},
                "items_to_confirm": [], "citations": []}

    tags = case_tags(p)
    ctx = {"packet": p, "inputs": inputs, "idr_steps": idr, "findings": [], "confirm": []}
    checklist = []
    for s in pb["steps"]:
        entry = {k: s[k] for k in ("id", "group", "step", "requirement", "rule", "citation", "reviewed") if k in s}
        if s.get("items"):
            entry["items"] = []
            for it in s["items"]:
                e = {"id": it["id"], "item": it["item"], "requirement": it.get("requirement", s["requirement"]),
                     "citation": it.get("citation", s["citation"])}
                if it.get("applies_to") and not tags & set(it["applies_to"]):
                    e.update(status="NOT_APPLICABLE", evidence="Not for this type of return.")
                else:
                    e["status"], e["evidence"] = evaluate(it["done_by"], ctx)
                    apply_attestation(e, e["requirement"], ctx)
                entry["items"].append(e)
            entry["status"] = worst([i["status"] for i in entry["items"]])
            entry["evidence"] = ""
        else:
            entry["status"], entry["evidence"] = evaluate(s["done_by"], ctx)
        apply_attestation(entry, s["requirement"], ctx)
        checklist.append(entry)

    later = []
    for s in pb.get("later", []):
        e = {"id": s["id"], "step": s["step"], "citation": s["citation"]}
        if s.get("applies_to") and not tags & set(s["applies_to"]):
            e.update(status="NOT_APPLICABLE", evidence="Not for this type of return.")
        else:
            st, ev = evaluate(s["done_by"], ctx)
            e.update(status="DONE" if st == "DONE" else "LATER", evidence=ev if st == "DONE" else "After contact; not part of the pre-contact package.")
        later.append(e)

    # findings: statute approval (from the IDR builder), open mandatory steps, repetitive audit and waivers (added above)
    for f in inputs.get("initial-idr-builder", {}).get("findings", []):
        if f["code"] == "STATUTE_UNDER_12_MONTHS":
            ctx["findings"].insert(0, f)
    open_must = [c for c in checklist if c["requirement"] == "MUST" and c["status"] == "OPEN"]
    open_items = [i for c in checklist for i in c.get("items", []) if i["status"] == "OPEN" and i["requirement"] == "MUST"]
    if open_must:
        ctx["findings"].append({"code": "MANDATORY_STEPS_OPEN", "severity": "MEDIUM", "title": f"{len(open_must)} mandatory step(s) open",
                                "detail": "; ".join(f"{c['id']} {c['step']}" for c in open_must)
                                          + (f". Open items: {', '.join(i['id'] for i in open_items)}." if open_items else "."),
                                "amount": len(open_must), "citation": "IRM 4.10.2.3"})
    counts = {k: sum(1 for c in checklist if c["status"] == k) for k in RANK}
    done = counts["DONE"] + counts["ATTESTED"] + counts["WAIVED"]
    status = ("COMPLETE" if all(c["status"] in COMPLETE for c in checklist)
              else "INCOMPLETE" if counts["OPEN"] or counts["NEEDS_APPROVAL"] else "READY_FOR_EXAMINER_REVIEW")
    summary = (f"{done} of {len(checklist)} pre-contact steps done; {counts['NEEDS_EXAMINER'] + counts['PARTLY_DONE']} for the examiner; "
               f"{counts['OPEN']} open" + (f"; {counts['NEEDS_APPROVAL']} needs approval" if counts["NEEDS_APPROVAL"] else "") + f" ({pb['name']})")
    ctx["findings"].insert(0, {"code": "PACKAGE_STATUS", "severity": "INFO", "title": summary, "detail": f"Playbook {pb_file} version {pb['version']}.",
                               "amount": None, "citation": "; ".join(pb["authority"])})
    confirm = ["System-prepared package. The examiner reviews each step, adopts or revises it, and keeps it as the documentation of the "
               "pre-contact analysis (IRM 4.10.2.3(2)).",
               f"The playbook ({pb_file}) paraphrases the IRM and is for SME review; 'reviewed' on each step says where the provision was checked."]
    for c in checklist:
        for e in [c] + c.get("items", []):
            if e["status"] == "NEEDS_EXAMINER" and "items" not in e:
                confirm.append(f"{e['id']} {e.get('step') or e.get('item')}: {e['evidence']}")
    confirm += ctx["confirm"]
    return {**base, "status": status, "summary": summary, "findings": ctx["findings"],
            "workpaper": {"playbook": {"file": pb_file, "org": pb["org"], "name": pb["name"], "version": pb["version"], "authority": pb["authority"]},
                          "run_date": run_date, "case_tags": sorted(tags), "counts": {k: v for k, v in counts.items() if v},
                          "checklist": checklist, "later": later, "manifest": manifest},
            "items_to_confirm": confirm, "citations": pb["authority"]}


def to_markdown(res):
    w = res["workpaper"]
    out = [f"# Pre-contact package - {res['case_id']} ({res['org']}, Form {res['form']}, {res['tax_period']})", "",
           f"**Status:** {res['status']}  |  **Summary:** {res['summary']}  |  **Run date:** {w['run_date']}", ""]
    if w.get("playbook"):
        out += [f"Playbook: {w['playbook']['name']} ({w['playbook']['file']}, version {w['playbook']['version']}); "
                f"authority {', '.join(w['playbook']['authority'])}.", ""]
    out += ["## Findings", "", "| Severity | Finding | Detail | Citation |", "|---|---|---|---|"]
    out += [f"| {f['severity']} | {f['title']} | {f['detail']} | {f['citation']} |" for f in res["findings"]]
    if w["checklist"]:
        out += ["", "## Pre-contact checklist", "", "| Step | Requirement | Status | Evidence or what is needed | Citation |", "|---|---|---|---|---|"]
        for c in w["checklist"]:
            out.append(f"| **{c['id']} {c['step']}** | {c['requirement']} | {c['status']} | {c['evidence']} | {c['citation']} |")
            for i in c.get("items", []):
                out.append(f"| &nbsp;&nbsp;{i['id']} {i['item']} | {i['requirement']} | {i['status']} | {i['evidence']} | {i['citation']} |")
    if w.get("later"):
        out += ["", "## After contact", "", "| Step | Status | Evidence | Citation |", "|---|---|---|---|"]
        out += [f"| {e['id']} {e['step']} | {e['status']} | {e['evidence']} | {e['citation']} |" for e in w["later"]]
    if w.get("manifest"):
        out += ["", "## Skill results used", "", "| Skill | Stage | Status | Summary | Data as of |", "|---|---|---|---|---|"]
        out += [f"| {m['skill']} | {m['stage'] or ''} | {m['status']} | {m['summary']} | {m['data_as_of'] or ''} |" for m in w["manifest"]]
    if res.get("items_to_confirm"):
        out += ["", "## For the examiner", ""] + [f"- {c}" for c in res["items_to_confirm"]]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    a = sys.argv[1:]
    opt = lambda k: a[a.index(k) + 1] if k in a else None
    res = build(a[0], opt("--inputs"), opt("--as-of"))
    if opt("--out"):
        Path(opt("--out")).write_text(json.dumps(res, indent=2))
    if opt("--md"):
        Path(opt("--md")).write_text(to_markdown(res))
    if not opt("--out") and not opt("--md"):
        print(json.dumps(res, indent=2))
