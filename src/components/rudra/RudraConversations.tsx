import { useEffect, useState } from "react";
import { copyRudraWhatsApp, draftRudraWhatsApp, getRudraConversations, getRudraWhatsApp, postRudraChat, reviewRudraWhatsApp } from "@/lib/python-api";

export function RudraConversations() {
  const [rows, setRows] = useState<{ id: string; phone: string; summary: string; escalated: boolean; language: string }[]>([]);
  const [memory, setMemory] = useState<{ phone: string; product_preference: string; requirements: string }[]>([]);
  const [message, setMessage] = useState("Explain LAP documents");
  const [language, setLanguage] = useState("en");
  const [reply, setReply] = useState<string | null>(null);
  const [conversationId, setConversationId] = useState<string | undefined>();
  const [whatsapp, setWhatsapp] = useState<Awaited<ReturnType<typeof getRudraWhatsApp>> | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const load = () => {
    getRudraConversations().then((data) => {
      setRows(data.conversations);
      setMemory(data.memory);
    });
    getRudraWhatsApp().then(setWhatsapp).catch(() => setWhatsapp(null));
  };

  useEffect(() => {
    load();
  }, []);

  const send = async () => {
    const data = await postRudraChat({ message, language, conversation_id: conversationId, product: "lap" });
    setConversationId(data.conversation_id);
    setReply(data.reply);
    load();
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Conversations</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">Rule-based chatbot, customer memory and manual notes. No paid model is required. Approval is never guaranteed.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <div className="flex flex-wrap gap-2">
          <select value={language} onChange={(event) => setLanguage(event.target.value)} className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm">
            <option value="en">English</option>
            <option value="hi">Hindi</option>
            <option value="hinglish">Hinglish</option>
          </select>
          <input value={message} onChange={(event) => setMessage(event.target.value)} className="min-w-[240px] flex-1 rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
          <button type="button" onClick={() => void send()} className="rounded-lg bg-[#10662A] px-3 py-1.5 text-xs font-semibold text-white">Send</button>
        </div>
        {reply ? <p className="mt-3 text-sm text-[#390A5D]">{reply}</p> : null}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">History</h3>
        {rows.map((row) => <p key={row.id} className="mt-2 text-sm text-[#5c4d72]">{row.phone || "No phone"} · {row.language} · {row.escalated ? "escalated" : "open"} · {row.summary}</p>)}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">Customer memory</h3>
        {memory.map((row) => <p key={row.phone} className="mt-2 text-sm text-[#5c4d72]">{row.phone} · {row.product_preference || "no product"} · {row.requirements}</p>)}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">WhatsApp workflow</h3>
        <p className="mt-1 text-sm text-[#5c4d72]">{whatsapp?.note || "Official WhatsApp Business API stays disabled. Approved messages can be copied for permitted manual use."}</p>
        {note ? <p className="mt-2 text-sm text-[#10662A]">{note}</p> : null}
        {(whatsapp?.templates || []).filter((item) => item.status === "approved").slice(0, 5).map((item) => (
          <div key={item.id} className="mt-3 text-sm text-[#5c4d72]">
            <p className="font-semibold text-[#390A5D]">{item.title}</p>
            <p>{item.body}</p>
            <button type="button" onClick={() => void draftRudraWhatsApp({ template_id: item.id }).then(() => { setNote("Draft stored for approval. Nothing was sent."); load(); }).catch((err: Error) => setNote(err.message))} className="mt-2 rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Create draft</button>
          </div>
        ))}
        {(whatsapp?.drafts || []).map((item) => (
          <div key={item.id} className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-[#5c4d72]">
            <span>{item.status}: {item.body}</span>
            <button type="button" onClick={() => void reviewRudraWhatsApp(item.id, "approved").then(() => { setNote("Approved and queued. Nothing was sent."); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg bg-[#10662A] px-3 py-1 text-xs font-semibold text-white">Approve</button>
          </div>
        ))}
        {(whatsapp?.queue || []).map((item) => (
          <div key={item.id} className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm text-[#5c4d72]">
            <span>Queued: {item.body}</span>
            <button type="button" onClick={() => void copyRudraWhatsApp(item.id).then((data) => { setNote(`Copied for manual use. Sent: ${data.sent ? "yes" : "no"}.`); void navigator.clipboard.writeText(data.copy_text); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Copy approved message</button>
          </div>
        ))}
      </div>
    </section>
  );
}
