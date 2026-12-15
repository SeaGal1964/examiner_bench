---
name: preliminary-cash-t
description: Pre-contact minimum income probes for an exam case (IRM 4.10.2.3.2): staged Cash T for Form 1040 (pre-contact, reassessed, with records) or balance sheet analysis for Form 1120.
---

# Preliminary Cash T (Examiner in a Box)

Use when an examiner (or a workflow) needs the minimum income probes for a case: at case assignment (pre-contact), after the initial interview, or once bank statements are in. Source repo for the full bench: `examiner_bench` (skills/preliminary-cash-t). This file is generated from that skill by `tools/build_claude_skill.py`; do not edit it by hand.

## What it produces

**Form 1040** (IRM 4.10.2.3.2 before contact; IRM 4.10.4.2.3.1, financial status analysis, throughout)
- Preliminary T-account: sources of funds (wages, interest and dividends, Schedule C gross receipts, Schedule E rents, gross retirement and Social Security amounts, Form 8949 proceeds) against applications (Schedule C and E expenses paid excluding depreciation, estimated tax, withholding, and an estimate of personal living expenses).
- Personal living expenses are **estimated** from BLS Consumer Expenditure Survey data for the household size and Census region (IRM 4.10.4.2.3.1(3)). They are an estimate, never an allowance.
- Optional, only when the examiner asks: the IRS Collection Financial Standards for the same household (national standards, out-of-pocket health care, county housing and utilities, vehicle costs), annualized and shown next to the BLS estimate for comparison. They are not used in the Cash T totals.
- Information-return comparison: Forms 1099-K/NEC/MISC against Schedule C line 1.
- Three stages, each kept as its own version:
  - **PRE_CONTACT**: return and augmentation data only (information returns, related-return search). Packaged at case assignment, marked system-prepared and pending examiner review. Information-return income not on the return is added to sources (IRM 4.10.4.2.3.1(6)). Data is refreshed every 30 days, on demand, or when an account event posts; a flag is raised when it is more than 30 days old on the run date or an account event postdates it.
  - **REASSESSED**: interview facts (nontaxable sources, asset purchases, cash on hand) as lines with basis INTERVIEW. Living expenses the taxpayer states (Form 4822 or interview) replace the BLS estimate: in full if every category is accounted for, otherwise category by category with BLS kept for the rest, using the BLS major-category means for the household size (a category not on the list is shown as a memo and the full BLS estimate stays).
  - **RECORDS**: increases or decreases in bank balances (stated statement balances only) and the net deposits comparison, from the bank deposits analysis result or from `records` entered in the packet. The deposits comparison cites IRM 4.10.4.2.3.7. Lists the findings that could support a reasonable indication for a formal indirect method (IRM 4.10.4.2.3.1(7), (11); IRM 4.10.4.5.1); the examiner decides.

**Form 1120** (IRM 4.10.2.3.2, corporations)
- Balance sheet analysis: Schedule L must balance; sources and uses of funds (net income per books, book depreciation, changes in Schedule L lines, Schedule M-2 distributions) must reconcile to the change in cash; retained earnings must roll forward.
- Loans to shareholders (Schedule L line 7) that increased.
- Ratios (gross profit, officer compensation, other deductions, taxable income as a share of receipts).
- Owners over 20% for related-return review; Schedule M-3 filing threshold ($10 million total assets).

## Steps

1. Gather the inputs from the user or the case files: the return lines (form, line, amount), information returns, taxpayer facts (filing status, household size, state, county, business), Schedule L/M-1/M-2 (or M-3) for corporations, and any interview facts. Ask only for what is missing and needed.
2. Ask whether the examiner wants the Collection Financial Standards comparison. Default: no.
3. Write the inputs as `packet.json` in a case folder, in this shape (fields not needed may be left out):
   ```json
   {"case_id": "...", "case": {"org": "SBSE", "exam_type": "FIELD", "show_cfs_comparison": false},
    "taxpayer": {"name": "...", "tin_token": "...", "entity_type": "INDIVIDUAL", "household_size": 3, "state": "WA", "county": "Pierce",
                 "vehicles": 1, "vehicle_loans": 0, "persons_65_and_over": 0},
    "return": {"form": "1040", "tax_period": "202312",
               "lines": [{"form": "SCH_C", "line": "1", "sub_id": "", "desc": "Gross receipts", "amount": 72400}]},
    "information_returns": [{"form": "1099-K", "payer": "...", "box": "1a", "amount": 61900}],
    "owners": [{"name": "...", "tin_token": "...", "pct": 100}],
    "augmentation": {"data_as_of": "2026-10-28", "review_status": "PENDING_EXAMINER_REVIEW", "sources": ["..."],
                     "account_events": [{"date": "2026-11-10", "type": "Amended return posted"}]},
    "interview": {"date": "...", "cash_on_hand_begin": 300, "cash_on_hand_end": 300,
                  "asset_purchases": [{"description": "...", "amount": 6000}], "nontaxable_sources": [],
                  "ple_stated": {"source": "FORM_4822", "date": "...", "complete": true,
                                 "categories": [{"category": "Housing", "amount": 22800}]}},
    "records": {"bank_accounts": [{"account": "CHECKING-4417", "begin": 3100, "end": 5900, "source": "..."}],
                "deposits": {"total": 84300, "nonincome": 1900, "source": "..."}}}
   ```
   Living-expense categories: Food, Housing, Apparel and services, Transportation, Healthcare, Entertainment, Personal care, Education, Cash contributions, Other. `case.assigned_date` (else `opened_date`) is compared with `augmentation.data_as_of`.
   Form codes: `1040`, `SCH_B`, `SCH_C`, `SCH_E`, `F8949`, `1120`, `SCH_L` (sub_id `BOY` or `EOY`), `SCH_M-1`, `SCH_M-2`, `SCH_M-3` (with an `m3` object of book, temporary, permanent, tax). Tax period is YYYYMM.
4. Save the script below as `cash_t.py` and run it: `python cash_t.py <case_dir> --all-stages` writes `cash_t_<STAGE>.json` for each stage the inputs support; `--stage PRE_CONTACT|REASSESSED|RECORDS` runs one (`--preliminary` = PRE_CONTACT). Pass `--bank-deposits <file.json>` if a bank deposits analysis result is available, and `--as-of YYYY-MM-DD` to check data freshness as of another date (default today). Add `--compare-cfs` only if the examiner asked for the comparison.
5. Report the result: the headline finding, each stage as a T-account (sources on the left, applications on the right, totals and the excess of applications over sources), each finding with its citation, and the items to confirm. Show tax periods as YYYYMM. Keep the stages separate. If the comparison was asked for, show it as a separate table labeled "for comparison only".

## Rules

- A Cash T (the IRM's T-account) is a minimum income probe and a screening tool, not a formal indirect method, and does not itself trigger IRC 7602(e) (IRM 4.10.4.2.3.1(7)). A material imbalance is an indication to develop, never proof of unreported income. A formal method needs a documented reasonable indication first (IRM 4.10.4.5.1).
- Personal living expenses are a BLS estimate (all-income averages for the household size and region) until the taxpayer states them. Stated amounts, and actual amounts disclosed on the return (for example Schedule A mortgage interest), replace the BLS share (IRM 4.10.4.2.3.1(3)). A stated amount well below BLS is a point to develop, not a reason to substitute the BLS figure. Statistical data cannot be used to increase income to the national average (IRM 4.10.4.5.1.3), and income reconstructed only from BLS data shifts the burden of proof (IRC 7491(b)).
- The Collection Financial Standards measure ability to pay; collection allows them, exam does not. Show them only as a comparison, and say so.
- Materiality (bench rule, SME to confirm): an excess of at least $10,000 and 10% of the base. HIGH = material or does not tie, MEDIUM = an exception below that, INFO = none. The IRM sets no dollar threshold; IRM 4.10.4.2.3.1(2) weighs size, several years, ratios and the imbalance relative to the tax liability.
- The pre-contact version is a system-prepared draft: the examiner reviews, adopts or revises, and documents it.
- Bank balance changes use only balances stated on the statement: a transaction extract may not hold every withdrawal.
- The examiner decides what the result means, including whether there is a reasonable indication under IRC 7602(e); the skill only computes and flags.

## Script (`cash_t.py`, standard library only, reference data built in)

```python
"""Preliminary Cash T / pre-contact minimum income probes (IRM 4.10.2.3.2), from data on hand at intake.

Form 1040: a preliminary T-account (sources vs. applications of funds) built from the return, information
returns and a living-expense table, plus an information-return comparison.
Form 1120: balance sheet analysis (sources and uses of funds from Schedule L, M-1/M-3 and M-2), ratio analysis,
shareholders owning more than 20%, and an information-return comparison.

The examiner reassesses after the initial interview: interview facts in the packet (cash on hand, nontaxable
sources, asset purchases) are added as their own lines with basis INTERVIEW, and living expenses the taxpayer states
(Form 4822 or interview) replace the BLS estimate for the categories they cover.

Personal living expenses are ESTIMATED from BLS Consumer Expenditure Survey data (IRM 4.10.4.2.3.1(3)), never
"allowed". On request the examiner can also see the IRS Collection Financial Standards (IRM 5.15.1) side by side,
for comparison only; they are not used in the Cash T totals.

Stages: PRE_CONTACT (packaged at case assignment from the return and augmentation data), REASSESSED (adds the taxpayer's
interview facts and Form 4822 living expenses), RECORDS (adds bank balances and the deposits summary from the
bank-deposits-analysis result, or from records entered in the packet).

Usage:  python cash_t.py <case_dir> [--stage PRE_CONTACT|REASSESSED|RECORDS | --preliminary | --all-stages]
                         [--bank-deposits <bank-deposits-analysis.json>] [--as-of YYYY-MM-DD] [--compare-cfs] [--out <file.json>]
Stdlib only.
"""
import json, sys
from pathlib import Path

HERE = Path(globals().get("__file__", ".")).resolve().parent
REF = HERE.parent / "reference"
REGION = {"WA": "West", "OR": "West", "CA": "West", "ID": "West", "NV": "West", "AZ": "West", "NY": "Northeast",
          "NJ": "Northeast", "PA": "Northeast", "MA": "Northeast", "TX": "South", "FL": "South", "GA": "South",
          "IL": "Midwest", "OH": "Midwest", "MI": "Midwest", "MN": "Midwest"}
MATERIAL_DOLLARS, MATERIAL_PCT = 10000, 0.10   # SME to confirm
CITE_PROBES = "IRM 4.10.2.3.2 (pre-contact minimum income probes)"
CITE_PRECONTACT = "IRM 4.10.2.3 (in-depth pre-contact analysis)"
CITE_PLE = "IRM 4.10.4.2.3.1(3) (estimate PLE with BLS or comparable statistics); IRM 4.10.4.5.1.3 (limits on statistical data)"
CITE_CFS = "IRM 5.15.1 (Collection Financial Standards); shown for comparison only"
CITE_FSA = "IRM 4.10.4.2.3.1 (financial status analysis: the T-account, built before contact and updated during the examination)"
CITE_IRP = "IRM 4.10.4.2.3.1(6) (add information-return income not on the return); IRM 4.10.2.3.2"
CITE_BANK = "IRM 4.10.4.2.3.7(4), (5), (8) (bank account analysis: deposits against reported gross income)"
CITE_7602E = ("IRM 4.10.4.2.3.1(7), (11) (the T-account does not trigger IRC 7602(e); an imbalance can justify a formal indirect method); "
              "IRM 4.10.4.5.1 (authority to use formal indirect methods)")


def cite_t(stage):
    """The T-account's citation by stage: built from return and case data before contact, then updated (IRM 4.10.4.2.3.1(4), (6))."""
    if stage == "PRE_CONTACT":
        return "IRM 4.10.2.3.2 (pre-contact minimum income probes); IRM 4.10.4.2.3.1(5), (6)"
    return "IRM 4.10.4.2.3.1(4), (6) (T-account updated through the interview and the examination)"


# Severity, used by every skill in the bench (see README): HIGH = a material exception, or a schedule or reconciliation that does
# not tie; MEDIUM = an exception below the materiality test, or an item to raise with the taxpayer; INFO = no exception.
# Stages: PRE_CONTACT is packaged at case assignment from return + augmentation data; REASSESSED adds taxpayer facts
# from the interview and Form 4822; RECORDS adds bank balances and the deposits summary from the bank deposits skill.
STAGES = ("PRE_CONTACT", "REASSESSED", "RECORDS")
STAGE_TITLE = {"PRE_CONTACT": "Pre-contact Cash T", "REASSESSED": "Cash T (reassessed)", "RECORDS": "Cash T (with records)"}
REFRESH_DAYS = 30   # augmentation data is refreshed every 30 days, on demand, or when an account event posts (event-driven)
# BLS CE major expenditure categories; Form 4822 / interview amounts must use these keys to replace the BLS share.
PLE_CATEGORIES = ("Food", "Housing", "Apparel and services", "Transportation", "Healthcare", "Entertainment",
                  "Personal care", "Education", "Cash contributions", "Other")
_EMBEDDED = json.loads('{"bls_ces_ple.json":{"_note":"BLS Consumer Expenditure Surveys (CE), calendar-year means. Used to ESTIMATE personal living expenses in the Cash T (IRM 4.10.4.2.3.1(3): PLE must be estimated using BLS information or comparable statistics from a reliable source, except where the actual amount is disclosed on the return). Estimates only: nothing here is an allowance.","method":"PLE estimate = (average annual expenditures - personal insurance and pensions) for the household size, times the regional ratio (region\'s expenditures less personal insurance and pensions, divided by the same for all consumer units). Personal insurance and pensions are excluded because they are mostly Social Security and retirement contributions, which the Cash T shows separately. SME to confirm the method.","category_note":"categories_by_size: BLS mean annual expenditures by major category for each household size (personal insurance and pensions left out, as in the estimate). A category\'s share of the estimate = its amount divided by the sum of all categories for that household size. category_map groups the BLS rows into the living-expense categories a taxpayer states on Form 4822 or at the interview; the BLS share is kept only for categories the taxpayer did not state. SME to confirm.","category_map":{"Food":["Food"],"Housing":["Housing"],"Apparel and services":["Apparel and services"],"Transportation":["Transportation"],"Healthcare":["Healthcare"],"Entertainment":["Entertainment"],"Personal care":["Personal care products and services"],"Education":["Education"],"Cash contributions":["Cash contributions"],"Other":["Alcoholic beverages","Reading","Tobacco products and smoking supplies","Miscellaneous"]},"years":{"2023":{"source":"BLS Report, Consumer expenditures in 2023: Table 4 (Region of residence) and Table 11 (Size of consumer unit). https://www.bls.gov/opub/reports/consumer-expenditures/2023","size":{"1":{"total":46603,"pip":4384},"2":{"total":80485,"pip":9507},"3":{"total":91955,"pip":12844},"4":{"total":105683,"pip":15708},"5":{"total":103245,"pip":13075}},"categories_by_size":{"1":{"Food":5668,"Alcoholic beverages":422,"Housing":18222,"Apparel and services":1065,"Transportation":6373,"Healthcare":4022,"Entertainment":2184,"Personal care products and services":576,"Reading":110,"Education":824,"Tobacco products and smoking supplies":289,"Miscellaneous":827,"Cash contributions":1637},"2":{"Food":9847,"Alcoholic beverages":799,"Housing":25910,"Apparel and services":2069,"Transportation":13651,"Healthcare":7335,"Entertainment":3863,"Personal care products and services":1036,"Reading":124,"Education":1502,"Tobacco products and smoking supplies":400,"Miscellaneous":1181,"Cash contributions":3262},"3":{"Food":12188,"Alcoholic beverages":642,"Housing":29198,"Apparel and services":2141,"Transportation":16923,"Healthcare":6959,"Entertainment":3795,"Personal care products and services":1075,"Reading":111,"Education":2153,"Tobacco products and smoking supplies":409,"Miscellaneous":1386,"Cash contributions":2132},"4":{"Food":14325,"Alcoholic beverages":817,"Housing":32221,"Apparel and services":3151,"Transportation":19115,"Healthcare":7151,"Entertainment":4762,"Personal care products and services":1335,"Reading":132,"Education":2877,"Tobacco products and smoking supplies":425,"Miscellaneous":1509,"Cash contributions":2155},"5":{"Food":14922,"Alcoholic beverages":523,"Housing":31898,"Apparel and services":3366,"Transportation":19438,"Healthcare":6350,"Entertainment":5651,"Personal care products and services":1139,"Reading":104,"Education":2476,"Tobacco products and smoking supplies":389,"Miscellaneous":1586,"Cash contributions":2327}},"region":{"All":{"total":77280,"pip":9556},"Northeast":{"total":87445,"pip":11106},"Midwest":{"total":72575,"pip":9273},"South":{"total":68364,"pip":8237},"West":{"total":89510,"pip":10953}}},"2022":{"source":"BLS CE Table 1400 (Size of consumer unit, 2022) and Table 1800 (Region of residence, 2022). https://www.bls.gov/cex/tables/calendar-year/mean-item-share-average-standard-error/cu-size-2022.pdf ; .../cu-region-1-year-average-2022.pdf","size":{"1":{"total":44312,"pip":3956},"2":{"total":76468,"pip":8996},"3":{"total":86265,"pip":11594},"4":{"total":101514,"pip":14305},"5":{"total":96814,"pip":12005}},"categories_by_size":{"1":{"Food":5235,"Alcoholic beverages":446,"Housing":17477,"Apparel and services":945,"Transportation":6479,"Healthcare":3770,"Entertainment":1918,"Personal care products and services":547,"Reading":101,"Education":712,"Tobacco products and smoking supplies":274,"Miscellaneous":710,"Cash contributions":1742},"2":{"Food":9363,"Alcoholic beverages":717,"Housing":24528,"Apparel and services":1798,"Transportation":12452,"Healthcare":6878,"Entertainment":3839,"Personal care products and services":916,"Reading":134,"Education":1136,"Tobacco products and smoking supplies":400,"Miscellaneous":1148,"Cash contributions":4165},"3":{"Food":11158,"Alcoholic beverages":608,"Housing":27433,"Apparel and services":2107,"Transportation":15919,"Healthcare":6660,"Entertainment":4068,"Personal care products and services":993,"Reading":110,"Education":1871,"Tobacco products and smoking supplies":469,"Miscellaneous":1181,"Cash contributions":2093},"4":{"Food":13055,"Alcoholic beverages":660,"Housing":32048,"Apparel and services":3422,"Transportation":18714,"Healthcare":7288,"Entertainment":4752,"Personal care products and services":1109,"Reading":130,"Education":2123,"Tobacco products and smoking supplies":369,"Miscellaneous":1076,"Cash contributions":2463},"5":{"Food":14790,"Alcoholic beverages":435,"Housing":30893,"Apparel and services":3468,"Transportation":16945,"Healthcare":6045,"Entertainment":4541,"Personal care products and services":1219,"Reading":101,"Education":2211,"Tobacco products and smoking supplies":444,"Miscellaneous":1146,"Cash contributions":2572}},"region":{"All":{"total":72967,"pip":8742},"Northeast":{"total":79741,"pip":9995},"Midwest":{"total":69870,"pip":8812},"South":{"total":65576,"pip":7422},"West":{"total":83317,"pip":9979}}}}},"collection_financial_standards_2026-06-29.json":{"_label":"IRS Collection Financial Standards, effective June 29, 2026 (federal tax administration). Only the counties used by the synthetic test packages are loaded; add others from the IRS tables.","effective":"2026-06-29","sources":{"national":"https://www.irs.gov/businesses/small-businesses-self-employed/national-standards-food-clothing-and-other-items","health":"https://irs.gov/businesses/small-businesses-self-employed/national-standards-out-of-pocket-health-care","transportation":"https://www.irs.gov/businesses/small-businesses-self-employed/local-standards-transportation","housing":"https://www.irs.gov/businesses/small-businesses-self-employed/local-standards-housing-and-utilities","housing_county_figures":"U.S. Trustee Program tables for cases filed on or after July 15, 2026 (https://www.justice.gov/ust/eo/bapcpa/20260715/bci_data/housing_charts/), which split the IRS housing and utilities standard into non-mortgage and mortgage/rent parts. The IRS standard used here is their sum. Verify against the IRS all-states PDF before relying on it."},"national":{"1":867,"2":1558,"3":1857,"4":2176,"each_additional":397},"out_of_pocket_health":{"under_65":90,"65_and_over":163},"transportation":{"public":220,"ownership_per_vehicle":703,"max_vehicles":2,"operating":{"region":{"Northeast":[330,660],"Midwest":[263,526],"South":[291,582],"West":[299,598]},"msa":{"Seattle":[288,576],"Dallas-Ft. Worth":[339,678]}}},"housing":{"WA":{"King":{"msa":"Seattle","region":"West","parts":[[661,2426],[776,2849],[818,3002],[912,3347],[926,3402]]},"Pierce":{"msa":"Seattle","region":"West","parts":[[619,1753],[728,2058],[767,2169],[855,2419],[869,2457]]},"Snohomish":{"msa":"Seattle","region":"West","parts":[[613,2032],[720,2387],[758,2516],[846,2805],[859,2850]]},"Thurston":{"msa":null,"region":"West","parts":[[630,1649],[740,1936],[780,2040],[869,2275],[883,2312]]},"Spokane":{"msa":null,"region":"West","parts":[[571,1358],[670,1595],[706,1681],[788,1874],[800,1904]]},"Yakima":{"msa":null,"region":"West","parts":[[583,1203],[684,1413],[721,1489],[804,1660],[817,1687]]},"Whatcom":{"msa":null,"region":"West","parts":[[627,1668],[736,1959],[776,2064],[865,2302],[879,2339]]},"Kitsap":{"msa":null,"region":"West","parts":[[591,1724],[694,2025],[732,2133],[816,2378],[829,2417]]}},"TX":{"Collin":{"msa":"Dallas-Ft. Worth","region":"South","parts":[[694,2086],[815,2450],[858,2582],[957,2879],[973,2925]]}}}}}')  # reference data built in


def _ref(name):
    if _EMBEDDED is not None:
        return _EMBEDDED[name]
    return json.loads((REF / name).read_text())


def amt(lines, form, ln, sub=None):
    tot = 0
    for l in lines:
        if l["form"] == form and l["line"] == ln and (sub is None or l.get("sub_id") == sub):
            tot += l["amount"]
    return tot


def ple_bls(year, region, hh):
    """BLS CE estimate of annual personal living expenses: size-of-household spending (less personal insurance and
    pensions) scaled by the region's ratio to all consumer units. Returns (amount, detail, notes)."""
    data = _ref("bls_ces_ple.json")
    years = sorted(int(y) for y in data["years"])
    notes = []
    use = year if year in years else max([y for y in years if y <= year] or [min(years)])
    if use != year:
        notes.append(f"BLS data for {year} is not loaded; the {use} figures were used. Add {year} to reference/bls_ces_ple.json.")
    t = data["years"][str(use)]
    sz = t["size"][str(min(max(hh, 1), 5))]
    base = sz["total"] - sz["pip"]
    reg, all_ = t["region"][region], t["region"]["All"]
    ratio = (reg["total"] - reg["pip"]) / (all_["total"] - all_["pip"])
    amount = round(base * ratio)
    detail = {"bls_year": use, "household_size_column": min(max(hh, 1), 5), "size_spending_less_insurance_pensions": base,
              "region": region, "regional_ratio": round(ratio, 4), "estimate": amount, "source": t["source"], "method": data["method"],
              "category_shares": category_shares(data, t, min(max(hh, 1), 5))}
    return amount, detail, notes


def category_shares(data, t, col):
    """Each living-expense category's share of the BLS estimate for the household size: its BLS rows (category_map) over the sum
    of all categories (personal insurance and pensions are already left out). None if the year has no category data."""
    cats = (t.get("categories_by_size") or {}).get(str(col))
    if not cats:
        return None
    tot = sum(cats.values())
    return {k: round(sum(cats[r] for r in rows) / tot, 4) for k, rows in data["category_map"].items()}


def ple_apply(A, stated, ple_amt, ple_detail, hh, region, confirm):
    """Put personal living expenses into the T. Taxpayer-stated amounts (Form 4822 or interview) replace the BLS estimate:
    in full when the taxpayer accounted for every category, otherwise category by category, with BLS kept only for the
    categories not stated (IRM 4.10.4.2.3.1(3)). Returns a summary of the method used."""
    bls_desc = f"BLS Consumer Expenditure Survey {ple_detail['bls_year']}, household of {hh}, {region}"
    cats = [c for c in (stated or {}).get("categories", []) if c.get("amount")]
    if not cats:
        A("Personal living expenses (estimate)", bls_desc, ple_amt, "BLS_ESTIMATE", CITE_PLE)
        return {"method": "BLS_ESTIMATE", "in_t": ple_amt, "bls_estimate": ple_amt}
    basis = stated.get("source", "INTERVIEW")
    ref = f"{'Form 4822' if basis == 'FORM_4822' else 'Interview'} {stated.get('date', '')}".strip()
    stated_total = sum(c["amount"] for c in cats)
    unknown = [c["category"] for c in cats if c["category"] not in PLE_CATEGORIES]
    out = {"bls_estimate": ple_amt, "stated_total": stated_total, "stated_source": ref}
    if stated.get("complete"):
        for c in cats:
            A("Personal living expenses (stated)", c["category"], c["amount"], basis, ref)
        out.update(method="STATED", in_t=stated_total)
    else:
        shares = ple_detail.get("category_shares")
        if shares and not unknown:
            covered = sum(shares.get(c["category"], 0) for c in cats)
            rest = round(ple_amt * (1 - covered))
            for c in cats:
                A("Personal living expenses (stated)", c["category"], c["amount"], basis, ref)
            A("Personal living expenses (estimate, categories not stated)", f"{bls_desc}, {1 - covered:.0%} of the BLS estimate",
              rest, "BLS_ESTIMATE", CITE_PLE)
            out.update(method="STATED_PLUS_BLS_REMAINDER", in_t=stated_total + rest, bls_share_replaced=round(covered, 4))
        else:
            # Cannot split the BLS estimate by category: keep it whole and show the stated amounts as a memo, not in the T.
            A("Personal living expenses (estimate)", bls_desc, ple_amt, "BLS_ESTIMATE", CITE_PLE)
            why = (f"categories not in the BLS list: {', '.join(unknown)}" if unknown
                   else f"BLS category data for {ple_detail['bls_year']} is not loaded in reference/bls_ces_ple.json")
            confirm.append(f"Taxpayer-stated living expenses ({stated_total:,} for {len(cats)} categories, {ref}) are shown as a memo only and "
                           f"the full BLS estimate stays in the T: {why}. Get a complete Form 4822 or load the shares.")
            out.update(method="BLS_ESTIMATE_STATED_MEMO", in_t=ple_amt, memo=cats)
    if out["method"] != "BLS_ESTIMATE_STATED_MEMO":
        confirm.append(f"Taxpayer-stated living expenses ({stated_total:,}, {ref}) are in the T in place of the BLS estimate for those "
                       f"categories. BLS for the whole household was {ple_amt:,}; a stated amount far below it is a point to develop, "
                       "not a basis to substitute the BLS figure (IRM 4.10.4.5.1.3).")
    return out


def cfs_comparison(p, hh, year):
    """IRS Collection Financial Standards for the same household, annualized, for side-by-side comparison only."""
    S = _ref("collection_financial_standards_2026-06-29.json")
    tp, notes = p["taxpayer"], []
    if int(S["effective"][:4]) != year:
        notes.append(f"Only the standards effective {S['effective']} are loaded; the standards in effect for {year} would be the better comparison.")
    n = S["national"]
    nat = n[str(min(hh, 4))] + n["each_additional"] * max(0, hh - 4)
    over65 = tp.get("persons_65_and_over", 0)
    health = S["out_of_pocket_health"]["under_65"] * (hh - over65) + S["out_of_pocket_health"]["65_and_over"] * over65
    if "persons_65_and_over" not in tp:
        notes.append("Ages not known: out-of-pocket health care uses the under-65 amount for everyone.")
    comps = [("National Standards: food, clothing and other items", nat, f"household of {hh}"),
             ("National Standards: out-of-pocket health care", health, f"{hh} person(s)")]
    county = S["housing"].get(tp.get("state", ""), {}).get(tp.get("county", ""))
    if county:
        parts = county["parts"][min(hh, 5) - 1]
        comps.append(("Local Standards: housing and utilities", parts[0] + parts[1], f"{tp['county']} County, {tp['state']}, household of {hh}"))
    else:
        notes.append(f"Housing and utilities: county '{tp.get('county')}' in {tp.get('state')} is not loaded in the standards file.")
    v = tp.get("vehicles")
    if v is None:
        v = 1
        notes.append("Number of vehicles not known before contact: one vehicle assumed.")
    loans = tp.get("vehicle_loans", 0)
    T = S["transportation"]
    if v == 0:
        comps.append(("Local Standards: public transportation", T["public"], "no vehicle"))
    else:
        msa = county.get("msa") if county else None
        op = T["operating"]["msa"].get(msa) if msa else None
        op = op or T["operating"]["region"].get(county.get("region") if county else REGION.get(tp.get("state"), "West"))
        comps.append(("Local Standards: vehicle operating costs", op[min(v, T["max_vehicles"]) - 1], f"{min(v, T['max_vehicles'])} vehicle(s), {msa or 'region'}"))
        if loans:
            comps.append(("Local Standards: vehicle ownership costs", T["ownership_per_vehicle"] * min(loans, T["max_vehicles"]), f"{min(loans, T['max_vehicles'])} loan or lease payment(s)"))
        else:
            notes.append("Vehicle ownership costs left out: no vehicle loan or lease is known before contact.")
    monthly = sum(c[1] for c in comps)
    return {"label": "IRS Collection Financial Standards, for comparison only (not used in the Cash T)",
            "effective": S["effective"], "citation": CITE_CFS,
            "components": [{"item": c[0], "monthly": c[1], "annual": c[1] * 12, "basis": c[2]} for c in comps],
            "monthly_total": monthly, "annual_total": monthly * 12,
            "caution": "Collection allowances measure ability to pay, not spending; the local standards are caps. Not an exam estimate.",
            "notes": notes}


def material(sources, applications):
    gap = applications - sources
    return gap >= MATERIAL_DOLLARS and sources > 0 and gap >= MATERIAL_PCT * sources


def severity(base, excess):
    """HIGH if the excess passes the materiality test against the base, MEDIUM if there is any excess, INFO if none."""
    return "HIGH" if material(base, base + excess) else ("MEDIUM" if excess > 0 else "INFO")


def cash_t_1040(p, compare_cfs=False, stage="PRE_CONTACT"):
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
    ple_amt, ple_detail, ple_notes = ple_bls(year, region, hh)
    confirm += ple_notes
    iv = p.get("interview") or {}
    ple_used = ple_apply(A, iv.get("ple_stated"), ple_amt, ple_detail, hh, region, confirm)

    # information-return comparison (IRP analysis)
    irp = p.get("information_returns", [])
    biz_irp = sum(r["amount"] for r in irp if r["form"] in ("1099-K", "1099-NEC", "1099-MISC"))
    gross = amt(lines, "SCH_C", "1")
    if biz_irp > gross:
        S("Information-return income not on the return", "Forms 1099-K/NEC/MISC in excess of Schedule C line 1", biz_irp - gross,
          "IRP", "1099-K/NEC/MISC less SCH_C 1")
        findings.append({"code": "IRP_EXCEEDS_RECEIPTS", "severity": severity(gross, biz_irp - gross),
                         "title": "Information returns exceed Schedule C gross receipts",
                         "detail": f"Forms 1099-K/NEC/MISC total {biz_irp:,}; Schedule C line 1 reports {gross:,}. The excess is added to sources. "
                                   "Confirm 1099-K gross amounts (refunds, chargebacks, sales tax) before relying on it.",
                         "amount": biz_irp - gross, "citation": CITE_IRP})
    elif biz_irp:
        findings.append({"code": "IRP_WITHIN_RECEIPTS", "severity": "INFO", "title": "Information returns are within reported gross receipts",
                         "detail": f"Forms 1099-K/NEC/MISC total {biz_irp:,} against Schedule C line 1 of {gross:,}; "
                                   f"{gross - biz_irp:,} of receipts has no information return (cash, checks or unreported payers).",
                         "amount": gross - biz_irp, "citation": CITE_IRP})
    inv_irp = sum(r["amount"] for r in irp if (r["form"], r.get("box")) in (("1099-INT", "1"), ("1099-DIV", "1a")))
    inv_ret = amt(lines, "1040", "2a") + amt(lines, "1040", "2b") + amt(lines, "1040", "3b")
    if inv_irp > inv_ret:
        S("Information-return income not on the return", "Forms 1099-INT/DIV in excess of Form 1040 lines 2a, 2b, 3b", inv_irp - inv_ret,
          "IRP", "1099-INT/DIV less 1040 2a, 2b, 3b")
        findings.append({"code": "IRP_EXCEEDS_INVESTMENT_INCOME", "severity": severity(max(inv_ret, 1), inv_irp - inv_ret),
                         "title": "Interest and dividend information returns exceed the amounts reported",
                         "detail": f"Forms 1099-INT/DIV total {inv_irp:,}; Form 1040 lines 2a, 2b and 3b report {inv_ret:,}. The excess is added to sources.",
                         "amount": inv_irp - inv_ret, "citation": CITE_IRP})
    mort = sum(r["amount"] for r in irp if r["form"] == "1098")
    housing_stated = ple_used["method"] != "BLS_ESTIMATE_STATED_MEMO" and any(
        c["category"] == "Housing" for c in (iv.get("ple_stated") or {}).get("categories", []))
    if mort and not housing_stated:
        confirm.append(f"Form 1098 shows mortgage interest of {mort:,}. The BLS estimate already includes housing; where an actual amount is "
                       "on the return (Schedule A), replace the BLS share with it (IRM 4.10.4.2.3.1(3)).")

    # interview facts (reassessment), if present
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

    # records stage: bank balances and deposits, from the bank deposits analysis result (or entered in packet.records)
    rec = p.get("records") or {}
    if rec:
        bd = rec.get("bank_deposits")            # the bank-deposits-analysis result, attached by run()
        # balances the examiner entered in the packet take precedence over what the statements show
        accounts = {x["account"]: x for x in (records_from_bank_deposits(bd) if bd else [])}
        accounts.update({x["account"]: x for x in rec.get("bank_accounts", [])})
        seen = set()
        for acct in accounts.values():
            seen.add(acct["account"].split("-")[-1])
            if acct.get("begin") is None or acct.get("end") is None:
                confirm.append(f"Account {acct['account']}: beginning and ending balances are not on the statement; get them "
                               "(statement or bank) and enter them in records.bank_accounts. Not in the T.")
                continue
            d, ref = acct["end"] - acct["begin"], acct.get("source", "Bank statement")
            if d > 0:
                A("Increase in bank balance", acct["account"], d, "RECORDS", ref)
            elif d < 0:
                S("Decrease in bank balance", acct["account"], -d, "RECORDS", ref)
        for k in p.get("accounts_known", []):
            if k.get("last4") not in seen:
                confirm.append(f"{k['bank']} {k['type'].lower()} ending {k['last4']} is known but has no statements in the records; request them.")
        if bd:
            ba = bd["workpaper"].get("bank_account_analysis") or {}
            net, reported, gap = ba.get("net_deposits"), ba.get("gross_receipts_reported"), ba.get("difference")
            src_note = "bank-deposits-analysis (deposits less identified nontaxable items, against Schedule C gross receipts)"
        elif rec.get("deposits"):
            dep = rec["deposits"]
            net = dep["total"] - dep.get("nonincome", 0)
            reported = sum(x["amount"] for x in src if x["basis"] == "RETURN")
            gap, src_note = net - reported, dep.get("source", "deposits entered in the packet")
        else:
            net = None
            confirm.append("No deposits summary in the records; run the bank deposits analysis skill or enter records.deposits.")
        if net is not None:
            findings.append({"code": "DEPOSITS_EXCEED_REPORTED" if gap > 0 else "DEPOSITS_WITHIN_REPORTED",
                             "severity": severity(reported, gap),
                             "title": "Net deposits exceed reported receipts" if gap > 0 else "Net deposits are within reported receipts",
                             "detail": f"Net deposits {net:,} against {reported:,} reported; difference {gap:,}. Source: {src_note}.",
                             "amount": gap, "citation": CITE_BANK})

    s, a = sum(x["amount"] for x in src), sum(x["amount"] for x in app)
    is_mat = material(s, a)
    findings.insert(0, {"code": "CASH_T_MATERIAL_IMBALANCE" if is_mat else ("CASH_T_IMBALANCE_BELOW_THRESHOLD" if a > s else "CASH_T_BALANCES"),
                        "severity": "HIGH" if is_mat else ("MEDIUM" if a > s else "INFO"),
                        "title": STAGE_TITLE[stage] + (": applications exceed sources" if a > s else " balances"),
                        "detail": f"Sources {s:,}; applications {a:,}; difference {a - s:,} ({(a - s) / s:.0%} of sources)." if s else "No sources found.",
                        "amount": a - s, "citation": cite_t(stage)})
    if is_mat:
        hints += [{"code": "CASH_T_MATERIAL_IMBALANCE", "item": "BANK_STATEMENTS_ALL_ACCOUNTS"},
                  {"code": "CASH_T_MATERIAL_IMBALANCE", "item": "LOAN_AND_ASSET_RECORDS"}]
    if gross:
        hints += [{"code": "SCHEDULE_C", "item": "BOOKS_AND_RECORDS_SCH_C"}, {"code": "SCHEDULE_C", "item": "RECEIPTS_RECORDS"}]
    if ple_used["method"] != "STATED":
        confirm.append("Living expenses (all or in part) are a BLS estimate (all-income averages for the household size and region), not an "
                       "allowance and not proof of spending. Statistical data cannot be used to increase income to the national average "
                       "(IRM 4.10.4.5.1.3). SME to confirm the method in reference/bls_ces_ple.json.")
    confirm.append(f"Materiality (bench rule, SME to confirm): an excess of at least ${MATERIAL_DOLLARS:,} and {MATERIAL_PCT:.0%} of the base. "
                   "The IRM sets no dollar threshold: IRM 4.10.4.2.3.1(2) weighs the size of the imbalance, results over several years, "
                   "ratios and industry figures, and the imbalance relative to the tax liability.")
    wp = {"view": "T_ACCOUNT", "stage": stage, "sources": src, "applications": app, "total_sources": s, "total_applications": a,
          "difference": a - s, "material": is_mat, "household_size": hh, "region": region, "ple_estimate": ple_detail,
          "ple_used": ple_used}
    if stage == "RECORDS":
        # The skill lists what could support a reasonable indication; the examiner decides and documents it.
        wp["reasonable_indication_support"] = {
            "indicators": [f["code"] for f in findings if f["severity"] in ("HIGH", "MEDIUM")],
            "gate_7602e_recorded": p.get("gate_7602e"), "citation": CITE_7602E,
            "note": "Listed for the examiner's determination. The skill does not decide whether a reasonable indication exists."}
        if p.get("gate_7602e") is None:
            confirm.append("The T-account is a screening tool and does not itself trigger IRC 7602(e) (IRM 4.10.4.2.3.1(7)). Before any "
                           "formal indirect method (IRM 4.10.4.5), document the reasonable indication of unreported income; none is recorded.")
    if compare_cfs:
        cmp_ = cfs_comparison(p, hh, year)
        cmp_["bls_estimate_annual"] = ple_amt
        cmp_["difference_bls_less_cfs"] = ple_amt - cmp_["annual_total"]
        wp["comparison_collection_standards"] = cmp_
    return wp, findings, confirm, hints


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


def records_from_bank_deposits(bd):
    """Beginning and ending balance per account from the bank deposits analysis. Only balances printed on the statement
    are used: a transaction extract may not hold every withdrawal, so deposits less withdrawals is not a balance change."""
    out = []
    files = {f["account"]: f for f in bd["workpaper"].get("files", [])}
    for acct in sorted({t["account"] for t in bd["workpaper"].get("transactions", [])} | set(files)):
        f = files.get(acct, {})
        has = f.get("beginning_balance") is not None and f.get("ending_balance") is not None
        out.append({"account": acct,
                    "begin": round(f["beginning_balance"]) if has else None, "end": round(f["ending_balance"]) if has else None,
                    "source": f"{f.get('file', 'statement')}: " + (("stated balances" + ("" if f.get("rolls_forward", True)
                              else " (transactions do not roll forward)")) if has else "no stated balances")})
    return out


def resolve_stage(p, stage=None):
    """None/AUTO: the furthest stage the packet supports. PRELIMINARY is accepted as an alias of PRE_CONTACT.
    Later-stage data is removed so each stage is reproducible from the same packet."""
    if stage in (None, "AUTO"):
        stage = "RECORDS" if p.get("records") else ("REASSESSED" if p.get("interview") else "PRE_CONTACT")
    stage = "PRE_CONTACT" if stage == "PRELIMINARY" else stage
    if stage not in STAGES:
        raise ValueError(f"Unknown stage {stage}; use one of {', '.join(STAGES)}")
    if stage == "PRE_CONTACT":
        p["interview"], p["records"] = None, None
    elif stage == "REASSESSED":
        p["records"] = None
    return stage


def package_info(p, stage, confirm, as_of=None):
    """Who prepared this version and how current the augmentation data is. Data is refreshed every REFRESH_DAYS, on demand,
    or when an account event posts (the case subscribes to account events); a later event means a refresh is pending."""
    from datetime import date, timedelta
    aug = p.get("augmentation") or {}
    pulled = aug.get("data_as_of")
    run_date = date.fromisoformat(as_of) if as_of else date.today()
    assigned = (p.get("case") or {}).get("assigned_date") or (p.get("case") or {}).get("opened_date")
    info = {"prepared_by": "SYSTEM" if stage == "PRE_CONTACT" else "SYSTEM_WITH_TAXPAYER_FACTS",
            "review_status": aug.get("review_status", "PENDING_EXAMINER_REVIEW"),
            "data_as_of": pulled, "run_date": run_date.isoformat(), "case_assigned": assigned, "sources": aug.get("sources", [])}
    if not pulled:
        confirm.insert(0, "Augmentation date (data_as_of) is not in the packet; confirm the information returns are current.")
    else:
        age = (run_date - date.fromisoformat(pulled)).days
        info.update(data_age_days=age, refresh_due=(date.fromisoformat(pulled) + timedelta(days=REFRESH_DAYS)).isoformat())
        pending = [e for e in aug.get("account_events", []) if e.get("date", "") > pulled]
        info["events_since_refresh"] = pending
        if pending:
            confirm.insert(0, f"{len(pending)} account event(s) posted after the data was pulled on {pulled} "
                              f"({'; '.join(e.get('type', 'event') + ' ' + e['date'] for e in pending)}); refresh before relying on it.")
        if age > REFRESH_DAYS:
            confirm.insert(0, f"Augmentation data is {age} days old (pulled {pulled}); it is refreshed every {REFRESH_DAYS} days or on demand. "
                              "Refresh before relying on it.")
    if stage == "PRE_CONTACT":
        confirm.insert(0, "System-prepared at case assignment. The examiner reviews, adopts or revises, and keeps the original and any "
                          "modified version in the workpapers (IRM 4.10.4.2.3.1(10)).")
    return info


def run(case_dir, stage=None, compare_cfs=None, bank_deposits=None, as_of=None):
    """stage: None = the furthest stage the inputs support; or PRE_CONTACT, REASSESSED, RECORDS (PRELIMINARY = PRE_CONTACT).
    compare_cfs: True/False shows or hides the Collection Financial Standards comparison; None = packet case.show_cfs_comparison.
    bank_deposits: the bank-deposits-analysis result (dict or path to its JSON) for the RECORDS stage.
    as_of: run date (YYYY-MM-DD) for the data-freshness check; default today."""
    p = json.loads((Path(case_dir) / "packet.json").read_text())
    if bank_deposits is not None:
        bd = bank_deposits if isinstance(bank_deposits, dict) else json.loads(Path(bank_deposits).read_text())
        p["records"] = dict(p.get("records") or {}, bank_deposits=bd)
    if compare_cfs is None:
        compare_cfs = bool(p.get("case", {}).get("show_cfs_comparison", False))
    stage = resolve_stage(p, stage)
    form = p["return"]["form"]
    if form == "1040":
        wp, findings, confirm, hints = cash_t_1040(p, compare_cfs, stage)
    elif form == "1120":
        wp, findings, confirm, hints = cash_t_1120(p)
    else:
        raise ValueError(f"Form {form} not supported yet")
    package = package_info(p, stage, confirm, as_of)
    return {"skill": "preliminary-cash-t", "case_id": p["case_id"], "org": p.get("case", {}).get("org"), "form": form,
            "tax_period": p["return"]["tax_period"], "status": "COMPLETE", "stage": stage, "package": package,
            "summary": findings[0]["title"] if findings else "No findings",
            "findings": findings, "workpaper": wp, "items_to_confirm": confirm, "idr_hints": hints,
            "citations": [CITE_PRECONTACT, CITE_PROBES] + ([CITE_FSA, CITE_PLE] if form == "1040" else [])
                         + ([CITE_BANK, CITE_7602E] if stage == "RECORDS" and form == "1040" else [])}


def stages_available(case_dir, bank_deposits=None):
    p = json.loads((Path(case_dir) / "packet.json").read_text())
    if bank_deposits is not None:
        p["records"] = dict(p.get("records") or {}, bank_deposits=True)
    return list(STAGES[:STAGES.index(resolve_stage(p, None)) + 1])


if __name__ == "__main__":
    args = sys.argv[1:]
    case_dir, cfs = args[0], (True if "--compare-cfs" in args else None)
    bd = args[args.index("--bank-deposits") + 1] if "--bank-deposits" in args else None
    asof = args[args.index("--as-of") + 1] if "--as-of" in args else None
    if "--all-stages" in args:   # one file per stage the inputs support, e.g. at assignment and after each pass
        for st in stages_available(case_dir, bd):
            f = Path(case_dir) / f"cash_t_{st}.json"
            f.write_text(json.dumps(run(case_dir, st, cfs, bd, asof), indent=2))
            print(f)
    else:
        st = "PRE_CONTACT" if "--preliminary" in args else (args[args.index("--stage") + 1] if "--stage" in args else None)
        out = run(case_dir, st, cfs, bd, asof)
        if "--out" in args:
            Path(args[args.index("--out") + 1]).write_text(json.dumps(out, indent=2))
        else:
            print(json.dumps(out, indent=2))
```
