"""Build the synthetic test cases: case packets plus examiner uploads. Every taxpayer, TIN token, bank and amount is fictional.
Run from the repo root:  python tools/make_cases.py

Cases
  EB-1040-01   SB/SE field exam, Form 1040 with Schedule C. Bank statements uploaded (checking CSV, savings PDF).
  EB-1120-S01  SB/SE field exam, Form 1120 with Schedule M-1. Trial balance uploaded.
  EB-1120-L01  LB&I exam, Form 1120 with Schedule M-3. Trial balance uploaded.
"""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases"


def line(form, ln, desc, amount, sub_id=""):
    return {"form": form, "line": ln, "sub_id": sub_id, "desc": desc, "amount": amount}


def write_packet(case_id, packet):
    d = CASES / case_id
    (d / "uploads").mkdir(parents=True, exist_ok=True)
    (d / "packet.json").write_text(json.dumps(packet, indent=2))
    return d


def write_csv(path, header, rows):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


# ------------------------------------------------------------------------------------------------
# EB-1040-01  Rowan T. Kessler, mobile auto detailing, HOH with two children, Tacoma WA, TY2023
# ------------------------------------------------------------------------------------------------
def hist(form, period, status, filed=None, due=None, ased=None, lines=None, sub=""):
    """A return from the synthetic filing history (what IDRS/CFOL and the return transcripts would show)."""
    h = {"form": form, "tax_period": period, "status": status, "filed": filed, "due": due, "ased": ased}
    if lines:
        h["lines"] = [line(f, ln, d, v, sub) for (f, ln, d, v) in lines]
    return h


def sch_c_lines(gross, car, dep, ins, sup, util, other):
    exp = car + dep + ins + sup + util + other
    return [("SCH_C", "1", "Gross receipts", gross), ("SCH_C", "9", "Car and truck expenses", car), ("SCH_C", "13", "Depreciation", dep),
            ("SCH_C", "15", "Insurance", ins), ("SCH_C", "22", "Supplies", sup), ("SCH_C", "25", "Utilities", util),
            ("SCH_C", "27a", "Other expenses", other), ("SCH_C", "28", "Total expenses", exp), ("SCH_C", "31", "Net profit", gross - exp)]


def f1120_lines(gross, cogs, off, wages, rent, taxes, intr, dep, adv, other):
    ded = off + wages + rent + taxes + intr + dep + adv + other
    ti = gross - cogs - ded
    return [("1120", "1a", "Gross receipts or sales", gross), ("1120", "2", "Cost of goods sold", cogs), ("1120", "3", "Gross profit", gross - cogs),
            ("1120", "12", "Compensation of officers", off), ("1120", "13", "Salaries and wages", wages), ("1120", "16", "Rents", rent),
            ("1120", "17", "Taxes and licenses", taxes), ("1120", "18", "Interest", intr), ("1120", "20", "Depreciation", dep),
            ("1120", "22", "Advertising", adv), ("1120", "26", "Other deductions", other), ("1120", "27", "Total deductions", ded),
            ("1120", "28", "Taxable income before NOL and special deductions", ti), ("1120", "30", "Taxable income", ti),
            ("1120", "31", "Total tax", round(ti * 0.21))]


def case_1040():
    sch_c = {"1": ("Gross receipts", 72400), "9": ("Car and truck expenses", 6800), "13": ("Depreciation", 3200),
             "15": ("Insurance", 2100), "22": ("Supplies", 14600), "25": ("Utilities", 1800), "27a": ("Other expenses", 3500)}
    total_exp = sum(v for k, (_, v) in sch_c.items() if k != "1")
    net = sch_c["1"][1] - total_exp
    se_tax = round(net * 0.9235 * 0.153)
    half_se = round(se_tax / 2)
    interest = 140
    agi = interest + net - half_se
    lines = [line("1040", "2b", "Taxable interest", interest), line("1040", "8", "Additional income from Schedule 1", net),
             line("1040", "10", "Adjustments to income from Schedule 1", half_se), line("1040", "11", "Adjusted gross income", agi),
             line("1040", "26", "Estimated tax payments", 1200),
             line("SCH_1", "3", "Business income (Schedule C)", net), line("SCH_1", "15", "Deductible part of self-employment tax", half_se)]
    lines += [line("SCH_B", "1", "Interest - Puget Harbor Credit Union", interest, "PUGET_HARBOR")]
    for k, (d, v) in sch_c.items():
        lines.append(line("SCH_C", k, d, v, "KESSLER_DETAIL"))
    lines += [line("SCH_C", "28", "Total expenses", total_exp, "KESSLER_DETAIL"), line("SCH_C", "31", "Net profit", net, "KESSLER_DETAIL"),
              line("SCH_SE", "12", "Self-employment tax", se_tax)]
    packet = {
        "case_id": "EB-1040-01",
        "case": {"org": "SBSE", "exam_type": "FIELD", "opened_date": "2026-11-02", "assigned_to": "Revenue Agent (synthetic)",
                 "tax_periods": ["202312"], "classification_issues": [{"form": "SCH_C", "line": "1", "label": "Gross receipts"},
                                                                     {"form": "SCH_C", "line": "27a", "label": "Other expenses"}]},
        "augmentation": {"data_as_of": "2026-10-28", "review_status": "PENDING_EXAMINER_REVIEW",
                         "sources": ["Return transcript", "Information returns (IRP)", "Related-return search"]},
        "taxpayer": {"name": "Rowan T. Kessler", "tin_token": "TK700001", "entity_type": "INDIVIDUAL", "filing_status": "HOH",
                     "household_size": 3, "city": "Tacoma", "county": "Pierce", "state": "WA", "business": "Mobile auto detailing",
                     "representative": None},
        "return": {"form": "1040", "tax_period": "202312", "lines": lines},
        "information_returns": [
            {"form": "1099-K", "payer": "SwiftPay Processing LLC", "box": "1a", "amount": 61900},
            {"form": "1099-NEC", "payer": "Narrows Motor Group", "box": "1", "amount": 9000},
            {"form": "1099-INT", "payer": "Puget Harbor Credit Union", "box": "1", "amount": interest},
            {"form": "1098", "payer": "Evergreen Home Loans", "box": "1", "amount": 11200}],
        "statute": {"ased": "2027-04-15"},
        "prior_audits": [],
        "related_returns": [],
        "accounts_known": [{"bank": "Puget Harbor Credit Union", "type": "CHECKING", "last4": "4417", "source": "1099-INT / statement"},
                           {"bank": "Puget Harbor Credit Union", "type": "SAVINGS", "last4": "8820", "source": "1099-INT"}],
        "interview": {
            "date": "2026-11-18",
            "cash_on_hand_begin": 300, "cash_on_hand_end": 300,
            "business_expenses_paid_in_cash": 1200, "personal_expenses_paid_in_cash": 3600,
            "asset_purchases": [{"description": "Used cargo van for the business, paid in cash and cashier's check", "amount": 6000}],
            "nontaxable_sources": [],
            "statements": ["Most customers pay by card through SwiftPay; some pay cash.",
                           "Deposits cash receipts to checking about weekly."]},
        "filing_history": {
            "source": "IDRS/CFOL and return transcripts (synthetic)", "as_of": "2026-10-28",
            "returns": [
                hist("1040", "202112", "FILED", "2022-04-12", "2022-04-18", "2025-04-18", sch_c_lines(58300, 6100, 2400, 1900, 6200, 1600, 900), "KESSLER_DETAIL"),
                hist("1040", "202212", "FILED", "2023-04-11", "2023-04-18", "2026-04-18", sch_c_lines(64900, 6400, 2800, 2000, 7100, 1700, 1100), "KESSLER_DETAIL"),
                hist("1040", "202412", "FILED", "2025-04-14", "2025-04-15", "2028-04-15", sch_c_lines(76800, 7000, 3000, 2200, 7600, 1900, 1200), "KESSLER_DETAIL"),
                hist("1040", "202512", "FILED", "2026-04-10", "2026-04-15", "2029-04-15")],
            "filing_requirements": [],
            "payer_filings": [],
            "employee_count": 0},
        "gate_7602e": None,
        "uploads": [{"kind": "BANK_STATEMENT", "path": "uploads/checking_4417_2023.csv", "account": "CHECKING-4417"},
                    {"kind": "BANK_STATEMENT", "path": "uploads/savings_8820_2023.pdf", "account": "SAVINGS-8820"}],
    }
    d = write_packet("EB-1040-01", packet)

    # checking: card processor (= 1099-K gross), dealer checks (= 1099-NEC), cash deposits, transfer from savings,
    # federal refund, a Zelle from a relative (examiner to confirm), ATM withdrawals, transfers to savings, bills.
    rows = []
    proc = [5200, 4900, 5600, 5100, 5300, 5800, 5400, 5000, 4800, 4600, 4700, 5500]
    assert sum(proc) == 61900
    cash = [1300, 1500, 1400, 1600, 1300, 1500, 1450, 1350, 1400, 1300, 1250, 1250]
    assert sum(cash) == 16600
    for m in range(12):
        mm = f"{m + 1:02d}"
        rows.append([f"2023-{mm}-05", "SWIFTPAY DEPOSIT BATCH", "", proc[m]])
        rows.append([f"2023-{mm}-12", "BRANCH DEPOSIT CASH", "", cash[m]])
        rows.append([f"2023-{mm}-20", "ATM WITHDRAWAL", 1000 if m in (2, 5, 8, 11) else "", ""])
    for mm, amt in (("03", 3000), ("07", 3000), ("10", 3000)):
        rows.append([f"2023-{mm}-15", "MOBILE CHECK DEPOSIT NARROWS MOTOR GROUP", "", amt])
    rows.append(["2023-05-02", "TRANSFER FROM SAVINGS x8820", "", 4000])
    rows.append(["2023-04-21", "IRS TREAS 310 TAX REF", "", 1150])
    rows.append(["2023-08-09", "ZELLE FROM M KESSLER", "", 2500])
    for mm in ("02", "06", "09"):
        rows.append([f"2023-{mm}-25", "TRANSFER TO SAVINGS x8820", 2000, ""])
    rows.append(["2023-06-30", "EVERGREEN HOME LOANS PMT", 2650, ""])
    rows = [r for r in rows if r[2] != "" or r[3] != ""]
    rows.sort()
    write_csv(d / "uploads" / "checking_4417_2023.csv", ["date", "description", "withdrawal", "deposit"], rows)

    # savings statement as a PDF (text layer), to show statement parsing
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    sav = [("2023-02-25", "TRANSFER FROM CHECKING x4417", "", "2,000.00"),
           ("2023-03-18", "CASH DEPOSIT", "", "1,700.00"),
           ("2023-05-02", "TRANSFER TO CHECKING x4417", "4,000.00", ""),
           ("2023-06-25", "TRANSFER FROM CHECKING x4417", "", "2,000.00"),
           ("2023-07-14", "CASH DEPOSIT", "", "1,800.00"),
           ("2023-09-25", "TRANSFER FROM CHECKING x4417", "", "2,000.00"),
           ("2023-11-09", "CASH DEPOSIT", "", "1,700.00"),
           ("2023-12-31", "INTEREST PAID", "", "140.00")]
    c = canvas.Canvas(str(d / "uploads" / "savings_8820_2023.pdf"), pagesize=letter)
    c.setFont("Helvetica-Bold", 12)
    c.drawString(54, 740, "PUGET HARBOR CREDIT UNION - SAVINGS ACCOUNT x8820 - STATEMENT 2023 (SYNTHETIC)")
    c.setFont("Helvetica", 10)
    c.drawString(54, 722, "Account holder: Rowan T. Kessler     Beginning balance 2,400.00     Ending balance 9,740.00")
    c.setFont("Helvetica-Bold", 10)
    y = 696
    c.drawString(54, y, "Date"); c.drawString(140, y, "Description"); c.drawString(400, y, "Withdrawal"); c.drawString(480, y, "Deposit")
    c.setFont("Helvetica", 10)
    for dt, desc, w, dep in sav:
        y -= 16
        c.drawString(54, y, dt); c.drawString(140, y, desc); c.drawRightString(460, y, w); c.drawRightString(540, y, dep)
    c.save()


# ------------------------------------------------------------------------------------------------
# Trial balance helper: debit positive, credit negative; returns net income per books
# ------------------------------------------------------------------------------------------------
def tb_net_income(rows):
    return -sum(r[4] for r in rows if r[2] in ("REV", "EXP"))


# ------------------------------------------------------------------------------------------------
# EB-1120-S01  Harbor Lane Millwork Inc., SB/SE field exam, M-1 filer, TY2023
# ------------------------------------------------------------------------------------------------
def case_1120_sbse():
    receipts, cogs = 3850000, 2310000
    ded = {"12": ("Compensation of officers", 220000), "13": ("Salaries and wages", 410000), "16": ("Rents", 96000),
           "17": ("Taxes and licenses", 58000), "18": ("Interest", 34000), "20": ("Depreciation", 88000),
           "22": ("Advertising", 21000), "26": ("Other deductions", 352000)}
    total_ded = sum(v for _, v in ded.values())
    ti = receipts - cogs - total_ded
    tax = round(ti * 0.21)
    # M-1
    meals_book, penalties, tei, depr_book = 12800, 2000, 3200, 70000
    m1 = {"2": tax, "3": 0, "4": 0, "5c": meals_book // 2, "5_other": penalties, "7": tei, "8a": ded["20"][1] - depr_book}
    m1_5 = m1["5c"] + m1["5_other"]
    ni_books = ti - tax - m1_5 + m1["7"] + m1["8a"]
    # Schedule L, beginning and end (end cash is the balancing figure)
    beg = {"1": 180000, "2a": 420000, "3": 610000, "7": 40000, "10a": 980000, "14": 50000,
           "16": 310000, "18": 90000, "20": 600000, "22b": 50000, "25": 1230000}
    distributions = 120000
    capex = 150000
    end = {"2a": 455000, "3": 640000, "7": 125000, "10a": beg["10a"] + capex - depr_book, "14": 50000,
           "16": 330000, "18": 95000, "20": 560000, "22b": 50000, "25": beg["25"] + ni_books - distributions}
    liab_eq_end = sum(end[k] for k in ("16", "18", "20", "22b", "25"))
    end["1"] = liab_eq_end - sum(end[k] for k in ("2a", "3", "7", "10a", "14"))
    assert sum(beg[k] for k in ("1", "2a", "3", "7", "10a", "14")) == sum(beg[k] for k in ("16", "18", "20", "22b", "25"))
    sched_l_desc = {"1": "Cash", "2a": "Trade notes and accounts receivable", "3": "Inventories", "7": "Loans to shareholders",
                    "10a": "Buildings and other depreciable assets (net)", "14": "Other assets",
                    "16": "Accounts payable", "18": "Other current liabilities", "20": "Loans from banks and others",
                    "22b": "Capital stock - common", "25": "Retained earnings - unappropriated"}
    lines = [line("1120", "1a", "Gross receipts or sales", receipts), line("1120", "2", "Cost of goods sold", cogs),
             line("1120", "3", "Gross profit", receipts - cogs)]
    lines += [line("1120", k, d, v) for k, (d, v) in ded.items()]
    lines += [line("1120", "27", "Total deductions", total_ded), line("1120", "28", "Taxable income before NOL and special deductions", ti),
              line("1120", "30", "Taxable income", ti), line("1120", "31", "Total tax", tax)]
    for k in sched_l_desc:
        lines.append(line("SCH_L", k, sched_l_desc[k] + " - beginning", beg[k], "BOY"))
        lines.append(line("SCH_L", k, sched_l_desc[k] + " - end", end[k], "EOY"))
    lines += [line("SCH_M-1", "1", "Net income (loss) per books", ni_books), line("SCH_M-1", "2", "Federal income tax per books", tax),
              line("SCH_M-1", "5", "Expenses recorded on books not deducted (meals 6,400; penalties 2,000)", m1_5),
              line("SCH_M-1", "7", "Income recorded on books not included (tax-exempt interest)", tei),
              line("SCH_M-1", "8", "Deductions not charged against book income (depreciation)", m1["8a"]),
              line("SCH_M-1", "10", "Income (line 28, page 1)", ni_books + tax + m1_5 - tei - m1["8a"]),
              line("SCH_M-2", "1", "Balance at beginning of year", beg["25"]), line("SCH_M-2", "2", "Net income (loss) per books", ni_books),
              line("SCH_M-2", "5a", "Distributions - cash", distributions), line("SCH_M-2", "8", "Balance at end of year", end["25"])]
    assert ni_books + tax + m1_5 - tei - m1["8a"] == ti
    packet = {
        "case_id": "EB-1120-S01",
        "case": {"org": "SBSE", "exam_type": "FIELD", "opened_date": "2026-10-19", "assigned_to": "Revenue Agent (synthetic)",
                 "tax_periods": ["202312"], "classification_issues": [{"form": "1120", "line": "26", "label": "Other deductions"},
                                                                     {"form": "SCH_L", "line": "7", "label": "Loans to shareholders"}]},
        "augmentation": {"data_as_of": "2026-10-12", "review_status": "PENDING_EXAMINER_REVIEW",
                         "sources": ["Return transcript", "Information returns (IRP)", "Related-return search"]},
        "taxpayer": {"name": "Harbor Lane Millwork Inc.", "tin_token": "TK710001", "entity_type": "C_CORP", "city": "Everett", "state": "WA",
                     "business": "Architectural millwork manufacturing", "representative": "CPA firm (synthetic)"},
        "return": {"form": "1120", "tax_period": "202312", "lines": lines},
        "owners": [{"name": "Dale M. Corrigan", "tin_token": "TK710101", "pct": 100, "title": "President"}],
        "information_returns": [{"form": "1099-INT", "payer": "Snohomish Municipal Fund", "box": "8", "amount": tei,
                                 "note": "tax-exempt interest"}],
        "statute": {"ased": "2027-03-15"},
        "prior_audits": [],
        "related_returns": [{"tin_token": "TK710101", "form": "1040", "relationship": "100% shareholder, officer",
                             "name": "Dale M. Corrigan"}],
        "filing_history": {
            "source": "IDRS/CFOL and return transcripts (synthetic)", "as_of": "2026-10-12",
            "returns": [
                hist("1120", "202212", "FILED", "2023-04-14", "2023-04-18", "2026-04-18",
                     f1120_lines(3410000, 2080000, 210000, 380000, 96000, 52000, 29000, 81000, 19000, 198000)),
                hist("1120", "202412", "NOT_FILED", None, "2025-10-15", None),
                hist("1040", "202312", "FILED", "2024-04-09", "2024-04-15", "2027-04-15") | {"tin_token": "TK710101", "name": "Dale M. Corrigan"},
                hist("941", "202303", "FILED", "2023-04-28", "2023-05-01"), hist("941", "202306", "FILED", "2023-07-27", "2023-07-31"),
                hist("941", "202309", "NOT_FILED", None, "2023-10-31"), hist("941", "202312", "FILED", "2024-01-29", "2024-01-31"),
                hist("940", "202312", "FILED", "2024-01-29", "2024-01-31")],
            "filing_requirements": [{"form": "941", "frequency": "QUARTERLY"}, {"form": "940", "frequency": "ANNUAL"}],
            "payer_filings": [{"form": "W-2", "tax_period": "202312", "count": 14, "amount": 630000},
                              {"form": "1099-NEC", "box": "1", "tax_period": "202312", "count": 4, "amount": 54000,
                               "payees": [{"name": "Cascade Install Crew LLC", "amount": 22000},
                                          {"name": "J. Ortiz (sole proprietor)", "amount": 15500},
                                          {"name": "Northshore Finish Co.", "amount": 10500},
                                          {"name": "Dale M. Corrigan", "tin_token": "TK710101", "amount": 6000}]}],
            "employee_count": 14},
        "gate_7602e": None,
        "uploads": [{"kind": "TRIAL_BALANCE", "path": "uploads/trial_balance_2023.csv"}],
    }
    d = write_packet("EB-1120-S01", packet)
    # trial balance (debit positive). GL detail behind line 26 includes officer life insurance (planted).
    other26 = {"6100": ("Repairs and maintenance", 61000), "6110": ("Shop supplies", 88000), "6120": ("Utilities", 54000),
               "6130": ("Insurance - general", 47000), "6140": ("Professional fees", 39000), "6150": ("Meals", meals_book),
               "6160": ("Officer life insurance premiums", 7500), "6170": ("Telephone and internet", 14200),
               "6180": ("Penalties and fines", penalties)}
    misc = ded["26"][1] - sum(v for k, (_, v) in other26.items() if k != "6180") + meals_book // 2
    # line 26 on return = TB other expenses less 50% meals and less penalties
    other26["6190"] = ("Miscellaneous", misc)
    ret26 = sum(v for k, (_, v) in other26.items()) - meals_book // 2 - penalties
    assert ret26 == ded["26"][1], (ret26, ded["26"][1])
    rows = [["4000", "Sales", "REV", "1120:1a", -receipts], ["4900", "Interest income - municipal (tax-exempt)", "REV", "M1:7", -tei],
            ["5000", "Cost of goods sold", "EXP", "1120:2", cogs], ["6000", "Officer compensation", "EXP", "1120:12", ded["12"][1]],
            ["6010", "Salaries and wages", "EXP", "1120:13", ded["13"][1]], ["6020", "Rent", "EXP", "1120:16", ded["16"][1]],
            ["6030", "Payroll and business taxes", "EXP", "1120:17", ded["17"][1]], ["6040", "Interest expense", "EXP", "1120:18", ded["18"][1]],
            ["6050", "Depreciation - book", "EXP", "1120:20", depr_book], ["6060", "Advertising", "EXP", "1120:22", ded["22"][1]]]
    for k, (d26, v) in other26.items():
        rows.append([k, d26, "EXP", "1120:26", v])
    rows.append(["6900", "Federal income tax expense", "EXP", "M1:2", tax])
    assert tb_net_income(rows) == ni_books, (tb_net_income(rows), ni_books)
    # balance sheet accounts at year end; retained earnings at beginning balance (closing entry not yet posted)
    bs = [("1000", "Cash", "ASSET", "L:1", end["1"]), ("1100", "Accounts receivable", "ASSET", "L:2a", end["2a"]),
          ("1200", "Inventory", "ASSET", "L:3", end["3"]), ("1300", "Loan receivable - D. Corrigan", "ASSET", "L:7", end["7"]),
          ("1500", "Fixed assets net of book depreciation", "ASSET", "L:10a", end["10a"]), ("1600", "Other assets", "ASSET", "L:14", end["14"]),
          ("2000", "Accounts payable", "LIAB", "L:16", -end["16"]), ("2100", "Accrued liabilities", "LIAB", "L:18", -end["18"]),
          ("2500", "Bank loan", "LIAB", "L:20", -end["20"]), ("3000", "Common stock", "EQUITY", "L:22b", -end["22b"]),
          ("3100", "Retained earnings - beginning", "EQUITY", "L:25", -beg["25"]), ("3200", "Distributions", "EQUITY", "M2:5a", distributions)]
    rows += [list(r) for r in bs]
    assert sum(r[4] for r in rows) == 0, sum(r[4] for r in rows)
    write_csv(d / "uploads" / "trial_balance_2023.csv", ["account", "description", "type", "tax_line", "balance"], rows)


# ------------------------------------------------------------------------------------------------
# EB-1120-L01  Cascadia Freight Holdings Inc., LB&I exam, M-3 filer, TY2023
# ------------------------------------------------------------------------------------------------
def case_1120_lbi():
    # M-3 rows in income-effect sign (income +, expense -): book, temporary, permanent; tax = sum
    m3 = [("II-13", "Interest income", 410000, 0, -260000),
          ("II-17", "Cost of goods sold", -31500000, -400000, 0),
          ("II-20", "Unearned/deferred revenue", 0, 900000, 0),
          ("III-1", "U.S. current income tax expense", -1380000, 0, 1380000),
          ("III-2", "U.S. deferred income tax expense", -260000, 0, 260000),
          ("III-11", "Meals and entertainment", -180000, 0, 90000),
          ("III-12", "Fines and penalties", -75000, 0, 75000),
          ("III-31", "Depreciation", -4100000, -2650000, 0),
          ("III-32", "Bad debt expense", -520000, 310000, 0),
          ("III-33", "Corporate owned life insurance premiums", -64000, 0, 64000),
          ("III-37", "Other expense items with differences (accrued bonuses)", -300000, 300000, 0)]
    book_income_m3 = 6200000
    listed_book = sum(r[2] for r in m3)
    no_diff = book_income_m3 - listed_book  # Part II line 29: sales less other operating expenses, no differences
    sales = 44000000
    other_opex = sales - no_diff
    rows_m3 = [{"line": l, "desc": d, "book": b, "temporary": t, "permanent": p, "tax": b + t + p} for l, d, b, t, p in m3]
    rows_m3.append({"line": "II-29", "desc": "Other items with no differences", "book": no_diff, "temporary": 0, "permanent": 0, "tax": no_diff})
    taxable = sum(r["tax"] for r in rows_m3)
    lines = [line("1120", "1a", "Gross receipts or sales", sales + 900000), line("1120", "2", "Cost of goods sold", 31900000),
             line("1120", "5", "Interest", 150000), line("1120", "20", "Depreciation", 6750000),
             line("1120", "28", "Taxable income before NOL and special deductions", taxable), line("1120", "30", "Taxable income", taxable),
             line("1120", "31", "Total tax", round(taxable * 0.21)),
             line("SCH_M-3", "I-4a", "Worldwide consolidated net income per income statement", book_income_m3),
             line("SCH_M-3", "I-11", "Net income (loss) per income statement of includible corporations", book_income_m3)]
    for r in rows_m3:
        lines.append({"form": "SCH_M-3", "line": r["line"], "sub_id": "", "desc": r["desc"], "amount": r["tax"],
                      "m3": {"book": r["book"], "temporary": r["temporary"], "permanent": r["permanent"], "tax": r["tax"]}})
    lines.append({"form": "SCH_M-3", "line": "II-30", "sub_id": "", "desc": "Reconciliation totals", "amount": taxable,
                  "m3": {"book": book_income_m3, "temporary": sum(r["temporary"] for r in rows_m3),
                         "permanent": sum(r["permanent"] for r in rows_m3), "tax": taxable}})
    # Schedule L (summarized; end cash is the balancing figure)
    beg = {"1": 2100000, "2a": 6400000, "10a": 28600000, "14": 4300000, "16": 5200000, "20": 14000000, "22b": 1000000, "25": 21200000}
    assert beg["1"] + beg["2a"] + beg["10a"] + beg["14"] == beg["16"] + beg["20"] + beg["22b"] + beg["25"]
    tb_ni = book_income_m3 - 150000  # planted: TB carries a legal settlement accrual that the M-3 book income omits
    end = {"2a": 6900000, "10a": 28600000 + 5200000 - 4100000, "14": 4500000, "16": 5600000, "20": 13000000, "22b": 1000000,
           "25": beg["25"] + book_income_m3 - 2000000}
    end["1"] = end["16"] + end["20"] + end["22b"] + end["25"] - end["2a"] - end["10a"] - end["14"]
    sl = {"1": "Cash", "2a": "Trade notes and accounts receivable", "10a": "Buildings and other depreciable assets (net)",
          "14": "Other assets", "16": "Accounts payable", "20": "Loans from banks and others", "22b": "Capital stock - common",
          "25": "Retained earnings - unappropriated"}
    for k in sl:
        lines.append(line("SCH_L", k, sl[k] + " - beginning", beg[k], "BOY"))
        lines.append(line("SCH_L", k, sl[k] + " - end", end[k], "EOY"))
    lines += [line("SCH_M-2", "1", "Balance at beginning of year", beg["25"]), line("SCH_M-2", "2", "Net income (loss) per books", book_income_m3),
              line("SCH_M-2", "5a", "Distributions - cash", 2000000), line("SCH_M-2", "8", "Balance at end of year", end["25"])]
    packet = {
        "case_id": "EB-1120-L01",
        "case": {"org": "LBI", "exam_type": "LBI", "opened_date": "2026-09-14", "assigned_to": "LB&I issue team (synthetic)",
                 "tax_periods": ["202312"], "classification_issues": [{"form": "SCH_M-3", "line": "III-31", "label": "Depreciation"},
                                                                     {"form": "SCH_M-3", "line": "I-11", "label": "Book income reconciliation"}]},
        "augmentation": {"data_as_of": "2026-09-08", "review_status": "PENDING_EXAMINER_REVIEW",
                         "sources": ["Return transcript", "Information returns (IRP)", "Related-return search"]},
        "taxpayer": {"name": "Cascadia Freight Holdings Inc.", "tin_token": "TK720001", "entity_type": "C_CORP", "city": "Portland",
                     "state": "OR", "business": "Regional freight and logistics", "representative": "Tax director (synthetic)"},
        "return": {"form": "1120", "tax_period": "202312", "lines": lines},
        "owners": [{"name": "Columbia Basin Logistics LP", "tin_token": "TK720101", "pct": 62, "title": "Parent partnership"},
                   {"name": "Public shareholders", "tin_token": None, "pct": 38, "title": None}],
        "information_returns": [],
        "statute": {"ased": "2028-06-30", "extended": True},
        "prior_audits": [{"tax_period": "202012", "result": "NO_CHANGE", "issues": ["Depreciation"]}],
        "related_returns": [{"tin_token": "TK720101", "form": "1065", "relationship": "62% owner", "name": "Columbia Basin Logistics LP"}],
        "gate_7602e": None,
        "uploads": [{"kind": "TRIAL_BALANCE", "path": "uploads/trial_balance_2023.csv"}],
    }
    d = write_packet("EB-1120-L01", packet)
    rows = [["4000", "Freight revenue", "REV", "M3:II-29", -sales], ["4100", "Interest income", "REV", "M3:II-13", -410000],
            ["5000", "Cost of services", "EXP", "M3:II-17", 31500000], ["6000", "Operating expenses", "EXP", "M3:II-29", other_opex],
            ["6100", "Depreciation", "EXP", "M3:III-31", 4100000], ["6200", "Bad debt expense", "EXP", "M3:III-32", 520000],
            ["6300", "Meals and entertainment", "EXP", "M3:III-11", 180000], ["6400", "Fines and penalties", "EXP", "M3:III-12", 75000],
            ["6500", "COLI premiums", "EXP", "M3:III-33", 64000], ["6600", "Accrued bonuses", "EXP", "M3:III-37", 300000],
            ["6700", "Legal settlement accrual", "EXP", "", 150000],
            ["6900", "Federal income tax - current", "EXP", "M3:III-1", 1380000], ["6910", "Federal income tax - deferred", "EXP", "M3:III-2", 260000]]
    assert tb_net_income(rows) == tb_ni, (tb_net_income(rows), tb_ni)
    rows += [["1000", "Cash", "ASSET", "L:1", end["1"]], ["2100", "Accrued legal settlement", "LIAB", "", -150000],
             ["1100", "Receivables", "ASSET", "L:2a", end["2a"]],
             ["1500", "Fixed assets net", "ASSET", "L:10a", end["10a"]], ["1600", "Other assets", "ASSET", "L:14", end["14"]],
             ["2000", "Accounts payable", "LIAB", "L:16", -end["16"]], ["2500", "Term loans", "LIAB", "L:20", -end["20"]],
             ["3000", "Common stock", "EQUITY", "L:22b", -end["22b"]], ["3100", "Retained earnings - beginning", "EQUITY", "L:25", -beg["25"]],
             ["3200", "Dividends", "EQUITY", "M2:5a", 2000000]]
    assert sum(r[4] for r in rows) == 0, sum(r[4] for r in rows)
    write_csv(d / "uploads" / "trial_balance_2023.csv", ["account", "description", "type", "tax_line", "balance"], rows)


if __name__ == "__main__":
    case_1040()
    case_1120_sbse()
    case_1120_lbi()
    print("cases written:", sorted(p.name for p in CASES.iterdir()))
