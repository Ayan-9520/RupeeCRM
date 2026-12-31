import { useEffect, useState } from "react";
import { configureRudraIntegration, disableRudraIntegration, getRudraIntegrations, getRudraSettings, saveRudraSettings, testRudraIntegration, type RudraProvider } from "@/lib/python-api";

const MODES = ["manual", "simulation", "supervised", "approved"] as const;

export function RudraSettings() {
  const [mode, setMode] = useState("supervised");
  const [paused, setPaused] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [providers, setProviders] = useState<RudraProvider[]>([]);
  const [secret, setSecret] = useState("");

  const load = () => {
    getRudraSettings()
      .then((data) => {
        setMode(data.mode);
        setPaused(data.paused);
      })
      .catch((err: Error) => setNote(err.message));
    getRudraIntegrations()
      .then((data) => setProviders(data.providers))
      .catch((err: Error) => setNote(err.message));
  };

  useEffect(() => {
    load();
  }, []);

  const save = async (next: { mode?: string; paused?: boolean }) => {
    const data = await saveRudraSettings(next);
    setMode(data.mode);
    setPaused(data.paused);
    setNote("Saved. External calling, WhatsApp and payments stay disabled.");
  };

  return (
    <section className="space-y-4">
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h2 className="font-display text-2xl font-bold text-[#390A5D]">Settings & Integrations</h2>
        <p className="mt-1 text-sm text-[#5c4d72]">Choose how RUDRA runs internal tasks. Every external provider stays disconnected. Live mode cannot be switched on.</p>
        <div className="mt-4 flex flex-wrap gap-2">
          {MODES.map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => void save({ mode: item })}
              className={`rounded-full px-3 py-1.5 text-xs font-semibold ${mode === item ? "bg-[#10662A] text-white" : "border border-[#d8ecdd] text-[#390A5D]"}`}
            >
              {item}
            </button>
          ))}
        </div>
        {mode === "simulation" ? <p className="mt-3 text-sm font-semibold text-[#10662A]">Simulation mode is on. Results are labelled and no external action runs.</p> : null}
        <button
          type="button"
          onClick={() => void save({ paused: !paused })}
          className={`mt-4 rounded-xl px-4 py-2 text-sm font-semibold ${paused ? "bg-[#390A5D] text-white" : "border border-[#d8ecdd] text-[#390A5D]"}`}
        >
          {paused ? "Resume RUDRA" : "Emergency pause"}
        </button>
        {note ? <p className="mt-3 text-sm text-[#5c4d72]">{note}</p> : null}
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
        <h3 className="font-semibold text-[#390A5D]">API Integration Centre</h3>
        <p className="mt-1 text-sm text-[#5c4d72]">Mock and sandbox labels stay inside RUDRA. A saved secret is shown only as a mask. Connection tests do not call a provider.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <input value={secret} onChange={(event) => setSecret(event.target.value)} placeholder="Optional secret to mask" className="rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" />
        </div>
        <div className="mt-3 space-y-3">
          {providers.map((item) => (
            <article key={item.id} className="rounded-xl border border-[#e3ece6] bg-[#f7faf8] p-3 text-sm text-[#5c4d72]">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-semibold text-[#390A5D]">{item.title}</p>
                <span>{item.disabled ? "disabled" : item.mode} · live {item.live ? "yes" : "no"}</span>
              </div>
              <p className="mt-1">{item.note}</p>
              <p className="mt-1">Credential: {item.credential_mask || "not stored"} · approval required</p>
              <div className="mt-2 flex flex-wrap gap-2">
                <button type="button" onClick={() => void configureRudraIntegration(item.id, { mode: "mock", credential: secret, budget_limit: 0 }).then(() => { setSecret(""); setNote(`${item.title} saved as mock. No provider was called.`); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Save mock</button>
                <button type="button" onClick={() => void testRudraIntegration(item.id).then((data) => setNote(data.message)).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Test connection</button>
                <button type="button" onClick={() => void disableRudraIntegration(item.id).then(() => { setNote(`${item.title} disabled.`); load(); }).catch((err: Error) => setNote(err.message))} className="rounded-lg border border-[#d8ecdd] px-3 py-1 text-xs font-semibold text-[#390A5D]">Emergency disable</button>
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}