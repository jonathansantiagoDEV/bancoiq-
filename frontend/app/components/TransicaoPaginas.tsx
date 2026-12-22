"use client";

import { useEffect } from "react";

// Transicao premium entre as paginas dos topicos do menu (pedido do
// John). Correcao v17.21h: a View Transition era chamada no
// hashchange, quando o React ja tinha trocado a pagina - foto antiga
// e nova iguais, efeito invisivel no aparelho dele. Agora a entrada
// da pagina nova e animada direto (WAAPI), perceptivel em qualquer
// navegador. v17.22q (John: "engessada, pesada"): leve de verdade -
// 200ms, fade curto + deslize de 8px na direcao do menu, sem blur,
// sem escala e sem sumir por completo; so opacity/transform, que o
// navegador compoe sem repintar a pagina.
// Nao intercepta clique nem muda rota. Sem efeito com
// prefers-reduced-motion.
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
    let animacao: Animation | null = null;

    const entrar = (direcao: number, tentativa = 0) => {
      const conteudo = document.querySelector<HTMLElement>(
        "main.app-shell .conteudo-interno",
      );
      if (!conteudo) {
        if (tentativa < 10) {
          requestAnimationFrame(() => entrar(direcao, tentativa + 1));
        }
        return;
      }
      if (typeof conteudo.animate !== "function") return;
      animacao?.cancel();
      animacao = conteudo.animate(
        [
          {
            opacity: 0.35,
            transform: `translateX(${direcao * 8}px)`,
          },
          { opacity: 1, transform: "none" },
        ],
        { duration: 200, easing: "cubic-bezier(.22,1,.36,1)" },
      );
    };

    const aoTrocar = () => {
      const nova = rotaAtual();
      if (nova === anterior) return;
      const iAntes = ORDEM.indexOf(anterior);
      const iNova = ORDEM.indexOf(nova);
      const direcao = iAntes >= 0 && iNova >= 0 && iNova < iAntes ? -1 : 1;
      anterior = nova;
      if (!document.querySelector("main.app-shell")) return;
      requestAnimationFrame(() => entrar(direcao));
    };

    // O menu usa history.pushState (nao dispara hashchange): observa
    // pushState/replaceState preservando o comportamento original.
    const pushOriginal = window.history.pushState.bind(window.history);
    const replaceOriginal = window.history.replaceState.bind(window.history);
    window.history.pushState = (...args: Parameters<History["pushState"]>) => {
      pushOriginal(...args);
      aoTrocar();
    };
    window.history.replaceState = (
      ...args: Parameters<History["replaceState"]>
    ) => {
      replaceOriginal(...args);
      aoTrocar();
    };
    window.addEventListener("hashchange", aoTrocar);
    window.addEventListener("popstate", aoTrocar);
    return () => {
      window.history.pushState = pushOriginal;
      window.history.replaceState = replaceOriginal;
      window.removeEventListener("hashchange", aoTrocar);
      window.removeEventListener("popstate", aoTrocar);
    };
  }, []);

  return null;
}
