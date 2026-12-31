import { useEffect, useState } from "react";
import {
  addRudraCampaignExpense,
  createRudraCampaign,
  getRudraCampaigns,
  getRudraMetaHistory,
  importRudraCampaignFile,
  publishRudraCampaign,
  retryRudraMetaEvents,
  type RudraCampaignRow,
} from "@/lib/python-api";

const emptyForm = {
  name: "",
  product: "lap",
  platform: "facebook",
  budget: "0",
  target_leads: "0",
  target_cpl: "0",
  creative_brief: "",
};

export function RudraCampaigns() {
  const [rows, setRows] = useState<RudraCampaignRow[]>([]);
  const [reason, setReason] = useState("Meta Lead Ads stay disabled.");
  const [form, setForm] = useState(emptyForm);
  const [selected, setSelected] = useState<string>("");
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState<string | null>(null);
  const [history, setHistory] = useState<string>("No Meta sync has run.");

  const load = () => {
    Promise.all([getRudraCampaigns(), getRudraMetaHistory()])
      .then(([campaigns, meta]) => {
        setRows(campaigns.campaigns);
        setReason(campaigns.meta.reason);
        if (!selected && campaigns.campaigns[0]) setSelected(campaigns.campaigns[0].id);
        const last = meta.runs[0];
        setHistory(last ? `${last.kind} · ${last.status}` : "No Meta sync has run.");
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const create = async () => {
    await createRudraCampaign({
      name: form.name,
      product: form.product,
      platform: form.platform,
      budget: Number(form.budget || 0),
      target_leads: Number(form.target_leads || 0),
      target_cpl: Number(form.target_cpl || 0),
      creative_brief: form.creative_brief,
    });
    setForm(emptyForm);
    setNote("Draft saved. No advertisement was published.");
    load();
  };

  const upload = async (file: File | undefined) => {
    if (!file || !selected) return;
    const result = await importRudraCampaignFile(selected, file);
    setNote(`Imported ${result.imported}. Duplicates ${result.duplicates}. Rejected ${result.rejected.length}.`);
    load();
  };

  const saveExpense = async () => {
    if (!selected || !amount) return;
    await addRudraCampaignExpense(selected, { amount: Number(amount), note: "Manual campaign spend" });
    setAmount("");
    setNote("Manual spend stored. No payment was made.");
    load();
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Campaign Manager</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{reason} Drafts, CSV import and manual spend work without Meta credentials.</p>
        <p className="mt-2 text-xs text-[#7a7190]">Last sync: {history}</p>
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">New campaign draft</h3>
        <div className="mt-3 grid gap-2 md:grid-cols-2">
          <input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="Campaign name" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <select value={form.product} onChange={(event) => setForm({ ...form, product: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <select value={form.platform} onChange={(event) => setForm({ ...form, platform: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="facebook">Facebook</option>
            <option value="instagram">Instagram</option>
            <option value="manual">Manual</option>
          </select>
          <input value={form.budget} onChange={(event) => setForm({ ...form, budget: event.target.value })} placeholder="Budget" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.target_leads} onChange={(event) => setForm({ ...form, target_leads: event.target.value })} placeholder="Target leads" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.target_cpl} onChange={(event) => setForm({ ...form, target_cpl: event.target.value })} placeholder="Target CPL" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <textarea value={form.creative_brief} onChange={(event) => setForm({ ...form, creative_brief: event.target.value })} placeholder="Creative brief" className="mt-2 w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" rows={3} />
        <button type="button" onClick={() => void create()} className="mt-3 rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Save draft</button>
      </div>

      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Import and spend</h3>
        <div className="mt-3 flex flex-wrap gap-2">
          <select value={selected} onChange={(event) => setSelected(event.target.value)} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="">Select campaign</option>
            {rows.map((row) => (
              <option key={row.id} value={row.id}>{row.name}</option>
            ))}
          </select>
          <input type="file" accept=".csv,.xlsx" onChange={(event) => void upload(event.target.files?.[0])} className="text-sm" />
          <input value={amount} onChange={(event) => setAmount(event.target.value)} placeholder="Manual spend" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <button type="button" onClick={() => void saveExpense()} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Store spend</button>
          <button type="button" onClick={() => selected && void publishRudraCampaign(selected).then((result) => setNote(result.note))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Publish stays blocked</button>
          <button type="button" onClick={() => void retryRudraMetaEvents().then((result) => setNote(`Retried ${result.retried} Meta events. Live sync stays ${result.live ? "on" : "off"}.`))} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Retry held events</button>
        </div>
        {note ? <p className="mt-3 text-sm text-[#10662A]">{note}</p> : null}
      </div>

      <div className="space-y-3">
        {rows.length === 0 ? <p className="text-sm text-[#5c4d72]">No campaign drafts yet.</p> : null}
        {rows.map((row) => (
          <article key={row.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="font-semibold text-[#390A5D]">{row.name}</h3>
              <span className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">{row.status}</span>
            </div>
            <p className="mt-1 text-sm text-[#5c4d72]">{row.product === "used_car" ? "Used Car Loan" : "Loan Against Property"} · {row.platform}</p>
            <p className="mt-2 text-sm text-[#390A5D]">{row.raw_leads} leads · spend {row.actual_spend == null ? "Unavailable" : `₹${Math.round(row.actual_spend).toLocaleString("en-IN")}`} · {row.spend_source}</p>
            <p className="mt-1 text-xs text-[#5c4d72]">Budget ₹{Math.round(row.budget).toLocaleString("en-IN")} · brief stored internally</p>
          </article>
        ))}
      </div>
    </section>
  );
}
