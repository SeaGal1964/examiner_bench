---
name: "preliminary-cash-t"
description: "Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2): preliminary Cash T for Form 1040 or balance sheet analysis for Form 1120, reassessed with interview facts."
---

# Preliminary Cash T (Examiner in a Box)

Use when an examiner (or a workflow) needs the pre-contact minimum income probes for a case: at intake, before the initial IDR, or after the initial interview to reassess. Source repo for the full bench: `examiner_bench` (skills/preliminary-cash-t).

## What it produces

**Form 1040** (IRM 4.10.2.3.2, individual business and nonbusiness returns)
- Preliminary T-account: sources of funds (wages, interest and dividends, Schedule C gross receipts, Schedule E rents, gross retirement and Social Security amounts, Form 8949 proceeds) against applications (Schedule C and E expenses paid excluding depreciation, estimated tax, withholding, personal living expenses from the living-expense table).
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C line 1.
- Reassessment: interview facts (nontaxable sources, asset purchases, cash on hand at the beginning and end of the year) are added as their own lines with basis INTERVIEW.

**Form 1120** (IRM 4.10.2.3.2, corporations)
- Balance sheet analysis: Schedule L must balance; sources and uses of funds (net income per books, book depreciation, changes in Schedule L lines, Schedule M-2 distributions) must reconcile to the change in cash; retained earnings must roll forward.
- Loans to shareholders (Schedule L line 7) that increased.
- Ratios (gross profit, officer compensation, other deductions, taxable income as a share of receipts).
- Owners over 20% for related-return review; Schedule M-3 filing threshold ($10 million total assets).

## Steps

1. Gather the inputs from the user or the case files: the return lines (form, line, amount), information returns, taxpayer facts (filing status, household size, state, business), Schedule L/M-1/M-2 (or M-3) for corporations, and any interview facts. Ask only for what is missing and needed.
2. Write them as `packet.json` in a case folder, in this shape (fields not needed may be left out):
   ```json
   {"case_id": "...", "case": {"org": "SBSE", "exam_type": "FIELD"},
    "taxpayer": {"name": "...", "tin_token": "...", "entity_type": "INDIVIDUAL", "household_size": 3, "state": "WA"},
    "return": {"form": "1040", "tax_period": "202312",
               "lines": [{"form": "SCH_C", "line": "1", "sub_id": "", "desc": "Gross receipts", "amount": 72400}]},
    "information_returns": [{"form": "1099-K", "payer": "...", "box": "1a", "amount": 61900}],
    "owners": [{"name": "...", "tin_token": "...", "pct": 100}],
    "interview": {"date": "...", "cash_on_hand_begin": 300, "cash_on_hand_end": 300,
                   "asset_purchases": [{"description": "...", "amount": 6000}], "nontaxable_sources": []}}
   ```
   Form codes: `1040`, `SCH_B`, `SCH_C`, `SCH_E`, `F8949`, `1120`, `SCH_L` (sub_id `BOY` or `EOY`), `SCH_M-1`, `SCH_M-2`, `SCH_M-3` (with an `m3` object of book, temporary, permanent, tax). Tax period is YYYYMM.
3. Save the script below as `cash_t.py` and run it: `python cash_t.py <case_dir> --preliminary` for intake data only, or without `--preliminary` to include interview facts.
4. Report the result: the headline finding, the sources and applications (or sources and uses of funds) as a table, each finding with its citation, and the items to confirm. Show tax periods as YYYYMM. Keep the preliminary and reassessed versions separate when both exist.

## Rules

- A Cash T is a minimum income probe, not a formal indirect method. A material imbalance is an indication to develop at the interview, never proof of unreported income. A formal method needs a documented reasonable indication first (IRC 7602(e)).
- Materiality (SME to confirm): applications exceed sources by at least $10,000 and 10% of sources.
- The living-expense table in the script is SYNTHETIC, only shaped like BLS Consumer Expenditure data. Say so whenever living expenses appear, and replace it with real figures before any real use.
- Housing paid through a mortgage (Form 1098) is assumed to be inside the living-expense figure.
- The examiner decides what the result means; the skill only computes and flags.

## Script (`cash_t.py`, standard library only)

```python
"""Preliminary Cash T / pre-contact minimum income probes (IRM 4.10.2.3.2), from data on hand at intake.

Usage:  python cash_t.py <case_dir> [--preliminary] [--out <file.json>]
"""
import json, sys
from pathlib import Path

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


# SYNTHETIC living-expense table, shaped like BLS Consumer Expenditure data; not BLS figures. SME to confirm.
BASE_2023 = {1: 38000, 2: 52000, 3: 58000, 4: 66000, 5: 72000}
REGION_F = {"West": 1.00, "Northeast": 1.00, "South": 0.88, "Midwest": 0.86}


def ple(year, region, hh):
    return round(BASE_2023[min(hh, 5)] * REGION_F[region] * 1.03 ** (year - 2023))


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
      "synthetic living-expense table")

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
    return {"skill": "preliminary-cash-t", "case_id": p["case_id"], "org": p.get("case", {}).get("org"), "form": form,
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
```