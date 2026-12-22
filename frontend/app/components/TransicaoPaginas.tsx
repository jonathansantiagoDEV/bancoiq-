"use client";

import { useEffect } from "react";

// Transicao premium entre as paginas dos topicos do menu (pedido do
// John). Correcao v17.21h: a View Transition era chamada no
// hashchange, quando o React ja tinha trocado a pagina - foto antiga
// e nova iguais, efeito invisivel no aparelho dele. Agora a entrada
// da pagina nova e animada direto (WAAPI), perceptivel em qualquer
// navegador: fade + slide na direcao do menu + blur leve, 560ms.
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
            opacity: 0,
            transform: `translateX(${direcao * 42}px) translateY(14px) scale(.99)`,
            filter: "blur(8px)",
          },
          { opacity: 1, transform: "none", filter: "blur(0)" },
        ],
        { duration: 560, easing: "cubic-bezier(.22,1,.36,1)" },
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
      requestAnimationFrame(() =>
        requestAnimationFrame(() => entrar(direcao)),
      );
    };

    window.addEventListener("hashchange", aoTrocar);
    return () => window.removeEventListener("hashchange", aoTrocar);
  }, []);

  return null;
}
