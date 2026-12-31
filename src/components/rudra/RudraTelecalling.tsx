import { useEffect, useState } from "react";
import { assignRudraCaller, getRudraTelecalling, mockRudraCall, saveRudraDisposition } from "@/lib/python-api";

export function RudraTelecalling() {
  const [data, setData] = useState<Awaited<ReturnType<typeof getRudraTelecalling>> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [callerId, setCallerId] = useState("");

  const load = () => {
    getRudraTelecalling()
      .then((next) => {
        setData(next);
        if (!callerId && next.callers[0]) setCallerId(next.callers[0].id);
      })
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  if (error) return <p className="text-sm text-amber-700">{error}</p>;
  if (!data) return <div className="h-40 animate-pulse rounded-2xl bg-white" />;

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Telecalling</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{data.note}</p>
        <p className="mt-2 text-sm text-[#5c4d72]">Queue {data.supervisor.queue} · Do not contact {data.supervisor.do_not_contact} · Pending callbacks {data.supervisor.pending_callbacks} · Interested {data.supervisor.interested}</p>
        <p className="mt-1 text-sm text-[#5c4d72]">{data.adapter.reason}</p>
      </div>
      {data.alerts.map((alert) => <p key={alert.id} className="text-sm text-amber-700">{alert.title}</p>)}
      {note ? <p className="text-sm text-[#10662A]">{note}</p> : null}
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Approved scripts</h3>
        {data.scripts.map((script) => <p key={script.id} className="mt-2 text-sm text-[#5c4d72]">{script.product}: {script.title}. {script.body}</p>)}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Daily queue</h3>
        {data.callers.length ? (
          <select value={callerId} onChange={(event) => setCallerId(event.target.value)} className="mt-2 rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            {data.callers.map((caller) => <option key={caller.id} value={caller.id}>{caller.name}</option>)}
          </select>
        ) : <p className="mt-2 text-sm text-[#5c4d72]">No company telecaller is stored. Assignment stays unavailable until a caller exists.</p>}
        <div className="mt-3 space-y-3">
          {data.queue.slice(0, 12).map((lead) => (
            <div key={lead.id} className="rounded-xl border border-[#d8ecdd] p-3 text-sm text-[#5c4d72]">
              <p className="font-semibold text-[#390A5D]">{lead.applicant_name} · {lead.masked_phone} · {lead.product} · {lead.score}</p>
              <p>Consent {lead.consent ? "yes" : "no"} · Last result {lead.last_disposition || "not called"}</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {callerId ? <button type="button" onClick={() => void assignRudraCaller(lead.id, callerId).then(() => { setNote("Telecaller assigned. No call was placed."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Assign</button> : null}
                <button type="button" onClick={() => void saveRudraDisposition(lead.id, { disposition: "interested", note: "Manual interested disposition" }).then(() => { setNote("Disposition saved. No call was placed."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1 text-xs font-semibold text-white">Mark interested</button>
                <button type="button" onClick={() => void saveRudraDisposition(lead.id, { disposition: "callback", note: "Callback requested", callback_at: new Date(Date.now() + 86400000).toISOString() }).then(() => { setNote("Callback scheduled. No call was placed."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Schedule callback</button>
                <button type="button" onClick={() => void mockRudraCall(lead.id).then(() => { setNote("Mock session stored. No call was placed."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Mock session</button>
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Do not contact</h3>
        {data.do_not_contact.length ? data.do_not_contact.map((lead) => <p key={lead.id} className="mt-2 text-sm text-[#5c4d72]">{lead.applicant_name} · {lead.masked_phone}</p>) : <p className="mt-2 text-sm text-[#5c4d72]">No opted-out RUDRA leads.</p>}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Supervisor productivity</h3>
        {data.productivity.length ? data.productivity.map((row) => <p key={row.id} className="mt-2 text-sm text-[#5c4d72]">{row.name}: assigned {row.assigned} · dispositions {row.dispositions} · interested {row.interested} · conversion {row.conversion_percent}%</p>) : <p className="mt-2 text-sm text-[#5c4d72]">Productivity appears after company telecallers are stored.</p>}
      </div>
    </section>
  );
}
