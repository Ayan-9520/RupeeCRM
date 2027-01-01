import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Loader2, Trophy } from "lucide-react";
import { request } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/contests")({
  head: () => ({ meta: [{ title: "My Contests — RupeeDial" }] }),
  component: PartnerContestsPage,
});

type Contest = {
  id: string;
  title: string;
  start_on: string;
  end_on: string;
  terms: string;
  achievement?: {
    disbursed_amount?: number;
    qualification_percent?: number;
    remaining_target?: number;
    status?: string;
    reward_status?: string;
    current_reward?: string;
    next_reward?: string;
    badges?: string[];
    pending_pdd_files?: number;
  };
  slabs?: Array<{ label: string; reward_title: string; reward_destination: string; target_value: number }>;
};

function PartnerContestsPage() {
  const [loading, setLoading] = useState(true);
  const [items, setItems] = useState<Contest[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    request<{ items: Contest[] }>("/api/contests/dashboard")
      .then((data) => setItems(data.items || []))
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load contests"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="py-16 grid place-items-center">
        <Loader2 className="size-5 animate-spin text-[#10672B]" />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h1 className="font-display text-2xl font-bold text-[#390A5D] flex items-center gap-2">
          <Trophy className="size-6 text-[#10672B]" /> My Contests
        </h1>
        <p className="text-sm text-[#5c4d72]">Only published contest rules appear here. Draft campaigns stay hidden.</p>
      </div>
      {error ? <p className="text-sm text-red-700">{error}</p> : null}
      {items.length === 0 ? (
        <div className="rounded-2xl border border-[#d8ecdd] bg-white p-6">
          <p className="font-semibold text-[#390A5D]">No published contests</p>
          <p className="text-sm text-[#5c4d72]">The Grand Reward Challenge stays hidden until an authorized admin publishes the approved rules.</p>
        </div>
      ) : null}
      {items.map((contest) => (
        <div key={contest.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-5 space-y-3">
          <h2 className="font-display text-lg font-bold text-[#390A5D]">{contest.title}</h2>
          <p className="text-xs text-[#5c4d72]">
            {contest.start_on} to {contest.end_on}
          </p>
          <div className="h-3 overflow-hidden rounded-full bg-[#EAF6EE]">
            <div className="h-3 rounded-full bg-[#10672B]" style={{ width: `${Math.min(100, Number(contest.achievement?.qualification_percent || 0))}%` }} />
          </div>
          <p className="text-sm text-[#10672B]">
            ₹{Math.round(contest.achievement?.disbursed_amount || 0).toLocaleString("en-IN")} · {contest.achievement?.qualification_percent || 0}% · {contest.achievement?.status || contest.achievement?.reward_status}
          </p>
          {(contest.slabs || []).map((slab) => (
            <div key={slab.label} className="text-sm text-[#390A5D]">
              {slab.reward_destination} · {slab.reward_title} · ₹{Math.round(slab.target_value).toLocaleString("en-IN")}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
