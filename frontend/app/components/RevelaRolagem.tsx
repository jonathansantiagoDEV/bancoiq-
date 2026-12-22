"use client";

import { useEffect } from "react";

// Reveal suave ao rolar para baixo: cards e secoes que nascem abaixo da
// dobra surgem com fade + subida curta quando entram na tela. So marca
// elementos ainda fora da vista (nada some do que ja esta visivel), uma
// unica vez por elemento, e nao roda com prefers-reduced-motion.
export default function RevelaRolagem() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (!("IntersectionObserver" in window)) return;

    const processados = new WeakSet<Element>();
    const observador = new IntersectionObserver(
      (entradas) => {
        for (const entrada of entradas) {
          if (!entrada.isIntersecting) continue;
          const el = entrada.target as HTMLElement;
          el.classList.add("visivel");
          observador.unobserve(el);
          window.setTimeout(() => { el.style.transitionDelay = ""; }, 900);
        }
      },
      { threshold: 0.08, rootMargin: "0px 0px -6% 0px" },
    );

    const seletor = [
      "main section",
      "main article",
      "main .kpi-card",
      "main [class*='rounded-2xl']",
      "main [class*='rounded-3xl']",
    ].join(",");

    let agendado = 0;
    const varrer = () => {
      agendado = 0;
      const alturaVista = window.innerHeight || 800;
      document.querySelectorAll<HTMLElement>(seletor).forEach((el) => {
        if (processados.has(el)) return;
        processados.add(el);
        // Fora: landing (ja tem reveal proprio), leitura da lei, modais,
        // cronometro/bolinha e qualquer coisa fixa ou grudada.
        if (el.closest(".landing, .lei-leitura, [role='dialog'], dialog")) return;
        // Aninhado dentro de quem ja vai revelar: nao revela em dobro.
        if (el.parentElement?.closest(".revela-rolagem")) return;
        if (el.className && typeof el.className === "string" &&
            /cronometro|bola-/.test(el.className)) return;
        const estilo = window.getComputedStyle(el);
        if (estilo.position === "fixed" || estilo.position === "sticky") return;
        const caixa = el.getBoundingClientRect();
        if (caixa.width < 140 || caixa.height < 48) return;
        if (caixa.height > alturaVista * 1.5) return;
        // Ja visivel ou acima da dobra: nao esconde nada.
        if (caixa.top < alturaVista * 0.94) return;
        // Escalonamento leve entre vizinhos, sem atrasar a leitura.
        const irmaos = el.parentElement
          ? Array.from(el.parentElement.children).indexOf(el)
          : 0;
        el.style.transitionDelay = `${Math.min(irmaos, 4) * 45}ms`;
        el.classList.add("revela-rolagem");
        observador.observe(el);
      });
    };
    const agendar = () => {
      if (!agendado) agendado = window.setTimeout(varrer, 120);
    };

    // Teclado: foco nunca cai em cartao ainda invisivel.
    const aoFocar = (evento: FocusEvent) => {
      const alvo = evento.target as HTMLElement | null;
      const cartao = alvo?.closest?.(".revela-rolagem:not(.visivel)") as HTMLElement | null;
      if (!cartao) return;
      cartao.style.transitionDelay = "";
      cartao.classList.add("visivel");
      observador.unobserve(cartao);
    };
    document.addEventListener("focusin", aoFocar);

    // Imprimir: cartão abaixo da dobra ainda invisível não pode sair
    // em branco no papel/PDF — revela tudo antes de imprimir.
    const aoImprimir = () => {
      document.querySelectorAll<HTMLElement>(".revela-rolagem:not(.visivel)").forEach((el) => {
        el.style.transitionDelay = "";
        el.classList.add("visivel");
        observador.unobserve(el);
      });
    };
    window.addEventListener("beforeprint", aoImprimir);

    varrer();
    const mutacoes = new MutationObserver(agendar);
    mutacoes.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("hashchange", agendar);
    return () => {
      mutacoes.disconnect();
      observador.disconnect();
      document.removeEventListener("focusin", aoFocar);
      window.removeEventListener("beforeprint", aoImprimir);
      window.removeEventListener("hashchange", agendar);
      if (agendado) window.clearTimeout(agendado);
    };
  }, []);

  return null;
}
