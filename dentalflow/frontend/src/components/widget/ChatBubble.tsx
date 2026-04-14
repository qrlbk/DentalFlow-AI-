"use client";

import { useTranslations } from "next-intl";
import { cn } from "@/lib/utils";

export type ChatBubbleSender = "client" | "ai" | "human";

interface ChatBubbleProps {
  text: string;
  sender: ChatBubbleSender;
  /** Подпись под пузырём (например время). */
  meta?: string;
  className?: string;
}

export function ChatBubble({ text, sender, meta, className }: ChatBubbleProps) {
  const t = useTranslations("widgetUi");
  const isClient = sender === "client";
  return (
    <div
      className={cn(
        "flex max-w-[min(85%,28rem)] flex-col gap-1",
        isClient ? "ml-auto items-end" : "mr-auto items-start"
      )}
    >
      <div
        className={cn(
          "rounded-2xl px-3.5 py-2.5 break-words shadow-sm ring-1 ring-black/[0.04] dark:ring-white/[0.06]",
          isClient
            ? "bg-primary text-primary-foreground"
            : "bg-muted/90 text-foreground ring-border/60",
          className
        )}
      >
        {!isClient && (
          <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-muted-foreground/90">
            {sender === "ai" ? t("senderAi") : t("senderHuman")}
          </span>
        )}
        <p className="whitespace-pre-wrap text-sm leading-relaxed">{text}</p>
      </div>
      {meta ? <span className="tabular-nums text-[10px] text-muted-foreground">{meta}</span> : null}
    </div>
  );
}
