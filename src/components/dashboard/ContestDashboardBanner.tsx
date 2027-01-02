import { Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { request } from "@/lib/python-api";
import { useAuth } from "@/lib/auth-context";
import { isPlatformAdmin } from "@/lib/role-access";

type Contest = {
  id: string;
  slug?: string;
  title: string;
  start_on: string;
  end_on: string;
  status: string;
};

export function prettyContestDates(start: string, end: string) {
  const fmt = (value: string) => {
    if (!value) return "";
    const date = new Date(`${value}T00:00:00`);
    if (Number.isNaN(date.getTime())) return value;
    return date.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
  };
  return `${fmt(start)} – ${fmt(end)}`;
}

export function ContestHeroCard({
  dates,
  href,
  subtitle = "RupeeDial Channel Partner Contest",
}: {
  dates: string;
  href?: string;
  subtitle?: string;
}) {
  const inner = (
    <>
      <div className="pointer-events-none absolute -right-10 -top-12 size-44 rounded-full bg-white/10" />
      <div className="pointer-events-none absolute -bottom-10 right-28 size-28 rounded-full bg-[#390A5D]/30" />
      <div className="pointer-events-none absolute left-8 top-0 h-full w-24 bg-gradient-to-r from-white/5 to-transparent" />
      <div className="relative flex items-center gap-4">
        <div className="min-w-0 flex-1">
          <p className="text-[10px] font-semibold uppercase tracking-[0.2em] text-[#D5EBDD]">{subtitle}</p>
          <h2 className="mt-1 font-display text-[22px] font-extrabold leading-[1.05] tracking-tight text-[#F4C95D] sm:text-[28px]">
            THE GRAND REWARD
            <br />
            CHALLENGE 2027
          </h2>
          <p className="mt-2 text-xs font-medium text-white/90 sm:text-sm">{dates}</p>
        </div>
        <img
          src="/contest-trophy.png"
          alt=""
          className="hidden h-[92px] w-[92px] shrink-0 object-contain drop-shadow-[0_10px_18px_rgba(0,0,0,0.28)] sm:block"
        />
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-white text-[#10672B] shadow-[0_8px_16px_rgba(0,0,0,0.16)] transition group-hover:scale-105">
          <ArrowRight className="size-5" />
        </span>
      </div>
    </>
  );

  const className =
    "group relative block overflow-hidden rounded-[24px] bg-gradient-to-r from-[#1A0830] via-[#10672B] to-[#1A7A3C] p-4 text-white shadow-[0_16px_34px_rgba(16,103,43,0.24)] sm:p-5";

  if (href) {
    return (
      <Link to={href} className={className}>
        {inner}
      </Link>
    );
  }

  return <div className={className}>{inner}</div>;
}

export function ContestDashboardBanner() {
  const { role } = useAuth();
  const [contest, setContest] = useState<Contest | null>(null);
  const admin = isPlatformAdmin(role);
  const href = admin ? "/dashboard/admin/contests" : "/dashboard/contests";

  useEffect(() => {
    const path = admin ? "/api/contests" : "/api/contests/dashboard";
    request<{ items: Contest[] }>(path)
      .then((data) => {
        const rows = data.items || [];
        const live =
          rows.find((row) => row.status === "published" || row.status === "active") ||
          (admin ? rows.find((row) => String(row.slug || "").includes("grand-reward") || row.title.toUpperCase().includes("GRAND REWARD")) : null);
        setContest(live || null);
      })
      .catch(() => setContest(null));
  }, [admin]);

  if (!contest) return null;

  return <ContestHeroCard dates={prettyContestDates(contest.start_on, contest.end_on)} href={href} />;
}
