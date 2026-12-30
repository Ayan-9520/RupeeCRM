// Marketing desk: one creative per RupeeDial product. Copy stays honest — no rates, amounts, or approval promises.
import type { CSSProperties } from "react";

export type TemplateKind = "post" | "reel" | "whatsapp" | "visiting_card";
export type CatalogueGroup = "Retail" | "MSME" | "Government" | "Trade" | "Protection" | "Investments";

export interface TemplateTheme {
  bg: string;
  accent: string;
  text: string;
  pattern?: "diagonal" | "dots" | "waves" | "luxury" | "shield" | "grid" | "festive";
}

export interface MarketingTemplate {
  id: string;
  kind: TemplateKind;
  product: string;
  group: CatalogueGroup;
  name: string;
  headline: string;
  subheadline: string | null;
  body: string | null;
  cta: string;
  theme: TemplateTheme;
  enabled: boolean;
  display_order: number;
}

export interface CatalogueItem {
  id: string;
  label: string;
  group: CatalogueGroup;
  path: string;
  /** Exact name the public eligibility form understands. */
  eligibilityName?: string;
  headline: string;
  line: string;
  pitch: string;
  reel: string;
  tone: "green" | "purple";
}

export interface PartnerBranding {
  name: string;
  phone: string;
  company: string;
  referralLink: string;
  email?: string;
  logo?: string | null;
}

const GREEN: TemplateTheme = { bg: "#0D4F20", accent: "#C8F5D4", text: "#ffffff", pattern: "waves" };
const PURPLE: TemplateTheme = { bg: "#390A5D", accent: "#E4F8EA", text: "#ffffff", pattern: "grid" };

export const CATALOGUE: CatalogueItem[] = [
  { id: "personal-loan", label: "Personal Loan", group: "Retail", path: "/personal-loan", eligibilityName: "Personal Loan", tone: "green",
    headline: "Personal loan, explained clearly",
    line: "For a salary or self-employed customer who needs funds for a personal use.",
    pitch: "Namaste, {{name}} here from {{company}}.\nIf you need a personal loan, share your city and income. A lender decides the amount, rate, and approval.\nCall or WhatsApp: {{phone}}\n{{link}}",
    reel: "Open: a personal need, not a promise.\nMiddle: ask city, income, and existing EMIs.\nClose: {{name}}, {{phone}}. The lender decides." },
  { id: "home-loan", label: "Home Loan", group: "Retail", path: "/home-loan", eligibilityName: "Home Loan", tone: "purple",
    headline: "Home loan for the right property",
    line: "Purchase, construction, balance transfer, or top-up. Legal and technical checks stay with the lender.",
    pitch: "Hi, {{name}} from {{company}}.\nPlanning a home loan? Tell me if it is purchase, construction, or a balance transfer.\n{{phone}}\n{{link}}",
    reel: "Open: which home — buy, build, or transfer.\nMiddle: property city and income.\nClose: {{name}} at {{phone}}. Valuation is the lender's job." },
  { id: "lap", label: "Loan Against Property", group: "Retail", path: "/lap-loan", eligibilityName: "Loan Against Property", tone: "green",
    headline: "Loan against a clear property",
    line: "A secured conversation only when the customer can show ownership. Valuation stays with the lender.",
    pitch: "{{name}} · {{company}}\nNeed funds against property? Share the city and whether it is residential or commercial.\n{{phone}}\n{{link}}",
    reel: "Open: property first, amount later.\nMiddle: residential or commercial.\nClose: {{name}}, {{phone}}." },
  { id: "auto-loan", label: "Auto Loan", group: "Retail", path: "/auto-loan", eligibilityName: "Auto Loan", tone: "purple",
    headline: "Auto loan for a new or used vehicle",
    line: "Car or two-wheeler. Quotation or RC comes before any lender file.",
    pitch: "Hi, {{name}} from {{company}}.\nLooking at a vehicle loan? Tell me new or used, and the city.\n{{phone}}\n{{link}}",
    reel: "Open: new or used vehicle.\nMiddle: quotation or RC.\nClose: {{name}} · {{phone}}." },
  { id: "education-loan", label: "Education Loan", group: "Retail", path: "/education-loan", eligibilityName: "Education Loan", tone: "green",
    headline: "Education loan for the course ahead",
    line: "India or abroad. Course, institute, and a parent or guardian come before the file.",
    pitch: "{{name}} from {{company}}.\nEducation loan? Share the course, institute, and country.\n{{phone}}\n{{link}}",
    reel: "Open: course and country.\nMiddle: student and parent.\nClose: {{name}}, {{phone}}. Admission is not an approval." },
  { id: "credit-card", label: "Credit Card", group: "Retail", path: "/credit-cards", eligibilityName: "Credit Card", tone: "purple",
    headline: "A credit card matched to income",
    line: "Income, existing cards, and how the customer spends. The issuer decides the card.",
    pitch: "{{name}} · {{company}}\nWant a credit card? Share income and whether you already hold a card.\n{{phone}}\n{{link}}",
    reel: "Open: first card or an extra card.\nMiddle: income and usage.\nClose: {{name}} · {{phone}}. The issuer decides." },
  { id: "msme-loan", label: "MSME Loan", group: "MSME", path: "/msme-loan", eligibilityName: "MSME Loan", tone: "green",
    headline: "MSME loan for a running unit",
    line: "Business vintage, banking, and GST where the unit has them. No sanction is quoted on the call.",
    pitch: "Namaste, {{name}} from {{company}}.\nMSME funding? Tell me the business, city, and how long it has been running.\n{{phone}}\n{{link}}",
    reel: "Open: what the unit does.\nMiddle: city and vintage.\nClose: {{name}}, {{phone}}." },
  { id: "mudra-loan", label: "Mudra Loan", group: "MSME", path: "/mudra-loan", eligibilityName: "Mudra Loan", tone: "purple",
    headline: "Mudra for a micro business",
    line: "A shop or small service unit. Category and approval stay with the lender.",
    pitch: "{{name}} · {{company}}\nRunning a small business and exploring Mudra? Share the activity and city.\n{{phone}}\n{{link}}",
    reel: "Open: the shop or service.\nMiddle: city and how long it has run.\nClose: {{name}} · {{phone}}." },
  { id: "machinery-loan", label: "Machinery Loan", group: "MSME", path: "/machinery-loan", eligibilityName: "Machinery Loan", tone: "green",
    headline: "Machinery loan against a quotation",
    line: "New or used machine, with the quotation and the business cash flow.",
    pitch: "Hi, {{name}} from {{company}}.\nBuying a machine? Share what it is, new or used, and the city.\n{{phone}}\n{{link}}",
    reel: "Open: which machine.\nMiddle: new or used, and the quotation.\nClose: {{name}}, {{phone}}." },
  { id: "business-loan", label: "Business Loan", group: "MSME", path: "/business-loan", eligibilityName: "Business Loan", tone: "purple",
    headline: "Business loan for a running enterprise",
    line: "Expansion or working need. ITR, GST, and bank statements are collected when they exist.",
    pitch: "{{name}} from {{company}}.\nBusiness loan? Tell me the business, city, and what the funds are for.\n{{phone}}\n{{link}}",
    reel: "Open: the business need.\nMiddle: GST and banking, if they exist.\nClose: {{name}} · {{phone}}." },
  { id: "working-capital", label: "Working Capital", group: "MSME", path: "/working-capital-loan", eligibilityName: "Working Capital Loan", tone: "green",
    headline: "Working capital for the daily cycle",
    line: "Stock, receivables, or a seasonal gap. This is not a long asset loan.",
    pitch: "{{name}} · {{company}}\nNeed money for stock or the daily cycle? Share turnover and city.\n{{phone}}\n{{link}}",
    reel: "Open: stock or a seasonal gap.\nMiddle: banking and turnover.\nClose: {{name}}, {{phone}}." },
  { id: "startup-loan", label: "Startup Business Loan", group: "MSME", path: "/startup-business-loan", eligibilityName: "Startup Business Loan", tone: "purple",
    headline: "A first conversation for a new unit",
    line: "Idea stage or a unit that has just started. Founder KYC and a simple project note come first.",
    pitch: "Hi, {{name}} from {{company}}.\nStarting a unit? Tell me the activity, city, and whether it has already begun.\n{{phone}}\n{{link}}",
    reel: "Open: new unit or already running.\nMiddle: founder and city.\nClose: {{name}} · {{phone}}." },
  { id: "cgtmse", label: "CGTMSE Loan", group: "Government", path: "/cgtmse-loan", eligibilityName: "CGTMSE Loan", tone: "green",
    headline: "CGTMSE is a guarantee, not cash",
    line: "A micro or small enterprise may be discussed for collateral-free credit. The lender decides.",
    pitch: "{{name}} from {{company}}.\nAsking about CGTMSE? It is a guarantee cover, not a cash subsidy. Share the unit and city.\n{{phone}}\n{{link}}",
    reel: "Open: guarantee, not a subsidy cheque.\nMiddle: micro or small unit.\nClose: {{name}}, {{phone}}." },
  { id: "pmegp", label: "PMEGP Loan", group: "Government", path: "/pmegp-loan", eligibilityName: "PMEGP Loan", tone: "purple",
    headline: "PMEGP for a new micro unit",
    line: "A new unit, with a project outline. Subsidy amount and approval are not promised.",
    pitch: "{{name}} · {{company}}\nPMEGP is for a new micro enterprise. Share the activity and city.\n{{phone}}\n{{link}}",
    reel: "Open: is the unit new?\nMiddle: a short project note.\nClose: {{name}} · {{phone}}." },
  { id: "standup-india", label: "Stand-Up India", group: "Government", path: "/standup-india", eligibilityName: "Stand-Up India", tone: "green",
    headline: "Stand-Up India for a new enterprise",
    line: "A greenfield unit. Category fit is checked, not assumed on the call.",
    pitch: "Hi, {{name}} from {{company}}.\nStand-Up India is for a new enterprise. Share the project and city.\n{{phone}}\n{{link}}",
    reel: "Open: new unit, not an old one renamed.\nMiddle: project and city.\nClose: {{name}}, {{phone}}." },
  { id: "subsidy-msme", label: "Subsidy Linked MSME", group: "Government", path: "/subsidy-linked-msme", eligibilityName: "Subsidy Linked MSME", tone: "purple",
    headline: "Loan first, subsidy later",
    line: "A subsidy scheme may apply after the lender appraises the file. The amount is not promised.",
    pitch: "{{name}} from {{company}}.\nSubsidy-linked MSME? The loan and the subsidy are separate. Share the activity and city.\n{{phone}}\n{{link}}",
    reel: "Open: loan appraisal is not the subsidy.\nMiddle: activity and project cost.\nClose: {{name}} · {{phone}}." },
  { id: "export-finance", label: "Export Finance", group: "Trade", path: "/export-finance", eligibilityName: "Export Finance", tone: "green",
    headline: "Export finance against an order",
    line: "What is exported, and to which country. The bank decides any limit.",
    pitch: "{{name}} · {{company}}\nExport order in hand? Share the product, country, and city.\n{{phone}}\n{{link}}",
    reel: "Open: what leaves India.\nMiddle: buyer country and the order.\nClose: {{name}}, {{phone}}." },
  { id: "import-finance", label: "Import Finance", group: "Trade", path: "/import-finance", eligibilityName: "Import Finance", tone: "purple",
    headline: "Import finance for goods coming in",
    line: "Supplier documents and business banking. The bank decides.",
    pitch: "Hi, {{name}} from {{company}}.\nImporting goods? Share what, from where, and your city.\n{{phone}}\n{{link}}",
    reel: "Open: which goods.\nMiddle: supplier and city.\nClose: {{name}} · {{phone}}." },
  { id: "lc-bg", label: "LC / BG", group: "Trade", path: "/lc-bg", eligibilityName: "LC / BG", tone: "green",
    headline: "Letter of credit or bank guarantee",
    line: "Ask first whether the customer needs an LC or a BG. The bank decides whether to issue it.",
    pitch: "{{name}} from {{company}}.\nNeed an LC or a bank guarantee? Share the buyer or beneficiary and the city.\n{{phone}}\n{{link}}",
    reel: "Open: LC or BG.\nMiddle: the contract and the counterparty.\nClose: {{name}}, {{phone}}." },
  { id: "invoice-finance", label: "Invoice Financing", group: "Trade", path: "/invoice-financing", eligibilityName: "Invoice Financing", tone: "purple",
    headline: "Funding against unpaid invoices",
    line: "Invoices from business buyers, for a short cycle. No discount rate is quoted here.",
    pitch: "{{name}} · {{company}}\nUnpaid business invoices? Share the buyer type and city.\n{{phone}}\n{{link}}",
    reel: "Open: who has not paid.\nMiddle: invoice and buyer.\nClose: {{name}} · {{phone}}." },
  { id: "cash-credit", label: "Cash Credit", group: "Trade", path: "/cash-credit", eligibilityName: "Cash Credit (CC)", tone: "green",
    headline: "Cash credit on stock and dues",
    line: "Interest usually follows the amount used. Stock and banking come before any limit talk.",
    pitch: "Hi, {{name}} from {{company}}.\nLooking at cash credit? Share stock, banking, and city.\n{{phone}}\n{{link}}",
    reel: "Open: stock and receivables.\nMiddle: current account banking.\nClose: {{name}}, {{phone}}." },
  { id: "overdraft", label: "Overdraft", group: "Trade", path: "/overdraft", eligibilityName: "Overdraft (OD)", tone: "purple",
    headline: "Overdraft for a short business gap",
    line: "Against a current account or eligible security. A limit is not promised.",
    pitch: "{{name}} from {{company}}.\nNeed an overdraft? Tell me the account type and the city.\n{{phone}}\n{{link}}",
    reel: "Open: short gap, not a term loan.\nMiddle: account and business.\nClose: {{name}} · {{phone}}." },
  { id: "health-insurance", label: "Health Insurance", group: "Protection", path: "/insurance", tone: "green",
    headline: "Health cover, without a claim promise",
    line: "Who needs cover, and what is already insured. Waiting periods and claims stay with the insurer.",
    pitch: "{{name}} · {{company}}\nHealth insurance? Tell me who should be covered and the city.\n{{phone}}\n{{link}}",
    reel: "Open: family or one person.\nMiddle: existing cover.\nClose: {{name}}, {{phone}}. A claim is the insurer's decision." },
  { id: "life-insurance", label: "Life Insurance", group: "Protection", path: "/insurance", tone: "purple",
    headline: "Life cover, kept separate from a loan",
    line: "Term or a savings plan. Returns are not guaranteed, and RupeeDial is not the insurer.",
    pitch: "Hi, {{name}} from {{company}}.\nLooking at life cover? Share age band, city, and whether this is protection or savings.\n{{phone}}\n{{link}}",
    reel: "Open: protection or savings.\nMiddle: family and nominee.\nClose: {{name}} · {{phone}}." },
  { id: "motor-insurance", label: "Motor Insurance", group: "Protection", path: "/insurance", tone: "green",
    headline: "Motor cover for car or two-wheeler",
    line: "Vehicle number, type, and expiry. Third-party and own-damage are different. Claim settlement is not promised.",
    pitch: "{{name}} from {{company}}.\nMotor insurance due? Share vehicle type and the city.\n{{phone}}\n{{link}}",
    reel: "Open: car or two-wheeler.\nMiddle: new policy or renewal.\nClose: {{name}}, {{phone}}." },
  { id: "mutual-fund", label: "Mutual Funds", group: "Investments", path: "/check-eligibility", tone: "purple",
    headline: "Mutual funds, after the goal is clear",
    line: "Goal and time horizon first. Returns are not guaranteed. RupeeDial is not the fund house.",
    pitch: "{{name}} · {{company}}\nWant to talk about a mutual fund? Tell me the goal and how long you can stay invested.\n{{phone}}\n{{link}}",
    reel: "Open: the goal, not a return.\nMiddle: time horizon.\nClose: {{name}} · {{phone}}. Returns are not guaranteed." },
];

export const CATALOGUE_GROUPS: CatalogueGroup[] = ["Retail", "MSME", "Government", "Trade", "Protection", "Investments"];

export const PRODUCT_LABEL: Record<string, string> = Object.fromEntries(CATALOGUE.map((item) => [item.id, item.label]));

const SITE = "https://rupeedial.com";

function themeFor(tone: CatalogueItem["tone"]): TemplateTheme {
  return tone === "green" ? GREEN : PURPLE;
}

function buildTemplates(): MarketingTemplate[] {
  const rows: MarketingTemplate[] = [];
  CATALOGUE.forEach((item, index) => {
    const theme = themeFor(item.tone);
    const order = index + 1;
    rows.push({
      id: `post-${item.id}`,
      kind: "post",
      product: item.id,
      group: item.group,
      name: item.label,
      headline: item.headline,
      subheadline: item.group,
      body: item.line,
      cta: "Talk to me",
      theme,
      enabled: true,
      display_order: order,
    });
    rows.push({
      id: `wa-${item.id}`,
      kind: "whatsapp",
      product: item.id,
      group: item.group,
      name: item.label,
      headline: item.headline,
      subheadline: null,
      body: item.pitch,
      cta: "WhatsApp",
      theme,
      enabled: true,
      display_order: order,
    });
    rows.push({
      id: `reel-${item.id}`,
      kind: "reel",
      product: item.id,
      group: item.group,
      name: item.label,
      headline: item.headline,
      subheadline: "15–25 seconds · phone camera",
      body: item.reel,
      cta: "Message me",
      theme,
      enabled: true,
      display_order: order,
    });
  });
  return rows;
}

export const FALLBACK_TEMPLATES: MarketingTemplate[] = buildTemplates();

export function catalogueItem(id: string): CatalogueItem | undefined {
  return CATALOGUE.find((item) => item.id === id);
}

export function templatesByKind(kind: TemplateKind): MarketingTemplate[] {
  return FALLBACK_TEMPLATES.filter((template) => template.kind === kind);
}

export function productShareLink(productId: string, code: string, baseUrl = SITE): string {
  const item = catalogueItem(productId) ?? CATALOGUE[0];
  const url = new URL(item.eligibilityName ? "/check-eligibility" : item.path, baseUrl);
  if (code) url.searchParams.set("ref", code);
  if (item.eligibilityName) url.searchParams.set("product", item.eligibilityName);
  return url.toString();
}

export function personalize(text: string, branding: PartnerBranding): string {
  return text
    .replace(/\{\{name\}\}/g, branding.name)
    .replace(/\{\{phone\}\}/g, branding.phone)
    .replace(/\{\{company\}\}/g, branding.company)
    .replace(/\{\{link\}\}/g, branding.referralLink)
    .replace(/\{\{email\}\}/g, branding.email ?? "");
}

export function shareWhatsApp(text: string, phone?: string) {
  const url = phone
    ? `https://wa.me/${phone.replace(/\D/g, "")}?text=${encodeURIComponent(text)}`
    : `https://wa.me/?text=${encodeURIComponent(text)}`;
  window.open(url, "_blank", "noopener");
}

export function shareFacebook(url: string, quote?: string) {
  const u = `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(url)}${quote ? `&quote=${encodeURIComponent(quote)}` : ""}`;
  window.open(u, "_blank", "noopener");
}

export function shareTwitter(text: string, url: string) {
  const u = `https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}`;
  window.open(u, "_blank", "noopener");
}

export function shareLinkedIn(url: string) {
  const u = `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`;
  window.open(u, "_blank", "noopener");
}

export function shareTelegram(text: string, url: string) {
  const u = `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text)}`;
  window.open(u, "_blank", "noopener");
}

export function buildReferralLink(code: string, baseUrl?: string): string {
  const base =
    baseUrl ??
    (typeof window !== "undefined"
      ? (import.meta.env.VITE_PUBLIC_SITE_URL as string | undefined)?.replace(/\/$/, "") || SITE
      : SITE);
  return `${base}/check-eligibility?ref=${encodeURIComponent(code)}`;
}

export function generateReferralCode(name: string, userId: string): string {
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "").slice(0, 6) || "user";
  const tail = userId.replace(/-/g, "").slice(0, 5);
  return `${slug}${tail}`;
}

export function partnerBrandingFrom(
  user: { full_name?: string; phone?: string | null; email?: string; dsa_id?: string | null } | null,
  profile?: { firm_name?: string; slug?: string; public_url?: string | null; logo_url?: string | null } | null,
): PartnerBranding {
  const code = user?.dsa_id || profile?.slug || "partner";
  const link =
    profile?.public_url ||
    (profile?.slug ? `https://pro.rupeedial.com/${profile.slug}` : buildReferralLink(code));
  return {
    name: user?.full_name || "Partner",
    phone: user?.phone || "Add phone in profile",
    company: profile?.firm_name || "RupeeDial Partner",
    referralLink: link,
    email: user?.email,
    logo: profile?.logo_url,
  };
}

export function patternStyle(theme: TemplateTheme): CSSProperties {
  const a = theme.accent;
  const patterns: Record<string, string> = {
    diagonal: `repeating-linear-gradient(45deg, transparent, transparent 18px, ${a}14 18px, ${a}14 19px)`,
    dots: `radial-gradient(${a}30 1.5px, transparent 1.5px)`,
    waves: `radial-gradient(circle at 100% 0%, ${a}22 0%, transparent 42%), radial-gradient(circle at 0% 100%, ${a}18 0%, transparent 38%)`,
    luxury: `linear-gradient(135deg, ${a}10 0%, transparent 50%, ${a}10 100%)`,
    shield: `radial-gradient(circle at 50% 30%, ${a}25 0%, transparent 35%)`,
    grid: `linear-gradient(${a}14 1px, transparent 1px), linear-gradient(90deg, ${a}14 1px, transparent 1px)`,
    festive: `radial-gradient(circle at 20% 20%, ${a}30 0%, transparent 25%), radial-gradient(circle at 80% 80%, ${a}30 0%, transparent 25%)`,
  };
  const bgImage = theme.pattern ? patterns[theme.pattern] : undefined;
  const bgSize = theme.pattern === "dots" ? "18px 18px" : theme.pattern === "grid" ? "28px 28px" : undefined;
  return {
    backgroundColor: theme.bg,
    color: theme.text,
    backgroundImage: bgImage,
    backgroundSize: bgSize,
  };
}
