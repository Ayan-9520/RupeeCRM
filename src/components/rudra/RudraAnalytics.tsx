import { useEffect, useState } from "react";
import { getRudraFinance, getRudraOverview, type RudraOverviewPayload } from "@/lib/python-api";

export function RudraAnalytics() {
  const [overview, setOverview] = useState<RudraOverviewPayload | null>(null);
  const [finance, setFinance] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([getRudraOverview(), getRudraFinance()])
      .then(([nextOverview, nextFinance]) => {
        setOverview(nextOverview);
        setFinance(nextFinance);
      })
      .catch((err: Error) => setError(err.message));
  }, []);

  if (error) return <p className="text-sm text-amber-700">{error}</p>;
  if (!overview || !finance) return <div className="h-40 animate-pulse rounded-2xl bg-white" />;

  const metrics = overview.metrics;
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Analytics & Reports</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">Live CRM counts. Channel totals stay separate. Missing expense data is shown as unavailable.</p>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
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
        <p>Profitability: {finance.profitability == null ? "Unavailable until expenses are stored" : String(finance.profitability)}</p>
      </div>
    </section>
  );
}
