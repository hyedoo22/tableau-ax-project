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
        // Tableau brand blue - can be used for accents
        tableau: {
          blue: "#1f77b4",
          orange: "#ff7f0e",
        },
      },
    },
  },
  plugins: [],
};

export default config;
