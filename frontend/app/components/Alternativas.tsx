"use client";
import type { ReactNode } from "react";
import { CheckCircle2, Scissors, XCircle } from "lucide-react";

// Alternativas estilo QConcursos (pedido do John, v17.14l):
// - tesourinha na margem ESQUERDA da alternativa (como no QConcursos):
//   no desktop só aparece no hover da linha; no toque fica discreta.
//   Corta/risca a alternativa (clicar de novo desfaz). Fica fora do card
//   para não distorcer o formato original da questão;
// - clicar na alternativa só MARCA (seleciona) — não responde. Assim dá
//   para grifar/destacar palavra na alternativa sem responder sem querer:
//   com texto selecionado, o clique nem marca;
// - a resposta só vale no botão "Confirmar resposta" (BotaoConfirmar).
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
  return <div className="ml-9 mt-5 max-w-[72ch] space-y-2.5">
    {letras.map((letra) => {
      const cortada = cortadas.includes(letra);
      const isMarcada = marcada === letra;
      const isRight = !!resultado && resultado.gabarito === letra;
      const isMine = !!resultado && resultado.resposta === letra;
      let style = "border-slate-200 bg-white hover:border-violet-400 hover:bg-violet-50";
      if (resultado) {
        style = isRight ? "border-green-600 bg-green-50 text-green-950"
          : isMine ? "border-red-600 bg-red-50 text-red-950"
          : "border-slate-200 bg-white text-slate-600";
      } else if (isMarcada) {
        style = "border-violet-600 bg-violet-100 text-slate-900 ring-1 ring-violet-600";
      }
      if (cortada && !resultado) style = "border-slate-200 bg-slate-50 text-slate-400";
      return <div key={letra} className="group relative">
        <button type="button" data-anotacao-ancora={ancora?.(letra)}
          aria-pressed={isMarcada}
          aria-label={cortada ? `Alternativa ${letra} cortada. Toque para desfazer o corte` : `Marcar alternativa ${letra}`}
          disabled={bloqueado}
          onClick={() => {
            if (temTextoSelecionado()) return; // grifando palavra: não marca
            if (cortada) { onCortar(letra); return; } // restaura, sem marcar
            onMarcar(letra);
          }}
          className={`flex min-w-0 flex-1 items-start gap-3 rounded-xl border px-4 py-3 text-left transition ${style} disabled:cursor-default`}>
          <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-sm font-bold ${!resultado && isMarcada ? "bg-violet-600 text-white" : "border border-current/20"}`}>{letra}</span>
          <span className={`min-w-0 pt-1 text-sm leading-6 ${cortada ? "line-through decoration-2" : ""}`}>{renderTexto(letra)}</span>
          {resultado && isRight && <span className="ml-auto mt-1 flex shrink-0 items-center gap-1 text-[11px] font-bold text-green-700"><CheckCircle2 size={16} /> Gabarito</span>}
          {resultado && isMine && !isRight && <span className="ml-auto mt-1 flex shrink-0 items-center gap-1 text-[11px] font-bold text-red-700"><XCircle size={16} /> Sua resposta</span>}
        </button>
        {!bloqueado && <button type="button"
          aria-pressed={cortada}
          aria-label={cortada ? `Desfazer corte da alternativa ${letra}` : `Cortar alternativa ${letra}`}
          title={cortada ? "Desfazer corte" : "Cortar alternativa"}
          onClick={() => onCortar(letra)}
          className={`absolute -left-9 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-full transition focus-visible:opacity-100 ${cortada
            ? "text-red-600 opacity-100"
            : "text-slate-400 opacity-0 hover:bg-red-50 hover:text-red-500 [@media(hover:hover)]:group-hover:opacity-100 [@media(hover:none)]:opacity-40"}`}>
          <Scissors size={17} />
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
  return <div className="ml-9 mt-4 flex max-w-[72ch] flex-wrap items-center gap-3">
    <button type="button" disabled={!marcada} onClick={onConfirmar}
      className="min-h-[48px] flex-1 rounded-xl bg-violet-600 px-6 text-base font-bold text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 sm:flex-none sm:min-w-[240px]">
      {rotulo || (marcada ? `Confirmar resposta ${marcada}` : "Confirmar resposta")}
    </button>
    <span className="text-xs text-slate-500">
      {marcada
        ? "Confira e confirme — só aí a resposta vale."
        : "Marque uma alternativa (ou corte as que descartar na tesourinha) e confirme."}
    </span>
  </div>;
}
