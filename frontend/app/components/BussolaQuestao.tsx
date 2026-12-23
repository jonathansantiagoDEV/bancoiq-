"use client";
/* Funções equivalentes às da A Bússola Draw (pedido do John
   2026-12-23 19:55), identidade Editalize roxo sobre escuro, UI
   mínima funcional no padrão atual — o Mengão refina o visual.
   - atalhos A–E / Certo-Errado / Enter / próxima (letra só marca;
     responder continua no botão Confirmar);
   - borrão de gabarito arrastável, posição guardada por
     questão e por conta (sync estadoConta, sem vazar);
   - captura da questão com traços/notas por cima -> flashcard
     ou caderno de erros (capturas por conta);
   - riscar PDF importado: leitor local do arquivo (nada sobe) com
     a mesma camada de anotações guardada por conta.
   Desenho/marca-texto/borracha vivem na barra Comentários
   (Destaque.tsx), que já guarda traço por questão/conta e já
   cobre a Lei seca. Sem videoaula no Editalize: velocidade de
   vídeo é não aplicável (não inventar). */
import { useEffect, useRef, useState } from "react";
import { Camera, Eye, EyeOff, FileUp, Layers, NotebookPen } from "lucide-react";
import { BarraComentarios, CamadaAnotacoes, capturarSuperficie } from "./Destaque";
import { donoAtual } from "../lib/flashcardsIa";
import {
  acaoTecla, chavePdf, clampBorrao, montarCapturaSvg, montarCardCaptura,
  teclaParaAlternativa,
} from "../lib/bussola";

const lerJson = <T,>(chave: string, padrao: T): T => {
  try { const v = JSON.parse(localStorage.getItem(chave) || "null"); return v ?? padrao; }
  catch { return padrao; }
};
const gravarJson = (chave: string, valor: unknown) => {
  try { localStorage.setItem(chave, JSON.stringify(valor)); } catch {}
};

/* ---------------- atalhos de teclado ---------------- */
export function useAtalhosQuestao(op: {
  ativo: boolean; letras: string[]; textos: Record<string, string>;
  onMarcar: (letra: string) => void; podeMarcar: boolean;
  podeConfirmar: boolean; onConfirmar: () => void;
  podeProxima: boolean; onProxima: () => void; onAnterior?: () => void;
}) {
  const ref = useRef(op); ref.current = op;
  useEffect(() => {
    const aoTeclar = (e: KeyboardEvent) => {
      const o = ref.current;
      if (!o.ativo || e.ctrlKey || e.metaKey || e.altKey || e.repeat) return;
      const alvo = e.target as HTMLElement | null;
      if (alvo?.closest?.("input, textarea, select, [contenteditable='true']")) return;
      if (document.querySelector('[role="dialog"], [aria-modal="true"]')) return;
      const acao = acaoTecla(e.key, o);
      if (acao === "confirmar") { e.preventDefault(); o.onConfirmar(); return; }
      if (acao === "proxima") { e.preventDefault(); o.onProxima(); return; }
      if (acao === "anterior" && o.onAnterior) { e.preventDefault(); o.onAnterior(); return; }
      if (o.podeMarcar) {
        const letra = teclaParaAlternativa(e.key, o.letras, o.textos);
        // letra só marca (nunca confirma); no gabarito não remarca
        if (letra) { e.preventDefault(); o.onMarcar(letra); }
      }
    };
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  }, []);
}

/* Versao componente p/ telas onde a questao vive dentro de bloco
   condicional (simulado, geradas da lei): mesmo hook, sem violar
   regra de hooks. */
export function AtalhosQuestao(op: Parameters<typeof useAtalhosQuestao>[0]) {
  useAtalhosQuestao(op); return null;
}

export function DicaAtalhos() {
  return <p className="mt-2 text-xs leading-5 text-slate-500">
    Atalhos: <b>A–E</b> marca · <b>C/E</b> certo/errado · <b>Enter</b> confirma/avança · <b>→</b> próxima.
    Riscar e grifar nunca respondem — só o Confirmar vale.
  </p>;
}

/* ---------------- borrão de gabarito arrastável ---------------- */
type BorraoPos = { x: number; y: number; ativo: boolean };
export function BorraoGabarito({ questaoId, children }: {
  questaoId: number | string; children: React.ReactNode;
}) {
  const [pos, setPos] = useState<BorraoPos>({ x: 0, y: 0, ativo: false });
  const caixaRef = useRef<HTMLDivElement>(null);
  const arrasto = useRef<{ dx: number; dy: number } | null>(null);
  const chave = () => `bancoiq_borrao_gabarito_${donoAtual()}`;
  const carregar = () => {
    const mapa = lerJson<Record<string, BorraoPos>>(chave(), {});
    const salvo = mapa[String(questaoId)];
    setPos(salvo && Number.isFinite(salvo.x) && Number.isFinite(salvo.y)
      ? salvo : { x: 0, y: 0, ativo: false });
  };
  useEffect(carregar, [questaoId]);
  useEffect(() => {
    const f = (e: Event) => {
      const chaves = (e as CustomEvent).detail?.chaves as string[] | undefined;
      if (!chaves || chaves.includes("bancoiq_borrao_gabarito")) carregar();
    };
    window.addEventListener("bancoiq:estado-sincronizado", f);
    return () => window.removeEventListener("bancoiq:estado-sincronizado", f);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId]);
  const salvar = (nova: BorraoPos) => {
    setPos(nova);
    const mapa = lerJson<Record<string, BorraoPos>>(chave(), {});
    mapa[String(questaoId)] = nova;
    // teto p/ caber no sync da conta (400 KB/item)
    const entradas = Object.entries(mapa).slice(-300);
    gravarJson(chave(), Object.fromEntries(entradas));
  };
  const tamanhoBorrao = () => {
    const caixa = caixaRef.current?.getBoundingClientRect();
    return { w: Math.min(320, Math.max(180, (caixa?.width || 320) * 0.72)), h: 96 };
  };
  const mover = (clientX: number, clientY: number) => {
    const caixa = caixaRef.current?.getBoundingClientRect(); const a = arrasto.current;
    if (!caixa || !a) return;
    const nova = clampBorrao(
      { x: clientX - caixa.left - a.dx, y: clientY - caixa.top - a.dy },
      { w: caixa.width, h: caixa.height }, tamanhoBorrao());
    setPos((p) => ({ ...p, ...nova }));
  };
  const borrao = tamanhoBorrao();
  return <div>
    <div className="mt-3 flex flex-wrap items-center gap-2">
      <button type="button" aria-pressed={pos.ativo}
        onClick={() => salvar({ ...pos, ativo: !pos.ativo })}
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-violet-300 bg-violet-50 px-4 text-[13px] font-bold text-violet-900 transition hover:bg-violet-100 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-100">
        {pos.ativo ? <Eye size={16} strokeWidth={1.8} /> : <EyeOff size={16} strokeWidth={1.8} />}
        {pos.ativo ? "Tirar o borrão do gabarito" : "Esconder gabarito com borrão"}
      </button>
      {pos.ativo && <span className="text-xs text-slate-500">Arraste o borrão para cobrir só o que quiser.</span>}
    </div>
    <div ref={caixaRef} className="relative">
      {children}
      {pos.ativo && <div role="slider" aria-label="Borrão sobre o gabarito (arraste para mover)"
        aria-valuetext={`posição ${Math.round(pos.x)}, ${Math.round(pos.y)}`}
        tabIndex={0}
        onKeyDown={(e) => {
          const passo = e.shiftKey ? 24 : 8;
          const delta = { ArrowLeft: [-passo, 0], ArrowRight: [passo, 0],
            ArrowUp: [0, -passo], ArrowDown: [0, passo] }[e.key];
          if (!delta) return;
          e.preventDefault();
          const caixa = caixaRef.current?.getBoundingClientRect();
          if (!caixa) return;
          salvar({ ...pos, ...clampBorrao(
            { x: pos.x + delta[0], y: pos.y + delta[1] },
            { w: caixa.width, h: caixa.height }, tamanhoBorrao()) });
        }}
        onPointerDown={(e) => {
          e.preventDefault();
          (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
          const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
          arrasto.current = { dx: e.clientX - r.left, dy: e.clientY - r.top };
        }}
        onPointerMove={(e) => { if (arrasto.current) mover(e.clientX, e.clientY); }}
        onPointerUp={() => { if (arrasto.current) { arrasto.current = null; salvar(pos); } }}
        onPointerCancel={() => { arrasto.current = null; }}
        className="absolute z-30 cursor-grab touch-none select-none rounded-2xl border border-violet-400/50 bg-violet-600/25 shadow-lg backdrop-blur-md active:cursor-grabbing"
        style={{ left: pos.x, top: pos.y, width: borrao.w, height: borrao.h,
          backdropFilter: "blur(10px)", WebkitBackdropFilter: "blur(10px)" }}>
        <span className="flex h-full items-center justify-center px-3 text-center text-xs font-bold text-violet-950 dark:text-violet-50">
          Gabarito escondido — arraste
        </span>
      </div>}
    </div>
  </div>;
}

/* ---------------- captura -> flashcard / caderno ---------------- */
export type CapturaEntrada = {
  id: string; questaoId: number; disciplina: string; topico: string;
  enunciado: string; svg: string; criadoEm: string;
};
export function CapturaQuestao(op: {
  questaoId: number; disciplina: string; topico?: string; enunciado: string;
  alternativas: { letra: string; texto: string }[];
  gabarito: string | null; gabaritoTexto: string; comentario: string;
  superficie: string; prefixo: string;
}) {
  const [msg, setMsg] = useState("");
  const capturar = () => capturarSuperficie(op.superficie, op.prefixo);
  const paraFlashcard = () => {
    const { tracos, notas } = capturar();
    const card = montarCardCaptura({ questaoId: op.questaoId, disciplina: op.disciplina,
      enunciado: op.enunciado, alternativas: op.alternativas, gabarito: op.gabarito,
      gabaritoTexto: op.gabaritoTexto, comentario: op.comentario, notas,
      nTracos: tracos.length });
    const dono = donoAtual();
    const chaveCards = `bancoiq_flash_manuais_${dono}`;
    const existentes = lerJson<any[]>(chaveCards, []);
    const jaTinha = existentes.some((c) => c?.id === card.id);
    gravarJson(chaveCards, [...existentes.filter((c) => c?.id !== card.id), card]);
    if (!jaTinha) {
      const chaveAgenda = `bancoiq_flash_agenda_${dono}`;
      const agenda = lerJson<Record<string, { etapa: number; vence: string }>>(chaveAgenda, {});
      const d = new Date();
      agenda[card.id] = { etapa: 0,
        vence: `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}` };
      gravarJson(chaveAgenda, agenda);
    }
    try { window.dispatchEvent(new CustomEvent("bancoiq:estado-sincronizado",
      { detail: { chaves: ["bancoiq_flash_manuais", "bancoiq_flash_agenda"] } })); } catch {}
    setMsg(jaTinha ? "Flashcard da captura atualizado com o raciocínio atual."
      : "Flashcard criado da captura — está em Flashcards, vencendo hoje.");
  };
  const paraCaderno = () => {
    const { tracos, notas, altura } = capturar();
    const svg = montarCapturaSvg({ titulo: `${op.disciplina}${op.topico ? ` · ${op.topico}` : ""}`,
      enunciado: op.enunciado, alternativas: op.alternativas, tracos, notas, altura });
    const dono = donoAtual();
    const chave = `bancoiq_capturas_questao_${dono}`;
    const existentes = lerJson<CapturaEntrada[]>(chave, []);
    const entrada: CapturaEntrada = { id: `captura-q${op.questaoId}`,
      questaoId: op.questaoId, disciplina: op.disciplina, topico: op.topico || "",
      enunciado: op.enunciado, svg: svg.slice(0, 60000),
      criadoEm: new Date().toISOString() };
    let lista = [...existentes.filter((c) => c?.id !== entrada.id), entrada].slice(-40);
    // teto total p/ o sync da conta (400 KB/item): descarta as mais antigas
    while (lista.length > 1 && JSON.stringify(lista).length > 340000) lista = lista.slice(1);
    gravarJson(chave, lista);
    try { window.dispatchEvent(new CustomEvent("bancoiq:estado-sincronizado",
      { detail: { chaves: ["bancoiq_capturas_questao"] } })); } catch {}
    setMsg(`Captura com ${tracos.length} ${tracos.length === 1 ? "traço" : "traços"} e ${notas.length} ${notas.length === 1 ? "nota" : "notas"} guardada no caderno de erros.`);
  };
  const btn = "inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-violet-300 bg-white px-4 text-[13px] font-bold text-violet-900 transition hover:bg-violet-50 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-100";
  return <div className="mt-3">
    <div className="flex flex-wrap items-center gap-2">
      <span className="inline-flex items-center gap-1.5 text-[13px] font-bold text-slate-700 dark:text-slate-200">
        <Camera size={16} strokeWidth={1.8} className="text-violet-600" /> Capturar com meu raciocínio
      </span>
      <button type="button" onClick={paraFlashcard} className={btn}>
        <Layers size={16} strokeWidth={1.8} /> Virar flashcard</button>
      <button type="button" onClick={paraCaderno} className={btn}>
        <NotebookPen size={16} strokeWidth={1.8} /> Guardar no caderno de erros</button>
    </div>
    {msg && <p role="status" className="mt-2 rounded-lg bg-violet-100 px-3 py-2 text-xs font-semibold text-violet-900 dark:bg-violet-900/50 dark:text-violet-100">{msg}</p>}
  </div>;
}

/* ---------------- riscar PDF importado ----------------
   O arquivo fica neste aparelho (object URL local, nada sobe);
   os traços/notas guardam por conta na superfície do arquivo
   (nome+tamanho+modificação) e voltam ao reabrir o mesmo PDF.
   A Lei seca já é riscável no texto oficial (mesma camada). */
export function RiscarPdf() {
  const [arquivo, setArquivo] = useState<{ nome: string; url: string; superficie: string } | null>(null);
  const [pagina, setPagina] = useState(1);
  const inputRef = useRef<HTMLInputElement>(null);
  useEffect(() => () => { if (arquivo) URL.revokeObjectURL(arquivo.url); }, [arquivo]);
  const abrir = (f: File | undefined) => {
    if (!f) return;
    setPagina(1);
    setArquivo({ nome: f.name, url: URL.createObjectURL(f),
      superficie: chavePdf(f.name, f.size, f.lastModified) });
  };
  const superficiePagina = arquivo
    ? arquivo.superficie.replace(":superficie", `:p${pagina}:superficie`) : "";
  return <div className="mt-4 rounded-2xl border border-violet-200 bg-violet-50/60 p-4 dark:border-violet-800 dark:bg-violet-950/40">
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-sm font-extrabold text-slate-900 dark:text-violet-50">Riscar PDF importado</span>
      <button type="button" onClick={() => inputRef.current?.click()}
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-violet-600 px-4 text-[13px] font-bold text-white transition hover:bg-violet-700">
        <FileUp size={16} strokeWidth={1.8} /> Abrir PDF do aparelho</button>
      <input ref={inputRef} type="file" accept="application/pdf,.pdf" className="hidden"
        aria-label="Abrir PDF para riscar"
        onChange={(e) => { abrir(e.target.files?.[0]); e.target.value = ""; }} />
      {arquivo && <>
        <span className="min-w-0 max-w-full truncate text-xs font-semibold text-slate-600 dark:text-violet-200" title={arquivo.nome}>{arquivo.nome}</span>
        <label className="inline-flex min-h-[44px] items-center gap-1.5 text-xs font-bold text-slate-700 dark:text-violet-100">
          Página
          <input type="number" min={1} value={pagina} aria-label="Página do PDF"
            onChange={(e) => setPagina(Math.max(1, Number(e.target.value) || 1))}
            className="h-11 w-20 rounded-xl border border-slate-300 bg-white px-2 text-sm text-slate-900" />
        </label>
        <BarraComentarios superficie={superficiePagina} rotulo={arquivo.nome}
          prefixoBusca={superficiePagina} />
      </>}
    </div>
    <p className="mt-1.5 text-xs leading-5 text-slate-600 dark:text-violet-200/80">
      O PDF não sobe para o servidor. Abra a barra de comentários, escolha caneta/marca-texto e risque por cima;
      os traços ficam guardados na sua conta e voltam ao reabrir o mesmo arquivo, página a página.
    </p>
    {arquivo && <div className="relative mt-3 overflow-hidden rounded-xl border border-slate-300 bg-white">
      <iframe key={`${arquivo.url}-${pagina}`} title={`PDF ${arquivo.nome}, página ${pagina}`}
        src={`${arquivo.url}#page=${pagina}&toolbar=0&navpanes=0`}
        className="block h-[70dvh] w-full" />
      <CamadaAnotacoes superficie={superficiePagina} rotulo={arquivo.nome} />
    </div>}
  </div>;
}
