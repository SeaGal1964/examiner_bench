"""Preliminary Cash T / pre-contact minimum income probes (IRM 4.10.2.3.2), from data on hand at intake.

Form 1040: a preliminary T-account (sources vs. applications of funds) built from the return, information
returns and a living-expense table, plus an information-return comparison.
Form 1120: balance sheet analysis (sources and uses of funds from Schedule L, M-1/M-3 and M-2), ratio analysis,
shareholders owning more than 20%, and an information-return comparison.

The examiner reassesses after the initial interview: interview facts in the packet (cash on hand, nontaxable
sources, asset purchases) are added as their own lines with basis INTERVIEW.

Usage:  python cash_t.py <case_dir> [--preliminary] [--out <file.json>]
Stdlib only.
"""
import csv, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parent / "reference"
REGION = {"WA": "West", "OR": "West", "CA": "West", "ID": "West", "NV": "West", "AZ": "West", "NY": "Northeast",
          "NJ": "Northeast", "PA": "Northeast", "MA": "Northeast", "TX": "South", "FL": "South", "GA": "South",
          "IL": "Midwest", "OH": "Midwest", "MI": "Midwest", "MN": "Midwest"}
MATERIAL_DOLLARS, MATERIAL_PCT = 10000, 0.10   # SME to confirm
CITE_PROBES = "IRM 4.10.2.3.2 (pre-contact minimum income probes)"
CITE_PRECONTACT = "IRM 4.10.2.3 (in-depth pre-contact analysis)"


def amt(lines, form, ln, sub=None):
    tot = 0
    for l in lines:
        if l["form"] == form and l["line"] == ln and (sub is None or l.get("sub_id") == sub):
            tot += l["amount"]
    return tot


def ple(year, region, hh):
    """Personal living expenses from reference/living_expense_table.csv (SYNTHETIC, shaped like BLS data)."""
    with open(REF / "living_expense_table.csv") as f:
        for r in csv.DictReader(f):
            if int(r["tax_year"]) == year and r["region"] == region and int(r["household_size"]) == min(hh, 5):
                return int(r["annual_ple"])
    raise KeyError((year, region, hh))


def material(sources, applications):
    gap = applications - sources
    return gap >= MATERIAL_DOLLARS and sources > 0 and gap >= MATERIAL_PCT * sources


def cash_t_1040(p):
    lines, tp, ret = p["return"]["lines"], p["taxpayer"], p["return"]
    year = int(ret["tax_period"][:4])
    region = REGION.get(tp.get("state"), "West")
    hh = tp.get("household_size", 1)
    src, app, confirm, findings, hints = [], [], [], [], []

    def S(cat, desc, a, basis, ref):
        if a: src.append({"category": cat, "description": desc, "amount": a, "basis": basis, "reference": ref})

    def A(cat, desc, a, basis, ref):
        if a: app.append({"category": cat, "description": desc, "amount": a, "basis": basis, "reference": ref})

    S("Wages", "Form 1040 line 1z", amt(lines, "1040", "1z"), "RETURN", "1040 1z")
    S("Interest and dividends", "Form 1040 lines 2b, 3b", amt(lines, "1040", "2b") + amt(lines, "1040", "3b"), "RETURN", "1040 2b, 3b")
    S("Schedule C gross receipts", "All Schedule C businesses", amt(lines, "SCH_C", "1"), "RETURN", "SCH_C 1")
    S("Schedule E rents and royalties", "Schedule E line 3/4", amt(lines, "SCH_E", "3") + amt(lines, "SCH_E", "4"), "RETURN", "SCH_E 3-4")
    S("Retirement distributions", "Form 1040 lines 4a, 5a (gross)", amt(lines, "1040", "4a") + amt(lines, "1040", "5a"), "RETURN", "1040 4a, 5a")
    S("Social Security benefits", "Form 1040 line 6a (gross)", amt(lines, "1040", "6a"), "RETURN", "1040 6a")
    S("Capital gain proceeds", "Form 8949 proceeds", amt(lines, "F8949", "1d"), "RETURN", "F8949 1d")
    sch_c_exp = amt(lines, "SCH_C", "28") - amt(lines, "SCH_C", "13")
    A("Business expenses paid", "Schedule C total expenses less depreciation", sch_c_exp, "RETURN", "SCH_C 28 less 13")
    A("Rental expenses paid", "Schedule E expenses less depreciation", amt(lines, "SCH_E", "20") - amt(lines, "SCH_E", "18"), "RETURN", "SCH_E 20 less 18")
    A("Estimated tax payments", "Form 1040 line 26", amt(lines, "1040", "26"), "RETURN", "1040 26")
    A("Income tax withheld", "Form 1040 line 25d", amt(lines, "1040", "25d"), "RETURN", "1040 25d")
    A("Personal living expenses", f"Living-expense table, household of {hh}, {region}, {year}", ple(year, region, hh), "LIVING_EXPENSE_TABLE",
      "reference/living_expense_table.csv (synthetic)")

    # information-return comparison (IRP analysis)
    irp = p.get("information_returns", [])
    biz_irp = sum(r["amount"] for r in irp if r["form"] in ("1099-K", "1099-NEC", "1099-MISC"))
    gross = amt(lines, "SCH_C", "1")
    if biz_irp > gross:
        findings.append({"code": "IRP_EXCEEDS_RECEIPTS", "severity": "HIGH", "title": "Information returns exceed Schedule C gross receipts",
                         "detail": f"Forms 1099-K/NEC/MISC total {biz_irp:,}; Schedule C line 1 reports {gross:,}.",
                         "amount": biz_irp - gross, "citation": CITE_PROBES})
    elif biz_irp:
        findings.append({"code": "IRP_WITHIN_RECEIPTS", "severity": "INFO", "title": "Information returns are within reported gross receipts",
                         "detail": f"Forms 1099-K/NEC/MISC total {biz_irp:,} against Schedule C line 1 of {gross:,}; "
                                   f"{gross - biz_irp:,} of receipts has no information return (cash, checks or unreported payers).",
                         "amount": gross - biz_irp, "citation": CITE_PROBES})
    mort = sum(r["amount"] for r in irp if r["form"] == "1098")
    if mort:
        confirm.append(f"Form 1098 shows mortgage interest of {mort:,}: housing is assumed to sit inside the living-expense figure; "
                       "replace the table figure with actual expenses once known.")

    # interview facts (reassessment), if present
    iv = p.get("interview") or {}
    for item in iv.get("nontaxable_sources", []):
        S(item.get("category", "Nontaxable source"), item["description"], item["amount"], "INTERVIEW", f"Interview {iv.get('date', '')}")
    for item in iv.get("asset_purchases", []):
        A("Asset purchase", item["description"], item["amount"], "INTERVIEW", f"Interview {iv.get('date', '')}")
    if iv.get("cash_on_hand_end") is not None and iv.get("cash_on_hand_begin") is not None:
        d = iv["cash_on_hand_end"] - iv["cash_on_hand_begin"]
        if d > 0:
            A("Increase in cash on hand", "Per interview", d, "INTERVIEW", f"Interview {iv.get('date', '')}")
        elif d < 0:
            S("Decrease in cash on hand", "Per interview", -d, "INTERVIEW", f"Interview {iv.get('date', '')}")
    else:
        confirm.append("Cash on hand at the beginning and end of the year is not established; ask at the initial interview.")

    s, a = sum(x["amount"] for x in src), sum(x["amount"] for x in app)
    is_mat = material(s, a)
    findings.insert(0, {"code": "CASH_T_MATERIAL_IMBALANCE" if is_mat else ("CASH_T_IMBALANCE_BELOW_THRESHOLD" if a > s else "CASH_T_BALANCES"),
                        "severity": "HIGH" if is_mat else "INFO",
                        "title": ("Cash T" if iv else "Preliminary Cash T") + (": applications exceed sources" if a > s else " balances"),
                        "detail": f"Sources {s:,}; applications {a:,}; difference {a - s:,} ({(a - s) / s:.0%} of sources)." if s else "No sources found.",
                        "amount": a - s, "citation": CITE_PROBES})
    if is_mat:
        hints += [{"code": "CASH_T_MATERIAL_IMBALANCE", "item": "BANK_STATEMENTS_ALL_ACCOUNTS"},
                  {"code": "CASH_T_MATERIAL_IMBALANCE", "item": "LOAN_AND_ASSET_RECORDS"}]
    if gross:
        hints += [{"code": "SCHEDULE_C", "item": "BOOKS_AND_RECORDS_SCH_C"}, {"code": "SCHEDULE_C", "item": "RECEIPTS_RECORDS"}]
    confirm.append("Living-expense figures are synthetic and only shaped like BLS data (SME to confirm before real use).")
    confirm.append(f"Materiality rule: applications exceed sources by at least ${MATERIAL_DOLLARS:,} and {MATERIAL_PCT:.0%} of sources (SME to confirm).")
    return {"view": "PRELIMINARY_T_ACCOUNT", "sources": src, "applications": app, "total_sources": s, "total_applications": a,
            "difference": a - s, "material": is_mat, "household_size": hh, "region": region}, findings, confirm, hints


def cash_t_1120(p):
    lines = p["return"]["lines"]
    findings, confirm, hints = [], [], []

    def L(ln, when):
        return amt(lines, "SCH_L", ln, "BOY" if when == "B" else "EOY")

    has_l = any(l["form"] == "SCH_L" for l in lines)
    ni = amt(lines, "SCH_M-1", "1") or amt(lines, "SCH_M-3", "I-11")
    m3 = [l for l in lines if l["form"] == "SCH_M-3" and l.get("m3")]
    if m3:
        depr_book = -sum(l["m3"]["book"] for l in m3 if l["line"] == "III-31")
    else:
        depr_book = amt(lines, "1120", "20") - amt(lines, "SCH_M-1", "8")
    dist = amt(lines, "SCH_M-2", "5a") + amt(lines, "SCH_M-2", "5b") + amt(lines, "SCH_M-2", "5c")
    analysis = {"view": "BALANCE_SHEET_ANALYSIS", "net_income_per_books": ni, "book_depreciation": depr_book, "distributions": dist}
    if has_l:
        assets = ("1", "2a", "3", "4", "5", "6", "7", "8", "9", "10a", "11", "12", "13", "14")
        liabs = ("16", "17", "18", "19", "20", "21", "22b", "23", "24", "25", "26")
        tb = sum(L(k, "B") for k in assets); te = sum(L(k, "E") for k in assets)
        lb = sum(L(k, "B") for k in liabs); le = sum(L(k, "E") for k in liabs)
        analysis.update({"total_assets_boy": tb, "total_assets_eoy": te, "balances_boy": tb == lb, "balances_eoy": te == le})
        if tb != lb or te != le:
            findings.append({"code": "SCH_L_OUT_OF_BALANCE", "severity": "HIGH", "title": "Schedule L does not balance",
                             "detail": f"Beginning {tb:,} vs {lb:,}; end {te:,} vs {le:,}.", "amount": (te - le), "citation": CITE_PROBES})
        uses, sources = [], [{"category": "Net income per books", "amount": ni}, {"category": "Book depreciation (non-cash)", "amount": depr_book}]
        for k in assets:
            if k == "1": continue
            ch = L(k, "E") - L(k, "B") + (depr_book if k == "10a" else 0)
            if ch > 0: uses.append({"category": f"Increase in Schedule L line {k}" + (" (capital additions)" if k == "10a" else ""), "amount": ch})
            elif ch < 0: sources.append({"category": f"Decrease in Schedule L line {k}", "amount": -ch})
        for k in liabs:
            if k == "25": continue
            ch = L(k, "E") - L(k, "B")
            if ch > 0: sources.append({"category": f"Increase in Schedule L line {k}", "amount": ch})
            elif ch < 0: uses.append({"category": f"Decrease in Schedule L line {k}", "amount": -ch})
        if dist: uses.append({"category": "Distributions (Schedule M-2 line 5)", "amount": dist})
        derived = sum(x["amount"] for x in sources) - sum(x["amount"] for x in uses)
        actual = L("1", "E") - L("1", "B")
        re_roll = L("25", "B") + ni - dist
        analysis.update({"sources_of_funds": sources, "uses_of_funds": uses, "derived_change_in_cash": derived, "actual_change_in_cash": actual,
                         "unexplained_change_in_cash": actual - derived, "retained_earnings_rollforward": re_roll,
                         "retained_earnings_eoy": L("25", "E")})
        if actual != derived:
            findings.append({"code": "FUNDS_DO_NOT_RECONCILE", "severity": "HIGH", "title": "Sources and uses of funds do not reconcile to the change in cash",
                             "detail": f"Derived change {derived:,}; Schedule L change {actual:,}.", "amount": actual - derived, "citation": CITE_PROBES})
        if re_roll != L("25", "E"):
            findings.append({"code": "M2_ROLLFORWARD_GAP", "severity": "MEDIUM", "title": "Retained earnings do not roll forward",
                             "detail": f"Beginning + net income - distributions = {re_roll:,}; Schedule L end = {L('25', 'E'):,}.",
                             "amount": L("25", "E") - re_roll, "citation": CITE_PROBES})
        sh_b, sh_e = L("7", "B"), L("7", "E")
        if sh_e > sh_b:
            findings.append({"code": "SHAREHOLDER_LOANS_INCREASED", "severity": "MEDIUM", "title": "Loans to shareholders increased",
                             "detail": f"Schedule L line 7 rose from {sh_b:,} to {sh_e:,} (+{sh_e - sh_b:,}) while distributions were {dist:,}. "
                                       "Consider whether advances are bona fide loans or distributions.",
                             "amount": sh_e - sh_b, "citation": CITE_PROBES})
            hints.append({"code": "SHAREHOLDER_LOANS_INCREASED", "item": "SHAREHOLDER_LOAN_DOCUMENTS"})
        if te >= 10_000_000 and not m3:
            findings.append({"code": "M3_REQUIRED_NOT_FILED", "severity": "MEDIUM", "title": "Total assets of $10 million or more but no Schedule M-3",
                             "detail": f"End-of-year total assets {te:,}.", "amount": te, "citation": "Form 1120 instructions (Schedule M-3 filing threshold)"})
    else:
        confirm.append("Schedule L is not in the packet; balance sheet analysis was not done.")
    # ratios
    gr = amt(lines, "1120", "1a")
    if gr:
        ratios = {"gross_profit_pct": round(100 * (gr - amt(lines, "1120", "2")) / gr, 1)}
        for key, ln in (("officer_comp_pct_of_receipts", "12"), ("other_deductions_pct_of_receipts", "26"),
                        ("taxable_income_pct_of_receipts", "28")):
            if amt(lines, "1120", ln):
                ratios[key] = round(100 * amt(lines, "1120", ln) / gr, 1)
        analysis["ratios"] = ratios
        confirm.append("Compare the ratios with industry norms for the business activity; no industry benchmarks are loaded.")
    owners = [o for o in p.get("owners", []) if (o.get("pct") or 0) > 20 and o.get("tin_token")]
    analysis["shareholders_over_20pct"] = owners
    for o in owners:
        findings.append({"code": "OWNER_OVER_20PCT", "severity": "INFO", "title": f"Owner over 20%: {o['name']} ({o['pct']}%)",
                         "detail": "Review the owner's return as part of pre-contact analysis.", "amount": None, "citation": CITE_PROBES})
    irp = p.get("information_returns", [])
    if irp:
        analysis["information_returns"] = irp
    hints.append({"code": "CORPORATION", "item": "BOOKS_AND_RECORDS_CORP"})
    if has_l:
        ok = analysis.get("unexplained_change_in_cash") == 0 and analysis.get("balances_eoy")
        findings.insert(0, {"code": "BALANCE_SHEET_RECONCILES" if ok else "BALANCE_SHEET_EXCEPTIONS", "severity": "INFO" if ok else "HIGH",
                            "title": "Balance sheet analysis: sources and uses of funds reconcile to the change in cash" if ok
                            else "Balance sheet analysis found exceptions",
                            "detail": f"Change in cash {analysis['actual_change_in_cash']:,}; net income per books {ni:,}; distributions {dist:,}.",
                            "amount": analysis.get("unexplained_change_in_cash"), "citation": CITE_PROBES})
    return analysis, findings, confirm, hints


def run(case_dir, stage=None):
    """stage: None = use interview facts if the packet has them; "PRELIMINARY" = intake data only."""
    case_dir = Path(case_dir)
    p = json.loads((case_dir / "packet.json").read_text())
    if stage == "PRELIMINARY":
        p["interview"] = None
    form = p["return"]["form"]
    if form == "1040":
        wp, findings, confirm, hints = cash_t_1040(p)
    elif form == "1120":
        wp, findings, confirm, hints = cash_t_1120(p)
    else:
        raise ValueError(f"Form {form} not supported yet")
    return {"skill": "preliminary-cash-t", "case_id": p["case_id"], "org": p["case"]["org"], "form": form,
            "tax_period": p["return"]["tax_period"], "status": "COMPLETE",
            "stage": "REASSESSED" if p.get("interview") else "PRELIMINARY",
            "summary": findings[0]["title"] if findings else "No findings",
            "findings": findings, "workpaper": wp, "items_to_confirm": confirm, "idr_hints": hints,
            "citations": [CITE_PRECONTACT, CITE_PROBES]}


if __name__ == "__main__":
    out = run(sys.argv[1], "PRELIMINARY" if "--preliminary" in sys.argv else None)
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps(out, indent=2))
    else:
        print(json.dumps(out, indent=2))
