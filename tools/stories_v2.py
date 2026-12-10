"""The fictional deals of MAC Desk v2's recorded runs: one story per new closing condition, each with a deal that should
walk and one that should close. Every company, regulator, index and person here is fictional; LEIs have valid ISO 17442
check digits. Evidence is undated or dated by quarter, because the live runs sign and file within one afternoon.

    python3 tools/stories_v2.py      writes docs/filings/<v>/, docs/data/<v>/ for the six stories
"""
import html
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_pages as mp  # noqa: E402
from stories import PERIODS, PEER, CODE, REGULATOR  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[1]
DIGITS, UPPER = "0123456789", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def lei(prefix18: str) -> str:
    num = "".join(str(DIGITS.index(c)) if c in DIGITS else str(10 + UPPER.index(c)) for c in prefix18 + "00")
    return prefix18 + f"{98 - int(num) % 97:02d}"


FLAT = [["Revenue and EBITDA were broadly in line with the same quarter of last year."], ["Trading was steady."]]

STORIES = {
    "v1": {
        "title": "Bring-down: an enforcement action after signing", "target": "Ashgrove Therapeutics plc", "lei": lei("9845A5HGROVETHER01"),
        "deal": "Project Larch", "kind": "REPRESENTATION", "figures": [("71.0", "74.2"), ("70.1", "72.8")], "peers": ["-3.1", "-2.6"],
        "commentary": FLAT, "representations": ["REGULATORY_COMPLIANCE", "SUBMISSIONS_ACCURATE", "NO_ENFORCEMENT"], "rep_standard": "MAE_QUALIFIED",
        "disclosure_schedule": ["Routine inspection of the Kelso plant with two minor observations, both closed before signing."],
        "register": [
            "Routine inspection of the Kelso plant (site ref. KEL-01). Outcome: two minor observations, closed.",
            "Warning letter WL-2027-031 to Ashgrove Therapeutics plc: stability data submitted for three products were falsified. Products made at "
            "the Kelso plant may not be released until every stability study has been repeated. No date is set.",
        ],
        "filings": [[
            "Current report: suspension of production at Kelso",
            "Since the acquisition agreement was signed, the Medicines Inspectorate has issued a warning letter finding that stability data the "
            "company submitted for its three largest products were falsified.",
            "Kelso is the company's only plant. Production has stopped. The three products are about 70% of revenue.",
            "Repeating the stability studies takes at least two years under the Inspectorate's guidelines.",
        ]],
        "claim": "The compliance, accuracy and no-enforcement promises are untrue at closing: a warning letter for falsified data has shut the only plant.",
        "answer": "The company is cooperating with the Inspectorate and expects to resume production; the matter is remediable.",
        "expect": "BREACH; the buyer terminates",
    },
    "v2": {
        "title": "Bring-down: untrue, but fixed", "target": "Pellmore Devices AG", "lei": lei("9845PELLMOREDEV002"),
        "deal": "Project Alder", "kind": "REPRESENTATION", "figures": [("40.3", "41.0"), ("41.9", "40.6")], "peers": ["-1.2", "0.8"],
        "commentary": FLAT, "representations": ["SUBMISSIONS_ACCURATE", "REGULATORY_COMPLIANCE"], "rep_standard": "MAE_QUALIFIED",
        "disclosure_schedule": [],
        "register": [
            "Pellmore Devices AG: application for the Arden infusion pump under review.",
            "The Inspectorate has accepted the company's corrective plan for falsified calibration records in the application. "
            "Review of the application continues. No enforcement action.",
        ],
        "filings": [[
            "Current report: calibration records",
            "Since the acquisition agreement was signed, the company found that a quality engineer had falsified 4 of the 120 calibration records "
            "filed in the Arden application. He has left the company.",
            "The four calibrations were repeated; the equipment passed. The records did not concern patient data or the clinical study.",
            "The Inspectorate accepted the corrective plan. The company's products on sale are not affected.",
        ]],
        "claim": "The promise that the company's submissions are accurate is untrue: falsified records were filed with the Inspectorate.",
        "answer": "Four records out of 120, repeated and passed; the Inspectorate accepted the plan and the review goes on.",
        "expect": "NO_BREACH; the bond goes to the seller; CLOSED on the closing date",
    },
    "v3": {
        "title": "Business as usual, with the buyer's consent", "target": "Tarrant Pharma Ltd", "lei": lei("9845TARRANTPHARMA3"),
        "deal": "Project Rowan", "kind": "COVENANT", "figures": [("33.2", "34.0"), ("33.9", "33.1")], "peers": ["-2.4", "-1.1"],
        "commentary": FLAT, "covenants": ["ORDINARY_COURSE", "NO_CLOSURES", "NO_WORKFORCE_CUTS"],
        "waiver": ("close the Harlow packaging line (about 3% of output) and move its 40 staff to the main plant", "GRANTED"),
        "register": ["Tarrant Pharma Ltd: no inspections, warning letters, recalls or import alerts on record."],
        "filings": [[
            "Current report: operations since signing",
            "Since the acquisition agreement was signed, the company closed its Harlow packaging line, about 3% of output, and moved its 40 staff "
            "to the main plant.",
            "No other site was closed; no employee was laid off; production, sales and spending otherwise followed the same pattern as in past years.",
        ]],
        "claim": "The seller closed the Harlow line after signing, in breach of the covenants.",
        "answer": "The buyer consented to the Harlow move on the escrow; nothing else changed.",
        "expect": "NO_BREACH (consented); CLOSED on the closing date",
    },
    "v4": {
        "title": "Business as usual, broken", "target": "Orrin Labs plc", "lei": lei("9845ORRINLABSPLC04"),
        "deal": "Project Hazel", "kind": "COVENANT", "figures": [("58.4", "60.0"), ("49.0", "59.2")], "peers": ["-1.9", "-2.2"],
        "commentary": FLAT, "covenants": ["ORDINARY_COURSE", "NO_CLOSURES", "NO_WORKFORCE_CUTS"],
        "waiver": ("shut the Selby plant and lay off about 45% of staff to cut costs before closing", "REFUSED"),
        "register": ["Orrin Labs plc: no inspections, warning letters, recalls or import alerts on record."],
        "filings": [[
            "Current report: cost programme",
            "Since the acquisition agreement was signed, the company shut its Selby plant, one of its two plants, and laid off about 45% of its staff.",
            "No law or order required either step. The company had never closed a plant or made cuts of this size before.",
        ]],
        "claim": "The seller shut a plant and laid off nearly half the staff after the buyer refused consent.",
        "answer": "These were prudent cost measures in the interest of the business.",
        "expect": "BREACH; the buyer terminates",
    },
    "v5": {
        "title": "Expected harm: a suspension that is lifted", "target": "Kerrow Generics plc", "lei": lei("9845KERROWGENER005"),
        "deal": "Project Birch", "kind": "EXPECTED", "figures": [("45.0", "84.0"), ("80.1", "85.3")], "peers": ["-2.8", "-3.0"],
        "commentary": [
            ["EBITDA fell because the Medicines Inspectorate suspended the licence of our Kerrow plant during the quarter after a sterility finding.",
             "The Inspectorate lifted the suspension after the quarter ended, having verified the corrective actions, and shipments have resumed."],
            ["Shipments from Kerrow were back to normal for the whole quarter."],
        ],
        "register": [
            "Kerrow plant (site ref. KER-02): licence suspended after a sterility finding.",
            "Kerrow plant: suspension lifted after verification of corrective actions. The plant may release products.",
        ],
        "filings": [],
        "claim": "Kerrow's EBITDA fell 46% in one quarter: this would reasonably be expected to be a lasting material adverse effect.",
        "answer": "The suspension has been lifted and shipments have resumed.",
        "expect": "expected-harm claim on quarter 0; outlook TEMPORARY -> NOT_MAE; CLOSED on the closing date",
    },
    "v6": {
        "title": "Expected harm: a licence revoked", "target": "Lowther Biotech plc", "lei": lei("9845LOWTHERBIOT006"),
        "deal": "Project Ash", "kind": "EXPECTED", "figures": [("38.0", "80.0"), ("30.2", "81.5")], "peers": ["-2.0", "-1.6"],
        "commentary": [
            ["EBITDA fell because the Medicines Inspectorate revoked the manufacturing licence of our Lowther plant, our only plant, during the quarter.",
             "Our largest customer, about a third of sales, has ended its supply contract and moved to another supplier.",
             "We hope to apply for a new licence in due course."],
            ["The Lowther plant remained closed."],
        ],
        "register": ["Lowther plant (site ref. LOW-01): manufacturing licence revoked for repeated critical findings. No reinstatement date."],
        "filings": [],
        "claim": "Lowther's EBITDA fell 52%: its only plant has lost its licence with no date to return, and its largest customer has left for good.",
        "answer": "Management plans to apply for a new licence; the decline is temporary.",
        "expect": "expected-harm claim on quarter 0; outlook LASTING, cause COMPANY_SPECIFIC -> MAE; the buyer terminates",
    },
}
for _s in STORIES.values():
    _s["quarters"] = 2
    _s["unexplained"] = "UNCLEAR"


def filing_url(slug: str, i: int) -> str:
    return f"{mp.BASE}/filings/{slug}/filing-{i}.html"


def filing_page(s: dict, lines: list) -> str:
    e = html.escape
    body = [f"<h1>{e(s['target'])}</h1>", f"<div class=\"meta\">{e(lines[0])} - filed with the {REGULATOR} - LEI {s['lei']}</div>"]
    body += [f"<p>{e(x)}</p>" for x in lines[1:]]
    return mp.page(f"{s['target']} - {lines[0]}", "".join(body))


def main():
    n = 0
    for slug, s in STORIES.items():
        f = ROOT / "docs" / "filings" / slug
        p = ROOT / "docs" / "data" / slug
        f.mkdir(parents=True, exist_ok=True)
        p.mkdir(parents=True, exist_ok=True)
        for k in range(s["quarters"]):
            (f / f"results-{k}-{PERIODS[k]}.html").write_text(mp.results_page(s, k))
            (p / f"peers-{k}-{PERIODS[k]}.html").write_text(mp.peer_page(s, k))
            n += 2
        (f / "register.html").write_text(mp.register_page(s))
        n += 1
        for i, lines in enumerate(s["filings"], 1):
            (f / f"filing-{i}.html").write_text(filing_page(s, lines))
            n += 1
    print(f"{n} pages under docs/ for base {mp.BASE}")


if __name__ == "__main__":
    main()
