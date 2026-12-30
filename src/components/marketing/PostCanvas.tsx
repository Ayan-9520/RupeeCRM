import { forwardRef } from "react";
import { patternStyle, type MarketingTemplate, type PartnerBranding, personalize } from "@/lib/marketing";

interface Props {
  template: MarketingTemplate;
  branding: PartnerBranding;
  customHeadline?: string;
  customBody?: string;
  imageUrl?: string | null;
}

export const PostCanvas = forwardRef<HTMLDivElement, Props>(
  ({ template, branding, customHeadline, customBody, imageUrl }, ref) => {
    const t = template.theme;
    const headline = personalize(customHeadline ?? template.headline, branding);
    const body = personalize(customBody ?? template.body ?? "", branding);
    const sub = personalize(template.subheadline ?? "", branding);

    return (
      <div
        ref={ref}
        style={{ ...patternStyle(t), width: 1080, height: 1080 }}
        className="relative flex flex-col overflow-hidden p-16 font-display"
      >
        {imageUrl && (
          <>
            <img src={imageUrl} alt="" crossOrigin="anonymous" className="absolute inset-0 h-full w-full object-cover" />
            <div
              className="absolute inset-0"
              style={{ background: `linear-gradient(180deg, ${t.bg}E6 0%, ${t.bg}99 35%, ${t.bg}F2 100%)` }}
            />
          </>
        )}

        <div
          className="absolute -right-24 -top-24 size-80 rounded-full opacity-25"
          style={{ background: `radial-gradient(circle, ${t.accent} 0%, transparent 70%)` }}
        />
        <div className="absolute bottom-0 left-0 right-0 h-3" style={{ background: "#10662A" }} />

        <div className="relative mb-10 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <div
              className="grid size-14 place-items-center rounded-2xl text-2xl font-bold"
              style={{ background: t.accent, color: t.bg }}
            >
              R
            </div>
            <div className="leading-tight">
              <div className="text-2xl font-bold">RupeeDial</div>
              <div className="text-base opacity-80">{branding.company || "RupeeDial Partner"}</div>
            </div>
          </div>
          {sub && (
            <div
              className="rounded-full px-5 py-2 text-lg font-semibold"
              style={{ background: "rgba(255,255,255,0.12)", color: t.accent }}
            >
              {sub}
            </div>
          )}
        </div>

        <div className="relative flex flex-1 flex-col justify-center">
          <p className="mb-4 text-xl font-semibold uppercase tracking-[0.18em] opacity-70">{template.name}</p>
          <h1 className="mb-8 max-w-[860px] text-[72px] font-black leading-[0.98] tracking-tight">{headline}</h1>
          {body && <p className="max-w-[780px] text-[28px] leading-snug opacity-95">{body}</p>}
        </div>

        <div className="relative mt-8 flex items-end justify-between gap-6">
          <div className="space-y-1">
            <div className="text-2xl font-bold">{branding.name}</div>
            <div className="text-xl opacity-90">{branding.phone}</div>
            <div className="max-w-[520px] truncate text-base opacity-75">rupeedial.com</div>
            <div className="pt-2 text-sm opacity-70">Lender or insurer decides approval and terms.</div>
          </div>
          <div
            className="rounded-2xl px-8 py-5 text-3xl font-black"
            style={{ background: t.accent, color: t.bg }}
          >
            {template.cta}
          </div>
        </div>
      </div>
    );
  },
);
PostCanvas.displayName = "PostCanvas";
