import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { Copy, Check, Loader2 } from "lucide-react";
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
  type MarketingTemplate,
} from "@/lib/marketing";
import { getCrmUser, getPartnerProfile } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/marketing/posts")({
  head: () => ({ meta: [{ title: "Marketing Posts — RupeeOne" }] }),
  component: PostsPage,
});

function PostsPage() {
  const { loading: entLoading, marketingBasic } = useBillingEntitlements();
  const [branding, setBranding] = useState(() => partnerBrandingFrom(getCrmUser()));
  const [selected, setSelected] = useState<MarketingTemplate | null>(null);
  const [group, setGroup] = useState<CatalogueGroup | "All">("All");
  const [copied, setCopied] = useState(false);
  const canvasRef = useRef<HTMLDivElement>(null);

  const allPosts = useMemo(() => templatesByKind("post"), []);
  const posts = group === "All" ? allPosts : allPosts.filter((item) => item.group === group);

  useEffect(() => {
    (async () => {
      const user = getCrmUser();
      const profile = await getPartnerProfile().catch(() => null);
      setBranding(partnerBrandingFrom(user, profile));
    })();
  }, []);

  useEffect(() => {
    if (!posts.length) return;
    if (!selected || !posts.some((item) => item.id === selected.id)) setSelected(posts[0]);
  }, [posts, selected]);

  if (entLoading) {
    return (
      <div className="grid place-items-center py-16">
        <Loader2 className="size-5 animate-spin text-[#10662A]" />
      </div>
    );
  }

  if (!marketingBasic) {
    return (
      <MarketingUpgradeGate
        title="Social posts"
        description="Activate a plan to create branded posts for every RupeeDial product."
      />
    );
  }

  if (!selected) return null;

  const user = getCrmUser();
  const shareUrl = productShareLink(selected.product, user?.dsa_id || "partner");
  const caption = [
    personalize(selected.headline, branding),
    personalize(selected.body || "", branding),
    `${branding.name} · ${branding.phone}`,
    shareUrl,
    "Lender or insurer decides approval and terms.",
  ]
    .filter(Boolean)
    .join("\n");

  const copyCaption = async () => {
    await navigator.clipboard.writeText(caption);
    setCopied(true);
    toast.success("Caption copied");
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="font-display text-xl font-bold text-[#390A5D]">Social posts</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">
          {allPosts.length} products. Your name and phone go on the post. Download and share.
        </p>
      </div>

      <CatalogueFilter value={group} onChange={setGroup} />

      <div className="flex flex-wrap gap-2">
        {posts.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => setSelected(item)}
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
          <button
            type="button"
            onClick={() => void copyCaption()}
            className="inline-flex items-center gap-2 rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
          >
            {copied ? <Check className="size-3.5 text-[#10662A]" /> : <Copy className="size-3.5" />}
            Copy caption
          </button>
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
