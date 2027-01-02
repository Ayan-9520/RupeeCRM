import { useState } from "react";
import { request, requestBlob } from "@/lib/python-api";

type Contest = { id: string; title: string };
type Block = { contest: Contest; rows: Array<Record<string, unknown>> };

function inr(value: number) {
  return `₹${Math.round(value || 0).toLocaleString("en-IN")}`;
}

async function download(path: string, filename: string) {
  const blob = await requestBlob(path);
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function matches(row: Record<string, unknown>, status: string, near: string, city: string) {
  if (status && String(row.status || "") !== status) return false;
  if (near && String(row.near_band || "") !== near) return false;
  if (city && !String(row.city || "").toLowerCase().includes(city.toLowerCase())) return false;
  return true;
}

export function ContestMatrixPanel({
  matrix,
  contestId,
  status,
  near,
  city,
  onContestId,
  onStatus,
  onNear,
  onCity,
}: {
  matrix: Block[];
  contestId: string;
  status: string;
  near: string;
  city: string;
  onContestId: (value: string) => void;
  onStatus: (value: string) => void;
  onNear: (value: string) => void;
  onCity: (value: string) => void;
}) {
  const visible = matrix
    .filter((block) => !contestId || block.contest.id === contestId)
    .map((block) => ({ ...block, rows: block.rows.filter((row) => matches(row, status, near, city)) }));
  const query = new URLSearchParams();
  if (contestId) query.set("contest_id", contestId);
  if (status) query.set("status", status);
  if (near) query.set("near", near);
  if (city) query.set("city", city);
  const suffix = query.toString() ? `?${query.toString()}` : "";

  return (
    <div className="space-y-4">
      <div className="grid gap-2 sm:grid-cols-4">
        <label className="text-xs font-semibold text-[#5c4d72]">
          Contest
          <select value={contestId} onChange={(event) => onContestId(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]">
            <option value="">All contests</option>
            {matrix.map((block) => (
              <option key={block.contest.id} value={block.contest.id}>
                {block.contest.title}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold text-[#5c4d72]">
          Status
          <select value={status} onChange={(event) => onStatus(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]">
            <option value="">All statuses</option>
            <option value="tracking">Tracking</option>
            <option value="pending_pdd">Pending PDD</option>
            <option value="qualified">Qualified</option>
            <option value="waitlist">Waitlist</option>
          </select>
        </label>
        <label className="text-xs font-semibold text-[#5c4d72]">
          Near qualification
          <select value={near} onChange={(event) => onNear(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]">
            <option value="">All partners</option>
            <option value="50">50% of next milestone</option>
            <option value="75">75% of next milestone</option>
            <option value="90">90% of next milestone</option>
          </select>
        </label>
        <label className="text-xs font-semibold text-[#5c4d72]">
          City
          <input value={city} onChange={(event) => onCity(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" placeholder="Filter by city" />
        </label>
      </div>
      <div className="flex flex-wrap gap-2">
        <button type="button" className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]" onClick={() => download(`/api/contest-centre/matrix.csv${suffix}`, "contest-matrix.csv")}>
          Export CSV
        </button>
        <button type="button" className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]" onClick={() => download(`/api/contest-centre/matrix.xls${suffix}`, "contest-matrix.xls")}>
          Export Excel
        </button>
        <button type="button" className="rounded-xl border border-[#d8ecdd] px-3 py-2 text-xs font-semibold text-[#390A5D]" onClick={() => download(`/api/contest-centre/matrix.pdf${suffix}`, "contest-matrix.pdf")}>
          Export PDF
        </button>
      </div>
      {visible.map((block) => (
        <div key={block.contest.id} className="overflow-auto rounded-2xl border border-[#d8ecdd] bg-white">
          <div className="border-b border-[#d8ecdd] px-4 py-3 font-semibold text-[#390A5D]">{block.contest.title}</div>
          <table className="min-w-full text-sm">
            <thead className="bg-[#f5fcf7] text-left text-xs uppercase text-[#5c4d72]">
              <tr>
                <th className="px-3 py-2">Rank</th>
                <th className="px-3 py-2">DSA</th>
                <th className="px-3 py-2">RM</th>
                <th className="px-3 py-2">Eligible</th>
                <th className="px-3 py-2">Reversed</th>
                <th className="px-3 py-2">Achievement</th>
                <th className="px-3 py-2">PDD</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Reward</th>
                <th className="px-3 py-2">Approval</th>
                <th className="px-3 py-2">Cases</th>
              </tr>
            </thead>
            <tbody>
              {block.rows.map((row) => (
                <MatrixRow key={`${block.contest.id}-${String(row.user_id)}`} contestId={block.contest.id} row={row} />
              ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

function MatrixRow({ contestId, row }: { contestId: string; row: Record<string, unknown> }) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<{ counted: Array<Record<string, unknown>>; excluded: Array<Record<string, unknown>> } | null>(null);

  return (
    <>
      <tr className="border-t border-[#d8ecdd]">
        <td className="px-3 py-2">{String(row.rank)}</td>
        <td className="px-3 py-2">
          {String(row.name)} · {String(row.dsa_id || "—")}
          <div className="text-xs text-[#5c4d72]">{String(row.city || "City not set")}</div>
        </td>
        <td className="px-3 py-2">{String(row.rm_name || "—")}</td>
        <td className="px-3 py-2">{inr(Number(row.eligible_business || row.disbursed_amount || 0))}</td>
        <td className="px-3 py-2">{inr(Number(row.reversed_business || 0))}</td>
        <td className="px-3 py-2">
          {String(row.qualification_percent || 0)}%{row.near_band ? ` · ${String(row.near_band)}%` : ""}
        </td>
        <td className="px-3 py-2">{String(row.pending_pdd_files || 0)}</td>
        <td className="px-3 py-2">{String(row.status)}</td>
        <td className="px-3 py-2">
          {String(row.current_reward || row.reward || "—")}
          <div className="text-xs text-[#5c4d72]">
            Next {String(row.next_reward || "—")} · left {inr(Number(row.remaining_target || 0))}
          </div>
        </td>
        <td className="px-3 py-2">{String(row.approval_status || "—")}</td>
        <td className="px-3 py-2">
          <button
            type="button"
            className="rounded-lg bg-[#EAF6EE] px-2 py-1 text-xs font-semibold text-[#10672B]"
            onClick={async () => {
              if (open) {
                setOpen(false);
                return;
              }
              const next = await request<{ counted: Array<Record<string, unknown>>; excluded: Array<Record<string, unknown>> }>(
                `/api/contest-centre/matrix/detail?contest_id=${contestId}&user_id=${String(row.user_id)}`,
              );
              setDetail(next);
              setOpen(true);
            }}
          >
            {open ? "Hide cases" : "View cases"}
          </button>
        </td>
      </tr>
      {open ? (
        <tr className="border-t border-[#d8ecdd] bg-[#f8fcf9]">
          <td colSpan={11} className="px-3 py-3 text-xs text-[#5c4d72]">
            {(detail?.counted || []).length === 0 && (detail?.excluded || []).length === 0 ? <p>No eligible case records yet.</p> : null}
            {(detail?.counted || []).map((item) => (
              <p key={`counted-${String(item.id)}`}>
                Counted {String(item.case_id || item.purchase_id)} · {inr(Number(item.amount || 0))} · {String(item.stage || "")} · {String(item.lender || "")}
              </p>
            ))}
            {(detail?.excluded || []).map((item) => (
              <p key={`excluded-${String(item.id)}-${String(item.reason)}`}>
                Excluded {String(item.reason)} · {String(item.case_id || item.purchase_id || item.id)} · {inr(Number(item.amount || 0))}
              </p>
            ))}
          </td>
        </tr>
      ) : null}
    </>
  );
}
