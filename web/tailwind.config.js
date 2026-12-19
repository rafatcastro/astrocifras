/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        papel: "#E9ECE6",
        folha: "#F4F6F2",
        tinta: "#18211D",
        apagada: "#56615B",
        linha: "#C9CFC6",
        caneta: "#2B45C4",
        erro: "#B3261E",
      },
      fontFamily: {
        titulo: ['"Bricolage Grotesque Variable"', "system-ui", "sans-serif"],
        corpo: ['"IBM Plex Sans"', "system-ui", "sans-serif"],
        cifra: ['"IBM Plex Mono"', "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
};
