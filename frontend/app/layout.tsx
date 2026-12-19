import "./globals.css";
import RegistrarOffline from "./components/RegistrarOffline";
export const metadata = { title: "Editalize — DPE-PB · Técnico da Defensoria", description: "Editalize: questões comentadas da FCC, lei seca, revisões e simulados para Técnico da Defensoria da DPE-PB. Tudo grátis, sem plano e sem cadeado.", manifest: "/manifest.webmanifest", appleWebApp: { capable: true, title: "Editalize", statusBarStyle: "black-translucent" }, icons: { icon: "/icon.svg", apple: "/icon.svg" } };
export const viewport = { themeColor: "#6d28d9" };
// Aplica o tema salvo ANTES da primeira pintura (sem flash de tema errado):
// preferência no aparelho (claro|escuro|automatico); automático segue o sistema.
const temaScript = `(function(){try{var p=localStorage.getItem("bancoiq_tema")||"automatico";var escuro=p==="escuro"||(p!=="claro"&&window.matchMedia("(prefers-color-scheme: dark)").matches);var h=document.documentElement;h.classList.toggle("dark",escuro);h.dataset.tema=p;h.style.colorScheme=escuro?"dark":"light";h.style.background=escuro?"#0d0a18":"#f6f7f9";}catch(e){}})();`;
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="pt-BR" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: temaScript }} /></head><body>{children}<RegistrarOffline/></body></html>;
}
