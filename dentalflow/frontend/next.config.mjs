import createNextIntlPlugin from "next-intl/plugin";

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

const isProd = process.env.NODE_ENV === "production";

/** Origins allowed for fetch/WebSocket to the FastAPI API (not same as Next 'self'). */
function apiConnectOrigins() {
  const raw = (
    process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"
  ).trim();
  try {
    const u = new URL(raw);
    const origin = u.origin;
    const ws =
      u.protocol === "https:"
        ? `wss://${u.host}`
        : `ws://${u.host}`;
    return `${origin} ${ws}`;
  } catch {
    return "http://localhost:8000 ws://localhost:8000 http://127.0.0.1:8000 ws://127.0.0.1:8000";
  }
}

const devCsp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  "font-src 'self' data:",
  "connect-src 'self' https: http: ws: wss:",
  "frame-ancestors *",
].join("; ");

// Next.js emits inline bootstrap/hydration scripts; without 'unsafe-inline' or nonces, login pages break.
// Tightening further requires nonce-based CSP (middleware) — see Next.js docs.
const prodConnectSrc = [
  "'self'",
  "https:",
  "wss:",
  ...apiConnectOrigins().split(/\s+/).filter(Boolean),
].join(" ");

const prodCsp = [
  "default-src 'self'",
  "script-src 'self' 'unsafe-inline'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob: https:",
  "font-src 'self' data:",
  `connect-src ${prodConnectSrc}`,
  "frame-ancestors 'self'",
].join("; ");

/** @type {import('next').NextConfig} */
const nextConfig = {
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains; preload",
          },
          {
            key: "Content-Security-Policy",
            value: isProd ? prodCsp : devCsp,
          },
        ],
      },
    ];
  },
};

export default withNextIntl(nextConfig);
