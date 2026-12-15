"""Bench tests: python -m unittest discover -s tests -v   (stdlib only; PDF test needs pdfplumber)"""
import json, shutil, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
import run as bench  # noqa: E402

CASES = ROOT / "cases"


def tmp_case(case, edit):
    d = Path(tempfile.mkdtemp()) / case
    shutil.copytree(CASES / case, d)
    p = json.loads((d / "packet.json").read_text())
    edit(p)
    (d / "packet.json").write_text(json.dumps(p))
    return d


class CashT(unittest.TestCase):
    def setUp(self):
        _, self.run = bench.load("preliminary-cash-t")

    def test_1040_pre_contact(self):
        r = self.run(CASES / "EB-1040-01", "PRE_CONTACT")
        w = r["workpaper"]
        self.assertEqual((w["total_sources"], w["total_applications"], w["material"]), (72540, 121765, True))
        self.assertEqual(w["ple_estimate"]["estimate"], 91765)              # BLS 2023, household of 3, West
        self.assertEqual(r["stage"], "PRE_CONTACT")
        self.assertNotIn("comparison_collection_standards", w)           # off unless the examiner asks
        self.assertFalse(any(x["basis"] == "INTERVIEW" for x in w["applications"]))

    def test_preliminary_is_an_alias(self):
        self.assertEqual(self.run(CASES / "EB-1040-01", "PRELIMINARY")["workpaper"],
                         self.run(CASES / "EB-1040-01", "PRE_CONTACT")["workpaper"])

    def test_pre_contact_package(self):
        r = self.run(CASES / "EB-1040-01", "PRE_CONTACT", None, None, "2026-11-24")
        pk = r["package"]
        self.assertEqual((pk["prepared_by"], pk["review_status"], pk["data_age_days"], pk["refresh_due"]),
                         ("SYSTEM", "PENDING_EXAMINER_REVIEW", 27, "2026-11-27"))
        self.assertTrue(r["items_to_confirm"][0].startswith("System-prepared at case assignment"))
        self.assertFalse(any("Refresh before" in c for c in r["items_to_confirm"]))

    def test_refresh_every_30_days_or_on_account_event(self):
        late = self.run(CASES / "EB-1040-01", "PRE_CONTACT", None, None, "2026-12-01")      # 34 days after the pull
        self.assertTrue(any("34 days old" in c for c in late["items_to_confirm"]))
        ev = tmp_case("EB-1040-01", lambda p: p["augmentation"].update(
            {"account_events": [{"date": "2026-10-20", "type": "1099-NEC posted"}, {"date": "2026-11-10", "type": "Amended return posted"}]}))
        r = self.run(ev, "PRE_CONTACT", None, None, "2026-11-24")
        self.assertEqual([e["type"] for e in r["package"]["events_since_refresh"]], ["Amended return posted"])
        self.assertTrue(any("1 account event(s)" in c for c in r["items_to_confirm"]))

    def test_irp_income_not_on_return_is_a_source(self):
        d = tmp_case("EB-1040-01", lambda p: p["information_returns"].append(
            {"form": "1099-NEC", "payer": "Second dealer", "box": "1", "amount": 15000}))
        r = self.run(d, "PRE_CONTACT")
        irp = [x for x in r["workpaper"]["sources"] if x["basis"] == "IRP"]
        self.assertEqual([x["amount"] for x in irp], [85900 - 72400])
        f = {x["code"]: x for x in r["findings"]}["IRP_EXCEEDS_RECEIPTS"]
        self.assertEqual((f["severity"], f["amount"]), ("HIGH", 13500))     # 13,500 is over $10,000 and 10% of 72,400
        self.assertIn("IRM 4.10.4.2.3.1(6)", f["citation"])

    def test_citations_follow_the_stage(self):
        pre = self.run(CASES / "EB-1040-01", "PRE_CONTACT")["findings"][0]["citation"]
        post = self.run(CASES / "EB-1040-01", "REASSESSED")["findings"][0]["citation"]
        self.assertTrue(pre.startswith("IRM 4.10.2.3.2"))
        self.assertTrue(post.startswith("IRM 4.10.4.2.3.1(4), (6)"))

    def test_1040_reassessed_adds_interview_lines(self):
        r = self.run(CASES / "EB-1040-01")
        self.assertEqual(r["stage"], "REASSESSED")                       # no bank deposits result given
        self.assertEqual(r["workpaper"]["total_applications"], 127765)
        self.assertTrue(any(x["basis"] == "INTERVIEW" for x in r["workpaper"]["applications"]))


class CashTLivingExpenses(unittest.TestCase):
    """Taxpayer-stated living expenses (Form 4822 or interview) replace the BLS estimate (IRM 4.10.4.2.3.1(3))."""
    STATED = [{"category": "Housing", "amount": 22800}, {"category": "Food", "amount": 9600},
              {"category": "Transportation", "amount": 4200}, {"category": "Healthcare", "amount": 2400},
              {"category": "Apparel and services", "amount": 1500}, {"category": "Other", "amount": 2700}]

    def setUp(self):
        self.mod, self.run = bench.load("preliminary-cash-t")

    def case(self, complete, cats):
        return tmp_case("EB-1040-01", lambda p: p["interview"].update(
            {"ple_stated": {"source": "FORM_4822", "date": "2026-11-25", "complete": complete, "categories": cats}}))

    def test_complete_4822_replaces_bls(self):
        r = self.run(self.case(True, self.STATED), "REASSESSED")
        w = r["workpaper"]
        self.assertEqual(w["ple_used"]["method"], "STATED")
        self.assertEqual(w["total_applications"], 28800 + 1200 + 43200 + 6000)
        self.assertFalse(any(x["basis"] == "BLS_ESTIMATE" for x in w["applications"]))
        self.assertFalse(any("1098" in c for c in r["items_to_confirm"]))  # housing is stated, so no BLS housing note
        self.assertNotIn("FORM_4822", [x["basis"] for x in self.run(self.case(True, self.STATED), "PRE_CONTACT")["workpaper"]["applications"]])

    def test_bls_category_shares(self):
        sh = self.run(CASES / "EB-1040-01", "PRE_CONTACT")["workpaper"]["ple_estimate"]["category_shares"]
        self.assertAlmostEqual(sum(sh.values()), 1, places=3)
        # BLS 2023 Table 11, three people: housing 29,198 and food 12,188 of 79,112 spent (personal insurance and pensions left out)
        self.assertEqual((sh["Housing"], sh["Food"]), (round(29198 / 79112, 4), round(12188 / 79112, 4)))

    def test_partial_4822_keeps_bls_for_the_rest(self):
        w = self.run(self.case(False, self.STATED[:2]), "REASSESSED")["workpaper"]
        self.assertEqual(w["ple_used"]["method"], "STATED_PLUS_BLS_REMAINDER")
        covered = round(29198 / 79112, 4) + round(12188 / 79112, 4)
        self.assertEqual(w["ple_used"]["in_t"], 22800 + 9600 + round(91765 * (1 - covered)))

    def test_partial_4822_with_unknown_category_is_a_memo(self):
        r = self.run(self.case(False, [{"category": "Boat", "amount": 5000}]), "REASSESSED")
        w = r["workpaper"]
        self.assertEqual(w["ple_used"]["method"], "BLS_ESTIMATE_STATED_MEMO")
        self.assertEqual(w["total_applications"], 127765)                # full BLS stays; nothing counted twice
        self.assertTrue(any("memo only" in c for c in r["items_to_confirm"]))


class CashTRecords(unittest.TestCase):
    """Records stage: bank balances and the deposits comparison from the bank deposits analysis result."""

    def setUp(self):
        _, self.run = bench.load("preliminary-cash-t")
        _, bdce = bench.load("bank-deposits-analysis")
        self.bd = bdce(CASES / "EB-1040-01")

    def test_records_from_bank_deposits(self):
        r = self.run(CASES / "EB-1040-01", None, None, self.bd)
        w = r["workpaper"]
        self.assertEqual(r["stage"], "RECORDS")
        rec = [x for x in w["applications"] if x["basis"] == "RECORDS"]
        self.assertEqual([(x["description"], x["amount"]) for x in rec], [("SAVINGS-8820", 7340)])  # stated PDF balances only
        self.assertTrue(any("CHECKING-4417" in c and "not on the statement" in c for c in r["items_to_confirm"]))
        f = {x["code"]: x for x in r["findings"]}
        self.assertEqual(f["DEPOSITS_EXCEED_REPORTED"]["amount"], 22800)  # same figure as the bank deposits skill
        self.assertEqual(w["difference"], 62565)
        self.assertEqual(w["reasonable_indication_support"]["indicators"], ["CASH_T_MATERIAL_IMBALANCE", "DEPOSITS_EXCEED_REPORTED"])
        self.assertIn("IRC 7602(e)", r["citations"][-1])
        self.assertIn("IRM 4.10.4.2.3.7", f["DEPOSITS_EXCEED_REPORTED"]["citation"])
        self.assertEqual(f["DEPOSITS_EXCEED_REPORTED"]["severity"], "HIGH")   # 22,800 is over $10,000 and 10% of 72,400

    def test_entered_balances_take_precedence(self):
        d = tmp_case("EB-1040-01", lambda p: p.update({"records": {"bank_accounts": [
            {"account": "CHECKING-4417", "begin": 3100, "end": 5900, "source": "Bank letter"}]}}))
        w = self.run(d, "RECORDS", None, self.bd)["workpaper"]
        rec = {x["description"]: x["amount"] for x in w["applications"] if x["basis"] == "RECORDS"}
        self.assertEqual(rec, {"CHECKING-4417": 2800, "SAVINGS-8820": 7340})

    def test_later_stages_reproducible_from_final_inputs(self):
        self.assertEqual(self.run(CASES / "EB-1040-01", "REASSESSED", None, self.bd)["workpaper"]["total_applications"], 127765)
        self.assertEqual(self.run(CASES / "EB-1040-01", "PRE_CONTACT", None, self.bd)["workpaper"]["total_applications"], 121765)

    def test_cfs_comparison_is_optional_and_separate(self):
        off = self.run(CASES / "EB-1040-01", "PRE_CONTACT")
        on = self.run(CASES / "EB-1040-01", "PRE_CONTACT", True)
        self.assertEqual(off["workpaper"]["total_applications"], on["workpaper"]["total_applications"])  # comparison changes no totals
        c = on["workpaper"]["comparison_collection_standards"]
        self.assertEqual(c["annual_total"], 64212)        # Pierce County WA, household of 3, one vehicle, no loan
        self.assertEqual(c["difference_bls_less_cfs"], 91765 - 64212)
        self.assertFalse(any(x["basis"].startswith("CFS") for x in on["workpaper"]["applications"]))

    def test_1120_balance_sheet(self):
        r = self.run(CASES / "EB-1120-S01", "PRE_CONTACT")
        self.assertEqual(r["workpaper"]["unexplained_change_in_cash"], 0)
        self.assertIn("SHAREHOLDER_LOANS_INCREASED", [f["code"] for f in r["findings"]])


class BankDeposits(unittest.TestCase):
    def setUp(self):
        self.mod, self.run = bench.load("bank-deposits-analysis")

    def test_pdf_statement_rolls_forward(self):
        from parse_statements import read_statement
        tx, meta = read_statement(CASES / "EB-1040-01" / "uploads" / "savings_8820_2023.pdf", "SAVINGS-8820")
        self.assertTrue(meta["rolls_forward"])
        self.assertEqual(round(sum(t["amount"] for t in tx if t["direction"] == "DEPOSIT")), 11340)

    def test_bdce_lines(self):
        r = self.run(CASES / "EB-1040-01")
        lines = {l["line"]: l["amount"] for l in r["workpaper"]["bdce"]["lines"]}
        self.assertEqual((lines[1], lines[2], lines[11], lines[13]), (106490, -11290, 102000, 29600))
        self.assertEqual(r["workpaper"]["bdce"]["status"], "DRAFT_GATE_NOT_DOCUMENTED")

    def test_examiner_confirmation_and_gate(self):
        def edit(p):
            p["interview"]["deposit_confirmations"] = [{"match": "ZELLE FROM M KESSLER", "treatment": "NONTAXABLE", "reason": "gift"}]
            p["gate_7602e"] = {"documented_date": "2026-11-20", "method": "BANK_DEPOSITS"}
        r = self.run(tmp_case("EB-1040-01", edit))
        lines = {l["line"]: l["amount"] for l in r["workpaper"]["bdce"]["lines"]}
        self.assertEqual(lines[13], 27100)
        self.assertEqual(r["workpaper"]["bdce"]["status"], "COMPUTED")

    def test_no_statements(self):
        self.assertEqual(self.run(CASES / "EB-1120-S01")["status"], "NEEDS_INPUT")


class BookToTax(unittest.TestCase):
    def setUp(self):
        _, self.run = bench.load("book-to-tax-reconciliation")

    def test_m1_life_insurance(self):
        r = self.run(CASES / "EB-1120-S01")
        f = {x["code"]: x for x in r["findings"]}
        self.assertEqual(f["NONDEDUCTIBLE_NOT_ADDED_BACK"]["amount"], 7500)
        self.assertIn("BOOK_INCOME_TIED", f)

    def test_m3_book_income(self):
        r = self.run(CASES / "EB-1120-L01")
        f = {x["code"]: x for x in r["findings"]}
        self.assertEqual(f["BOOK_INCOME_NOT_TIED"]["amount"], 150000)
        meals = next(x for x in r["workpaper"]["m3_rows"] if x["line"] == "III-11")
        self.assertEqual(meals["tests"], ["PASS"])


class IDR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for c in ("EB-1040-01", "EB-1120-S01", "EB-1120-L01"):
            bench.run_case(c, bench.ORDER, "2026-11-24")
        cls.mod, build = bench.load("initial-idr-builder")
        cls.build = staticmethod(build)

    def out(self, case):
        return json.loads((ROOT / "outputs" / case / "initial-idr-builder.json").read_text())

    def test_sbse_single_focused_idr(self):
        r = self.out("EB-1040-01")
        self.assertEqual(len(r["workpaper"]["idrs"]), 1)
        ids = [i["internal"]["item_id"] for i in r["workpaper"]["idrs"][0]["items"]]
        self.assertNotIn("BANK_STATEMENTS_ALL_ACCOUNTS", ids)      # statements already uploaded
        self.assertIn("SOURCE_OF_DEPOSITS", ids)
        self.assertIn("STATUTE_UNDER_12_MONTHS", [f["code"] for f in r["findings"]])

    def test_lbi_issue_focused(self):
        idrs = self.out("EB-1120-L01")["workpaper"]["idrs"]
        self.assertIsNone(idrs[0]["statement_of_issue"])
        for i in idrs[1:]:
            self.assertTrue(i["statement_of_issue"])
            self.assertEqual(len(i["items"]), 1)
        self.assertFalse(any("Acknowledg" in i["subject"] for i in idrs))

    def test_org_switch(self):
        d = tmp_case("EB-1120-S01", lambda p: p["case"].update({"org": "LBI", "exam_type": "LBI"}))
        r = self.build(d, ROOT / "outputs" / "EB-1120-S01", "2026-11-24")
        self.assertEqual(r["workpaper"]["route"]["initial_contact"], "Letter 2205-L (LB&I Initial Contact Letter)")
        self.assertEqual(r["workpaper"]["idrs"][0]["kind"], "INITIAL_BASIC_BOOKS")
        self.assertTrue(all(s["id"].startswith(("L", "C")) for s in r["workpaper"]["mandatory_steps"]))


class RequiredFilingChecks(unittest.TestCase):
    """Required filing checks (IRM 4.10.2.3.3; IRM 4.10.5) from the synthetic filing history."""

    def setUp(self):
        _, self.run = bench.load("required-filing-checks")

    def sec(self, case, name, as_of="2026-11-24"):
        r = self.run(CASES / case, as_of)
        return r, r["workpaper"][name]

    def test_years_required(self):
        r, y = self.sec("EB-1040-01", "years")
        req = {x["tax_period"]: x["reason"] for x in y["years"] if x["required"]}
        self.assertEqual(sorted(req), ["202212", "202412", "202512"])           # 202112 is closed and not the immediate prior year
        self.assertIn("Immediate prior year, statute closed", req["202212"])  # still reviewed (IRM 4.10.5.3(1))

    def test_comparative_analysis_and_ratios(self):
        r, c = self.sec("EB-1040-01", "comparative_analysis")
        sup = [x for x in c["significant_changes"] if x["line"] == "22"]
        self.assertEqual({(x["compared_with"], x["other_year"]) for x in sup}, {("202212", 7100), ("202412", 7600)})
        self.assertEqual(c["status"], "NEEDS_EXAMINER")                       # 202512 is filed but has no return lines yet
        ratios = r["workpaper"]["ratios"]
        row = next(x for x in ratios["rows"] if x["line"] == "22")
        self.assertEqual((row["202312"]["pct_of_gross"], row["202212"]["pct_of_gross"]), (20.2, 10.9))

    def test_corporate_exceptions(self):
        r = self.run(CASES / "EB-1120-S01", "2026-11-24")
        codes = {f["code"]: f for f in r["findings"]}
        self.assertTrue({"RETURN_NOT_FILED", "EMPLOYMENT_RETURN_NOT_FILED", "INFORMATION_RETURNS_MAY_BE_REQUIRED",
                         "SIGNIFICANT_CHANGES_BETWEEN_YEARS"} <= set(codes))
        self.assertNotIn("W2_WAGES_DIFFER", codes)                             # W-2s tie to lines 12 and 13
        self.assertIn("(classification issue)", codes["SIGNIFICANT_CHANGES_BETWEEN_YEARS"]["detail"])
        self.assertEqual(sorted(h["item"] for h in r["idr_hints"]),
                         ["DELINQUENT_RETURNS", "EMPLOYMENT_TAX_FILINGS", "INFORMATION_RETURN_FILINGS"])
        self.assertEqual(r["workpaper"]["health_coverage"]["status"], "DONE")  # 14 W-2s
        self.assertTrue(any("whipsaw" in c for c in r["workpaper"]["related_returns"]["checks"]))

    def test_forms_1099_compared_with_payer_master_file(self):
        r = self.run(CASES / "EB-1120-S01", "2026-11-24")
        cmp_ = {x["form"]: x for x in r["workpaper"]["information_returns"]["comparison"]}
        self.assertEqual((cmp_["1099-MISC"]["deducted"], cmp_["1099-MISC"]["filed"], cmp_["1099-MISC"]["result"]), (96000, 0, "NONE_FILED"))
        self.assertEqual((cmp_["1099-NEC"]["filed"], cmp_["1099-NEC"]["result"]), (54000, "FILED_NO_MATCHING_LINE"))
        f = {x["code"]: x for x in r["findings"]}
        self.assertIn("IRC 3121(d)(1)", f["INFORMATION_RETURN_TO_RELATED_PARTY"]["detail"])   # 1099-NEC to the officer-shareholder
        self.assertEqual(r["idr_hints"][-1]["detail"], ["rents of 96,000 on Form 1120 line 16"])

    def test_fewer_forms_1099_than_deducted(self):
        def add(p):
            p["return"]["lines"].append({"form": "SCH_C", "line": "11", "sub_id": "KESSLER_DETAIL", "desc": "Contract labor", "amount": 20000})
            p["filing_history"]["payer_filings"] = [{"form": "1099-NEC", "box": "1", "tax_period": "202312", "count": 1, "amount": 8000,
                                                     "payees": [{"name": "Helper A", "amount": 8000}]}]
        r = self.run(tmp_case("EB-1040-01", add), "2026-11-24")
        row = r["workpaper"]["information_returns"]["comparison"][0]
        self.assertEqual((row["result"], row["not_covered"]), ("FEWER_FILED_THAN_DEDUCTED", 12000))
        self.assertEqual({x["code"]: x["amount"] for x in r["findings"]}["INFORMATION_RETURNS_MAY_BE_REQUIRED"], 12000)

    def test_subsequent_year_not_yet_due(self):
        d = tmp_case("EB-1040-01", lambda p: p["filing_history"]["returns"][-1].update({"status": "NOT_YET_DUE", "filed": None}))
        y2 = self.run(d, "2026-04-01")["workpaper"]["years"]
        last = next(x for x in y2["years"] if x["tax_period"] == "202512")
        self.assertFalse(last["required"])

    def test_no_filing_history(self):
        r = self.run(CASES / "EB-1120-L01", "2026-11-24")
        self.assertEqual(r["status"], "NEEDS_INPUT")

    def test_idr_builder_uses_the_requests(self):
        _, build = bench.load("initial-idr-builder")
        r = build(CASES / "EB-1120-S01", ROOT / "outputs" / "EB-1120-S01", "2026-11-24")
        ids = [i["internal"]["item_id"] for i in r["workpaper"]["idrs"][0]["items"]]
        self.assertTrue({"DELINQUENT_RETURNS", "EMPLOYMENT_TAX_FILINGS", "INFORMATION_RETURN_FILINGS"} <= set(ids))
        s5 = next(s for s in r["workpaper"]["mandatory_steps"] if s["id"] == "S5")
        self.assertEqual(s5["status"], "DONE")


class PreContactPackage(unittest.TestCase):
    """The IRM-mapped pre-contact checklist, built from the organization's playbook and the other skills' results."""

    def setUp(self):
        self.mod, self.build = bench.load("pre-contact-package")

    def pkg(self, case_dir, case="EB-1040-01"):
        return self.build(case_dir, ROOT / "outputs" / case, "2026-11-24")

    @staticmethod
    def step(res, sid):
        for c in res["workpaper"]["checklist"]:
            for e in [c] + c.get("items", []):
                if e["id"] == sid:
                    return e

    def test_sbse_1040_checklist(self):
        r = self.pkg(CASES / "EB-1040-01")
        self.assertEqual((r["status"], r["workpaper"]["playbook"]["file"]), ("INCOMPLETE", "playbook_SBSE.json"))
        self.assertEqual(self.step(r, "P1")["status"], "NEEDS_APPROVAL")            # 4 months left on the statute
        self.assertEqual(r["findings"][1]["code"], "STATUTE_UNDER_12_MONTHS")
        self.assertEqual([self.step(r, i)["status"] for i in ("P5a", "P5b", "P5c", "P5f")],
                         ["DONE", "DONE", "DONE", "NOT_APPLICABLE"])            # ratios now from required-filing-checks
        self.assertEqual(self.step(r, "P6a")["status"], "DONE")                    # prior and subsequent years checked
        self.assertEqual(self.step(r, "P4c")["status"], "OPEN")                    # pre-research skill not built yet
        self.assertEqual(self.step(r, "P10")["status"], "NEEDS_EXAMINER")          # the IDR is a draft until the examiner sends it
        self.assertEqual({e["id"]: e["status"] for e in r["workpaper"]["later"]}, {"E1": "DONE", "E2": "DONE", "E3": "NOT_APPLICABLE"})

    def test_sbse_1120_uses_corporate_probes(self):
        r = self.pkg(CASES / "EB-1120-S01", "EB-1120-S01")
        self.assertEqual([self.step(r, i)["status"] for i in ("P5a", "P5f", "P5g", "P5h", "P6d", "P6g")],
                         ["NOT_APPLICABLE", "DONE", "DONE", "DONE", "NEEDS_EXAMINER", "DONE"])  # P6d: shareholder-loan whipsaw check
        self.assertIn("Dale M. Corrigan (100%)", self.step(r, "P5g")["evidence"])

    def test_lbi_has_no_playbook_yet(self):
        r = self.pkg(CASES / "EB-1120-L01", "EB-1120-L01")
        self.assertEqual(r["status"], "NO_PLAYBOOK")
        self.assertTrue(r["workpaper"]["manifest"])                                # the skill results are still listed

    def test_attestation_and_waivers(self):
        d = tmp_case("EB-1040-01", lambda p: p.update({"attestations": {
            "P8": {"by": "RA (synthetic)", "date": "2026-11-20", "note": "Examine; do not survey"},
            "P6e": {"by": "RA (synthetic)", "date": "2026-11-20", "waived": True, "reason": "No employees per return and IRP"},
            "P4b": {"by": "RA (synthetic)", "date": "2026-11-20", "waived": True, "reason": "Not useful"}}}))
        r = self.pkg(d)
        self.assertEqual(self.step(r, "P8")["status"], "ATTESTED")
        self.assertEqual(self.step(r, "P6e")["status"], "WAIVED")                  # a SHOULD item can be waived with a reason
        self.assertEqual(self.step(r, "P4b")["status"], "NEEDS_EXAMINER")          # a MUST item cannot
        self.assertIn("WAIVER_NOT_ALLOWED", [f["code"] for f in r["findings"]])

    def test_repetitive_audit_flag(self):
        d = tmp_case("EB-1040-01", lambda p: p.update({"prior_audits": [
            {"tax_period": "202112", "result": "AGREED", "issues": ["Gross receipts"]},
            {"tax_period": "201912", "result": "NO_CHANGE", "issues": ["Gross receipts"]}]}))
        r = self.pkg(d)
        self.assertEqual(self.step(r, "P2")["status"], "NEEDS_EXAMINER")
        f = {x["code"]: x for x in r["findings"]}["POSSIBLE_REPETITIVE_AUDIT"]
        self.assertIn("202112", f["detail"])
        self.assertNotIn("201912", f["detail"])                                  # outside the two preceding years

    def test_missing_skill_results_are_open(self):
        r = self.build(CASES / "EB-1040-01", None, "2026-11-24")
        self.assertEqual(self.step(r, "P5a")["status"], "OPEN")
        self.assertIn("run it", self.step(r, "P5a")["evidence"])

    def test_markdown_tables_keep_their_columns(self):
        md = self.mod.to_markdown(self.pkg(CASES / "EB-1040-01"))
        rows = [l for l in md.splitlines() if l.startswith("| **P") or l.startswith("| &nbsp;")]
        self.assertTrue(rows)
        self.assertEqual({l.count("|") for l in rows}, {6})


if __name__ == "__main__":
    unittest.main()


class ClaudeSkillCopy(unittest.TestCase):
    """The single-file Claude account skill must give the same results as the bench skill."""

    def test_same_results_as_bench(self):
        import re, types
        md = (ROOT / "claude_skills" / "preliminary-cash-t" / "SKILL.md").read_text()
        code = re.search(r"```python\n(.*?)```", md, re.S).group(1)
        mod = types.ModuleType("cash_t_embedded")
        exec(compile(code, "SKILL.md", "exec"), mod.__dict__)
        _, bench_run = bench.load("preliminary-cash-t")
        _, bdce = bench.load("bank-deposits-analysis")
        bd = bdce(CASES / "EB-1040-01")
        for case in ("EB-1040-01", "EB-1120-S01", "EB-1120-L01"):
            for stage in ("PRE_CONTACT", "REASSESSED", "RECORDS"):
                for cmp_ in (False, True):
                    bdx = bd if case == "EB-1040-01" else None
                    a, b = mod.run(CASES / case, stage, cmp_, bdx, "2026-11-24"), bench_run(CASES / case, stage, cmp_, bdx, "2026-11-24")
                    self.assertEqual(a["findings"], b["findings"], (case, stage))
                    self.assertEqual(a["workpaper"], b["workpaper"], (case, stage, cmp_))
                    self.assertEqual(a["items_to_confirm"], b["items_to_confirm"], (case, stage))
