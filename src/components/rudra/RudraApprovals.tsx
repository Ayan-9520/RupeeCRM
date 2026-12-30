import { useEffect, useState } from "react";
import { decideRudraApproval, getRudraApprovals, type RudraApproval } from "@/lib/python-api";

export function RudraApprovals() {
  const [rows, setRows] = useState<RudraApproval[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = () => {
    getRudraApprovals()
      .then((data) => setRows(data.approvals))
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const decide = async (id: string, decision: "approved" | "rejected" | "cancelled") => {
    await decideRudraApproval(id, decision, decision === "approved" ? "Approved from RUDRA desk" : "Closed from RUDRA desk");
    load();
  };

  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
      <h2 className="font-display text-2xl font-bold text-[#390A5D]">Approval Centre</h2>
      <p className="mt-1 text-sm text-[#5c4d72]">Restricted actions stay blocked until an admin records a decision. Approval does not send, call or pay.</p>
      {error ? <p className="mt-3 text-sm text-amber-700">{error}</p> : null}
      <div className="mt-4 space-y-3">
        {rows.length === 0 ? <p className="text-sm text-[#5c4d72]">No approval records yet.</p> : null}
        {rows.map((row) => (
          <article key={row.id} className="rounded-xl border border-[#e3ece6] bg-[#f7faf8] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold text-[#390A5D]">{row.title}</p>
              <span className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">{row.status}</span>
            </div>
            <p className="mt-1 text-xs text-[#5c4d72]">{row.action_type}</p>
            {row.status === "pending" ? (
              <div className="mt-3 flex flex-wrap gap-2">
                <button type="button" onClick={() => void decide(row.id, "approved")} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Approve</button>
                <button type="button" onClick={() => void decide(row.id, "rejected")} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Reject</button>
                <button type="button" onClick={() => void decide(row.id, "cancelled")} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Cancel</button>
              </div>
            ) : null}
          </article>
        ))}
      </div>
    </section>
  );
}
