import { Link } from "@tanstack/react-router";
import type { RudraModule } from "@/lib/rudra";

export function RudraModulePlaceholder({ module }: { module: RudraModule }) {
  return (
    <section className="rounded-2xl border border-[#d8ecdd] bg-white p-6">
      <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#10662A]">RUDRA module</p>
      <h2 className="mt-1 font-display text-2xl font-bold text-[#390A5D]">{module.title}</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-[#5c4d72]">{module.summary}</p>
      <div className="mt-4 inline-flex rounded-full border border-[#d8ecdd] bg-[#f5fcf7] px-3 py-1 text-xs font-semibold text-[#5c4d72]">
        Not Started
      </div>
      <p className="mt-4 text-sm text-[#5c4d72]">
        This module is reserved for a later phase. It does not read or change live leads, cases, invoices or payouts.
      </p>
      <Link to="/dashboard/rudra" className="mt-5 inline-flex text-sm font-semibold text-[#10662A]">
        Back to Overview
      </Link>
    </section>
  );
}
