import { useEffect, useState } from "react";
import { getRudraDocuments, reviewRudraDocument, uploadRudraDocument, type RudraDocJob } from "@/lib/python-api";

export function RudraDocuments() {
  const [product, setProduct] = useState("lap");
  const [slug, setSlug] = useState("pan_card");
  const [jobs, setJobs] = useState<RudraDocJob[]>([]);
  const [queue, setQueue] = useState<RudraDocJob[]>([]);
  const [missing, setMissing] = useState<{ slug: string; label: string }[]>([]);
  const [checklist, setChecklist] = useState<{ slug: string; label: string }[]>([]);
  const [expiry, setExpiry] = useState<RudraDocJob[]>([]);
  const [note, setNote] = useState("OCR and PDF text extraction help review. They do not prove a document is genuine.");
  const [ocr, setOcr] = useState(false);

  const load = (next = product) => {
    getRudraDocuments(next)
      .then((data) => {
        setJobs(data.jobs);
        setQueue(data.review_queue);
        setMissing(data.completeness.missing);
        setChecklist(data.checklist);
        setExpiry(data.expiry_reminders);
        setNote(data.note);
        setOcr(data.ocr_available);
        if (data.checklist[0] && !data.checklist.some((item) => item.slug === slug)) setSlug(data.checklist[0].slug);
      })
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load(product);
  }, [product]);

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Document Intelligence</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">{note} OCR available: {ocr ? "yes" : "no"}.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div className="flex flex-wrap gap-2">
          <select value={product} onChange={(event) => setProduct(event.target.value)} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="lap">Loan Against Property</option>
            <option value="used_car">Used Car Loan</option>
          </select>
          <select value={slug} onChange={(event) => setSlug(event.target.value)} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            {checklist.map((item) => <option key={item.slug} value={item.slug}>{item.label}</option>)}
          </select>
          <input type="file" accept=".pdf,image/*" onChange={(event) => event.target.files?.[0] && void uploadRudraDocument(event.target.files[0], product, slug).then(() => load())} className="text-sm" />
        </div>
        <p className="mt-3 text-sm text-[#5c4d72]">Missing without a lead file: {missing.map((item) => item.label).join(", ") || "none"}</p>
      </div>
      {expiry.length ? <p className="text-sm text-amber-700">{expiry.length} document reminder(s) expire within 30 days.</p> : null}
      <div className="space-y-3">
        {(queue.length ? queue : jobs).map((job) => (
          <article key={job.id} className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
            <h3 className="font-semibold text-[#390A5D]">{job.file_name}</h3>
            <p className="mt-1 text-sm text-[#5c4d72]">{job.doc_slug} · {job.status} · OCR {job.ocr_status}{job.duplicate_of ? " · duplicate" : ""}</p>
            <p className="mt-1 text-xs text-[#5c4d72]">Masked PAN {(job.extracted_fields.pan || []).join(", ") || "none"} · Authenticity verified no</p>
            <div className="mt-3 flex flex-wrap gap-2">
              <button type="button" onClick={() => void reviewRudraDocument(job.id, "verified", "Human review").then(() => load())} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Mark reviewed</button>
              <button type="button" onClick={() => void reviewRudraDocument(job.id, "rejected", "Needs replacement").then(() => load())} className="rounded-lg border border-[#d8ecdd] px-3 py-1.5 text-xs font-semibold text-[#390A5D]">Reject</button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
