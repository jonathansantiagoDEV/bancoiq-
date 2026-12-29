"use client";
import { useRef, type KeyboardEvent, type MouseEvent, type ReactNode } from "react";
import { CheckCircle2, Scissors, XCircle } from "lucide-react";

// Alternativas estilo QConcursos (pedido do John, v17.14l/n):
// - tesoura só no hover/foco da alternativa (decisão Jon 22/12 17:02,
//   igual QConcursos; substitui o sempre-visível), alvo >=44px, espaço
//   reservado p/ texto não deslocar; cortada segue visível p/ restaurar,
//   dentro da margem esquerda do card: elimina/risca a alternativa
//   (toque de novo restaura), com selo "eliminada" e aria-pressed;
// - clicar na alternativa só MARCA (seleciona) — não responde. Assim dá
//   para grifar/destacar palavra na alternativa sem responder sem querer:
//   com texto selecionado, o clique nem marca;
// - a resposta só vale no botão "Confirmar resposta" (BotaoConfirmar).
// - alternativas ocupam TODA a largura útil do card (sem faixa vazia à
//   direita); a margem esquerda é só o trilho da tesourinha;
// - duplo clique numa palavra da alternativa seleciona/destaca o texto
//   (barrinha do marcador) e restaura a marcação anterior: não marca,
//   não desmarca, não restaura corte e nunca responde.
// Vale para questões de IA/banco de inéditas, materiais, oficiais e simulado.

export function temTextoSelecionado(): boolean {
  try { return (window.getSelection()?.toString() || "").trim().length > 1; }
  catch { return false; }
}

type Props = {
  letras: string[];
  renderTexto: (letra: string) => ReactNode;
  ancora?: (letra: string) => string;
  /** alternativa marcada (ainda não confirmada) ou a confirmada */
  marcada: string | null;
  onMarcar: (letra: string) => void;
  cortadas: string[];
  onCortar: (letra: string) => void;
  /** depois de confirmar: não marca nem corta mais */
  bloqueado?: boolean;
  /** quando presente, pinta gabarito/resposta (feedback pós-confirmação) */
  resultado?: { gabarito: string | null; resposta: string | null } | null;
};

export function AlternativasQuestao({ letras, renderTexto, ancora, marcada, onMarcar, cortadas, onCortar, bloqueado, resultado }: Props) {
  // Estado antes do 1º clique de um possível duplo clique. Se o 2º clique
  // vier (duplo clique para destacar palavra), desfazemos o efeito do 1º:
  // destacar texto não pode mudar a alternativa marcada/cortada.
  const antesDoClique = useRef<{ letra: string; marcada: string | null; cortada: boolean; em: number; aplicou: boolean } | null>(null);
  const clicar = (letra: string, cortada: boolean) => (e: MouseEvent) => {
    if (bloqueado) return;
    if (e.detail === 1) antesDoClique.current = { letra, marcada, cortada, em: Date.now(), aplicou: false };
    if (e.detail >= 2) return; // 2º clique é seleção de texto, não marcação
    if (temTextoSelecionado()) return; // grifando palavra: não marca
    if (antesDoClique.current) antesDoClique.current.aplicou = true;
    if (cortada) { onCortar(letra); return; } // restaura, sem marcar
    onMarcar(letra);
  };
  const duploClique = (letra: string) => () => {
    const antes = antesDoClique.current;
    antesDoClique.current = null;
    if (bloqueado || !antes || !antes.aplicou || antes.letra !== letra || Date.now() - antes.em > 700) return;
    if (antes.cortada) { onCortar(letra); return; } // 1º clique restaurou: corta de volta
    // onMarcar alterna nos três fluxos (IA, sessão e simulado): chamar com
    // a letra certa devolve exatamente a marcação de antes do duplo clique.
    onMarcar(antes.marcada && antes.marcada !== letra ? antes.marcada : letra);
  };
  const tecla = (letra: string, cortada: boolean) => (e: KeyboardEvent) => {
    if (bloqueado || (e.key !== "Enter" && e.key !== " ")) return;
    e.preventDefault();
    if (cortada) onCortar(letra); else onMarcar(letra);
  };
  return <div className="alternativas-ref mt-3 w-full space-y-2">
    {letras.map((letra) => {
      const cortada = cortadas.includes(letra);
      const isMarcada = marcada === letra;
      const isRight = !!resultado && resultado.gabarito === letra;
      const isMine = !!resultado && resultado.resposta === letra;
      let style = "border-slate-200 bg-white hover:border-violet-400 hover:bg-violet-50";
      if (resultado) {
        style = isRight ? "border-green-700 bg-green-50 text-green-950"
          : isMine ? "border-red-700 bg-red-50 text-red-950"
          : "border-slate-300 bg-white text-slate-800";
      } else if (isMarcada) {
        style = "border-violet-600 bg-violet-100 text-slate-900 ring-1 ring-violet-600";
      }
      if (cortada && !resultado) style = "border-slate-300 bg-slate-50 text-slate-700";
      return <div key={letra} className="group relative">
        <div role="button" data-anotacao-ancora={ancora?.(letra)}
          aria-pressed={isMarcada}
          aria-disabled={bloqueado || undefined}
          title="Clique para marcar · duplo clique numa palavra para destacar sem responder"
          tabIndex={bloqueado ? -1 : 0}
          onClick={clicar(letra, cortada)}
          onDoubleClick={duploClique(letra)}
          onKeyDown={tecla(letra, cortada)}
          className={`flex min-h-[48px] w-full min-w-0 items-center gap-3 rounded-xl border py-2.5 pl-[44px] pr-3.5 text-left transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 ${bloqueado ? "cursor-default" : "cursor-pointer"} ${style}`}>
          <span className="sr-only">{resultado ? `Alternativa ${letra}${isRight ? ", gabarito" : ""}${isMine ? ", sua resposta" : ""}:` : cortada ? `Alternativa ${letra} eliminada, toque para restaurar:` : `Marcar alternativa ${letra}:`}</span>
          <span aria-hidden className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-[13px] font-bold ${!resultado && isMarcada ? "bg-violet-600 text-white" : "border border-current/20"}`}>{letra}</span>
          <span className={`min-w-0 flex-1 cursor-text select-text break-words text-[15px] leading-6 ${cortada ? "line-through decoration-2" : ""}`}>{renderTexto(letra)}</span>
          {cortada && !resultado && <span className="ml-auto shrink-0 rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-bold text-red-700">eliminada</span>}
          {resultado && isRight && <span className="ml-auto flex shrink-0 items-center gap-1 text-[11px] font-bold text-green-700"><CheckCircle2 size={16} strokeWidth={1.8} aria-hidden /> Gabarito</span>}
          {resultado && isMine && !isRight && <span className="ml-auto flex shrink-0 items-center gap-1 text-[11px] font-bold text-red-700"><XCircle size={16} strokeWidth={1.8} aria-hidden /> Sua resposta</span>}
        </div>
        {<button type="button" disabled={!!bloqueado}
          aria-pressed={cortada}
          aria-label={cortada ? `Restaurar alternativa ${letra} eliminada` : `Eliminar alternativa ${letra}`}
          title={bloqueado ? "Tesoura da alternativa (gabarito já confirmado)" : cortada ? "Restaurar alternativa" : "Eliminar alternativa"}
          onClick={() => onCortar(letra)}
          className={`tesoura-alternativa group/tesoura absolute left-0 top-1/2 z-10 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 disabled:cursor-default ${cortada ? "opacity-100" : "opacity-0 group-hover:opacity-100 group-focus-within:opacity-100 focus-visible:opacity-100"}`}>
          <span aria-hidden className={`grid h-8 w-8 place-items-center rounded-full ring-1 transition ${cortada
            ? "bg-red-100 text-red-800 opacity-100 ring-red-400 group-hover/tesoura:bg-red-200 dark:bg-red-900/50 dark:text-red-100"
            : isMarcada
              ? "bg-violet-50 text-violet-800 opacity-100 ring-violet-300 group-hover/tesoura:bg-red-50 group-hover/tesoura:text-red-700 dark:bg-[#2a1e52] dark:text-violet-100 dark:ring-violet-300/60"
               : "bg-violet-50 text-violet-800 opacity-100 ring-violet-200 group-hover/tesoura:bg-red-50 group-hover/tesoura:text-red-700 dark:bg-[#2a1e52] dark:text-violet-100 dark:ring-violet-300/40"}`}>
            <Scissors size={15} strokeWidth={1.8} />
          </span>
        </button>}
      </div>;
    })}
  </div>;
}

export function BotaoConfirmar({ marcada, onConfirmar, rotulo }: {
  marcada: string | null;
  onConfirmar: () => void;
  rotulo?: string;
}) {
  // S-540 (print John 29/12 14:29): botao NUNCA flex-1 aqui. A regra
  // global :where(.flex)>*{min-width:0} + basis 0 ao lado da dica longa
  // espremia o botao p/ ~44px, texto quebrava letra a letra e a barra
  // sticky gigante cobria as alternativas. Botao largura toda no
  // mobile (dica em linha propria), auto no desktop.
  return <div className="confirmar-ref mt-3 flex w-full flex-wrap items-center gap-x-3 gap-y-2">
    <button type="button" disabled={!marcada} onClick={onConfirmar}
      className="min-h-[48px] w-full shrink-0 rounded-xl bg-violet-600 px-5 text-[15px] font-bold text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 sm:w-auto sm:min-w-[240px]">
      {rotulo || (marcada ? `Confirmar resposta ${marcada}` : "Confirmar resposta")}
    </button>
    <span className="text-xs text-slate-500">
      {marcada
        ? "Só vale ao confirmar."
        : "Marque e confirme. Grifo não responde; tesoura elimina."}
    </span>
  </div>;
}
