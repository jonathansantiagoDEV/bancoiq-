import "./globals.css";
import RegistrarOffline from "./components/RegistrarOffline";
import FocoModais from "./components/FocoModais";
import RevelaRolagem from "./components/RevelaRolagem";
import TransicaoPaginas from "./components/TransicaoPaginas";
export const metadata = { title: "Editalize — qualquer concurso, um dia de cada vez", description: "Editalize: monte seu edital e estude com questões comentadas, lei seca, revisões e simulados para qualquer concurso. Grátis no acesso atual, sem plano.", manifest: "/manifest.webmanifest", appleWebApp: { capable: true, title: "Editalize", statusBarStyle: "black-translucent" }, icons: { icon: "/icon.svg", apple: "/icon.svg" } };
export const viewport = { width: "device-width", initialScale: 1, themeColor: "#6d28d9" };
// Aplica o tema salvo ANTES da primeira pintura (sem flash de tema errado):
// preferência no aparelho (claro|escuro|automatico); automático segue o sistema.
const temaScript = `(function(){try{var u=null;try{u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null")}catch(e){}var dono=(localStorage.getItem("bancoiq_token")&&u&&u.id)?"user:"+u.id:"aluno:"+(localStorage.getItem("bancoiq_aluno")||"visitante");var p=localStorage.getItem("bancoiq_tema_"+dono);if(p===null){var legado=localStorage.getItem("bancoiq_tema");if(legado!==null&&(dono.indexOf("user:")!==0||localStorage.getItem("bancoiq_estado_meta_v1_"+dono)))p=legado;}p=p||"automatico";var escuro=p==="escuro"||(p!=="claro"&&window.matchMedia("(prefers-color-scheme: dark)").matches);var h=document.documentElement;h.classList.toggle("dark",escuro);h.dataset.tema=p;h.style.colorScheme=escuro?"dark":"light";h.style.background=escuro?"#0d0a18":"#f6f7f9";}catch(e){}})();`;
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="pt-BR" suppressHydrationWarning><head><script dangerouslySetInnerHTML={{ __html: temaScript }} /></head><body>{children}<RegistrarOffline/><FocoModais/><RevelaRolagem/><TransicaoPaginas/></body></html>;
}
