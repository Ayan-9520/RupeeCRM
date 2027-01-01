import { useEffect, useState } from "react";
import {
  downloadRudraReport,
  generateRudraReport,
  getRudraFinance,
  getRudraForecast,
  getRudraLedger,
  getRudraOverview,
  getRudraPilot,
  reviewRudraExpense,
  saveRudraExpense,
  simulateRudraPilot,
  type RudraOverviewPayload,
} from "@/lib/python-api";

export function RudraAnalytics() {
  const [overview, setOverview] = useState<RudraOverviewPayload | null>(null);
  const [finance, setFinance] = useState<Record<string, unknown> | null>(null);
  const [ledger, setLedger] = useState<{ expenses: { id: string; category: string; amount: number; status: string; spent_on: string }[]; pending: number; note: string } | null>(null);
  const [forecast, setForecast] = useState<{ expected_commission_revenue: number | null; warnings: string[]; assumptions: string[]; guaranteed: boolean } | null>(null);
  const [pilot, setPilot] = useState<{ name: string; start_on: string; end_on: string; comparison: { metric: string; target: number; actual: number }[]; alerts: string[]; note: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [amount, setAmount] = useState("1500");
  const [sim, setSim] = useState<string | null>(null);

  const load = () => {
    Promise.all([getRudraOverview(), getRudraFinance(), getRudraLedger(), getRudraForecast(), getRudraPilot()])
      .then(([nextOverview, nextFinance, nextLedger, nextForecast, nextPilot]) => {
        setOverview(nextOverview);
        setFinance(nextFinance);
        setLedger(nextLedger);
        setForecast(nextForecast);
        setPilot(nextPilot);
      })
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  if (error) return <p className="text-sm text-amber-700">{error}</p>;
  if (!overview || !finance || !ledger || !forecast || !pilot) return <div className="h-40 animate-pulse rounded-2xl bg-white" />;

  const metrics = overview.metrics;
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Analytics & Reports</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">Meta lead counts, approved expenses, historical forecasts and JFM 2027 pilot tracking. Forecasts are not guaranteed. No payment is executed.</p>
      </div>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        {overview.channels.map((channel) => (
          <article key={channel.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{channel.title}</h3>
            <p className="mt-2 text-sm text-[#5c4d72]">{channel.cases ?? 0} cases</p>
            <p className="text-sm text-[#5c4d72]">Disbursed amount ₹{Math.round(channel.disbursed_amount ?? 0).toLocaleString("en-IN")}</p>
          </article>
        ))}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 text-sm text-[#5c4d72]">
        <p>Commission collected: ₹{Math.round(Number(metrics.commission_revenue || 0)).toLocaleString("en-IN")}</p>
        <p>DSA payouts paid: ₹{Math.round(Number(metrics.dsa_payouts || 0)).toLocaleString("en-IN")}</p>
        <p>Retained after paid payouts: ₹{Math.round(Number(metrics.retained_revenue || 0)).toLocaleString("en-IN")}</p>
        <p>Operating expenses: {finance.operating_expenses == null ? "Unavailable" : String(finance.operating_expenses)}</p>
        <p>Campaign expenses: {finance.campaign_expenses == null ? "Unavailable" : `₹${Math.round(Number(finance.campaign_expenses)).toLocaleString("en-IN")} (${String(finance.campaign_expenses_status || "manual")})`}</p>
        <p>Profitability: {finance.profitability == null ? "Unavailable until expenses are stored" : String(finance.profitability)}</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Expense ledger</h3>
        <p className="mt-1 text-sm text-[#5c4d72]">{ledger.note}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <input value={amount} onChange={(event) => setAmount(event.target.value)} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <button type="button" onClick={() => void saveRudraExpense({ category: "other", amount: Number(amount), channel: "unclassified", note: "Manual operating expense" }).then(() => { setNote("Expense stored as pending. Approval does not pay."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Save expense</button>
        </div>
        {note ? <p className="mt-2 text-sm text-[#10662A]">{note}</p> : null}
        <div className="mt-3 space-y-2">
          {ledger.expenses.slice(0, 8).map((row) => (
            <div key={row.id} className="flex flex-wrap items-center justify-between gap-2 text-sm text-[#5c4d72]">
              <span>{row.category} · ₹{row.amount} · {row.status} · {row.spent_on}</span>
              {row.status === "pending" ? <button type="button" onClick={() => void reviewRudraExpense(row.id, "approved").then(load)} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Approve</button> : null}
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 text-sm text-[#5c4d72]">
        <h3 className="font-semibold text-[#390A5D]">Forecast</h3>
        <p className="mt-1">Expected commission: {forecast.expected_commission_revenue == null ? "Unavailable" : `₹${forecast.expected_commission_revenue}`}</p>
        <p>Guaranteed: {forecast.guaranteed ? "yes" : "no"}</p>
        {forecast.warnings.map((item) => <p key={item}>{item}</p>)}
        {forecast.assumptions.map((item) => <p key={item}>{item}</p>)}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">{pilot.name}</h3>
        <p className="mt-1 text-sm text-[#5c4d72]">{pilot.start_on} to {pilot.end_on}. {pilot.note}</p>
        {pilot.comparison.slice(0, 6).map((row) => <p key={row.metric} className="text-sm text-[#5c4d72]">{row.metric}: actual {row.actual} / target {row.target}</p>)}
        {pilot.alerts.slice(0, 4).map((item) => <p key={item} className="text-sm text-amber-700">{item}</p>)}
        <button type="button" onClick={() => void simulateRudraPilot({ raw_leads: 100, qualify_rate: 40, login_rate: 50, disburse_rate: 40, avg_ticket: 1500000, commission_rate: 1, advertising_budget: 20000 }).then((data) => setSim(`${data.note} Simulated revenue ₹${data.revenue}.`))} className="mt-3 rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Run simulator</button>
        {sim ? <p className="mt-2 text-sm text-[#10662A]">{sim}</p> : null}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">MIS exports</h3>
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={() => void generateRudraReport("monthly_mis").then(() => setNote("Monthly MIS stored from live figures."))} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Generate monthly MIS</button>
          {(["csv", "xlsx", "pdf"] as const).map((format) => (
            <button
              key={format}
              type="button"
              onClick={() => void downloadRudraReport("monthly_mis", format).then((blob) => {
                const url = URL.createObjectURL(blob);
                const link = document.createElement("a");
                link.href = url;
                link.download = `rudra-monthly-mis.${format}`;
                link.click();
                URL.revokeObjectURL(url);
              })}
              className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]"
            >
              Export {format.toUpperCase()}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
