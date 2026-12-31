import { useEffect, useState } from "react";
import { getRudraCalculators, runRudraCalculator, saveRudraCalcPolicy, type RudraCalcPolicy } from "@/lib/python-api";

export function RudraEligibility() {
  const [policies, setPolicies] = useState<RudraCalcPolicy[]>([]);
  const [disclaimer, setDisclaimer] = useState("Preliminary estimate only. This is not lender approval.");
  const [note, setNote] = useState<string | null>(null);
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [form, setForm] = useState({
    kind: "eligibility",
    product: "lap",
    amount: "1800000",
    rate: "10",
    months: "120",
    monthly_income: "80000",
    existing_emi: "10000",
    asset_value: "4000000",
    vehicle_age: "4",
    emi: "25000",
  });

  const load = () => {
    getRudraCalculators()
      .then((data) => {
        setPolicies(data.policies);
        setDisclaimer(data.disclaimer);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const run = async () => {
    const data = await runRudraCalculator({
      ...form,
      amount: Number(form.amount || 0),
      rate: Number(form.rate || 0),
      months: Number(form.months || 0),
      monthly_income: Number(form.monthly_income || 0),
      existing_emi: Number(form.existing_emi || 0),
      asset_value: Number(form.asset_value || 0),
      vehicle_age: Number(form.vehicle_age || 0),
      emi: Number(form.emi || 0),
    });
    setResult(data);
    setNote(String(data.disclaimer || disclaimer));
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Eligibility Calculators</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{disclaimer} PAN, Aadhaar and Experian stay disconnected.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div className="grid gap-2 md:grid-cols-3">
          <select value={form.kind} onChange={(event) => setForm({ ...form, kind: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="emi">EMI</option>
            <option value="loan_amount">Loan amount from EMI</option>
            <option value="ltv">LTV</option>
            <option value="foir">FOIR</option>
            <option value="eligibility">Preliminary eligibility</option>
            <option value="tenure_compare">Tenure comparison</option>
            <option value="lap_value">LAP property value</option>
            <option value="used_car_value">Used-car valuation</option>
          </select>
          <select value={form.product} onChange={(event) => setForm({ ...form, product: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <input value={form.amount} onChange={(event) => setForm({ ...form, amount: event.target.value })} placeholder="Loan amount" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.rate} onChange={(event) => setForm({ ...form, rate: event.target.value })} placeholder="Rate %" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.months} onChange={(event) => setForm({ ...form, months: event.target.value })} placeholder="Tenure months" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.monthly_income} onChange={(event) => setForm({ ...form, monthly_income: event.target.value })} placeholder="Monthly income" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.existing_emi} onChange={(event) => setForm({ ...form, existing_emi: event.target.value })} placeholder="Existing EMI" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.asset_value} onChange={(event) => setForm({ ...form, asset_value: event.target.value })} placeholder="Property or vehicle value" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.vehicle_age} onChange={(event) => setForm({ ...form, vehicle_age: event.target.value })} placeholder="Vehicle age" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <button type="button" onClick={() => void run()} className="mt-3 rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Calculate</button>
        {note ? <p className="mt-3 text-sm text-[#10662A]">{note}</p> : null}
        {result ? <pre className="mt-3 overflow-auto rounded-lg bg-[#F7FBF8] p-3 text-xs text-[#14281c]">{JSON.stringify(result, null, 2)}</pre> : null}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        {policies.map((policy) => (
          <article key={policy.product} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{policy.product === "lap" ? "LAP assumptions" : "Used car assumptions"}</h3>
            <p className="mt-1 text-xs text-[#5c4d72]">{policy.label}</p>
            <p className="mt-2 text-sm text-[#5c4d72]">FOIR {policy.max_foir}% · LTV {policy.max_ltv}% · Rate {policy.default_rate}% · Tenure {policy.default_tenure} months</p>
            <button
              type="button"
              onClick={() => void saveRudraCalcPolicy(policy.product, { max_foir: policy.max_foir, max_ltv: policy.max_ltv }).then(load)}
              className="mt-3 rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]"
            >
              Keep current assumptions
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}
