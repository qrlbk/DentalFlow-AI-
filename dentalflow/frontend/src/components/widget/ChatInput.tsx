"use client";

import { useState, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface ChatInputProps {
  onSend: (text: string) => void | Promise<void>;
  disabled?: boolean;
  placeholder?: string;
  className?: string;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Напишите сообщение...",
  className,
}: ChatInputProps) {
  const [text, setText] = useState("");

  const handleSubmit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const trimmed = text.trim();
      if (!trimmed || disabled) return;
      setText("");
      await onSend(trimmed);
    },
    [text, disabled, onSend]
  );

  return (
    <form
      onSubmit={handleSubmit}
      className={cn(
        "flex gap-2 p-2 border-t bg-background",
        className
      )}
    >
      <input
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        className="flex-1 rounded-lg border border-input bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
      />
      <Button type="submit" size="sm" disabled={disabled || !text.trim()}>
        Отправить
      </Button>
    </form>
  );
}
