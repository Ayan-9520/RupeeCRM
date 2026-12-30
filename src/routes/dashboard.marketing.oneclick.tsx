import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useRef, useState } from "react";
import { Loader2 } from "lucide-react";
import { PostPreview } from "@/components/marketing/PostPreview";
import { ShareBar } from "@/components/marketing/ShareBar";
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

export const Route = createFileRoute("/dashboard/marketing/oneclick")({
  head: () => ({ meta: [{ title: "One Click Post — RupeeOne" }] }),
  component: OneClickPage,
});

function OneClickPage() {
  const { loading, marketingFull } = useBillingEntitlements();
  const [branding, setBranding] = useState(() => partnerBrandingFrom(getCrmUser()));
  const canvasRef = useRef<HTMLDivElement>(null);
  const posts = useMemo(() => templatesByKind("post"), []);
  const [group, setGroup] = useState<CatalogueGroup | "All">("All");
  const [idx, setIdx] = useState(0);
  const visible = group === "All" ? posts : posts.filter((item) => item.group === group);
  const selected = visible[idx % Math.max(visible.length, 1)];

  useEffect(() => {
    (async () => {
      const user = getCrmUser();
      const profile = await getPartnerProfile().catch(() => null);
      setBranding(partnerBrandingFrom(user, profile));
    })();
  }, []);

  useEffect(() => {
    setIdx(0);
  }, [group]);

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
        title="One-click post"
        description="A ready post for every product opens on Growth and Pro."
      />
    );
  }

  if (!selected) return null;

  const code = getCrmUser()?.dsa_id || "partner";
  const shareUrl = productShareLink(selected.product, code);
  const caption = [
    personalize(selected.headline, branding),
    personalize(selected.body || "", branding),
    `${branding.name} · ${branding.phone}`,
    shareUrl,
  ]
    .filter(Boolean)
    .join("\n");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold text-[#390A5D]">One-click post</h2>
          <p className="mt-1 text-sm text-[#5c4d72]">
            {visible.length} posts in this view. Next moves to the following product.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setIdx((value) => value + 1)}
          className="rounded-xl bg-[#10662A] px-4 py-2 text-sm font-semibold text-white"
        >
          Next product
        </button>
      </div>
      <CatalogueFilter value={group} onChange={setGroup} />
      <div className="flex flex-wrap gap-2">
        {visible.map((item, index) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setIdx(index)}
            className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${
              selected.id === item.id
                ? "border-[#390A5D] bg-[#390A5D] text-white"
                : "border-[#d8ecdd] bg-white text-[#390A5D]"
            }`}
          >
            {item.name}
          </button>
        ))}
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="min-w-0">
        <PostPreview canvasRef={canvasRef} template={selected} branding={{ ...branding, referralLink: shareUrl }} />
        </div>
        <div className="space-y-4 rounded-3xl border border-[#d8ecdd] bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[#10662A]">{selected.group}</p>
          <h3 className="font-display text-2xl font-bold text-[#390A5D]">{selected.name}</h3>
          <pre className="whitespace-pre-wrap font-sans text-sm leading-6 text-[#5c4d72]">{caption}</pre>
          <ShareBar
            targetRef={canvasRef}
            shareText={caption}
            shareUrl={shareUrl}
            filename={`rupeedial-${selected.product}.png`}
          />
        </div>
      </div>
    </div>
  );
}
