import { useEffect, useState } from "react";
import { Link } from "@tanstack/react-router";
import { getRudraOverview, postRudraCommand, waitForRudraTask, type RudraOverviewPayload } from "@/lib/python-api";
import { RUDRA_AGENTS } from "@/lib/rudra";
import { RudraCommandBox } from "@/components/rudra/RudraCommandBox";

function useCount(value: number | null) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    if (value == null) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce) {
      setShown(value);
      return;
    }
    const start = performance.now();
    let frame = 0;
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / 700);
      setShown(Math.round(value * progress));
      if (progress < 1) frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [value]);
  return shown;
}

function MetricCard({ label, value, note }: { label: string; value: number | null; note: string }) {
  const shown = useCount(value);
  return (
    <article className="rudra-fade rounded-2xl border border-[#d8ecdd] bg-white p-4">
      <p className="text-xs font-semibold text-[#5c4d72]">{label}</p>
      <p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">{value == null ? "—" : shown.toLocaleString("en-IN")}</p>
      <p className="mt-1 text-[11px] text-[#7a7190]">{note}</p>
    </article>
  );
}

export function RudraOverview() {
  const [payload, setPayload] = useState<RudraOverviewPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const load = (silent = false) => {
    if (!silent) setLoading(true);
    getRudraOverview()
      .then(setPayload)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
    const timer = window.setInterval(() => load(true), 4000);
    return () => window.clearInterval(timer);
  }, []);

  if (loading && !payload) {
    return (
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {Array.from({ length: 8 }).map((_, index) => (
          <div key={index} className="h-24 animate-pulse rounded-2xl bg-white" />
        ))}
      </div>
    );
  }

  const metrics = payload?.metrics;
  const connected = Boolean(metrics?.connected);
  const engine = payload?.engine;
  const intelligence = payload?.intelligence;

  return (
    <div className="space-y-5">
      {payload?.simulation ? (
        <p className="rounded-xl border border-[#d8ecdd] bg-[#E8F7EC] px-3 py-2 text-sm font-semibold text-[#10662A]">Simulation mode is on. Activity below is labelled and no external action runs.</p>
      ) : null}
      {payload?.paused ? (
        <p className="rounded-xl border border-[#d8ecdd] bg-white px-3 py-2 text-sm font-semibold text-[#390A5D]">Emergency pause is on. New execution is stopped.</p>
      ) : null}
      {error ? <p className="text-sm text-amber-700">{error}</p> : null}

      <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Total leads" value={connected ? metrics?.total_leads ?? 0 : null} note={connected ? "Meta leads" : "Unavailable"} />
        <MetricCard label="Qualified leads" value={connected ? metrics?.qualified_leads ?? 0 : null} note={metrics?.qualified_basis || "Unavailable"} />
        <MetricCard label="Calls completed" value={connected ? metrics?.calls_completed ?? 0 : null} note="Mock dispositions on Meta leads" />
        <MetricCard label="Active cases" value={connected ? metrics?.active_cases ?? 0 : null} note="Open Meta lead files" />
        <MetricCard label="Logins" value={connected ? metrics?.logins ?? 0 : null} note="CRM logins stay outside RUDRA" />
        <MetricCard label="Disbursements" value={connected ? metrics?.disbursements ?? 0 : null} note="CRM disbursals stay outside RUDRA" />
        <MetricCard label="Commission collected" value={connected ? Math.round(metrics?.commission_revenue ?? 0) : null} note="CRM commission stays outside RUDRA" />
        <MetricCard label="Pending documents" value={connected ? metrics?.pending_documents ?? 0 : null} note="Pending, rejected or missing" />
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Task engine</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">
          Queue: {engine?.backend === "celery" ? "Redis worker" : "In-process fallback"} · {engine?.queued ?? 0} open tasks. External send, call and payment stay blocked.
        </p>
        <p className="mt-1 text-sm text-[#5c4d72]">
          Intelligence: {intelligence?.model_powered ? "local model connected" : "rule-based"} · {intelligence?.reason || "Deterministic CRM calculations. No paid model is called."}
        </p>
      </section>

      <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {(payload?.channels ?? []).map((channel) => (
          <article key={channel.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <p className="text-[11px] font-bold uppercase tracking-[0.14em] text-[#10662A]">Business channel</p>
            <h2 className="mt-1 font-semibold text-[#390A5D]">{channel.title}</h2>
            <p className="mt-1 text-sm text-[#5c4d72]">{channel.owner}</p>
            <p className="mt-2 text-sm text-[#390A5D]">{channel.cases ?? 0} cases · ₹{Math.round(channel.disbursed_amount ?? 0).toLocaleString("en-IN")}</p>
            <p className="mt-1 text-xs text-[#5c4d72]">{channel.leads ?? 0} leads on this stored channel</p>
            <p className="mt-2 text-xs leading-5 text-[#5c4d72]">{channel.note}</p>
          </article>
        ))}
      </section>

      <div className="grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h2 className="font-semibold text-[#390A5D]">AI agents</h2>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {(payload?.agents ?? []).map((agent) => {
              const copy = RUDRA_AGENTS.find((item) => item.id === agent.id);
              return (
                <div key={agent.id} className={`rounded-xl border border-[#e3ece6] bg-[#f7faf8] px-3 py-2.5 ${agent.status === "running" ? "rudra-agent-live" : ""}`}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-sm font-semibold text-[#390A5D]">{agent.title}</p>
                    <span className="text-[10px] font-bold uppercase tracking-wide text-[#10662A]">{agent.status}</span>
                  </div>
                  <p className="mt-1 text-xs leading-5 text-[#5c4d72]">{copy?.work}</p>
                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-[#e3ece6]">
                    <div className="h-full bg-[#10662A]" style={{ width: `${agent.progress ?? 0}%` }} />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <div className="space-y-4">
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-semibold text-[#390A5D]">Approval Centre</h2>
            <p className="mt-2 text-sm text-[#5c4d72]">{payload?.approvals_pending ?? 0} pending. Restricted actions wait for a backend decision.</p>
            <Link to="/dashboard/rudra/$slug" params={{ slug: "approvals" }} className="mt-3 inline-flex text-sm font-semibold text-[#10662A]">
              Open Approval Centre
            </Link>
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-semibold text-[#390A5D]">Recommendations</h2>
            <div className="mt-2 space-y-2">
              {(payload?.recommendations ?? []).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className="block w-full rounded-xl border border-[#e3ece6] bg-[#f7faf8] px-3 py-2 text-left"
                  onClick={() => {
                    void (async () => {
                      await waitForRudraTask(await postRudraCommand(item.command));
                      load(true);
                    })();
                  }}
                >
                  <p className="text-sm font-semibold text-[#390A5D]">{item.title}</p>
                  <p className="mt-1 text-xs text-[#5c4d72]">{item.reason}</p>
                </button>
              ))}
            </div>
          </section>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h2 className="font-semibold text-[#390A5D]">Exceptions</h2>
          <div className="mt-2 space-y-2">
            {(payload?.exceptions ?? []).length === 0 ? <p className="text-sm text-[#5c4d72]">No open exception is stored.</p> : null}
            {(payload?.exceptions ?? []).map((item) => (
              <p key={item.id} className="text-sm text-[#5c4d72]">
                {item.title}: {item.count}. {item.note}
              </p>
            ))}
          </div>
        </section>
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h2 className="font-semibold text-[#390A5D]">Schedules and handoffs</h2>
          <div className="mt-2 space-y-2">
            {(payload?.schedules ?? []).map((item) => (
              <p key={item.id} className="text-xs text-[#5c4d72]">
                {item.name} · {item.enabled ? "on" : "off"}
                {item.next_run_at ? ` · next ${new Date(item.next_run_at).toLocaleString("en-IN")}` : ""}
              </p>
            ))}
            {(payload?.handoffs ?? []).length === 0 ? <p className="text-sm text-[#5c4d72]">No agent handoff yet.</p> : null}
            {(payload?.handoffs ?? []).map((item) => (
              <p key={item.id} className="text-xs text-[#5c4d72]">
                {item.from_agent} → {item.to_agent}: {item.reason}
              </p>
            ))}
          </div>
        </section>
      </div>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Recent tasks</h2>
        <div className="mt-2 space-y-2">
          {(payload?.tasks ?? []).length === 0 ? <p className="text-sm text-[#5c4d72]">No RUDRA task yet.</p> : null}
          {(payload?.tasks ?? []).map((task) => (
            <p key={task.id} className="text-xs text-[#5c4d72]">
              {task.command_text} · {task.agent_id} · {task.status}
            </p>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Activity</h2>
        <div className="mt-2 space-y-2">
          {(payload?.activity ?? []).length === 0 ? <p className="text-sm text-[#5c4d72]">No RUDRA activity yet.</p> : null}
          {(payload?.activity ?? []).map((event) => (
            <p key={event.id} className="text-xs text-[#5c4d72]">
              {event.action.replaceAll("_", " ")}
              {event.created_at ? ` · ${new Date(event.created_at).toLocaleString("en-IN")}` : ""}
            </p>
          ))}
        </div>
      </section>

      <section className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {[
          ["Marketing", "/dashboard/rudra/marketing", "Stored campaign intelligence"],
          ["Communication", "/dashboard/rudra/conversations", "Chat and copied WhatsApp drafts"],
          ["Direct Business", "/dashboard/rudra/direct-business", "RUDRA-owned files"],
          ["DSA Growth", "/dashboard/rudra/partner-growth", "CRM partners stay outside"],
          ["Finance", "/dashboard/rudra/analytics", "Ledger, forecast and pilot"],
        ].map(([title, path, note]) => (
          <Link key={path} to="/dashboard/rudra/$slug" params={{ slug: path.split("/").pop() || "analytics" }} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h2 className="font-semibold text-[#390A5D]">{title}</h2>
            <p className="mt-1 text-xs text-[#5c4d72]">{note}</p>
          </Link>
        ))}
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Budget monitoring</h2>
        <p className="mt-2 text-sm text-[#5c4d72]">Operating expenses: {payload?.finance?.operating_expenses == null ? "Unavailable" : `₹${Math.round(Number(payload.finance.operating_expenses)).toLocaleString("en-IN")}`}</p>
        <p className="text-sm text-[#5c4d72]">Campaign expenses: {payload?.finance?.campaign_expenses == null ? "Unavailable" : `₹${Math.round(Number(payload.finance.campaign_expenses)).toLocaleString("en-IN")}`}</p>
        <p className="text-sm text-[#5c4d72]">Payments executed: {payload?.finance?.payments_executed ? "yes" : "no"}</p>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-semibold text-[#390A5D]">Workflow</h2>
        <div className="mt-3 grid gap-2 md:grid-cols-4">
          {["Command", "Queued task", "Agent handoff or approval", "Internal result"].map((step, index) => (
            <div key={step} className="rounded-xl border border-[#e3ece6] bg-[#f7faf8] px-3 py-2 text-sm text-[#390A5D]">
              {index + 1}. {step}
            </div>
          ))}
        </div>
      </section>

      <RudraCommandBox onDone={() => load(true)} />
    </div>
  );
}
