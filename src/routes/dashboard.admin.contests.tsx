import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Award, Loader2, Target, Trophy, Users, Wallet } from "lucide-react";
import { request, requestBlob } from "@/lib/python-api";
import { ContestHeroCard, prettyContestDates } from "@/components/dashboard/ContestDashboardBanner";
import { ContestLeaderboardPanel } from "@/components/dashboard/ContestLeaderboardPanel";
import { ContestMatrixPanel } from "@/components/dashboard/ContestMatrixPanel";

export const Route = createFileRoute("/dashboard/admin/contests")({
  head: () => ({ meta: [{ title: "Contests & Rewards — RupeeDial" }] }),
  component: ContestCentrePage,
});

type Contest = {
  id: string;
  title: string;
  status: string;
  start_on: string;
  end_on: string;
  pdd_deadline: string;
  winner_announce_on: string;
  travel_start: string;
  travel_end: string;
  qualifier_target: number;
  budget_amount: number;
  qualified: number;
  pending_pdd: number;
  pending_winners: number;
  liability: number;
  products?: string[];
  terms?: string;
  tagline?: string;
  description?: string;
  travel_package?: string;
  eligible_lenders?: string[];
  eligible_partner_categories?: string[];
  website_visible?: boolean;
  mobile_visible?: boolean;
  rules?: {
    allow_overlap?: boolean;
    cumulative_rewards?: boolean;
    badges?: Array<{ key: string; name: string; kind?: string; threshold?: number }>;
    website_promo?: {
      strip_text?: string;
      popup_enabled?: boolean;
      popup_delay_seconds?: number;
      popup_frequency_hours?: number;
      floating_trophy?: boolean;
    };
  };
  slabs?: Array<{
    id: string;
    label: string;
    target_value: number;
    reward_title: string;
    reward_destination: string;
    reward_cost: number;
    badge_key?: string;
    sort_order?: number;
    travellers?: number;
    reward_kind?: string;
    min_value?: number;
    max_value?: number;
    voucher_amount?: number;
    voucher_quantity?: number;
  }>;
};

type Overview = {
  contests: Contest[];
  budget_amount: number;
  liability: number;
  remaining_budget: number;
  pending_winners: number;
  draft_locked: boolean;
};

function inr(value: number) {
  return `₹${Math.round(value || 0).toLocaleString("en-IN")}`;
}

function ContestCentrePage() {
  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [overview, setOverview] = useState<Overview | null>(null);
  const [matrix, setMatrix] = useState<Array<{ contest: Contest; rows: Array<Record<string, unknown>> }>>([]);
  const [winners, setWinners] = useState<Array<Record<string, unknown>>>([]);
  const [boards, setBoards] = useState<Array<{ contest_id: string; title: string; status: string; rows: Array<Record<string, unknown>> }>>([]);
  const [notes, setNotes] = useState<{
    channels: Array<Record<string, unknown>>;
    events: Array<Record<string, unknown>>;
    deliveries: Array<Record<string, unknown>>;
    templates?: Record<string, Record<string, { title: string; body: string }>>;
    rules?: Array<Record<string, unknown>>;
  }>({
    channels: [],
    events: [],
    deliveries: [],
  });
  const [boardContest, setBoardContest] = useState("");
  const [boardStatus, setBoardStatus] = useState("");
  const [boardCity, setBoardCity] = useState("");
  const [matrixContest, setMatrixContest] = useState("");
  const [matrixStatus, setMatrixStatus] = useState("");
  const [matrixNear, setMatrixNear] = useState("");
  const [matrixCity, setMatrixCity] = useState("");
  const [finance, setFinance] = useState<{ items: Array<Record<string, unknown>>; over_budget?: boolean; negative_profit?: boolean }>({ items: [] });
  const [promo, setPromo] = useState<Array<Record<string, unknown>>>([]);
  const [analytics, setAnalytics] = useState<Record<string, unknown>>({});
  const [preview, setPreview] = useState<"desktop" | "mobile">("desktop");
  const [sim, setSim] = useState<Record<string, unknown> | null>(null);

  async function reload() {
    const next = await request<Overview>("/api/contest-centre/overview");
    const [nextMatrix, nextWinners, nextNotes, nextBoards, nextFinance, nextPromo, nextAnalytics] = await Promise.all([
      request<{ items: Array<{ contest: Contest; rows: Array<Record<string, unknown>> }> }>("/api/contest-centre/matrix"),
      request<{ items: Array<Record<string, unknown>> }>("/api/contest-centre/winners"),
      request<{
        channels: Array<Record<string, unknown>>;
        events: Array<Record<string, unknown>>;
        deliveries: Array<Record<string, unknown>>;
        templates?: Record<string, Record<string, { title: string; body: string }>>;
        rules?: Array<Record<string, unknown>>;
      }>("/api/contest-centre/notifications"),
      request<{ items: Array<{ contest_id: string; title: string; status: string; rows: Array<Record<string, unknown>> }> }>("/api/contest-centre/leaderboard"),
      request<{ items: Array<Record<string, unknown>>; over_budget?: boolean; negative_profit?: boolean }>("/api/contest-centre/finance"),
      request<{ items: Array<Record<string, unknown>> }>("/api/contest-centre/promo"),
      request<Record<string, unknown>>("/api/contest-centre/analytics"),
    ]);
    setOverview(next);
    setMatrix(nextMatrix.items);
    setWinners(nextWinners.items);
    setNotes(nextNotes);
    setBoards(nextBoards.items);
    setFinance(nextFinance);
    setPromo(nextPromo.items);
    setAnalytics(nextAnalytics);
  }

  useEffect(() => {
    reload()
      .catch((error) => toast.error(error instanceof Error ? error.message : "Could not load contest centre"))
      .finally(() => setLoading(false));
  }, []);

  if (loading || !overview) {
    return (
      <div className="py-16 grid place-items-center">
        <Loader2 className="size-5 animate-spin text-[#10672B]" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#390A5D] flex items-center gap-2">
            <Trophy className="size-6 text-[#10672B]" /> Contest & Rewards Centre
          </h1>
          <p className="text-sm text-[#5c4d72]">Drive business, engage partners, and reward top performers.</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            className="rounded-xl bg-[#10672B] px-4 py-2 text-sm font-semibold text-white"
            onClick={async () => {
              try {
                await request("/api/contest-centre/recompute", { method: "POST" });
                await reload();
                toast.success("Qualification engine recomputed");
              } catch (error) {
                toast.error(error instanceof Error ? error.message : "Could not recompute");
              }
            }}
          >
            Recompute
          </button>
          <button
            type="button"
            className="rounded-xl border border-[#d8ecdd] px-4 py-2 text-sm font-semibold text-[#390A5D]"
            onClick={async () => {
              const blob = await requestBlob("/api/contest-centre/reports.csv");
              const url = URL.createObjectURL(blob);
              const link = document.createElement("a");
              link.href = url;
              link.download = "contest-mis.csv";
              link.click();
              URL.revokeObjectURL(url);
            }}
          >
            Export MIS
          </button>
        </div>
      </div>

      {overview.contests[0] ? (
        <ContestHeroCard
          dates={prettyContestDates(
            overview.contests.find((row) => row.title.includes("Secured"))?.start_on || "2027-01-01",
            overview.contests.find((row) => row.title.includes("Secured"))?.end_on || "2027-03-31",
          )}
        />
      ) : null}

      <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          [Users, "Qualified DSAs", String(overview.contests.reduce((sum, row) => sum + Number(row.qualified || 0), 0))],
          [Award, "Pending PDD", String(overview.contests.reduce((sum, row) => sum + Number(row.pending_pdd || 0), 0))],
          [Target, "Target Qualifiers", String(overview.contests.find((row) => row.title.includes("Secured"))?.qualifier_target || 50)],
          [Wallet, "Contest Budget", inr(overview.budget_amount)],
          [Trophy, "Estimated Liability", inr(overview.liability)],
          [Award, "Pending winners", String(overview.pending_winners)],
        ].map(([Icon, label, value]) => (
          <div key={String(label)} className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_8px_18px_rgba(16,103,43,0.05)]">
            <Icon className="size-5 text-[#10672B]" />
            <div className="mt-2 text-xs font-semibold uppercase tracking-wide text-[#5c4d72]">{String(label)}</div>
            <div className="mt-1 text-xl font-bold text-[#10672B]">{String(value)}</div>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        {["overview", "configure", "matrix", "leaderboard", "winners", "finance", "promo", "analytics", "notifications"].map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={`rounded-full px-4 py-2 text-sm font-semibold ${tab === item ? "bg-[#10672B] text-white" : "bg-[#EAF6EE] text-[#10672B]"}`}
          >
            {item}
          </button>
        ))}
      </div>

      {tab === "overview" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {overview.contests.filter((contest) => contest.start_on && contest.end_on).map((contest) => (
            <div key={contest.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-5 space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="font-display text-lg font-bold text-[#390A5D]">{contest.title}</h2>
                  <p className="text-xs text-[#5c4d72]">
                    {contest.start_on} to {contest.end_on} · PDD {contest.pdd_deadline} · Winners {contest.winner_announce_on}
                  </p>
                </div>
                <span className="rounded-full bg-[#EAF6EE] px-3 py-1 text-xs font-bold uppercase text-[#10672B]">{contest.status}</span>
              </div>
              <p className="text-sm text-[#5c4d72]">
                Travel {contest.travel_start} to {contest.travel_end} · Target {contest.qualifier_target} qualifiers · Qualified {contest.qualified} · Pending PDD {contest.pending_pdd}
              </p>
              <div className="space-y-2">
                {(contest.slabs || []).map((slab) => (
                  <div key={slab.id || slab.label} className="flex items-center justify-between rounded-xl bg-[#f5fcf7] px-3 py-2 text-sm">
                    <span className="font-semibold text-[#390A5D]">
                      {slab.reward_kind === "voucher"
                        ? `${slab.reward_title} · ${inr(slab.min_value || slab.target_value)}–${inr(slab.max_value || 0)}`
                        : `${slab.reward_destination} · ${slab.reward_title} · ${slab.travellers || 1} traveller${(slab.travellers || 1) === 1 ? "" : "s"}`}
                    </span>
                    <span className="text-[#10672B]">
                      {slab.reward_kind === "voucher" ? inr(slab.voucher_amount || slab.reward_cost) : inr(slab.target_value)} · cost {inr(slab.reward_cost)}
                    </span>
                  </div>
                ))}
              </div>
              <p className="text-xs text-[#5c4d72]">Liability {inr(contest.liability)} of budget {inr(contest.budget_amount)}. Status {contest.status}.</p>
            </div>
          ))}
        </div>
      ) : null}

      {tab === "configure" ? (
        <div className="space-y-4">
          <p className="text-sm text-[#5c4d72]">Launch contests stay draft until an authorized admin publishes them. Slabs, travellers, voucher rules, costs and budgets remain editable while the contest is draft or paused.</p>
          {overview.contests.filter((contest) => contest.start_on && contest.end_on).map((contest) => (
            <form
              key={contest.id}
              className="rounded-2xl border border-[#d8ecdd] bg-white p-5 space-y-3"
              onSubmit={async (event) => {
                event.preventDefault();
                const form = new FormData(event.currentTarget);
                try {
                  await request(`/api/contests/${contest.id}`, {
                    method: "PUT",
                    body: JSON.stringify({
                      title: String(form.get("title") || contest.title),
                      status: contest.status === "published" || contest.status === "active" ? contest.status : "draft",
                      start_on: String(form.get("start_on") || contest.start_on),
                      end_on: String(form.get("end_on") || contest.end_on),
                      pdd_deadline: String(form.get("pdd_deadline") || contest.pdd_deadline),
                      winner_announce_on: String(form.get("winner_announce_on") || contest.winner_announce_on),
                      travel_start: String(form.get("travel_start") || contest.travel_start),
                      travel_end: String(form.get("travel_end") || contest.travel_end),
                      qualifier_target: Number(form.get("qualifier_target") || contest.qualifier_target),
                      budget_amount: Number(form.get("budget_amount") || contest.budget_amount),
                      tagline: String(form.get("tagline") || contest.tagline || ""),
                      description: String(form.get("description") || contest.description || ""),
                      travel_package: String(form.get("travel_package") || contest.travel_package || ""),
                      products: String(form.get("products") || "")
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean),
                      eligible_lenders: String(form.get("eligible_lenders") || "")
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean),
                      eligible_partner_categories: String(form.get("eligible_partner_categories") || "")
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean),
                      terms: String(form.get("terms") || contest.terms || ""),
                      require_pdd: true,
                      website_visible: contest.website_visible || false,
                      mobile_visible: contest.mobile_visible || false,
                      rules: {
                        ...(contest.rules || {}),
                        allow_overlap: form.get("allow_overlap") === "on",
                        cumulative_rewards: form.get("cumulative_rewards") === "on",
                        badges: (contest.rules?.badges || []).map((badge) => ({
                          ...badge,
                          name: String(form.get(`badge_name_${badge.key}`) || badge.name),
                          threshold: badge.kind === "percent" ? Number(form.get(`badge_threshold_${badge.key}`) || badge.threshold || 0) : badge.threshold,
                        })),
                        website_promo: {
                          ...(contest.rules?.website_promo || {}),
                          strip_text: String(form.get("strip_text") || contest.rules?.website_promo?.strip_text || ""),
                          popup_enabled: form.get("popup_enabled") === "on",
                          popup_delay_seconds: Number(form.get("popup_delay_seconds") || contest.rules?.website_promo?.popup_delay_seconds || 5),
                          popup_frequency_hours: Number(form.get("popup_frequency_hours") || contest.rules?.website_promo?.popup_frequency_hours || 24),
                          floating_trophy: form.get("floating_trophy") === "on",
                        },
                      },
                    }),
                  });
                  for (const slab of contest.slabs || []) {
                    await request(`/api/contests/${contest.id}/slabs/${slab.id}`, {
                      method: "PUT",
                      body: JSON.stringify({
                        label: slab.label,
                        target_value: Number(form.get(`target_${slab.id}`) || slab.target_value),
                        reward_title: String(form.get(`title_${slab.id}`) || slab.reward_title),
                        reward_destination: String(form.get(`dest_${slab.id}`) || slab.reward_destination),
                        reward_cost: Number(form.get(`cost_${slab.id}`) || slab.reward_cost),
                        travellers: Number(form.get(`travellers_${slab.id}`) || slab.travellers || 0),
                        reward_kind: String(form.get(`kind_${slab.id}`) || slab.reward_kind || "travel"),
                        min_value: Number(form.get(`min_${slab.id}`) || slab.min_value || 0),
                        max_value: Number(form.get(`max_${slab.id}`) || slab.max_value || 0),
                        voucher_amount: Number(form.get(`voucher_${slab.id}`) || slab.voucher_amount || 0),
                        voucher_quantity: Number(form.get(`qty_${slab.id}`) || slab.voucher_quantity || 0),
                        badge_key: slab.badge_key || "",
                        sort_order: slab.sort_order || 0,
                        qualifier_cap: contest.qualifier_target,
                      }),
                    });
                  }
                  await reload();
                  toast.success("Contest configuration saved");
                } catch (error) {
                  toast.error(error instanceof Error ? error.message : "Could not save contest");
                }
              }}
            >
              <div className="flex items-center justify-between gap-3">
                <h2 className="font-display text-lg font-bold text-[#390A5D]">{contest.title}</h2>
                <span className="rounded-full bg-[#EAF6EE] px-3 py-1 text-xs font-bold uppercase text-[#10672B]">{contest.status}</span>
              </div>
              <div className="grid gap-2 sm:grid-cols-3">
                {[
                  ["title", "Contest name", contest.title],
                  ["tagline", "Tagline", contest.tagline || "Dream. Perform. Explore."],
                  ["travel_package", "Travel package", contest.travel_package || ""],
                  ["start_on", "Start", contest.start_on],
                  ["end_on", "End", contest.end_on],
                  ["pdd_deadline", "PDD deadline", contest.pdd_deadline],
                  ["winner_announce_on", "Winner date", contest.winner_announce_on],
                  ["travel_start", "Travel start", contest.travel_start],
                  ["travel_end", "Travel end", contest.travel_end],
                  ["qualifier_target", "Qualifier target", String(contest.qualifier_target)],
                  ["budget_amount", "Budget", String(contest.budget_amount)],
                ].map(([name, label, value]) => (
                  <label key={name} className="text-xs font-semibold text-[#5c4d72]">
                    {label}
                    <input name={name} defaultValue={value} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
                  </label>
                ))}
              </div>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Description
                <textarea name="description" defaultValue={contest.description || ""} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" rows={2} />
              </label>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Products
                <input name="products" defaultValue={(contest.products || []).join(", ")} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
              </label>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Eligible lenders
                <input name="eligible_lenders" defaultValue={(contest.eligible_lenders || []).join(", ")} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
              </label>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Partner categories
                <input name="eligible_partner_categories" defaultValue={(contest.eligible_partner_categories || []).join(", ")} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
              </label>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Terms
                <textarea name="terms" defaultValue={contest.terms || ""} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" rows={3} />
              </label>
              <div className="flex flex-wrap gap-4 text-sm text-[#390A5D]">
                <label className="flex items-center gap-2">
                  <input type="checkbox" name="allow_overlap" defaultChecked={Boolean(contest.rules?.allow_overlap)} />
                  Allow the same disbursement in more than one contest
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" name="cumulative_rewards" defaultChecked={Boolean(contest.rules?.cumulative_rewards)} />
                  Keep lower slab rewards after an upgrade
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" name="popup_enabled" defaultChecked={contest.rules?.website_promo?.popup_enabled !== false} />
                  Website popup
                </label>
                <label className="flex items-center gap-2">
                  <input type="checkbox" name="floating_trophy" defaultChecked={contest.rules?.website_promo?.floating_trophy !== false} />
                  Floating trophy
                </label>
              </div>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Website announcement
                <input name="strip_text" defaultValue={contest.rules?.website_promo?.strip_text || "The Grand Reward Challenge 2027 — Explore Exciting Travel Rewards."} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
              </label>
              <div className="grid gap-2 sm:grid-cols-2">
                <label className="text-xs font-semibold text-[#5c4d72]">
                  Popup delay (seconds)
                  <input name="popup_delay_seconds" type="number" min={0} defaultValue={contest.rules?.website_promo?.popup_delay_seconds ?? 5} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
                </label>
                <label className="text-xs font-semibold text-[#5c4d72]">
                  Popup frequency (hours)
                  <input name="popup_frequency_hours" type="number" min={1} defaultValue={contest.rules?.website_promo?.popup_frequency_hours ?? 24} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
                </label>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                {(contest.rules?.badges || []).map((badge) => (
                  <div key={badge.key} className="grid gap-2 rounded-xl bg-[#f5fcf7] p-3 sm:grid-cols-2">
                    <label className="text-xs font-semibold text-[#5c4d72]">
                      Badge
                      <input name={`badge_name_${badge.key}`} defaultValue={badge.name} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
                    </label>
                    {badge.kind === "percent" ? (
                      <label className="text-xs font-semibold text-[#5c4d72]">
                        Percent of first slab
                        <input name={`badge_threshold_${badge.key}`} defaultValue={String(badge.threshold || 0)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
                      </label>
                    ) : (
                      <div className="self-end text-xs text-[#5c4d72]">{badge.kind}</div>
                    )}
                  </div>
                ))}
              </div>
              {(contest.slabs || []).map((slab) => (
                <div key={slab.id} className="grid gap-2 sm:grid-cols-4 rounded-xl bg-[#f5fcf7] p-3">
                  <input name={`kind_${slab.id}`} defaultValue={slab.reward_kind || "travel"} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`dest_${slab.id}`} defaultValue={slab.reward_destination} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`title_${slab.id}`} defaultValue={slab.reward_title} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`target_${slab.id}`} defaultValue={String(slab.target_value)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`travellers_${slab.id}`} defaultValue={String(slab.travellers ?? 1)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`cost_${slab.id}`} defaultValue={String(slab.reward_cost)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`min_${slab.id}`} defaultValue={String(slab.min_value || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`max_${slab.id}`} defaultValue={String(slab.max_value || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`voucher_${slab.id}`} defaultValue={String(slab.voucher_amount || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`qty_${slab.id}`} defaultValue={String(slab.voucher_quantity || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                </div>
              ))}
              <div className="flex flex-wrap gap-2">
                <button type="submit" className="rounded-xl bg-[#10672B] px-4 py-2 text-sm font-semibold text-white">
                  Save configuration
                </button>
                <button
                  type="button"
                  className="rounded-xl border border-[#d8ecdd] px-4 py-2 text-sm font-semibold text-[#390A5D]"
                  onClick={async () => {
                    try {
                      await request(`/api/contests/${contest.id}`, {
                        method: "PUT",
                        body: JSON.stringify({
                          title: contest.title,
                          status: "draft",
                          start_on: contest.start_on,
                          end_on: contest.end_on,
                          products: contest.products || [],
                          terms: contest.terms || "",
                          tagline: contest.tagline || "",
                          description: contest.description || "",
                          travel_package: contest.travel_package || "",
                          pdd_deadline: contest.pdd_deadline,
                          winner_announce_on: contest.winner_announce_on,
                          travel_start: contest.travel_start,
                          travel_end: contest.travel_end,
                          qualifier_target: contest.qualifier_target,
                          budget_amount: contest.budget_amount,
                          require_pdd: true,
                        }),
                      });
                      await reload();
                      toast.success("Contest returned to draft");
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not return contest to draft");
                    }
                  }}
                >
                  Return to draft
                </button>
                <button
                  type="button"
                  className="rounded-xl bg-[#390A5D] px-4 py-2 text-sm font-semibold text-white"
                  onClick={async () => {
                    try {
                      await request(`/api/contests/${contest.id}`, {
                        method: "PUT",
                        body: JSON.stringify({
                          title: contest.title,
                          status: "published",
                          start_on: contest.start_on,
                          end_on: contest.end_on,
                          products: contest.products || [],
                          terms: contest.terms || "",
                          tagline: contest.tagline || "",
                          description: contest.description || "",
                          travel_package: contest.travel_package || "",
                          pdd_deadline: contest.pdd_deadline,
                          winner_announce_on: contest.winner_announce_on,
                          travel_start: contest.travel_start,
                          travel_end: contest.travel_end,
                          qualifier_target: contest.qualifier_target,
                          budget_amount: contest.budget_amount,
                          require_pdd: true,
                          website_visible: true,
                          mobile_visible: true,
                        }),
                      });
                      await reload();
                      toast.success("Contest published");
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not publish contest");
                    }
                  }}
                >
                  Publish
                </button>
              </div>
            </form>
          ))}
        </div>
      ) : null}

      {tab === "leaderboard" ? (
        <ContestLeaderboardPanel
          boards={boards}
          contestId={boardContest}
          status={boardStatus}
          city={boardCity}
          onContestId={setBoardContest}
          onStatus={setBoardStatus}
          onCity={setBoardCity}
        />
      ) : null}

      {tab === "matrix" ? (
        <ContestMatrixPanel
          matrix={matrix}
          contestId={matrixContest}
          status={matrixStatus}
          near={matrixNear}
          city={matrixCity}
          onContestId={setMatrixContest}
          onStatus={setMatrixStatus}
          onNear={setMatrixNear}
          onCity={setMatrixCity}
        />
      ) : null}

      {tab === "winners" ? (
        <div className="space-y-3">
          {winners.length === 0 ? <p className="text-sm text-[#5c4d72]">No winner records yet. Qualification creates pending approvals after a contest is live.</p> : null}
          {winners.map((row) => (
            <div key={String(row.id)} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#d8ecdd] bg-white p-4">
              <div>
                <div className="font-semibold text-[#390A5D]">
                  {String(row.name)} · {String(row.dsa_id)}
                </div>
                <div className="text-xs text-[#5c4d72]">
                  {String(row.contest)} · {String(row.status)} · {String(row.workflow_stage || "provisional")} · {inr(Number(row.reward_cost || 0))}
                  {row.finance_approved ? " · Finance approved" : " · Finance pending"}
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  className="rounded-xl border border-[#10672B] px-3 py-2 text-xs font-semibold text-[#10672B]"
                  onClick={async () => {
                    try {
                      await request(`/api/contest-centre/winners/${String(row.id)}/finance`, { method: "POST" });
                      await reload();
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not record finance approval");
                    }
                  }}
                >
                  Finance approve
                </button>
                <button
                  type="button"
                  className="rounded-xl bg-[#10672B] px-3 py-2 text-xs font-semibold text-white"
                  onClick={async () => {
                    try {
                      await request(`/api/contest-centre/winners/${String(row.id)}`, { method: "POST", body: JSON.stringify({ status: "approved" }) });
                      await reload();
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not approve winner");
                    }
                  }}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
                  onClick={async () => {
                    try {
                      await request(`/api/contest-centre/winners/${String(row.id)}`, { method: "POST", body: JSON.stringify({ status: "rejected" }) });
                      await reload();
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not reject winner");
                    }
                  }}
                >
                  Reject
                </button>
                <button
                  type="button"
                  className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
                  onClick={async () => {
                    try {
                      await request(`/api/contest-centre/winners/${String(row.id)}/advance`, { method: "POST", body: JSON.stringify({ workflow_stage: "pdd_cleared" }) });
                      await reload();
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not advance winner");
                    }
                  }}
                >
                  PDD cleared
                </button>
                <button
                  type="button"
                  className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]"
                  onClick={async () => {
                    try {
                      await request(`/api/contest-centre/winners/${String(row.id)}`, { method: "POST", body: JSON.stringify({ status: "reversed", notes: "Disbursement reversed" }) });
                      await reload();
                    } catch (error) {
                      toast.error(error instanceof Error ? error.message : "Could not reverse winner");
                    }
                  }}
                >
                  Reverse
                </button>
              </div>
            </div>
          ))}
        </div>
      ) : null}

      {tab === "finance" ? (
        <div className="space-y-4">
          {finance.over_budget ? <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">Budget overrun flagged. No payment was created.</p> : null}
          {finance.negative_profit ? <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">Negative profitability flagged from current CRM records and planning assumptions.</p> : null}
          {finance.items.map((row) => (
            <div key={String(row.contest_id)} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
              <h3 className="font-semibold text-[#390A5D]">{String(row.title)}</h3>
              <p className="mt-1 text-xs text-[#5c4d72]">{String((row.assumptions as Record<string, unknown> | undefined)?.notes || "Planning assumptions stay separate from actual CRM records.")}</p>
              <div className="mt-3 grid gap-2 sm:grid-cols-3 text-sm">
                <p>Eligible disbursal {inr(Number(row.eligible_disbursal || 0))}</p>
                <p>Gross commission {inr(Number(row.gross_lender_commission || 0))}</p>
                <p>Commission received {inr(Number(row.commission_received || 0))}</p>
                <p>DSA payout {inr(Number(row.dsa_payout || 0))}</p>
                <p>Retained revenue {inr(Number(row.retained_revenue || 0))}</p>
                <p>Reward liability {inr(Number(row.reward_liability || 0))}</p>
                <p>Approved expenditure {inr(Number(row.approved_reward_expenditure || 0))}</p>
                <p>Profitability {inr(Number(row.profitability || 0))}</p>
                <p>Budget utilization {String(row.budget_utilization || 0)}%</p>
              </div>
              <form
                className="mt-3 grid gap-2 sm:grid-cols-3"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const form = new FormData(event.currentTarget);
                  await request(`/api/contest-centre/finance/${String(row.contest_id)}`, {
                    method: "PUT",
                    body: JSON.stringify({
                      budget_rule: String(form.get("budget_rule") || ""),
                      budget_percent: Number(form.get("budget_percent") || 0),
                      budget_cap: Number(form.get("budget_cap") || 0),
                      gst_percent: Number(form.get("gst_percent") || 18),
                      dsa_payout_percent: Number(form.get("dsa_payout_percent") || 95),
                      marketing_amount: Number(form.get("marketing_amount") || 0),
                      operating_amount: Number(form.get("operating_amount") || 0),
                      notes: String(form.get("notes") || ""),
                    }),
                  });
                  await reload();
                }}
              >
                <input name="budget_rule" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.budget_rule || "")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="budget_percent" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.budget_percent || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="budget_cap" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.budget_cap || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="gst_percent" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.gst_percent || 18)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="dsa_payout_percent" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.dsa_payout_percent || 95)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="marketing_amount" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.marketing_amount || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="operating_amount" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.operating_amount || 0)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input name="notes" defaultValue={String((row.assumptions as Record<string, unknown> | undefined)?.notes || "")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm sm:col-span-2" />
                <button type="submit" className="rounded-xl border border-[#10672B] px-3 py-2 text-xs font-semibold text-[#10672B]">Save planning assumptions</button>
              </form>
              <button
                type="button"
                className="mt-3 rounded-xl bg-[#10672B] px-3 py-2 text-xs font-semibold text-white"
                onClick={async () => {
                  const result = await request<Record<string, unknown>>("/api/contest-centre/finance/simulate", {
                    method: "POST",
                    body: JSON.stringify({ contest_id: row.contest_id, qualifiers: 10, reward_cost: 30000, business_volume: 100000000, lender_payout_percent: 1.4, dsa_payout_percent: 95 }),
                  });
                  setSim(result);
                }}
              >
                Run planning scenario
              </button>
            </div>
          ))}
          {sim ? (
            <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 text-sm">
              <p className="font-semibold text-[#390A5D]">Scenario result · planning only</p>
              <p>Estimated profitability {inr(Number(sim.estimated_profitability || 0))}</p>
              <p>Planned budget cap {inr(Number(sim.planned_budget_cap || 0))}</p>
            </div>
          ) : null}
        </div>
      ) : null}

      {tab === "promo" ? (
        <div className="space-y-4">
          <div className="flex gap-2">
            <button type="button" className={`rounded-full px-3 py-1 text-xs font-semibold ${preview === "desktop" ? "bg-[#10672B] text-white" : "bg-[#EAF6EE] text-[#10672B]"}`} onClick={() => setPreview("desktop")}>Desktop preview</button>
            <button type="button" className={`rounded-full px-3 py-1 text-xs font-semibold ${preview === "mobile" ? "bg-[#10672B] text-white" : "bg-[#EAF6EE] text-[#10672B]"}`} onClick={() => setPreview("mobile")}>Mobile preview</button>
          </div>
          {promo.map((row) => {
            const settings = (row.promo || {}) as Record<string, unknown>;
            return (
              <form
                key={String(row.contest_id)}
                className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const form = new FormData(event.currentTarget);
                  await request("/api/contest-centre/promo", {
                    method: "PUT",
                    body: JSON.stringify({
                      contest_id: row.contest_id,
                      strip_text: String(form.get("strip_text") || ""),
                      strip_enabled: form.get("strip_enabled") === "on",
                      banner_enabled: form.get("banner_enabled") === "on",
                      popup_enabled: form.get("popup_enabled") === "on",
                      popup_delay_seconds: Number(form.get("popup_delay_seconds") || 5),
                      popup_frequency_hours: Number(form.get("popup_frequency_hours") || 24),
                      floating_trophy: form.get("floating_trophy") === "on",
                      cta_text: String(form.get("cta_text") || "Explore Contest"),
                      cta_destination: String(form.get("cta_destination") || "/contests"),
                      display_from: String(form.get("display_from") || ""),
                      display_to: String(form.get("display_to") || ""),
                      display_priority: Number(form.get("display_priority") || 1),
                      public_leaderboard: form.get("public_leaderboard") === "on",
                      mobile_banner: form.get("mobile_banner") === "on",
                    }),
                  });
                  await reload();
                }}
              >
                <h3 className="font-semibold text-[#390A5D]">{String(row.title)} · {String(row.status)}</h3>
                <input name="strip_text" defaultValue={String(settings.strip_text || "")} className="w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Announcement strip" />
                <div className="grid gap-2 sm:grid-cols-2">
                  <input name="cta_text" defaultValue={String(settings.cta_text || "Explore Contest")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name="cta_destination" defaultValue={String(settings.cta_destination || "/contests")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name="display_from" defaultValue={String(settings.display_from || "")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Display from" />
                  <input name="display_to" defaultValue={String(settings.display_to || "")} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Display to" />
                  <input name="popup_delay_seconds" defaultValue={String(settings.popup_delay_seconds || 5)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name="popup_frequency_hours" defaultValue={String(settings.popup_frequency_hours || 24)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name="display_priority" defaultValue={String(settings.display_priority || 1)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                </div>
                <label className="mr-3 text-sm"><input type="checkbox" name="strip_enabled" defaultChecked={settings.strip_enabled !== false} /> Strip</label>
                <label className="mr-3 text-sm"><input type="checkbox" name="banner_enabled" defaultChecked={settings.banner_enabled !== false} /> Banner</label>
                <label className="mr-3 text-sm"><input type="checkbox" name="popup_enabled" defaultChecked={settings.popup_enabled !== false} /> Popup</label>
                <label className="mr-3 text-sm"><input type="checkbox" name="floating_trophy" defaultChecked={settings.floating_trophy !== false} /> Trophy</label>
                <label className="mr-3 text-sm"><input type="checkbox" name="mobile_banner" defaultChecked={settings.mobile_banner !== false} /> Mobile banner</label>
                <label className="text-sm"><input type="checkbox" name="public_leaderboard" defaultChecked={Boolean(settings.public_leaderboard)} /> Public highlights</label>
                <div className={`mt-3 rounded-2xl bg-[#0b3d1c] p-4 text-white ${preview === "mobile" ? "max-w-sm" : ""}`}>
                  <p className="text-xs uppercase tracking-wide text-[#B0E9B2]">Preview</p>
                  <p className="mt-2 font-bold">{String(settings.strip_text || row.title)}</p>
                  <p className="text-sm">{String(settings.cta_text || "Explore Contest")}</p>
                </div>
                <button type="submit" className="rounded-xl bg-[#10672B] px-3 py-2 text-xs font-semibold text-white">Save promotion</button>
              </form>
            );
          })}
        </div>
      ) : null}

      {tab === "analytics" ? (
        <div className="grid gap-3 sm:grid-cols-3">
          {[
            ["Page views", analytics.page_views],
            ["Registrations", analytics.registrations],
            ["Activations", analytics.activations],
            ["Website to registration", `${String(analytics.website_to_registration || 0)}%`],
            ["Registration to activation", `${String(analytics.registration_to_activation || 0)}%`],
            ["Paid analytics", analytics.paid_analytics ? "On" : "Off"],
          ].map(([label, value]) => (
            <div key={String(label)} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#5c4d72]">{String(label)}</p>
              <p className="mt-1 text-xl font-bold text-[#10672B]">{String(value ?? 0)}</p>
            </div>
          ))}
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 sm:col-span-3 text-sm">
            <p className="font-semibold text-[#390A5D]">Sources, devices and daily trend</p>
            <p className="mt-2">Sources {JSON.stringify(analytics.sources || {})}</p>
            <p>Devices {JSON.stringify(analytics.devices || {})}</p>
            <p>Daily {JSON.stringify(analytics.daily || [])}</p>
            <p className="mt-2 text-xs text-[#5c4d72]">Meta and Google tags stay unconfigured. No paid analytics were purchased.</p>
          </div>
        </div>
      ) : null}

      {tab === "notifications" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2">
            <h3 className="font-semibold text-[#390A5D]">Channels</h3>
            {notes.channels.map((row) => (
              <div key={String(row.channel)} className="rounded-xl bg-[#f5fcf7] px-3 py-2 text-sm">
                <div className="font-semibold text-[#10672B]">{String(row.channel)}</div>
                <div className="text-xs text-[#5c4d72]">{String(row.notes)}</div>
              </div>
            ))}
            <div className="flex flex-wrap gap-2 pt-2">
              <button
                type="button"
                className="rounded-xl bg-[#10672B] px-3 py-2 text-xs font-semibold text-white"
                onClick={async () => {
                  await request("/api/contest-centre/notifications/tick", { method: "POST" });
                  await reload();
                }}
              >
                Run scheduled notices
              </button>
              <button
                type="button"
                className="rounded-xl border border-[#390A5D] px-3 py-2 text-xs font-semibold text-[#390A5D]"
                onClick={async () => {
                  await request("/api/contest-centre/notifications/mock-test", { method: "POST" });
                  await reload();
                }}
              >
                Mock external adapters
              </button>
            </div>
          </div>
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2">
            <h3 className="font-semibold text-[#390A5D]">Delivery log</h3>
            {notes.deliveries.slice(0, 12).map((row) => (
              <div key={String(row.id)} className="flex items-center justify-between gap-2 text-sm">
                <span>
                  {String(row.channel)} · {String(row.status)}
                  {row.scheduled_for ? ` · ${String(row.scheduled_for)}` : ""}
                </span>
                <button
                  type="button"
                  className="text-xs font-semibold text-[#390A5D]"
                  onClick={async () => {
                    await request(`/api/contest-centre/notifications/${String(row.id)}/retry`, { method: "POST" });
                    await reload();
                  }}
                >
                  Retry
                </button>
              </div>
            ))}
          </div>
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2">
            <h3 className="font-semibold text-[#390A5D]">Event history</h3>
            {notes.events.slice(0, 12).map((row) => (
              <div key={String(row.id)} className="rounded-xl bg-[#f5fcf7] px-3 py-2 text-sm">
                <div className="font-semibold text-[#390A5D]">{String(row.title)}</div>
                <div className="text-xs text-[#5c4d72]">{String(row.event_key)} · {String(row.body)}</div>
              </div>
            ))}
          </div>
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2">
            <h3 className="font-semibold text-[#390A5D]">English and Hindi templates</h3>
            {Object.entries(notes.templates?.en || {}).slice(0, 8).map(([key, row]) => (
              <div key={key} className="rounded-xl bg-[#f5fcf7] px-3 py-2 text-sm">
                <div className="font-semibold text-[#10672B]">{row.title}</div>
                <div className="text-xs text-[#5c4d72]">{notes.templates?.hi?.[key]?.title || ""}</div>
              </div>
            ))}
            {(notes.rules || []).slice(0, 8).map((row) => (
              <label key={String(row.event_key)} className="flex items-center justify-between gap-2 text-sm">
                <span>{String(row.event_key)}</span>
                <input
                  type="checkbox"
                  checked={Boolean(row.enabled)}
                  onChange={async (event) => {
                    await request(`/api/contest-centre/event-rules/${String(row.event_key)}`, {
                      method: "PUT",
                      body: JSON.stringify({ enabled: event.target.checked }),
                    });
                    await reload();
                  }}
                />
              </label>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
