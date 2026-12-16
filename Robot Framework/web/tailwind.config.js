/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "Segoe UI", "system-ui", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
      colors: {
        ink: {
          50: "#f4f7fb",
          100: "#e8eef6",
          200: "#d5deea",
          700: "#334155",
          800: "#1e293b",
          900: "#0f172a",
          950: "#0b1220",
        },
        river: {
          50: "#eef8ff",
          100: "#d9efff",
          500: "#0b7fd6",
          600: "#0b5cab",
          700: "#094a89",
        },
        tide: {
          500: "#0f9d99",
          600: "#0b7f7c",
        },
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.06), 0 8px 24px rgba(15, 23, 42, 0.06)",
        drawer: "0 16px 48px rgba(15, 23, 42, 0.18)",
      },
    },
  },
  plugins: [],
};
