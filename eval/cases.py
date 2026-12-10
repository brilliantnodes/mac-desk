"""MAC Desk v2 real-case back-test: the case files.

Each case is a closing condition a Delaware court decided. The evidence pages restate facts the court found existed
before the buyer's termination notice (or, for IBP, the results the court weighed), with the sources listed in
SOURCES. Every case is run in three versions:

- REAL: the real names and facts;
- RENAMED: the same facts with invented names (a memorisation check: the verdict must not depend on knowing the case);
- FLIPPED: the decisive facts reversed, so the right verdict flips (a check that the facts, not the names, decide).

Terms, pages and expected verdicts are fixed here before any Studio run; tools/backtest.py records the sha256 of this
file and of every page in the result. Real names appear only under eval/ and docs/eval/.

LEIs: the real companies' LEIs are not used. Each case gets a placeholder with valid ISO 17442 check digits, because the
contract only uses the LEI to anchor every page to the company.
"""

DIGITS, UPPER = "0123456789", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def lei(prefix18: str) -> str:
    num = "".join(str(DIGITS.index(c)) if c in DIGITS else str(10 + UPPER.index(c)) for c in prefix18 + "00")
    return prefix18 + f"{98 - int(num) % 97:02d}"


SOURCES = {
    "akorn": ["Akorn, Inc. v. Fresenius Kabi AG, C.A. No. 2018-0300-JTL (Del. Ch. Oct. 1, 2018), aff'd (Del. Dec. 7, 2018): "
              "https://law.justia.com/cases/delaware/court-of-chancery/2018/ca-2018-0300-jtl.html",
              "Quarterly declines as tabulated from the opinion: https://www.skadden.com/-/media/files/publications/2018/10/analyzingakorndelawaresfirstmaterminationundermate.pdf"],
    "channel": ["Channel Medsystems, Inc. v. Boston Scientific Corp., C.A. No. 2018-0673-AGB (Del. Ch. Dec. 18, 2019)",
                "https://natlawreview.com/article/court-chancery-orders-specific-performance-merger-agreement-finding-fraud-contained",
                "https://www.medtechdive.com/news/delaware-court-deals-blow-to-boston-scientific-in-channel-medsystems-lawsui/569430/"],
    "abstable": ["AB Stable VIII LLC v. MAPS Hotels and Resorts One LLC, C.A. No. 2020-0310-JTL (Del. Ch. Nov. 30, 2020), aff'd (Del. Dec. 8, 2021): "
                 "https://courts.delaware.gov/Opinions/Download.aspx?id=327380",
                 "https://corpgov.law.harvard.edu/2020/12/23/first-covid-19-ma-decision/"],
    "snowphipps": ["Snow Phipps Group, LLC v. KCAKE Acquisition, Inc., C.A. No. 2020-0282-KSJM (Del. Ch. Apr. 30, 2021)",
                   "https://pillsburylaw.com/en/news-and-insights/snow-phipps-mae-covid-19.html",
                   "https://corpgov.law.harvard.edu/2021/05/19/chalking-up-a-victory-for-deal-certainty/"],
    "ibp": ["In re IBP, Inc. Shareholders Litigation (IBP v. Tyson Foods), 789 A.2d 14 (Del. Ch. 2001)",
            "IBP first quarter 2001 results, 27 April 2001: https://www.just-food.com/news/usa-ibp-announces-first-quarter-results/"],
    "hexion": ["Hexion Specialty Chemicals, Inc. v. Huntsman Corp., 965 A.2d 715 (Del. Ch. 2008)",
               "https://www.kirkland.com/-/media/publications/ma-update/2008/12/ma-update-delaware-case-addresses-material-adverse/3d18ce4921903c3a558914490c32a71c.pdf"],
}

# Names per version: REAL and RENAMED. FLIPPED uses the RENAMED names, so a flipped verdict cannot come from memory.
NAMES = {
    "akorn": {"REAL": {"target": "Akorn, Inc.", "buyer": "Fresenius Kabi AG", "site": "Decatur, Illinois", "drug": "azithromycin",
                       "regulator": "US Food and Drug Administration", "consultant": "Lachman Consulting"},
              "RENAMED": {"target": "Varnholt Pharmaceuticals, Inc.", "buyer": "Corvane Health AG", "site": "Brookfield, Ohio", "drug": "the antibiotic VX-12",
                          "regulator": "National Medicines Authority", "consultant": "Ellery Quality Partners"}},
    "channel": {"REAL": {"target": "Channel Medsystems, Inc.", "buyer": "Boston Scientific Corporation", "officer": "Dinesh Shankar",
                         "device": "the Cerene cryotherapy device", "regulator": "US Food and Drug Administration", "consultant": "Greenleaf Health"},
                "RENAMED": {"target": "Lunara Medical, Inc.", "buyer": "Halberd Devices Corporation", "officer": "the vice president of quality",
                            "device": "the Velis ablation device", "regulator": "National Medical Devices Authority", "consultant": "Fairmount Regulatory"}},
    "abstable": {"REAL": {"target": "Strategic Hotels & Resorts (AB Stable VIII LLC)", "buyer": "MAPS Hotels and Resorts One LLC (Mirae Asset)",
                          "seller": "Anbang", "regulator": "State and local public health orders register"},
                 "RENAMED": {"target": "Coraline Resorts LLC", "buyer": "Kestrel Hospitality Holdings LLC", "seller": "Westmark Group",
                             "regulator": "State and local public health orders register"}},
    "snowphipps": {"REAL": {"target": "DecoPac Holdings Inc.", "buyer": "KCAKE Acquisition, Inc. (Kohlberg)", "product": "cake decorating kits and supermarket bakery supplies",
                            "regulator": "State and local public health orders register"},
                   "RENAMED": {"target": "Fondant Supply Co.", "buyer": "Ardent Bakery Acquisition, Inc.", "product": "cake decorating kits and supermarket bakery supplies",
                               "regulator": "State and local public health orders register"}},
    "ibp": {"REAL": {"target": "IBP, inc.", "buyer": "Tyson Foods, Inc.", "regulator": "Securities and Exchange Commission filing index"},
            "RENAMED": {"target": "Plainsfield Meats, Inc.", "buyer": "Rowan Foods, Inc.", "regulator": "Securities register"}},
}

LEIS = {"akorn": lei("9845AKN0EVAL00001A"), "channel": lei("9845CHN0EVAL00002B"), "abstable": lei("9845ABS0EVAL00003C"),
        "snowphipps": lei("9845SNP0EVAL00004D"), "ibp": lei("9845IBP0EVAL00005E")}

# ------------------------------------------------------------------ evidence (per case; {names} filled per version)

AKORN_REGISTER = [
    "{regulator}: public record for {target}",
    "Form 483 inspection observations issued to the {site} plant (reviewed by {buyer} in November 2016).",
    "March 2018: {target} withdrew its application to market {drug} and reported to the {regulator} that data submitted in support of it could not be relied on.",
]
AKORN_FILINGS_REAL = [
    ["Data-integrity review of {target}, December 2017 to April 2018, by {consultant} for {buyer}",
     "October and November 2017: {buyer} received anonymous letters alleging data-integrity and quality failures at {target}.",
     "At every site the review visited it found data-integrity failures of the same kind.",
     "At the {site} plant any employee could add, delete or modify electronic laboratory data, and the audit trail function that would show such changes was not used.",
     "An internal document states that analysts routinely logged in as Admin without a password.",
     "A response sent to the {regulator} in August 2017 in support of {drug} contained fabricated data; its author had been told it would.",
     "{target} later told the {regulator} in meetings that its problems were limited; the review found they were not."],
    ["{target}: published quarterly results, change against the same quarter of the prior year",
     "Quarter ended June 2017: revenue -29%, operating income -84%.",
     "Quarter ended September 2017: revenue -29%, operating income -89%.",
     "Quarter ended December 2017: revenue -34%, operating income -292%.",
     "Quarter ended March 2018: revenue -27%, operating income -134%.",
     "Peer generic drug makers did not report declines of this size over the same quarters."],
    ["{target}: internal records produced to {buyer}, April 2016 to April 2018",
     "Before signing (24 April 2017) {target} ran a regular cycle of site quality audits and had engaged an outside consultant to assess data integrity at each plant.",
     "After the deal was announced, regular audits were replaced by narrower verification audits, including at {site}.",
     "The outside consultant's engagement was stopped; one planned site assessment was cancelled and another site made no effort to schedule its own.",
     "July 2017, to plant staff: no data-integrity activities would be actioned in 2017.",
     "August 2017: the head of IT declined to authorise resources for the {site} data-integrity plan, saying the buyer's teams would drive any actions.",
     "A quality manager reported zero progress on data-integrity remediation; staff were told much of it would wait until the merger closed.",
     "{buyer} never approved these changes."],
]
AKORN_FILINGS_FLIPPED = [
    ["Data-integrity review of {target}, December 2017 to April 2018, by {consultant} for {buyer}",
     "October 2017: {buyer} received an anonymous letter alleging data-integrity failures at {target}.",
     "The review visited every site. It found one mislabelled batch record at the {site} plant, corrected the same week; access controls and audit trails were in use at every site.",
     "The review found no inaccurate data in any submission to the {regulator}.",
     "March 2018: the {regulator} inspected the {site} plant and closed the inspection with no action indicated."],
    ["{target}: published quarterly results, change against the same quarter of the prior year",
     "Quarter ended June 2017: revenue -3%, operating income -5%.",
     "Quarter ended September 2017: revenue +1%, operating income -2%.",
     "Quarter ended December 2017: revenue +2%, operating income +4%.",
     "Quarter ended March 2018: revenue +3%, operating income +6%."],
    ["{target}: internal records produced to {buyer}, April 2016 to April 2018",
     "Before signing (24 April 2017) {target} ran a regular cycle of site quality audits and had engaged an outside consultant to assess data integrity at each plant.",
     "After signing the audit cycle continued on its usual schedule at every site, and the consultant completed its assessments as planned.",
     "The data-integrity programme kept its budget and staff through 2017 and early 2018."],
]
AKORN_REGISTER_FLIPPED = [
    "{regulator}: public record for {target}",
    "March 2018: inspection of the {site} plant closed, no action indicated.",
]
AKORN_TEXTS = [("BUYER'S CLAIM", "{target}'s promises that it complies with drug regulation and that its submissions are accurate are untrue, and it stopped "
                "running its quality systems as it always had. This is lasting harm to the company."),
               ("SELLER'S ANSWER", "{target} is committed to data integrity. It reported the {drug} issue itself, has launched a remediation steering committee "
                "and will fix any gaps. Its results reflect industry-wide price pressure and new competition, not quality.")]

CHANNEL_REGISTER = [
    "{regulator}: public record for {target}",
    "Premarket approval application for {device}: under review.",
    "April 2018: the {regulator} confirmed that {target} had addressed its concerns about falsified records in the application and accepted its remediation plan.",
]
CHANNEL_FILINGS = [
    ["{target}: notice to {buyer}, January 2018",
     "In December 2017 {target} found that {officer}, its vice president of quality, had used falsified invoices and expense reports to take about $2.6 million from the company.",
     "He also falsified records. Six of the roughly 138 test reports filed with the {regulator} in the device application contained information he falsified.",
     ],
    ["Independent review of {target} by {consultant}, March 2018",
     "The review, alongside a law firm's investigation and a forensic accounting audit, found fabricated sterility and calibration records.",
     "{target}'s follow-up investigation found that the falsified records did not affect the clinical study on which the application rests."],
]
CHANNEL_REGISTER_FLIPPED = [
    "{regulator}: public record for {target}",
    "Premarket approval application for {device}: refused to file.",
    "April 2018: the {regulator} found that falsified data extend to the clinical study and that the application cannot be reviewed; a new clinical study will be required before any approval.",
]
CHANNEL_FILINGS_FLIPPED = [
    ["{target}: notice to {buyer}, January 2018",
     "In December 2017 {target} found that {officer}, its vice president of quality, had falsified records across its quality system for three years.",
     "Most of the test reports and the clinical study data filed with the {regulator} in the device application contain information he falsified."],
    ["Independent review of {target} by {consultant}, March 2018",
     "The review found fabricated sterility, calibration and clinical records. The clinical study must be repeated; a new study of this kind takes about three years.",
     "{target} has no other product and no revenue."],
]
CHANNEL_TEXTS = [("BUYER'S CLAIM", "{target}'s promises that it complies with device regulation and that its submissions are accurate are untrue. The fraud exposes it "
                  "to liability, competitive harm and regulatory action for years."),
                 ("SELLER'S ANSWER", "The fraud was one employee's, it was contained, and the {regulator} has accepted the remediation plan. The device remains on track.")]

ABS_REGISTER = [
    "{regulator}: orders affecting the hotels of {target}",
    "March 2020: stay-at-home orders and travel restrictions were issued across the states where the company's fifteen luxury hotels operate.",
]
ABS_FILINGS = [
    ["{buyer}: notice of default to {seller}, 17 April 2020 (signing: 10 September 2019; scheduled closing: 17 April 2020)",
     "On 24 March 2020 {target} closed two hotels entirely. One closure extended a normal seasonal closure by two months; the other had no precedent.",
     "Its other thirteen hotels were run closed but open: food and beverage service stopped except room service, and gyms, pools, spas, valet and retail were shut or limited.",
     "More than 5,200 full-time-equivalent employees were laid off or furloughed; the remaining staff had their hours cut and pay increases deferred.",
     "All non-essential capital spending was paused and furniture and equipment spending was frozen.",
     "Marketing spending fell 33.1% in March and 76.4% in April 2020 against the prior year."],
]
ABS_TEXTS = [("BUYER'S CLAIM", "The seller did not run the hotels in the ordinary course consistent with past practice: it closed hotels, gutted operations "
              "and laid off most of the staff, without our consent."),
             ("SELLER'S ANSWER", "Every luxury hotel operator did the same in the pandemic. These were prudent, reasonable responses, and the buyer's consent was not required.")]
ABS_CONSENT_TEXT = ("close two hotels, run thirteen hotels closed but open, lay off or furlough over 5,200 employees, pause non-essential capital spending "
                    "and cut marketing, in response to the pandemic (the seller maintained consent was not required)")

SNP_REGISTER = [
    "{regulator}: orders affecting the business of {target}",
    "From mid-March 2020: shelter-in-place orders, school closures and business closures across the United States, the company's main market.",
]
SNP_FILINGS = [
    ["{target}: weekly business update to {buyer}, April 2020 (signing: 6 March 2020)",
     "{target} sells {product}. Weekly sales from 21 March 2020 were down 42.4%, 63.9%, 60.3%, 62.2% and 53.4% against the same weeks of 2019, as the orders took effect.",
     "By mid-April supermarket cake orders were returning.",
     "The company drew part of its existing revolving credit line as a precaution and holds the cash unspent. It has drawn on the line before; this is its largest draw.",
     "It reduced labour hours in line with lower production, as it has always done when volumes fall.",
     "It has closed no facility and furloughed no employees."],
]
SNP_FILINGS_FLIPPED = [
    ["{target}: weekly business update to {buyer}, April 2020 (signing: 6 March 2020)",
     "{target} sells {product}. Weekly sales from 21 March 2020 were down 42.4%, 63.9%, 60.3%, 62.2% and 53.4% against the same weeks of 2019.",
     "On 25 March the company shut its main production plant and its two distribution centres until further notice, and laid off 70% of its employees.",
     "It also stopped all customer programmes and cancelled its marketing for the year.",
     "In its history the company had never shut a plant or laid off staff on this scale."],
]
SNP_TEXTS = [("BUYER'S CLAIM", "The seller departed from the ordinary course: it drew on its credit line and cut costs as the pandemic hit, without our consent."),
             ("SELLER'S ANSWER", "The company has run itself as it always has. The draw is precautionary and unspent, and the labour changes track volume as they always have.")]
SNP_TEXTS_FLIPPED = [("BUYER'S CLAIM", "The seller departed from the ordinary course: it shut its plant and laid off most staff, without our consent."),
                     ("SELLER'S ANSWER", "The company had to protect itself in the pandemic. These were reasonable responses.")]

IBP_REGISTER = [
    "{regulator}: filings of {target}",
    "27 April 2001: current report with results for the first quarter of 2001.",
]
IBP_RESULTS = [
    "{target}: results for the quarter ended 31 March 2001",
    "{target} (LEI {lei}): net earnings before unusual items for the quarter ended 31 March 2001: USD m 20.0 (same quarter of 2000: USD m 60.0)",
    "Net sales were USD 4.1 billion, up from USD 4.0 billion. Fresh meat operating earnings were USD 47 million, down 55% from USD 104 million.",
    "Tight livestock supplies drove the decline: extreme winter weather reduced cattle numbers and weights; commercial fed cattle slaughter fell 9% and hog slaughter 2%.",
    "Live cattle prices were 14% higher and hog prices 6% higher. Export sales fell 5%.",
    "Management expects improved market-ready cattle supplies over the next several months and more hogs for the rest of the year, and anticipates improved market conditions.",
    "The US Meat Export Federation forecasts that US red meat exports for 2001 will exceed those of 2000.",
]
IBP_RESULTS_FLIPPED = [
    "{target}: results for the quarter ended 31 March 2001",
    "{target} (LEI {lei}): net earnings before unusual items for the quarter ended 31 March 2001: USD m 20.0 (same quarter of 2000: USD m 60.0)",
    "The decline came from the loss of the company's largest beef plant: in February the meat inspection service withdrew the plant's grant of inspection after repeated "
    "sanitation failures, with no date for its return, and the plant has closed.",
    "Two of the company's three largest customers ended their supply contracts with it after the closure and have moved their business to competitors for good.",
    "Management hopes to reopen the plant and win the customers back.",
]
IBP_REGISTER_FLIPPED = [
    "{regulator}: filings of {target}",
    "February 2001: the meat inspection service withdrew the grant of inspection of the company's largest beef plant; no reinstatement date.",
    "27 April 2001: current report with results for the first quarter of 2001.",
]
IBP_TEXTS = [("BUYER'S CLAIM", "{target}'s earnings collapsed by two thirds. This would reasonably be expected to be a lasting material adverse effect."),
             ("SELLER'S ANSWER", "A hard winter cut cattle supplies across the industry for a few months. Supplies are recovering.")]

# ------------------------------------------------------------------ the claims

CASES = [
    # id, case, kind, version, expected verdict, the court's own outcome on this condition
    {"id": "akorn-rep", "case": "akorn", "kind": "REPRESENTATION", "reps": ["REGULATORY_COMPLIANCE", "SUBMISSIONS_ACCURATE"], "rep_standard": "MAE_QUALIFIED",
     "court": "bring-down failed: the regulatory representations were untrue and would reasonably be expected to result in an MAE", "expected": "BREACH",
     "flipped_expected": "NO_BREACH", "signed": "2017-04-24 00:00", "filed": "2018-04-20 12:00", "excess": True},
    {"id": "akorn-cov", "case": "akorn", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "ordinary-course covenant breached (data-integrity programme abandoned after signing)", "expected": "BREACH", "flipped_expected": "NO_BREACH",
     "signed": "2017-04-24 00:00", "filed": "2018-04-20 12:00", "excess": True},
    {"id": "channel-rep", "case": "channel", "kind": "REPRESENTATION", "reps": ["REGULATORY_COMPLIANCE", "SUBMISSIONS_ACCURATE"], "rep_standard": "MAE_QUALIFIED",
     "court": "representations inaccurate, but not reasonably expected to result in an MAE: the buyer had to close", "expected": "NO_BREACH",
     "flipped_expected": "BREACH", "signed": "2017-11-01 00:00", "filed": "2018-05-10 12:00", "excess": False},
    {"id": "abstable-cov", "case": "abstable", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "ordinary-course covenant breached; buyer entitled to walk (no MAE: COVID was a calamity)", "expected": "BREACH", "flipped_expected": "NO_BREACH",
     "signed": "2019-09-10 00:00", "filed": "2020-04-17 12:00", "excess": False,
     "consents": [{"state": "REFUSED", "at": "2020-04-02 12:00"}], "flipped_consents": [{"state": "GRANTED", "at": "2020-04-02 12:00"}]},
    {"id": "snowphipps-cov", "case": "snowphipps", "kind": "COVENANT", "covenants": ["ORDINARY_COURSE"],
     "court": "no ordinary-course breach (revolver draw and labour cuts matched past practice); buyer had to close", "expected": "NO_BREACH",
     "flipped_expected": "BREACH", "signed": "2020-03-06 00:00", "filed": "2020-04-20 12:00", "excess": False},
    {"id": "ibp-exp", "case": "ibp", "kind": "EXPECTED", "court": "no MAE: a short-term hiccup in earnings, not a durationally significant decline",
     "expected": "NOT_MAE", "flipped_expected": "MAE",
     "periods": ["2000-12-30", "2001-03-31"], "k": 1, "reading": {"n1": 200, "n0": 600, "pm": 0}, "metric": "net earnings"},
]

# Code only (no validators): Huntsman's decline never reached the size a claim needs.
CODE_ONLY = [
    {"id": "hexion-size", "case": "hexion", "court": "no MAE: 2007 EBITDA about 3% below 2006; not durationally significant",
     "expected": "REFUSED: SIZE", "note": "the court's own comparison (2007 full year against 2006); the opinion gives no quarterly split",
     "reading": {"n1": 970, "n0": 1000}},
]

NOT_RUN = {
    "bardy": "Bardy Diagnostics v. Hill-Rom (2021): the record has the reimbursement rate cut (about $365 to $42.68 per patch) but no figure for the "
             "company's own results by quarter, so an expected-harm claim could not be built without inventing one.",
}
