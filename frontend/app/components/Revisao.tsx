"use client";
import { useCallback, useEffect, useState } from "react";
import { CalendarClock, Play, RefreshCw, TrendingDown } from "lucide-react";
import SeloOrigem from "./SeloOrigem";

// Revisão espaçada + estatísticas por assunto.
// Regra: errou volta em 1 dia; acertou vencida avança 3 -> 7 -> 15 dias;
// acertou no intervalo de 15 dias sai da fila; errou de novo reinicia.

type ItemFila = { id: number; subject: string; topic: string; statement: string; etapa: number;
  intervalo_dias: number; vencimento: string; fonte?: string; nivel?: string;
  exam_board?: string; year?: number | null; orgao?: string };
type Fila = { vencidas: number; total_fila: number; concluidas: number;
  proxima: string | null; questoes: ItemFila[]; intervalos_dias: number[] };
type Assunto = { subject: string; topic: string; attempts: number; correct: number; wrong: number;
  accuracy: number; last_at: string | null; poucos_dados: boolean; question_ids: number[] };
type StatsAssuntos = { attempts: number; correct: number; accuracy: number;
  min_tentativas: number; by_topic: Assunto[];
  by_subject: { subject: string; attempts: number; correct: number; accuracy: number; poucos_dados: boolean }[] };

const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
const fetchComTimeout = (url: string, init: RequestInit = {}, ms = 25000) => {
  const ctrl = new AbortController();
  const t = window.setTimeout(() => ctrl.abort(), ms);
  return fetch(url, { ...init, signal: ctrl.signal }).finally(() => window.clearTimeout(t));
};
const fmtMilhar = (n: number) => n.toLocaleString("pt-BR");
// Nome cru do banco (snake_case, inglês) não vai para a tela.
const nomeExibicao = (v: string) => {
  const limpo = (v || "").replace(/_+/g, " ").replace(/\s+/g, " ").trim()
    .replace(/\bstate court\b/gi, "Tribunal de Justiça")
    .replace(/\bpublic defender('s office)?\b/gi, "Defensoria Pública")
    .replace(/\bstate\b/gi, "Estado")
    .replace(/\bportuguese\b/gi, "Português")
    .replace(/\bmathematics\b/gi, "Matemática")
    .replace(/\benglish\b/gi, "Inglês")
    .replace(/\badministrative law\b/gi, "Direito Administrativo")
    .replace(/\bconstitutional law\b/gi, "Direito Constitucional")
    .replace(/\bcriminal law\b/gi, "Direito Penal")
    .replace(/\bcivil law\b/gi, "Direito Civil");
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "";
};
const fmtPct = (n: number) => {
  const v = Math.min(100, Math.max(0, Number.isFinite(n) ? n : 0));
  return `${v.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
};
const rotuloAssunto = (v: string) =>
  /não classificado|a classificar|sem classifica/i.test(v || "") ? "Assuntos a classificar" : nomeExibicao(v);
const alunoLocal = () => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } };
const dataBR = (iso: string | null) => iso ? new Date(iso).toLocaleDateString("pt-BR") : "";

export function RevisaoHoje({ api, authToken, onRevisar, compacto = false, ocultarAtualizar = false }:
  { api: string; authToken?: string; onRevisar: (ids: number[], title: string) => void; compacto?: boolean; ocultarAtualizar?: boolean }) {
  const [fila, setFila] = useState<Fila | null>(null);
  const [erro, setErro] = useState("");
  const load = useCallback(async () => {
    try {
      const r = await fetchComTimeout(`${api}/revisao/hoje?aluno=${alunoLocal()}`,
        { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setFila(await r.json()); setErro("");
    } catch { setErro("Não foi possível carregar a revisão de hoje."); }
  }, [api, authToken]);
  useEffect(() => { load(); }, [load]);

  if (erro) return <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"><span>{erro}</span><button type="button" onClick={load} className="min-h-[44px] shrink-0 rounded-xl bg-red-600 px-4 text-sm font-bold text-white">Tentar de novo</button></div>;
  if (!fila) return <div className="rounded-2xl border border-slate-200 bg-white p-4" role="status" aria-label="carregando revisão">
    <p className="text-sm font-medium text-slate-600">Carregando a revisão de hoje…</p>
    <div className="mt-2.5 h-3 w-44 max-w-full animate-pulse rounded bg-slate-200" /></div>;

  const vencidas = fila.questoes;
  return <div className="rounded-2xl border border-violet-200 bg-white p-4 sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="flex min-w-0 items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900">
        <CalendarClock size={18} strokeWidth={1.8} className="shrink-0 text-violet-700" /> Revisão de hoje
        {fila.vencidas > 0 && <span className="rounded-full bg-violet-700 px-2.5 py-1 text-xs font-bold text-white">{fmtMilhar(fila.vencidas)} {plural(fila.vencidas,"vencida","vencidas")}</span>}
      </h2>
      {!ocultarAtualizar && <button type="button" onClick={load} aria-label="Atualizar revisão" className="flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-violet-700 hover:bg-violet-50"><RefreshCw size={16} strokeWidth={1.8} /> Atualizar</button>}
    </div>
    <div className="mt-3 grid grid-cols-3 divide-x divide-slate-200 border-y border-slate-200 py-2.5 text-center">
      <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-slate-900">{fmtMilhar(fila.vencidas)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">vencidas</div></div>
      <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-slate-900">{fmtMilhar(fila.total_fila)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">na fila</div></div>
      <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-slate-900">{fmtMilhar(fila.concluidas)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">concluídas</div></div>
    </div>
    {fila.vencidas === 0
      ? <p className="mt-3 text-sm leading-6 text-slate-600">
          {fila.total_fila === 0
            ? <>Nenhuma questão na fila. Quando você errar, ela volta em <b>1, 3, 7 e 15 dias</b> até fixar.</>
            : <>Nada vencido hoje. {fmtMilhar(fila.total_fila)} {plural(fila.total_fila,"questão","questões")} na fila{fila.proxima ? <>, próxima em <b>{dataBR(fila.proxima)}</b></> : ""}.</>}
          {fila.concluidas > 0 && <> Você já concluiu <b>{fmtMilhar(fila.concluidas)}</b> {plural(fila.concluidas,"revisão","revisões")}.</>}
        </p>
      : <>
        <p className="mt-3 text-sm leading-6 text-slate-600">
          {fmtMilhar(fila.vencidas)} {plural(fila.vencidas,"questão que você errou voltou","questões que você errou voltaram")} para revisar hoje
          {fila.total_fila > fila.vencidas ? <> (fila total: {fmtMilhar(fila.total_fila)})</> : ""}.
          Acerto avança: 3 → 7 → 15 dias. Erro volta amanhã.
        </p>
        {!compacto && <div className="mt-2 divide-y divide-slate-100">
          {vencidas.slice(0, 5).map(x => <div key={x.id} className="py-3">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-violet-700">
              <span>{rotuloAssunto(x.subject)}</span>
              <SeloOrigem questao={x} className="normal-case" />
              <span className="rounded-full bg-violet-100 px-2 py-0.5 normal-case">intervalo de {x.intervalo_dias} {plural(x.intervalo_dias,"dia","dias")}</span>
            </div>
            <div className="mt-1 line-clamp-2 break-words text-sm text-slate-800" title={x.statement}>{x.statement}</div>
          </div>)}
          {vencidas.length > 5 && <p className="text-xs text-violet-800">…e mais {fmtMilhar(vencidas.length - 5)} na sessão.</p>}
        </div>}
        <button type="button" onClick={() => onRevisar(vencidas.map(x => x.id), "Revisão de hoje")}
          className="mt-4 flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 sm:w-auto sm:min-w-[220px]">
          <Play size={16} strokeWidth={1.8} /> Revisar agora ({fmtMilhar(fila.vencidas)})
        </button>
      </>}
  </div>;
}

export function EstatisticasAssuntos({ api, authToken, onAssunto }:
  { api: string; authToken?: string; onAssunto: (ids: number[], title: string) => void }) {
  const [fonte, setFonte] = useState("");
  const [nivel, setNivel] = useState("");
  const [dados, setDados] = useState<StatsAssuntos | null>(null);
  const [erro, setErro] = useState("");
  const [mostrarTodos, setMostrarTodos] = useState(false);
  const load = useCallback(async () => {
    try {
      const qs = new URLSearchParams({ aluno: alunoLocal() });
      if (fonte) qs.set("fonte", fonte);
      if (nivel) qs.set("nivel", nivel);
      const r = await fetchComTimeout(`${api}/stats/assuntos?${qs}`,
        { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setDados(await r.json()); setErro("");
    } catch { setErro("Não foi possível carregar as estatísticas por assunto."); }
  }, [api, authToken, fonte, nivel]);
  useEffect(() => { load(); }, [load]);

  const assuntos = dados?.by_topic ?? [];
  const visiveis = mostrarTodos ? assuntos : assuntos.slice(0, 12);
  const cor = (a: Assunto) => a.poucos_dados ? "bg-slate-400" : a.accuracy < 50 ? "bg-red-500" : a.accuracy < 75 ? "bg-amber-500" : "bg-emerald-500";
  const filtroBtn = (ativo: boolean) => `min-h-[44px] rounded-xl border px-3.5 text-[13px] font-bold ${ativo ? "border-violet-700 bg-violet-700 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-violet-50"}`;

  return <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
    <h2 className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900"><TrendingDown size={18} strokeWidth={1.8} className="shrink-0 text-red-600" /> Assuntos mais fracos primeiro</h2>
    <p className="mt-1 text-sm leading-6 text-slate-500">Toque num assunto para treinar só ele. Menos de {fmtMilhar(dados?.min_tentativas ?? 5)} tentativas: “poucos dados”, no fim.</p>
    <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Fonte das questões">
      {([["", "Todas as fontes"], ["oficial_fcc", "Só oficiais FCC"], ["inedita", "Só inéditas"], ["material_john", "Meu material"]] as const)
        .map(([v, label]) => <button type="button" key={v || "todas"} onClick={() => setFonte(v)} aria-pressed={fonte === v} className={filtroBtn(fonte === v)}>{label}</button>)}
    </div>
    <div className="mt-2 flex flex-wrap items-center gap-2" role="group" aria-label="Nível das questões">
      {([["", "Todos os níveis"], ["medio", "Nível médio"], ["superior", "Nível superior"]] as const)
        .map(([v, label]) => <button type="button" key={v || "todos"} onClick={() => setNivel(v)} aria-pressed={nivel === v} className={filtroBtn(nivel === v)}>{label}</button>)}
      <button type="button" onClick={load} aria-label="Atualizar assuntos" className="ml-auto flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-500 hover:bg-violet-50 hover:text-violet-700"><RefreshCw size={16} strokeWidth={1.8} /> Atualizar assuntos</button>
    </div>
    {erro && <div role="alert" className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-red-50 p-3 text-sm text-red-800"><span>{erro}</span><button type="button" onClick={load} className="min-h-[44px] shrink-0 rounded-xl bg-red-600 px-4 text-sm font-bold text-white">Tentar de novo</button></div>}
    {!dados && !erro && <div className="mt-3 space-y-2" role="status" aria-label="carregando estatísticas"><p className="text-sm font-medium text-slate-600">Carregando as estatísticas por assunto…</p>{[0, 1].map(i => <div key={i} className="h-3 animate-pulse rounded bg-slate-200" />)}</div>}
    {dados && assuntos.length === 0 && <p className="mt-4 text-sm text-slate-500">Nenhuma resposta neste filtro ainda. Responda questões para ver seus assuntos fortes e fracos.</p>}
    {dados && assuntos.length > 0 && <>
      <p className="mt-3 text-xs text-slate-500">{fmtMilhar(dados.attempts)} {plural(dados.attempts,"resposta","respostas")} neste recorte · {fmtPct(dados.accuracy)} de acerto</p>
      <div className="mt-1 divide-y divide-slate-100">
        {visiveis.map(a => <button type="button" key={a.subject + "||" + a.topic}
          onClick={() => onAssunto(a.question_ids, `${rotuloAssunto(a.subject)} · ${rotuloAssunto(a.topic)}`)}
          className="block min-h-[44px] w-full px-1 py-3 text-left transition hover:bg-violet-50">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="break-words text-[11px] font-semibold uppercase tracking-wide text-slate-500">{rotuloAssunto(a.subject)}</div>
              <div className="line-clamp-2 break-words text-sm font-bold leading-snug text-slate-800" title={rotuloAssunto(a.topic)}>{rotuloAssunto(a.topic)}</div>
            </div>
            <div className="shrink-0 text-right">
              <div className={`text-base font-extrabold ${a.poucos_dados ? "text-slate-500" : a.accuracy < 50 ? "text-red-700" : a.accuracy < 75 ? "text-amber-700" : "text-emerald-700"}`}>{fmtPct(a.accuracy)}</div>
              <div className="text-[11px] tabular-nums text-slate-500">{fmtMilhar(a.correct)}/{fmtMilhar(a.attempts)} {plural(a.attempts,"acerto","acertos")}</div>
            </div>
          </div>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-label={`Acerto em ${rotuloAssunto(a.topic)}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(Math.min(100, Math.max(0, a.accuracy)))}><div className={`h-2 rounded-full ${cor(a)}`} style={{ width: fmtPct(a.accuracy), minWidth: a.accuracy > 0 ? 6 : 0 }} /></div>
          <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-slate-500">
            {a.poucos_dados && <span className="font-semibold text-slate-600">poucos dados</span>}
            {a.last_at && <span>última vez em {dataBR(a.last_at)}</span>}
            <span>{fmtMilhar(a.question_ids.length)} {plural(a.question_ids.length,"questão","questões")} para treinar · toque para montar sessão</span>
          </div>
        </button>)}
      </div>
      {assuntos.length > 12 && <button type="button" aria-expanded={mostrarTodos} onClick={() => setMostrarTodos(v => !v)}
        className="mt-3 min-h-[44px] w-full rounded-xl border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50">
        {mostrarTodos ? "Mostrar só os 12 mais fracos" : `Ver todos os ${fmtMilhar(assuntos.length)} assuntos`}</button>}
    </>}
  </div>;
}
