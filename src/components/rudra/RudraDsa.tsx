import { useEffect, useState } from "react";
import { getRudraDsa } from "@/lib/python-api";

export function RudraDsa() {
  const [note, setNote] = useState("DSA Growth reuses the existing partner CRM.");
  const [stats, setStats] = useState({ pending: 0, approved: 0, dsa_leads: 0, dsa_cases: 0, active_partners: 0, inactive_partners: 0, pending_payouts: 0 });
  const [enquiries, setEnquiries] = useState<{ id: string; full_name: string; status: string; checklist_done: number; checklist_total: number }[]>([]);
  const [performance, setPerformance] = useState<{ name: string; cases: number; disbursed: number; active: boolean }[]>([]);
  const [commission, setCommission] = useState("Figures are stored estimates. No payout is executed from this desk.");

  useEffect(() => {
    getRudraDsa()
      .then((data) => {
        setNote(data.note);
        setStats(data);
        setEnquiries(data.enquiries);
        setPerformance(data.performance);
        setCommission(data.commission.note);
      })
      .catch((err: Error) => setNote(err.message));
  }, []);

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Partner Growth AI</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{note}</p>
        <p className="mt-2 text-sm text-[#5c4d72]">Pending {stats.pending} · Approved {stats.approved} · DSA leads {stats.dsa_leads} · DSA cases {stats.dsa_cases} · Active {stats.active_partners} · Inactive {stats.inactive_partners} · Pending payouts {stats.pending_payouts}</p>
        <p className="mt-1 text-xs text-[#5c4d72]">{commission}</p>
        <a href="/dashboard/admin/partners" className="mt-3 inline-block text-sm font-semibold text-[#10662A]">Open Partner Applications</a>
      </div>
      <div className="space-y-3">
        {enquiries.map((row) => (
          <article key={row.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{row.full_name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">{row.status} · Checklist {row.checklist_done}/{row.checklist_total}</p>
          </article>
        ))}
      </div>
      <div className="space-y-3">
        {performance.map((row) => (
          <article key={row.name} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{row.name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">Cases {row.cases} · Disbursed {row.disbursed} · {row.active ? "Active" : "Inactive"}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
