import { useEffect, useState } from "react";
import { advanceRudraDirect, getRudraDirect, reviewRudraDirect, startRudraDirect } from "@/lib/python-api";

export function RudraDirect() {
  const [note, setNote] = useState("Direct Business uses RUDRA-owned leads only.");
  const [files, setFiles] = useState<{ id: string; applicant_name: string; masked_phone: string; stage: string; next_stage: string | null; consent: boolean; exception: boolean }[]>([]);
  const [leads, setLeads] = useState<{ id: string; applicant_name: string; masked_phone: string; started: boolean }[]>([]);
  const [alerts, setAlerts] = useState<{ id: string; title: string }[]>([]);
  const [analytics, setAnalytics] = useState({ files: 0, disbursed: 0, revenue_recorded: 0, conversion_percent: 0 });

  const load = () => {
    getRudraDirect()
      .then((data) => {
        setFiles(data.files);
        setLeads(data.open_leads);
        setAlerts(data.alerts);
        setAnalytics(data.analytics);
        setNote(data.note);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Direct Business AI</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{note}</p>
        <p className="mt-2 text-sm text-[#5c4d72]">Files {analytics.files} · Disbursed {analytics.disbursed} · Revenue recorded ₹{analytics.revenue_recorded} · Conversion {analytics.conversion_percent}%</p>
      </div>
      {alerts.map((alert) => <p key={alert.id} className="text-sm text-amber-700">{alert.title}</p>)}
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">RUDRA leads ready to start</h3>
        <div className="mt-3 space-y-2">
          {leads.filter((lead) => !lead.started).map((lead) => (
            <div key={lead.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <span>{lead.applicant_name} · {lead.masked_phone}</span>
              <button type="button" onClick={() => void startRudraDirect(lead.id).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Start workflow</button>
            </div>
          ))}
          {!leads.some((lead) => !lead.started) ? <p className="text-sm text-[#5c4d72]">No unstarted RUDRA Direct leads. Create one on Lead Desk first.</p> : null}
        </div>
      </div>
      <div className="space-y-3">
        {files.map((file) => (
          <article key={file.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{file.applicant_name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">{file.masked_phone} · {file.stage} · Consent {file.consent ? "yes" : "no"}{file.exception ? " · exception" : ""}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {file.stage === "qualified" ? <button type="button" onClick={() => void advanceRudraDirect(file.id, { eligibility_done: true }).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Mark eligibility</button> : null}
              {file.stage === "eligibility" ? <button type="button" onClick={() => void advanceRudraDirect(file.id, { documents_done: true }).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Mark documents</button> : null}
              {file.stage === "documents" ? <button type="button" onClick={() => void advanceRudraDirect(file.id, { matching_done: true }).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Mark matching</button> : null}
              {file.stage === "human_review" ? <button type="button" onClick={() => void reviewRudraDirect(file.id, "approved").then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Approve review</button> : null}
              {file.next_stage ? <button type="button" onClick={() => void advanceRudraDirect(file.id).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Advance to {file.next_stage}</button> : null}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
