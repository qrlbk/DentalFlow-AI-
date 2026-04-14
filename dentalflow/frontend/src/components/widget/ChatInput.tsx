"use client";

import { useState, useCallback, useRef, useEffect } from "react";
import { useTranslations } from "next-intl";
import { Mic, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { widgetApi } from "@/lib/api";

interface ChatInputProps {
  onSend: (text: string) => void | Promise<void>;
  disabled?: boolean;
  placeholder?: string;
  sendLabel?: string;
  className?: string;
  /** When set, show microphone and transcribe via widget STT API */
  sessionToken?: string | null;
  /** Optional ISO-639-1 hint (e.g. locale from widget page) */
  sttLanguage?: string | null;
  onTranscribeError?: (message: string) => void;
}

function pickMimeType(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  const candidates = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus"];
  for (const c of candidates) {
    try {
      if (MediaRecorder.isTypeSupported(c)) return c;
    } catch {
      // ignore
    }
  }
  return undefined;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder,
  sendLabel,
  className,
  sessionToken,
  sttLanguage,
  onTranscribeError,
}: ChatInputProps) {
  const t = useTranslations("widgetUi");
  const ph = placeholder ?? t("placeholder");
  const submitLabel = sendLabel ?? t("send");
  const [text, setText] = useState("");
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<BlobPart[]>([]);
  const streamRef = useRef<MediaStream | null>(null);

  const stopStream = useCallback(() => {
    streamRef.current?.getTracks().forEach((tr) => tr.stop());
    streamRef.current = null;
  }, []);

  useEffect(() => {
    return () => {
      mediaRecorderRef.current?.stop();
      stopStream();
    };
  }, [stopStream]);

  const handleSubmit = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      const trimmed = text.trim();
      if (!trimmed || disabled) return;
      try {
        await onSend(trimmed);
        setText("");
      } catch {
        setText(trimmed);
      }
    },
    [text, disabled, onSend]
  );

  const startRecording = useCallback(async () => {
    if (!sessionToken || disabled || transcribing) return;
    if (!navigator.mediaDevices?.getUserMedia) {
      onTranscribeError?.(t("micUnavailable"));
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      chunksRef.current = [];
      const mime = pickMimeType();
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream);
      mediaRecorderRef.current = rec;
      rec.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      rec.onerror = () => {
        setRecording(false);
        stopStream();
        onTranscribeError?.(t("micUnavailable"));
      };
      rec.start(250);
      setRecording(true);
    } catch {
      onTranscribeError?.(t("micDenied"));
    }
  }, [sessionToken, disabled, transcribing, stopStream, onTranscribeError, t]);

  const stopRecordingAndTranscribe = useCallback(async () => {
    const rec = mediaRecorderRef.current;
    const token = sessionToken;
    if (!rec || !token) return;
    setRecording(false);
    setTranscribing(true);
    await new Promise<void>((resolve) => {
      rec.onstop = () => resolve();
      try {
        rec.stop();
      } catch {
        resolve();
      }
    });
    stopStream();
    mediaRecorderRef.current = null;
    const parts = chunksRef.current;
    chunksRef.current = [];
    const mime = rec.mimeType || "audio/webm";
    const ext = mime.includes("ogg") ? "ogg" : "webm";
    const blob = new Blob(parts, { type: mime });
    try {
      const { text: out } = await widgetApi.transcribe(token, blob, `recording.${ext}`, sttLanguage ?? undefined);
      const trimmed = (out || "").trim();
      if (trimmed) {
        setText((prev) => (prev ? `${prev.trim()} ${trimmed}` : trimmed));
      }
    } catch (e) {
      onTranscribeError?.(e instanceof Error ? e.message : t("transcribeError"));
    } finally {
      setTranscribing(false);
    }
  }, [sessionToken, stopStream, sttLanguage, onTranscribeError, t]);

  const showMic = Boolean(sessionToken);

  return (
    <form
      onSubmit={handleSubmit}
      className={cn(
        "flex gap-2 p-2 border-t bg-background",
        className
      )}
    >
      {showMic && (
        <Button
          type="button"
          variant={recording ? "destructive" : "outline"}
          size="icon"
          className="shrink-0"
          disabled={disabled || transcribing}
          title={recording ? t("stopRecording") : t("recordVoice")}
          aria-label={recording ? t("stopRecording") : t("recordVoice")}
          onClick={() => {
            if (recording) void stopRecordingAndTranscribe();
            else void startRecording();
          }}
        >
          {recording ? <Square className="h-4 w-4 fill-current" /> : <Mic className="h-4 w-4" />}
        </Button>
      )}
      <input
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={transcribing ? t("transcribing") : ph}
        disabled={disabled || transcribing}
        className="flex-1 rounded-lg border border-input bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-ring"
      />
      <Button type="submit" size="sm" disabled={disabled || transcribing || !text.trim()}>
        {submitLabel}
      </Button>
    </form>
  );
}
