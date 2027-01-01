export type RudraModuleStatus = "ready" | "not_started" | "live";

export type RudraModule = {
  id: string;
  title: string;
  path: string;
  status: RudraModuleStatus;
  summary: string;
};

export const RUDRA_MODULES: RudraModule[] = [
  {
    id: "overview",
    title: "Overview",
    path: "/dashboard/rudra",
    status: "ready",
    summary: "Command centre shell for RUDRA AI.",
  },
  {
    id: "direct-business",
    title: "Direct Business AI",
    path: "/dashboard/rudra/direct-business",
    status: "live",
    summary: "LAP and used-car acquisition through the RUDRA direct team.",
  },
  {
    id: "telecalling",
    title: "Telecalling",
    path: "/dashboard/rudra/telecalling",
    status: "live",
    summary: "Manual telecalling desk, scripts, dispositions and disabled calling adapters.",
  },
  {
    id: "verification",
    title: "Verification & Backend",
    path: "/dashboard/rudra/verification",
    status: "not_started",
    summary: "Document collection, checks and backend processing.",
  },
  {
    id: "partner-growth",
    title: "Partner Growth AI",
    path: "/dashboard/rudra/partner-growth",
    status: "live",
    summary: "DSA acquisition and partner growth.",
  },
  {
    id: "onboarding",
    title: "Partner Onboarding",
    path: "/dashboard/rudra/onboarding",
    status: "live",
    summary: "Partner onboarding and support.",
  },
  {
    id: "campaigns",
    title: "Campaign Manager",
    path: "/dashboard/rudra/campaigns",
    status: "live",
    summary: "Campaign drafts and stored spend. Leads arrive from Meta. Live ads stay unpublished.",
  },
  {
    id: "marketing",
    title: "Marketing & Social Media",
    path: "/dashboard/rudra/marketing",
    status: "live",
    summary: "Marketing Intelligence for LAP and Used Car Loan.",
  },
  {
    id: "leads",
    title: "Lead Desk",
    path: "/dashboard/rudra/leads",
    status: "live",
    summary: "Meta leads only. Scoring, follow-up, consent and opt-out.",
  },
  {
    id: "knowledge",
    title: "Knowledge Engine",
    path: "/dashboard/rudra/knowledge",
    status: "live",
    summary: "Admin LAP and Used Car Loan knowledge with approval.",
  },
  {
    id: "conversations",
    title: "Conversations",
    path: "/dashboard/rudra/conversations",
    status: "live",
    summary: "Chatbot history, memory, manual notes and WhatsApp copy workflow.",
  },
  {
    id: "eligibility",
    title: "Eligibility Calculators",
    path: "/dashboard/rudra/eligibility",
    status: "live",
    summary: "EMI, FOIR, LTV and preliminary eligibility. Not lender approval.",
  },
  {
    id: "documents",
    title: "Document Intelligence",
    path: "/dashboard/rudra/documents",
    status: "live",
    summary: "Checklists, missing papers, OCR review and expiry reminders.",
  },
  {
    id: "lenders",
    title: "Lender Matching",
    path: "/dashboard/rudra/lenders",
    status: "live",
    summary: "Preliminary matching from published lender policy.",
  },
  {
    id: "analytics",
    title: "Analytics & Reports",
    path: "/dashboard/rudra/analytics",
    status: "live",
    summary: "Finance ledger, forecasts, MIS exports and JFM 2027 pilot.",
  },
  {
    id: "approvals",
    title: "Approval Centre",
    path: "/dashboard/rudra/approvals",
    status: "ready",
    summary: "Human approval for restricted actions.",
  },
  {
    id: "settings",
    title: "Settings & Integrations",
    path: "/dashboard/rudra/settings",
    status: "live",
    summary: "Run mode, emergency pause and disconnected provider catalogue.",
  },
];

export const RUDRA_CHANNELS = [
  {
    id: "rudra_direct",
    title: "RUDRA Direct Business",
    owner: "RUDRA telecalling, verification and backend",
    note: "Independently generated and processed. Source, owner and reports stay on this channel.",
  },
  {
    id: "human_direct",
    title: "Human Direct Sales",
    owner: "ZSM, ASM and Sales Managers",
    note: "Sales leaders source and close their own business. Those files stay outside RUDRA ownership.",
  },
  {
    id: "dsa_partner",
    title: "DSA & Partner Distribution",
    owner: "DSA Support Executives",
    note: "RUDRA will acquire partners later. Support executives service those partners.",
  },
] as const;

export const RUDRA_AGENTS = [
  { id: "campaign", title: "Campaign Agent", work: "Plan and run acquisition campaigns." },
  { id: "lead", title: "Lead Agent", work: "Capture, qualify and assign leads." },
  { id: "calling", title: "Calling Agent", work: "Call, update status and schedule follow-up." },
  { id: "loan", title: "Loan Processing Agent", work: "Application, eligibility and tracking." },
  { id: "document", title: "Document Agent", work: "Collect, verify and keep papers in order." },
  { id: "lender", title: "Lender Matching Agent", work: "Recommend a lender after rules are connected." },
  { id: "login", title: "Login Desk Agent", work: "Prepare and submit a complete lender login." },
  { id: "approval", title: "Approval Agent", work: "Hold restricted actions for a human decision." },
  { id: "finance", title: "Finance Agent", work: "Commission, payout and reconciliation later." },
  { id: "mis", title: "MIS Agent", work: "Reports and daily performance summaries." },
] as const;

export function rudraModuleBySlug(slug: string): RudraModule | undefined {
  return RUDRA_MODULES.find((item) => item.id === slug);
}

export function isRudraPath(pathname: string): boolean {
  return pathname === "/dashboard/rudra" || pathname.startsWith("/dashboard/rudra/");
}
