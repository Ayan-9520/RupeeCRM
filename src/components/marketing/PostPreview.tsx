import { useEffect, useRef, useState, type RefObject } from "react";
import { PostCanvas } from "@/components/marketing/PostCanvas";
import type { MarketingTemplate, PartnerBranding } from "@/lib/marketing";

export function PostPreview({
  canvasRef,
  template,
  branding,
}: {
  canvasRef: RefObject<HTMLDivElement | null>;
  template: MarketingTemplate;
  branding: PartnerBranding;
}) {
  const boxRef = useRef<HTMLDivElement>(null);
  const [scale, setScale] = useState(0.32);

  useEffect(() => {
    const box = boxRef.current;
    if (!box) return;
    const update = () => {
      const width = box.parentElement?.clientWidth || box.clientWidth;
      setScale(Math.min(1, width / 1080));
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(box);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={boxRef}
      className="relative w-full max-w-full overflow-hidden rounded-3xl border border-[#d8ecdd] bg-[#f5fcf7] shadow-[0_16px_40px_rgba(16,102,42,0.08)]"
      style={{ height: 1080 * scale }}
    >
      <div className="origin-top-left" style={{ transform: `scale(${scale})`, width: 1080, height: 1080 }}>
        <PostCanvas ref={canvasRef} template={template} branding={branding} />
      </div>
    </div>
  );
}
