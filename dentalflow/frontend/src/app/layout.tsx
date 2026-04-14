import "./globals.css";
import Script from "next/script";
import { routing } from "@/i18n/routing";
import { QueryProvider } from "./providers/QueryProvider";
import { Toaster } from "sonner";

const themeInitScript = `
(function(){
  try {
    var raw = localStorage.getItem("dentalflow-theme");
    if (!raw) return;
    var j = JSON.parse(raw);
    var theme = j.state && j.state.theme;
    if (!theme) return;
    var dark = theme === "dark" || (theme !== "light" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.classList.toggle("dark", dark);
  } catch (e) {}
})();
`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang={routing.defaultLocale} suppressHydrationWarning>
      <body className="antialiased min-h-screen bg-background text-foreground">
        <Script id="dentalflow-theme-init" strategy="beforeInteractive">
          {themeInitScript}
        </Script>
        <QueryProvider>{children}</QueryProvider>
        <Toaster richColors position="top-right" />
      </body>
    </html>
  );
}
