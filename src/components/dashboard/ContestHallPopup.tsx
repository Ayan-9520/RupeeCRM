import { Link } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { CRM_API_URL } from "@/lib/python-api";
import { useAuth } from "@/lib/auth-context";
import { isPlatformAdmin } from "@/lib/role-access";

type HallCard = {
  name: string;
  title: string;
  contest: string;
  target_value: number;
  travellers: number;
};

type Showcase = {
  title: string;
  tagline: string;
  start_on: string;
  end_on: string;
  message: string;
  hall: HallCard[];
  items: Array<{
    slug: string;
    title: string;
    slabs: Array<{ label: string; reward_destination: string; reward_title: string; target_value: number; voucher_amount?: number }>;
  }>;
};

const FALLBACK: Showcase = {
  title: "The Grand Reward Challenge 2027",
  tagline: "Dream. Perform. Explore.",
  start_on: "2027-01-01",
  end_on: "2027-03-31",
  message: "Demo preview. Launch contests stay draft until authorized publish.",
  hall: [
    { name: "Kerala", title: "Kerala Escape", contest: "Secured", target_value: 100000000, travellers: 1 },
    { name: "Phuket/Krabi", title: "Phuket Krabi", contest: "Secured", target_value: 150000000, travellers: 1 },
    { name: "Tashkent", title: "Tashkent Journey", contest: "Secured", target_value: 350000000, travellers: 2 },
    { name: "Singapore", title: "Singapore Journey", contest: "Secured", target_value: 500000000, travellers: 2 },
  ],
  items: [],
};

function inr(value: number) {
  const n = Number(value) || 0;
  if (n >= 1e7) return `₹${(n / 1e7).toFixed(n >= 1e8 ? 0 : 2).replace(/\.00$/, "")} Cr`;
  if (n >= 1e5) return `₹${(n / 1e5).toFixed(2).replace(/\.00$/, "")} L`;
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

export function ContestHallPopup() {
  const { role } = useAuth();
  const [open, setOpen] = useState(true);
  const [slide, setSlide] = useState(0);
  const [showcase, setShowcase] = useState<Showcase>(FALLBACK);
  const href = isPlatformAdmin(role)
    ? "/dashboard/admin/contests"
    : role === "dsa" || role === "affiliate"
      ? "/dashboard/contests"
      : role === "caller" || role === "coordinator"
        ? "/dashboard/contest-monitor"
        : "/dashboard";

  useEffect(() => {
    fetch(`${CRM_API_URL}/api/public/contests/showcase`)
      .then((res) => (res.ok ? res.json() : FALLBACK))
      .then((data: Showcase) => setShowcase(data?.hall?.length ? data : FALLBACK))
      .catch(() => setShowcase(FALLBACK));
  }, []);

  const cards = showcase.hall || [];
  const visible = useMemo(() => cards.slice(slide, slide + 4), [cards, slide]);
  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[140] grid place-items-center bg-[#06180d]/72 p-3 backdrop-blur-[3px] sm:p-6" role="dialog" aria-modal="true" aria-labelledby="crm-contest-popup-title">
      <div className="relative max-h-[92vh] w-full max-w-5xl overflow-y-auto rounded-[32px] bg-white shadow-[0_40px_100px_rgba(57,10,93,0.32)] ring-1 ring-white/50">
        <button type="button" onClick={() => setOpen(false)} className="absolute right-4 top-4 z-20 grid size-10 place-items-center rounded-full bg-white text-[#390A5D] shadow-lg ring-1 ring-[#d8ecdd]" aria-label="Close contest popup">
          <X className="size-4" />
        </button>
        <div className="relative overflow-hidden bg-[linear-gradient(135deg,#0b3d1c_0%,#10672B_46%,#390A5D_100%)] px-4 pb-6 pt-8 text-white sm:px-8">
          <div className="pointer-events-none absolute -left-10 top-8 h-36 w-36 rounded-full bg-white/10 blur-2xl" aria-hidden />
          <div className="pointer-events-none absolute -right-8 bottom-0 h-40 w-40 rounded-full bg-[#B0E9B2]/20 blur-2xl" aria-hidden />
          <p className="text-center text-[11px] font-bold uppercase tracking-[0.32em] text-[#B0E9B2]">Hall of Fame</p>
          <h2 id="crm-contest-popup-title" className="mt-2 text-center font-display text-2xl font-extrabold text-white sm:text-4xl">
            {showcase.title}
          </h2>
          <p className="mt-2 text-center text-sm text-white/80">
            {showcase.tagline} · {showcase.start_on} – {showcase.end_on}
          </p>
          <div className="mt-5 flex items-center gap-2">
            <button type="button" className="grid size-9 shrink-0 place-items-center rounded-full bg-white text-[#10672B] shadow-md" onClick={() => setSlide((value) => Math.max(0, value - 1))} aria-label="Previous rewards">
              ‹
            </button>
            <div className="grid min-w-0 flex-1 grid-cols-2 gap-3 md:grid-cols-4">
              {(visible.length ? visible : cards.slice(0, 4)).map((card) => (
                <div key={`${card.contest}-${card.title}`} className="rounded-2xl border border-white/20 bg-white/95 p-3 text-center shadow-[0_12px_30px_rgba(6,24,13,0.18)]">
                  <div className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-[#F4FBF6] ring-1 ring-[#d8ecdd]">
                    <img src="/contest-trophy.png" alt="" className="h-10 w-10 object-contain" />
                  </div>
                  <p className="mt-2 text-sm font-extrabold text-[#390A5D]">{card.name}</p>
                  <p className="text-xs font-semibold text-[#10672B]">{card.title}</p>
                  <p className="mt-1 text-[11px] text-[#5c4d72]">
                    {card.contest} · {inr(card.target_value)}
                    {card.travellers ? ` · ${card.travellers} traveller${card.travellers === 1 ? "" : "s"}` : ""}
                  </p>
                </div>
              ))}
            </div>
            <button type="button" className="grid size-9 shrink-0 place-items-center rounded-full bg-white text-[#10672B] shadow-md" onClick={() => setSlide((value) => Math.min(Math.max(0, cards.length - 4), value + 1))} aria-label="Next rewards">
              ›
            </button>
          </div>
        </div>
        <div className="bg-[#F7F4FB] px-4 py-5 sm:px-8">
          <div className="grid gap-3 md:grid-cols-2">
            {(showcase.items || []).slice(0, 2).map((contest) => (
              <div key={contest.slug} className="overflow-hidden rounded-2xl border border-[#eadff3] bg-white shadow-sm">
                <div className="bg-[#390A5D] px-4 py-2.5 text-sm font-extrabold text-white">
                  {contest.title.includes("Used Car") ? "Used Car Loan Contest" : "Secured Loan Contest"}
                </div>
                <div className="divide-y divide-[#efe7f5]">
                  {(contest.slabs || []).slice(0, 4).map((slab) => (
                    <div key={slab.label} className="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
                      <span className="font-semibold text-[#390A5D]">
                        {slab.reward_destination} · {slab.reward_title}
                      </span>
                      <span className="rounded-full bg-[#F4FBF6] px-2.5 py-0.5 text-xs font-extrabold text-[#10672B]">{inr(slab.target_value || slab.voucher_amount || 0)}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
          <p className="mt-3 text-center text-xs font-semibold text-[#5c4d72]">{showcase.message}</p>
          <div className="mt-4 flex flex-wrap justify-center gap-3">
            <Link to={href} onClick={() => setOpen(false)} className="rounded-full bg-[#10672B] px-5 py-2.5 text-sm font-bold text-white shadow-[0_10px_24px_rgba(16,103,43,0.28)]">
              Open contest desk
            </Link>
            <button type="button" onClick={() => setOpen(false)} className="rounded-full border border-[#390A5D]/15 bg-white px-5 py-2.5 text-sm font-bold text-[#390A5D]">
              Continue
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
