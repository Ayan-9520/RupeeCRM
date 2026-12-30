import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Copy, Check, Loader2, MessageCircle } from "lucide-react";
import { CatalogueFilter } from "@/components/marketing/CatalogueFilter";
import { MarketingUpgradeGate } from "@/components/marketing/MarketingUpgradeGate";
import { useBillingEntitlements } from "@/hooks/use-billing-entitlements";
import {
  templatesByKind,
  partnerBrandingFrom,
  personalize,
  productShareLink,
  shareWhatsApp,
  type CatalogueGroup,
} from "@/lib/marketing";
import { getCrmUser, getPartnerProfile } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/marketing/whatsapp")({
  head: () => ({ meta: [{ title: "WhatsApp — RupeeOne" }] }),
  component: WhatsAppPage,
});

function WhatsAppPage() {
  const { loading, marketingBasic } = useBillingEntitlements();
  const [branding, setBranding] = useState(() => partnerBrandingFrom(getCrmUser()));
  const [copied, setCopied] = useState<string | null>(null);
  const [group, setGroup] = useState<CatalogueGroup | "All">("All");
  const templates = useMemo(() => templatesByKind("whatsapp"), []);
  const visible = group === "All" ? templates : templates.filter((item) => item.group === group);

  useEffect(() => {
    (async () => {
      const user = getCrmUser();
      const profile = await getPartnerProfile().catch(() => null);
      setBranding(partnerBrandingFrom(user, profile));
    })();
  }, []);

  if (loading) {
    return (
      <div className="grid place-items-center py-16">
        <Loader2 className="size-5 animate-spin text-[#10662A]" />
      </div>
    );
  }

  if (!marketingBasic) {
    return (
      <MarketingUpgradeGate
        title="WhatsApp campaigns"
        description="Activate a plan to personalize a message for every product."
      />
    );
  }

  const code = getCrmUser()?.dsa_id || "partner";

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-xl font-bold text-[#390A5D]">WhatsApp templates</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">
          {templates.length} messages for {branding.name}. Each one opens WhatsApp with the text ready.
        </p>
      </div>
      <CatalogueFilter value={group} onChange={setGroup} />
      <div className="grid gap-3 lg:grid-cols-2">
        {visible.map((tpl) => {
          const link = productShareLink(tpl.product, code);
          const body = personalize(tpl.body || tpl.headline, { ...branding, referralLink: link });
          return (
            <div key={tpl.id} className="rounded-3xl border border-[#d8ecdd] bg-white p-5 shadow-[0_8px_24px_rgba(16,102,42,0.04)]">
              <div className="flex items-center justify-between gap-3">
                <div className="font-semibold text-[#390A5D]">{tpl.name}</div>
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[#10662A]">{tpl.group}</span>
              </div>
              <pre className="mt-3 whitespace-pre-wrap font-sans text-sm leading-6 text-[#5c4d72]">{body}</pre>
              <div className="mt-4 flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => shareWhatsApp(body)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-[#10662A] px-3 py-2 text-xs font-semibold text-white"
                >
                  <MessageCircle className="size-3.5" /> Open WhatsApp
                </button>
                <button
                  type="button"
                  onClick={async () => {
                    await navigator.clipboard.writeText(body);
                    setCopied(tpl.id);
                    toast.success("Copied");
                    setTimeout(() => setCopied(null), 2000);
                  }}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
                >
                  {copied === tpl.id ? <Check className="size-3.5 text-[#10662A]" /> : <Copy className="size-3.5" />}
                  Copy
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
