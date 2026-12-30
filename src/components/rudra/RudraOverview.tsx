import { useEffect, useState } from "react";
import { Link } from "@tanstack/react-router";
import { ShieldCheck } from "lucide-react";
import { getRudraOverview, type RudraOverviewPayload } from "@/lib/python-api";
import { RUDRA_AGENTS, RUDRA_CHANNELS, RUDRA_MODULES } from "@/lib/rudra";

const METRIC_LABELS = [
  "Total leads",
  "Qualified leads",
  "Calls completed",
  "Active cases",
  "Logins",
  "Disbursements",
];

export function RudraOverview() {
  const [payload, setPayload] = useState<RudraOverviewPayload | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getRudraOverview()
      .then(setPayload)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <div className="space-y-5">
      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-6">
        {METRIC_LABELS.map((label) => (
          <article key={label} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <p className="text-xs font-semibold text-[#5c4d72]">{label}</p>
            <p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">—</p>
            <p className="mt-1 text-[11px] text-[#7a7190]">Not connected</p>
          </article>
        ))}
      </section>

      <section className="grid gap-3 lg:grid-cols-3">
        {RUDRA_CHANNELS.map((channel) => (
          <article key={channel.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#10662A]">Business channel</p>
            <h2 className="mt-1 font-semibold text-[#390A5D]">{channel.title}</h2>
            <p className="mt-1 text-sm text-[#5c4d72]">{channel.owner}</p>
            <p className="mt-2 text-sm leading-6 text-[#5c4d72]">{channel.note}</p>
            <p className="mt-3 text-xs font-semibold text-[#10662A]">Reporting stays separate · Not Started</p>
          </article>
        ))}
      </section>

      <div className="grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-semibold text-[#390A5D]">AI agents</h2>
            <span className="rounded-full bg-[#f5fcf7] px-2 py-0.5 text-[11px] font-semibold text-[#5c4d72]">Not Started</span>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {RUDRA_AGENTS.map((agent) => (
              <div key={agent.id} className="rounded-xl border border-[#e3ece6] bg-[#f7faf8] px-3 py-2.5">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-[#390A5D]">{agent.title}</p>
                  <span className="text-[10px] font-bold uppercase tracking-wide text-[#7a7190]">Not Started</span>
                </div>
                <p className="mt-1 text-xs leading-5 text-[#5c4d72]">{agent.work}</p>
              </div>
            ))}
          </div>
        </section>

        <div className="space-y-4">
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-semibold text-[#390A5D]">Approval Centre</h2>
            <p className="mt-2 text-sm text-[#5c4d72]">No approvals yet. Restricted actions will wait here for a human decision.</p>
            <Link to="/dashboard/rudra/approvals" className="mt-3 inline-flex text-sm font-semibold text-[#10662A]">
              Open Approval Centre
            </Link>
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-semibold text-[#390A5D]">Activity</h2>
            <p className="mt-2 text-sm text-[#5c4d72]">No RUDRA activity yet. Live CRM events stay on their current desks.</p>
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <div className="flex items-start gap-2">
              <ShieldCheck className="mt-0.5 size-4 text-[#10662A]" />
              <div>
                <h2 className="font-semibold text-[#390A5D]">Access</h2>
                <p className="mt-1 text-sm text-[#5c4d72]">
                  Admin, CEO and Super Admin only. Existing lead, case, invoice and payout screens are unchanged.
                </p>
                {payload ? (
                  <p className="mt-2 text-xs text-[#7a7190]">Shell confirmed for {payload.viewer.role.replace("_", " ")}.</p>
                ) : null}
                {error ? <p className="mt-2 text-xs text-amber-700">{error}</p> : null}
              </div>
            </div>
          </section>
        </div>
      </div>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Modules</h2>
        <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {RUDRA_MODULES.filter((item) => item.id !== "overview").map((item) => (
            <Link
              key={item.id}
              to="/dashboard/rudra/$slug"
              params={{ slug: item.id }}
              className="rounded-2xl border border-[#e3ece6] bg-[#f7faf8] p-4 hover:bg-white"
            >
              <div className="flex items-center justify-between gap-2">
                <h3 className="font-semibold text-[#390A5D]">{item.title}</h3>
                <span className="text-[10px] font-bold uppercase tracking-wide text-[#7a7190]">Not Started</span>
              </div>
              <p className="mt-1 text-sm text-[#5c4d72]">{item.summary}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-[#0D4F20] p-4 text-white">
        <p className="text-sm font-semibold">Ask RUDRA</p>
        <p className="mt-1 text-sm text-[#d8ecdd]">
          Command execution is off in Phase 1. Later phases will take a typed instruction and still ask for approval before any restricted action.
        </p>
      </section>
    </div>
  );
}
