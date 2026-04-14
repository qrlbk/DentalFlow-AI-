import type { ClientResponse } from "@/lib/api";

export function conversationListTitle(
  client: ClientResponse | undefined,
  clientId: string,
  trSuffix: (args: { suffix: string }) => string
): string {
  if (client) {
    const n = client.full_name?.trim();
    if (n) return n;
    const p = client.phone?.trim();
    if (p) return p;
    const e = client.email?.trim();
    if (e) return e;
  }
  const suffix = clientId.replace(/-/g, "").slice(-6);
  return trSuffix({ suffix });
}

export function formatShortDateTime(iso: string | null, locale: string): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleString(locale, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

/** Короткое время сообщения в треде (часы:минуты). */
export function formatMessageTime(iso: string, locale: string): string {
  try {
    return new Date(iso).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}
