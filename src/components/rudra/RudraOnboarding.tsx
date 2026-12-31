import { useEffect, useState } from "react";
import { getRudraOnboarding, requestRudraActivation, saveRudraPartnerOps } from "@/lib/python-api";

export function RudraOnboarding() {
  const [note, setNote] = useState("Onboarding tracks checklist, agreement, training and assessment.");
  const [queue, setQueue] = useState<{ id: string; full_name: string; status: string; checklist_done: number; ready_for_activation: boolean }[]>([]);

  const load = () => {
    getRudraOnboarding()
      .then((data) => {
        setQueue(data.queue);
        setNote(data.note);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const complete = async (id: string) => {
    await saveRudraPartnerOps(id, {
      checklist: {
        enquiry_logged: true,
        registration_received: true,
        kyc_reviewed: true,
        agreement_signed: true,
        product_training: true,
        assessment_passed: true,
        activation_ready: true,
      },
      agreement_status: "signed",
      training_status: "completed",
      assessment_score: 80,
    });
    load();
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Partner Onboarding</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{note}</p>
        <a href="/dashboard/admin/partners" className="mt-3 inline-block text-sm font-semibold text-[#10662A]">Approve login on Partner Applications</a>
      </div>
      <div className="space-y-3">
        {queue.map((row) => (
          <article key={row.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{row.full_name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">{row.status} · Checklist {row.checklist_done} · Ready {row.ready_for_activation ? "yes" : "no"}</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button type="button" onClick={() => void complete(row.id).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Record training complete</button>
              <button type="button" onClick={() => void requestRudraActivation(row.id).then(load).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Request activation review</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
