import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Award, Loader2, Target, Trophy, Users, Wallet } from "lucide-react";
import { request, requestBlob } from "@/lib/python-api";
import { ContestHeroCard, prettyContestDates } from "@/components/dashboard/ContestDashboardBanner";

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
  slabs?: Array<{ id: string; label: string; target_value: number; reward_title: string; reward_destination: string; reward_cost: number; badge_key?: string; sort_order?: number }>;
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
  const [notes, setNotes] = useState<{ channels: Array<Record<string, unknown>>; events: Array<Record<string, unknown>>; deliveries: Array<Record<string, unknown>> }>({
    channels: [],
    events: [],
    deliveries: [],
  });

  async function reload() {
    const [next, nextMatrix, nextWinners, nextNotes, nextBoards] = await Promise.all([
      request<Overview>("/api/contest-centre/overview"),
      request<{ items: Array<{ contest: Contest; rows: Array<Record<string, unknown>> }> }>("/api/contest-centre/matrix"),
      request<{ items: Array<Record<string, unknown>> }>("/api/contest-centre/winners"),
      request<{ channels: Array<Record<string, unknown>>; events: Array<Record<string, unknown>>; deliveries: Array<Record<string, unknown>> }>("/api/contest-centre/notifications"),
      request<{ items: Array<{ contest_id: string; title: string; status: string; rows: Array<Record<string, unknown>> }> }>("/api/contest-centre/leaderboard"),
    ]);
    setOverview(next);
    setMatrix(nextMatrix.items);
    setWinners(nextWinners.items);
    setNotes(nextNotes);
    setBoards(nextBoards.items);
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
        {["overview", "configure", "matrix", "leaderboard", "winners", "notifications"].map((item) => (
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
                  <div key={slab.label} className="flex items-center justify-between rounded-xl bg-[#f5fcf7] px-3 py-2 text-sm">
                    <span className="font-semibold text-[#390A5D]">
                      {slab.reward_destination} · {slab.reward_title}
                    </span>
                    <span className="text-[#10672B]">
                      {inr(slab.target_value)} · cost {inr(slab.reward_cost)}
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
          <p className="text-sm text-[#5c4d72]">Dates, products, slabs and reward costs stay editable. Saving this form keeps the contest in draft until it is published again.</p>
          {overview.contests.map((contest) => (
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
                      title: contest.title,
                      status: "draft",
                      start_on: String(form.get("start_on") || contest.start_on),
                      end_on: String(form.get("end_on") || contest.end_on),
                      pdd_deadline: String(form.get("pdd_deadline") || contest.pdd_deadline),
                      winner_announce_on: String(form.get("winner_announce_on") || contest.winner_announce_on),
                      travel_start: String(form.get("travel_start") || contest.travel_start),
                      travel_end: String(form.get("travel_end") || contest.travel_end),
                      qualifier_target: Number(form.get("qualifier_target") || contest.qualifier_target),
                      budget_amount: Number(form.get("budget_amount") || contest.budget_amount),
                      products: String(form.get("products") || "")
                        .split(",")
                        .map((item) => item.trim())
                        .filter(Boolean),
                      terms: String(form.get("terms") || contest.terms || ""),
                      require_pdd: true,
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
                        badge_key: slab.badge_key || "",
                        sort_order: slab.sort_order || 0,
                        qualifier_cap: contest.qualifier_target,
                      }),
                    });
                  }
                  await reload();
                  toast.success("Draft contest configuration saved");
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
                Products
                <input name="products" defaultValue={(contest.products || []).join(", ")} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" />
              </label>
              <label className="block text-xs font-semibold text-[#5c4d72]">
                Terms
                <textarea name="terms" defaultValue={contest.terms || ""} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" rows={3} />
              </label>
              {(contest.slabs || []).map((slab) => (
                <div key={slab.id} className="grid gap-2 sm:grid-cols-4 rounded-xl bg-[#f5fcf7] p-3">
                  <input name={`dest_${slab.id}`} defaultValue={slab.reward_destination} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`title_${slab.id}`} defaultValue={slab.reward_title} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`target_${slab.id}`} defaultValue={String(slab.target_value)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                  <input name={`cost_${slab.id}`} defaultValue={String(slab.reward_cost)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                </div>
              ))}
              <button type="submit" className="rounded-xl bg-[#10672B] px-4 py-2 text-sm font-semibold text-white">
                Save draft configuration
              </button>
            </form>
          ))}
        </div>
      ) : null}

      {tab === "leaderboard" ? (
        <div className="space-y-4">
          {boards.map((block) => (
            <div key={block.contest_id} className="overflow-auto rounded-2xl border border-[#d8ecdd] bg-white">
              <div className="border-b border-[#d8ecdd] px-4 py-3 font-semibold text-[#390A5D]">
                {block.title} · {block.status}
              </div>
              <table className="min-w-full text-sm">
                <thead className="bg-[#f5fcf7] text-left text-xs uppercase text-[#5c4d72]">
                  <tr>
                    <th className="px-3 py-2">Rank</th>
                    <th className="px-3 py-2">DSA</th>
                    <th className="px-3 py-2">Disbursed</th>
                    <th className="px-3 py-2">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row) => (
                    <tr key={`${block.contest_id}-${String(row.dsa_id)}-${String(row.rank)}`} className="border-t border-[#d8ecdd]">
                      <td className="px-3 py-2">{String(row.rank)}</td>
                      <td className="px-3 py-2">
                        {String(row.name)} · {String(row.dsa_id)}
                      </td>
                      <td className="px-3 py-2">{inr(Number(row.disbursed_amount || 0))}</td>
                      <td className="px-3 py-2">{String(row.status)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      ) : null}

      {tab === "matrix" ? (
        <div className="space-y-4">
          {matrix.map((block) => (
            <div key={block.contest.id} className="overflow-auto rounded-2xl border border-[#d8ecdd] bg-white">
              <div className="border-b border-[#d8ecdd] px-4 py-3 font-semibold text-[#390A5D]">{block.contest.title}</div>
              <table className="min-w-full text-sm">
                <thead className="bg-[#f5fcf7] text-left text-xs uppercase text-[#5c4d72]">
                  <tr>
                    <th className="px-3 py-2">Rank</th>
                    <th className="px-3 py-2">DSA</th>
                    <th className="px-3 py-2">Disbursed</th>
                    <th className="px-3 py-2">PDD pending</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Reward</th>
                  </tr>
                </thead>
                <tbody>
                  {block.rows.map((row) => (
                    <tr key={`${block.contest.id}-${String(row.dsa_id)}-${String(row.rank)}`} className="border-t border-[#d8ecdd]">
                      <td className="px-3 py-2">{String(row.rank)}</td>
                      <td className="px-3 py-2">
                        {String(row.name)} · {String(row.dsa_id)}
                      </td>
                      <td className="px-3 py-2">{inr(Number(row.disbursed_amount || 0))}</td>
                      <td className="px-3 py-2">{String(row.pending_pdd_files || 0)}</td>
                      <td className="px-3 py-2">{String(row.status)}</td>
                      <td className="px-3 py-2">
                        {String(row.reward || "—")} {row.destination ? `· ${String(row.destination)}` : ""}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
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
                  {String(row.contest)} · {String(row.status)} · {inr(Number(row.reward_cost || 0))}
                </div>
              </div>
              <div className="flex gap-2">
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
              </div>
            </div>
          ))}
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
          </div>
          <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-2">
            <h3 className="font-semibold text-[#390A5D]">Delivery log</h3>
            {notes.deliveries.slice(0, 12).map((row) => (
              <div key={String(row.id)} className="flex items-center justify-between gap-2 text-sm">
                <span>
                  {String(row.channel)} · {String(row.status)}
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
        </div>
      ) : null}
    </div>
  );
}
