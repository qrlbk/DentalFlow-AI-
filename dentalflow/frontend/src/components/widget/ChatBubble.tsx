"use client";

import { cn } from "@/lib/utils";

export type ChatBubbleSender = "client" | "ai" | "human";

interface ChatBubbleProps {
  text: string;
  sender: ChatBubbleSender;
  className?: string;
}

export function ChatBubble({ text, sender, className }: ChatBubbleProps) {
  const isClient = sender === "client";
  return (
    <div
      className={cn(
        "rounded-2xl px-4 py-2 max-w-[85%] break-words",
        isClient
          ? "ml-auto bg-primary text-primary-foreground"
          : "mr-auto bg-muted text-foreground",
        className
      )}
    >
      {!isClient && (
        <span className="text-xs font-medium text-muted-foreground block mb-0.5">
          {sender === "ai" ? "ИИ" : "Оператор"}
        </span>
      )}
      <p className="text-sm">{text}</p>
    </div>
  );
}
