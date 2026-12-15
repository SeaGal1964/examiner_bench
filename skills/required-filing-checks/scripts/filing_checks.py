"""Required filing checks (SB/SE, IRM 4.10.2.3.3 and IRM 4.10.5) from the filing history on hand before contact.

Sections of the result (each with a status, a summary and its citation), read by the pre-contact package:
  years                 which prior and subsequent returns must be checked, and whether each is filed (IRM 4.10.5.3(1))
  comparative_analysis  line items that changed significantly between years, lines in one year only (IRM 4.10.5.3.1)
  ratios                horizontal and vertical analysis: each line as a share of gross receipts, year by year
                        (the business-ratio probe, IRM 4.10.2.3.2; ratio analyses, IRM 4.10.5.3.1(3))
  employment_tax        employment tax returns for the year, and W-2 wages against the return (IRM 4.10.5.5, 4.10.5.5.1)
  information_returns   expenses that usually need Forms 1099 against the Forms 1099 the taxpayer filed, by form and
                        box and by payee, from the payer master file (IRM 4.10.5.6.1)
  health_coverage       whether the employer could be an applicable large employer (IRM 4.10.5.13)
  related_returns       related and owner returns filed; related-party transactions to check (IRM 4.10.5.4.1)
  sphere_of_influence   every category of return in the taxpayer's sphere of influence (IRM 4.10.5.2.1)

Input: packet.json with filing_history {source, as_of, returns[{form, tax_period, status FILED|NOT_FILED|NOT_YET_DUE,
filed, due, ased, lines[], tin_token?}], filing_requirements[{form, frequency}], payer_filings[{form, tax_period,
count, amount}], employee_count}. In production this comes from IDRS/CFOL (BMFOL/IMFOL, INOLE, PMFOL, BMFOLU,
RTVUE/BRTVU/TRDBV, MeF); here it is synthetic.

Usage:  python filing_checks.py <case_dir> [--as-of YYYY-MM-DD]      Stdlib only.
"""
import datetime as dt, json, sys
from pathlib import Path

SIG_PCT, SIG_DOLLARS = 0.25, 5000     # a "significant" change between years (SME to confirm; the IRM sets no figure)
MAIN = {"1040": "SCH_C", "1120": "1120"}
GROSS = {"SCH_C": "1", "1120": "1a"}
TOTALS = {"SCH_C": {"1", "28", "31"}, "1120": {"1a", "3", "27", "28", "30", "31"}}
WAGES = {"SCH_C": ["26"], "1120": ["12", "13"]}
# Expenses that usually need a Form 1099, and the form and box the payments are reported in (payee rules decide:
# corporate payees are generally exempt). Payer filings come from the payer master file (PMFOL).
INFO_LINES = {"SCH_C": {"11": ("contract labor", "1099-NEC", "1"), "17": ("legal and professional services", "1099-NEC", "1"),
                        "20a": ("rent of vehicles and equipment", "1099-MISC", "1"), "20b": ("rent of other business property", "1099-MISC", "1")},
              "1120": {"16": ("rents", "1099-MISC", "1")}}
BOX_NAME = {("1099-NEC", "1"): "nonemployee compensation", ("1099-MISC", "1"): "rents"}
# where payments reported on a form with no matching line are usually deducted
NO_LINE_HINT = {"SCH_C": "for example cost of goods sold (Part III) or other expenses (line 27a)",
                "1120": "Form 1120 has no separate line for them: usually cost of goods sold (line 2) or other deductions (line 26)"}
FORM_NAME = {"SCH_C": "Schedule C", "1120": "Form 1120", "1040": "Form 1040"}
RANK = ["NOT_FILED", "OPEN", "NEEDS_EXAMINER", "DONE", "NOT_APPLICABLE"]
C = {"years": "IRM 4.10.2.3.3(2); IRM 4.10.5.3(1)", "comp": "IRM 4.10.2.3.3(3), (4); IRM 4.10.5.3.1",
     "ratios": "IRM 4.10.2.3.2 (business ratios: horizontal and vertical analyses); IRM 4.10.5.3.1(3)",
     "emp": "IRM 4.10.5.5; IRM 4.10.5.5.1", "info": "IRM 4.10.5.6.1", "aca": "IRM 4.10.5.13", "rel": "IRM 4.10.5.4; IRM 4.10.5.4.1",
     "sphere": "IRM 4.10.5.2.1", "unfiled": "IRM 4.10.5.2.6", "doc": "IRM 4.10.5.2.4", "exam": "IRM 4.10.5.3.2", "183": "IRM 4.10.5.3(1) (IRC 183)"}


def worst(statuses):
    s = [x for x in statuses if x != "NOT_APPLICABLE"]
    return min(s, key=RANK.index) if s else "NOT_APPLICABLE"


def shift(period, years):
    return f"{int(period[:4]) + years}{period[4:]}"


def amounts(lines, form):
    out = {}
    for l in lines or []:
        if l["form"] == form:
            out[l["line"]] = out.get(l["line"], 0) + l["amount"]
    return out


def descs(*line_lists):
    d = {}
    for ls in line_lists:
        for l in ls or []:
            d.setdefault((l["form"], l["line"]), l["desc"])
    return d


def run(case_dir, as_of=None):
    p = json.loads((Path(case_dir) / "packet.json").read_text())
    ret, org = p["return"], p["case"]["org"]
    form, cur = ret["form"], ret["tax_period"]
    today = as_of or dt.date.today().isoformat()
    base = {"skill": "required-filing-checks", "case_id": p["case_id"], "org": org, "form": form, "tax_period": cur, "idr_hints": []}
    fh = p.get("filing_history")
    if not fh:
        return {**base, "status": "NEEDS_INPUT", "summary": "No filing history in the packet",
                "findings": [{"code": "NO_FILING_HISTORY", "severity": "INFO", "title": "No filing history in the packet",
                              "detail": "Research prior, subsequent, related, employment and information return filings on IDRS/CFOL and add filing_history.",
                              "amount": None, "citation": C["sphere"]}],
                "workpaper": {}, "items_to_confirm": [], "citations": [C["sphere"]]}

    findings, confirm, hints = [], [], []
    hist = fh.get("returns", [])
    own = {h["tax_period"]: h for h in hist if h["form"] == form and not h.get("tin_token")}
    main = MAIN.get(form, form)
    cur_amt = amounts(ret["lines"], main)

    # ---- years (IRM 4.10.5.3(1)) -------------------------------------------------------------------------------
    years = []
    imm_prior, imm_sub = shift(cur, -1), shift(cur, 1)
    for per in sorted(set(own) | {imm_prior, imm_sub}):
        if per == cur:
            continue
        h = own.get(per)
        rel = "PRIOR" if per < cur else "SUBSEQUENT"
        if not h:
            years.append({"tax_period": per, "relation": rel, "required": True, "status": "OPEN",
                          "reason": "Immediate " + rel.lower() + " year", "evidence": "Not in the filing history; research IDRS/CFOL."})
            continue
        st, due, ased = h["status"], h.get("due"), h.get("ased")
        if rel == "PRIOR":
            open_ = st == "NOT_FILED" or (ased and ased > today)
            required = open_ or per == imm_prior
            reason = ("Unfiled prior year (statute open)" if st == "NOT_FILED" else f"Statute open (ASED {ased})" if open_
                      else f"Immediate prior year, statute closed (ASED {ased}): reviewed in the comparative analysis")
        else:
            required = st == "FILED" or (due and due <= today)
            reason = "Filed" if st == "FILED" else (f"Due {due}" if required else f"Not yet due ({due}); check again before closing")
        y = {"tax_period": per, "relation": rel, "required": bool(required), "reason": reason, "filed": h.get("filed"), "due": due, "ased": ased,
             "has_lines": bool(h.get("lines"))}
        if st == "FILED":
            y.update(status="DONE", evidence=f"Filed {h.get('filed')}")
        elif st == "NOT_FILED" and required:
            y.update(status="NOT_FILED", evidence=f"Not filed; due {due}")
            findings.append({"code": "RETURN_NOT_FILED", "severity": "MEDIUM", "title": f"{FORM_NAME.get(form, form)} for {per} not filed",
                             "detail": f"Due {due}; no return on the filing history ({fh.get('source')}). Secure the return or a reason it is not required.",
                             "amount": None, "citation": C["unfiled"]})
            hints.append({"code": "RETURN_NOT_FILED", "item": "DELINQUENT_RETURNS", "detail": [f"{FORM_NAME.get(form, form)} for {per}"]})
        else:
            y.update(status="NOT_APPLICABLE" if not required else "OPEN", evidence=f"{st.replace('_', ' ').lower()}; due {due}")
        years.append(y)
    req = [y for y in years if y["required"]]
    years_status = worst([y["status"] for y in req]) if req else "DONE"
    years_sec = {"status": "OPEN" if years_status == "OPEN" else ("DONE" if years_status in ("DONE", "NOT_FILED") else years_status),
                 "summary": f"{len(req)} prior or subsequent year(s) required: " + ", ".join(f"{y['tax_period']} {y['status']}" for y in req),
                 "years": years, "citation": C["years"]}
    confirm.append("Subsequent returns that come due before the examination closes must also be checked (IRM 4.10.5.3(1)).")

    # ---- comparative analysis and ratios (IRM 4.10.5.3.1; IRM 4.10.2.3.2) ---------------------------------------
    cols = [(cur, cur_amt, ret["lines"])] + [(y["tax_period"], amounts(own[y["tax_period"]]["lines"], main), own[y["tax_period"]]["lines"])
                                             for y in req if y.get("has_lines")]
    cols.sort(key=lambda c: c[0])
    no_lines = [y["tax_period"] for y in req if y["status"] == "DONE" and not y.get("has_lines")]
    d = descs(*[c[2] for c in cols])
    changes, one_year = [], []
    for per, am, _ in cols:
        if per == cur:
            continue
        for ln in sorted(set(am) | set(cur_amt), key=lambda x: (len(x), x)):
            a, b = am.get(ln), cur_amt.get(ln)
            if a is None or b is None:
                one_year.append({"line": ln, "desc": d.get((main, ln), ln), "only_in": cur if a is None else per, "other": per})
                continue
            diff = b - a
            if abs(diff) >= SIG_DOLLARS and (a == 0 or abs(diff) / abs(a) >= SIG_PCT):
                changes.append({"line": ln, "desc": d.get((main, ln), ln), "compared_with": per, "other_year": a, "current_year": b,
                                "change": diff, "pct": round(100 * diff / a, 1) if a else None})
    ci_lines = {(c["form"], c["line"]) for c in p["case"].get("classification_issues", [])}
    if changes:
        lines_ = sorted({(c["line"], c["desc"]) for c in changes}, key=lambda x: (len(x[0]), x[0]))
        findings.append({"code": "SIGNIFICANT_CHANGES_BETWEEN_YEARS", "severity": "MEDIUM", "title": "Line items changed significantly between years",
                         "detail": "; ".join(f"{FORM_NAME.get(main, main)} line {ln} {ds}" + (" (classification issue)" if (main, ln) in ci_lines else "") + ": "
                                             + ", ".join(f"{c['compared_with']} {c['other_year']:,}" for c in changes if c["line"] == ln)
                                             + f" vs {cur} {cur_amt[ln]:,}" for ln, ds in lines_) + ".",
                         "amount": len(lines_), "citation": C["comp"]})
    if one_year:
        findings.append({"code": "LINES_IN_ONE_YEAR_ONLY", "severity": "INFO", "title": "Lines or schedules reported in one year only",
                         "detail": "; ".join(f"line {o['line']} {o['desc']} only in {o['only_in']}" for o in one_year) + ".",
                         "amount": len(one_year), "citation": C["comp"]})
    net_line = {"SCH_C": "31", "1120": "28"}.get(main)
    losses = [per for per, am, _ in cols if am.get(net_line, 0) < 0]
    if form == "1040" and len(losses) >= 2:
        confirm.append(f"Losses in {', '.join(losses)}: consider IRC 183 and the presumption period (IRM 4.10.5.3(1)).")
    comp_status = "NEEDS_EXAMINER" if no_lines or len(cols) < 2 else "DONE"
    comp_sec = {"status": comp_status, "citation": C["comp"],
                "summary": (f"Compared {cur} with {', '.join(c[0] for c in cols if c[0] != cur)}: {len({c['line'] for c in changes})} line(s) changed significantly"
                            if len(cols) > 1 else "No other year's return lines on hand") + (f"; no return lines for {', '.join(no_lines)}" if no_lines else ""),
                "years_compared": [c[0] for c in cols], "significant_changes": changes, "lines_in_one_year_only": one_year,
                "rule": f"Significant: a change of at least ${SIG_DOLLARS:,} and {SIG_PCT:.0%} (SME to confirm)."}
    if no_lines:
        confirm.append(f"Get return lines for {', '.join(no_lines)} (transcript or MeF); a CDE print alone may not be enough (IRM 4.10.5.3.1(2)).")
    for y in req:
        if y["status"] == "DONE" and y["tax_period"] in {c["compared_with"] for c in changes} and (y.get("ased") or "") > today:
            confirm.append(f"Decide whether to examine {y['tax_period']} with {cur} (IRM 4.10.5.3.2: check AMDISA, AIMS control on Form 5345-D, Letter 5968); "
                           f"if not, explain why in the narrative (IRM 4.10.5.2.4(2)).")

    g = GROSS.get(main)
    ratio_rows = []
    for ln in sorted({ln for _, am, _ in cols for ln in am} - TOTALS.get(main, set()), key=lambda x: (len(x), x)):
        row = {"line": ln, "desc": d.get((main, ln), ln)}
        for per, am, _ in cols:
            gr = am.get(g)
            row[per] = {"amount": am.get(ln), "pct_of_gross": round(100 * am[ln] / gr, 1) if am.get(ln) is not None and gr else None}
        ratio_rows.append(row)
    gross_by_year = {per: am.get(g) for per, am, _ in cols}
    ratios_sec = {"status": "DONE" if cur_amt.get(g) else "OPEN", "citation": C["ratios"],
                  "summary": f"Vertical analysis (share of gross receipts) for {len(ratio_rows)} line(s) across {', '.join(c[0] for c in cols)}; "
                             "horizontal analysis in the comparative analysis",
                  "gross_receipts": gross_by_year, "rows": ratio_rows}

    # ---- employment tax (IRM 4.10.5.5) -----------------------------------------------------------------------
    wages = sum(cur_amt.get(ln, 0) for ln in WAGES.get(main, []))
    reqs = {r["form"] for r in fh.get("filing_requirements", [])}
    y = cur[:4]
    emp_items, emp_status = [], "DONE"
    if wages or reqs & {"941", "943", "944", "940"}:
        for q in ("03", "06", "09", "12"):
            h = next((x for x in hist if x["form"] == "941" and x["tax_period"] == y + q), None)
            st = h["status"] if h else "NOT_RESEARCHED"
            emp_items.append({"form": "941", "tax_period": y + q, "status": st})
            if st == "NOT_FILED":
                findings.append({"code": "EMPLOYMENT_RETURN_NOT_FILED", "severity": "MEDIUM", "title": f"Form 941 for {y + q} not filed",
                                 "detail": f"Wages are on the return ({wages:,}) and Form 941 is a filing requirement, but no return is on file for {y + q}.",
                                 "amount": None, "citation": C["emp"]})
                hints.append({"code": "EMPLOYMENT_RETURN_NOT_FILED", "item": "EMPLOYMENT_TAX_FILINGS", "detail": [f"Form 941 for {y + q}"]})
        if "940" in reqs:
            h = next((x for x in hist if x["form"] == "940" and x["tax_period"] == cur), None)
            emp_items.append({"form": "940", "tax_period": cur, "status": h["status"] if h else "NOT_RESEARCHED"})
        w2 = next((x for x in fh.get("payer_filings", []) if x["form"] == "W-2" and x["tax_period"] == cur), None)
        if w2 is not None and abs(w2["amount"] - wages) >= SIG_DOLLARS:
            findings.append({"code": "W2_WAGES_DIFFER", "severity": "MEDIUM", "title": "W-2 wages do not match wages on the return",
                             "detail": f"Forms W-2 total {w2['amount']:,}; return lines {', '.join(WAGES[main])} total {wages:,}.",
                             "amount": w2["amount"] - wages, "citation": C["emp"]})
        if any(i["status"] == "NOT_RESEARCHED" for i in emp_items):
            emp_status = "OPEN"
        emp_sum = (f"Wages on the return {wages:,}" + (f"; Forms W-2 {w2['amount']:,} ({w2['count']} forms)" if w2 else "")
                   + "; " + ", ".join(f"{i['form']} {i['tax_period']} {i['status']}" for i in emp_items))
    else:
        emp_sum = "No wages on the return and no employment tax filing requirement on the filing history"
    emp_sec = {"status": emp_status, "summary": emp_sum, "returns": emp_items, "citation": C["emp"]}

    # ---- information returns (IRM 4.10.5.6.1): the return's expenses against the payer master file -----------
    pf = [x for x in fh.get("payer_filings", []) if x["tax_period"] == cur and x["form"].startswith("1099")]
    fname = FORM_NAME.get(main, main)
    groups = {}
    for ln, (desc, f, box) in INFO_LINES.get(main, {}).items():
        if cur_amt.get(ln):
            g_ = groups.setdefault((f, box), {"form": f, "box": box, "lines": [], "deducted": 0, "filed": 0, "count": 0, "payees": []})
            g_["lines"].append(f"{desc} of {cur_amt[ln]:,} on {fname} line {ln}")
            g_["deducted"] += cur_amt[ln]
    for x in pf:
        g_ = groups.setdefault((x["form"], x.get("box", "1")), {"form": x["form"], "box": x.get("box", "1"), "lines": [], "deducted": 0,
                                                                "filed": 0, "count": 0, "payees": []})
        g_["filed"] += x["amount"]
        g_["count"] += x.get("count", 0)
        g_["payees"] += x.get("payees", [])
    related_tins = {o["tin_token"]: o["name"] for o in p.get("owners", []) if o.get("tin_token")}
    related_tins.update({r["tin_token"]: r["name"] for r in p.get("related_returns", []) if r.get("tin_token")})
    comparison, miss_det = [], []
    for (f, box), g_ in sorted(groups.items()):
        label = f"{f} box {box} ({BOX_NAME.get((f, box), 'payments')})"
        short = g_["deducted"] - g_["filed"]
        if g_["deducted"] and not g_["filed"]:
            result = "NONE_FILED"
        elif g_["deducted"] and short >= SIG_DOLLARS:
            result = "FEWER_FILED_THAN_DEDUCTED"
        elif not g_["deducted"]:
            result = "FILED_NO_MATCHING_LINE"
        elif -short >= SIG_DOLLARS:
            result = "MORE_FILED_THAN_DEDUCTED"
        else:
            result = "CONSISTENT"
        row = {**g_, "label": label, "not_covered": max(short, 0), "result": result}
        comparison.append(row)
        if result in ("NONE_FILED", "FEWER_FILED_THAN_DEDUCTED"):
            miss_det.append((g_["lines"], f"{', '.join(g_['lines'])}; {label} filed {g_['filed']:,}" + (f" ({g_['count']} forms)" if g_["count"] else "")))
        elif result in ("FILED_NO_MATCHING_LINE", "MORE_FILED_THAN_DEDUCTED"):
            findings.append({"code": "INFORMATION_RETURNS_EXCEED_EXPENSE_LINE", "severity": "INFO",
                             "title": f"{label} filed for {g_['filed']:,}" + (" with no matching expense line" if not g_["deducted"]
                                                                               else f", more than the {g_['deducted']:,} deducted"),
                             "detail": f"{g_['count']} forms to {len(g_['payees']) or g_['count']} payee(s). Find where the payments were deducted "
                                       f"({NO_LINE_HINT.get(main, 'another line')}).", "amount": g_["filed"] - g_["deducted"], "citation": C["info"]})
        for py in g_["payees"]:
            if py.get("tin_token") in related_tins:
                findings.append({"code": "INFORMATION_RETURN_TO_RELATED_PARTY", "severity": "MEDIUM",
                                 "title": f"{f} to a related party: {related_tins[py['tin_token']]}",
                                 "detail": f"{label} of {py['amount']:,} to {py['name']}"
                                           + (", who is also paid officer compensation. A corporate officer is generally an employee "
                                              "(IRC 3121(d)(1)), so this may be wages" if main == "1120" and cur_amt.get("12") else "")
                                           + ". Check how the payee reports it (IRM 4.10.5.4.1).",
                                 "amount": py["amount"], "citation": f"{C['info']}; {C['rel']}"})
    if miss_det:
        findings.append({"code": "INFORMATION_RETURNS_MAY_BE_REQUIRED", "severity": "MEDIUM",
                         "title": "Payments that usually need Forms 1099 are not covered by the Forms 1099 filed",
                         "detail": "; ".join(m for _, m in miss_det) + ". Payer master file for the year. Payee rules decide (corporate payees are generally "
                                   "exempt); confirm at the interview.",
                         "amount": sum(r["not_covered"] for r in comparison if r["result"] in ("NONE_FILED", "FEWER_FILED_THAN_DEDUCTED")),
                         "citation": C["info"]})
        hints.append({"code": "INFORMATION_RETURNS_MAY_BE_REQUIRED", "item": "INFORMATION_RETURN_FILINGS",
                      "detail": [ln_ for lines_, _ in miss_det for ln_ in lines_]})
    info_sec = {"status": "NEEDS_EXAMINER", "citation": C["info"],
                "summary": ("; ".join(f"{r['label']}: deducted {r['deducted']:,}, filed {r['filed']:,} ({r['result'].replace('_', ' ').lower()})"
                                      for r in comparison) or "No expenses that usually need Forms 1099, and no Forms 1099 filed")
                           + "; ask the taxpayer about reporting procedures and verify (IRM 4.10.5.6.1(2))",
                "comparison": comparison, "source": "payer master file (PMFOL)"}
    expected = [r for r in comparison if r["deducted"]]

    # ---- health coverage information returns (IRM 4.10.5.13) -----------------------------------------------------
    n = fh.get("employee_count")
    if form == "1040" and not wages:
        aca = {"status": "NOT_APPLICABLE", "summary": "No employees"}
    elif n is None:
        aca = {"status": "OPEN", "summary": "Employee count not on the filing history"}
    elif n < 50:
        aca = {"status": "DONE", "summary": f"{n} Forms W-2: fewer than 50 employees even if every one were full time, so not an applicable "
                                            "large employer on its own; confirm it is not part of a larger aggregated group"}
    else:
        aca = {"status": "NEEDS_EXAMINER", "summary": f"{n} Forms W-2: may be an applicable large employer; verify Forms 1094-C and 1095-C are filed"}
    aca["citation"] = C["aca"]

    # ---- related returns (IRM 4.10.5.4.1) ------------------------------------------------------------------------
    rel_items = []
    for r in p.get("related_returns", []):
        h = next((x for x in hist if x.get("tin_token") == r["tin_token"] and x["tax_period"] == cur), None)
        rel_items.append({"name": r["name"], "form": r["form"], "relationship": r["relationship"], "tax_period": cur,
                          "status": h["status"] if h else "NOT_RESEARCHED"})
        if h and h["status"] == "NOT_FILED":
            findings.append({"code": "RELATED_RETURN_NOT_FILED", "severity": "MEDIUM", "title": f"Related return not filed: {r['name']}",
                             "detail": f"Form {r['form']} for {cur} ({r['relationship']}).", "amount": None, "citation": C["rel"]})
    rel_checks = ["ask about partnerships, LLCs, trusts and corporations the taxpayer has an interest in (IRM 4.10.5.4.1(1))."]
    loans = sum(l["amount"] for l in ret["lines"] if l["form"] == "SCH_L" and l["line"] == "7" and l.get("sub_id") == "EOY")
    if loans:
        owner = next((o["name"] for o in p.get("owners", []) if (o.get("pct") or 0) > 20), "the shareholder")
        rel_checks.append(f"Loans to shareholders of {loans:,} (Schedule L line 7): check that {owner}'s return reports the "
                          "transactions consistently (interest, or a constructive dividend) - whipsaw (IRM 4.10.5.4.1(1)).")
    rel_status = "OPEN" if any(i["status"] == "NOT_RESEARCHED" for i in rel_items) else "NEEDS_EXAMINER"
    rel_sec = {"status": rel_status, "citation": C["rel"], "returns": rel_items, "checks": rel_checks,
               "summary": ("; ".join(f"{i['name']} Form {i['form']} {i['status']}" for i in rel_items) or "No related returns identified")
                          + "; " + " ".join(rel_checks)}

    # ---- sphere of influence (IRM 4.10.5.2.1) ------------------------------------------------------------------
    sphere = [{"category": "Prior and subsequent income tax returns", "status": years_sec["status"]},
              {"category": "Related income tax returns", "status": "DONE" if all(i["status"] == "FILED" for i in rel_items) and rel_items
                  else ("NOT_APPLICABLE" if not rel_items else "OPEN")},
              {"category": "Employment tax returns", "status": emp_sec["status"]},
              {"category": "Information returns", "status": "DONE" if not miss_det else "NEEDS_EXAMINER"},
              {"category": "Gift, excise and pension returns", "status": "NEEDS_EXAMINER",
               "note": "Not in the filing history; research INOLE and the master file."}]
    sphere_sec = {"status": worst([s["status"] for s in sphere]), "categories": sphere, "citation": C["sphere"],
                  "summary": "; ".join(f"{s['category']} {s['status']}" for s in sphere)}

    sections = {"years": years_sec, "comparative_analysis": comp_sec, "ratios": ratios_sec, "employment_tax": emp_sec,
                "information_returns": info_sec, "health_coverage": aca, "related_returns": rel_sec, "sphere_of_influence": sphere_sec}
    n_open = sum(1 for s in sections.values() if s["status"] == "OPEN")
    title = (f"Required filing checks: {sum(1 for f in findings if f['severity'] == 'MEDIUM')} exception(s); "
             f"{n_open} section(s) open")
    findings.insert(0, {"code": "FILING_CHECKS_SUMMARY", "severity": "INFO", "title": title,
                        "detail": f"Filing history from {fh.get('source')}, as of {fh.get('as_of')}; run date {today}.",
                        "amount": None, "citation": "IRM 4.10.2.3.3; IRM 4.10.5"})
    if org == "LBI":
        confirm.insert(0, "These are the SB/SE required filing checks (IRM 4.10.5). LB&I uses the required compliance checks in IRM Exhibit 4.46.3-5, "
                          "which are not loaded yet.")
    confirm.append("Document the checks, sources and conclusions (IRM 4.10.5.2.4(1)); SB/SE field examiners use Lead Sheet 200.")
    return {**base, "status": "COMPLETE", "summary": title, "findings": findings,
            "workpaper": {"filing_history_source": fh.get("source"), "filing_history_as_of": fh.get("as_of"), "run_date": today, **sections},
            "items_to_confirm": confirm, "idr_hints": hints,
            "citations": ["IRM 4.10.2.3.3", "IRM 4.10.5"]}


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(run(a[0], a[a.index("--as-of") + 1] if "--as-of" in a else None), indent=2))
