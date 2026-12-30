/**
 * Course library for the RupeeDial Learn & Earn academy.
 * One course per product on the RupeeDial catalogue, plus compliance and sales.
 */

export type CourseLevel = "beginner" | "intermediate" | "advanced";
export type CourseCategory = "loan" | "insurance" | "credit_card" | "investment" | "sales" | "compliance";

export type CourseModule = {
  key: string;
  title: string;
  duration_min: number;
  type: "video" | "reading" | "script" | "quiz" | "certificate";
  summary: string;
};

export type Course = {
  slug: string;
  title: string;
  tagline: string;
  category: CourseCategory;
  level: CourseLevel;
  duration_min: number;
  lessons: number;
  reward_points: number;
  unlock: string;
  badge: string;
  hero_color: string;
  outcomes: string[];
  modules: CourseModule[];
};

const STANDARD_MODULES = (productLabel: string, useCases: string[]): CourseModule[] => [
  {
    key: "basics",
    title: `Module 1 — ${productLabel} basics`,
    duration_min: 12,
    type: "reading",
    summary: `What ${productLabel} is, who it is for, and the usual needs: ${useCases.join(", ")}.`,
  },
  {
    key: "eligibility",
    title: "Module 2 — Eligibility and documents",
    duration_min: 10,
    type: "reading",
    summary: "Income, business vintage, KYC, and the papers a lender or insurer usually asks for.",
  },
  {
    key: "pitch",
    title: "Module 3 — Pitch and objection handling",
    duration_min: 18,
    type: "script",
    summary: "How to explain the product without promising approval, rate, or a timeline.",
  },
  {
    key: "process",
    title: "Module 4 — End-to-end process",
    duration_min: 14,
    type: "video",
    summary: "Requirement → documents → lender or insurer → decision → payout.",
  },
  {
    key: "quiz",
    title: "Module 5 — Quiz (pass ≥ 70%)",
    duration_min: 8,
    type: "quiz",
    summary: "10 questions. Option order changes on every attempt.",
  },
  {
    key: "cert",
    title: "Module 6 — Certificate and badge",
    duration_min: 2,
    type: "certificate",
    summary: "Certificate and badge unlock after a passing quiz.",
  },
];

function course(
  slug: string,
  title: string,
  tagline: string,
  category: CourseCategory,
  level: CourseLevel,
  reward_points: number,
  badge: string,
  productLabel: string,
  useCases: string[],
  outcomes: string[],
): Course {
  return {
    slug,
    title,
    tagline,
    category,
    level,
    duration_min: 64,
    lessons: 6,
    reward_points,
    unlock: `${badge} badge + downloadable certificate`,
    badge,
    hero_color: "from-[#10662A]/15 to-[#E8F7EC]",
    outcomes,
    modules: STANDARD_MODULES(productLabel, useCases),
  };
}

export const COURSES: Course[] = [
  course("personal-loan-pro", "Personal Loan Pro", "Qualify a personal loan enquiry and hand a clean file to the lender.", "loan", "beginner", 250, "PL Certified", "Personal Loan", ["medical need", "wedding", "travel", "debt consolidation"], [
    "Separate a personal loan from a secured product",
    "Collect income and obligation details before the file moves",
    "Explain that the lender decides approval and pricing",
  ]),
  course("home-loan-expert", "Home Loan Expert", "Home purchase, construction, balance transfer, and top-up files.", "loan", "advanced", 400, "HL Certified", "Home Loan", ["purchase", "construction", "balance transfer", "top-up"], [
    "Ask whether the property is ready or under construction",
    "Know why legal and technical checks sit on the lender side",
    "Keep balance transfer and top-up as separate conversations",
  ]),
  course("auto-loan-pro", "Auto Loan Pro", "New and used vehicle loans, without promising a rate.", "loan", "beginner", 220, "Auto Certified", "Auto Loan", ["new car", "used car", "two-wheeler"], [
    "Confirm new or used vehicle before documents",
    "Collect quotation or RC details at the right step",
    "Leave sanction and rate with the lender",
  ]),
  course("education-loan-guide", "Education Loan Guide", "India and abroad study loans, with the student and parent both in view.", "loan", "intermediate", 240, "Education Certified", "Education Loan", ["India course", "abroad course", "parent co-applicant"], [
    "Capture course, institute, and country first",
    "Know when a parent or guardian joins the file",
    "Never promise admission-linked approval",
  ]),
  course("credit-card-closer", "Credit Card Closer", "Match the card enquiry to income and existing cards.", "credit_card", "beginner", 200, "Card Certified", "Credit Card", ["first card", "cashback", "travel", "fuel"], [
    "Ask income, existing cards, and usage before applying",
    "Explain fees and due dates in plain language",
    "Do not promise card approval",
  ]),
  course("lap-specialist", "LAP Specialist", "Loan against property for customers who can mortgage a clear title.", "loan", "advanced", 350, "LAP Certified", "Loan Against Property", ["business need", "education", "consolidation"], [
    "Check ownership before discussing amount",
    "Separate residential and commercial property files",
    "Leave valuation and legal opinion to the lender",
  ]),
  course("health-insurance-advisor", "Health Insurance Advisor", "Health cover conversations that stay honest about waiting periods and claims.", "insurance", "beginner", 280, "Health Certified", "Health Insurance", ["family floater", "individual", "top-up"], [
    "Ask who needs cover and what is already insured",
    "Disclose pre-existing conditions on the proposal",
    "Do not promise claim payment",
  ]),
  course("life-insurance-advisor", "Life Insurance Advisor", "Term and savings life cover, explained without mixing it with a loan.", "insurance", "beginner", 240, "Life Certified", "Life Insurance", ["term cover", "family protection", "savings plan"], [
    "Separate protection need from investment return",
    "Capture nominee and income details carefully",
    "Leave underwriting with the insurer",
  ]),
  course("motor-insurance-advisor", "Motor Insurance Advisor", "Own-damage and third-party motor cover for cars and two-wheelers.", "insurance", "beginner", 200, "Motor Certified", "Motor Insurance", ["car", "two-wheeler", "renewal"], [
    "Confirm vehicle number, type, and expiry",
    "Explain third-party cover versus own damage",
    "Do not promise claim settlement",
  ]),
  course("msme-loan-advisor", "MSME Loan Advisor", "MSME files built on business vintage, banking, and GST where available.", "loan", "intermediate", 280, "MSME Certified", "MSME Loan", ["expansion", "stock", "working capital"], [
    "Capture business type, city, and vintage",
    "Ask for GST and bank statements at the document step",
    "Do not quote a sanction",
  ]),
  course("mudra-loan-guide", "Mudra Loan Guide", "Mudra enquiries for micro businesses, without promising a category.", "loan", "beginner", 220, "Mudra Certified", "Mudra Loan", ["new unit", "running shop", "small service business"], [
    "Confirm the business activity and city",
    "Know Mudra is a micro-business loan route, not a personal loan",
    "Leave category and approval with the lender",
  ]),
  course("machinery-loan-guide", "Machinery Loan Guide", "Funding a machine against quotation and business cash flow.", "loan", "intermediate", 240, "Machinery Certified", "Machinery Loan", ["new machine", "used machine", "capacity expansion"], [
    "Ask what machine, new or used, and the quotation",
    "Match the file to a term facility, not a card",
    "Do not promise disbursal date",
  ]),
  course("working-capital-guide", "Working Capital Guide", "Day-to-day business funding, separate from a long asset loan.", "loan", "intermediate", 240, "WC Certified", "Working Capital", ["stock", "receivables", "seasonal gap"], [
    "Separate working capital from machinery or property loans",
    "Collect banking and turnover evidence",
    "Do not promise a limit",
  ]),
  course("business-loan-mastery", "Business Loan Mastery", "Unsecured and secured business loan files for running enterprises.", "loan", "intermediate", 300, "BL Certified", "Business Loan", ["expansion", "GST business", "working capital"], [
    "Read the business need before picking a product",
    "Collect ITR, GST, and bank statements when they exist",
    "Keep lender decision separate from the DSA conversation",
  ]),
  course("startup-business-loan", "Startup Business Loan", "Early businesses: idea stage versus a unit that has already started.", "loan", "intermediate", 220, "Startup Certified", "Startup Business Loan", ["new unit", "first year", "founder KYC"], [
    "Ask how long the business has been running",
    "Collect founder KYC and a simple project note",
    "Do not promise funding",
  ]),
  course("cgtmse-loan-guide", "CGTMSE Loan Guide", "Collateral-free MSME credit with a guarantee cover, explained carefully.", "loan", "intermediate", 240, "CGTMSE Certified", "CGTMSE Loan", ["MSE credit", "no collateral", "lender guarantee"], [
    "Explain CGTMSE as a guarantee cover, not a cash subsidy",
    "Confirm the unit is a micro or small enterprise",
    "Do not promise collateral-free approval",
  ]),
  course("pmegp-loan-guide", "PMEGP Loan Guide", "New micro-enterprise enquiries under PMEGP, with subsidy left to the scheme.", "loan", "intermediate", 240, "PMEGP Certified", "PMEGP Loan", ["new unit", "project report", "first-time entrepreneur"], [
    "Confirm the unit is new, not an expansion dressed as new",
    "Collect a project outline for the partner",
    "Do not promise subsidy amount or approval",
  ]),
  course("standup-india-guide", "Stand-Up India Guide", "Greenfield enterprise enquiries that may fit Stand-Up India.", "loan", "intermediate", 220, "Stand-Up Certified", "Stand-Up India", ["greenfield unit", "eligible founder", "project note"], [
    "Ask whether the unit is new",
    "Do not assume category eligibility on the call",
    "Leave scheme fit and sanction with the partner and lender",
  ]),
  course("subsidy-msme-guide", "Subsidy Linked MSME", "MSME files where a subsidy scheme may apply after lender appraisal.", "loan", "intermediate", 220, "Subsidy Certified", "Subsidy Linked MSME", ["eligible activity", "project cost", "lender appraisal"], [
    "Separate loan appraisal from subsidy release",
    "Collect activity and project-cost details",
    "Do not promise a subsidy amount",
  ]),
  course("export-finance-guide", "Export Finance Guide", "Pre-shipment and post-shipment export funding conversations.", "loan", "advanced", 260, "Export Certified", "Export Finance", ["export order", "packing credit", "bill realisation"], [
    "Ask what is exported and to which country",
    "Collect order or invoice evidence at the document step",
    "Do not promise a limit",
  ]),
  course("import-finance-guide", "Import Finance Guide", "Import funding against supplier documents and business banking.", "loan", "advanced", 260, "Import Certified", "Import Finance", ["imported goods", "supplier invoice", "trade cycle"], [
    "Ask what goods are imported and from where",
    "Collect supplier and GST details when available",
    "Leave bank decision with the lender",
  ]),
  course("lc-bg-guide", "LC / BG Guide", "Letter of credit and bank guarantee requests for trade counterparties.", "loan", "advanced", 260, "LC BG Certified", "LC / BG", ["letter of credit", "bank guarantee", "trade contract"], [
    "Ask whether the customer needs an LC or a BG",
    "Capture buyer, seller, and contract context",
    "Do not promise the bank will issue it",
  ]),
  course("invoice-finance-guide", "Invoice Financing Guide", "Funding against unpaid invoices from business buyers.", "loan", "intermediate", 240, "Invoice Certified", "Invoice Financing", ["unpaid invoice", "business buyer", "short cycle"], [
    "Confirm invoices exist and who the buyer is",
    "Separate invoice finance from a long-term business loan",
    "Do not promise a discount rate",
  ]),
  course("cash-credit-guide", "Cash Credit Guide", "Cash credit limits against stock and receivables.", "loan", "intermediate", 240, "CC Certified", "Cash Credit", ["stock", "receivables", "current account"], [
    "Explain that interest usually follows the amount used",
    "Ask for stock and banking details",
    "Do not promise a limit",
  ]),
  course("overdraft-guide", "Overdraft Guide", "Overdraft against a current account or eligible security.", "loan", "intermediate", 220, "OD Certified", "Overdraft", ["current account", "short gap", "business cash flow"], [
    "Confirm the account type and business need",
    "Separate OD from a term loan",
    "Do not promise a limit or rate",
  ]),
  course("mutual-fund-basics", "Mutual Fund Basics", "Mutual fund conversations that stay within suitability and disclosure.", "investment", "beginner", 200, "MF Certified", "Mutual Fund", ["SIP", "lump sum", "goal planning"], [
    "Ask the goal and time horizon before naming a scheme",
    "Explain that returns are not guaranteed",
    "Do not present RupeeDial as the fund house",
  ]),
  course("compliance-fairlending", "Compliance & Fair Lending", "Call, data, and selling rules every partner must follow.", "compliance", "beginner", 150, "Compliance Verified", "Compliance", ["KYC", "consent", "no guarantee"], [
    "Avoid DND and consent mistakes",
    "Handle PAN, Aadhaar, and bank papers carefully",
    "Never promise approval or collect a customer fee for sanction",
  ]),
  course("sales-fundamentals", "Sales Fundamentals", "Call opening, follow-up, and CRM updates that keep a file moving.", "sales", "beginner", 180, "Sales Pro", "Sales", ["first call", "WhatsApp follow-up", "callback"], [
    "Open a call with name, company, and purpose",
    "Close every conversation with a next step",
    "Update the CRM after the call",
  ]),
];

export const CATEGORY_LABEL: Record<CourseCategory, string> = {
  loan: "Loans",
  insurance: "Insurance",
  credit_card: "Credit Cards",
  investment: "Investments",
  sales: "Sales",
  compliance: "Compliance",
};

export const LEVEL_LABEL: Record<CourseLevel, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export function getCourse(slug: string) {
  return COURSES.find((c) => c.slug === slug);
}
