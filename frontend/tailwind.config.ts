import type { Config } from "tailwindcss";

/* Design system Editalize — escala única de tipografia, raios e sombras.
   Tipografia (px/altura de linha): legenda 11.5 · secundário 12.5 ·
   corpo 14 · leitura 15.5 · subtítulo 17 · título de seção 20 ·
   título de página 24→32 · métrica 30 · destaque 36/48/60.
   Ícones (lucide): 14 inline · 16 botão/campo · 18 menu · 20–24 feature.
   Raios: controle 10 · card 16 · card grande 20 · modal 24 · pílula full.
   Espaçamento em grade de 4px (utilitários Tailwind já seguem). */
const config: Config = {
  darkMode: "class",
  content: ["./app/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", '"Segoe UI"', "system-ui", "-apple-system", "Arial", "sans-serif"],
      },
      fontSize: {
        xs: ["0.8125rem", { lineHeight: "1.1875rem" }],   // 13/19 secundário
        sm: ["0.90625rem", { lineHeight: "1.375rem" }],   // 14.5/22 corpo
        base: ["1rem", { lineHeight: "1.5625rem" }],      // 16/25 leitura
        lg: ["1.09375rem", { lineHeight: "1.6875rem" }],  // 17.5/27 subtítulo
        xl: ["1.25rem", { lineHeight: "1.75rem" }],       // 20/28 seção
        "2xl": ["1.5rem", { lineHeight: "2rem" }],        // 24/32
        "3xl": ["1.875rem", { lineHeight: "2.25rem" }],   // 30/36 métrica
        "4xl": ["2.25rem", { lineHeight: "2.5rem" }],     // 36/40
        "5xl": ["3rem", { lineHeight: "1.05" }],          // 48 destaque
        "6xl": ["3.75rem", { lineHeight: "1.02" }],       // 60 hero
      },
      borderRadius: {
        md: "0.625rem",   // 10 controle pequeno
        lg: "0.75rem",    // 12 controle
        xl: "1rem",       // 16 card
        "2xl": "1.25rem", // 20 card grande
        "3xl": "1.5rem",  // 24 modal
      },
      boxShadow: {
        sm: "0 1px 2px rgba(23,16,51,.06), 0 1px 3px rgba(23,16,51,.05)",
        md: "0 4px 14px rgba(23,16,51,.09)",
        lg: "0 10px 28px rgba(23,16,51,.13)",
        xl: "0 18px 44px rgba(23,16,51,.18)",
        "2xl": "0 28px 70px rgba(23,16,51,.24)",
      },
    },
  },
  plugins: [],
};
export default config;
