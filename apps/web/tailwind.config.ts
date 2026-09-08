import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        shell: {
          bg: "#0B0B0D",
          "bg-alt": "#0D0E10",
        },
        surface: {
          base: "#111216",
          raised: "#14151A",
          document: "#EAE2D3",
          "document-raised": "#F1EADF",
        },
        text: {
          primary: "#F5F0E8",
          secondary: "#C8C0B0",
          muted: "#8A8478",
          "on-document": "#2B271E",
          "on-document-muted": "#5C5545",
        },
        border: {
          subtle: "#2A2C33",
          default: "#3A3C44",
        },
        accent: {
          brass: "#C8A96B",
          "brass-muted": "#B69255",
          "brass-light": "#D8BF87",
        },
        semantic: {
          success: "#6BAA7A",
          warning: "#D4A843",
          error: "#C05A5A",
          evidence: "#B8A43A",
          statute: "#5A9E6E",
          precedent: "#8B6FAE",
          analysis: "#6BA3C8",
          missing: "#D4A843",
          contradiction: "#C05A5A",
          uncertainty: "#D4A843",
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
