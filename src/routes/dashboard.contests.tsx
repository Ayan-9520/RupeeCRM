import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useState } from "react";
import { Loader2, Trophy } from "lucide-react";
import { request } from "@/lib/python-api";
import { ContestHeroCard, prettyContestDates } from "@/components/dashboard/ContestDashboardBanner";

export const Route = createFileRoute("/dashboard/contests")({
  head: () => ({ meta: [{ title: "My Contests — RupeeDial" }] }),
  component: PartnerContestsPage,
});

type Slab = {
  id?: string;
  label: string;
  reward_title: string;
  reward_destination: string;
  target_value: number;
  badge_key?: string;
};

type Contest = {
  id: string;
  title: string;
  start_on: string;
  end_on: string;
  pdd_deadline?: string;
  winner_announce_on?: string;
  travel_start?: string;
  travel_end?: string;
  terms: string;
  category?: string;
  achievement?: {
    disbursed_amount?: number;
    qualification_percent?: number;
    remaining_target?: number;
    status?: string;
    reward_status?: string;
    current_reward?: string;
    next_reward?: string;
    next_destination?: string;
    badges?: string[];
    pending_pdd_files?: number;
    rank?: number;
  };
  slabs?: Slab[];
};

function inr(value: number) {
  const n = Number(value) || 0;
  if (n >= 1e7) return `₹${(n / 1e7).toFixed(n >= 1e8 ? 0 : 2).replace(/\.00$/, "")} Cr`;
  if (n >= 1e5) return `₹${(n / 1e5).toFixed(2).replace(/\.00$/, "")} L`;
  return `₹${Math.round(n).toLocaleString("en-IN")}`;
}

function statusLabel(value?: string) {
  const map: Record<string, string> = {
    tracking: "Tracking",
    pending_pdd: "Pending PDD",
    qualified: "Qualified",
    in_progress: "In progress",
  };
  return map[String(value || "")] || String(value || "Tracking").replace(/_/g, " ");
}

function PartnerContestsPage() {
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<Contest[]>([]);
  const [active, setActive] = useState(0);
  const [board, setBoard] = useState<Array<Record<string, unknown>>>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    request<{ items: Contest[] }>("/api/contests/dashboard")
      .then(async (data) => {
        const rows = data.items || [];
        setItems(rows);
        if (rows[0]?.id) {
          const next = await request<{ items: Array<Record<string, unknown>> }>(`/api/contests/${rows[0].id}/leaderboard`);
          setBoard(next.items || []);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load contests"))
      .finally(() => setLoading(false));
  }, []);

  const contest = items[active];
  const slabs = contest?.slabs || [];
  const badges = contest?.achievement?.badges || [];
  const percent = Math.min(100, Number(contest?.achievement?.qualification_percent || 0));
  const nextTarget = useMemo(() => {
    const amount = Number(contest?.achievement?.disbursed_amount || 0);
    return slabs.find((slab) => amount < Number(slab.target_value || 0)) || slabs[slabs.length - 1];
  }, [contest, slabs]);

  async function openContest(index: number) {
    setActive(index);
    const row = items[index];
    if (!row?.id) return;
    const next = await request<{ items: Array<Record<string, unknown>> }>(`/api/contests/${row.id}/leaderboard`);
    setBoard(next.items || []);
  }

  if (loading) {
    return (
      <div className="py-16 grid place-items-center">
        <Loader2 className="size-5 animate-spin text-[#10672B]" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {items.length === 0 ? (
        <div className="rounded-2xl border border-[#d8ecdd] bg-white p-6">
          <p className="font-semibold text-[#390A5D]">No published contests</p>
          <p className="text-sm text-[#5c4d72]">The Grand Reward Challenge appears here after authorized publish.</p>
        </div>
      ) : null}

      {contest ? (
        <>
          <ContestHeroCard dates={prettyContestDates(contest.start_on, contest.end_on)} />

          <div className="flex flex-wrap gap-2">
            {items.map((row, index) => (
              <button
                key={row.id}
                type="button"
                onClick={() => openContest(index)}
                className={`rounded-full px-4 py-2 text-sm font-semibold ${index === active ? "bg-[#10672B] text-white" : "bg-[#EAF6EE] text-[#10672B]"}`}
              >
                {row.title.includes("Used Car") ? "Used Car Loans Contest" : "Secured Loans Contest"}
              </button>
            ))}
          </div>

          <div className="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
            <div className="rounded-[22px] border border-[#d8ecdd] bg-white p-5 shadow-[0_10px_24px_rgba(16,103,43,0.06)]">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#5c4d72]">My Contest Progress</p>
              <div className="mt-3 flex items-center gap-4">
                <div className="flex-1">
                  <p className="font-display text-3xl font-extrabold text-[#10672B]">{inr(Number(contest.achievement?.disbursed_amount || 0))}</p>
                  <p className="text-sm text-[#5c4d72]">
                    of {inr(Number(nextTarget?.target_value || 0))} · next {nextTarget?.reward_destination || "milestone"}
                  </p>
                  <div className="mt-3 h-3 overflow-hidden rounded-full bg-[#EAF6EE]">
                    <div className="h-3 rounded-full bg-[#10672B] transition-all" style={{ width: `${percent}%` }} />
                  </div>
                </div>
                <div className="grid size-24 place-items-center rounded-full border-[8px] border-[#10672B] text-xl font-extrabold text-[#10672B]">{Math.round(percent)}%</div>
              </div>
              <p className="mt-3 text-sm text-[#5c4d72]">
                Rank {contest.achievement?.rank || "—"} · Pending PDD {contest.achievement?.pending_pdd_files || 0} · {statusLabel(contest.achievement?.status)}
              </p>
            </div>

            <div className="rounded-[22px] border border-[#d8ecdd] bg-white p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-[#5c4d72]">Contest dates</p>
              <div className="mt-3 space-y-2 text-sm text-[#390A5D]">
                <p>PDD clearance by {prettyContestDates(contest.pdd_deadline || "", contest.pdd_deadline || "").split(" – ")[0]}</p>
                <p>Winner announcement {prettyContestDates(contest.winner_announce_on || "", contest.winner_announce_on || "").split(" – ")[0]}</p>
                <p>Travel {prettyContestDates(contest.travel_start || "", contest.travel_end || "")}</p>
              </div>
            </div>
          </div>

          <div className="rounded-[22px] border border-[#d8ecdd] bg-white p-5">
            <h2 className="font-display text-lg font-bold text-[#390A5D]">My Reward Journey</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-5">
              {slabs.map((slab, index) => {
                const unlocked = badges.includes(String(slab.badge_key || ""));
                return (
                  <div key={slab.label} className={`rounded-2xl p-3 text-center ${unlocked ? "bg-[#EAF6EE]" : "bg-[#F7F7F7]"}`}>
                    <div className={`mx-auto grid size-10 place-items-center rounded-full text-sm font-bold ${unlocked ? "bg-[#10672B] text-white" : "bg-white text-[#5c4d72]"}`}>
                      {unlocked ? "✓" : index + 1}
                    </div>
                    <p className="mt-2 text-sm font-bold text-[#390A5D]">{slab.reward_destination}</p>
                    <p className="text-xs text-[#5c4d72]">{inr(slab.target_value)}</p>
                    <p className="text-xs text-[#10672B]">{slab.reward_title}</p>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="rounded-[22px] border border-[#d8ecdd] bg-white p-5">
            <h2 className="font-display text-lg font-bold text-[#390A5D]">My Badges</h2>
            <div className="mt-3 flex flex-wrap gap-3">
              {slabs.map((slab) => {
                const unlocked = badges.includes(String(slab.badge_key || ""));
                return (
                  <div key={`badge-${slab.label}`} className={`rounded-2xl px-4 py-3 ${unlocked ? "bg-[#EAF6EE] text-[#10672B]" : "bg-[#F4F4F4] text-[#8a8a8a]"}`}>
                    <Trophy className="mb-1 size-5" />
                    <p className="text-sm font-semibold">{slab.reward_destination}</p>
                    <p className="text-xs">{unlocked ? "Unlocked" : "Locked"}</p>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="overflow-hidden rounded-[22px] border border-[#d8ecdd] bg-white">
            <div className="border-b border-[#d8ecdd] px-5 py-3 font-display text-lg font-bold text-[#390A5D]">Contest Leaderboard</div>
            <table className="min-w-full text-sm">
              <thead className="bg-[#f5fcf7] text-left text-xs uppercase text-[#5c4d72]">
                <tr>
                  <th className="px-4 py-2">Rank</th>
                  <th className="px-4 py-2">DSA Partner</th>
                  <th className="px-4 py-2">Disbursal</th>
                  <th className="px-4 py-2">Status</th>
                </tr>
              </thead>
              <tbody>
                {board.map((row) => (
                  <tr key={`${String(row.dsa_id)}-${String(row.rank)}`} className="border-t border-[#d8ecdd]">
                    <td className="px-4 py-2">{String(row.rank)}</td>
                    <td className="px-4 py-2">
                      {String(row.name)} · {String(row.dsa_id)}
                    </td>
                    <td className="px-4 py-2">{inr(Number(row.disbursed_amount || 0))}</td>
                    <td className="px-4 py-2">{statusLabel(String(row.status || ""))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {contest.terms ? (
            <div className="rounded-[22px] border border-[#d8ecdd] bg-white p-5">
              <h2 className="font-display text-lg font-bold text-[#390A5D]">Contest terms</h2>
              <p className="mt-2 whitespace-pre-wrap text-sm text-[#5c4d72]">{contest.terms}</p>
            </div>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
