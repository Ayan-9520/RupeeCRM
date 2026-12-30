import { useEffect, useState } from "react";
import { getRudraSettings, saveRudraSettings } from "@/lib/python-api";

const MODES = ["manual", "simulation", "supervised", "approved"] as const;

export function RudraSettings() {
  const [mode, setMode] = useState("supervised");
  const [paused, setPaused] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  useEffect(() => {
    getRudraSettings()
      .then((data) => {
        setMode(data.mode);
        setPaused(data.paused);
      })
      .catch((err: Error) => setNote(err.message));
  }, []);

  const save = async (next: { mode?: string; paused?: boolean }) => {
    const data = await saveRudraSettings(next);
    setMode(data.mode);
    setPaused(data.paused);
    setNote("Saved. External calling, WhatsApp and payments stay disabled.");
  };

  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4">
      <h2 className="font-display text-2xl font-bold text-[#390A5D]">Settings & Integrations</h2>
      <p className="mt-1 text-sm text-[#5c4d72]">Choose how RUDRA runs internal tasks. Provider adapters are not connected.</p>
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
    </section>
  );
}
