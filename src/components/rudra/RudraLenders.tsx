import { useEffect, useState } from "react";
import { getRudraLenders, matchRudraLenders, publishRudraLenderPolicy, saveRudraLenderPolicy, type RudraLenderPolicy } from "@/lib/python-api";

export function RudraLenders() {
  const [policies, setPolicies] = useState<RudraLenderPolicy[]>([]);
  const [note, setNote] = useState("Matching uses published policy entered by authorized staff.");
  const [result, setResult] = useState<string | null>(null);
  const [form, setForm] = useState({
    lender_name: "",
    product: "lap",
    min_amount: "500000",
    max_amount: "5000000",
    rate_min: "9",
    rate_max: "12",
    tenure_min: "36",
    tenure_max: "180",
    max_ltv: "60",
    max_foir: "50",
    min_income: "30000",
    cities: "Pune, Mumbai",
    source_ref: "",
  });
  const [match, setMatch] = useState({ product: "lap", amount: "1800000", monthly_income: "80000", existing_emi: "10000", asset_value: "4000000", city: "Pune", months: "120" });

  const load = () => {
    getRudraLenders()
      .then((data) => {
        setPolicies(data.policies);
        setNote(data.note);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    await saveRudraLenderPolicy({
      ...form,
      min_amount: Number(form.min_amount),
      max_amount: Number(form.max_amount),
      rate_min: Number(form.rate_min),
      rate_max: Number(form.rate_max),
      tenure_min: Number(form.tenure_min),
      tenure_max: Number(form.tenure_max),
      max_ltv: Number(form.max_ltv),
      max_foir: Number(form.max_foir),
      min_income: Number(form.min_income),
      cities: form.cities.split(",").map((item) => item.trim()).filter(Boolean),
    });
    setNote("Draft saved. Publishing needs a source reference.");
    load();
  };

  const runMatch = async () => {
    const data = await matchRudraLenders({
      ...match,
      amount: Number(match.amount),
      monthly_income: Number(match.monthly_income),
      existing_emi: Number(match.existing_emi),
      asset_value: Number(match.asset_value),
      months: Number(match.months),
    });
    setResult(`${data.disclaimer} Matches: ${data.matches.map((item) => item.lender_name).join(", ") || "none"}. Published policies: ${data.published_policies}.`);
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Lender Matching</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{note} Results stay preliminary. No final credit decision is made.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Policy draft</h3>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          <input value={form.lender_name} onChange={(event) => setForm({ ...form, lender_name: event.target.value })} placeholder="Lender name" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <select value={form.product} onChange={(event) => setForm({ ...form, product: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <input value={form.source_ref} onChange={(event) => setForm({ ...form, source_ref: event.target.value })} placeholder="Source reference" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.cities} onChange={(event) => setForm({ ...form, cities: event.target.value })} placeholder="Cities" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <button type="button" onClick={() => void save()} className="mt-3 rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Save draft</button>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Preliminary match</h3>
        <div className="mt-3 grid gap-2 md:grid-cols-3">
          <input value={match.amount} onChange={(event) => setMatch({ ...match, amount: event.target.value })} placeholder="Amount" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={match.monthly_income} onChange={(event) => setMatch({ ...match, monthly_income: event.target.value })} placeholder="Income" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={match.city} onChange={(event) => setMatch({ ...match, city: event.target.value })} placeholder="City" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <button type="button" onClick={() => void runMatch()} className="mt-3 rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Match lenders</button>
        {result ? <p className="mt-3 text-sm text-[#10662A]">{result}</p> : null}
      </div>
      <div className="space-y-3">
        {policies.map((policy) => (
          <article key={policy.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{policy.lender_name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">{policy.product} · {policy.status} · LTV {policy.max_ltv}% · FOIR {policy.max_foir}%</p>
            {policy.status !== "published" ? (
              <button type="button" onClick={() => void publishRudraLenderPolicy(policy.id).then(load).catch((err: Error) => setNote(err.message))} className="mt-3 rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Publish sourced policy</button>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
}
