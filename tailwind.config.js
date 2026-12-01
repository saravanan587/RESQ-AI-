/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#070d19",
          900: "#0b1426",
          800: "#111e38",
          700: "#1a2d4f",
          600: "#263f6b",
        },
        emergency: {
          red: "#ef4444",
          orange: "#f97316",
          yellow: "#eab308",
          green: "#22c55e",
          cyan: "#06b6d4",
        },
      },
    },
  },
  plugins: [],
};
