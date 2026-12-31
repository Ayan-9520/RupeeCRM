import { useEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "@tanstack/react-router";
import { getRudraSettings } from "@/lib/python-api";
import { RUDRA_MODULES } from "@/lib/rudra";
import "@/components/rudra/rudra.css";

export function RudraShell({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  const [badge, setBadge] = useState("Supervised · external actions off");

  useEffect(() => {
    getRudraSettings()
      .then((data) => {
        if (data.paused) setBadge("Paused · external actions off");
        else setBadge(`${data.mode[0].toUpperCase()}${data.mode.slice(1)} · external actions off`);
      })
      .catch(() => setBadge("Supervised · external actions off"));
  }, [pathname]);

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="overflow-hidden rounded-2xl border border-[#d8ecdd] bg-[#10662A] text-white shadow-[0_12px_32px_rgba(16,102,42,0.18)]">
        <div className="flex flex-wrap items-start justify-between gap-4 px-5 py-5 lg:px-6">
          <div className="flex min-w-0 items-start gap-3">
            <span className="rudra-orb rudra-pulse" aria-hidden="true" />
            <div>
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-[#d8ecdd]">RUDRA AI</p>
              <h1 className="font-display text-2xl font-bold lg:text-3xl">Command Centre</h1>
              <p className="mt-1 max-w-2xl text-sm text-[#e8f7ec]">
                Operations manager for leads, campaigns, loans, finance and growth. Internal tasks only.
              </p>
            </div>
          </div>
          <div className="rounded-full border border-white/20 bg-white/10 px-3 py-1 text-xs font-semibold">
            {badge}
          </div>
        </div>
      </div>

      <nav className="flex flex-wrap gap-1 rounded-2xl border border-[#d8ecdd] bg-white p-1.5">
        {RUDRA_MODULES.map((item) => {
          const active = item.path === "/dashboard/rudra" ? pathname === item.path : pathname === item.path;
          return (
            <Link
              key={item.id}
              to={item.id === "overview" ? "/dashboard/rudra" : "/dashboard/rudra/$slug"}
              params={item.id === "overview" ? undefined : { slug: item.id }}
              className={`shrink-0 rounded-xl px-3 py-2 text-xs font-semibold transition-colors ${
                active ? "bg-[#E8F7EC] text-[#10662A]" : "text-[#5c4d72] hover:bg-[#f5fcf7] hover:text-[#10662A]"
              }`}
            >
              {item.title}
              {item.status === "not_started" ? <span className="ml-1 font-medium text-[#7a7190]">· Not Started</span> : null}
            </Link>
          );
        })}
      </nav>

      {children}
    </div>
  );
}
