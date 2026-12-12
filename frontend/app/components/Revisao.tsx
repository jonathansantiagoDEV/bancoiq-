"use client";
import { useCallback, useEffect, useState } from "react";
import { CalendarClock, Play, RefreshCw, TrendingDown } from "lucide-react";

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

const alunoLocal = () => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } };
const nivelLabel = (n?: string) => n === "medio" ? "nível médio" : n === "superior" ? "nível superior" : "";
const selo = (x: ItemFila) => x.fonte === "oficial_fcc"
  ? [x.exam_board || "FCC", x.year ? String(x.year) : "", x.orgao || "", nivelLabel(x.nivel)].filter(Boolean).join(" · ")
  : x.fonte === "inedita" ? ["Inédita", nivelLabel(x.nivel)].filter(Boolean).join(" · ") : "";
const dataBR = (iso: string | null) => iso ? new Date(iso).toLocaleDateString("pt-BR") : "";

export function RevisaoHoje({ api, authToken, onRevisar, compacto = false }:
  { api: string; authToken?: string; onRevisar: (ids: number[], title: string) => void; compacto?: boolean }) {
  const [fila, setFila] = useState<Fila | null>(null);
  const [erro, setErro] = useState("");
  const load = useCallback(async () => {
    try {
      const r = await fetch(`${api}/revisao/hoje?aluno=${alunoLocal()}`,
        { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setFila(await r.json()); setErro("");
    } catch { setErro("Não foi possível carregar a revisão de hoje."); }
  }, [api, authToken]);
  useEffect(() => { load(); }, [load]);

  if (erro) return <div className="rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{erro}</div>;
  if (!fila) return <div className="rounded-2xl bg-white p-5 shadow-sm" aria-label="carregando revisão">
    <div className="h-4 w-44 animate-pulse rounded bg-slate-200" /><div className="mt-3 h-4 w-64 animate-pulse rounded bg-slate-200" /></div>;

  const vencidas = fila.questoes;
  return <div className="rounded-2xl border border-violet-200 bg-violet-50 p-4 shadow-sm sm:p-5">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-2 font-bold text-violet-950">
        <CalendarClock size={19} className="text-violet-700" /> Revisão de hoje
        {fila.vencidas > 0 && <span className="rounded-full bg-violet-700 px-2.5 py-0.5 text-xs font-bold text-white">{fila.vencidas} vencida(s)</span>}
      </div>
      <button onClick={load} className="flex items-center gap-1 text-xs text-violet-700 hover:underline"><RefreshCw size={13} /> Atualizar</button>
    </div>
    {fila.vencidas === 0
      ? <p className="mt-2 text-sm leading-6 text-violet-900">
          {fila.total_fila === 0
            ? <>Nenhuma questão na fila. Quando você errar, ela volta em <b>1, 3, 7 e 15 dias</b> até fixar.</>
            : <>Nada vencido hoje. {fila.total_fila} questão(ões) na fila{fila.proxima ? <>, próxima em <b>{dataBR(fila.proxima)}</b></> : ""}.</>}
          {fila.concluidas > 0 && <> Você já concluiu <b>{fila.concluidas}</b> revisão(ões). 🎉</>}
        </p>
      : <>
        <p className="mt-2 text-sm leading-6 text-violet-900">
          {fila.vencidas} questão(ões) que você errou voltaram para revisar hoje
          {fila.total_fila > fila.vencidas ? <> (fila total: {fila.total_fila})</> : ""}.
          Acertar avança o intervalo (3 → 7 → 15 dias); errar reinicia para amanhã.
        </p>
        {!compacto && <div className="mt-3 space-y-2">
          {vencidas.slice(0, 5).map(x => <div key={x.id} className="rounded-xl bg-white/80 p-3">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-violet-700">
              <span>{x.subject}</span>
              {selo(x) && <span className="rounded-full bg-blue-50 px-2 py-0.5 normal-case text-blue-900">{selo(x)}</span>}
              <span className="rounded-full bg-violet-100 px-2 py-0.5 normal-case">intervalo de {x.intervalo_dias} dia(s)</span>
            </div>
            <div className="mt-1 line-clamp-2 text-sm text-slate-800">{x.statement}</div>
          </div>)}
          {vencidas.length > 5 && <p className="text-xs text-violet-800">…e mais {vencidas.length - 5} na sessão.</p>}
        </div>}
        <button onClick={() => onRevisar(vencidas.map(x => x.id), "Revisão de hoje")}
          className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-violet-700 px-5 py-3.5 text-sm font-semibold text-white hover:bg-violet-800 sm:w-auto">
          <Play size={16} /> Revisar agora ({fila.vencidas})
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
      const r = await fetch(`${api}/stats/assuntos?${qs}`,
        { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setDados(await r.json()); setErro("");
    } catch { setErro("Não foi possível carregar as estatísticas por assunto."); }
  }, [api, authToken, fonte, nivel]);
  useEffect(() => { load(); }, [load]);

  const assuntos = dados?.by_topic ?? [];
  const visiveis = mostrarTodos ? assuntos : assuntos.slice(0, 12);
  const cor = (a: Assunto) => a.poucos_dados ? "bg-slate-400" : a.accuracy < 50 ? "bg-red-500" : a.accuracy < 75 ? "bg-amber-500" : "bg-emerald-500";
  const filtroBtn = (ativo: boolean) => `rounded-xl border px-3 py-2 text-xs font-semibold ${ativo ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`;

  return <div className="min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-5">
    <div className="flex items-center gap-2 font-bold"><TrendingDown size={18} className="text-red-600" /> Assuntos mais fracos primeiro</div>
    <p className="mt-1 text-sm leading-6 text-slate-500">Toque num assunto para montar uma sessão só dele. Assuntos com menos de {dados?.min_tentativas ?? 5} tentativas ficam marcados como “poucos dados” e vão para o fim da lista.</p>
    <div className="mt-3 flex flex-wrap items-center gap-2" role="group" aria-label="Fonte das questões">
      {([["", "Todas as fontes"], ["oficial_fcc", "Só oficiais FCC"], ["inedita", "Só inéditas"], ["material_john", "Meu material"]] as const)
        .map(([v, label]) => <button key={v || "todas"} onClick={() => setFonte(v)} aria-pressed={fonte === v} className={filtroBtn(fonte === v)}>{label}</button>)}
    </div>
    <div className="mt-2 flex flex-wrap items-center gap-2" role="group" aria-label="Nível das questões">
      {([["", "Todos os níveis"], ["medio", "Nível médio"], ["superior", "Nível superior"]] as const)
        .map(([v, label]) => <button key={v || "todos"} onClick={() => setNivel(v)} aria-pressed={nivel === v} className={filtroBtn(nivel === v)}>{label}</button>)}
      <button onClick={load} className="ml-auto flex items-center gap-1 text-xs text-slate-500 hover:text-blue-600"><RefreshCw size={13} /> Atualizar</button>
    </div>
    {erro && <p className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-800">{erro}</p>}
    {!dados && !erro && <div className="mt-4 space-y-3" aria-label="carregando">{[0, 1, 2].map(i => <div key={i} className="h-4 animate-pulse rounded bg-slate-200" />)}</div>}
    {dados && assuntos.length === 0 && <p className="mt-4 text-sm text-slate-500">Nenhuma resposta neste filtro ainda. Responda questões para ver seus assuntos fortes e fracos.</p>}
    {dados && assuntos.length > 0 && <>
      <p className="mt-3 text-xs text-slate-500">{dados.attempts} resposta(s) neste recorte · {dados.accuracy}% de acerto</p>
      <div className="mt-3 space-y-2">
        {visiveis.map(a => <button key={a.subject + "||" + a.topic}
          onClick={() => onAssunto(a.question_ids, `${a.subject} · ${a.topic}`)}
          className="block w-full rounded-xl border border-slate-200 p-3 text-left transition hover:border-blue-400 hover:bg-blue-50">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{a.subject}</div>
              <div className="truncate text-sm font-bold text-slate-800">{a.topic}</div>
            </div>
            <div className="shrink-0 text-right">
              <div className={`text-base font-extrabold ${a.poucos_dados ? "text-slate-400" : a.accuracy < 50 ? "text-red-700" : a.accuracy < 75 ? "text-amber-700" : "text-emerald-700"}`}>{a.accuracy}%</div>
              <div className="text-[11px] text-slate-500">{a.correct}/{a.attempts} acertos</div>
            </div>
          </div>
          <div className="mt-2 h-2 rounded-full bg-slate-100"><div className={`h-2 rounded-full ${cor(a)}`} style={{ width: `${a.accuracy}%` }} /></div>
          <div className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-slate-500">
            {a.poucos_dados && <span className="font-semibold text-slate-400">poucos dados</span>}
            {a.last_at && <span>última vez em {dataBR(a.last_at)}</span>}
            <span>{a.question_ids.length} questão(ões) para treinar · toque para montar sessão</span>
          </div>
        </button>)}
      </div>
      {assuntos.length > 12 && <button onClick={() => setMostrarTodos(v => !v)}
        className="mt-3 w-full rounded-xl border border-slate-200 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">
        {mostrarTodos ? "Mostrar só os 12 mais fracos" : `Ver todos os ${assuntos.length} assuntos`}</button>}
    </>}
  </div>;
}
