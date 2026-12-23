"use client";
import { useEffect, useRef, useState } from "react";
import { ChevronDown, type LucideIcon } from "lucide-react";

// S-113 (pedido do Jon, 2026-12-23): rota da landing que se desenha
// conforme a rolagem — linha pontilhada atrás, linha cheia roxa
// crescendo proporcional ao trecho já rolado da seção, marcador na
// ponta e cada passo acendendo quando a ponta alcança.
// Performance: listener passivo + rAF (no máximo 1 cálculo por frame).
// prefers-reduced-motion: linha completa e passos acesos, sem animação.

export type PassoRota = readonly [titulo: string, texto: string, Icon: LucideIcon];

// Fração da seção já "percorrida" pela linha de leitura (65% da tela).
export function progressoRota(topoSecao: number, alturaSecao: number, alturaTela: number): number {
  if (alturaSecao <= 0) return 1;
  const percorrido = alturaTela * 0.65 - topoSecao;
  return Math.min(1, Math.max(0, percorrido / alturaSecao));
}

// Passo acende quando a ponta da linha alcança o centro dele.
export function passoAceso(progresso: number, indice: number, total: number): boolean {
  return progresso >= (indice + 0.5) / total;
}

export default function RotaScroll({ passos }: { passos: readonly PassoRota[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const [progresso, setProgresso] = useState(0);

  useEffect(() => {
    const raiz = ref.current;
    if (!raiz) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setProgresso(1);
      return;
    }
    let agendado = false;
    const medir = () => {
      agendado = false;
      const r = raiz.getBoundingClientRect();
      setProgresso(progressoRota(r.top, r.height, window.innerHeight));
    };
    const aoRolar = () => {
      if (!agendado) { agendado = true; window.requestAnimationFrame(medir); }
    };
    medir();
    window.addEventListener("scroll", aoRolar, { passive: true });
    window.addEventListener("resize", aoRolar, { passive: true });
    return () => {
      window.removeEventListener("scroll", aoRolar);
      window.removeEventListener("resize", aoRolar);
    };
  }, []);

  const pct = `${(progresso * 100).toFixed(2)}%`;

  return <div ref={ref} className="relative mx-auto mt-8 max-w-3xl">
    {/* trilho pontilhado (atrás) + linha cheia que cresce com a rolagem */}
    <div aria-hidden className="absolute bottom-6 left-[17px] top-6 w-0 border-l-2 border-dashed border-violet-400/30 sm:left-[21px]" />
    <div aria-hidden className="absolute left-[17px] top-6 w-[3px] -translate-x-[0.5px] rounded-full bg-gradient-to-b from-violet-500 to-fuchsia-400 sm:left-[21px]"
      style={{ height: `calc((100% - 3rem) * ${progresso.toFixed(4)})` }} />
    {/* marcador viajando na ponta da linha */}
    <span aria-hidden className="absolute left-[17px] z-10 grid h-7 w-7 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full border border-violet-400/60 bg-[#15151f] text-violet-300 shadow-[0_0_18px_rgba(139,92,246,.55)] sm:left-[21px]"
      style={{ top: `calc(1.5rem + (100% - 3rem) * ${progresso.toFixed(4)})` }}>
      <ChevronDown size={15} strokeWidth={2.25} />
    </span>
    <ol className="relative">
      {passos.map(([titulo, texto, Icon], i) => {
        const aceso = passoAceso(progresso, i, passos.length);
        return <li key={titulo} className="relative flex gap-4 py-5 pl-0 transition-opacity duration-500 sm:gap-5"
          style={{ opacity: aceso ? 1 : 0.78 }}>
          <span aria-hidden className={`z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full border transition-all duration-500 sm:h-11 sm:w-11 ${
            aceso
              ? "border-violet-400 bg-violet-600 text-white shadow-[0_0_20px_rgba(139,92,246,.55)]"
              : "border-violet-400/40 bg-[#15151f] text-violet-300"}`}>
            <Icon size={17} strokeWidth={1.75} />
          </span>
          <div className="min-w-0 flex-1 pt-1 sm:pt-2">
            <h3 className="text-[15px] font-bold leading-snug sm:text-base">
              <span className="mr-1.5 text-violet-400">{i + 1}</span>{titulo}
            </h3>
            <p className="mt-1 max-w-xl text-sm leading-6 text-violet-100/70">{texto}</p>
          </div>
        </li>;
      })}
    </ol>
    <span className="sr-only">Rota do estudo em {passos.length} passos, {Math.round(progresso * 100)}% percorrida na rolagem.</span>
  </div>;
}
