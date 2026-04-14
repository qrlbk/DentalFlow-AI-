/**
 * Unofficial WhatsApp Web bridge (Baileys) — for local/testing only.
 * Forwards inbound text to DentalFlow backend; exposes POST /send for AI replies.
 */
import express from "express";
import axios from "axios";
import QRCode from "qrcode";
import pino from "pino";
import makeWASocket, {
  DisconnectReason,
  downloadMediaMessage,
  fetchLatestBaileysVersion,
  useMultiFileAuthState,
} from "@whiskeysockets/baileys";
import * as fs from "node:fs/promises";

const logger = pino({ level: process.env.LOG_LEVEL || "info" });
const app = express();
app.use(express.json({ limit: "1mb" }));

const BACKEND_URL = (process.env.BACKEND_URL || "http://backend:8000").replace(/\/$/, "");
let INBOUND_SECRET = process.env.INBOUND_SECRET || "";
let BRIDGE_API_SECRET = process.env.BRIDGE_API_SECRET || "";
let WA_PHONE_NUMBER_ID = (process.env.WA_PHONE_NUMBER_ID || "").trim();
const WHATSAPP_WEB_TENANT_ID = (process.env.WHATSAPP_WEB_TENANT_ID || "").trim();
const AUTH_ROOT_DIR = process.env.AUTH_DIR || "/data/auth";
let AUTH_DIR = AUTH_ROOT_DIR;

async function loadBridgeConfigFromBackend() {
  const setup = (process.env.WHATSAPP_WEB_BRIDGE_SETUP_TOKEN || "").trim();
  if (!setup) {
    logger.info("WHATSAPP_WEB_BRIDGE_SETUP_TOKEN unset; using INBOUND_SECRET / BRIDGE_API_SECRET / WA_PHONE_NUMBER_ID from env");
    return true;
  }
  if (!WHATSAPP_WEB_TENANT_ID) {
    throw new Error("WHATSAPP_WEB_TENANT_ID is required when WHATSAPP_WEB_BRIDGE_SETUP_TOKEN is set");
  }
  const url = `${BACKEND_URL}/api/v1/integrations/whatsapp-web/bridge-config?tenant_id=${encodeURIComponent(WHATSAPP_WEB_TENANT_ID)}`;
  const r = await axios.get(url, {
    headers: { "X-WhatsApp-Web-Setup": setup },
    timeout: 30000,
    validateStatus: () => true,
  });
  if (r.status < 200 || r.status >= 300) {
    throw new Error(`bridge-config ${r.status}: ${JSON.stringify(r.data)}`);
  }
  const d = r.data || {};
  if (d.inbound_secret) INBOUND_SECRET = String(d.inbound_secret);
  if (d.bridge_secret) BRIDGE_API_SECRET = String(d.bridge_secret);
  if (d.phone_number_id) WA_PHONE_NUMBER_ID = String(d.phone_number_id).trim();
  logger.info(
    { inbound: !!INBOUND_SECRET, bridge: !!BRIDGE_API_SECRET, phone_number_id: WA_PHONE_NUMBER_ID ? "set" : "empty" },
    "loaded bridge config from backend"
  );
  return true;
}

async function ensureBridgeConfig() {
  const setup = (process.env.WHATSAPP_WEB_BRIDGE_SETUP_TOKEN || "").trim();
  if (!setup) return;
  for (;;) {
    try {
      await loadBridgeConfigFromBackend();
      return;
    } catch (e) {
      logger.warn({ err: e.message }, "bridge-config fetch failed, retry in 5s");
      await new Promise((resolve) => setTimeout(resolve, 5000));
    }
  }
}

let sock = null;
let latestQrDataUrl = null;
let connectionOpen = false;

function extractText(m) {
  const msg = m?.message;
  if (!msg) return "";
  if (msg.conversation) return msg.conversation;
  if (msg.extendedTextMessage?.text) return msg.extendedTextMessage.text;
  if (msg.imageMessage?.caption) return msg.imageMessage.caption;
  if (msg.videoMessage?.caption) return msg.videoMessage.caption;
  return "";
}

async function transcribeAudioBuffer(buffer, filename, mimeType) {
  if (!INBOUND_SECRET) {
    throw new Error("INBOUND_SECRET not set");
  }
  const url = `${BACKEND_URL}/api/v1/integrations/whatsapp-web/transcribe`;
  const type = mimeType || "audio/ogg";
  const form = new FormData();
  form.append("audio", new Blob([buffer], { type }), filename || "voice.ogg");
  const r = await fetch(url, {
    method: "POST",
    headers: { "X-WhatsApp-Web-Secret": INBOUND_SECRET },
    body: form,
  });
  if (!r.ok) {
    const detail = await r.text();
    throw new Error(`transcribe ${r.status}: ${detail}`);
  }
  const j = await r.json();
  return String((j && j.text) || "").trim();
}

async function forwardInbound({ waMessageId, fromPhone, text, senderName }) {
  if (!INBOUND_SECRET) {
    logger.warn("INBOUND_SECRET not set; skip forward");
    return;
  }
  if (!WA_PHONE_NUMBER_ID) {
    logger.warn("WA_PHONE_NUMBER_ID not set; skip forward");
    return;
  }
  const url = `${BACKEND_URL}/api/v1/integrations/whatsapp-web/inbound`;
  const r = await axios.post(
    url,
    {
      wa_message_id: waMessageId,
      from_phone: fromPhone,
      text,
      phone_number_id: WA_PHONE_NUMBER_ID,
      sender_name: senderName || null,
    },
    {
      headers: {
        "Content-Type": "application/json",
        "X-WhatsApp-Web-Secret": INBOUND_SECRET,
      },
      timeout: 60000,
    }
  );
  if (r.status < 200 || r.status >= 300) {
    throw new Error(`backend ${r.status}: ${JSON.stringify(r.data)}`);
  }
}

async function startSocket() {
  const { state, saveCreds } = await useMultiFileAuthState(AUTH_DIR);
  const { version } = await fetchLatestBaileysVersion();
  sock = makeWASocket({
    version,
    logger,
    auth: state,
    printQRInTerminal: true,
  });

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", async (update) => {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      try {
        latestQrDataUrl = await QRCode.toDataURL(qr);
      } catch (e) {
        logger.error({ err: e }, "QR generation failed");
        latestQrDataUrl = null;
      }
    }
    if (connection === "close") {
      connectionOpen = false;
      latestQrDataUrl = null;
      const statusCode = lastDisconnect?.error?.output?.statusCode;
      logger.warn({ statusCode }, "connection closed");

      // When loggedOut, Baileys requires a fresh auth state (QR login).
      if (statusCode === DisconnectReason.loggedOut) {
        try {
          // Avoid deleting the root auth directory (it can be locked by Baileys),
          // instead switch to a new auth subdirectory and start QR login again.
          AUTH_DIR = `${AUTH_ROOT_DIR}/session-${Date.now()}`;
          await fs.mkdir(AUTH_DIR, { recursive: true });
          logger.warn({ authDir: AUTH_DIR }, "loggedOut: switched auth dir, restarting socket");
        } catch (e) {
          logger.error({ err: e.message }, "failed to reset auth state");
        }
        setTimeout(() => startSocket().catch((e) => logger.error(e)), 4000);
        return;
      }

      const shouldReconnect = statusCode !== DisconnectReason.loggedOut;
      if (shouldReconnect) {
        setTimeout(() => startSocket().catch((e) => logger.error(e)), 4000);
      }
    } else if (connection === "open") {
      connectionOpen = true;
      latestQrDataUrl = null;
      logger.info("WhatsApp Web connected");
      loadBridgeConfigFromBackend().catch((e) => logger.warn({ err: e.message }, "refresh bridge config after connect failed"));
    }
  });

  sock.ev.on("messages.upsert", async ({ messages, type }) => {
    if (type !== "notify") return;
    for (const m of messages) {
      if (!m?.key || m.key.fromMe) continue;
      const remoteJid = m.key.remoteJid || "";
      if (!remoteJid || remoteJid.endsWith("@g.us")) continue;
      const from = remoteJid.split("@")[0]?.replace(/\D/g, "") || "";
      if (!from) continue;
      let text = extractText(m).trim();
      const audioMsg = m.message?.audioMessage;
      if (!text && audioMsg && sock) {
        try {
          const buffer = await downloadMediaMessage(
            m,
            "buffer",
            {},
            { logger, reuploadRequest: sock.updateMediaMessage },
          );
          const mime = audioMsg.mimetype || "audio/ogg";
          let ext = "ogg";
          if (mime.includes("mpeg")) ext = "mp3";
          else if (mime.includes("wav")) ext = "wav";
          else if (mime.includes("mp4") || mime.includes("m4a")) ext = "m4a";
          text = await transcribeAudioBuffer(Buffer.from(buffer), `voice.${ext}`, mime);
        } catch (e) {
          logger.error({ err: e.message, from }, "voice download/transcribe failed");
        }
      }
      if (!text) continue;
      const waMessageId = m.key.id || `web-${Date.now()}`;
      const senderName = m.pushName || null;
      try {
        await forwardInbound({ waMessageId, fromPhone: from, text, senderName });
        logger.info({ from, len: text.length }, "forwarded inbound");
      } catch (e) {
        logger.error({ err: e.message, from }, "forward inbound failed");
      }
    }
  });
}

app.get("/health", (_req, res) => {
  res.json({ ok: true, open: connectionOpen });
});

app.get("/qr", (_req, res) => {
  if (latestQrDataUrl) {
    res.type("html").send(
      `<!doctype html><html><head><meta charset="utf-8"/><title>WhatsApp Web QR</title></head><body style="font-family:sans-serif;padding:24px"><h1>Сканируйте QR в WhatsApp</h1><p>Статус: ${connectionOpen ? "подключено" : "ожидание QR / подключение…"}</p><img src="${latestQrDataUrl}" alt="QR" width="280" height="280"/><p>Обновите страницу, если QR пропал.</p></body></html>`
    );
  } else {
    res.type("html").send(
      `<!doctype html><html><head><meta charset="utf-8"/></head><body style="font-family:sans-serif;padding:24px"><p>${
        connectionOpen
          ? "Уже подключено — новый QR не нужен."
          : "QR пока нет. Подождите несколько секунд и обновите страницу."
      }</p></body></html>`
    );
  }
});

app.post("/send", async (req, res) => {
  const secret = req.headers["x-bridge-secret"] || "";
  if (!BRIDGE_API_SECRET || secret !== BRIDGE_API_SECRET) {
    return res.status(403).json({ detail: "Forbidden" });
  }
  const to = String(req.body?.to || "").replace(/\D/g, "");
  const text = String(req.body?.text || "");
  if (!to || !text) {
    return res.status(400).json({ detail: "to and text required" });
  }
  if (!sock || !connectionOpen) {
    return res.status(503).json({ detail: "WhatsApp not connected" });
  }
  try {
    const jid = `${to}@s.whatsapp.net`;
    await sock.sendMessage(jid, { text });
    return res.json({ ok: true });
  } catch (e) {
    logger.error({ err: e.message }, "send failed");
    return res.status(500).json({ detail: String(e.message || e) });
  }
});

const port = Number(process.env.PORT || 3001);
app.listen(port, "0.0.0.0", async () => {
  logger.info({ port }, "whatsapp-web-bridge listening");
  try {
    await ensureBridgeConfig();
  } catch (e) {
    logger.error(e);
  }
  startSocket().catch((e) => logger.error(e));
});
