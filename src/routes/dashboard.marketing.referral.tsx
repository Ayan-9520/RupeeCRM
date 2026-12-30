import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Copy, Check, Loader2, ExternalLink } from "lucide-react";
import { MarketingUpgradeGate } from "@/components/marketing/MarketingUpgradeGate";
import { useBillingEntitlements } from "@/hooks/use-billing-entitlements";
import { CATALOGUE, CATALOGUE_GROUPS, buildReferralLink, productShareLink, shareWhatsApp } from "@/lib/marketing";
import { getCrmUser, getPartnerProfile } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/marketing/referral")({
  head: () => ({ meta: [{ title: "Referral Link — RupeeOne" }] }),
  component: ReferralPage,
});

function ReferralPage() {
  const { loading, marketingBasic } = useBillingEntitlements();
  const user = getCrmUser();
  const [profileUrl, setProfileUrl] = useState<string | null>(null);
  const [firm, setFirm] = useState("RupeeDial Partner");
  const [copied, setCopied] = useState<string | null>(null);

  const code = user?.dsa_id || user?.email?.split("@")[0] || "partner";
  const primary = buildReferralLink(code);

  useEffect(() => {
    (async () => {
      const profile = await getPartnerProfile().catch(() => null);
      if (profile?.public_url) setProfileUrl(profile.public_url);
      else if (profile?.slug) setProfileUrl(`https://pro.rupeedial.com/${profile.slug}`);
      if (profile?.firm_name) setFirm(profile.firm_name);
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
        title="Referral links"
        description="Activate any plan to get a link for every product."
      />
    );
  }

  const invite = `Hi, I'm ${user?.full_name || "your RupeeDial partner"} from ${firm}. Check eligibility here: ${profileUrl || primary}`;

  const copy = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopied(id);
    toast.success("Copied");
    setTimeout(() => setCopied(null), 2000);
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="font-display text-xl font-bold text-[#390A5D]">Referral links</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">
          {CATALOGUE.length} product links. Ref code: <span className="font-mono text-[#10662A]">{code}</span>
        </p>
      </div>

      <div className="rounded-3xl border border-[#d8ecdd] bg-white p-5">
        <div className="text-xs font-semibold uppercase tracking-[0.14em] text-[#10662A]">Primary</div>
        <div className="mt-2 break-all font-mono text-sm text-[#390A5D]">{primary}</div>
        <div className="mt-3 flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => void copy("primary", primary)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
          >
            {copied === "primary" ? <Check className="size-3.5 text-[#10662A]" /> : <Copy className="size-3.5" />}
            Copy
          </button>
          <button
            type="button"
            onClick={() => shareWhatsApp(invite)}
            className="rounded-xl bg-[#10662A] px-3 py-2 text-xs font-semibold text-white"
          >
            WhatsApp invite
          </button>
        </div>
      </div>

      {profileUrl && (
        <div className="rounded-3xl border border-[#d8ecdd] bg-[#E8F7EC] p-5">
          <div className="text-xs font-semibold uppercase tracking-[0.14em] text-[#10662A]">Public profile</div>
          <a href={profileUrl} target="_blank" rel="noreferrer" className="mt-2 inline-flex items-center gap-1 break-all font-mono text-sm text-[#10662A]">
            {profileUrl} <ExternalLink className="size-3" />
          </a>
          <div className="mt-3">
            <button
              type="button"
              onClick={() => void copy("profile", profileUrl)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#d8ecdd] bg-white px-3 py-2 text-xs font-semibold text-[#390A5D]"
            >
              {copied === "profile" ? <Check className="size-3.5 text-[#10662A]" /> : <Copy className="size-3.5" />}
              Copy profile URL
            </button>
            <Link to="/dashboard/profile" className="ml-3 text-xs font-semibold text-[#10662A] underline">
              Edit profile
            </Link>
          </div>
        </div>
      )}

      {CATALOGUE_GROUPS.map((group) => (
        <div key={group}>
          <div className="mb-2 text-sm font-semibold text-[#390A5D]">{group}</div>
          <ul className="grid gap-2 md:grid-cols-2">
            {CATALOGUE.filter((item) => item.group === group).map((item) => {
              const url = productShareLink(item.id, code);
              return (
                <li key={item.id} className="flex items-center justify-between gap-3 rounded-2xl border border-[#d8ecdd] bg-white px-4 py-3">
                  <div>
                    <div className="text-sm font-semibold text-[#390A5D]">{item.label}</div>
                    <div className="max-w-[240px] truncate font-mono text-[11px] text-[#5c4d72]">{url}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void copy(item.id, url)}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[#10662A]"
                  >
                    {copied === item.id ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
                    Copy
                  </button>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}
