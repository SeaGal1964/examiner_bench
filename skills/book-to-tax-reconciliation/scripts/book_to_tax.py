"""Book-to-tax reconciliation from an uploaded trial balance or general ledger.

Form 1120 with Schedule M-1: ties trial-balance net income to M-1 line 1, checks the M-1 arithmetic and its tie to
page 1 line 28, compares trial-balance accounts with the return lines they map to, scans account names for
expenses that are often nondeductible and checks they were added back, and rolls retained earnings (M-2 / L).
Form 1120 with Schedule M-3: ties trial-balance net income to Part I line 11, checks each Part II/III row
(book + temporary + permanent = tax), runs line tests (e.g. meals at 50%), compares mapped accounts with the book
column, and ranks the largest differences.
Form 1040: compares a Schedule C general ledger (tax_line SCH_C:<line>) with the return.

Trial balance CSV columns: account, description, type (ASSET|LIAB|EQUITY|REV|EXP), tax_line, balance
(debit positive). tax_line examples: 1120:26, M1:2, M3:III-31, L:7, M2:5a, SCH_C:22. Blank = not mapped.

Usage:  python book_to_tax.py <case_dir> [--out <file.json>]
"""
import csv, json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "reference"
M3_NOTES = json.loads((REF / "m3_line_notes.json").read_text())
NONDED = json.loads((REF / "nondeductible_keywords.json").read_text())["rules"]
CITE_M = "IRM 4.10.3 (examination techniques: Schedules M-1, M-2 and M-3 analysis)"
CITE_BS = "IRM 4.10.2.3.2 (balance sheet analysis)"


def amt(lines, form, ln, sub=None):
    return sum(l["amount"] for l in lines if l["form"] == form and l["line"] == ln and (sub is None or l.get("sub_id") == sub))


def read_tb(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["balance"] = float(r["balance"])
        r["tax_line"] = (r.get("tax_line") or "").strip()
    return rows


def tb_net_income(tb):
    return round(-sum(r["balance"] for r in tb if r["type"] in ("REV", "EXP")))


def F(code, sev, title, detail, amount=None, citation=CITE_M, **kw):
    return {"code": code, "severity": sev, "title": title, "detail": detail, "amount": amount, "citation": citation, **kw}


def by_line(tb, prefix):
    out = {}
    for r in tb:
        if r["tax_line"].startswith(prefix + ":"):
            k = r["tax_line"].split(":", 1)[1]
            out.setdefault(k, {"tb": 0.0, "accounts": []})
            out[k]["tb"] += r["balance"]
            out[k]["accounts"].append(f"{r['account']} {r['description']}")
    return out


def nondeductible_scan(tb, deductible_prefixes):
    hits = []
    for r in tb:
        if r["type"] != "EXP" or not any(r["tax_line"].startswith(p) for p in deductible_prefixes):
            continue
        for rule in NONDED:
            if re.search(rule["pattern"], r["description"], re.I):
                hits.append({"account": r["account"], "description": r["description"], "tax_line": r["tax_line"], "balance": round(r["balance"]),
                             "expected_addback": round(r["balance"] * rule["share_nondeductible"]), "label": rule["label"],
                             "authority": rule["authority"], "idr_item": rule["idr_item"]})
                break
    return hits


def m1_path(p, tb, lines):
    findings, confirm, hints = [], [], []
    ni_tb = tb_net_income(tb)
    m1 = {k: amt(lines, "SCH_M-1", k) for k in ("1", "2", "3", "4", "5", "7", "8", "10")}
    wp = {"schedule": "M-1", "tb_net_income": ni_tb, "m1": m1}
    if ni_tb != m1["1"]:
        findings.append(F("BOOK_INCOME_NOT_TIED", "HIGH", "Trial-balance net income does not equal Schedule M-1 line 1",
                          f"Trial balance {ni_tb:,}; M-1 line 1 {m1['1']:,}.", ni_tb - m1["1"]))
    else:
        findings.append(F("BOOK_INCOME_TIED", "INFO", "Trial-balance net income ties to Schedule M-1 line 1", f"{ni_tb:,}", 0))
    calc10 = m1["1"] + m1["2"] + m1["3"] + m1["4"] + m1["5"] - m1["7"] - m1["8"]
    if calc10 != m1["10"] or m1["10"] != amt(lines, "1120", "28"):
        findings.append(F("M1_DOES_NOT_FOOT", "HIGH", "Schedule M-1 does not foot or does not tie to line 28",
                          f"Computed line 10 {calc10:,}; reported line 10 {m1['10']:,}; Form 1120 line 28 {amt(lines, '1120', '28'):,}.", calc10 - m1["10"]))
    fit = round(sum(r["balance"] for r in tb if r["tax_line"] == "M1:2"))
    if fit and fit != m1["2"]:
        findings.append(F("M1_TAX_NOT_TIED", "MEDIUM", "Federal income tax per books differs from M-1 line 2", f"TB {fit:,}; M-1 line 2 {m1['2']:,}.", fit - m1["2"]))
    # account mapping vs return lines
    comp = []
    for k, v in sorted(by_line(tb, "1120").items(), key=lambda x: float(re.sub(r"[a-z]", "", x[0]) or 0)):
        tbv = round(abs(v["tb"]))
        ret = amt(lines, "1120", k)
        comp.append({"return_line": f"1120 line {k}", "trial_balance": tbv, "return": ret, "difference": ret - tbv, "accounts": v["accounts"]})
    wp["line_comparison"] = comp
    # nondeductible scan vs M-1 line 5
    hits = nondeductible_scan(tb, ["1120:"])
    expected = sum(h["expected_addback"] for h in hits)
    wp["nondeductible_scan"] = hits
    wp["m1_line5_expected_from_scan"] = expected
    gap = expected - m1["5"]
    if gap > 0:
        # find the hits that explain the gap
        unexplained = [h for h in hits if h["expected_addback"] == gap] or [h for h in hits if h["idr_item"]]
        for h in unexplained:
            findings.append(F("NONDEDUCTIBLE_NOT_ADDED_BACK", "HIGH", f"{h['label']}: {h['balance']:,} deducted with no M-1 add-back",
                              f"Account {h['account']} {h['description']} maps to {h['tax_line']}. Expected add-backs from account names total {expected:,}; "
                              f"M-1 line 5 reports {m1['5']:,}. Authority: {h['authority']} (SME to confirm facts).", h["expected_addback"],
                              related_party=False))
            if h["idr_item"]:
                hints.append({"code": "NONDEDUCTIBLE_NOT_ADDED_BACK", "item": h["idr_item"], "detail": [f"{h['description']} {h['balance']:,}"],
                              "issue": f"Deductibility of {h['label'].lower()} ({h['authority']})"})
    elif hits:
        findings.append(F("ADDBACKS_COVERED", "INFO", "Add-backs on M-1 line 5 cover the nondeductible accounts found", f"Expected {expected:,}; reported {m1['5']:,}.", 0))
    # depreciation difference
    d20 = next((c for c in comp if c["return_line"] == "1120 line 20"), None)
    if d20 and d20["difference"] and d20["difference"] != m1["8"] and d20["difference"] != -m1["5"]:
        findings.append(F("DEPRECIATION_DIFF_UNEXPLAINED", "MEDIUM", "Book-tax depreciation difference not explained on M-1",
                          f"Return {d20['return']:,}; books {d20['trial_balance']:,}; M-1 line 8 {m1['8']:,}.", d20["difference"]))
    # retained earnings roll (M-2 / L)
    re_beg = -round(sum(r["balance"] for r in tb if r["tax_line"] == "L:25"))
    dist = round(sum(r["balance"] for r in tb if r["tax_line"].startswith("M2:5")))
    re_end_calc = re_beg + ni_tb - dist
    re_end_l = amt(lines, "SCH_L", "25", "EOY")
    wp["retained_earnings"] = {"beginning_per_tb": re_beg, "net_income": ni_tb, "distributions": dist, "computed_end": re_end_calc, "schedule_l_end": re_end_l}
    if re_end_l and re_end_calc != re_end_l:
        findings.append(F("RE_DOES_NOT_ROLL", "MEDIUM", "Retained earnings per books do not agree with Schedule L", f"Computed {re_end_calc:,}; Schedule L {re_end_l:,}.",
                          re_end_l - re_end_calc, citation=CITE_BS))
    # balance sheet accounts vs Schedule L (end of year)
    bs = []
    for k, v in by_line(tb, "L").items():
        if k == "25":
            continue
        tbv = round(abs(v["tb"]))
        sl = amt(lines, "SCH_L", k, "EOY")
        bs.append({"schedule_l_line": k, "trial_balance": tbv, "schedule_l_end": sl, "difference": sl - tbv})
        if sl != tbv:
            findings.append(F("SCH_L_NOT_TIED", "MEDIUM", f"Schedule L line {k} does not agree with the trial balance", f"TB {tbv:,}; Schedule L {sl:,}.",
                              sl - tbv, citation=CITE_BS))
    wp["balance_sheet_comparison"] = bs
    # related parties in the ledger
    owners = {o["name"].split()[-1].lower(): o for o in p.get("owners", []) if o.get("name")}
    for r in tb:
        for last, o in owners.items():
            if last in r["description"].lower() and r["type"] in ("ASSET", "LIAB"):
                findings.append(F("RELATED_PARTY_BALANCE", "MEDIUM", f"Ledger balance with owner {o['name']}: {r['description']} {round(abs(r['balance'])):,}",
                                  "Related-party balance; review terms, repayments and interest (bona fide debt vs. distribution).", round(abs(r["balance"])),
                                  citation=CITE_BS, related_party=True))
                hints.append({"code": "RELATED_PARTY_BALANCE", "item": "SHAREHOLDER_LOAN_DOCUMENTS",
                              "detail": [f"{r['description']} {round(abs(r['balance'])):,}"], "issue": "Shareholder loans: bona fide debt or distributions"})
    return wp, findings, confirm, hints


def m3_path(p, tb, lines):
    findings, confirm, hints = [], [], []
    ni_tb = tb_net_income(tb)
    i11 = amt(lines, "SCH_M-3", "I-11")
    rows = [l for l in lines if l["form"] == "SCH_M-3" and l.get("m3") and l["line"] != "II-30"]
    tot = next((l for l in lines if l["form"] == "SCH_M-3" and l["line"] == "II-30"), None)
    wp = {"schedule": "M-3", "tb_net_income": ni_tb, "part_i_line_11": i11}
    if ni_tb != i11:
        unmapped = [r for r in tb if r["type"] in ("REV", "EXP") and not r["tax_line"]]
        expl = sum(-r["balance"] for r in unmapped)
        findings.append(F("BOOK_INCOME_NOT_TIED", "HIGH", "Trial-balance net income does not equal Schedule M-3 Part I line 11",
                          f"Trial balance {ni_tb:,}; Part I line 11 {i11:,}; difference {i11 - ni_tb:,}. Income-statement accounts not mapped to any "
                          f"M-3 line: " + ("; ".join(f"{r['account']} {r['description']} {round(r['balance']):,}" for r in unmapped) or "none")
                          + (f" (together {round(expl):,})." if unmapped else "."), i11 - ni_tb))
        hints.append({"code": "BOOK_INCOME_NOT_TIED", "item": "BOOK_INCOME_RECONCILIATION",
                      "detail": [f"{r['description']} {round(r['balance']):,}" for r in unmapped],
                      "issue": "Reconciliation of financial statement net income to Schedule M-3 Part I"})
    else:
        findings.append(F("BOOK_INCOME_TIED", "INFO", "Trial-balance net income ties to Schedule M-3 Part I line 11", f"{ni_tb:,}", 0))
    table, sums = [], {"book": 0, "temporary": 0, "permanent": 0, "tax": 0}
    for l in rows:
        m = l["m3"]
        for k in sums:
            sums[k] += m[k]
        note = M3_NOTES.get(l["line"], {})
        row = {"line": l["line"], "desc": l["desc"], **m, "difference": m["temporary"] + m["permanent"], "authority": note.get("authority"), "tests": []}
        if m["book"] + m["temporary"] + m["permanent"] != m["tax"]:
            findings.append(F("M3_ROW_DOES_NOT_FOOT", "HIGH", f"M-3 {l['line']} does not foot", f"{m}", m["tax"] - (m["book"] + m["temporary"] + m["permanent"])))
        chk = note.get("check")
        if chk == "perm_equals_minus_book" and m["permanent"] != -m["book"]:
            row["tests"].append("FAIL: expected the whole book amount as a permanent difference")
            findings.append(F("M3_LINE_TEST_FAILED", "MEDIUM", f"M-3 {l['line']} {note['name']}: book amount not fully added back",
                              f"Book {m['book']:,}; permanent {m['permanent']:,}. Authority: {note.get('authority')}.", -m["book"] - m["permanent"]))
        elif chk == "perm_equals_half_book" and m["permanent"] != round(-m["book"] / 2):
            row["tests"].append("FAIL: expected 50% of the book amount as a permanent difference")
            findings.append(F("M3_LINE_TEST_FAILED", "MEDIUM", f"M-3 {l['line']} {note['name']}: add-back is not 50%",
                              f"Book {m['book']:,}; permanent {m['permanent']:,}. Authority: {note.get('authority')}.", round(-m["book"] / 2) - m["permanent"]))
        elif chk:
            row["tests"].append("PASS")
        table.append(row)
    wp["m3_rows"] = table
    if tot:
        wp["part_ii_line_30"] = tot["m3"]
        if any(tot["m3"][k] != sums[k] for k in sums):
            findings.append(F("M3_TOTALS_DO_NOT_FOOT", "HIGH", "M-3 Part II line 30 does not equal the sum of the rows", f"Rows {sums}; line 30 {tot['m3']}.", None))
    if sums["book"] != i11:
        findings.append(F("M3_BOOK_COLUMN_NOT_TIED", "HIGH", "M-3 book column does not total Part I line 11", f"Book column {sums['book']:,}; line 11 {i11:,}.", i11 - sums["book"]))
    if sums["tax"] != amt(lines, "1120", "28"):
        findings.append(F("M3_TAX_NOT_TIED", "HIGH", "M-3 tax column does not equal Form 1120 line 28", f"{sums['tax']:,} vs {amt(lines, '1120', '28'):,}.",
                          amt(lines, "1120", "28") - sums["tax"]))
    # mapped accounts vs book column
    comp = []
    for k, v in by_line(tb, "M3").items():
        row = next((r for r in table if r["line"] == k), None)
        tbv = round(-v["tb"])
        book = row["book"] if row else 0
        comp.append({"m3_line": k, "trial_balance": tbv, "m3_book": book, "difference": book - tbv, "accounts": v["accounts"]})
        if row and book != tbv:
            findings.append(F("M3_LINE_NOT_TIED", "MEDIUM", f"M-3 {k} book amount differs from the mapped accounts", f"TB {tbv:,}; M-3 book {book:,}.", book - tbv))
    wp["account_comparison"] = comp
    # routine add-backs that passed their line test (income taxes, penalties, COLI, meals) are not ranked
    ranked = sorted([r for r in table if r["difference"] and r["tests"] != ["PASS"]], key=lambda r: -abs(r["difference"]))
    wp["largest_differences"] = [{"line": r["line"], "desc": r["desc"], "temporary": r["temporary"], "permanent": r["permanent"],
                                  "authority": r["authority"]} for r in ranked[:6]]
    for r in ranked[:3]:
        findings.append(F("LARGE_BOOK_TAX_DIFFERENCE", "MEDIUM", f"Large book-tax difference: M-3 {r['line']} {r['desc']} ({r['difference']:+,})",
                          f"Temporary {r['temporary']:,}; permanent {r['permanent']:,}. {M3_NOTES.get(r['line'], {}).get('note', '')}", r["difference"]))
        part, num = r["line"].split("-")
        where = f"Schedule M-3 Part {part} line {num}"
        effect = "increases" if r["difference"] > 0 else "reduces"
        hints.append({"code": "LARGE_BOOK_TAX_DIFFERENCE", "item": "M3_LINE_SUPPORT", "detail": [f"{r['desc'].lower()} ({where})"],
                      "issue": f"{r['desc']}: the book-tax difference of {abs(r['difference']):,} on {where} {effect} taxable income"
                               + (f" ({r['authority']})" if r["authority"] else "")})
    confirm.append("Schedule M-3 line references follow the author's reading of the current form; SME to confirm against the form revision.")
    return wp, findings, confirm, hints


def sch_c_path(p, tb, lines):
    findings, confirm, hints = [], [], []
    comp = []
    for k, v in by_line(tb, "SCH_C").items():
        tbv = round(abs(v["tb"]))
        ret = amt(lines, "SCH_C", k)
        comp.append({"return_line": f"Schedule C line {k}", "ledger": tbv, "return": ret, "difference": ret - tbv, "accounts": v["accounts"]})
        if ret != tbv:
            findings.append(F("LEDGER_NOT_TIED", "MEDIUM", f"Schedule C line {k} differs from the ledger", f"Ledger {tbv:,}; return {ret:,}.", ret - tbv))
    hits = nondeductible_scan(tb, ["SCH_C:"])
    for h in hits:
        findings.append(F("NONDEDUCTIBLE_IN_LEDGER", "MEDIUM", f"{h['label']} in the ledger: {h['balance']:,}", f"Maps to {h['tax_line']}; {h['authority']}.", h["expected_addback"]))
    return {"schedule": "SCH_C", "line_comparison": comp, "nondeductible_scan": hits}, findings, confirm, hints


def run(case_dir):
    case_dir = Path(case_dir)
    p = json.loads((case_dir / "packet.json").read_text())
    lines, form = p["return"]["lines"], p["return"]["form"]
    base = {"skill": "book-to-tax-reconciliation", "case_id": p["case_id"], "org": p["case"]["org"], "form": form,
            "tax_period": p["return"]["tax_period"], "citations": [CITE_M, CITE_BS]}
    up = next((u for u in p.get("uploads", []) if u["kind"] in ("TRIAL_BALANCE", "GENERAL_LEDGER")), None)
    if not up:
        item = "GENERAL_LEDGER_SCH_C" if form == "1040" else "TRIAL_BALANCE_AND_MAPPING"
        return {**base, "status": "NEEDS_INPUT", "summary": "No trial balance or general ledger uploaded",
                "findings": [F("NO_BOOKS_UPLOADED", "INFO", "No trial balance or general ledger uploaded",
                               "Upload the books (trial balance or general ledger with a tax_line mapping) to run the reconciliation.")],
                "workpaper": {}, "items_to_confirm": [], "idr_hints": [{"code": "NO_BOOKS_UPLOADED", "item": item}]}
    tb = read_tb(case_dir / up["path"])
    total = round(sum(r["balance"] for r in tb))
    findings_pre = []
    if total != 0:
        findings_pre.append(F("TB_OUT_OF_BALANCE", "HIGH", "Trial balance does not balance", f"Debits less credits = {total:,}.", total))
    if form == "1120" and any(l["form"] == "SCH_M-3" for l in lines):
        wp, findings, confirm, hints = m3_path(p, tb, lines)
    elif form == "1120":
        wp, findings, confirm, hints = m1_path(p, tb, lines)
    elif form == "1040":
        wp, findings, confirm, hints = sch_c_path(p, tb, lines)
    else:
        raise ValueError(f"Form {form} not supported yet")
    findings = findings_pre + findings
    order = {"HIGH": 0, "MEDIUM": 1, "INFO": 2}
    findings.sort(key=lambda f: order.get(f["severity"], 3))
    confirm.append("Account-to-line mapping comes from the uploaded file's tax_line column; check unmapped and mis-mapped accounts.")
    return {**base, "status": "COMPLETE", "summary": findings[0]["title"] if findings else "Reconciled", "findings": findings,
            "workpaper": wp, "items_to_confirm": confirm, "idr_hints": hints}


if __name__ == "__main__":
    out = run(sys.argv[1])
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps(out, indent=2))
    else:
        print(json.dumps(out, indent=2))
