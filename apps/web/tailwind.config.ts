import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "media",
  theme: {
    extend: {
      colors: {
        // Shell & Surfaces (Dark-first)
        shell: {
          bg: "#0a0d13",
        },
        surface: {
          base: "#11161f",
          elevated: "#181f2a",
          document: "#f2efe8",
          "document-dark": "#2a261f",
        },
        // Text hierarchy
        text: {
          primary: "#e9edf4",
          secondary: "#a5adb8",
          muted: "#6b7280",
          "on-document": "#2d281e",
        },
        // Borders
        border: {
          subtle: "#2a303e",
          DEFAULT: "#343e4e",
        },
        // Accent & Semantic
        accent: {
          DEFAULT: "#38bdf8",
          muted: "#2a9bd8",
        },
        semantic: {
          fact: "#38bdf8",
          evidence: "#b8a43a",
          statute: "#34d399",
          precedent: "#a855f7",
          analysis: "#60a5fa",
          missing: "#fbbf24",
          contradiction: "#f87171",
          uncertainty: "#fcd34d",
        },
        error: "#ef4444",
        success: "#22c55e",
      },
      fontFamily: {
        display: ["var(--font-crimson)", "Georgia", "serif"],
        sans: ["var(--font-geist)", "system-ui", "sans-serif"],
        mono: ["var(--font-geist-mono)", "ui-monospace", "monospace"],
      },
      fontSize: {
        "display": ["clamp(2.5rem, 5vw, 4rem)", { lineHeight: "1.1", letterSpacing: "-0.02em" }],
        "h1": ["clamp(1.75rem, 3vw, 2.25rem)", { lineHeight: "1.2", letterSpacing: "-0.01em" }],
        "h2": ["1.25rem", { lineHeight: "1.3" }],
        "body": ["1rem", { lineHeight: "1.6" }],
        "body-sm": ["0.9375rem", { lineHeight: "1.6" }],
        "small": ["0.8125rem", { lineHeight: "1.5" }],
        "micro": ["0.6875rem", { lineHeight: "1.4", letterSpacing: "0.12em" }],
      },
      spacing: {
        "1": "4px",
        "2": "8px",
        "3": "12px",
        "4": "16px",
        "5": "20px",
        "6": "24px",
        "8": "32px",
        "10": "40px",
        "12": "48px",
        "16": "64px",
      },
      borderRadius: {
        "base": "12px",
        "sm": "8px",
        "full": "9999px",
      },
      boxShadow: {
        "level-1": "0 1px 3px rgba(0,0,0,0.3)",
        "level-2": "0 8px 30px rgba(0,0,0,0.4)",
        "level-3": "0 20px 50px rgba(0,0,0,0.5)",
      },
      maxWidth: {
        "prose": "70ch",
        "prose-wide": "85ch",
      },
      transitionDuration: {
        "fast": "150ms",
        "normal": "200ms",
        "slow": "300ms",
      },
      transitionTimingFunction: {
        "ease-out-quart": "cubic-bezier(0.16, 1, 0.3, 1)",
      },
    },
  },
  plugins: [],
} satisfies Config;