import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2, Trophy } from "lucide-react";
import { request } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/contest-monitor")({
  head: () => ({ meta: [{ title: "Contest Monitor — RupeeDial" }] }),
  component: ContestMonitorPage,
});

type Monitor = {
  desk: string;
  can_follow_up: boolean;
  published: number;
  message: string;
  contests: Array<{ id: string; title: string; start_on: string; end_on: string }>;
  partners: Array<Record<string, unknown>>;
  near: Array<Record<string, unknown>>;
  pending_pdd: Array<Record<string, unknown>>;
  alerts: Array<{ kind: string; title: string }>;
  followups: Array<{ id: string; title: string; note: string; status: string; due_on: string; partner_id: string }>;
  marketing: Array<{ id: string; title: string; body: string }>;
  team: { assigned: number; tracked: number; qualified: number; near: number; pending_pdd: number };
};

function money(value: unknown) {
  const amount = Number(value || 0);
  if (amount >= 1e7) return `₹${(amount / 1e7).toFixed(2)} Cr`;
  if (amount >= 1e5) return `₹${(amount / 1e5).toFixed(2)} L`;
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

function ContestMonitorPage() {
  const [data, setData] = useState<Monitor | null>(null);
  const [error, setError] = useState("");
  const [partnerId, setPartnerId] = useState("");
  const [title, setTitle] = useState("Contest follow-up");
  const [note, setNote] = useState("");

  async function reload() {
    try {
      const payload = await request<Monitor>("/api/contest-monitor");
      setData(payload);
      setError("");
      if (!partnerId && payload.partners[0]) setPartnerId(String(payload.partners[0].user_id || ""));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load contest monitor");
    }
  }

  useEffect(() => {
    void reload();
  }, []);

  if (!data && !error) {
    return (
      <div className="grid min-h-[40vh] place-items-center text-[#10672B]">
        <Loader2 className="size-6 animate-spin" />
      </div>
    );
  }

  return (
    <div className="space-y-5 p-4 md:p-6">
      <div className="flex items-center gap-3">
        <Trophy className="size-6 text-[#10672B]" />
        <div>
          <h1 className="text-2xl font-extrabold text-[#390A5D]">Contest monitor</h1>
          <p className="text-sm text-[#5c4d72]">Assigned DSA contest performance for this desk. Budget and reward cost stay hidden.</p>
        </div>
      </div>
      {error ? <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-700">{error}</p> : null}
      {data && data.published === 0 ? (
        <div className="rounded-2xl border border-[#d8ecdd] bg-white p-6">
          <p className="font-semibold text-[#390A5D]">No published contests</p>
          <p className="mt-1 text-sm text-[#5c4d72]">Assigned DSA contest rows appear after authorized publish.</p>
        </div>
      ) : null}
      {data && data.published > 0 ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {[
              ["Assigned DSAs", data.team.assigned],
              ["Tracked", data.team.tracked],
              ["Qualified", data.team.qualified],
              ["Near qualification", data.team.near],
              ["Pending PDD", data.team.pending_pdd],
            ].map(([label, value]) => (
              <div key={String(label)} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
                <p className="text-xs font-semibold uppercase tracking-wide text-[#5c4d72]">{label}</p>
                <p className="mt-1 text-2xl font-extrabold text-[#10672B]">{value}</p>
              </div>
            ))}
          </div>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-extrabold text-[#390A5D]">Assigned DSA performance</h2>
            <div className="mt-3 overflow-x-auto">
              <table className="min-w-full text-left text-sm">
                <thead className="text-xs uppercase text-[#5c4d72]">
                  <tr>
                    <th className="py-2">DSA</th>
                    <th>Contest</th>
                    <th>Eligible</th>
                    <th>Remaining</th>
                    <th>PDD</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {data.partners.map((row) => (
                    <tr key={`${row.user_id}-${row.contest_id}`} className="border-t border-[#eef6f0]">
                      <td className="py-2 font-semibold text-[#390A5D]">
                        {String(row.name)} · {String(row.dsa_id || "")}
                      </td>
                      <td>{String(row.contest || "")}</td>
                      <td>{money(row.eligible_business ?? row.disbursed_amount)}</td>
                      <td>{money(row.remaining_target)}</td>
                      <td>{Number(row.pending_pdd_files || 0)}</td>
                      <td>{String(row.status || "")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <div className="grid gap-4 lg:grid-cols-2">
            <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
              <h2 className="font-extrabold text-[#390A5D]">Qualification alerts</h2>
              <div className="mt-3 space-y-2">
                {data.alerts.length === 0 ? <p className="text-sm text-[#5c4d72]">No near-qualification or PDD alerts.</p> : null}
                {data.alerts.map((alert) => (
                  <p key={alert.title} className="rounded-xl bg-[#F5FFF8] px-3 py-2 text-sm text-[#390A5D]">
                    {alert.title}
                  </p>
                ))}
              </div>
            </section>
            <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
              <h2 className="font-extrabold text-[#390A5D]">Approved contest materials</h2>
              <div className="mt-3 space-y-2">
                {data.marketing.length === 0 ? <p className="text-sm text-[#5c4d72]">No approved contest materials yet.</p> : null}
                {data.marketing.map((item) => (
                  <div key={item.id} className="rounded-xl bg-[#F5FFF8] px-3 py-2">
                    <p className="font-semibold text-[#390A5D]">{item.title}</p>
                    <p className="text-sm text-[#5c4d72]">{item.body}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-extrabold text-[#390A5D]">Follow-up tasks</h2>
            {data.can_follow_up ? (
              <form
                className="mt-3 grid gap-2 md:grid-cols-4"
                onSubmit={async (event) => {
                  event.preventDefault();
                  const contestId = String(data.contests[0]?.id || data.partners.find((row) => String(row.user_id) === partnerId)?.contest_id || "");
                  try {
                    await request("/api/contest-monitor/followups", {
                      method: "POST",
                      body: JSON.stringify({ contest_id: contestId, partner_id: partnerId, title, note }),
                    });
                    toast.success("Follow-up saved");
                    setNote("");
                    await reload();
                  } catch (err) {
                    toast.error(err instanceof Error ? err.message : "Could not save follow-up");
                  }
                }}
              >
                <select value={partnerId} onChange={(event) => setPartnerId(event.target.value)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm">
                  {data.partners.map((row) => (
                    <option key={String(row.user_id)} value={String(row.user_id)}>
                      {String(row.name)}
                    </option>
                  ))}
                </select>
                <input value={title} onChange={(event) => setTitle(event.target.value)} className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <input value={note} onChange={(event) => setNote(event.target.value)} placeholder="Note" className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm" />
                <button type="submit" className="rounded-xl bg-[#10672B] px-4 py-2 text-sm font-semibold text-white">
                  Create follow-up
                </button>
              </form>
            ) : (
              <p className="mt-2 text-sm text-[#5c4d72]">This desk can monitor assigned DSAs. Follow-up creation stays with relationship managers.</p>
            )}
            <div className="mt-3 space-y-2">
              {data.followups.map((row) => (
                <div key={row.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-[#F5FFF8] px-3 py-2">
                  <div>
                    <p className="font-semibold text-[#390A5D]">{row.title}</p>
                    <p className="text-sm text-[#5c4d72]">
                      {row.note} · {row.status}
                    </p>
                  </div>
                  {row.status !== "done" && data.can_follow_up ? (
                    <button
                      type="button"
                      className="rounded-lg border border-[#10672B] px-3 py-1 text-xs font-semibold text-[#10672B]"
                      onClick={async () => {
                        await request(`/api/contest-monitor/followups/${row.id}/done`, { method: "POST" });
                        await reload();
                      }}
                    >
                      Mark done
                    </button>
                  ) : null}
                </div>
              ))}
            </div>
          </section>
        </>
      ) : null}
    </div>
  );
}
