import "./globals.css";
import RegistrarOffline from "./components/RegistrarOffline";
export const metadata = { title: "DPE-PB Questões", description: "Plataforma pessoal de preparação para DPE-PB, com estudo offline", manifest: "/manifest.webmanifest", appleWebApp: { capable: true, title: "BancoIQ", statusBarStyle: "black-translucent" }, icons: { icon: "/icon.svg", apple: "/icon.svg" } };
export const viewport = { themeColor: "#101d35" };
// Aplica o tema salvo ANTES da primeira pintura (sem flash de tema errado):
// preferência no aparelho (claro|escuro|automatico); automático segue o sistema.
const temaScript = `(function(){try{var p=localStorage.getItem("bancoiq_tema")||"automatico";var escuro=p==="escuro"||(p!=="claro"&&window.matchMedia("(prefers-color-scheme: dark)").matches);var h=document.documentElement;h.classList.toggle("dark",escuro);h.dataset.tema=p;h.style.colorScheme=escuro?"dark":"light";h.style.background=escuro?"#0b1220":"#f5f7fb";}catch(e){}})();`;
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="pt-BR" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: temaScript }} /></head><body>{children}<RegistrarOffline/></body></html>;
}
