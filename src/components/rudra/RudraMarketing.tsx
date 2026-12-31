import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getRudraMarketing, type RudraMarketingPayload } from "@/lib/python-api";

const money = (value: number | string | null | undefined) =>
  value == null || value === "" ? "Unavailable" : `₹${Math.round(Number(value)).toLocaleString("en-IN")}`;

export function RudraMarketing() {
  const [data, setData] = useState<RudraMarketingPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [grain, setGrain] = useState<"daily" | "weekly" | "monthly">("daily");

  useEffect(() => {
    getRudraMarketing()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  if (error) return <p className="text-sm text-amber-700">{error}</p>;
  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-white" />;

  const totals = data.totals;
  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Marketing Intelligence</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{data.meta.reason} Figures use stored drafts, imported leads and manual spend. Provider metrics stay unavailable until Meta is connected.</p>
      </div>

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4"><p className="text-xs text-[#5c4d72]">Advertising expenditure</p><p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">{money(totals.advertising_expenditure)}</p><p className="text-[11px] text-[#7a7190]">{String(totals.spend_source)}</p></article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4"><p className="text-xs text-[#5c4d72]">Cost per lead</p><p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">{money(totals.cost_per_lead)}</p></article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4"><p className="text-xs text-[#5c4d72]">Revenue to ad spend</p><p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">{totals.revenue_to_ad_spend == null ? "Unavailable" : String(totals.revenue_to_ad_spend)}</p></article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4"><p className="text-xs text-[#5c4d72]">Campaign profitability</p><p className="mt-2 font-display text-2xl font-bold text-[#390A5D]">{money(totals.profitability)}</p></article>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Facebook</h3>
          <p className="mt-2 text-sm text-[#5c4d72]">{Number(data.facebook.campaigns || 0)} campaigns · {Number(data.facebook.leads || 0)} leads · provider {String(data.facebook.provider)}</p>
        </article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Instagram</h3>
          <p className="mt-2 text-sm text-[#5c4d72]">{Number(data.instagram.campaigns || 0)} campaigns · {Number(data.instagram.leads || 0)} leads · provider {String(data.instagram.provider)}</p>
        </article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Loan Against Property</h3>
          <p className="mt-2 text-sm text-[#5c4d72]">{Number(data.products.lap.leads || 0)} leads · spend {money(data.products.lap.spend)}</p>
        </article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Used Car Loan</h3>
          <p className="mt-2 text-sm text-[#5c4d72]">{Number(data.products.used_car.leads || 0)} leads · spend {money(data.products.used_car.spend)}</p>
        </article>
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Lead conversion funnel</h3>
        <p className="mt-2 text-sm text-[#5c4d72]">{data.funnel.raw_leads} raw · {data.funnel.qualified_leads} qualified · {data.funnel.loan_logins} logins · {data.funnel.disbursements} disbursements</p>
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-semibold text-[#390A5D]">Lead trend</h3>
          <div className="flex gap-2">
            {(["daily", "weekly", "monthly"] as const).map((item) => (
              <button key={item} type="button" onClick={() => setGrain(item)} className={`rounded-full px-3 py-1 text-xs font-semibold ${grain === item ? "bg-[#10662A] text-white" : "border border-[#d8ecdd] text-[#390A5D]"}`}>{item}</button>
            ))}
          </div>
        </div>
        <div className="mt-3 h-56">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.trends[grain]}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="period" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Bar dataKey="leads" fill="#10662A" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Best campaigns</h3>
          {data.best.map((row) => <p key={row.id} className="mt-2 text-sm text-[#5c4d72]">{row.name} · {row.qualified_leads} qualified</p>)}
        </article>
        <article className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <h3 className="font-semibold text-[#390A5D]">Worst campaigns</h3>
          {data.worst.map((row) => <p key={row.id} className="mt-2 text-sm text-[#5c4d72]">{row.name} · {row.raw_leads} leads</p>)}
        </article>
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">City and state</h3>
        {data.geo.length === 0 ? <p className="mt-2 text-sm text-[#5c4d72]">No imported campaign leads yet.</p> : null}
        {data.geo.map((row) => <p key={`${row.city}-${row.state}`} className="mt-2 text-sm text-[#5c4d72]">{row.city}, {row.state}: {row.leads}</p>)}
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Campaign comparison</h3>
        {data.campaigns.map((row) => (
          <p key={row.id} className="mt-2 text-sm text-[#5c4d72]">
            {row.name}: {row.raw_leads} leads, CPL {money(row.cost_per_lead)}, utilization {row.budget_utilization == null ? "Unavailable" : `${row.budget_utilization}%`}
          </p>
        ))}
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Alerts</h3>
        {data.alerts.map((alert) => <p key={alert.id} className="mt-2 text-sm text-[#5c4d72]">{alert.title}. {alert.note}</p>)}
      </div>
    </section>
  );
}
