import { Download, MessageCircle, Facebook, Linkedin, Twitter, Send, Copy } from "lucide-react";
import { toast } from "sonner";
import * as htmlToImage from "html-to-image";
import {
  shareWhatsApp, shareFacebook, shareTwitter, shareLinkedIn, shareTelegram,
} from "@/lib/marketing";
import { useRef } from "react";

interface Props {
  targetRef: React.RefObject<HTMLElement | null>;
  shareText: string;
  shareUrl: string;
  filename?: string;
  onShared?: () => void;
  onDownloaded?: () => void;
}

const ghost =
  "inline-flex items-center gap-2 rounded-xl border border-[#d8ecdd] bg-white px-3 py-2 text-xs font-semibold text-[#390A5D] hover:border-[#10662A]";

export function ShareBar({ targetRef, shareText, shareUrl, filename = "rupeedial-post.png", onShared, onDownloaded }: Props) {
  const busy = useRef(false);

  const snapshot = async (): Promise<string | null> => {
    if (!targetRef.current) return null;
    try {
      return await htmlToImage.toPng(targetRef.current, {
        cacheBust: true,
        pixelRatio: 1,
        skipFonts: false,
      });
    } catch (e: unknown) {
      toast.error("Couldn't render image", { description: e instanceof Error ? e.message : "Render failed" });
      return null;
    }
  };

  const handleDownload = async () => {
    if (busy.current) return;
    busy.current = true;
    const png = await snapshot();
    busy.current = false;
    if (!png) return;
    const a = document.createElement("a");
    a.href = png;
    a.download = filename;
    a.click();
    toast.success("Downloaded");
    onDownloaded?.();
  };

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      toast.success("Link copied");
    } catch {
      toast.error("Copy failed");
    }
  };

  const wrap = (fn: () => void) => () => { fn(); onShared?.(); };

  return (
    <div className="flex flex-wrap gap-2">
      <button type="button" onClick={() => void handleDownload()} className="inline-flex items-center gap-2 rounded-xl bg-[#10662A] px-3 py-2 text-xs font-semibold text-white">
        <Download className="size-4" /> Download PNG
      </button>
      <button type="button" onClick={wrap(() => shareWhatsApp(shareText))} className={ghost}>
        <MessageCircle className="size-4 text-[#10662A]" /> WhatsApp
      </button>
      <button type="button" onClick={wrap(() => shareFacebook(shareUrl, shareText))} className={ghost}>
        <Facebook className="size-4" /> Facebook
      </button>
      <button type="button" onClick={wrap(() => shareLinkedIn(shareUrl))} className={ghost}>
        <Linkedin className="size-4" /> LinkedIn
      </button>
      <button type="button" onClick={wrap(() => shareTwitter(shareText, shareUrl))} className={ghost}>
        <Twitter className="size-4" /> X
      </button>
      <button type="button" onClick={wrap(() => shareTelegram(shareText, shareUrl))} className={ghost}>
        <Send className="size-4" /> Telegram
      </button>
      <button type="button" onClick={() => void copyLink()} className={ghost}>
        <Copy className="size-4" /> Copy link
      </button>
    </div>
  );
}
