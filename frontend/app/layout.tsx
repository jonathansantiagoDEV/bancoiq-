import "./globals.css";
import RegistrarOffline from "./components/RegistrarOffline";
import FocoModais from "./components/FocoModais";
import RevelaRolagem from "./components/RevelaRolagem";
import TransicaoPaginas from "./components/TransicaoPaginas";
export const metadata = { title: "Editalize — qualquer concurso, um dia de cada vez", description: "Editalize: monte seu edital e estude com questões comentadas, lei seca, revisões e simulados para qualquer concurso. Grátis no acesso atual, sem plano.", manifest: "/manifest.webmanifest", appleWebApp: { capable: true, title: "Editalize", statusBarStyle: "black-translucent" }, icons: { icon: [{ url: "/icon.svg?v=logo20261224", type: "image/svg+xml" }, { url: "/icon?v=logo20261224", sizes: "512x512", type: "image/png" }], apple: [{ url: "/apple-icon?v=logo20261224", sizes: "180x180", type: "image/png" }] } };
export const viewport = { width: "device-width", initialScale: 1, themeColor: "#6d28d9" };
// Aplica tema e menu lateral salvos ANTES da primeira pintura (sem flash):
// preferência no aparelho (claro|escuro|automatico); automático segue o sistema.
const temaScript = `(function(){try{var u=null;try{u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null")}catch(e){}var dono=(localStorage.getItem("bancoiq_token")&&u&&u.id)?"user:"+u.id:"aluno:"+(localStorage.getItem("bancoiq_aluno")||"visitante");var p=localStorage.getItem("bancoiq_tema_"+dono);if(p===null){var legado=localStorage.getItem("bancoiq_tema");if(legado!==null&&(dono.indexOf("user:")!==0||localStorage.getItem("bancoiq_estado_meta_v1_"+dono)))p=legado;}p=p||"automatico";var escuro=p==="escuro"||(p!=="claro"&&window.matchMedia("(prefers-color-scheme: dark)").matches);var h=document.documentElement;h.classList.toggle("dark",escuro);h.dataset.tema=p;h.style.colorScheme=escuro?"dark":"light";h.style.background=escuro?"#0d0a18":"#f6f7f9";var s=localStorage.getItem("bancoiq_sidebar_recolhida_"+dono);if(s===null){var sl=localStorage.getItem("bancoiq_sidebar_recolhida");if(sl!==null&&(dono.indexOf("user:")!==0||localStorage.getItem("bancoiq_estado_meta_v1_"+dono)))s=sl;}h.dataset.sidebarRecolhida=s==="1"?"1":"0";}catch(e){}})();`;
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="pt-BR" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: temaScript }} /></head><body>{children}<RegistrarOffline/><FocoModais/><RevelaRolagem/><TransicaoPaginas/></body></html>;
}
