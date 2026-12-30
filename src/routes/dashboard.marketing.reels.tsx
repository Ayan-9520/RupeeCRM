import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { toast } from "sonner";
import { Copy, Check, Loader2 } from "lucide-react";
import { CatalogueFilter } from "@/components/marketing/CatalogueFilter";
import { MarketingUpgradeGate } from "@/components/marketing/MarketingUpgradeGate";
import { useBillingEntitlements } from "@/hooks/use-billing-entitlements";
import {
  templatesByKind,
  partnerBrandingFrom,
  personalize,
  productShareLink,
  type CatalogueGroup,
} from "@/lib/marketing";
import { getCrmUser, getPartnerProfile } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/marketing/reels")({
  head: () => ({ meta: [{ title: "Reels — RupeeOne" }] }),
  component: ReelsPage,
});

function ReelsPage() {
  const { loading, marketingFull } = useBillingEntitlements();
  const [branding, setBranding] = useState(() => partnerBrandingFrom(getCrmUser()));
  const [copied, setCopied] = useState<string | null>(null);
  const [group, setGroup] = useState<CatalogueGroup | "All">("All");
  const templates = useMemo(() => templatesByKind("reel"), []);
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

  if (!marketingFull) {
    return (
      <MarketingUpgradeGate
        title="Reel scripts"
        description="A reel script for every product opens on Growth and Pro."
      />
    );
  }

  const code = getCrmUser()?.dsa_id || "partner";

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-xl font-bold text-[#390A5D]">Reel scripts</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">
          {templates.length} scripts. Film on the phone, then post. No rate or approval line.
        </p>
      </div>
      <CatalogueFilter value={group} onChange={setGroup} />
      <div className="grid gap-3 lg:grid-cols-2">
        {visible.map((tpl) => {
          const link = productShareLink(tpl.product, code);
          const script = [
            personalize(tpl.headline, branding),
            personalize(tpl.subheadline || "", branding),
            personalize(tpl.body || "", branding),
            `CTA: ${tpl.cta} · ${branding.name} · ${branding.phone}`,
            link,
          ]
            .filter(Boolean)
            .join("\n");
          return (
            <div key={tpl.id} className="rounded-3xl border border-[#d8ecdd] bg-white p-5">
              <div className="flex items-center justify-between gap-3">
                <div className="font-semibold text-[#390A5D]">{tpl.name}</div>
                <span className="text-[11px] font-semibold uppercase tracking-wide text-[#10662A]">{tpl.group}</span>
              </div>
              <pre className="mt-3 whitespace-pre-wrap font-sans text-sm leading-6 text-[#5c4d72]">{script}</pre>
              <button
                type="button"
                onClick={async () => {
                  await navigator.clipboard.writeText(script);
                  setCopied(tpl.id);
                  toast.success("Script copied");
                  setTimeout(() => setCopied(null), 2000);
                }}
                className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
              >
                {copied === tpl.id ? <Check className="size-3.5 text-[#10662A]" /> : <Copy className="size-3.5" />}
                Copy script
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
}
