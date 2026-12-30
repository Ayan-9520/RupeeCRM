export type RudraModuleStatus = "ready" | "not_started";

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
    status: "not_started",
    summary: "LAP and used-car acquisition through the RUDRA direct team.",
  },
  {
    id: "telecalling",
    title: "Telecalling",
    path: "/dashboard/rudra/telecalling",
    status: "not_started",
    summary: "AI calling and lead qualification for RUDRA-owned files.",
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
    status: "not_started",
    summary: "DSA acquisition and partner growth.",
  },
  {
    id: "onboarding",
    title: "Partner Onboarding",
    path: "/dashboard/rudra/onboarding",
    status: "not_started",
    summary: "Partner onboarding and support.",
  },
  {
    id: "campaigns",
    title: "Campaign Manager",
    path: "/dashboard/rudra/campaigns",
    status: "not_started",
    summary: "Campaign and contest management.",
  },
  {
    id: "marketing",
    title: "Marketing & Social Media",
    path: "/dashboard/rudra/marketing",
    status: "not_started",
    summary: "Social media and digital marketing.",
  },
  {
    id: "analytics",
    title: "Analytics & Reports",
    path: "/dashboard/rudra/analytics",
    status: "not_started",
    summary: "Channel-wise analytics and business intelligence.",
  },
  {
    id: "approvals",
    title: "Approval Centre",
    path: "/dashboard/rudra/approvals",
    status: "not_started",
    summary: "Human approval for restricted actions.",
  },
  {
    id: "settings",
    title: "Settings & Integrations",
    path: "/dashboard/rudra/settings",
    status: "not_started",
    summary: "RUDRA configuration and future integrations.",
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
