/** Apple dark-mode system palette. @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#000000",
        group: "#1C1C1E",
        elevated: "#2C2C2E",
        fill: "rgba(118,118,128,0.24)",
        separator: "rgba(84,84,88,0.6)",
        label: "#FFFFFF",
        secondary: "rgba(235,235,245,0.6)",
        tertiary: "rgba(235,235,245,0.3)",
        tint: "#0A84FF",
        sev: {
          critical: "#FF453A",
          high: "#FF9F0A",
          medium: "#FFD60A",
          low: "#64D2FF",
          info: "#8E8E93",
        },
        good: "#30D158",
      },
      fontFamily: {
        sans: ["-apple-system", "BlinkMacSystemFont", '"SF Pro Text"', '"SF Pro Display"', "system-ui", "Inter", "Segoe UI", "Roboto", "sans-serif"],
        mono: ['"SF Mono"', "ui-monospace", "Menlo", "Consolas", "monospace"],
      },
      fontSize: {
        "large-title": ["34px", { lineHeight: "41px", letterSpacing: "0.37px", fontWeight: "700" }],
        "title-1": ["28px", { lineHeight: "34px", letterSpacing: "0.36px", fontWeight: "700" }],
        "title-2": ["22px", { lineHeight: "28px", letterSpacing: "0.35px", fontWeight: "700" }],
        headline: ["17px", { lineHeight: "22px", letterSpacing: "-0.41px", fontWeight: "600" }],
        body: ["17px", { lineHeight: "24px", letterSpacing: "-0.41px" }],
        callout: ["16px", { lineHeight: "21px", letterSpacing: "-0.32px" }],
        subhead: ["15px", { lineHeight: "20px", letterSpacing: "-0.24px" }],
        footnote: ["13px", { lineHeight: "18px", letterSpacing: "-0.08px" }],
      },
      borderRadius: { group: "12px", sheet: "20px" },
    },
  },
  plugins: [],
};
