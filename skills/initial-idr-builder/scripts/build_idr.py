"""Initial IDR builder: drafts the first Form 4564 request(s) for a case from the data on hand, following the
IRM sequence for the organization the case is assigned to (SB/SE or LB&I).

Inputs
  <case_dir>/packet.json             the case packet (case.org = SBSE | LBI; case.exam_type = OFFICE | FIELD | LBI)
  --inputs <dir>                     results of the other skills (<skill>.json); each finding can carry idr_hints
  --as-of YYYY-MM-DD                 date used for the statute check (default: today)

Output (JSON): route (letters, enclosures, timing), the mandatory-step checklist with status and citation, and the
draft IDR(s): taxpayer-facing text plus, for each item, the internal reason, source finding and citation.
SB/SE: one focused Form 4564 tailored to the return. LB&I: an initial IDR for basic books and records (no
statement of issue), then one issue-focused IDR per issue, each with a statement of the issue.
Nothing is issued by this skill: the examiner reviews, edits and approves every IDR.
"""
import calendar, datetime as dt, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "reference"
STEPS = json.loads((REF / "irm_steps.json").read_text())
LIB = json.loads((REF / "idr_item_library.json").read_text())["items"]
FORM_NAME = {"SCH_C": "Schedule C", "1120": "Form 1120", "SCH_L": "Schedule L", "SCH_M-3": "Schedule M-3", "1040": "Form 1040"}


def months_between(a, b):
    return (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)


def lib(item_id):
    it = LIB[item_id]
    return LIB[it["alias"]] if "alias" in it else it


def amt(lines, form, ln):
    return sum(l["amount"] for l in lines if l["form"] == form and l["line"] == ln)


def load_inputs(d):
    out = {}
    if d and Path(d).exists():
        for f in Path(d).glob("*.json"):
            try:
                j = json.loads(f.read_text())
                if "skill" in j:
                    out[j["skill"]] = j
            except json.JSONDecodeError:
                pass
    return out


def checklist(p, org, inputs, as_of):
    out, flags = [], []
    case, tp = p["case"], p["taxpayer"]
    for s in STEPS[org] + STEPS["COMMON"]:
        status, evidence = "TO_DO", ""
        c = s["check"]
        if c == "STATUTE_12_MONTHS":
            ased = dt.date.fromisoformat(p["statute"]["ased"])
            m = months_between(as_of, ased)
            status = "DONE" if m >= 12 else "NEEDS_APPROVAL"
            evidence = f"ASED {ased.isoformat()}: {m} full months remaining as of {as_of.isoformat()}" + (" (extended by consent)" if p["statute"].get("extended") else "")
            if m < 12:
                flags.append({"code": "STATUTE_UNDER_12_MONTHS", "severity": "HIGH", "title": "Less than 12 months on the statute",
                              "detail": evidence + ". Managerial approval is required before the examination starts.", "amount": m, "citation": s["citation"]})
        elif c == "PRIOR_AUDITS_REVIEWED":
            pa = p.get("prior_audits")
            evidence = ("Prior audits: " + "; ".join(f"{a['tax_period']} {a['result']}" for a in pa)) if pa else "No prior audits on file"
            evidence += ". Check IDRS/CFOL for other IRS units working the taxpayer."
            status = "PARTLY_DONE" if pa is not None else "TO_DO"
        elif c == "LUQ_IDENTIFIED":
            ci = case.get("classification_issues", [])
            status = "DONE" if ci else "TO_DO"
            evidence = "Classification issues: " + "; ".join(f"{FORM_NAME.get(i['form'], i['form'])} line {i['line']} {i['label']}" for i in ci)
        elif c == "MIP_DONE":
            ct = inputs.get("preliminary-cash-t")
            status = "DONE" if ct else "TO_DO"
            evidence = (ct["summary"] + " (preliminary-cash-t)") if ct else "Run the preliminary-cash-t skill."
        elif c == "FILING_CHECKS":
            fc = inputs.get("required-filing-checks")
            yrs = (fc or {}).get("workpaper", {}).get("years")
            if yrs:
                status = "DONE" if yrs["status"] == "DONE" else "PARTLY_DONE"
                evidence = yrs["summary"] + " (required-filing-checks)"
            else:
                status, evidence = "TO_DO", "Verify prior, subsequent and related returns on IDRS/CFOL; run required-filing-checks."
        elif c == "RELATED_RETURNS":
            rr = p.get("related_returns", [])
            owners = [o for o in p.get("owners", []) if (o.get("pct") or 0) > 20 and o.get("tin_token")]
            status = "DONE" if rr or owners else "PARTLY_DONE"
            evidence = "Related returns: " + ("; ".join(f"{r['name']} Form {r['form']} ({r['relationship']})" for r in rr) or "none identified")
        elif c == "LETTERS":
            status, evidence = "TO_DO", letters(p, org)["summary"]
        elif c == "TIMING":
            status, evidence = "INFO", letters(p, org)["timing"]
        elif c == "CONTENT":
            status, evidence = "APPLIED", "Applied by this builder to the draft below."
        elif c in ("EXAMINER", "INFO"):
            status = "EXAMINER" if c == "EXAMINER" else "INFO"
        out.append({"id": s["id"], "step": s["step"], "rule": s["rule"], "status": status, "evidence": evidence, "citation": s["citation"]})
    return out, flags


def letters(p, org):
    case, tp = p["case"], p["taxpayer"]
    rep = tp.get("representative")
    biz_entity = tp.get("entity_type") in ("C_CORP", "S_CORP", "PARTNERSHIP")
    if org == "LBI":
        return {"initial_contact": "Letter 2205-L (LB&I Initial Contact Letter)", "enclosures": ["Publication 5125 (discussed at the opening conference)"],
                "timing": "Initial IDR for basic books and records after initial contact; issue-focused IDRs follow the opening conference, each discussed in draft first.",
                "summary": "Letter 2205-L by mail" + ("; representative on file" if rep else ""), "citations": ["LB&I-04-0616-003", "IRM 4.46.3.6"]}
    if case.get("exam_type") == "OFFICE":
        ic = "Letter 2202 (firm appointment) or " + ("Letter 3572-A (call-back)" if biz_entity else "Letter 3572 (call-back)")
        timing = "Send the focused Form 4564 with the initial contact letter."
        conf = "Letter 3573/3573-A confirming the appointment"
    else:
        ic = "Letter 2205 or 2205-A (field initial contact)"
        timing = "Send the detailed Form 4564 with the appointment confirmation letter: Letter 3253 (taxpayer) or Letter 3254 (representative)."
        conf = "Letter 3253 or 3254"
    enc = ["Publication 1", "Notice 609"]
    s = f"{ic} by mail, with Publication 1 and Notice 609 to the taxpayer"
    if rep:
        s += "; representative on file: copy with Letter 937 (Publication 1 and Notice 609 go to the taxpayer, not the representative)"
    return {"initial_contact": ic, "confirmation": conf, "enclosures": enc, "timing": timing, "summary": s,
            "citations": ["IRM 4.10.2.8.1", "IRM 4.10.2.8.1.1", "IRM 4.10.2.8.1.2", "IRM 4.10.2.10.1(1)"]}


def period_words(period):
    y, m = int(period[:4]), int(period[4:])
    last = calendar.monthrange(y, m)[1]
    end = dt.date(y, m, last)
    start = dt.date(y - 1, m, 1) + dt.timedelta(days=calendar.monthrange(y - 1, m)[1])  # first day after prior period end
    before = (start - dt.timedelta(days=1)).strftime("%B %Y")
    after_m = dt.date(y + (m // 12), m % 12 + 1, 1).strftime("%B %Y")
    desc = f"tax year {y} ({period})" if m == 12 else f"the tax year ending {end.strftime('%B %d, %Y')} ({period})"
    return desc, f" ({before} through {after_m})"


def fill(text, **kw):
    out = text
    for k, v in kw.items():
        out = out.replace("{" + k + "}", str(v))
    return out


def build(case_dir, inputs_dir=None, as_of=None):
    case_dir = Path(case_dir)
    p = json.loads((case_dir / "packet.json").read_text())
    org = p["case"]["org"]
    if org not in ("SBSE", "LBI"):
        raise ValueError("case.org must be SBSE or LBI")
    form, lines = p["return"]["form"], p["return"]["lines"]
    as_of = dt.date.fromisoformat(as_of) if as_of else dt.date.today()
    inputs = load_inputs(inputs_dir)
    period = p["return"]["tax_period"]
    pdesc, around = period_words(period)
    business = p["taxpayer"].get("business", "the business").lower()
    steps, flags = checklist(p, org, inputs, as_of)

    # requests triggered by the other skills
    wanted = []  # (item_id, detail list, issue, source)
    for skill, res in inputs.items():
        for h in res.get("idr_hints", []):
            wanted.append((h["item"], h.get("detail") or [], h.get("issue"), f"{skill}:{h['code']}"))
    uploaded = {u["kind"] for u in p.get("uploads", [])}
    bank_done = inputs.get("bank-deposits-analysis", {}).get("status") == "COMPLETE"
    notes = []
    if bank_done:
        known = {a["type"] + "-" + a["last4"] for a in p.get("accounts_known", [])}
        have = {u.get("account") for u in p.get("uploads", []) if u["kind"] == "BANK_STATEMENT"}
        missing = sorted(known - have)
        wanted = [w for w in wanted if w[0] != "BANK_STATEMENTS_ALL_ACCOUNTS"]
        if missing:
            wanted.append(("BANK_STATEMENTS_ALL_ACCOUNTS", [f" not yet provided: {', '.join(missing)}"], None, "packet:accounts_known"))
        notes.append("Statements already uploaded for " + ", ".join(sorted(have)) + "; not requested again. Ask at the interview whether other accounts exist.")
    if "TRIAL_BALANCE" in uploaded:
        wanted = [w for w in wanted if w[0] != "TRIAL_BALANCE_AND_MAPPING"]
    # classification issues (SB/SE: LUQ lines), skipping those another item already covers
    covered = {("SCH_C", "1"): "RECEIPTS_RECORDS", ("SCH_L", "7"): "SHAREHOLDER_LOAN_DOCUMENTS"}
    if org == "SBSE":
        for ci in p["case"].get("classification_issues", []):
            key = (ci["form"], ci["line"])
            if key in covered or ci["form"].startswith("SCH_M") or ci["form"] == "SCH_L":
                continue
            wanted.append(("LUQ_LINE", [ci], ci["label"], "packet:classification_issues"))

    # de-duplicate by item id (merge details), keep order of first appearance
    merged = {}
    for item_id, detail, issue, src in wanted:
        it = lib(item_id)
        if form not in it.get("forms", [form]) or org not in it.get("orgs", [org]):
            continue
        key = item_id if item_id not in ("LUQ_LINE", "M3_LINE_SUPPORT") else f"{item_id}:{issue}"
        if key in merged:
            merged[key]["detail"] += [d for d in detail if d not in merged[key]["detail"]]
            merged[key]["sources"].append(src)
        else:
            merged[key] = {"item_id": item_id, "detail": list(detail), "issue": issue, "sources": [src]}
    if form == "1040" and "BOOKS_AND_RECORDS_SCH_C" in merged and "GENERAL_LEDGER_SCH_C" in merged:
        merged["BOOKS_AND_RECORDS_SCH_C"]["sources"] += merged.pop("GENERAL_LEDGER_SCH_C")["sources"]

    def render(m):
        it = lib(m["item_id"])
        det = m["detail"]
        if m["item_id"] == "LUQ_LINE":
            ci = det[0]
            text = fill(it["text"], label=ci["label"].lower(), amount=f"{amt(lines, ci['form'], ci['line']):,}",
                        form_name=FORM_NAME.get(ci["form"], ci["form"]), line=ci["line"], period_desc=pdesc)
        elif m["item_id"] == "SOURCE_OF_DEPOSITS":
            text = fill(it["text"], period_desc=pdesc, detail="".join(f"\n   - {d}" for d in det))
        elif m["item_id"] == "BANK_STATEMENTS_ALL_ACCOUNTS":
            text = fill(it["text"], period_desc=pdesc, detail=around + ("; accounts" + "".join(det) if det else ""))
        elif m["item_id"] in ("BOOK_INCOME_RECONCILIATION",):
            text = fill(it["text"], period_desc=pdesc, detail="".join(f"\n   - {d}" for d in det))
        elif m["item_id"] == "M3_LINE_SUPPORT":
            text = fill(it["text"], period_desc=pdesc, detail=" and ".join(det))
        elif m["item_id"] in ("LIFE_INSURANCE_POLICIES", "SHAREHOLDER_LOAN_DOCUMENTS", "DELINQUENT_RETURNS", "EMPLOYMENT_TAX_FILINGS",
                              "INFORMATION_RETURN_FILINGS"):
            text = fill(it["text"], period_desc=pdesc, detail=(" (" + "; ".join(det) + ")") if det else "")
        elif m["item_id"] == "BOOKS_AND_RECORDS_CORP":
            text = fill(it["text"], period_desc=pdesc, detail="; the trial balance already provided need not be sent again" if "TRIAL_BALANCE" in uploaded else "")
        else:
            text = fill(it["text"], period_desc=pdesc, business=business, detail="")
        issue = fill(it.get("issue") or "", label=m["issue"] or "", issue=m["issue"] or "")
        return {"text": text, "internal": {"item_id": m["item_id"], "reason": it["reason"], "sources": m["sources"], "citation": it["citation"]},
                "issue": issue, "statement": fill(it.get("statement", ""), issue=m["issue"] or "")}

    rendered = [render(m) for m in merged.values()]
    std = "Additional records may be requested as the examination progresses."
    idrs = []
    if org == "SBSE":
        order = ["BOOKS_AND_RECORDS_SCH_C", "BOOKS_AND_RECORDS_CORP", "RECEIPTS_RECORDS", "BANK_STATEMENTS_ALL_ACCOUNTS", "SOURCE_OF_DEPOSITS",
                 "LOAN_AND_ASSET_RECORDS", "LUQ_LINE", "SHAREHOLDER_LOAN_DOCUMENTS", "LIFE_INSURANCE_POLICIES", "BOOK_INCOME_RECONCILIATION", "M3_LINE_SUPPORT",
                 "DELINQUENT_RETURNS", "EMPLOYMENT_TAX_FILINGS", "INFORMATION_RETURN_FILINGS"]
        rendered.sort(key=lambda r: order.index(r["internal"]["item_id"]) if r["internal"]["item_id"] in order else 99)
        idrs.append({"idr_no": 1, "kind": "INITIAL_FOCUSED", "subject": f"Examination of {FORM_NAME.get(form, form)}, {pdesc}",
                     "statement_of_issue": None, "items": [{"no": i + 1, **{k: r[k] for k in ("text", "internal")}} for i, r in enumerate(rendered)],
                     "submission": "Please have these records available at the initial interview on [date].",
                     "standard_statement": std})
    else:
        basic = render({"item_id": "LBI_BASIC_BOOKS", "detail": [], "issue": None, "sources": ["IRM 4.46.4.2(2)"]})
        idrs.append({"idr_no": 1, "kind": "INITIAL_BASIC_BOOKS", "subject": f"General business information and basic books and records, {pdesc}",
                     "statement_of_issue": None, "items": [{"no": "a", **{k: basic[k] for k in ("text", "internal")}}],
                     "submission": "Response date to be agreed with the taxpayer.", "standard_statement": std})
        for r in rendered:
            if r["internal"]["item_id"] == "LBI_BASIC_BOOKS":
                continue
            idrs.append({"idr_no": len(idrs) + 1, "kind": "ISSUE_FOCUSED", "subject": r["issue"],
                         "statement_of_issue": r["statement"] or r["issue"],
                         "items": [{"no": "a", "text": r["text"], "internal": r["internal"]}],
                         "submission": "Draft for discussion with the taxpayer (generally within 10 business days); response date to be agreed; "
                                       "IRS review of the response by [date].",
                         "standard_statement": None})
    findings = flags + [{"code": "IDR_DRAFTED", "severity": "INFO",
                         "title": f"Drafted {len(idrs)} IDR(s) with {sum(len(i['items']) for i in idrs)} request item(s) for {org.replace('LBI', 'LB&I').replace('SBSE', 'SB/SE')} rules",
                         "detail": "Examiner reviews, edits and approves before anything is issued.", "amount": None,
                         "citation": "IRM 4.10.2.10.1" if org == "SBSE" else "IRM 4.46.4.2(2); Exhibit 4.46.4-1"}]
    missing_inputs = [s for s in ("preliminary-cash-t", "required-filing-checks", "bank-deposits-analysis", "book-to-tax-reconciliation") if s not in inputs]
    confirm = ["Every request is a draft: remove anything not needed to resolve the issues (IRM 4.10.2.10.1(2))."]
    if missing_inputs:
        confirm.append("Not used because no result was found: " + ", ".join(missing_inputs) + ". Run them first for a fuller draft.")
    confirm += notes
    return {"skill": "initial-idr-builder", "case_id": p["case_id"], "org": org, "form": form, "tax_period": period, "status": "DRAFT",
            "summary": findings[-1]["title"], "findings": findings,
            "workpaper": {"route": {"org": org, "exam_type": p["case"].get("exam_type"), **letters(p, org)}, "mandatory_steps": steps, "idrs": idrs},
            "items_to_confirm": confirm, "idr_hints": [],
            "citations": sorted({s["citation"] for s in STEPS[org] + STEPS["COMMON"]})}


def to_markdown(res, taxpayer_name, tin):
    w = res["workpaper"]
    out = [f"# Initial IDR draft - {taxpayer_name} ({tin}) - {res['tax_period']}", "",
           f"**Organization rules:** {w['route']['org']}  |  **Initial contact:** {w['route']['initial_contact']}  |  **Timing:** {w['route']['timing']}", "",
           "## Mandatory steps (IRM order)", "", "| Step | Status | Evidence | Citation |", "|---|---|---|---|"]
    for s in w["mandatory_steps"]:
        out.append(f"| {s['id']} {s['step']} | {s['status']} | {s['evidence']} | {s['citation']} |")
    for i in w["idrs"]:
        out += ["", f"## Form 4564 draft - IDR {i['idr_no']}: {i['subject']}", ""]
        if i["statement_of_issue"]:
            out += [f"**Statement of issue:** {i['statement_of_issue']}", ""]
        for it in i["items"]:
            out.append(f"{it['no']}. {it['text']}")
            out.append(f"   - *Examiner only:* {it['internal']['reason']} Source: {', '.join(it['internal']['sources'])}. Citation: {it['internal']['citation']}.")
        out += ["", f"*{i['submission']}*"]
        if i["standard_statement"]:
            out.append(f"*{i['standard_statement']}*")
    out += ["", "## Items to confirm", ""] + [f"- {c}" for c in res["items_to_confirm"]]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    a = sys.argv
    inputs = a[a.index("--inputs") + 1] if "--inputs" in a else None
    as_of = a[a.index("--as-of") + 1] if "--as-of" in a else None
    res = build(a[1], inputs, as_of)
    if "--markdown" in a:
        p = json.loads((Path(a[1]) / "packet.json").read_text())
        print(to_markdown(res, p["taxpayer"]["name"], p["taxpayer"]["tin_token"]))
    else:
        print(json.dumps(res, indent=2))
