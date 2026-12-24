"use client";
import { useEffect, useRef } from "react";
import { ChevronDown, type LucideIcon } from "lucide-react";

// S-113 (pedido do Jon, 2026-12-23): rota da landing que se desenha
// conforme a rolagem — linha pontilhada atrás, linha cheia roxa
// crescendo proporcional ao trecho já rolado da seção, marcador na
// ponta e cada passo acendendo quando a ponta alcança.
// Ciclo 21 (Jon 20:42: lenta ao descer): sem setState por quadro —
// a rolagem só escreve transform/opacidade direto no DOM (linha em
// scaleY, marcador em translateY), sem re-render nem layout.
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

const ICONE_BASE = "z-10 grid h-9 w-9 shrink-0 place-items-center rounded-full border transition-colors duration-500 sm:h-11 sm:w-11 ";
const ICONE_ACESO = ICONE_BASE + "border-violet-400 bg-violet-600 text-white";
const ICONE_APAGADO = ICONE_BASE + "border-violet-400/40 bg-[#15151f] text-violet-300";

export default function RotaScroll({ passos }: { passos: readonly PassoRota[] }) {
  const ref = useRef<HTMLDivElement>(null);
  const linhaRef = useRef<HTMLDivElement>(null);
  const marcadorRef = useRef<HTMLSpanElement>(null);
  const srRef = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const raiz = ref.current;
    if (!raiz) return;
    const itens = Array.from(raiz.querySelectorAll<HTMLElement>("[data-passo]"));
    const icones = Array.from(raiz.querySelectorAll<HTMLElement>("[data-passo-icone]"));
    let ultimoPct = -1;
    const aplicar = (progresso: number) => {
      if (linhaRef.current) linhaRef.current.style.transform = `translateX(-0.5px) scaleY(${progresso})`;
      if (marcadorRef.current) {
        const altura = raiz.clientHeight - 48; // 1.5rem topo + 1.5rem base
        marcadorRef.current.style.transform = `translate(-50%, calc(-50% + ${Math.max(0, altura) * progresso}px))`;
      }
      itens.forEach((li, i) => {
        const aceso = passoAceso(progresso, i, passos.length);
        if (li.dataset.aceso !== String(aceso)) {
          li.dataset.aceso = String(aceso);
          li.style.opacity = aceso ? "1" : "0.78";
          if (icones[i]) icones[i].className = aceso ? ICONE_ACESO : ICONE_APAGADO;
        }
      });
      const pct = Math.round(progresso * 100);
      if (srRef.current && pct !== ultimoPct) {
        ultimoPct = pct;
        srRef.current.textContent = `Rota do estudo em ${passos.length} passos, ${pct}% percorrida na rolagem.`;
      }
    };
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      aplicar(1);
      return;
    }
    let agendado = false;
    const medir = () => {
      agendado = false;
      const r = raiz.getBoundingClientRect();
      aplicar(progressoRota(r.top, r.height, window.innerHeight));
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
  }, [passos.length]);

  return <div ref={ref} className="relative mx-auto mt-8 max-w-3xl">
    {/* trilho pontilhado (atrás) + linha cheia que cresce com a rolagem */}
    <div aria-hidden className="absolute bottom-6 left-[17px] top-6 w-0 border-l-2 border-dashed border-violet-400/30 sm:left-[21px]" />
    <div ref={linhaRef} aria-hidden className="absolute bottom-6 left-[17px] top-6 w-[3px] origin-top rounded-full bg-gradient-to-b from-violet-500 to-fuchsia-400 will-change-transform sm:left-[21px]"
      style={{ transform: "translateX(-0.5px) scaleY(0)" }} />
    {/* marcador viajando na ponta da linha */}
    <span ref={marcadorRef} aria-hidden className="absolute left-[17px] top-6 z-10 grid h-7 w-7 place-items-center rounded-full border border-violet-400/60 bg-[#15151f] text-violet-300 will-change-transform sm:left-[21px]"
      style={{ transform: "translate(-50%, -50%)" }}>
      <ChevronDown size={15} strokeWidth={2.25} />
    </span>
    <ol className="relative">
      {passos.map(([titulo, texto, Icon], i) =>
        <li key={titulo} data-passo data-aceso="false" className="relative flex gap-4 py-5 pl-0 transition-opacity duration-500 sm:gap-5"
          style={{ opacity: 0.78 }}>
          <span aria-hidden data-passo-icone className={ICONE_APAGADO}>
            <Icon size={17} strokeWidth={1.75} />
          </span>
          <div className="min-w-0 flex-1 pt-1 sm:pt-2">
            <h3 className="text-[15px] font-bold leading-snug sm:text-base">
              <span className="mr-1.5 text-violet-400">{i + 1}</span>{titulo}
            </h3>
            <p className="mt-1 max-w-xl text-sm leading-6 text-violet-100/70">{texto}</p>
          </div>
        </li>)}
    </ol>
    <span ref={srRef} className="sr-only">Rota do estudo em {passos.length} passos, 0% percorrida na rolagem.</span>
  </div>;
}
