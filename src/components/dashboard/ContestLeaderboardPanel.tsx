import { Trophy } from "lucide-react";

type Board = {
  contest_id: string;
  title: string;
  status: string;
  tie_break?: string;
  rows: Array<Record<string, unknown>>;
};

function inr(value: number) {
  return `₹${Math.round(value || 0).toLocaleString("en-IN")}`;
}

function deltaLabel(value: number) {
  if (value > 0) return `↑ ${value}`;
  if (value < 0) return `↓ ${Math.abs(value)}`;
  return "—";
}

export function ContestLeaderboardPanel({
  boards,
  contestId,
  status,
  city,
  onContestId,
  onStatus,
  onCity,
}: {
  boards: Board[];
  contestId: string;
  status: string;
  city: string;
  onContestId: (value: string) => void;
  onStatus: (value: string) => void;
  onCity: (value: string) => void;
}) {
  const visible = boards
    .filter((board) => !contestId || board.contest_id === contestId)
    .map((board) => ({
      ...board,
      rows: board.rows.filter((row) => {
        if (status && String(row.status || "") !== status) return false;
        if (city && !String(row.city || "").toLowerCase().includes(city.toLowerCase())) return false;
        return true;
      }),
    }));
  return (
    <div className="space-y-4">
      <div className="grid gap-2 sm:grid-cols-3">
        <label className="text-xs font-semibold text-[#5c4d72]">
          Contest
          <select value={contestId} onChange={(event) => onContestId(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]">
            <option value="">All contests</option>
            {boards.map((board) => (
              <option key={board.contest_id} value={board.contest_id}>
                {board.title}
              </option>
            ))}
          </select>
        </label>
        <label className="text-xs font-semibold text-[#5c4d72]">
          Qualification status
          <select value={status} onChange={(event) => onStatus(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]">
            <option value="">All statuses</option>
            <option value="tracking">Tracking</option>
            <option value="pending_pdd">Pending PDD</option>
            <option value="qualified">Qualified</option>
            <option value="waitlist">Waitlist</option>
          </select>
        </label>
        <label className="text-xs font-semibold text-[#5c4d72]">
          City
          <input value={city} onChange={(event) => onCity(event.target.value)} className="mt-1 w-full rounded-xl border border-[#d8ecdd] px-3 py-2 text-sm text-[#122018]" placeholder="Filter by city" />
        </label>
      </div>
      {visible.map((block) => {
        const podium = block.rows.slice(0, 3);
        return (
          <div key={block.contest_id} className="overflow-hidden rounded-2xl border border-[#d8ecdd] bg-white">
            <div className="border-b border-[#d8ecdd] px-4 py-3">
              <div className="font-semibold text-[#390A5D]">
                {block.title} · {block.status}
              </div>
              <p className="text-xs text-[#5c4d72]">{block.tie_break || "Eligible disbursal, then qualified files, then partner name."}</p>
            </div>
            <div className="grid gap-3 p-4 sm:grid-cols-3">
              {podium.map((row, index) => (
                <div key={`${block.contest_id}-podium-${String(row.rank)}`} className={`rounded-2xl p-4 text-center ${index === 0 ? "bg-[#10672B] text-white" : "bg-[#EAF6EE] text-[#390A5D]"}`}>
                  <Trophy className={`mx-auto size-6 ${index === 0 ? "text-white" : "text-[#10672B]"}`} />
                  <p className="mt-2 text-xs font-semibold uppercase tracking-wide">Rank {String(row.rank)}</p>
                  <p className="mt-1 font-bold">{String(row.name)}</p>
                  <p className="text-sm">{inr(Number(row.disbursed_amount || 0))}</p>
                  <p className="text-xs">{String(row.destination || row.reward || "Tracking")}</p>
                </div>
              ))}
            </div>
            <table className="min-w-full text-sm">
              <thead className="bg-[#f5fcf7] text-left text-xs uppercase text-[#5c4d72]">
                <tr>
                  <th className="px-3 py-2">Rank</th>
                  <th className="px-3 py-2">Move</th>
                  <th className="px-3 py-2">DSA</th>
                  <th className="px-3 py-2">Eligible</th>
                  <th className="px-3 py-2">Achievement</th>
                  <th className="px-3 py-2">Milestone</th>
                  <th className="px-3 py-2">Badge</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Remaining</th>
                </tr>
              </thead>
              <tbody>
                {block.rows.map((row) => (
                  <tr key={`${block.contest_id}-${String(row.dsa_id)}-${String(row.rank)}`} className="border-t border-[#d8ecdd]">
                    <td className="px-3 py-2 font-semibold text-[#10672B]">{String(row.rank)}</td>
                    <td className="px-3 py-2">{deltaLabel(Number(row.rank_delta || 0))}</td>
                    <td className="px-3 py-2">
                      {String(row.name)} · {String(row.dsa_id || "—")}
                      {row.city ? <div className="text-xs text-[#5c4d72]">{String(row.city)}</div> : null}
                    </td>
                    <td className="px-3 py-2">{inr(Number(row.disbursed_amount || 0))}</td>
                    <td className="px-3 py-2">{String(row.qualification_percent || 0)}%</td>
                    <td className="px-3 py-2">{String(row.destination || row.reward || "—")}</td>
                    <td className="px-3 py-2">{Array.isArray(row.badges) && row.badges.length ? String(row.badges[row.badges.length - 1]) : "—"}</td>
                    <td className="px-3 py-2">{String(row.status)}</td>
                    <td className="px-3 py-2">{inr(Number(row.remaining_target || 0))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        );
      })}
    </div>
  );
}
