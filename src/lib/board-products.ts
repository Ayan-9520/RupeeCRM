import { CATALOGUE, CATALOGUE_GROUPS, type CatalogueGroup } from "@/lib/marketing";
import type { ProductCategory } from "@/lib/products";

export type BoardProduct = {
  id: string;
  label: string;
  group: CatalogueGroup;
  category: ProductCategory;
  subtype: string;
  loanType: string;
  aliases: string[];
};

const LEGACY: Record<string, { subtype: string; loanType: string; aliases: string[] }> = {
  "personal-loan": { subtype: "loan_personal", loanType: "personal", aliases: ["loan_personal", "personal", "personal loan"] },
  "home-loan": { subtype: "home_loan", loanType: "home", aliases: ["home_loan", "loan_home", "home", "home loan"] },
  lap: { subtype: "loan_lap", loanType: "lap", aliases: ["loan_lap", "lap", "loan against property"] },
  "auto-loan": { subtype: "loan_auto_new", loanType: "auto", aliases: ["loan_auto_new", "loan_auto", "auto", "auto loan"] },
  "education-loan": { subtype: "education_loan", loanType: "education", aliases: ["education_loan", "loan_education", "education", "education loan"] },
  "msme-loan": { subtype: "loan_msme", loanType: "msme", aliases: ["loan_msme", "msme", "msme loan"] },
  "mudra-loan": { subtype: "loan_mudra", loanType: "mudra", aliases: ["loan_mudra", "mudra", "mudra loan"] },
  "machinery-loan": { subtype: "machinery_loan", loanType: "machinery", aliases: ["machinery_loan", "machinery", "machinery loan"] },
  "business-loan": { subtype: "business-loan", loanType: "business", aliases: ["business-loan", "loan_business", "business", "business loan"] },
  "working-capital": { subtype: "working_capital", loanType: "working_capital", aliases: ["working_capital", "working capital"] },
  "startup-loan": { subtype: "startup_loan", loanType: "startup", aliases: ["startup_loan", "startup", "startup business loan"] },
  cgtmse: { subtype: "cgtmse", loanType: "cgtmse", aliases: ["cgtmse", "cgtmse loan"] },
  pmegp: { subtype: "pmegp", loanType: "pmegp", aliases: ["pmegp", "pmegp loan"] },
  "standup-india": { subtype: "standup_india", loanType: "standup", aliases: ["standup_india", "stand-up india", "standup india"] },
  "subsidy-msme": { subtype: "subsidy_msme", loanType: "subsidy", aliases: ["subsidy_msme", "subsidy linked msme"] },
  "export-finance": { subtype: "export_finance", loanType: "export", aliases: ["export_finance", "export finance"] },
  "import-finance": { subtype: "import_finance", loanType: "import", aliases: ["import_finance", "import finance"] },
  "lc-bg": { subtype: "lc_bg", loanType: "lc_bg", aliases: ["lc_bg", "lc / bg", "lc bg"] },
  "invoice-finance": { subtype: "invoice_finance", loanType: "invoice", aliases: ["invoice_finance", "invoice financing"] },
  "cash-credit": { subtype: "cash_credit", loanType: "cash_credit", aliases: ["cash_credit", "loan_business_cash_credit", "cash credit"] },
  overdraft: { subtype: "overdraft", loanType: "overdraft", aliases: ["overdraft", "overdraft (od)"] },
  "credit-card": { subtype: "credit_card", loanType: "credit_card", aliases: ["credit_card", "cc_lifetime_free", "credit card"] },
  "health-insurance": { subtype: "health_insurance", loanType: "health_insurance", aliases: ["health_insurance", "health insurance"] },
  "life-insurance": { subtype: "life_insurance", loanType: "life_insurance", aliases: ["life_insurance", "life insurance"] },
  "motor-insurance": { subtype: "motor_insurance", loanType: "motor_insurance", aliases: ["motor_insurance", "motor insurance"] },
  "mutual-fund": { subtype: "mutual_fund", loanType: "mutual_fund", aliases: ["mutual_fund", "investment", "mutual funds"] },
};

function categoryFor(id: string): ProductCategory {
  if (id === "credit-card") return "credit_card";
  if (id === "mutual-fund") return "investment";
  if (id.endsWith("-insurance")) return "insurance";
  return "loan";
}

export const BOARD_PRODUCTS: BoardProduct[] = CATALOGUE.map((item) => {
  const legacy = LEGACY[item.id];
  return {
    id: item.id,
    label: item.label,
    group: item.group,
    category: categoryFor(item.id),
    subtype: legacy?.subtype ?? item.id.replaceAll("-", "_"),
    loanType: legacy?.loanType ?? item.id.replaceAll("-", "_"),
    aliases: [...new Set([item.id, item.label, ...(legacy?.aliases ?? [])])],
  };
});

export const BOARD_PRODUCT_GROUPS = CATALOGUE_GROUPS;

function norm(value: string) {
  return value.toLowerCase().replace(/[^a-z0-9]+/g, "");
}

export function boardProduct(id: string) {
  return BOARD_PRODUCTS.find((item) => item.id === id) ?? BOARD_PRODUCTS[0];
}

export function leadMatchesBoardProduct(
  lead: { product_subtype?: string | null; loan_type?: string | null; product_category?: string | null },
  productId: string,
) {
  const product = BOARD_PRODUCTS.find((item) => item.id === productId);
  if (!product) return false;
  const values = [lead.product_subtype, lead.loan_type].map((value) => norm(value || "")).filter(Boolean);
  return product.aliases.some((alias) => {
    const key = norm(alias);
    return values.some((value) => value === key || (key.length >= 5 && value.includes(key)));
  });
}
