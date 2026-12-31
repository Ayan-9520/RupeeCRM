import { useEffect, useState } from "react";
import { getRudraKnowledge, publishRudraKnowledge, saveRudraKnowledge, type RudraKnowledgeArticle } from "@/lib/python-api";

export function RudraKnowledge() {
  const [rows, setRows] = useState<RudraKnowledgeArticle[]>([]);
  const [note, setNote] = useState<string | null>(null);
  const [form, setForm] = useState({ product: "lap", category: "faq", title: "", body: "", source_ref: "" });

  const load = () => {
    getRudraKnowledge()
      .then((data) => setRows(data.articles))
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const save = async () => {
    await saveRudraKnowledge(form);
    setForm({ product: "lap", category: "faq", title: "", body: "", source_ref: "" });
    setNote("Draft saved. Publishing still needs admin approval.");
    load();
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Knowledge Engine</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">LAP and Used Car Loan articles stay drafts until an admin publishes a sourced version. Rates and lender policy are never invented.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div className="grid gap-2 md:grid-cols-2">
          <select value={form.product} onChange={(event) => setForm({ ...form, product: event.target.value })} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <input value={form.category} onChange={(event) => setForm({ ...form, category: event.target.value })} placeholder="Category" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} placeholder="Title" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <input value={form.source_ref} onChange={(event) => setForm({ ...form, source_ref: event.target.value })} placeholder="Source reference" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <textarea value={form.body} onChange={(event) => setForm({ ...form, body: event.target.value })} placeholder="Article body" className="mt-2 w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" rows={4} />
        <button type="button" onClick={() => void save()} className="mt-3 rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Save draft</button>
        {note ? <p className="mt-3 text-sm text-[#10662A]">{note}</p> : null}
      </div>
      {rows.map((row) => (
        <article key={row.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="font-semibold text-[#390A5D]">{row.title}</h3>
            <span className="text-[11px] font-bold uppercase tracking-wide text-[#10662A]">{row.status} · v{row.version}</span>
          </div>
          <p className="mt-1 text-xs text-[#5c4d72]">{row.product} · {row.category} · {row.source_ref || "No source yet"}</p>
          <p className="mt-2 text-sm text-[#5c4d72]">{row.body}</p>
          {row.expired ? <p className="mt-2 text-sm text-amber-700">This published policy is past its effective date.</p> : null}
          {row.status !== "published" ? (
            <button type="button" onClick={() => void publishRudraKnowledge(row.id).then(load).catch((err: Error) => setNote(err.message))} className="mt-3 rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Approve and publish</button>
          ) : null}
        </article>
      ))}
    </section>
  );
}
