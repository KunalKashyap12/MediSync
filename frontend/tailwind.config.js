/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--ms-canvas)",
        surface: "var(--ms-surface)",
        line: "var(--ms-line)",
        ink: "var(--ms-ink)",
        muted: "var(--ms-muted)",
        forest: {
          DEFAULT: "var(--ms-forest)",
          hover: "var(--ms-forest-hover)",
          light: "var(--ms-forest-light)",
        },
        "on-forest": "var(--ms-on-forest)",
        "forest-text": "var(--ms-forest-text)",
        lime: {
          DEFAULT: "var(--ms-lime)",
          hover: "var(--ms-lime-hover)",
          soft: "var(--ms-lime-soft)",
        },
        "mint-soft": "var(--ms-mint-soft)",
        "sky-soft": "var(--ms-sky-soft)",
        "peach-soft": "var(--ms-peach-soft)",
        critical: {
          DEFAULT: "var(--ms-critical-text)",
          bg: "var(--ms-critical-bg)",
        },
        high: {
          DEFAULT: "var(--ms-high-text)",
          bg: "var(--ms-high-bg)",
        },
        watch: {
          DEFAULT: "var(--ms-watch-text)",
          bg: "var(--ms-watch-bg)",
          solid: "var(--ms-watch-text)",
        },
        safe: {
          DEFAULT: "var(--ms-safe-text)",
          bg: "var(--ms-safe-bg)",
        },
        backdrop: "var(--ms-backdrop)",

        /* Transition aliases during D0 -> D3 */
        paper: "var(--ms-surface)",
        bg: "var(--ms-canvas)",
        border: "var(--ms-line)",
        petrol: {
          DEFAULT: "var(--ms-forest)",
          hover: "var(--ms-forest-hover)",
          soft: "var(--ms-mint-soft)",
        },
        "on-petrol": "var(--ms-on-forest)",
        accent: {
          DEFAULT: "var(--ms-forest)",
          hover: "var(--ms-forest-hover)",
          soft: "var(--ms-mint-soft)",
        },
        "on-accent": "var(--ms-on-forest)",
        info: {
          DEFAULT: "var(--ms-watch-text)",
          bg: "var(--ms-watch-bg)",
        },
      },
      borderRadius: {
        hero: "32px",
        card: "24px",
        float: "16px",
        control: "14px",
        pill: "9999px",
        capsule: "9999px",
      },
      boxShadow: {
        float: "var(--ms-shadow-float)",
        popover: "var(--ms-shadow-float)",
      },
      fontFamily: {
        display: ["'Plus Jakarta Sans Variable'", "system-ui", "sans-serif"],
        sans: ["'Manrope Variable'", "system-ui", "sans-serif"],
      },
      fontSize: {
        hero: ["3rem", { lineHeight: "1.08", letterSpacing: "-0.03em", fontWeight: "700" }],
        "page-title": ["2rem", { lineHeight: "1.08", letterSpacing: "-0.03em", fontWeight: "700" }],
        section: ["1.5rem", { lineHeight: "1.12", letterSpacing: "-0.025em", fontWeight: "700" }],
        "card-title": ["1.125rem", { lineHeight: "1.25", letterSpacing: "-0.02em", fontWeight: "700" }],
        body: ["1rem", { lineHeight: "1.5" }],
        secondary: ["0.9375rem", { lineHeight: "1.5" }],
        minimum: ["0.875rem", { lineHeight: "1.5" }],
        kpi: ["2rem", { lineHeight: "1.08", letterSpacing: "-0.03em", fontWeight: "700" }],

        /* Transition aliases mapped to the same scale */
        caption: ["0.875rem", { lineHeight: "1.5" }],
        h1: ["2rem", { lineHeight: "1.08", letterSpacing: "-0.03em", fontWeight: "700" }],
        h2: ["1.5rem", { lineHeight: "1.12", letterSpacing: "-0.025em", fontWeight: "700" }],
        h3: ["1.125rem", { lineHeight: "1.25", letterSpacing: "-0.02em", fontWeight: "700" }],
      },
    },
  },
  plugins: [],
};
