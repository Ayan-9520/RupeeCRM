import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { Briefcase, Car, Check, FolderOpen, Hourglass, IndianRupee, Loader2, Pencil, Plus, Search, Shield, Wallet } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/lib/auth-context";
import { isPlatformAdmin } from "@/lib/role-access";
import { BOARD_PRODUCT_GROUPS, BOARD_PRODUCTS } from "@/lib/board-products";
import {
  applyApprovedDump,
  applyLenderDump,
  approveLenderDump,
  listDumpHistory,
  rejectLenderDump,
  createCaseFile,
  downloadCasePaper,
  getCaseTimeline,
  getStageCounts,
  listCaseFiles,
  previewLenderDump,
  openSampleCase,
  request,
  saveCaseFile,
  uploadCasePaper,
  type CaseEvent,
  type LoanCaseFile,
  getBusinessTeam,
  type BusinessSummary,
  type TeamMember,
} from "@/lib/python-api";
import { BusinessScopeSwitch, useBusinessScope } from "@/components/dashboard/BusinessScopeSwitch";

export const Route = createFileRoute("/dashboard/cases")({
  head: () => ({ meta: [{ title: "Case Files — RupeeOne" }] }),
  component: CasesPage,
});

const STAGES = [
  ["draft", "Draft"],
  ["submitted", "Submitted"],
  ["logged_in", "Logged In"],
  ["sanctioned", "Sanctioned"],
  ["disbursed", "Disbursed"],
  ["disbursed_confirmed", "Disbursed Confirmed"],
  ["collected", "Collected"],
] as const;

const CHIPS: { id: string; label: string }[] = [
  { id: "draft", label: "Draft" },
  { id: "submitted", label: "Submitted" },
  { id: "logged_in", label: "Logged In" },
  { id: "sanctioned", label: "Sanctioned" },
  { id: "disbursed", label: "Disbursed" },
  { id: "disbursed_hold", label: "Disbursed Hold" },
  { id: "disbursed_confirmed", label: "Disbursed Confirmed" },
  { id: "partially_collected", label: "Partially Collected" },
  { id: "banker_pending", label: "Banker Pending" },
  { id: "not_counted", label: "Not Counted" },
  { id: "counted", label: "Counted" },
  { id: "counted_pod_pending", label: "Counted POD Pending" },
  { id: "movement", label: "Movement" },
  { id: "cancelled", label: "Cancelled" },
  { id: "collected", label: "Collected" },
];

function inr(value: number) {
  return Math.round(value || 0).toLocaleString("en-IN");
}

function liveMoney(row: Pick<LoanCaseFile, "loan_amount" | "sanctioned_amount" | "receivable_percent" | "payable_percent" | "loyalty_amount">) {
  const base = Number(row.sanctioned_amount || 0) || Number(row.loan_amount || 0);
  const receivable = Math.round(base * Number(row.receivable_percent || 0)) / 100;
  const payable = Math.round(receivable * Number(row.payable_percent || 0)) / 100;
  const margin = receivable - payable - Number(row.loyalty_amount || 0);
  return {
    base,
    receivable,
    payable,
    agent: 0,
    net: margin,
  };
}

function DumpReview({
  fileName,
  preview,
  busy,
  mapping,
  lender,
  onLender,
  onMap,
  onClear,
  onApply,
}: {
  fileName: string;
  preview: Awaited<ReturnType<typeof previewLenderDump>>;
  busy: boolean;
  mapping: Record<string, string>;
  lender: string;
  onLender: (value: string) => void;
  onMap: (key: string, value: string) => void;
  onClear: () => void;
  onApply: () => void;
}) {
  const count = (status: string) => preview.rows.filter((row) => row.status === status).length;
  const cards = [
    ["Ready", preview.ready, "These rows can update a case"],
    ["Unmatched", count("unmatched"), "No case for this application, LAN, or phone"],
    ["Duplicate", count("duplicate"), "This reference is already on the case"],
    ["Conflict", count("conflict"), "Counted file, or the amount does not match"],
  ] as const;
  return (
    <div className="mt-4 space-y-3 rounded-2xl border border-[#d8ecdd] bg-[#f7fdf8] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">Lender dump · review</p>
          <p className="font-semibold text-[#390A5D]">{fileName}</p>
        </div>
        <div className="flex flex-wrap gap-2 text-xs font-semibold text-[#5c4d72]">
          {["1 Upload", "2 Lender", "3 Columns", "4 Match", "5 Review", "6 Import"].map((step) => (
            <span key={step} className="rounded-full bg-[#E8F7EC] px-2 py-1 text-[#0D4F20]">{step}</span>
          ))}
        </div>
      </div>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">
        Lender for this file
        <input className="mt-1 h-9 w-full max-w-sm rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm text-[#390A5D]" value={lender} placeholder="Same name as the case bank" onChange={(event) => onLender(event.target.value)} />
      </label>
      <div className="grid gap-2 sm:grid-cols-3">
        {([
          ["application_no", "Application number"],
          ["lan", "LAN"],
          ["phone", "Phone"],
          ["amount", "Disbursed amount"],
          ["date", "Date"],
          ["reference", "Reference"],
        ] as const).map(([key, label]) => (
          <label key={key} className="text-[11px] font-semibold text-[#5c4d72]">
            {label}
            <select className="mt-1 h-9 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm text-[#390A5D]" value={mapping[key] || ""} onChange={(event) => onMap(key, event.target.value)}>
              <option value="">Use the usual column name</option>
              {(preview.headers || []).map((header) => <option key={header} value={header}>{header}</option>)}
            </select>
          </label>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
        {cards.map(([label, value, hint]) => (
          <div key={label} className="rounded-xl border border-[#d8ecdd] bg-white px-3 py-2">
            <p className="text-[10px] font-semibold uppercase text-[#5c4d72]">{label}</p>
            <p className="font-display text-xl font-bold text-[#10662A]">{value}</p>
            <p className="text-[10px] text-[#5c4d72]">{hint}</p>
          </div>
        ))}
      </div>
      <div className="max-h-64 overflow-auto rounded-xl border border-[#d8ecdd] bg-white">
        <table className="w-full text-left text-xs">
          <thead className="bg-[#E8F7EC] text-[#0D4F20]">
            <tr>
              {["Row", "Status", "Case", "Matched by", "Amount"].map((head) => <th key={head} className="px-3 py-2">{head}</th>)}
            </tr>
          </thead>
          <tbody>
            {preview.rows.slice(0, 40).map((row) => (
              <tr key={row.row} className="border-t border-[#eef6f0]">
                <td className="px-3 py-2">{row.row}</td>
                <td className="px-3 py-2 capitalize">{row.status}</td>
                <td className="px-3 py-2">{row.deal_no || "—"}</td>
                <td className="px-3 py-2">{row.matched_by || "—"}</td>
                <td className="px-3 py-2">₹{inr(row.amount)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex justify-end gap-2">
        <Button variant="outline" disabled={busy} onClick={onClear}>Back</Button>
        <Button className="bg-[#10662A] text-white hover:bg-[#0d5522]" disabled={busy || preview.ready === 0} onClick={onApply}>
          {busy ? "Working…" : `Submit ${preview.ready} ready for approval`}
        </Button>
      </div>
    </div>
  );
}

function todayIst() {
  return new Date().toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
}

const loanTypes = BOARD_PRODUCTS.map((item) => item.label);

const OPS_CHIPS: { id: string; label: string }[] = [
  { id: "submitted", label: "Submitted" },
  { id: "logged_in", label: "Logged in" },
  { id: "sanctioned", label: "Sanctioned" },
  { id: "disbursed", label: "Disbursed" },
  { id: "cancelled", label: "Cancelled" },
];

const MAIN_TABS = [
  ["all", "All"],
  ["draft", "Draft"],
  ["submitted", "Submitted"],
  ["logged_in", "Logged In"],
  ["sanctioned", "Sanctioned"],
  ["disbursed", "Disbursed"],
  ["disbursed_confirmed", "Disbursed Confirmed"],
  ["collected", "Collected"],
] as const;

function CombinedSplit({ business }: { business: BusinessSummary }) {
  const total = business.combined.disbursed_amount || 0;
  const teamShare = total ? Math.round((business.team.disbursed_amount / total) * 100) : 0;
  const rows = [
    ["Self Business", business.self],
    ["Team Business", business.team],
    ["Combined", business.combined],
  ] as const;
  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-gradient-to-r from-[#f3fbf6] to-white p-3 shadow-sm">
      <div className="grid gap-2 md:grid-cols-4">
        {rows.map(([label, m]) => (
          <div key={label} className="rounded-xl border border-[#e3f1e7] bg-white px-3 py-2">
            <p className="text-[11px] font-semibold text-[#5c4d72]">{label}</p>
            <p className="font-display text-lg font-bold text-[#390A5D]">₹{inr(m.disbursed_amount)}</p>
            <p className="text-[11px] text-[#5c4d72]">{m.cases} cases · {m.disbursed} disbursed · ₹{inr(m.revenue)} revenue</p>
          </div>
        ))}
        <div className="rounded-xl border border-[#e3f1e7] bg-white px-3 py-2">
          <p className="text-[11px] font-semibold text-[#5c4d72]">Team contribution</p>
          <p className="font-display text-lg font-bold text-[#087A35]">{teamShare}%</p>
          <div className="mt-1 flex h-2 overflow-hidden rounded-full bg-[#eef6f0]">
            <div className="bg-[#390A5D]" style={{ width: `${100 - teamShare}%` }} title="Self" />
            <div className="bg-[#087A35]" style={{ width: `${teamShare}%` }} title="Team" />
          </div>
          <p className="mt-1 text-[10px] text-[#5c4d72]">Purple self · green team, by disbursed amount</p>
        </div>
      </div>
    </section>
  );
}

function TeamTable({ members, onPick }: { members: TeamMember[]; onPick: (id: string) => void }) {
  if (!members.length) return <p className="rounded-2xl border border-[#d8ecdd] bg-white p-4 text-sm text-[#5c4d72]">No business from your team in this date range.</p>;
  return (
    <section className="overflow-x-auto rounded-2xl border border-[#d8ecdd] bg-white shadow-sm">
      <table className="w-full min-w-[860px] text-sm">
        <thead className="bg-[#f3fbf6] text-left text-[11px] uppercase tracking-wide text-[#5c4d72]">
          <tr>
            {["Member", "Role", "Reports to", "Cases", "Disbursed", "Disbursed amt", "Collected", "Revenue", "Conversion"].map((head) => (
              <th key={head} className="px-3 py-2 font-semibold">{head}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {members.map((m) => (
            <tr key={m.id} className="cursor-pointer border-t border-[#eef6f0] hover:bg-[#f8fcf9]" onClick={() => onPick(m.id)}>
              <td className="px-3 py-2 font-semibold text-[#087A35]">{m.name}</td>
              <td className="px-3 py-2 capitalize text-[#390A5D]">{m.role.replaceAll("_", " ")}</td>
              <td className="px-3 py-2 text-[#5c4d72]">{m.reports_to || "—"}{m.direct ? " · direct" : ""}</td>
              <td className="px-3 py-2">{m.cases}</td>
              <td className="px-3 py-2">{m.disbursed}</td>
              <td className="px-3 py-2">₹{inr(m.disbursed_amount)}</td>
              <td className="px-3 py-2">₹{inr(m.collected_amount)}</td>
              <td className="px-3 py-2">₹{inr(m.revenue)}</td>
              <td className="px-3 py-2">{m.conversion}%</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function loanIcon(name: string) {
  const low = name.toLowerCase();
  if (low.includes("car") || low.includes("auto")) return Car;
  if (low.includes("insur")) return Shield;
  if (low.includes("home") || low.includes("property") || low.includes("lap")) return Wallet;
  return Briefcase;
}

function progressRank(stage: string) {
  if (["disbursed", "disbursed_confirmed", "disbursed_hold", "collected", "partially_collected", "counted", "counted_pod_pending"].includes(stage)) return 4;
  return ["submitted", "logged_in", "sanctioned", "disbursed"].indexOf(stage) + 1;
}

function CaseProgress({ stage }: { stage: string }) {
  const steps = ["Submitted", "Logged In", "Sanctioned", "Disbursed"];
  const rank = Math.max(0, progressRank(stage));
  const pct = Math.round((rank / 4) * 100);
  return (
    <div className="min-w-[168px]">
      <div className="flex items-center">
        {steps.map((label, index) => (
          <div key={label} className="flex flex-1 items-center">
            <span className={`grid size-4 shrink-0 place-items-center rounded-full ${index < rank ? "bg-[#087A35] text-white" : "bg-[#e6eee8] text-[#9aab9f]"}`}>
              {index < rank ? <Check className="size-2.5" /> : <span className="size-1.5 rounded-full bg-current" />}
            </span>
            {index < steps.length - 1 ? <span className={`mx-0.5 h-0.5 flex-1 ${index + 1 < rank ? "bg-[#087A35]" : "bg-[#e6eee8]"}`} /> : null}
          </div>
        ))}
        <span className="ml-1 text-[10px] font-bold text-[#087A35]">{pct}%</span>
      </div>
      <div className="mt-1 grid grid-cols-4 text-[8px] leading-3 text-[#7b8b80]">
        {steps.map((label) => <span key={label}>{label}</span>)}
      </div>
    </div>
  );
}

function shownStatus(row: LoanCaseFile, bankDesk: boolean) {
  if (!bankDesk) return row.status_label;
  if (row.flag === "cancelled") return "Cancelled";
  return row.stage_label || row.status_label;
}

function CasesPage() {
  const { role, user } = useAuth();
  const admin = isPlatformAdmin(role);
  const partnerView = role === "dsa" || role === "affiliate";
  const bankDesk = role === "coordinator" && user?.department === "OPS" && !user?.finance_level;
  const [desk, setDesk] = useState<"files" | "payout">("files");
  const [payoutTab, setPayoutTab] = useState<"pay" | "invoice" | "report">(partnerView ? "report" : "pay");
  const [chip, setChip] = useState("all");
  const [dateFrom, setDateFrom] = useState(() => `${todayIst().slice(0, 8)}01`);
  const [dateTo, setDateTo] = useState(todayIst);
  const [items, setItems] = useState<LoanCaseFile[]>([]);
  const [revenue, setRevenue] = useState(0);
  const [confirmed, setConfirmed] = useState(0);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [stageBuckets, setStageBuckets] = useState<{ total: number; stages: Record<string, number>; money: Record<string, number> } | null>(null);
  const [loading, setLoading] = useState(false);
  const [active, setActive] = useState<LoanCaseFile | null>(null);
  const [saving, setSaving] = useState(false);
  const [dealQuery, setDealQuery] = useState("RD-MCF-SAMPLE-0844");
  const [payoutRows, setPayoutRows] = useState<LoanCaseFile[]>([]);
  const [payoutLoading, setPayoutLoading] = useState(false);
  const [dumpFile, setDumpFile] = useState<File | null>(null);
  const [dumpMap, setDumpMap] = useState<Record<string, string>>({});
  const [dumpLender, setDumpLender] = useState("");
  const [dumpPreview, setDumpPreview] = useState<Awaited<ReturnType<typeof previewLenderDump>> | null>(null);
  const [dumpBusy, setDumpBusy] = useState(false);
  const [dumpQueue, setDumpQueue] = useState<{ id: string; filename: string; status: string; created_by?: string }[]>([]);
  const [query, setQuery] = useState("");
  const [loanFilter, setLoanFilter] = useState("");
  const [scope, setScope] = useBusinessScope();
  const [member, setMember] = useState("");
  const [business, setBusiness] = useState<BusinessSummary | null>(null);
  const [team, setTeam] = useState<TeamMember[]>([]);
  const loadDumpQueue = () => {
    void listDumpHistory().then((data) => setDumpQueue(data.items.filter((item) => item.status === "pending_approval" || item.status === "approved"))).catch(() => setDumpQueue([]));
  };

  const refresh = async (nextChip = chip, from = dateFrom, to = dateTo, nextScope = scope, nextMember = member) => {
    if (!from || !to || !nextChip) {
      setItems([]);
      setRevenue(0);
      setConfirmed(0);
      setLoading(false);
      return;
    }
    setItems([]);
    setRevenue(0);
    setConfirmed(0);
    setLoading(true);
    try {
      const data = await listCaseFiles(nextChip, from, to, { scope: nextScope, member: nextMember || undefined });
      setBusiness(data.business ?? null);
      if (data.business && !data.business.has_team && nextScope === "team") setScope("combined");
      void getBusinessTeam(from, to).then((res) => setTeam(res.members)).catch(() => setTeam([]));
      setItems(data.items);
      setRevenue(data.revenue);
      setConfirmed(data.confirmed_count);
      setCounts(data.counts ?? {});
      setStageBuckets(await getStageCounts());
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not load case files");
    } finally {
      setLoading(false);
    }
  };

  const dealFromUrl = typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("deal") ?? "";

  useEffect(() => {
    if (dealFromUrl) {
      void refresh("all", "", "");
      return;
    }
    void refresh("all", dateFrom, dateTo);
    if (admin) loadDumpQueue();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!dealFromUrl) return;
    const hit = items.find((row) => row.deal_no.toLowerCase() === dealFromUrl.toLowerCase());
    if (hit) setActive(hit);
  }, [items, dealFromUrl]);

  useEffect(() => {
    if (desk !== "payout") return;
    let cancelled = false;
    setPayoutLoading(true);
    void listCaseFiles("all", "", "")
      .then((data) => {
        if (!cancelled) setPayoutRows(data.items);
      })
      .catch((error) => {
        if (!cancelled) toast.error(error instanceof Error ? error.message : "Could not load payout deals");
      })
      .finally(() => {
        if (!cancelled) setPayoutLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [desk]);

  const payoutHit = useMemo(() => {
    const query = dealQuery.trim().toLowerCase();
    if (!query) return null;
    return payoutRows.find((row) => row.deal_no.toLowerCase() === query) ?? payoutRows.find((row) => row.deal_no.toLowerCase().includes(query)) ?? null;
  }, [dealQuery, payoutRows]);

  const save = async (patch: Partial<LoanCaseFile>) => {
    if (!active) return;
    setSaving(true);
    try {
      const saved = await saveCaseFile(active.id, patch);
      setActive(saved);
      toast.success(`${saved.deal_no} saved`);
      await refresh();
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Save failed");
    } finally {
      setSaving(false);
    }
  };

  const runPayout = async (id: string, patch: Partial<LoanCaseFile>) => {
    try {
      const saved = await saveCaseFile(id, patch);
      toast.success(saved.payout_note || "Payout updated");
      const data = await listCaseFiles("all", "", "");
      setPayoutRows(data.items);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Payout update failed");
    }
  };

  const money = active ? liveMoney(active) : null;


  return (
    <div className="mx-auto max-w-[1400px] space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#087A35]">{bankDesk ? "Bank files" : "Closure desk"}</p>
          <h1 className="font-display text-2xl font-bold text-[#390A5D]">Loan Cases</h1>
          <p className="mt-1 text-sm text-[#5c4d72]">Track, manage and close your loan cases in one place.</p>
          {stageBuckets ? (
            <p className="mt-1 max-w-3xl text-xs text-[#5c4d72]">
              {stageBuckets.total} files you can open. Each file is in one stage: {Object.entries(stageBuckets.stages).filter(([, count]) => count > 0).map(([key, count]) => `${key.replaceAll("_", " ")} ${count}`).join(" · ")}.
              {" "}Commission pending {stageBuckets.money.commission_pending || 0}, received {stageBuckets.money.commission_received || 0}. Payout pending {stageBuckets.money.partner_payout_pending || 0}, paid {stageBuckets.money.partner_payout_paid || 0}.
            </p>
          ) : null}
          {bankDesk ? (
            <p className="mt-1 max-w-xl text-sm text-[#5c4d72]">Open a row for the full file. Sanction and disbursement are marked on Submissions. Accounts pays the partner later.</p>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {desk === "files" ? (
            <BusinessScopeSwitch
              value={scope}
              hasTeam={business?.has_team ?? false}
              onChange={(next) => { setScope(next); setMember(""); void refresh(chip, dateFrom, dateTo, next, ""); }}
            />
          ) : null}
          {bankDesk ? null : (
          <div className="inline-flex rounded-full border border-[#d8ecdd] bg-white p-1">
            <button className={`rounded-full px-4 py-1.5 text-sm font-semibold ${desk === "files" ? "bg-[#087A35] text-white" : "text-[#390A5D]"}`} onClick={() => { setDesk("files"); setActive(null); }}>Case List</button>
            <button className={`rounded-full px-4 py-1.5 text-sm font-semibold ${desk === "payout" ? "bg-[#087A35] text-white" : "text-[#390A5D]"}`} onClick={() => { setDesk("payout"); setActive(null); }}>Payout</button>
          </div>
          )}
          {admin ? <Button className="rounded-full bg-[#087A35] text-white hover:bg-[#06662c]" onClick={() => void createCaseFile({ loan_type: "LAP", client_name: "New applicant" }).then((row) => { setActive(row); void refresh("draft", dateFrom, dateTo); })}><Plus className="size-4" /> Add Case</Button> : null}
        </div>
      </div>

      {desk === "payout" ? (
        <section className="rounded-2xl border bg-white p-4">
          <h2 className="font-display text-lg font-bold text-[#390A5D]">{partnerView ? "Your payout" : "Channel payout"}</h2>
          <p className="mt-1 text-sm text-[#5c4d72]">{partnerView ? "See which of your cases are paid, and which are still pending. The company records the lender invoice and collection before payout." : "Find the deal, record the lender invoice, then pay the connector. Both invoice and collection must be 100% first."}</p>
          <div className="mt-3 flex gap-2 overflow-x-auto">
            {(partnerView ? ([["report", "Report"], ["pay", "Find deal"]] as const) : ([["pay", "Pay connector"], ["invoice", "Invoice"], ["report", "Report"]] as const)).map(([id, label]) => (
              <button key={id} type="button" className={`shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold ${payoutTab === id ? "bg-[#10662A] text-white" : "border border-[#d8ecdd] text-[#390A5D]"}`} onClick={() => setPayoutTab(id)}>{label}</button>
            ))}
          </div>
          {payoutTab === "report" ? (
            <div className="mt-4 overflow-x-auto">
              <table className="min-w-[720px] w-full text-left text-sm">
                <thead className="text-[11px] uppercase tracking-wide text-[#5c4d72]">
                  <tr>{(partnerView ? ["Deal", "Status", "Your payout", "Payout"] : ["Deal", "Connector", "Status", "Invoice", "Collection", "Connector payout"]).map((head) => <th key={head} className="px-2 py-2">{head}</th>)}</tr>
                </thead>
                <tbody>
                  {payoutRows.filter((row) => (!dateFrom || (row.submitted_on || "") >= dateFrom) && (!dateTo || (row.submitted_on || "") <= dateTo)).map((row) => (
                    <tr key={row.id} className="border-t">
                      <td className="px-2 py-2">
                        <button type="button" className="font-semibold text-[#10662A] hover:underline" onClick={() => { setDesk("files"); setActive(row); }}>{row.deal_no}</button>
                      </td>
                      {partnerView ? null : <td className="px-2 py-2">{row.partner_name || "—"}</td>}
                      <td className="px-2 py-2">{partnerView ? (row.status_label || row.stage_label || "—") : (row.payout_status === "paid" ? "Paid" : row.payout_status === "rejected" ? "Rejected" : "Pending")}</td>
                      {partnerView ? null : <td className="px-2 py-2">{row.invoice_percent}%</td>}
                      {partnerView ? null : <td className="px-2 py-2">{row.collection_percent}%</td>}
                      <td className="px-2 py-2">₹{inr(row.payable_amount)}</td>
                      {partnerView ? <td className="px-2 py-2">{row.payout_status === "paid" ? "Paid" : row.payout_status === "rejected" ? "Rejected" : "Pending"}</td> : null}
                    </tr>
                  ))}
                </tbody>
              </table>
              {payoutLoading ? <p className="mt-3 text-sm text-[#5c4d72]">Loading deals…</p> : null}
              {!payoutLoading && payoutRows.filter((row) => (!dateFrom || (row.submitted_on || "") >= dateFrom) && (!dateTo || (row.submitted_on || "") <= dateTo)).length === 0 ? (
                <p className="mt-3 text-sm text-[#5c4d72]">{partnerView ? "No payout case in this date range." : "No deal in this date range."}</p>
              ) : null}
            </div>
          ) : null}
          {payoutTab !== "report" ? (<>
          <p className="mt-4 text-sm text-[#5c4d72]">{payoutTab === "invoice" ? "Invoice is what we bill the lender. Collection is what the lender has paid." : "Type the deal number."}</p>
          <label className="mt-4 block max-w-md text-xs font-semibold text-[#5c4d72]">
            Deal number
            <Input className="mt-1" value={dealQuery} onChange={(event) => setDealQuery(event.target.value)} placeholder="RD-MCF-SAMPLE-0844" />
          </label>
          {payoutHit ? (
            <div className="mt-4 rounded-xl border p-4">
              <div className="font-semibold">{payoutHit.deal_no}</div>
              <div className="mt-1 text-sm">{payoutHit.partner_name || "Connector"} · {payoutHit.partner_code || "no code"} · {payoutHit.status_label}</div>
              <p className={`mt-3 text-sm font-semibold ${payoutHit.payout_status === "paid" ? "text-red-600" : "text-[#14301c]"}`}>
                {partnerView ? null : (
                  <>
                    Invoice: {payoutHit.invoice_percent}% · Amount {inr(payoutHit.invoice_amount || payoutHit.receivable_amount)}
                    <br />
                    Collection: {payoutHit.collection_percent}% · Amount {inr(payoutHit.collected_amount)}
                    <br />
                  </>
                )}
                {payoutHit.payout_note || "Payout is not completed yet."}
              </p>
              <div className={`mt-3 grid gap-2 text-sm ${partnerView ? "sm:grid-cols-2" : "sm:grid-cols-3"}`}>
                {partnerView ? null : <div>Receivable ₹{inr(payoutHit.receivable_amount)}</div>}
                <div>{partnerView ? "Your payout" : "Connector"} ₹{inr(payoutHit.payable_amount)}</div>
                {partnerView ? <div>{payoutHit.payout_status === "paid" ? "Paid" : "Pending"}</div> : <div>Net ₹{inr(payoutHit.net_revenue)}</div>}
              </div>
              {admin ? (
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="outline" onClick={() => void runPayout(payoutHit.id, { invoice_amount: payoutHit.receivable_amount })}>Invoice 100%</Button>
                  <Button variant="outline" onClick={() => void runPayout(payoutHit.id, { collected_amount: payoutHit.invoice_amount || payoutHit.receivable_amount })}>Collection 100%</Button>
                  <Button onClick={() => void runPayout(payoutHit.id, { payout_status: "paid", stage: "collected", counted: true })}>Pay connector</Button>
                </div>
              ) : null}
            </div>
          ) : (
            <p className="mt-4 text-sm text-[#5c4d72]">{payoutLoading ? "Loading deals…" : "No deal with that number."}</p>
          )}
          </>) : null}
        </section>
      ) : active && money && bankDesk ? (
        <BankFile active={active} saving={saving} onBack={() => setActive(null)} onChange={setActive} onSave={() => void save({
          ...( ["submitted", "logged_in", "sanctioned", "disbursed"].includes(active.stage) || active.flag === "cancelled" ? { stage: active.stage, flag: active.flag } : {}),
          sanctioned_amount: active.sanctioned_amount,
          bank_name: active.bank_name,
          application_no: active.application_no,
          lan: active.lan,
          bank_rm: active.bank_rm,
          expected_sanction_on: active.expected_sanction_on,
        })} onUploaded={setActive} />
      ) : active && money ? (
        <CaseForm
          active={active}
          money={money}
          admin={admin}
          saving={saving}
          onChange={setActive}
          onBack={() => setActive(null)}
          onSave={() => void save(active)}
          onUploaded={setActive}
        />
      ) : (
        <>
          {dateFrom && dateTo ? (
            <div className="grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-7">
              {([
                ["All Cases", String(counts.all ?? 0), "green", FolderOpen],
                ["Disbursed", String(counts.disbursed ?? 0), "green", Check],
                ["Disbursed Confirmed", String(counts.disbursed_confirmed ?? confirmed), "green", Check],
                ["Collected", String(counts.collected ?? 0), "gold", IndianRupee],
                ["Pending", String((counts.draft ?? 0) + (counts.submitted ?? 0) + (counts.logged_in ?? 0) + (counts.sanctioned ?? 0)), "purple", Hourglass],
                ["Not Counted", String(counts.not_counted ?? 0), "purple", Hourglass],
                [partnerView ? "Total Earning" : "Total Revenue", `₹${inr(partnerView ? items.reduce((sum, row) => sum + Number(row.payable_amount || 0), 0) : revenue)}`, "gold", IndianRupee],
              ] as [string, string, string, typeof FolderOpen][]).map(([label, value, tone, Icon]) => (
                <div key={String(label)} className={`rounded-2xl border px-3 py-2.5 shadow-sm ${tone === "gold" ? "border-[#f3e6c8] bg-[#fff8ea]" : tone === "purple" ? "border-[#eadff3] bg-[#f7f0fb]" : "border-[#d8ecdd] bg-[#f3fbf6]"}`}>
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[11px] font-semibold text-[#5c4d72]">{label}</p>
                    <Icon className={`size-4 ${tone === "purple" ? "text-[#7a4ea3]" : tone === "gold" ? "text-[#b8860b]" : "text-[#087A35]"}`} />
                  </div>
                  <p className="mt-1 font-display text-xl font-bold text-[#390A5D]">{value}</p>
                </div>
              ))}
            </div>
          ) : null}
          {business && business.has_team && scope === "combined" && !member ? <CombinedSplit business={business} /> : null}
          {business && business.has_team && scope === "team" && !member ? (
            <TeamTable members={team} onPick={(id) => { setMember(id); void refresh(chip, dateFrom, dateTo, scope, id); }} />
          ) : null}
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-3 shadow-sm">
            <div className="flex flex-col gap-3 xl:flex-row xl:items-end xl:justify-between">
              <div className="flex flex-wrap items-end gap-3">
                <label className="text-xs font-semibold text-[#5c4d72]">From
                  <Input type="date" className="mt-1 w-[150px] bg-white" value={dateFrom} onChange={(event) => { const value = event.target.value; setDateFrom(value); void refresh(chip, value, dateTo); }} />
                </label>
                <label className="text-xs font-semibold text-[#5c4d72]">To
                  <Input type="date" className="mt-1 w-[150px] bg-white" value={dateTo} onChange={(event) => { const value = event.target.value; setDateTo(value); void refresh(chip, dateFrom, value); }} />
                </label>
                <label className="text-xs font-semibold text-[#5c4d72]">Loan type
                  <select className="mt-1 h-9 w-[160px] rounded-md border border-input bg-white px-2 text-sm" value={loanFilter} onChange={(event) => setLoanFilter(event.target.value)}>
                    <option value="">All loan types</option>
                    {loanTypes.map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                </label>
                {team.length ? (
                  <label className="text-xs font-semibold text-[#5c4d72]">Team member
                    <select className="mt-1 h-9 w-[170px] rounded-md border border-input bg-white px-2 text-sm" value={member} onChange={(event) => { setMember(event.target.value); void refresh(chip, dateFrom, dateTo, scope, event.target.value); }}>
                      <option value="">Everyone in view</option>
                      {team.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
                    </select>
                  </label>
                ) : null}
                <label className="text-xs font-semibold text-[#5c4d72]">Status
                  <select className="mt-1 h-9 w-[160px] rounded-md border border-input bg-white px-2 text-sm" value={chip} onChange={(event) => { setChip(event.target.value); void refresh(event.target.value, dateFrom, dateTo); }}>
                    <option value="all">All status</option>
                    {(bankDesk ? OPS_CHIPS : CHIPS).map((item) => <option key={item.id} value={item.id}>{item.label}</option>)}
                  </select>
                </label>
                <Button variant="outline" onClick={() => { setDateFrom(""); setDateTo(""); setQuery(""); setLoanFilter(""); setChip("all"); setMember(""); setBusiness(null); setItems([]); setRevenue(0); setConfirmed(0); setCounts({}); }}>Clear</Button>
              </div>
              {admin ? (
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" onClick={() => void createCaseFile({ loan_type: "LAP", client_name: "New applicant" }).then((row) => { setActive(row); void refresh("draft", dateFrom, dateTo); })}>New draft</Button>
                  <Button className="bg-[#10662A] hover:bg-[#0d5522]" onClick={() => void openSampleCase().then(() => { toast.success("Sample file ready"); void refresh("all", dateFrom, dateTo); })}>Sample file</Button>
                  <label className="inline-flex h-9 cursor-pointer items-center rounded-md border border-[#d8ecdd] bg-white px-3 text-sm font-semibold text-[#390A5D]">
                    Lender CSV
                    <input type="file" accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" className="hidden" onChange={(event) => {
                      const file = event.target.files?.[0];
                      event.target.value = "";
                      if (!file) return;
                      setDumpBusy(true);
                      void previewLenderDump(file).then((preview) => {
                        setDumpFile(file);
                        setDumpPreview(preview);
                      }).catch((error) => toast.error(error instanceof Error ? error.message : "Could not read the dump")).finally(() => setDumpBusy(false));
                    }} />
                  </label>
                </div>
              ) : null}
              {admin && dumpQueue.length ? (
                <div className="mt-3 space-y-2">
                  {dumpQueue.map((item) => (
                    <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#d8ecdd] bg-white px-3 py-2 text-sm">
                      <span className="text-[#390A5D]">{item.filename} · {item.status.replaceAll("_", " ")}</span>
                      <span className="flex gap-2">
                        {item.status === "pending_approval" && item.created_by !== user?.id ? <button className="font-semibold text-[#10662A]" onClick={() => void approveLenderDump(item.id).then(() => { toast.success("Approved. Apply it when you are ready."); loadDumpQueue(); }).catch((error) => toast.error(error instanceof Error ? error.message : "Could not approve"))}>Approve</button> : null}
                        {item.status === "pending_approval" ? <button className="font-semibold text-[#8a3b3b]" onClick={() => void rejectLenderDump(item.id).then(() => { toast.success("Import rejected"); loadDumpQueue(); }).catch((error) => toast.error(error instanceof Error ? error.message : "Could not reject"))}>Reject</button> : null}
                        {item.status === "approved" ? <button className="font-semibold text-[#10662A]" onClick={() => void applyApprovedDump(item.id).then((result) => { toast.success(`${result.applied} rows applied. ${result.skipped} left unchanged.`); loadDumpQueue(); void refresh(chip, dateFrom, dateTo); }).catch((error) => toast.error(error instanceof Error ? error.message : "Could not apply"))}>Apply</button> : null}
                      </span>
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              {MAIN_TABS.map(([id, label]) => (
                <button key={id} className={`rounded-full px-3 py-1.5 text-xs font-semibold ${chip === id ? "bg-[#087A35] text-white" : "border border-[#d8ecdd] bg-white text-[#087A35]"}`} onClick={() => { setChip(id); void refresh(id, dateFrom, dateTo); }}>
                  {label}{id === "all" && dateFrom && dateTo ? ` (${counts.all ?? 0})` : ""}
                </button>
              ))}
              <select className="h-8 rounded-full border border-[#d8ecdd] bg-white px-3 text-xs font-semibold text-[#087A35]" value={MAIN_TABS.some(([id]) => id === chip) ? "" : chip} onChange={(event) => { if (!event.target.value) return; setChip(event.target.value); void refresh(event.target.value, dateFrom, dateTo); }}>
                <option value="">More</option>
                {(bankDesk ? OPS_CHIPS : CHIPS).filter((item) => !MAIN_TABS.some(([id]) => id === item.id)).map((item) => (
                  <option key={item.id} value={item.id}>{item.label}{dateFrom && dateTo ? ` (${counts[item.id] ?? 0})` : ""}</option>
                ))}
              </select>
              <span className="relative ml-auto block">
                <Search className="pointer-events-none absolute left-2 top-2.5 size-3.5 text-[#8aa090]" />
                <Input className="h-8 w-[220px] rounded-full bg-white pl-7 text-xs" value={query} placeholder="Search case ID, name, mobile" onChange={(event) => setQuery(event.target.value)} />
              </span>
            </div>
            {dumpPreview ? (
              <DumpReview
                fileName={dumpFile?.name || "Lender file"}
                preview={dumpPreview}
                busy={dumpBusy}
                mapping={dumpMap}
                lender={dumpLender}
                onLender={setDumpLender}
                onMap={(key, value) => {
                  const next = { ...dumpMap, [key]: value };
                  if (!value) delete next[key];
                  setDumpMap(next);
                  if (!dumpFile) return;
                  setDumpBusy(true);
                  void previewLenderDump(dumpFile, next).then(setDumpPreview).catch((error) => toast.error(error instanceof Error ? error.message : "Could not read the dump")).finally(() => setDumpBusy(false));
                }}
                onClear={() => { setDumpFile(null); setDumpPreview(null); setDumpMap({}); setDumpLender(""); }}
                onApply={() => {
                  if (!dumpFile) return;
                  setDumpBusy(true);
                  void applyLenderDump(dumpFile, dumpMap, dumpLender).then((result) => {
                    toast.success(result.status === "validation_failed" ? "The file has no rows to review." : "Submitted. Another admin must approve it before any case changes.");
                    setDumpFile(null);
                    setDumpPreview(null);
                    setDumpMap({});
                    setDumpLender("");
                    loadDumpQueue();
                    void refresh(chip, dateFrom, dateTo);
                  }).catch((error) => toast.error(error instanceof Error ? error.message : "Could not import the dump")).finally(() => setDumpBusy(false));
                }}
              />
            ) : null}
          </section>

          {!(dateFrom && dateTo && chip) || (items.length === 0 && !loading) ? (
            <div className="rounded-xl border border-[#d8ecdd] bg-white px-4 py-3 text-sm text-[#390A5D]">
              {!dateFrom || !dateTo
                ? "Enter submitted from and to. No case shows until those dates match."
                : !chip
                  ? "Pick a status. The case shows only when that status matches — Disbursed, Banker Pending, Collected, or any other."
                  : `No ${chip === "all" ? "" : `${CHIPS.find((item) => item.id === chip)?.label ?? ""} `}case found!`}
            </div>
          ) : null}

          {dateFrom && dateTo && chip && (loading || items.length > 0) ? (
          <div className="overflow-x-auto rounded-2xl border border-[#d8ecdd] bg-white shadow-[0_8px_24px_rgba(57,10,93,0.04)]">
            <table className="min-w-[1080px] w-full text-left text-sm">
              <thead className="bg-[#390A5D] text-white">
                <tr>
                  {["#", "Case ID", "Customer", "Loan type", "Loan amount", "Progress", "Status", "Last updated", "Actions"].map((head) => (
                    <th key={head} className="whitespace-nowrap px-3 py-2.5 text-[11px] font-semibold uppercase tracking-wide">{head}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {loading ? (
                  <tr><td colSpan={9} className="px-3 py-10 text-center"><Loader2 className="mx-auto size-5 animate-spin text-[#087A35]" /></td></tr>
                ) : items.filter((row) => {
                  const q = query.trim().toLowerCase();
                  const loanOk = !loanFilter || row.loan_type === loanFilter;
                  const textOk = !q || [row.deal_no, row.client_name, row.client_phone].some((value) => (value || "").toLowerCase().includes(q));
                  return loanOk && textOk;
                }).map((row, index) => {
                  const Icon = loanIcon(row.loan_type || "");
                  return (
                  <tr key={row.id} className="border-t border-[#eef6f0] hover:bg-[#f7fdf8]">
                    <td className="px-3 py-2 text-[#5c4d72]">{index + 1}</td>
                    <td className="whitespace-nowrap px-3 py-2">
                      <button
                        type="button"
                        title={`Open ${row.deal_no}`}
                        className="font-semibold text-[#087A35] underline-offset-2 hover:underline"
                        onClick={() => setActive(row)}
                      >
                        {row.deal_no}
                      </button>
                    </td>
                    <td className="px-3 py-2">
                      <div className="font-medium text-[#390A5D]">{row.client_name || "—"}</div>
                      <div className="text-[11px] text-[#5c4d72]">{row.client_phone || "—"}</div>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2"><span className="inline-flex items-center gap-1.5"><Icon className="size-3.5 text-[#087A35]" />{row.loan_type || "—"}</span></td>
                    <td className="whitespace-nowrap px-3 py-2 font-semibold tabular-nums">₹{inr(row.loan_amount)}</td>
                    <td className="px-3 py-2"><CaseProgress stage={row.flag === "cancelled" ? "cancelled" : row.stage} /></td>
                    <td className="px-3 py-2"><span className="inline-flex whitespace-nowrap rounded-full bg-[#E8F7EC] px-2.5 py-1 text-[11px] font-semibold text-[#087A35]">{shownStatus(row, bankDesk)}</span></td>
                    <td className="whitespace-nowrap px-3 py-2 text-xs text-[#5c4d72]">{row.submitted_on || "—"}</td>
                    <td className="px-3 py-2">
                      <div className="flex items-center gap-1">
                        <button type="button" title="Edit case" className="grid size-7 place-items-center rounded-full text-[#087A35] hover:bg-[#E8F7EC]" onClick={() => setActive(row)}><Pencil className="size-3.5" /></button>
                      </div>
                    </td>
                  </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          ) : null}
        </>
      )}
    </div>
  );
}

function BankFile({ active, saving, onBack, onChange, onSave, onUploaded }: { active: LoanCaseFile; saving: boolean; onBack: () => void; onChange: (row: LoanCaseFile) => void; onSave: () => void; onUploaded: (row: LoanCaseFile) => void }) {
  const edit = (patch: Partial<LoanCaseFile>) => onChange({ ...active, ...patch });
  const facts: [string, string][] = [
    ["Deal number", active.deal_no],
    ["Client", active.client_name || "—"],
    ["Phone", active.client_phone || "—"],
    ["Product", active.loan_type || "—"],
    ["Partner", [active.partner_name, active.partner_code].filter(Boolean).join(" · ") || "—"],
    ["Logged amount", `₹${inr(active.loan_amount)}`],
  ];
  return (
    <section className="space-y-4 rounded-2xl border border-[#d8ecdd] bg-white p-4 sm:p-5">
      <button className="text-sm font-semibold text-[#10662A]" onClick={onBack}>← Back to list</button>
      <div>
        <h2 className="text-xl font-bold text-[#390A5D]">{active.client_name || active.deal_no}</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{active.deal_no}</p>
      </div>
      <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {facts.map(([label, value]) => (
          <div key={label} className="rounded-xl border border-[#d8ecdd] bg-[#f7fdf8] px-3 py-2">
            <dt className="text-[11px] font-semibold uppercase tracking-wide text-[#5c4d72]">{label}</dt>
            <dd className="mt-1 text-sm font-semibold text-[#390A5D]">{value}</dd>
          </div>
        ))}
      </dl>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs font-semibold text-[#5c4d72]">Bank stage
          <select className="mt-1 h-10 w-full rounded-md border border-input bg-white px-2 text-sm" value={active.flag === "cancelled" ? "cancelled" : active.stage} onChange={(event) => {
            const value = event.target.value;
            if (value === "cancelled") edit({ flag: "cancelled" });
            else edit({ flag: "", stage: value });
          }}>
            {active.flag !== "cancelled" && !["submitted", "logged_in", "sanctioned", "disbursed"].includes(active.stage) ? <option value={active.stage}>{active.stage_label || active.stage}</option> : null}
            <option value="submitted">Submitted</option>
            <option value="logged_in">Logged in</option>
            <option value="sanctioned">Sanctioned</option>
            <option value="disbursed">Disbursed</option>
            <option value="cancelled">Rejected / cancelled</option>
          </select>
        </label>
        <Field label="Sanctioned amount" type="number" value={String(active.sanctioned_amount || "")} onChange={(value) => edit({ sanctioned_amount: Number(value) })} />
        <Field label="Bank" value={active.bank_name || ""} onChange={(bank_name) => edit({ bank_name })} />
        <Field label="Application number" value={active.application_no || ""} onChange={(application_no) => edit({ application_no })} />
        <Field label="LAN" value={active.lan || ""} onChange={(lan) => edit({ lan })} />
        <Field label="Bank officer" value={active.bank_rm || ""} onChange={(bank_rm) => edit({ bank_rm })} />
        <Field label="Sanction date" type="date" value={(active.expected_sanction_on || "").slice(0, 10)} onChange={(expected_sanction_on) => edit({ expected_sanction_on })} />
      </div>
      <div className="rounded-xl border border-[#d8ecdd] bg-[#f7fdf8] p-3">
        <p className="text-sm font-semibold text-[#390A5D]">Sanction letter</p>
        <p className="mt-1 text-sm text-[#5c4d72]">The bank sends this letter to the customer. The partner forwards that PDF to you. Upload the same file here.</p>
        <p className="mt-1 truncate text-sm text-[#5c4d72]">{active.sanction_letter_name || "Not attached"}</p>
        <div className="mt-2 flex flex-wrap gap-2">
          <label className="inline-flex h-9 cursor-pointer items-center rounded-md border border-[#d8ecdd] bg-white px-3 text-sm font-semibold text-[#390A5D]">
            {active.sanction_letter_name ? "Replace sanction letter" : "Upload sanction letter"}
            <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; event.target.value = ""; if (file) void sendPaper(active.id, "sanction_letter", file, onUploaded); }} />
          </label>
          {active.sanction_letter_name ? <button type="button" className="inline-flex h-9 items-center rounded-md border border-[#d8ecdd] bg-white px-3 text-sm font-semibold text-[#390A5D]" onClick={() => void openPaper(active.id, "sanction_letter", active.sanction_letter_name)}>Download</button> : null}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button disabled={saving || active.counted} onClick={onSave}>{saving ? "Saving…" : "Save bank update"}</Button>
      </div>
      <p className="text-sm text-[#5c4d72]">{active.counted ? "Accounts has booked this file. The sanction letter can still be uploaded. Bank fields stay as booked." : "This records what the bank decided. The customer does not get an email. Loan money still comes from the bank. Partner commission stays with Accounts."}</p>
    </section>
  );
}

function MoneyCard({ label, value, hint, tone, money = true }: { label: string; value: string; hint: string; tone: "green" | "mint" | "purple" | "amber"; money?: boolean }) {
  const toneClass = {
    green: "border-[#d8ecdd] bg-gradient-to-br from-[#E8F7EC] to-white",
    mint: "border-[#d7efe4] bg-gradient-to-br from-[#f3fff8] to-white",
    purple: "border-[#eadff3] bg-gradient-to-br from-[#f7f0fb] to-white",
    amber: "border-[#f3e6c8] bg-gradient-to-br from-[#fff8ea] to-white",
  }[tone];
  return (
    <div className={`rounded-2xl border px-4 py-3 ${toneClass}`}>
      <p className="text-[10px] font-semibold uppercase tracking-wide text-[#5c4d72]">{label}</p>
      <p className="mt-1 font-display text-xl font-bold text-[#390A5D]">{money ? `₹${value}` : value}</p>
      <p className="mt-0.5 text-[11px] text-[#5c4d72]">{hint}</p>
    </div>
  );
}

function CaseForm({
  active,
  money,
  admin,
  saving,
  onChange,
  onBack,
  onSave,
  onUploaded,
}: {
  active: LoanCaseFile;
  money: ReturnType<typeof liveMoney>;
  admin: boolean;
  saving: boolean;
  onChange: (row: LoanCaseFile) => void;
  onBack: () => void;
  onSave: () => void;
  onUploaded: (row: LoanCaseFile) => void;
}) {
  const reached = STAGES.findIndex(([key]) => key === active.stage);
  const [tab, setTab] = useState<"login" | "bank" | "money" | "history">("login");
  const latest = useRef(active);
  latest.current = active;
  const edit = (patch: Partial<LoanCaseFile>) => {
    const next = { ...latest.current, ...patch };
    latest.current = next;
    onChange(next);
  };
  const commit = (keys: (keyof LoanCaseFile)[]) => {
    const row = latest.current;
    const body: Partial<LoanCaseFile> = {};
    for (const key of keys) body[key] = row[key] as never;
    void saveCaseFile(row.id, body)
      .then(onUploaded)
      .catch((error) => toast.error(error instanceof Error ? error.message : "Could not save the file"));
  };
  return (
    <section className="space-y-4">
      <button className="text-sm font-semibold text-[#10662A]" onClick={onBack}>← Back to list</button>
      <div className="overflow-x-auto rounded-2xl border border-[#d8ecdd] bg-white px-3 py-4">
        <div className="flex min-w-[720px] items-center">
          {STAGES.map(([id, label], index) => (
            <div key={id} className="flex flex-1 items-center">
              <button
                disabled={!admin}
                onClick={() => onChange({ ...active, stage: id })}
                className="flex flex-col items-center gap-1"
              >
                <span className={`grid size-7 place-items-center rounded-full text-[11px] font-bold ${index <= reached ? "bg-[#10662A] text-white" : "bg-[#e7f5eb] text-[#5c4d72]"}`}>{index + 1}</span>
                <span className={`text-[10px] font-semibold ${index <= reached ? "text-[#10662A]" : "text-[#5c4d72]"}`}>{label}</span>
              </button>
              {index < STAGES.length - 1 ? <span className={`mx-1 mb-4 h-0.5 flex-1 ${index < reached ? "bg-[#10662A]" : "bg-[#d8ecdd]"}`} /> : null}
            </div>
          ))}
        </div>
      </div>
      <div className="flex flex-wrap items-end justify-between gap-3 rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div>
          <p className="font-mono text-sm font-bold text-[#10662A]">{active.deal_no}</p>
          <h2 className="font-display text-xl font-bold text-[#390A5D]">{active.client_name || "Untitled file"}</h2>
          <p className="mt-1 text-sm text-[#5c4d72]">{active.loan_type || "Loan"} · {active.bank_name || "Bank not set"} · submitted {active.submitted_on || "—"} by {active.submitted_by || "—"}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {caseMarks(active).map((mark) => (
            <span key={mark} className="rounded-full bg-[#E8F7EC] px-2.5 py-1 text-[11px] font-semibold text-[#0D4F20]">{mark}</span>
          ))}
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <MoneyCard label="File status" value={active.stage_label || "Draft"} hint={active.snapshot_status === "frozen" ? `Frozen v${active.snapshot_version || 1}` : active.snapshot_status === "legacy" ? "Counted before snapshots" : active.counted ? "Counted" : "Not frozen"} tone="green" money={false} />
        <MoneyCard label="Sanctioned" value={inr(active.sanctioned_amount)} hint={active.bank_name || "Bank not set"} tone="mint" />
        <MoneyCard label="Disbursed lines" value={inr((active.disbursements || []).reduce((sum, line) => sum + Number(line.amount || 0), 0))} hint={`${(active.disbursements || []).filter((line) => Number(line.amount) > 0).length} lines with an amount`} tone="purple" />
        <MoneyCard label="Lender rate" value={`${active.receivable_percent}%`} hint={`Partner ${active.payable_percent}% of that payout`} tone="amber" money={false} />
      </div>
      <div className={`grid gap-3 ${admin ? "sm:grid-cols-2 xl:grid-cols-4" : "sm:grid-cols-3"}`}>
        <MoneyCard label="Loan amount" value={inr(active.loan_amount)} hint={active.loan_type || "Product"} tone="green" />
        <MoneyCard label="Lender payout" value={inr(money.receivable)} hint={`${active.receivable_percent}% of the base`} tone="mint" />
        <MoneyCard label="Partner share" value={inr(money.payable)} hint={`${active.payable_percent}% of the lender payout`} tone="purple" />
        {admin ? <MoneyCard label="Company net" value={inr(money.net)} hint="After partner share and staff" tone="amber" /> : null}
      </div>
      <div className="grid gap-3 lg:grid-cols-2">
        <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">Customer</p>
          <h3 className="mt-1 font-display text-lg font-bold text-[#390A5D]">{active.client_name || "Name not saved"}</h3>
          <dl className="mt-3 space-y-1 text-sm text-[#5c4d72]">
            <div className="flex justify-between gap-3"><dt>Phone</dt><dd className="font-medium text-[#390A5D]">{active.client_phone || "—"}</dd></div>
            <div className="flex justify-between gap-3"><dt>Product</dt><dd className="font-medium text-[#390A5D]">{active.loan_type || "—"}</dd></div>
            <div className="flex justify-between gap-3"><dt>Partner</dt><dd className="text-right font-medium text-[#390A5D]">{active.partner_name || "—"}{active.partner_code ? ` · ${active.partner_code}` : ""}</dd></div>
          </dl>
        </div>
        <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <p className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">Lender</p>
          <h3 className="mt-1 font-display text-lg font-bold text-[#390A5D]">{active.bank_name || "Bank not set"}</h3>
          <dl className="mt-3 space-y-1 text-sm text-[#5c4d72]">
            <div className="flex justify-between gap-3"><dt>Application</dt><dd className="font-medium text-[#390A5D]">{active.application_no || "—"}</dd></div>
            <div className="flex justify-between gap-3"><dt>LAN</dt><dd className="font-medium text-[#390A5D]">{active.lan || "—"}</dd></div>
            <div className="flex justify-between gap-3"><dt>Officer</dt><dd className="text-right font-medium text-[#390A5D]">{active.bank_rm || "—"}{active.bank_rm_phone ? ` · ${active.bank_rm_phone}` : ""}</dd></div>
          </dl>
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {([
          ["login", "Login"],
          ["bank", "Bank and papers"],
          ["money", "Disbursement and payout"],
          ["history", "History"],
        ] as const).map(([id, label]) => (
          <button key={id} type="button" onClick={() => setTab(id)} className={`rounded-full px-3 py-1.5 text-sm font-semibold ${tab === id ? "bg-[#10662A] text-white" : "border border-[#d8ecdd] bg-white text-[#390A5D]"}`}>{label}</button>
        ))}
      </div>
      {tab === "login" ? <>
      <FileBlock step="1" title="Login" hint="What was logged: product, amount, source, and the sanction date.">
        <label className="block text-xs font-medium text-[#5c4d72]">
          Loan type
          <select className="mt-1 h-10 w-full rounded-md border border-input bg-white px-3 text-sm" value={active.loan_type} onChange={(event) => { edit({ loan_type: event.target.value }); commit(["loan_type"]); }}>
            {active.loan_type && !loanTypes.includes(active.loan_type) ? <option value={active.loan_type}>{active.loan_type}</option> : null}
            {BOARD_PRODUCT_GROUPS.map((group) => (
              <optgroup key={group} label={group}>
                {BOARD_PRODUCTS.filter((item) => item.group === group).map((item) => <option key={item.id} value={item.label}>{item.label}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <Field label="Loan amount" type="number" value={String(active.loan_amount)} onChange={(value) => edit({ loan_amount: Number(value) })} onBlur={() => commit(["loan_amount"])} />
        <Field label="Project" value={active.project_name} onChange={(project_name) => edit({ project_name })} onBlur={() => commit(["project_name"])} />
        <Field label="Lead source" value={active.lead_source} onChange={(lead_source) => edit({ lead_source })} onBlur={() => commit(["lead_source"])} />
        <Field label="Sanction date" type="date" value={(active.expected_sanction_on || "").slice(0, 10)} onChange={(expected_sanction_on) => { edit({ expected_sanction_on }); commit(["expected_sanction_on"]); }} />
      </FileBlock>

      <CustomerFields active={active} onChange={onChange} onUploaded={onUploaded} onIdentity={(client_name, client_phone) => { edit({ client_name, client_phone }); commit(["client_name", "client_phone"]); }} />

      <FileBlock step="3" title="Connector" hint="The partner who owns this file and will be paid.">
        <Field label="Connector code" value={active.partner_code} onChange={(partner_code) => edit({ partner_code })} onBlur={admin ? () => commit(["partner_code"]) : undefined} />
        <Field label="Connector name" value={active.partner_name} onChange={(partner_name) => edit({ partner_name })} onBlur={admin ? () => commit(["partner_name"]) : undefined} />
      </FileBlock>
      </> : null}

      {tab === "bank" ? <FileBlock step="4" title="Bank" hint="Lender, the confirmation and sanction letter, then every officer on this file.">
        <Field label="Bank" value={active.bank_name} onChange={(bank_name) => edit({ bank_name })} onBlur={() => commit(["bank_name"])} />
        {admin ? <CaseLenderPick active={active} onUploaded={onUploaded} /> : null}
        <Field label="Application number" value={active.application_no || ""} onChange={(application_no) => edit({ application_no })} onBlur={() => commit(["application_no"])} />
        <Field label="LAN" value={active.lan || ""} onChange={(lan) => edit({ lan })} onBlur={() => commit(["lan"])} />
        <PaperSlot label="Bank confirmation" name={active.bank_confirmation_name} canAttach={admin} hint={admin ? "" : "The bank desk uploads this after the partner forwards the bank paper."} onPick={(file) => void sendPaper(active.id, "bank_confirmation", file, onUploaded)} onOpen={() => void openPaper(active.id, "bank_confirmation", active.bank_confirmation_name)} />
        <PaperSlot label="Sanction letter" name={active.sanction_letter_name} canAttach={admin} hint={admin ? "" : "The bank sends this letter to the customer. Forward the PDF to the bank desk. They upload it here."} onPick={(file) => void sendPaper(active.id, "sanction_letter", file, onUploaded)} onOpen={() => void openPaper(active.id, "sanction_letter", active.sanction_letter_name)} />
        <BankerList
          rows={bankerRows(active)}
          onChange={(bankers) => onChange({ ...active, bankers })}
          onCommit={(bankers) => void saveCaseFile(active.id, { bankers }).then(onUploaded).catch((error) => toast.error(error instanceof Error ? error.message : "Could not save the officer"))}
        />
      </FileBlock> : null}

      {tab === "money" ? <>
      <FileBlock step="5" title="Disbursement" hint="The bank has released the loan. Lender payout is worked out after this.">
        {admin ? (
          <>
            <Field label="Sanctioned amount" type="number" value={String(active.sanctioned_amount)} onChange={(value) => onChange({ ...active, sanctioned_amount: Number(value) })} />
            <Field label="ROI %" type="number" value={String(active.roi || 0)} onChange={(value) => edit({ roi: Number(value) })} onBlur={() => commit(["roi"])} />
            <Field label="Tenure months" type="number" value={String(active.tenure_months || 0)} onChange={(value) => edit({ tenure_months: Number(value) })} onBlur={() => commit(["tenure_months"])} />
            <DisbursementLines
              rows={active.disbursements?.length ? active.disbursements : [{ date: "", amount: 0, reference: "" }]}
              onCommit={(disbursements) => { edit({ disbursements }); commit(["disbursements"]); }}
            />
            <Field label="Bonus name" value={active.bonus_name || ""} onChange={(bonus_name) => edit({ bonus_name })} onBlur={() => commit(["bonus_name"])} />
            <Field label="Bonus amount" type="number" value={String(active.bonus_amount || 0)} onChange={(value) => edit({ bonus_amount: Number(value) })} onBlur={() => commit(["bonus_amount"])} />
            <Field label="Partner bonus %" type="number" value={String(active.bonus_partner_percent || 0)} onChange={(value) => edit({ bonus_partner_percent: Number(value) })} onBlur={() => commit(["bonus_partner_percent"])} />
            <Field label="Receivable %" type="number" value={String(active.receivable_percent)} onChange={(value) => onChange({ ...active, receivable_percent: Number(value) })} />
            <Field label="Connector payable %" type="number" value={String(active.payable_percent)} onChange={(value) => onChange({ ...active, payable_percent: Number(value) })} />
            <Field label="Customer credit name" value={active.loyalty_name} onChange={(loyalty_name) => onChange({ ...active, loyalty_name })} />
            <Field label="Customer credit" type="number" value={String(active.loyalty_amount)} onChange={(value) => onChange({ ...active, loyalty_amount: Number(value) })} />
            <Field label="Invoice amount (to lender)" type="number" value={String(active.invoice_amount)} onChange={(value) => onChange({ ...active, invoice_amount: Number(value) })} />
            <Field label="Collected amount" type="number" value={String(active.collected_amount)} onChange={(value) => onChange({ ...active, collected_amount: Number(value) })} />
            <Field label="POD remarks" value={active.pod_remarks} onChange={(pod_remarks) => onChange({ ...active, pod_remarks })} />
          </>
        ) : (
          <p className="text-sm text-[#5c4d72] md:col-span-2 xl:col-span-3">Your share of the lender payout is ₹{inr(money.payable)}. The company sets the lender percent and confirms collection.</p>
        )}
      <div className="overflow-x-auto rounded-xl border border-[#d8ecdd] md:col-span-2 xl:col-span-3">
        <table className="min-w-[880px] w-full text-left text-xs">
          <thead className="bg-[#10662A] text-white">
            <tr>
              {["Disbursement", "Sanctioned", "Receivable %", "Receivable", "Connector payable", "Agent share", "Net revenue", "Status"].map((head) => (
                <th key={head} className="px-3 py-2">{head}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr className="bg-[#f3fff7] font-semibold">
              <td className="px-3 py-3">{inr(active.loan_amount)}</td>
              <td className="px-3 py-3">{inr(active.sanctioned_amount || money.base)}</td>
              <td className="px-3 py-3">{active.receivable_percent}</td>
              <td className="px-3 py-3">{inr(money.receivable)}</td>
              <td className="px-3 py-3">{inr(money.payable)}</td>
              <td className="px-3 py-3">{inr(money.agent)}</td>
              <td className="px-3 py-3">{inr(money.net)}</td>
              <td className="px-3 py-3">{caseMarks(active).join(" · ")}</td>
            </tr>
          </tbody>
        </table>
      </div>

        <div className={`grid grid-cols-2 gap-2 text-sm md:col-span-2 xl:col-span-3 ${admin ? "sm:grid-cols-3" : ""}`}>
        <div className="rounded-xl bg-[#14301c] px-3 py-3 text-white">
          <div className="text-xs opacity-80">Lender payout</div>
          <div className="text-lg font-bold">₹{inr(money.receivable)}</div>
        </div>
        <div className="rounded-xl bg-[#10662A] px-3 py-3 text-white">
          <div className="text-xs opacity-80">Partner share · {active.partner_name || "—"}</div>
          <div className="text-lg font-bold">₹{inr(money.payable)}</div>
        </div>
        {admin ? (
          <div className="rounded-xl border px-3 py-3">
            <div className="text-xs text-[#5c4d72]">Company revenue</div>
            <div className="text-lg font-bold text-[#10662A]">₹{inr(money.net)}</div>
          </div>
        ) : null}
      </div>
      {admin ? (
        <p className="text-xs text-[#5c4d72] md:col-span-2 xl:col-span-3">
          ₹{inr(money.base)} × {active.receivable_percent}% = ₹{inr(money.receivable)} lender payout, after any subvention.
          Partner agreement {active.payable_percent}% = ₹{inr(money.payable)}.
          The rest, ₹{inr(money.net)}, is company revenue under the employee mapped to this partner.
        </p>
      ) : null}
      </FileBlock>

      <FileBlock step="6" title="Payout" hint="This is the partner invoice from Money, Invoices. It is raised there, after disbursement, and only shown here.">
        <div className="rounded-xl border border-[#d8ecdd] bg-[#f7fdf8] p-3 md:col-span-2 xl:col-span-3">
          {active.partner_invoice?.number ? (
            <>
              <p className="font-semibold text-[#390A5D]">{active.partner_invoice.number}</p>
              <p className="mt-1 text-sm text-[#5c4d72]">
                {active.partner_invoice.status_label}
                {active.partner_invoice.share != null ? ` · Share on this file ₹${inr(Number(active.partner_invoice.share))}` : ""}
                {active.partner_invoice.utr ? ` · UTR ${active.partner_invoice.utr}` : ""}
              </p>
            </>
          ) : (
            <p className="text-sm text-[#5c4d72]">No partner invoice yet. After disbursement, raise it from Money, Invoices. The same invoice will show on this file.</p>
          )}
        </div>
      </FileBlock>
      {admin ? <FileBlock step="7" title="Share" hint="Who inside the company shares this file. This is not the partner payout.">
        <StakeList
          rows={stakeRows(active)}
          onChange={(stakeholders) => onChange({ ...active, stakeholders })}
          onCommit={(stakeholders) => void saveCaseFile(active.id, { stakeholders }).then(onUploaded).catch((error) => toast.error(error instanceof Error ? error.message : "Could not save the share"))}
        />
      </FileBlock> : null}
      </> : null}
      {tab === "history" ? <CaseTimeline caseId={active.id} /> : null}
      {admin ? (
        <div className="flex flex-wrap gap-2">
          <Button disabled={saving} onClick={onSave}>{saving ? "Saving…" : "Save file"}</Button>
          <Button variant={active.flag === "hold" ? "default" : "outline"} onClick={() => onChange({ ...active, flag: active.flag === "hold" ? "" : "hold", stage: "disbursed" })}>Disbursed hold</Button>
          <Button variant={active.flag === "banker_pending" ? "default" : "outline"} onClick={() => onChange({ ...active, flag: active.flag === "banker_pending" ? "" : "banker_pending" })}>Banker pending</Button>
          <Button variant={active.flag === "movement" ? "default" : "outline"} onClick={() => onChange({ ...active, flag: active.flag === "movement" ? "" : "movement" })}>Movement</Button>
          <Button variant={active.counted ? "default" : "outline"} onClick={() => onChange({ ...active, counted: !active.counted, pod_pending: active.counted ? false : active.pod_pending })}>{active.counted ? "Counted ✓" : "Mark counted"}</Button>
          <Button variant={active.pod_pending ? "default" : "outline"} onClick={() => onChange({ ...active, pod_pending: !active.pod_pending, counted: true })}>POD pending</Button>
          <Button variant={active.flag === "cancelled" ? "default" : "outline"} onClick={() => onChange({ ...active, flag: active.flag === "cancelled" ? "" : "cancelled" })}>{active.flag === "cancelled" ? "Undo cancel" : "Cancel"}</Button>
        </div>
      ) : (
        <p className="text-xs text-[#5c4d72]">Loan, customer, and bank save when you leave the field. Stage and payout stay with admin.</p>
      )}
    </section>
  );
}

function CaseLenderPick({ active, onUploaded }: { active: LoanCaseFile; onUploaded: (row: LoanCaseFile) => void }) {
  const [book, setBook] = useState<LenderBookRow[]>([]);
  const [schemes, setSchemes] = useState<{ id: string; name: string; current: boolean }[]>([]);
  useEffect(() => {
    void request<{ lenders: LenderBookRow[] }>("/api/los/lenders").then((data) => setBook(data.lenders)).catch(() => setBook([]));
    void request<{ schemes: { id: string; name: string; current: boolean }[] }>("/api/los/schemes").then((data) => setSchemes(data.schemes)).catch(() => setSchemes([]));
  }, [active.id]);
  const lender = book.find((row) => row.id === active.lender_id);
  const products = (lender?.products || []).filter((row) => row.active);
  const branches = (lender?.branches || []).filter((row) => row.active !== false);
  const contacts = (lender?.contacts || []).filter((row) => row.active && (!active.branch_id || !row.branch_id || row.branch_id === active.branch_id));
  const save = (patch: Partial<LoanCaseFile>) => {
    void saveCaseFile(active.id, patch).then(onUploaded).catch((error) => toast.error(error instanceof Error ? error.message : "Could not link the lender"));
  };
  return (
    <>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">Lender master
        <select className="mt-1 h-10 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm" value={active.lender_id || ""} onChange={(event) => save({ lender_id: event.target.value, product_id: "", branch_id: "", contact_id: "" })}>
          <option value="">Not linked</option>
          {book.filter((row) => row.active).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
      </label>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">Product
        <select className="mt-1 h-10 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm" value={active.product_id || ""} disabled={!lender} onChange={(event) => save({ product_id: event.target.value })}>
          <option value="">No product</option>
          {products.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
      </label>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">Branch
        <select className="mt-1 h-10 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm" value={active.branch_id || ""} disabled={!lender} onChange={(event) => save({ branch_id: event.target.value, contact_id: "" })}>
          <option value="">No branch</option>
          {branches.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
      </label>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">Banker
        <select className="mt-1 h-10 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm" value={active.contact_id || ""} disabled={!lender} onChange={(event) => save({ contact_id: event.target.value })}>
          <option value="">No banker</option>
          {contacts.map((row) => <option key={row.id} value={row.id}>{row.name}{row.designation ? ` · ${row.designation}` : ""}</option>)}
        </select>
      </label>
      <label className="block text-[11px] font-semibold text-[#5c4d72]">Scheme
        <select className="mt-1 h-10 w-full rounded-lg border border-[#d8ecdd] bg-white px-2 text-sm" value={active.scheme_id || ""} onChange={(event) => save({ scheme_id: event.target.value })}>
          <option value="">Not linked</option>
          {schemes.filter((row) => row.current).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
        </select>
      </label>
    </>
  );
}

type LenderBookRow = {
  id: string;
  name: string;
  active: boolean;
  products?: { id: string; name: string; active: boolean }[];
  branches?: { id: string; name: string; active?: boolean }[];
  contacts?: { id: string; name: string; designation: string; branch_id?: string; active: boolean }[];
};

function CaseTimeline({ caseId }: { caseId: string }) {
  const [items, setItems] = useState<CaseEvent[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    void getCaseTimeline(caseId)
      .then((data) => { if (!cancelled) setItems(data.items); })
      .catch((reason) => { if (!cancelled) setError(reason instanceof Error ? reason.message : "Could not load history"); });
    return () => { cancelled = true; };
  }, [caseId]);
  return (
    <FileBlock step="8" title="History" hint="Only events already stored on this file. A row without a time has no timestamp in the record.">
      <div className="overflow-x-auto md:col-span-2 xl:col-span-3">
        <table className="w-full text-left text-sm">
          <thead className="text-[11px] uppercase tracking-wide text-[#5c4d72]">
            <tr>
              <th className="px-2 py-2">Time</th>
              <th className="px-2 py-2">Event</th>
              <th className="px-2 py-2">Who</th>
              <th className="px-2 py-2">Detail</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item, index) => (
              <tr key={`${item.action}-${item.at}-${index}`} className="border-t border-[#eef6f0]">
                <td className="whitespace-nowrap px-2 py-2 text-xs text-[#5c4d72]">{item.at ? item.at.replace("T", " ").slice(0, 16) : "Time not stored"}</td>
                <td className="px-2 py-2 font-semibold text-[#390A5D]">{item.action}</td>
                <td className="px-2 py-2 text-[#5c4d72]">{item.actor || "—"}</td>
                <td className="px-2 py-2">
                  {item.detail || "—"}
                  {item.ref ? <span className="mt-0.5 block text-xs text-[#10662A]">{item.ref}</span> : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {items.length === 0 && !error ? <p className="px-2 py-3 text-sm text-[#5c4d72]">No stored events yet.</p> : null}
        {error ? <p className="px-2 py-3 text-sm text-[#8a3b3b]">{error}</p> : null}
      </div>
    </FileBlock>
  );
}

function caseMarks(row: LoanCaseFile) {
  const marks = [row.stage_label || "Draft"];
  if (row.flag === "cancelled") marks.push("Cancelled");
  if (row.flag === "hold" || (row.stage === "disbursed" && row.flag === "hold")) marks.push("Disbursed Hold");
  if (row.flag === "banker_pending") marks.push("Banker Pending");
  if (row.flag === "movement") marks.push("Movement");
  marks.push(row.counted ? "Counted" : "Not Counted");
  if (row.pod_pending) marks.push("POD Pending");
  marks.push(row.payout_status === "paid" ? "Payout done" : "Payout pending");
  return [...new Set(marks)];
}

async function sendPaper(id: string, kind: "sanction_letter" | "bank_confirmation", file: File, onUploaded: (row: LoanCaseFile) => void) {
  try {
    onUploaded(await uploadCasePaper(id, kind, file));
    toast.success(kind === "sanction_letter" ? "Sanction letter saved" : "Bank confirmation saved");
  } catch (error) {
    toast.error(error instanceof Error ? error.message : "Could not save the file");
  }
}

async function openPaper(id: string, kind: "sanction_letter" | "bank_confirmation", name?: string) {
  try {
    const blob = await downloadCasePaper(id, kind);
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = name || kind;
    link.click();
    URL.revokeObjectURL(url);
  } catch (error) {
    toast.error(error instanceof Error ? error.message : "Could not open the file");
  }
}

const EMPTY_CUSTOMER: Record<string, string> = {
  email: "", company_name: "", country: "India", state: "", city: "", address: "",
  corr_country: "", corr_state: "", corr_city: "", corr_address: "",
  pan: "", dob: "", alternate_email: "", alternate_mobile: "",
};

function customerOf(row: LoanCaseFile) {
  return { ...EMPTY_CUSTOMER, ...(row.customer || {}) };
}

function CustomerFields({ active, onChange, onUploaded, onIdentity }: { active: LoanCaseFile; onChange: (row: LoanCaseFile) => void; onUploaded: (row: LoanCaseFile) => void; onIdentity: (name: string, phone: string) => void }) {
  const latest = useRef(customerOf(active));
  latest.current = customerOf(active);
  const identity = useRef({ name: active.client_name, phone: active.client_phone });
  identity.current = { name: active.client_name, phone: active.client_phone };
  const patch = (key: string, value: string) => {
    const next = { ...latest.current, [key]: value };
    latest.current = next;
    onChange({ ...active, customer: next });
  };
  const commit = () => {
    void saveCaseFile(active.id, { customer: latest.current })
      .then(onUploaded)
      .catch((error) => toast.error(error instanceof Error ? error.message : "Could not save the customer"));
  };
  const fields: [string, string][] = [
    ["email", "Email"],
    ["company_name", "Company"],
    ["country", "Country"],
    ["state", "State"],
    ["city", "City"],
    ["address", "Address"],
    ["pan", "PAN"],
    ["dob", "Date of birth"],
    ["alternate_email", "Alternate email"],
    ["alternate_mobile", "Alternate phone"],
  ];
  return (
    <FileBlock step="2" title="Customer" hint="Who the loan is for. Name and phone first, then address and identity.">
      <Field label="Customer name" value={active.client_name} onChange={(client_name) => { identity.current = { ...identity.current, name: client_name }; onChange({ ...active, client_name }); }} onBlur={() => onIdentity(identity.current.name, identity.current.phone)} />
      <Field label="Customer phone" value={active.client_phone} onChange={(client_phone) => { identity.current = { ...identity.current, phone: client_phone }; onChange({ ...active, client_phone }); }} onBlur={() => onIdentity(identity.current.name, identity.current.phone)} />
      {fields.map(([key, label]) => (
        <Field key={key} label={label} value={latest.current[key] || ""} onChange={(value) => patch(key, value)} onBlur={commit} />
      ))}
    </FileBlock>
  );
}

function DisbursementLines({ rows, onCommit }: { rows: { date: string; amount: number; reference: string }[]; onCommit: (rows: { date: string; amount: number; reference: string }[]) => void }) {
  const latest = useRef(rows);
  latest.current = rows;
  const edit = (index: number, next: { date: string; amount: number; reference: string }) => {
    const copy = latest.current.map((item, i) => (i === index ? next : item));
    latest.current = copy;
  };
  return (
    <div className="md:col-span-2 xl:col-span-3 space-y-2">
      <div className="text-xs font-semibold text-[#5c4d72]">Disbursement lines. When these have an amount, commission uses their total.</div>
      {rows.map((row, index) => (
        <div key={index} className="grid gap-2 sm:grid-cols-3">
          <Field label="Date" type="date" value={(row.date || "").slice(0, 10)} onChange={(date) => edit(index, { ...row, date })} onBlur={() => onCommit(latest.current)} />
          <Field label="Amount" type="number" value={String(row.amount || 0)} onChange={(value) => edit(index, { ...row, amount: Number(value) })} onBlur={() => onCommit(latest.current)} />
          <Field label="Reference" value={row.reference || ""} onChange={(reference) => edit(index, { ...row, reference })} onBlur={() => onCommit(latest.current)} />
        </div>
      ))}
      {rows.length < 8 ? (
        <button type="button" className="text-sm font-semibold text-[#10662A]" onClick={() => onCommit([...latest.current, { date: "", amount: 0, reference: "" }])}>+ Add disbursement</button>
      ) : null}
    </div>
  );
}

function stakeRows(row: LoanCaseFile) {
  return row.stakeholders?.length ? row.stakeholders : [{ name: "", share_percent: 0 }];
}

function StakeList({
  rows,
  onChange,
  onCommit,
}: {
  rows: { name: string; share_percent: number }[];
  onChange: (rows: { name: string; share_percent: number }[]) => void;
  onCommit: (rows: { name: string; share_percent: number }[]) => void;
}) {
  const latest = useRef(rows);
  latest.current = rows;
  const edit = (index: number, next: { name: string; share_percent: number }) => {
    const list = rows.map((row, at) => (at === index ? next : row));
    latest.current = list;
    onChange(list);
  };
  const total = rows.reduce((sum, row) => sum + (Number(row.share_percent) || 0), 0);
  return (
    <div className="space-y-3 md:col-span-2 xl:col-span-3">
      <div className="flex items-center justify-between gap-2">
        <p className={`text-sm font-semibold ${total > 100 ? "text-[#8a3b3b]" : "text-[#390A5D]"}`}>People on this file · {Math.round(total * 100) / 100}% of the company margin{total > 100 ? " · over 100%" : total < 100 ? " · the rest stays with the company" : ""}</p>
        {rows.length < 8 ? (
          <button type="button" aria-label="Add person" className="grid size-8 place-items-center rounded-full bg-[#10662A] text-lg font-bold leading-none text-white" onClick={() => onChange([...rows, { name: "", share_percent: 0 }])}>+</button>
        ) : null}
      </div>
      {rows.map((row, index) => (
        <div key={index} className="grid gap-2 rounded-xl border border-[#d8ecdd] p-3 sm:grid-cols-2">
          <Field label="Name" value={row.name} onChange={(name) => edit(index, { ...row, name })} onBlur={() => onCommit(latest.current)} />
          <Field label="Share %" type="number" value={String(row.share_percent)} onChange={(value) => edit(index, { ...row, share_percent: Number(value) })} onBlur={() => onCommit(latest.current)} />
          {rows.length > 1 ? (
            <button type="button" className="text-left text-xs font-semibold text-[#5c4d72] sm:col-span-2" onClick={() => { const next = rows.filter((_, at) => at !== index); onChange(next); onCommit(next); }}>Remove</button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function bankerRows(row: LoanCaseFile) {
  if (row.bankers && row.bankers.length) return row.bankers;
  if (row.bank_rm || row.bank_rm_phone) {
    return [{ name: row.bank_rm || "", email: "", designation: "Bank RM", phone: row.bank_rm_phone || "" }];
  }
  return [{ name: "", email: "", designation: "", phone: "" }];
}

function BankerList({
  rows,
  onChange,
  onCommit,
}: {
  rows: { name: string; email: string; designation: string; phone: string }[];
  onChange: (rows: { name: string; email: string; designation: string; phone: string }[]) => void;
  onCommit: (rows: { name: string; email: string; designation: string; phone: string }[]) => void;
}) {
  const latest = useRef(rows);
  latest.current = rows;
  const edit = (index: number, key: "name" | "email" | "designation" | "phone", value: string) => {
    const next = rows.map((row, at) => (at === index ? { ...row, [key]: value } : row));
    latest.current = next;
    onChange(next);
  };
  return (
    <div className="space-y-3 md:col-span-2 xl:col-span-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-semibold text-[#390A5D]">Bank officers</p>
        {rows.length < 8 ? (
          <button type="button" aria-label="Add officer" className="grid size-8 place-items-center rounded-full bg-[#10662A] text-lg font-bold leading-none text-white" onClick={() => onChange([...rows, { name: "", email: "", designation: "", phone: "" }])}>+</button>
        ) : null}
      </div>
      {rows.map((row, index) => (
        <div key={index} className="grid gap-2 rounded-xl border border-[#d8ecdd] p-3 sm:grid-cols-2 xl:grid-cols-4">
          <Field label="Name" value={row.name} onChange={(value) => edit(index, "name", value)} onBlur={() => onCommit(latest.current)} />
          <Field label="Email" value={row.email} onChange={(value) => edit(index, "email", value)} onBlur={() => onCommit(latest.current)} />
          <Field label="Designation" value={row.designation} onChange={(value) => edit(index, "designation", value)} onBlur={() => onCommit(latest.current)} />
          <Field label="Phone" value={row.phone} onChange={(value) => edit(index, "phone", value)} onBlur={() => onCommit(latest.current)} />
          {rows.length > 1 ? (
            <button type="button" className="text-left text-xs font-semibold text-[#5c4d72] sm:col-span-2 xl:col-span-4" onClick={() => onChange(rows.filter((_, at) => at !== index))}>Remove this officer</button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function PaperSlot({ label, name, hint, canAttach = true, onPick, onOpen }: { label: string; name?: string; hint?: string; canAttach?: boolean; onPick: (file: File) => void; onOpen: () => void }) {
  return (
    <div className="rounded-xl border border-[#d8ecdd] bg-[#f7fdf8] p-3">
      <p className="text-xs font-semibold text-[#390A5D]">{label}</p>
      {hint ? <p className="mt-1 text-xs text-[#5c4d72]">{hint}</p> : null}
      <p className="mt-1 truncate text-sm text-[#5c4d72]">{name || "Not attached"}</p>
      <div className="mt-2 flex flex-wrap gap-2">
        {canAttach ? <label className="cursor-pointer rounded-full bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">
          {name ? "Replace" : "Attach"}
          <input type="file" accept="application/pdf,image/jpeg,image/png,image/webp" className="hidden" onChange={(event) => { const file = event.target.files?.[0]; if (file) onPick(file); event.target.value = ""; }} />
        </label> : null}
        {name ? <button type="button" className="rounded-full border border-[#d8ecdd] bg-white px-3 py-1.5 text-xs font-semibold text-[#390A5D]" onClick={onOpen}>Download</button> : null}
      </div>
    </div>
  );
}

function FileBlock({ step, title, hint, children }: { step?: string; title: string; hint: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
      <div className="flex items-center gap-2">
        {step ? <span className="grid size-6 place-items-center rounded-full bg-[#10662A] text-[11px] font-bold text-white">{step}</span> : null}
        <h3 className="font-display text-base font-bold text-[#390A5D]">{title}</h3>
      </div>
      <p className="mt-0.5 text-xs text-[#5c4d72]">{hint}</p>
      <div className="mt-3 grid gap-3 md:grid-cols-2 xl:grid-cols-3">{children}</div>
    </section>
  );
}

function Field({ label, value, onChange, onBlur, type = "text" }: { label: string; value: string; onChange: (value: string) => void; onBlur?: () => void; type?: string }) {
  return (
    <label className="block text-xs font-medium text-[#5c4d72]">
      {label}
      <Input className="mt-1" type={type} value={value} onChange={(event) => onChange(event.target.value)} onBlur={onBlur} />
    </label>
  );
}
