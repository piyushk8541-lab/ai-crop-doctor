import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#FAF8F3",
        sage: {
          50: "#F2F6F0",
          100: "#E3ECE0",
          200: "#C5D9C0",
        },
        paddy: {
          50: "#ECFDF3",
          600: "#246B3F",
          700: "#1B4D2E",
          800: "#143A22",
          900: "#0D2717",
        },
        harvest: {
          50: "#FFFBEB",
          100: "#FEF3C7",
          500: "#D97706",
          600: "#B45309",
          700: "#92400E",
        },
        earth: {
          100: "#F3EFE6",
          200: "#E6E0D3",
          300: "#D2C9B6",
          600: "#6B6254",
          800: "#363026",
        },
      },
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Noto Sans Devanagari",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "sans-serif",
        ],
      },
      boxShadow: {
        card: "0 1px 2px rgba(20, 42, 27, 0.05), 0 6px 20px rgba(20, 42, 27, 0.04)",
      },
    },
  },
  plugins: [],
};

export default config;
