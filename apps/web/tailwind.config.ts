import type { Config } from "tailwindcss";

export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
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
          muted: "#979184",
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
          success: "#7B9E87", // Sage (supportive/positive)
          warning: "#D4A843", // restrained amber
          error: "#8A3324", // Oxblood (adverse/disputed/error)
          info: "#6BA3C8", // desaturated cool accent
          danger: "#E08A7A", // Error text that stays readable on the dark shell
          mist: "#9CA3AF", // Mist (muted metadata)
          
          // Legacy mapping
          evidence: "#C5A15B", // Brass
          statute: "#7B9E87", // Sage
          precedent: "#6BA3C8",
          analysis: "#6BA3C8",
          missing: "#D4A843",
          contradiction: "#8A3324",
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
