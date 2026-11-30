"""Read examiner-uploaded bank statements into one transaction list.

Accepted formats
  CSV  columns: date, description, and either withdrawal + deposit, or a signed amount (deposits positive).
  PDF  statements with a text layer: lines starting with a date (YYYY-MM-DD or MM/DD/YYYY), a description, and
       amounts placed under "Withdrawal"/"Deposit" (or "Debit"/"Credit") column headings. Scanned images need OCR first.

Each transaction: {account, date, description, direction: DEPOSIT|WITHDRAWAL, amount, source_file, source_line}.
If a PDF states beginning and ending balances, the parser checks that the transactions roll the balance forward.

Usage:  python parse_statements.py <statement> [<statement> ...]
"""
import csv, json, re, sys
from pathlib import Path

DATE = re.compile(r"^(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4})\b")
MONEY = re.compile(r"^\(?-?\$?[\d,]+\.\d{2}\)?$")


def money(s):
    s = (s or "").strip().replace("$", "").replace(",", "")
    if not s:
        return 0.0
    neg = s.startswith("(") or s.startswith("-")
    v = float(s.strip("()-"))
    return -v if neg else v


def iso(d):
    if "/" in d:
        m, dd, y = d.split("/")
        return f"{y}-{int(m):02d}-{int(dd):02d}"
    return d


def read_csv(path, account):
    out = []
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, start=2):
        k = {c.lower().strip(): v for c, v in r.items()}
        if "deposit" in k or "withdrawal" in k:
            dep, wd = money(k.get("deposit")), money(k.get("withdrawal"))
        else:
            a = money(k.get("amount"))
            dep, wd = (a, 0.0) if a > 0 else (0.0, -a)
        for direction, a in (("DEPOSIT", dep), ("WITHDRAWAL", wd)):
            if a:
                out.append({"account": account, "date": iso(k["date"].strip()), "description": k["description"].strip(),
                            "direction": direction, "amount": round(a, 2), "source_file": Path(path).name, "source_line": i})
    return out, {}


def read_pdf(path, account):
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("PDF statements need the pdfplumber package (pip install pdfplumber), or upload the statement as CSV.")
    out, meta = [], {}
    with pdfplumber.open(path) as pdf:
        for pno, page in enumerate(pdf.pages, start=1):
            words = page.extract_words(keep_blank_chars=False, use_text_flow=True)
            text = page.extract_text() or ""
            for lab, key in (("Beginning balance", "beginning_balance"), ("Ending balance", "ending_balance")):
                m = re.search(lab + r"\s+\$?([\d,]+\.\d{2})", text, re.I)
                if m:
                    meta[key] = money(m.group(1))
            lines = {}
            for w in words:
                lines.setdefault(round(w["top"]), []).append(w)
            cols = {}
            for top in sorted(lines):  # the column heading line: no date, has both a debit and a credit heading
                ws = lines[top]
                if DATE.match(sorted(ws, key=lambda w: w["x0"])[0]["text"]):
                    continue
                found = {}
                for w in ws:
                    t = w["text"].lower()
                    if t in ("withdrawal", "withdrawals", "debit", "debits"):
                        found["WITHDRAWAL"] = w["x1"]
                    elif t in ("deposit", "deposits", "credit", "credits"):
                        found["DEPOSIT"] = w["x1"]
                if len(found) == 2:
                    cols = found
            for top in sorted(lines):
                ws = sorted(lines[top], key=lambda w: w["x0"])
                if not ws or not DATE.match(ws[0]["text"]):
                    continue
                amounts = [w for w in ws[1:] if MONEY.match(w["text"])]
                desc = " ".join(w["text"] for w in ws[1:] if w not in amounts)
                for w in amounts:
                    if cols:
                        direction = min(cols, key=lambda c: abs(cols[c] - w["x1"]))
                    else:
                        direction = "WITHDRAWAL" if re.search(r"TRANSFER TO|WITHDRAW|ATM|PMT|PAYMENT", desc, re.I) else "DEPOSIT"
                    out.append({"account": account, "date": iso(ws[0]["text"]), "description": desc, "direction": direction,
                                "amount": round(abs(money(w["text"])), 2), "source_file": Path(path).name, "source_line": f"p{pno}"})
    if "beginning_balance" in meta and "ending_balance" in meta:
        roll = meta["beginning_balance"] + sum(t["amount"] if t["direction"] == "DEPOSIT" else -t["amount"] for t in out)
        meta["rolls_forward"] = abs(roll - meta["ending_balance"]) < 0.01
        meta["computed_ending_balance"] = round(roll, 2)
    return out, meta


def read_statement(path, account=None):
    path = Path(path)
    account = account or path.stem
    if path.suffix.lower() == ".csv":
        return read_csv(path, account)
    if path.suffix.lower() == ".pdf":
        return read_pdf(path, account)
    raise ValueError(f"Unsupported statement format: {path.suffix} (use CSV or a PDF with a text layer)")


if __name__ == "__main__":
    for f in sys.argv[1:]:
        tx, meta = read_statement(f)
        print(json.dumps({"file": f, "transactions": len(tx), "meta": meta,
                          "deposits": round(sum(t["amount"] for t in tx if t["direction"] == "DEPOSIT"), 2),
                          "withdrawals": round(sum(t["amount"] for t in tx if t["direction"] == "WITHDRAWAL"), 2)}, indent=2))
