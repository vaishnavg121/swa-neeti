import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        shell: {
          bg: "#07110F", // Deep forest-black
          "bg-alt": "#091311",
          secondary: "#0E1815",
          "secondary-alt": "#111C18",
        },
        surface: {
          base: "#07110F",
          raised: "#0E1815",
          document: "#F3EFE6", // Warm ivory
          "document-raised": "#E8E0D1",
        },
        text: {
          primary: "#F3EFE6",
          secondary: "#C8C0B0", // Retaining muted text
          muted: "#8A8478",
          "on-document": "#07110F",
          "on-document-muted": "#18352D",
        },
        border: {
          subtle: "#18352D", // Muted green border
          default: "#244D40",
        },
        accent: {
          brass: "#C5A15B",
          "brass-muted": "#B78D43",
          "brass-light": "#DAC187",
        },
        semantic: {
          success: "#10B981", // restrained emerald
          warning: "#F59E0B", // muted amber
          error: "#F43F5E", // restrained rose
          info: "#6BA3C8", // desaturated cool accent
          
          // Legacy mapping
          evidence: "#C5A15B",
          statute: "#10B981",
          precedent: "#6BA3C8",
          analysis: "#6BA3C8",
          missing: "#F59E0B",
          contradiction: "#F43F5E",
          uncertainty: "#F59E0B",
        },
      },
      fontFamily: {
        display: ["var(--font-crimson)", "Georgia", "serif"],
        sans: ["var(--font-geist)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      borderRadius: {
        base: "10px",
        sm: "6px",
        full: "9999px",
      },
      boxShadow: {
        "level-1": "0 1px 3px rgba(0,0,0,0.4)",
        "level-2": "0 8px 30px rgba(0,0,0,0.5)",
        "level-3": "0 20px 50px rgba(0,0,0,0.6)",
      },
    },
  },
  plugins: [],
} satisfies Config;
