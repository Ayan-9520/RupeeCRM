import { useState } from "react";
import { Send } from "lucide-react";
import { postRudraCommand, waitForRudraTask, type RudraTask } from "@/lib/python-api";

const HINTS = [
  "Prepare direct business performance report",
  "Analyze lead conversion",
  "Prepare a DSA onboarding campaign",
  "Identify pending documents",
  "Generate monthly MIS",
  "Prepare payout reconciliation",
  "Review campaign performance",
];

export function RudraCommandBox({ onDone }: { onDone: (task: RudraTask) => void }) {
  const [command, setCommand] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (text: string) => {
    const value = text.trim();
    if (value.length < 3 || busy) return;
    setBusy(true);
    setError(null);
    try {
      const task = await waitForRudraTask(await postRudraCommand(value));
      setCommand("");
      onDone(task);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Command failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-[#0D4F20] p-4 text-white">
      <p className="text-sm font-semibold">RUDRA Command</p>
      <p className="mt-1 text-sm text-[#d8ecdd]">Ask for an internal report. Restricted actions wait for approval. Nothing is sent, called or paid from here.</p>
      <form
        className="mt-3 flex flex-col gap-2 sm:flex-row"
        onSubmit={(event) => {
          event.preventDefault();
          void submit(command);
        }}
      >
        <input
          value={command}
          onChange={(event) => setCommand(event.target.value)}
          placeholder="Generate monthly MIS"
          className="h-11 flex-1 rounded-xl border border-white/20 bg-white px-3 text-sm text-[#390A5D] outline-none"
        />
        <button type="submit" disabled={busy} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-white px-4 text-sm font-semibold text-[#10662A] disabled:opacity-60">
          <Send className="size-4" />
          {busy ? "Working" : "Run"}
        </button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {HINTS.map((hint) => (
          <button key={hint} type="button" onClick={() => void submit(hint)} className="rounded-full border border-white/20 px-3 py-1 text-[11px] text-[#e8f7ec]">
            {hint}
          </button>
        ))}
      </div>
      {error ? <p className="mt-2 text-xs text-amber-200">{error}</p> : null}
    </section>
  );
}
