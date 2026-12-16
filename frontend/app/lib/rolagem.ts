// Rolagem do app: quem rola é a área de conteúdo (.conteudo-app),
// não a janela — sidebar e rodapé ficam fixos (como a referência).
// Este ajudante volta ao topo da área certa em qualquer aparelho.
export function rolarParaTopo(opcoes?: ScrollToOptions) {
  if (typeof document === "undefined") return;
  const area = document.getElementById("conteudo-app");
  if (area) area.scrollTo({ top: 0, ...opcoes });
  else window.scrollTo({ top: 0, ...opcoes });
}
