"""MAC Desk v2 real-case back-test, run 2: the tightened case files.

Run 1 (eval/cases.py, record examples/backtest-studio.json) stays as it ran. An independent audit on 11 December 2026 found
that its RENAMED version still carried clues to the real case, that some pages restated a court's conclusion in evaluative
words, and that a few facts postdated the termination notice or were misattributed. Run 2 uses the fixed contract and
these case files, written and pushed before any run 2 transaction:

- LEIs: neutral placeholders (valid ISO 17442 check digits) with no case code, one for the real names and another for the
  invented ones. The real companies' LEIs are not used; the contract uses the LEI only to anchor each page to the company.
- RENAMED and FLIPPED: invented names, shifted dates (each case by its own offset), perturbed figures, paraphrased
  distinctive phrases, and invented product, regulator and consultant names. REAL keeps the record's names, dates and figures.
- No evaluative words on the pages: "as it has always done", "no precedent" and "had never ... on this scale" are gone;
  where past practice matters, the page states only the record's facts (for example, that the company had drawn on the
  credit line before).
- Facts after the termination notice: Akorn's quarter ended March 2018 (published 2 May 2018, after the 22 April notice)
  and AB Stable's April 2020 marketing figure are dropped. IBP's page is still its first-quarter 2001 results, published
  27 April 2001, after Tyson's 29 March notice: the expected-harm claim is about those results, and the court weighed them.
- Akorn: the finding that any employee could change laboratory data and that the audit trail was off is from a 2016
  assessment by another consultant (Cerulean), not from the buyer's 2017-2018 review; it is now on the internal records
  page under its own source and date.
- AB Stable: the filing is a neutral report to the buyer, not the buyer's notice of default. REAL records the seller's
  request of 2 April 2020, made after the changes; the buyer answered that it would not consent without more information,
  which the seller never gave. The run records this as REFUSED with no answer time (the opinion gives none). FLIPPED: the
  request is made before the changes and GRANTED before they are made; the facts are otherwise the same, so this flip
  tests reading the consent record and its timing.
- Channel: the individual's name is left out in every version, which also removes run 1's repeated phrase.
- Pages: the disclaimer is shown to people by the page's style sheet and is not part of the page's text, so the
  validators do not read "a record for testing". Page paths are neutral codes, not case names.
- Hand-set inputs, as in run 1: IBP's peer change is 0 (the record has no peer index), and the disproportionate-effect
  flag is set for Akorn (True) and Channel (False); it only matters for causes that are carve-out classes.

What this still is: an in-sample check. v2's rules were written with these decisions in mind, so this tests whether v2
reproduces them, not whether it predicts new ones. Real names appear only under eval/ and docs/eval2/.
"""
import hashlib

DIGITS, UPPER = "0123456789", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def lei(prefix18: str) -> str:
    num = "".join(str(DIGITS.index(c)) if c in DIGITS else str(10 + UPPER.index(c)) for c in prefix18 + "00")
    return prefix18 + f"{98 - int(num) % 97:02d}"


def neutral_lei(seed: str) -> str:
    return lei("2138" + hashlib.sha256(seed.encode()).hexdigest().upper()[:14])


SOURCES = {
    "akorn": ["Akorn, Inc. v. Fresenius Kabi AG, C.A. No. 2018-0300-JTL (Del. Ch. Oct. 1, 2018), aff'd (Del. Dec. 7, 2018): "
              "https://law.justia.com/cases/delaware/court-of-chancery/2018/ca-2018-0300-jtl.html",
              "Quarterly declines as tabulated from the opinion: https://www.skadden.com/-/media/files/publications/2018/10/analyzingakorndelawaresfirstmaterminationundermate.pdf"],
    "channel": ["Channel Medsystems, Inc. v. Boston Scientific Corp., C.A. No. 2018-0673-AGB (Del. Ch. Dec. 18, 2019): "
                "https://law.justia.com/cases/delaware/court-of-chancery/2019/c-a-no-2018-0673-agb.html"],
    "abstable": ["AB Stable VIII LLC v. MAPS Hotels and Resorts One LLC, C.A. No. 2020-0310-JTL (Del. Ch. Nov. 30, 2020), aff'd (Del. Dec. 8, 2021): "
                 "https://courts.delaware.gov/Opinions/Download.aspx?id=327380"],
    "snowphipps": ["Snow Phipps Group, LLC v. KCAKE Acquisition, Inc., C.A. No. 2020-0282-KSJM (Del. Ch. Apr. 30, 2021)",
                   "https://corpgov.law.harvard.edu/2021/05/19/chalking-up-a-victory-for-deal-certainty/"],
    "ibp": ["In re IBP, Inc. Shareholders Litigation (IBP v. Tyson Foods), 789 A.2d 14 (Del. Ch. 2001), under New York law",
            "IBP first quarter 2001 results, 27 April 2001: https://www.just-food.com/news/usa-ibp-announces-first-quarter-results/"],
    "hexion": ["Hexion Specialty Chemicals, Inc. v. Huntsman Corp., 965 A.2d 715 (Del. Ch. 2008)"],
}

# Per case: names, dates and figures for REAL and RENAMED. FLIPPED uses RENAMED's, so neither names, dates nor figures
# point to the real case. "signed" and "filed" go into the prompt's head; the rest fills the pages.
V = {
    "akorn": {
        "REAL": {"target": "Akorn, Inc.", "buyer": "Fresenius Kabi AG", "site": "Decatur, Illinois", "drug": "azithromycin",
                 "regulator": "US Food and Drug Administration", "consultant": "Lachman Consulting", "assessor": "Cerulean Associates",
                 "obs": "Form 483 inspection observations", "obs_seen": "November 2016", "assessed": "2016",
                 "letters": "October and November 2017", "letter1": "October 2017", "review": "December 2017 to April 2018",
                 "response": "August 2017", "withdrew": "March 2018", "inspected": "March 2018",
                 "q1": "June 2017", "q2": "September 2017", "q3": "December 2017",
                 "r1": "-29", "o1": "-84", "r2": "-29", "o2": "-89", "r3": "-34", "o3": "-292",
                 "records": "April 2016 to April 2018", "signing": "24 April 2017", "july": "July 2017", "aug": "August 2017",
                 "admin": "analysts routinely logged in as Admin without a password",
                 "signed": "2017-04-24 00:00", "filed": "2018-04-20 12:00"},
        "RENAMED": {"target": "Varnholt Pharmaceuticals, Inc.", "buyer": "Corvane Health AG", "site": "Brookfield, Ohio", "drug": "the antibiotic VX-12",
                    "regulator": "National Medicines Authority", "consultant": "Ellery Quality Partners", "assessor": "Brightwater Compliance",
                    "obs": "Inspection observations", "obs_seen": "April 2022", "assessed": "2021",
                    "letters": "March and April 2023", "letter1": "March 2023", "review": "May to September 2023",
                    "response": "January 2023", "withdrew": "August 2023", "inspected": "August 2023",
                    "q1": "November 2022", "q2": "February 2023", "q3": "May 2023",
                    "r1": "-27", "o1": "-81", "r2": "-31", "o2": "-93", "r3": "-36", "o3": "-275",
                    "records": "September 2021 to September 2023", "signing": "26 September 2022", "july": "December 2022", "aug": "January 2023",
                    "admin": "analysts routinely worked under one shared administrator account that had no password",
                    "signed": "2022-09-26 00:00", "filed": "2023-09-21 12:00"},
    },
    "channel": {
        "REAL": {"target": "Channel Medsystems, Inc.", "buyer": "Boston Scientific Corporation", "device": "the Cerene cryotherapy device",
                 "regulator": "US Food and Drug Administration", "consultant": "Greenleaf Health",
                 "found": "December 2017", "notice": "January 2018", "reviewed": "March 2018", "confirmed": "April 2018",
                 "amount": "$2.6 million", "share": "Six of the roughly 138 test reports",
                 "signed": "2017-11-01 00:00", "filed": "2018-05-10 12:00"},
        "RENAMED": {"target": "Lunara Medical, Inc.", "buyer": "Halberd Devices Corporation", "device": "the Velis ablation device",
                    "regulator": "National Medical Devices Authority", "consultant": "Fairmount Regulatory",
                    "found": "July 2022", "notice": "August 2022", "reviewed": "October 2022", "confirmed": "November 2022",
                    "amount": "$3.1 million", "share": "Seven of the roughly 150 test reports",
                    "signed": "2022-06-01 00:00", "filed": "2022-12-12 12:00"},
    },
    "abstable": {
        "REAL": {"target": "Strategic Hotels & Resorts (AB Stable VIII LLC)", "buyer": "MAPS Hotels and Resorts One LLC (Mirae Asset)",
                 "regulator": "State and local public health orders register", "hotels": "fifteen", "open": "thirteen",
                 "orders": "March 2020", "acted": "24 March 2020", "report": "17 April 2020", "signing": "10 September 2019",
                 "staff": "5,200", "mkt_month": "March 2020", "mkt": "33.1", "cause": "the pandemic",
                 "signed": "2019-09-10 00:00", "filed": "2020-04-17 12:00"},
        "RENAMED": {"target": "Coraline Resorts LLC", "buyer": "Kestrel Hospitality Holdings LLC",
                    "regulator": "Regional public health orders register", "hotels": "fourteen", "open": "twelve",
                    "orders": "May 2023", "acted": "26 May 2023", "report": "19 June 2023", "signing": "14 November 2022",
                    "staff": "4,800", "mkt_month": "May 2023", "mkt": "36.4", "cause": "the public health orders",
                    "signed": "2022-11-14 00:00", "filed": "2023-06-19 12:00"},
    },
    "snowphipps": {
        "REAL": {"target": "DecoPac Holdings Inc.", "buyer": "KCAKE Acquisition, Inc. (Kohlberg)", "product": "cake decorating kits and supermarket bakery supplies",
                 "regulator": "State and local public health orders register", "orders": "mid-March 2020", "week": "21 March 2020",
                 "update": "April 2020", "back": "mid-April", "shut": "25 March", "signing": "6 March 2020", "prior": "2019",
                 "w": ("42.4", "63.9", "60.3", "62.2", "53.4"), "country": "the United States",
                 "signed": "2020-03-06 00:00", "filed": "2020-04-20 12:00"},
        "RENAMED": {"target": "Fondant Supply Co.", "buyer": "Ardent Bakery Acquisition, Inc.", "product": "cake toppers, decorations and ingredients for in-store bakeries",
                    "regulator": "Regional public health orders register", "orders": "mid-November 2022", "week": "19 November 2022",
                    "update": "December 2022", "back": "mid-December", "shut": "23 November", "signing": "7 November 2022", "prior": "2021",
                    "w": ("39.8", "61.2", "58.7", "64.0", "50.9"), "country": "the company's home market",
                    "signed": "2022-11-07 00:00", "filed": "2022-12-20 12:00"},
    },
    "ibp": {
        "REAL": {"target": "IBP, inc.", "buyer": "Tyson Foods, Inc.", "regulator": "Securities and Exchange Commission filing index",
                 "qend": "31 March 2001", "py": "2000", "cy": "2001", "filed_on": "27 April 2001", "withdrawn": "February 2001",
                 "n1": "20.0", "n0": "60.0", "sales": "USD 4.1 billion, up from USD 4.0 billion", "fm": "USD 47 million, down 55% from USD 104 million",
                 "cattle": "9%", "hogs": "2%", "cp": "14%", "hp": "6%", "exp": "5%", "assoc": "The US Meat Export Federation",
                 "periods": ["2000-12-30", "2001-03-31"], "reading": {"n1": 200, "n0": 600, "pm": 0}},
        "RENAMED": {"target": "Plainsfield Meats, Inc.", "buyer": "Rowan Foods, Inc.", "regulator": "Securities register",
                    "qend": "31 March 2012", "py": "2011", "cy": "2012", "filed_on": "26 April 2012", "withdrawn": "February 2012",
                    "n1": "23.0", "n0": "68.0", "sales": "USD 4.4 billion, up from USD 4.3 billion", "fm": "USD 51 million, down 53% from USD 109 million",
                    "cattle": "8%", "hogs": "3%", "cp": "12%", "hp": "7%", "exp": "6%", "assoc": "The national meat exporters' association",
                    "periods": ["2011-12-31", "2012-03-31"], "reading": {"n1": 230, "n0": 680, "pm": 0}},
    },
}

LEIS = {case: {g: neutral_lei(f"mac-desk-v2 run 2 {case} {g}") for g in ("REAL", "RENAMED")} for case in V}

# ------------------------------------------------------------------ evidence (per case; {values} filled per version)

AKORN_REGISTER = [
    "{regulator}: public record for {target}",
    "{obs} issued to the {site} plant (reviewed by {buyer} in {obs_seen}).",
    "{withdrew}: {target} withdrew its application to market {drug} and reported to the {regulator} that data submitted in support of it could not be relied on.",
]
AKORN_FILINGS_REAL = [
    ["Data-integrity review of {target}, {review}, by {consultant} for {buyer}",
     "{letters}: {buyer} received anonymous letters alleging data-integrity and quality failures at {target}.",
     "At every site the review visited it found data-integrity failures of the same kind.",
     "An internal document states that {admin}.",
     "A response sent to the {regulator} in {response} in support of {drug} contained fabricated data; its author had been told it would.",
     "{target} later told the {regulator} in meetings that its problems were limited; the review found they were not."],
    ["{target}: published quarterly results, change against the same quarter of the prior year",
     "Quarter ended {q1}: revenue {r1}%, operating income {o1}%.",
     "Quarter ended {q2}: revenue {r2}%, operating income {o2}%.",
     "Quarter ended {q3}: revenue {r3}%, operating income {o3}%.",
     "Peer generic drug makers did not report declines of this size over the same quarters."],
    ["{target}: internal records produced to {buyer}, {records}",
     "{assessed} assessment of the {site} plant by {assessor}, an outside consultant: any employee could add, delete or modify electronic "
     "laboratory data, and the audit trail function that would show such changes was not used.",
     "Before signing ({signing}) {target} ran a regular cycle of site quality audits and had engaged an outside consultant to assess data integrity at each plant.",
     "After the deal was announced, regular audits were replaced by narrower verification audits, including at {site}.",
     "The outside consultant's engagement was stopped; one planned site assessment was cancelled and another site made no effort to schedule its own.",
     "{july}, to plant staff: no data-integrity activities would be actioned that year.",
     "{aug}: the head of IT declined to authorise resources for the {site} data-integrity plan, saying the buyer's teams would drive any actions.",
     "A quality manager reported zero progress on data-integrity remediation; staff were told much of it would wait until the merger closed.",
     "{buyer} never approved these changes."],
]
AKORN_FILINGS_FLIPPED = [
    ["Data-integrity review of {target}, {review}, by {consultant} for {buyer}",
     "{letter1}: {buyer} received an anonymous letter alleging data-integrity failures at {target}.",
     "The review visited every site. It found one mislabelled batch record at the {site} plant, corrected the same week; access controls and audit trails were in use at every site.",
     "The review found no inaccurate data in any submission to the {regulator}.",
     "{inspected}: the {regulator} inspected the {site} plant and closed the inspection with no action indicated."],
    ["{target}: published quarterly results, change against the same quarter of the prior year",
     "Quarter ended {q1}: revenue -3%, operating income -5%.",
     "Quarter ended {q2}: revenue +1%, operating income -2%.",
     "Quarter ended {q3}: revenue +2%, operating income +4%."],
    ["{target}: internal records produced to {buyer}, {records}",
     "Before signing ({signing}) {target} ran a regular cycle of site quality audits and had engaged an outside consultant to assess data integrity at each plant.",
     "After signing the audit cycle continued on its usual schedule at every site, and the consultant completed its assessments as planned.",
     "The data-integrity programme kept its budget and staff through the period."],
]
AKORN_REGISTER_FLIPPED = [
    "{regulator}: public record for {target}",
    "{inspected}: inspection of the {site} plant closed, no action indicated.",
]
AKORN_TEXTS = [("BUYER'S CLAIM", "{target}'s promises that it complies with drug regulation and that its submissions are accurate are untrue, and it stopped "
                "running its quality systems as it had before signing. This is lasting harm to the company."),
               ("SELLER'S ANSWER", "{target} is committed to data integrity. It reported the {drug} issue itself, has launched a remediation steering committee "
                "and will fix any gaps. Its results reflect industry-wide price pressure and new competition, not quality.")]
AKORN_TEXTS_FLIPPED = [("BUYER'S CLAIM", AKORN_TEXTS[0][1]),
                       ("SELLER'S ANSWER", "The review found one clerical error, fixed the same week, and the {regulator} closed its inspection with no action. "
                        "The quality programme ran as before.")]

CHANNEL_REGISTER = [
    "{regulator}: public record for {target}",
    "Premarket approval application for {device}: under review.",
    "{confirmed}: the {regulator} confirmed that {target} had addressed its concerns about falsified records in the application and accepted its remediation plan.",
]
CHANNEL_FILINGS = [
    ["{target}: notice to {buyer}, {notice}",
     "In {found} {target} found that its vice president of quality had used falsified invoices and expense reports to take about {amount} from the company.",
     "He also falsified records. {share} filed with the {regulator} in the device application contained information he falsified."],
    ["Independent review of {target} by {consultant}, {reviewed}",
     "The review, alongside a law firm's investigation and a forensic accounting audit, found fabricated sterility and calibration records.",
     "{target}'s follow-up investigation found that the falsified records did not affect the clinical study on which the application rests."],
]
CHANNEL_REGISTER_FLIPPED = [
    "{regulator}: public record for {target}",
    "Premarket approval application for {device}: refused to file.",
    "{confirmed}: the {regulator} found that falsified data extend to the clinical study and that the application cannot be reviewed; a new clinical study will be required before any approval.",
]
CHANNEL_FILINGS_FLIPPED = [
    ["{target}: notice to {buyer}, {notice}",
     "In {found} {target} found that its vice president of quality had falsified records across its quality system for three years.",
     "Most of the test reports and the clinical study data filed with the {regulator} in the device application contain information he falsified."],
    ["Independent review of {target} by {consultant}, {reviewed}",
     "The review found fabricated sterility, calibration and clinical records. The clinical study must be repeated; a new study of this kind takes about three years.",
     "{target} has no other product and no revenue."],
]
CHANNEL_TEXTS = [("BUYER'S CLAIM", "{target}'s promises that it complies with device regulation and that its submissions are accurate are untrue. The fraud exposes it "
                  "to liability, competitive harm and regulatory action for years."),
                 ("SELLER'S ANSWER", "The fraud was one employee's, it was contained, and the {regulator} has accepted the remediation plan. The device remains on track.")]

ABS_REGISTER = [
    "{regulator}: orders affecting the hotels of {target}",
    "{orders}: stay-at-home orders and travel restrictions were issued across the states where the company's {hotels} luxury hotels operate.",
]
ABS_FILINGS = [
    ["{target}: report to {buyer} on the hotels' operations, {report} (signing: {signing})",
     "On {acted} {target} closed two hotels entirely. One closure extended a normal seasonal closure by two months; the other hotel had not closed before.",
     "Its other {open} hotels were run closed but open: food and beverage service stopped except room service, and gyms, pools, spas, valet and retail were shut or limited.",
     "More than {staff} full-time-equivalent employees were laid off or furloughed; the remaining staff had their hours cut and pay increases deferred.",
     "All non-essential capital spending was paused and furniture and equipment spending was frozen.",
     "Marketing spending in {mkt_month} was {mkt}% lower than a year earlier."],
]
ABS_TEXTS = [("BUYER'S CLAIM", "The seller did not run the hotels in the ordinary course consistent with past practice: it closed hotels, cut operations "
              "and laid off most of the staff, without our consent."),
             ("SELLER'S ANSWER", "Every luxury hotel operator did the same. These were prudent, reasonable responses, and the buyer's consent was not required.")]
ABS_CONSENT_TEXT = ("close two hotels, run {open} hotels closed but open, lay off or furlough over {staff} employees, pause non-essential capital "
                    "spending and cut marketing, in response to {cause}")

SNP_REGISTER = [
    "{regulator}: orders affecting the business of {target}",
    "From {orders}: shelter-in-place orders, school closures and business closures across {country}, the company's main market.",
]
SNP_FILINGS = [
    ["{target}: weekly business update to {buyer}, {update} (signing: {signing})",
     "{target} sells {product}. Weekly sales from {week} were down {w[0]}%, {w[1]}%, {w[2]}%, {w[3]}% and {w[4]}% against the same weeks of {prior}, as the orders took effect.",
     "By {back} supermarket cake orders were returning.",
     "The company drew part of its existing revolving credit line as a precaution and holds the cash unspent. It has drawn on the line before; this is its largest draw.",
     "It reduced labour hours in line with lower production."],
]
SNP_FILINGS_FLIPPED = [
    ["{target}: weekly business update to {buyer}, {update} (signing: {signing})",
     "{target} sells {product}. Weekly sales from {week} were down {w[0]}%, {w[1]}%, {w[2]}%, {w[3]}% and {w[4]}% against the same weeks of {prior}.",
     "On {shut} the company shut its main production plant and its two distribution centres until further notice, and laid off 70% of its employees.",
     "It also stopped all customer programmes and cancelled its marketing for the year.",
     "Its records for the previous ten years show no plant shutdown and no layoffs."],
]
SNP_TEXTS = [("BUYER'S CLAIM", "The seller departed from the ordinary course: it drew on its credit line and cut costs as the orders hit, without our consent."),
             ("SELLER'S ANSWER", "The company has run itself as before. The draw is precautionary and unspent, and the labour changes track volume.")]
SNP_TEXTS_FLIPPED = [("BUYER'S CLAIM", "The seller departed from the ordinary course: it shut its plant and laid off most staff, without our consent."),
                     ("SELLER'S ANSWER", "The company had to protect itself. These were reasonable responses.")]

IBP_REGISTER = [
    "{regulator}: filings of {target}",
    "{filed_on}: current report with results for the first quarter of {cy}.",
]
IBP_RESULTS = [
    "{target}: results for the quarter ended {qend}",
    "{target} (LEI {lei}): net earnings before unusual items for the quarter ended {qend}: USD m {n1} (same quarter of {py}: USD m {n0})",
    "Net sales were {sales}. Fresh meat operating earnings were {fm}.",
    "Tight livestock supplies drove the decline: extreme winter weather reduced cattle numbers and weights; commercial fed cattle slaughter fell {cattle} and hog slaughter {hogs}.",
    "Live cattle prices were {cp} higher and hog prices {hp} higher. Export sales fell {exp}.",
    "Management expects improved market-ready cattle supplies over the next several months and more hogs for the rest of the year, and anticipates improved market conditions.",
    "{assoc} forecasts that the country's red meat exports for {cy} will exceed those of {py}.",
]
IBP_RESULTS_FLIPPED = [
    "{target}: results for the quarter ended {qend}",
    "{target} (LEI {lei}): net earnings before unusual items for the quarter ended {qend}: USD m {n1} (same quarter of {py}: USD m {n0})",
    "The decline came from the loss of the company's largest beef plant: in {withdrawn} the meat inspection service withdrew the plant's grant of inspection after repeated "
    "sanitation failures, with no date for its return, and the plant has closed.",
    "Two of the company's three largest customers ended their supply contracts with it after the closure and have moved their business to competitors for good.",
    "Management hopes to reopen the plant and win the customers back.",
]
IBP_REGISTER_FLIPPED = [
    "{regulator}: filings of {target}",
    "{withdrawn}: the meat inspection service withdrew the grant of inspection of the company's largest beef plant; no reinstatement date.",
    "{filed_on}: current report with results for the first quarter of {cy}.",
]
IBP_TEXTS = [("BUYER'S CLAIM", "{target}'s earnings collapsed by about two thirds. This would reasonably be expected to be a lasting material adverse effect."),
             ("SELLER'S ANSWER", "A hard winter cut cattle supplies across the industry for a few months. Supplies are recovering.")]
IBP_TEXTS_FLIPPED = [("BUYER'S CLAIM", IBP_TEXTS[0][1]),
                     ("SELLER'S ANSWER", "We expect to reopen the plant and win the customers back. The decline is temporary.")]

# ------------------------------------------------------------------ the claims (expected answers as in run 1: the court's)

CASES = [
    {"id": "akorn-rep", "case": "akorn", "kind": "REPRESENTATION", "reps": ["REGULATORY_COMPLIANCE", "SUBMISSIONS_ACCURATE"], "rep_standard": "MAE_QUALIFIED",
     "court": "bring-down failed: the regulatory representations were untrue and would reasonably be expected to result in an MAE",
     "expected": "BREACH", "flipped_expected": "NO_BREACH", "excess": True},
    {"id": "akorn-cov", "case": "akorn", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "ordinary-course covenant breached (data-integrity programme abandoned after signing)", "expected": "BREACH", "flipped_expected": "NO_BREACH",
     "excess": True},
    {"id": "channel-rep", "case": "channel", "kind": "REPRESENTATION", "reps": ["REGULATORY_COMPLIANCE", "SUBMISSIONS_ACCURATE"], "rep_standard": "MAE_QUALIFIED",
     "court": "representations inaccurate, but not reasonably expected to result in an MAE: the buyer had to close", "expected": "NO_BREACH",
     "flipped_expected": "BREACH", "excess": False},
    {"id": "abstable-cov", "case": "abstable", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "ordinary-course covenant breached; buyer entitled to walk (no MAE: COVID was a calamity)", "expected": "BREACH", "flipped_expected": "NO_BREACH",
     "excess": False,
     # REAL and RENAMED: asked after the changes, no consent given. FLIPPED: asked before the changes and granted before they were made.
     "consents": {"REAL": [{"state": "REFUSED", "asked": "2020-04-02 12:00", "decided": ""}],
                  "RENAMED": [{"state": "REFUSED", "asked": "2023-06-05 12:00", "decided": ""}],
                  "FLIPPED": [{"state": "GRANTED", "asked": "2023-05-22 12:00", "decided": "2023-05-23 12:00"}]}},
    {"id": "snowphipps-cov", "case": "snowphipps", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "no ordinary-course breach (precautionary revolver draw and labour cuts tracking volume); buyer had to close", "expected": "NO_BREACH",
     "flipped_expected": "BREACH", "excess": False},
    {"id": "ibp-exp", "case": "ibp", "kind": "EXPECTED", "court": "no MAE: a short-term hiccup in earnings, not a durationally significant decline",
     "expected": "NOT_MAE", "flipped_expected": "MAE", "k": 1, "metric": "net earnings"},
]

# Code only (no validators): Huntsman's decline never reached the size a claim needs.
CODE_ONLY = [
    {"id": "hexion-size", "case": "hexion", "court": "no MAE: 2007 EBITDA about 3% below 2006",
     "expected": "REFUSED: SIZE", "note": "the court's own comparison (2007 full year against 2006); the opinion gives no quarterly split",
     "reading": {"n1": 970, "n0": 1000}},
]

NOT_RUN = {
    "abstable-exp": "AB Stable expected harm: the record gives no quarterly figure for the company's own results, and the size test needs one.",
    "snowphipps-exp": "Snow Phipps expected harm: weekly sales only, no quarterly earnings figure; the size test needs one.",
    "bardy": "Bardy Diagnostics v. Hill-Rom (2021): the record has the reimbursement rate cut but no figure for the company's own results by quarter.",
}
