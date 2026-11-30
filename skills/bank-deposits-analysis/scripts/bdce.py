"""Bank deposits analysis from examiner-uploaded statements (IRM 4.10.4).

Two outputs, kept apart on purpose:
  1. Bank account analysis - a minimum income probe for business returns: business deposits compared with the
     gross receipts reported. Allowed without a 7602(e) determination.
  2. Bank deposits and cash expenditures computation (formal indirect method, 11-line format): computed as a DRAFT.
     It may be used only after the examiner documents a reasonable indication of unreported income (IRC 7602(e));
     the packet's gate_7602e record holds that documentation.

Every deposit classification is a proposal. Examiner confirmations go in packet interview.deposit_confirmations:
  [{"match": "ZELLE FROM M KESSLER", "treatment": "NONTAXABLE", "reason": "Gift from parent, confirmed with donor"}]
  treatment: NONTAXABLE | BUSINESS

Usage:  python bdce.py <case_dir> [--out <file.json>]
"""
import json, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from parse_statements import read_statement  # noqa: E402

RULES = json.loads((HERE.parent / "reference" / "classification_rules.json").read_text())
CITE_BAA = "IRM 4.10.4.2.3.7 (bank account analysis)"
CITE_BDCE = "IRM 4.10.4.5.4.6 (bank deposits and cash expenditures computation)"
CITE_GATE = "IRC 7602(e); IRM 4.10.4.5.2.3 (document the reasonable indication before using a formal method)"


def classify(t):
    rules = RULES["deposits"] if t["direction"] == "DEPOSIT" else RULES["withdrawals"]
    for r in rules:
        if re.search(r["pattern"], t["description"], re.I):
            return r["class"], r.get("treatment")
    return "OTHER", "CONFIRM"


def match_transfers(txs):
    """Pair a deposit TRANSFER_IN with a withdrawal TRANSFER_OUT of the same amount on the same date in another account."""
    outs = [t for t in txs if t["class"] == "TRANSFER_OUT"]
    for t in txs:
        if t["class"] != "TRANSFER_IN":
            continue
        for o in outs:
            if not o.get("_paired") and o["amount"] == t["amount"] and o["date"] == t["date"] and o["account"] != t["account"]:
                o["_paired"] = t["_paired"] = True
                t["treatment"] = "NONTAXABLE"
                t["note"] = f"Matched transfer from {o['account']} on {o['date']}"
                break
        else:
            t["treatment"] = "CONFIRM"
            t["note"] = "Transfer in with no matching transfer out in the uploaded statements; account may be missing"


def run(case_dir):
    case_dir = Path(case_dir)
    p = json.loads((case_dir / "packet.json").read_text())
    stmts = [u for u in p.get("uploads", []) if u["kind"] == "BANK_STATEMENT"]
    base = {"skill": "bank-deposits-analysis", "case_id": p["case_id"], "org": p["case"]["org"], "form": p["return"]["form"],
            "tax_period": p["return"]["tax_period"], "citations": [CITE_BAA, CITE_BDCE, CITE_GATE]}
    if not stmts:
        return {**base, "status": "NEEDS_INPUT", "summary": "No bank statements uploaded",
                "findings": [{"code": "NO_BANK_STATEMENTS", "severity": "INFO", "title": "No bank statements uploaded",
                              "detail": "Upload statements for every account (business and personal) to run the analysis.",
                              "amount": None, "citation": CITE_BAA}],
                "workpaper": {}, "items_to_confirm": [], "idr_hints": [{"code": "NO_BANK_STATEMENTS", "item": "BANK_STATEMENTS_ALL_ACCOUNTS"}]}

    txs, files, confirm, findings = [], [], [], []
    for u in stmts:
        t, meta = read_statement(case_dir / u["path"], u.get("account"))
        txs += t
        files.append({"file": u["path"], "account": u.get("account"), "transactions": len(t), **meta})
        if meta.get("rolls_forward") is False:
            findings.append({"code": "STATEMENT_DOES_NOT_ROLL", "severity": "HIGH", "title": f"{u['path']}: transactions do not roll the balance forward",
                             "detail": f"Stated ending {meta['ending_balance']:,.2f}; computed {meta['computed_ending_balance']:,.2f}. Pages may be missing.",
                             "amount": None, "citation": CITE_BAA})
    year = p["return"]["tax_period"][:4]
    txs = [t for t in txs if t["date"].startswith(year)]
    for t in txs:
        t["class"], t["treatment"] = classify(t)
    match_transfers(txs)

    iv = p.get("interview") or {}
    for c in iv.get("deposit_confirmations", []):
        for t in txs:
            if t["direction"] == "DEPOSIT" and c["match"].lower() in t["description"].lower():
                t["treatment"], t["note"] = c["treatment"], f"Examiner confirmed: {c.get('reason', '')}"

    deposits = [t for t in txs if t["direction"] == "DEPOSIT"]
    nontax = [t for t in deposits if t["treatment"] in ("NONTAXABLE", "NONBUSINESS_REPORTED_SEPARATELY")]
    pending = [t for t in deposits if t["treatment"] == "CONFIRM"]
    for t in pending:
        confirm.append(f"{t['date']} {t['account']} {t['description']} {t['amount']:,.2f}: confirm the source (gift, loan, transfer or business). "
                       "Treated as a business receipt until confirmed.")
    for t in deposits:
        if t["class"] == "CASH_DEPOSIT":
            t.setdefault("note", "Cash deposit: business receipt unless the taxpayer explains another source")

    total_dep = round(sum(t["amount"] for t in deposits))
    nontax_amt = round(sum(t["amount"] for t in nontax))
    net_dep = total_dep - nontax_amt
    form = p["return"]["form"]
    lines = p["return"]["lines"]
    reported = sum(l["amount"] for l in lines if (form == "1040" and l["form"] == "SCH_C" and l["line"] == "1")
                   or (form == "1120" and l["form"] == "1120" and l["line"] == "1a"))

    # 1. bank account analysis (minimum income probe)
    baa_gap = net_dep - reported
    findings.insert(0, {"code": "DEPOSITS_EXCEED_RECEIPTS" if baa_gap > 0 else "DEPOSITS_WITHIN_RECEIPTS",
                        "severity": "HIGH" if baa_gap > 0 else "INFO",
                        "title": "Bank account analysis: deposits exceed reported gross receipts" if baa_gap > 0
                        else "Bank account analysis: deposits are within reported gross receipts",
                        "detail": f"Deposits less identified nontaxable items {net_dep:,}; gross receipts reported {reported:,}; difference {baa_gap:,}.",
                        "amount": baa_gap, "citation": CITE_BAA})
    by_class = {}
    for t in deposits:
        k = (t["class"], t["treatment"])
        by_class.setdefault(k, 0)
        by_class[k] += t["amount"]

    # 2. BDCE (draft until the gate is documented)
    cash_wd = round(sum(t["amount"] for t in txs if t["class"] == "CASH_WITHDRAWAL"))
    l4 = iv.get("business_expenses_paid_in_cash")
    l5 = sum(a["amount"] for a in iv.get("asset_purchases", []) if a.get("paid_in_cash", True))
    l6 = iv.get("personal_expenses_paid_in_cash")
    coh_b, coh_e = iv.get("cash_on_hand_begin"), iv.get("cash_on_hand_end")
    missing = [n for n, v in (("business expenses paid in cash", l4), ("personal expenses paid in cash", l6),
                              ("cash on hand at the beginning of the year", coh_b), ("cash on hand at the end of the year", coh_e)) if v is None]
    l4, l6 = l4 or 0, l6 or 0
    l7 = max((coh_e or 0) - (coh_b or 0), 0)
    cash_exp = l4 + l5 + l6 + l7
    l8 = -min(cash_wd, cash_exp)
    l9 = iv.get("change_in_accounts_receivable", 0)
    l10 = iv.get("change_in_accounts_payable", 0)
    l11 = net_dep + l4 + l5 + l6 + l7 + l8 + l9 + l10
    bd = [(1, "Total deposits, all accounts", total_dep), (2, "Less nontaxable and nonbusiness deposits", -nontax_amt),
          (3, "Net deposits", net_dep), (4, "Business expenses paid in cash", l4), (5, "Capital items paid in cash", l5),
          (6, "Personal expenses paid in cash", l6), (7, "Cash accumulated during the year", l7),
          (8, "Less cash withdrawn from the accounts and used for lines 4-7", l8), (9, "Change in accounts receivable", l9),
          (10, "Change in accounts payable", l10), (11, "Corrected gross receipts", l11), (12, "Gross receipts reported", reported),
          (13, "Understatement of gross receipts", l11 - reported)]
    gate = p.get("gate_7602e") or {}
    gate_ok = bool(gate.get("documented_date"))
    status = "COMPUTED" if gate_ok else "DRAFT_GATE_NOT_DOCUMENTED"
    if missing:
        status = "DRAFT_NEEDS_INTERVIEW_FACTS"
        confirm.append("Needed from the interview before the cash expenditure lines are reliable: " + "; ".join(missing) + ".")
    findings.append({"code": "BDCE_" + status, "severity": "HIGH" if l11 - reported > 0 else "INFO",
                     "title": f"Bank deposits and cash expenditures: understatement {l11 - reported:,} ({status.replace('_', ' ').lower()})",
                     "detail": ("The formal method result may not be used until the 7602(e) reasonable indication is documented."
                                if not gate_ok else f"7602(e) gate documented {gate['documented_date']}."),
                     "amount": l11 - reported, "citation": CITE_BDCE})
    hints = []
    if baa_gap > 0:
        hints.append({"code": "DEPOSITS_EXCEED_RECEIPTS", "item": "SOURCE_OF_DEPOSITS", "detail": [
            f"{t['date']}  {t['account']}  {t['description']}  {t['amount']:,.2f}" for t in sorted(deposits, key=lambda t: (t["date"], t["account"]))
            if t["treatment"] in ("CONFIRM",) or t["class"] == "CASH_DEPOSIT"]})
    confirm.append("Deposit classifications are proposals from description patterns; review the transaction list.")
    workpaper = {"files": files, "transactions": [{k: v for k, v in t.items() if not k.startswith("_")} for t in sorted(txs, key=lambda t: (t["date"], t["account"]))],
                 "deposits_by_class": [{"class": k[0], "treatment": k[1], "amount": round(v)} for k, v in sorted(by_class.items(), key=lambda x: -x[1])],
                 "bank_account_analysis": {"net_deposits": net_dep, "gross_receipts_reported": reported, "difference": baa_gap},
                 "bdce": {"status": status, "gate": gate or None,
                          "lines": [{"line": n, "label": lab, "amount": a} for n, lab, a in bd]}}
    return {**base, "status": "COMPLETE", "summary": findings[0]["title"], "findings": findings, "workpaper": workpaper,
            "items_to_confirm": confirm, "idr_hints": hints}


if __name__ == "__main__":
    out = run(sys.argv[1])
    if "--out" in sys.argv:
        Path(sys.argv[sys.argv.index("--out") + 1]).write_text(json.dumps(out, indent=2))
    else:
        print(json.dumps(out, indent=2))
