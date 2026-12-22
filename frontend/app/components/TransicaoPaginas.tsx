"use client";

import { useEffect } from "react";

// Transicao premium entre as paginas dos topicos do menu (pedido do
// John): usa a View Transitions API do navegador (crossfade + slide
// curto + blur leve, direcao conforme a ordem do menu) e, onde ela
// nao existe, anima a entrada do conteudo com WAAPI. Nao intercepta
// clique nem muda rota: so escuta a troca de hash que o app ja faz,
// entao nenhuma funcao muda. Sem efeito com prefers-reduced-motion.
const ORDEM = [
  "hoje", "questoes", "disciplinas", "acervo", "importar",
  "edital-verticalizado", "provas", "simulados", "revisoes",
  "cartoes", "erros", "objetivos", "planejamento", "estatisticas",
  "sessoes", "mural", "estante", "vespera",
];

function rotaAtual() {
  const bruto = window.location.hash.replace(/^#\/?/, "");
  return bruto.split(/[/?]/)[0] || "hoje";
}

export default function TransicaoPaginas() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    let anterior = rotaAtual();
    let rodando = false;

    const entrarSuave = (direcao: number) => {
      const conteudo = document.querySelector<HTMLElement>(
        "main.app-shell > .conteudo-app",
      );
      if (!conteudo || typeof conteudo.animate !== "function") return;
      conteudo.animate(
        [
          { opacity: 0, transform: `translateX(${direcao * 22}px) translateY(10px) scale(.996)`, filter: "blur(6px)" },
          { opacity: 1, transform: "none", filter: "blur(0)" },
        ],
        { duration: 420, easing: "cubic-bezier(.22,1,.36,1)" },
      );
    };

    const aoTrocar = () => {
      const nova = rotaAtual();
      if (nova === anterior) return;
      const iAntes = ORDEM.indexOf(anterior);
      const iNova = ORDEM.indexOf(nova);
      const direcao = iAntes >= 0 && iNova >= 0 && iNova < iAntes ? -1 : 1;
      anterior = nova;
      // So dentro do app (menu de topicos); landing fica como esta.
      if (!document.querySelector("main.app-shell")) return;
      document.documentElement.dataset.transicao =
        direcao < 0 ? "tras" : "frente";

      const doc = document as Document & {
        startViewTransition?: (cb: () => Promise<void>) => { finished: Promise<void> };
      };
      if (typeof doc.startViewTransition === "function" && !rodando) {
        rodando = true;
        try {
          const transicao = doc.startViewTransition(
            () =>
              new Promise<void>((resolve) => {
                // Espera o React pintar a pagina nova antes da foto final.
                requestAnimationFrame(() =>
                  requestAnimationFrame(() => window.setTimeout(resolve, 30)),
                );
              }),
          );
          transicao.finished
            .catch(() => undefined)
            .finally(() => { rodando = false; });
          return;
        } catch {
          rodando = false;
        }
      }
      // Navegador sem View Transitions: entrada suave do conteudo.
      requestAnimationFrame(() => entrarSuave(direcao));
    };

    window.addEventListener("hashchange", aoTrocar);
    return () => window.removeEventListener("hashchange", aoTrocar);
  }, []);

  return null;
}
