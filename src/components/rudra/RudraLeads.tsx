import { useEffect, useState } from "react";
import {
  consentRudraLead,
  followupRudraLead,
  getRudraLeads,
  type RudraDeskLead,
} from "@/lib/python-api";

export function RudraLeads() {
  const [rows, setRows] = useState<RudraDeskLead[]>([]);
  const [alerts, setAlerts] = useState<{ id: string; title: string }[]>([]);
  const [scoring, setScoring] = useState("");
  const [note, setNote] = useState<string | null>(null);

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

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Lead Desk</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{scoring || "Scoring uses enquiry and workflow fields only."}</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Meta leads only</h3>
        <p className="mt-1 text-sm text-[#5c4d72]">CRM leads, website leads and employee records are not added here. New leads arrive from Meta Lead Ads.</p>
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
