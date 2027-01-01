import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
import { request } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/admin/contests")({
  head: () => ({ meta: [{ title: "Partner Contests — Admin" }] }),
  component: ContestsAdminPage,
});

type Contest = {
  id: string;
  title: string;
  status: string;
  start_on: string;
  end_on: string;
  products: string[];
  terms: string;
};

function ContestsAdminPage() {
  const [items, setItems] = useState<Contest[]>([]);
  const [loading, setLoading] = useState(true);
  const [title, setTitle] = useState("RupeeDial Grand Reward Challenge 2027");
  const [status, setStatus] = useState("draft");
  const [terms, setTerms] = useState("Contest rules, slabs and rewards are published only after admin approval.");
  const [label, setLabel] = useState("");
  const [target, setTarget] = useState("0");
  const [reward, setReward] = useState("");
  const [selected, setSelected] = useState("");

  async function reload() {
    const data = await request<{ items: Contest[] }>("/api/contests");
    setItems(data.items);
    if (!selected && data.items[0]) setSelected(data.items[0].id);
  }

  useEffect(() => {
    reload()
      .catch((error) => toast.error(error instanceof Error ? error.message : "Could not load contests"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="py-16 grid place-items-center">
        <Loader2 className="size-5 animate-spin text-[#10662A]" />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="font-display text-lg font-bold text-[#390A5D]">Partner contests</h2>
        <p className="text-xs text-[#5c4d72]">Rules and reward slabs stay unpublished until an authorized admin publishes them.</p>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={title} onChange={(e) => setTitle(e.target.value)} />
        <select className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="draft">Draft</option>
          <option value="published">Published</option>
          <option value="closed">Closed</option>
        </select>
        <textarea className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={terms} onChange={(e) => setTerms(e.target.value)} />
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            try {
              if (selected) {
                await request(`/api/contests/${selected}`, {
                  method: "PUT",
                  body: JSON.stringify({ title, status, terms, products: ["Loan Against Property", "Used Car Loan"] }),
                });
              } else {
                await request("/api/contests", {
                  method: "POST",
                  body: JSON.stringify({ title, status, terms, products: ["Loan Against Property", "Used Car Loan"] }),
                });
              }
              await reload();
              toast.success("Contest rules saved");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not save contest");
            }
          }}
        >
          Save contest rules
        </button>
      </div>
      <div className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <h3 className="font-semibold text-[#390A5D]">Add reward slab</h3>
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Slab label" value={label} onChange={(e) => setLabel(e.target.value)} />
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Target value" value={target} onChange={(e) => setTarget(e.target.value)} />
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Reward title" value={reward} onChange={(e) => setReward(e.target.value)} />
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            if (!selected) return;
            try {
              await request(`/api/contests/${selected}/slabs`, {
                method: "POST",
                body: JSON.stringify({ label, target_value: Number(target), reward_title: reward, metric: "disbursement_amount" }),
              });
              toast.success("Slab saved");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not save slab");
            }
          }}
        >
          Add slab
        </button>
      </div>
      <ul className="space-y-2">
        {items.map((row) => (
          <li key={row.id}>
            <button
              type="button"
              onClick={() => {
                setSelected(row.id);
                setTitle(row.title);
                setStatus(row.status);
                setTerms(row.terms);
              }}
              className="w-full rounded-xl border border-[#d8ecdd] bg-white px-4 py-3 text-left"
            >
              <div className="font-semibold text-[#390A5D]">{row.title}</div>
              <div className="text-xs text-[#5c4d72]">{row.status}</div>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
