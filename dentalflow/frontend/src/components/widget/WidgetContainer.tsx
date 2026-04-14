"use client";

import { ChatBubble, type ChatBubbleSender } from "./ChatBubble";
import { ChatInput } from "./ChatInput";

export interface WidgetMessage {
  id: string;
  sender_type: "client" | "ai" | "human";
  text: string;
  created_at: string;
}

interface WidgetContainerProps {
  clinicName: string;
  welcomeMessage: string;
  messages: WidgetMessage[];
  onSend: (text: string) => void | Promise<void>;
  sending?: boolean;
  sessionToken?: string | null;
  sttLanguage?: string | null;
  onTranscribeError?: (message: string) => void;
}

export function WidgetContainer({
  clinicName,
  welcomeMessage,
  messages,
  onSend,
  sending = false,
  sessionToken,
  sttLanguage,
  onTranscribeError,
}: WidgetContainerProps) {
  const senderMap = (s: string): ChatBubbleSender =>
    s === "client" ? "client" : s === "ai" ? "ai" : "human";

  return (
    <div className="flex flex-col h-full min-h-[400px] max-h-[90vh] bg-card rounded-lg border shadow-lg overflow-hidden">
      <header className="px-4 py-3 border-b bg-muted/50 font-semibold text-sm shrink-0">
        {clinicName}
      </header>
      <div className="flex-1 overflow-y-auto p-4 flex flex-col gap-3">
        {welcomeMessage && (
          <ChatBubble text={welcomeMessage} sender="ai" />
        )}
        {messages.map((m) => (
          <ChatBubble
            key={m.id}
            text={m.text}
            sender={senderMap(m.sender_type)}
          />
        ))}
        {sending && (
          <ChatBubble text="..." sender="ai" className="opacity-70" />
        )}
      </div>
      <ChatInput
        onSend={onSend}
        disabled={sending}
        sessionToken={sessionToken}
        sttLanguage={sttLanguage}
        onTranscribeError={onTranscribeError}
      />
    </div>
  );
}
