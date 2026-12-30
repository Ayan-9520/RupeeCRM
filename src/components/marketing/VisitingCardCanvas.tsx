import { forwardRef } from "react";
import { QRCodeSVG } from "qrcode.react";
import { Globe, Mail, MapPin, Phone } from "lucide-react";

export interface CardData {
  full_name: string;
  designation?: string | null;
  company_name?: string | null;
  phone: string;
  email?: string | null;
  whatsapp?: string | null;
  website?: string | null;
  city?: string | null;
  photo_url?: string | null;
  logo_url?: string | null;
  products?: string[];
  theme?: { bg?: string; accent?: string; text?: string };
  qrValue: string;
}

export const VisitingCardCanvas = forwardRef<HTMLDivElement, { data: CardData }>(
  ({ data }, ref) => {
    const bg = data.theme?.bg || "#0D4F20";
    const accent = data.theme?.accent || "#C8F5D4";
    const text = data.theme?.text || "#ffffff";
    const allProducts = data.products && data.products.length > 0 ? data.products : [];
    const products = allProducts.slice(0, 12);
    const extra = allProducts.length - products.length;

    return (
      <div
        ref={ref}
        style={{ background: bg, color: text, width: 1050, height: 600 }}
        className="relative flex overflow-hidden font-display"
      >
        <div className="relative flex flex-1 flex-col justify-between p-10">
          <div
            className="absolute -left-24 -top-24 size-64 rounded-full opacity-20"
            style={{ background: accent }}
          />
          <div className="relative">
            <div className="mb-8 flex items-center gap-3">
              {data.logo_url ? (
                <img src={data.logo_url} alt="" className="size-12 rounded-xl object-cover" crossOrigin="anonymous" />
              ) : (
                <div
                  className="grid size-12 place-items-center rounded-xl text-2xl font-bold"
                  style={{ background: accent, color: bg }}
                >
                  R
                </div>
              )}
              <div className="leading-tight">
                <div className="text-xl font-bold">{data.company_name || "RupeeDial Partner"}</div>
                <div className="text-xs uppercase tracking-[0.18em] opacity-70">RupeeDial Partner</div>
              </div>
            </div>

            <h1 className="text-5xl font-black tracking-tight">{data.full_name}</h1>
            {data.designation && (
              <div
                className="mt-3 inline-block rounded-full px-4 py-1.5 text-sm font-semibold"
                style={{ background: accent, color: bg }}
              >
                {data.designation}
              </div>
            )}
          </div>

          <div className="space-y-2 text-base">
            <div className="flex items-center gap-2.5">
              <Phone className="size-4" style={{ color: accent }} /> {data.phone}
            </div>
            {data.email && (
              <div className="flex items-center gap-2.5">
                <Mail className="size-4" style={{ color: accent }} /> {data.email}
              </div>
            )}
            {data.website && (
              <div className="flex items-center gap-2.5">
                <Globe className="size-4" style={{ color: accent }} /> {data.website}
              </div>
            )}
            {data.city && (
              <div className="flex items-center gap-2.5">
                <MapPin className="size-4" style={{ color: accent }} /> {data.city}
              </div>
            )}
          </div>
        </div>

        <div className="flex w-[400px] flex-col justify-between bg-white p-8 text-[#14281c]">
          <div>
            <div className="mb-3 text-xs font-semibold uppercase tracking-[0.16em] text-[#5c4d72]">Products</div>
            <div className="flex flex-wrap gap-2">
              {products.map((product) => (
                <span
                  key={product}
                  className="rounded-full border border-[#d8ecdd] bg-[#f5fcf7] px-3 py-1 text-xs font-semibold text-[#0D4F20]"
                >
                  {product}
                </span>
              ))}
              {extra > 0 && (
                <span className="rounded-full border border-[#d8ecdd] bg-[#f5fcf7] px-3 py-1 text-xs font-semibold text-[#0D4F20]">
                  +{extra} more
                </span>
              )}
            </div>
          </div>

          <div className="self-end rounded-2xl border border-[#d8ecdd] p-3">
            <QRCodeSVG value={data.qrValue} size={168} level="M" fgColor="#0D4F20" />
            <div className="mt-2 text-center text-[10px] font-semibold uppercase tracking-widest text-[#390A5D]">
              Scan to connect
            </div>
          </div>
        </div>
      </div>
    );
  },
);
VisitingCardCanvas.displayName = "VisitingCardCanvas";
