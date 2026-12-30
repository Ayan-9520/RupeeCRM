import { createFileRoute, Link } from "@tanstack/react-router";
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from "react";
import { toast } from "sonner";
import { Loader2, Save } from "lucide-react";
import { VisitingCardCanvas, type CardData } from "@/components/marketing/VisitingCardCanvas";
import { ShareBar } from "@/components/marketing/ShareBar";
import { CATALOGUE } from "@/lib/marketing";
import {
  getVisitingCard,
  saveVisitingCard,
  getPartnerProfile,
  type VisitingCardData,
} from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/marketing/card")({
  head: () => ({ meta: [{ title: "Visiting Card — RupeeOne" }] }),
  component: CardPage,
});

const DEFAULT_PRODUCTS = [
  "Personal Loan",
  "Home Loan",
  "Business Loan",
  "MSME Loan",
  "Auto Loan",
  "Education Loan",
  "Credit Card",
  "Health Insurance",
];

function CardPreview({ cardRef, data }: { cardRef: RefObject<HTMLDivElement | null>; data: CardData }) {
  const boxRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.4);

  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    const update = () => {
      const width = box.parentElement?.clientWidth || box.clientWidth;
      setScale(Math.min(1, width / 1050));
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={boxRef}
      className="relative w-full max-w-full overflow-hidden rounded-3xl border border-[#d8ecdd] bg-[#f5fcf7]"
      style={{ height: 600 * scale }}
    >
      <div className="origin-top-left" style={{ transform: `scale(${scale})`, width: 1050, height: 600 }}>
        <VisitingCardCanvas ref={cardRef} data={data} />
      </div>
    </div>
  );
}

function CardPage() {
  const cardRef = useRef<HTMLDivElement>(null);
  const [form, setForm] = useState<VisitingCardData | null>(null);
  const [selectedProducts, setSelectedProducts] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [profileUrl, setProfileUrl] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [card, profile] = await Promise.all([
        getVisitingCard(),
        getPartnerProfile().catch(() => null),
      ]);
      const qr =
        card.qr_target_url ||
        profile?.public_url ||
        (profile?.slug ? `https://pro.rupeedial.com/${profile.slug}` : "https://rupeedial.com");
      setForm({
        ...card,
        qr_target_url: qr,
        theme: {
          bg: card.theme?.bg || "#0D4F20",
          accent: card.theme?.accent || "#C8F5D4",
          text: card.theme?.text || "#ffffff",
        },
      });
      setSelectedProducts(card.products?.length ? card.products : DEFAULT_PRODUCTS);
      setProfileUrl(
        profile?.public_url ||
          (profile?.slug ? `https://pro.rupeedial.com/${profile.slug}` : null),
      );
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Could not load card");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const canvasData: CardData | null = useMemo(() => {
    if (!form) return null;
    return {
      full_name: form.full_name || "Partner",
      designation: form.designation,
      company_name: form.company_name || "RupeeDial Partner",
      phone: form.phone || "Add phone in profile",
      email: form.email,
      whatsapp: form.whatsapp,
      website: form.website || form.qr_target_url,
      city: form.city,
      photo_url: form.photo_url,
      logo_url: form.logo_url,
      products: selectedProducts,
      theme: form.theme,
      qrValue: form.qr_target_url || "https://rupeedial.com",
    };
  }, [form, selectedProducts]);

  const toggleProduct = (label: string) => {
    setSelectedProducts((current) =>
      current.includes(label) ? current.filter((item) => item !== label) : [...current, label],
    );
  };

  const onSave = async () => {
    if (!form) return;
    setSaving(true);
    try {
      const saved = await saveVisitingCard({
        designation: form.designation,
        company_name: form.company_name,
        phone: form.phone,
        email: form.email,
        whatsapp: form.whatsapp,
        website: form.website,
        city: form.city,
        logo_url: form.logo_url,
        products: selectedProducts,
        theme: form.theme,
        qr_target_url: form.qr_target_url,
      });
      setForm({ ...saved, full_name: form.full_name, theme: form.theme });
      toast.success("Card saved");
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  if (loading || !form || !canvasData) {
    return (
      <div className="grid place-items-center py-20">
        <Loader2 className="size-6 animate-spin text-[#10662A]" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold text-[#390A5D]">Visiting card</h2>
          <p className="mt-1 text-sm text-[#5c4d72]">Your name, phone, and the products you want on the card. QR opens the profile.</p>
        </div>
        <div className="flex gap-2">
          <Link to="/dashboard/profile" className="rounded-xl border border-[#d8ecdd] bg-white px-3 py-2 text-sm font-semibold text-[#390A5D]">
            Edit profile
          </Link>
          <button
            type="button"
            onClick={() => void onSave()}
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#10662A] px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {saving ? <Loader2 className="size-4 animate-spin" /> : <Save className="size-4" />}
            Save
          </button>
        </div>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-2">
        <div className="space-y-3 rounded-3xl border border-[#d8ecdd] bg-white p-5">
          {(
            [
              ["company_name", "Company"],
              ["designation", "Designation"],
              ["phone", "Phone"],
              ["email", "Email"],
              ["city", "City"],
              ["qr_target_url", "QR URL"],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="block text-sm">
              <span className="font-semibold text-[#390A5D]">{label}</span>
              <input
                value={(form[key] as string) || ""}
                onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                className="mt-1 w-full rounded-xl border border-[#d8ecdd] bg-[#f5fcf7] px-3 py-2"
              />
            </label>
          ))}
          <div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold text-[#390A5D]">Products on the card</span>
              <button
                type="button"
                onClick={() => setSelectedProducts(CATALOGUE.map((item) => item.label))}
                className="text-xs font-semibold text-[#10662A]"
              >
                Select all
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              {CATALOGUE.map((item) => {
                const on = selectedProducts.includes(item.label);
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => toggleProduct(item.label)}
                    className={`rounded-full border px-3 py-1 text-xs font-semibold ${
                      on ? "border-[#10662A] bg-[#10662A] text-white" : "border-[#d8ecdd] bg-white text-[#390A5D]"
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>
          {profileUrl && (
            <p className="text-xs text-[#5c4d72]">
              QR can open <span className="font-mono text-[#10662A]">{profileUrl}</span>
            </p>
          )}
        </div>

        <div className="min-w-0 space-y-3">
          <CardPreview cardRef={cardRef} data={canvasData} />
          <ShareBar
            targetRef={cardRef}
            shareText={`${canvasData.full_name} · ${canvasData.company_name}`}
            shareUrl={canvasData.qrValue}
            filename="rupeedial-card.png"
          />
        </div>
      </div>
    </div>
  );
}
