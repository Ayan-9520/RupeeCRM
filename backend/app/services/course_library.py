"""Academy course catalogue mirrored from the CRM Learn & Earn library.

Mobile clients read this through /api/learn. Quiz answers stay in quiz_bank.
"""

from __future__ import annotations

from app.services.quiz_bank import QUIZZES

COURSE_META: dict[str, dict] = {
    "personal-loan-pro": {"tagline": "Qualify a personal loan enquiry and hand a clean file to the lender.", "category": "loan", "product": "Personal Loan"},
    "home-loan-expert": {"tagline": "Home purchase, construction, balance transfer, and top-up files.", "category": "loan", "product": "Home Loan"},
    "auto-loan-pro": {"tagline": "New and used vehicle loans, without promising a rate.", "category": "loan", "product": "Auto Loan"},
    "used-car-loan-guide": {"tagline": "Used Car Loan training. RC, vehicle age, and income papers stay with the lender rules.", "category": "loan", "product": "Used Car Loan"},
    "education-loan-guide": {"tagline": "India and abroad study loans, with the student and parent both in view.", "category": "loan", "product": "Education Loan"},
    "credit-card-closer": {"tagline": "Match the card enquiry to income and existing cards.", "category": "credit_card", "product": "Credit Card"},
    "lap-specialist": {"tagline": "Loan against property for customers who can mortgage a clear title.", "category": "loan", "product": "Loan Against Property"},
    "health-insurance-advisor": {"tagline": "Health cover conversations that stay honest about waiting periods and claims.", "category": "insurance", "product": "Health Insurance"},
    "life-insurance-advisor": {"tagline": "Term and savings life cover, explained without mixing it with a loan.", "category": "insurance", "product": "Life Insurance"},
    "motor-insurance-advisor": {"tagline": "Own-damage and third-party motor cover for cars and two-wheelers.", "category": "insurance", "product": "Motor Insurance"},
    "msme-loan-advisor": {"tagline": "MSME files built on business vintage, banking, and GST where available.", "category": "loan", "product": "MSME Loan"},
    "mudra-loan-guide": {"tagline": "Mudra enquiries for micro businesses, without promising a category.", "category": "loan", "product": "Mudra Loan"},
    "machinery-loan-guide": {"tagline": "Funding a machine against quotation and business cash flow.", "category": "loan", "product": "Machinery Loan"},
    "working-capital-guide": {"tagline": "Day-to-day business funding, separate from a long asset loan.", "category": "loan", "product": "Working Capital"},
    "business-loan-mastery": {"tagline": "Unsecured and secured business loan files for running enterprises.", "category": "loan", "product": "Business Loan"},
    "startup-business-loan": {"tagline": "Early businesses: idea stage versus a unit that has already started.", "category": "loan", "product": "Startup Business Loan"},
    "cgtmse-loan-guide": {"tagline": "Collateral-free MSME credit with a guarantee cover, explained carefully.", "category": "loan", "product": "CGTMSE Loan"},
    "pmegp-loan-guide": {"tagline": "New micro-enterprise enquiries under PMEGP, with subsidy left to the scheme.", "category": "loan", "product": "PMEGP Loan"},
    "standup-india-guide": {"tagline": "Greenfield enterprise enquiries that may fit Stand-Up India.", "category": "loan", "product": "Stand-Up India"},
    "subsidy-msme-guide": {"tagline": "MSME files where a subsidy scheme may apply after lender appraisal.", "category": "loan", "product": "Subsidy Linked MSME"},
    "export-finance-guide": {"tagline": "Pre-shipment and post-shipment export funding conversations.", "category": "loan", "product": "Export Finance"},
    "import-finance-guide": {"tagline": "Import funding against supplier documents and business banking.", "category": "loan", "product": "Import Finance"},
    "lc-bg-guide": {"tagline": "Letter of credit and bank guarantee requests for trade counterparties.", "category": "loan", "product": "LC / BG"},
    "invoice-finance-guide": {"tagline": "Funding against unpaid invoices from business buyers.", "category": "loan", "product": "Invoice Financing"},
    "cash-credit-guide": {"tagline": "Cash credit limits against stock and receivables.", "category": "loan", "product": "Cash Credit"},
    "overdraft-guide": {"tagline": "Overdraft against a current account or eligible security.", "category": "loan", "product": "Overdraft"},
    "mutual-fund-basics": {"tagline": "Mutual fund conversations that stay within suitability and disclosure.", "category": "investment", "product": "Mutual Fund"},
    "compliance-fairlending": {"tagline": "Call, data, and selling rules every partner must follow.", "category": "compliance", "product": "Compliance"},
    "sales-fundamentals": {"tagline": "Call opening, follow-up, and CRM updates that keep a file moving.", "category": "sales", "product": "Sales"},
}


def _modules(product: str, tagline: str) -> list[dict]:
    return [
        {
            "key": "basics",
            "title": f"Module 1 — {product} basics",
            "type": "reading",
            "duration_min": 12,
            "summary": tagline,
            "body": f"{tagline} Capture the requirement clearly. Do not promise approval, rate, or a timeline.",
        },
        {
            "key": "eligibility",
            "title": "Module 2 — Eligibility and documents",
            "type": "reading",
            "duration_min": 10,
            "summary": "Income, KYC, and the papers a lender usually asks for.",
            "body": "Collect identity, income, and product papers. The lender decides eligibility after assessing the file.",
        },
        {
            "key": "pitch",
            "title": "Module 3 — Pitch and objection handling",
            "type": "script",
            "duration_min": 18,
            "summary": "Explain the product without promising approval or rate.",
            "body": "Say that RupeeDial helps compare and prepare the file. Sanction, rate, and disbursal stay with the lender.",
        },
        {
            "key": "process",
            "title": "Module 4 — End-to-end process",
            "type": "video",
            "duration_min": 14,
            "summary": "Requirement → documents → lender → decision → payout.",
            "body": "This in-app training lesson walks through the CRM process. No paid video service is used. Play the lesson, then take the quiz.",
            "video_available": True,
            "video_mode": "in_app_lesson",
        },
        {
            "key": "quiz",
            "title": "Module 5 — Quiz (pass ≥ 70%)",
            "type": "quiz",
            "duration_min": 8,
            "summary": "Option order changes on every attempt.",
            "body": "Answer every question. A certificate is issued only after a passing CRM quiz.",
        },
        {
            "key": "cert",
            "title": "Module 6 — Certificate and badge",
            "type": "certificate",
            "duration_min": 2,
            "summary": "Certificate and badge unlock after a passing quiz.",
            "body": "Certificates come from the CRM academy record for this login.",
        },
    ]


def course_out(slug: str) -> dict | None:
    quiz = QUIZZES.get(slug)
    if not quiz:
        return None
    meta = COURSE_META.get(slug, {})
    product = str(meta.get("product") or quiz["title"])
    tagline = str(meta.get("tagline") or f"{quiz['title']} product training.")
    return {
        "slug": slug,
        "title": quiz["title"],
        "badge": quiz["badge"],
        "points": quiz["points"],
        "tagline": tagline,
        "summary": tagline,
        "category": meta.get("category") or "loan",
        "product": product,
        "modules": _modules(product, tagline),
        "video_mode": "in_app_lesson",
    }


def list_courses() -> list[dict]:
    return [course_out(slug) for slug in QUIZZES if course_out(slug)]
