import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "var(--background)",
        foreground: "var(--foreground)",
        border: "var(--border)",
        success: "var(--success)",
        warning: "var(--warning)",
        danger: "var(--danger)",
        info: "var(--info)",
        /** Owner /admin panel — warm coffee palette */
        owner: {
          bg: "#ebe3d7",
          surface: "#f3ece4",
          "surface-2": "#faf7f1",
          border: "#d4c4b0",
          text: "#2c241c",
          muted: "#6b5d4f",
          accent: "#7c4f2e",
          "accent-hover": "#6b4226",
          "accent-fg": "#fff8f0",
          ring: "#a67c52",
        },
      },
      borderRadius: {
        xl: "0.875rem",
        "2xl": "1rem",
        "3xl": "1.25rem",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(15, 23, 42, 0.06), 0 4px 12px rgba(15, 23, 42, 0.04)",
      },
    },
  },
  plugins: [],
};
export default config;
