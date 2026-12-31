import { useEffect, useState } from "react";
import {
  consentRudraLead,
  createRudraLead,
  followupRudraLead,
  getRudraLeads,
  importRudraLeads,
  type RudraDeskLead,
} from "@/lib/python-api";

export function RudraLeads() {
  const [rows, setRows] = useState<RudraDeskLead[]>([]);
  const [alerts, setAlerts] = useState<{ id: string; title: string }[]>([]);
  const [scoring, setScoring] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [form, setForm] = useState({ applicant_name: "", full_phone: "", city: "", product: "lap", loan_amount: "", consent: false });

  const load = () => {
    getRudraLeads()
      .then((data) => {
        setRows(data.leads);
        setAlerts(data.alerts);
        setScoring(data.scoring);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const create = async () => {
    const result = await createRudraLead({ ...form, loan_amount: Number(form.loan_amount || 0), consent: form.consent });
    setNote(result.duplicate ? "Duplicate lead was not created again." : "Lead stored with consent.");
    load();
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Lead Desk</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{scoring || "Scoring uses enquiry and workflow fields only."}</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Manual lead</h3>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          <input value={form.applicant_name} onChange={(event) => setForm({ ...form, applicant_name: event.target.value })} placeholder="Name" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.full_phone} onChange={(event) => setForm({ ...form, full_phone: event.target.value })} placeholder="Mobile" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.city} onChange={(event) => setForm({ ...form, city: event.target.value })} placeholder="City" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <select value={form.product} onChange={(event) => setForm({ ...form, product: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <input value={form.loan_amount} onChange={(event) => setForm({ ...form, loan_amount: event.target.value })} placeholder="Loan amount" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <label className="flex items-center gap-2 text-sm text-[#390A5D]"><input type="checkbox" checked={form.consent} onChange={(event) => setForm({ ...form, consent: event.target.checked })} /> Consent recorded</label>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" onClick={() => void create()} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Save lead</button>
          <input type="file" accept=".csv,.xlsx" onChange={(event) => event.target.files?.[0] && void importRudraLeads(event.target.files[0]).then((result) => { setNote(`Created ${result.created}. Duplicates ${result.duplicates}.`); load(); })} className="text-sm" />
        </div>
        {note ? <p className="mt-3 text-sm text-[#10662A]">{note}</p> : null}
      </div>
      {alerts.map((alert) => <p key={alert.id} className="text-sm text-amber-700">{alert.title}</p>)}
      <div className="space-y-3">
        {rows.map((row) => (
          <article key={row.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold text-[#390A5D]">{row.applicant_name}</h3>
              <span className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">{row.score} · {row.score_points}</span>
            </div>
            <p className="mt-1 text-sm text-[#5c4d72]">{row.masked_phone} · {row.city} · {row.product} · {row.source || "unknown"} · {row.age_days} days</p>
            <p className="mt-1 text-xs text-[#5c4d72]">Consent {row.consent ? "yes" : "no"} · Opt-out {row.opt_out ? "yes" : "no"} · Converted {row.converted ? "yes" : "no"}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button type="button" onClick={() => void followupRudraLead(row.id, new Date(Date.now() + 86400000).toISOString()).then(load)} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Follow-up tomorrow</button>
              <button type="button" onClick={() => void consentRudraLead(row.id, { consent: true, opt_out: true, reason: "Customer asked to stop" }).then(load)} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Record opt-out</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
