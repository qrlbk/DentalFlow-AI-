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
            value: [
              "default-src 'self'",
              "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
              "style-src 'self' 'unsafe-inline'",
              "img-src 'self' data: blob: https:",
              "font-src 'self' data:",
              // For LAN/multi-device access we allow http/ws connections to the backend.
              // (Dev-focused: avoid hardcoding localhost-only origins.)
              "connect-src 'self' https: http: ws: wss:",
              // Must be without quotes: otherwise browsers treat it as an invalid source.
              "frame-ancestors *",
            ].join("; "),
          },
        ],
      },
    ];
  },
};

export default nextConfig;
