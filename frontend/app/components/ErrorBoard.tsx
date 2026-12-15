"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, NotebookPen, ChevronLeft, Eye, RotateCcw, AlertTriangle } from "lucide-react";
import MapasMentais from "./MapasMentais";
import { RevisaoHoje } from "./Revisao";
import SeloOrigem from "./SeloOrigem";

export type TopicError = { subject: string; topic: string; attempts: number; errors: number; error_rate: number; level: "red" | "yellow" | "green" };
export type ErrorQuestion = { id: number; topic: string; statement: string; source_question_number?: string | null; wrong_count: number; attempts: number; last_correct: boolean; fonte?: string; exam_board?: string; year?: number | null; orgao?: string; nivel?: string };
export type Notebook = { subject: string; total_questions: number; open_questions: number; questions: ErrorQuestion[] };
type ErrorsData = { topics: TopicError[]; notebooks: Notebook[] };

export const LEVELS = {
  red:    { label: "Estudar mais",        rule: "50% ou mais de erro", card: "border-red-300 bg-red-50",       text: "text-red-800",     badge: "bg-red-600 text-white",     bar: "bg-red-500" },
  yellow: { label: "Estudar um pouco menos", rule: "25% a 49% de erro", card: "border-amber-300 bg-amber-50",  text: "text-amber-900",   badge: "bg-amber-500 text-white",   bar: "bg-amber-500" },
  green:  { label: "Apenas revisar",      rule: "menos de 25% de erro", card: "border-emerald-300 bg-emerald-50", text: "text-emerald-900", badge: "bg-emerald-600 text-white", bar: "bg-emerald-500" },
} as const;

type Props = { api: string; authToken?: string; logado?: boolean; disciplinas?: string[]; onEntrar?: () => void; onIrParaMapas?: () => void; onReview: (id: number) => void; onRedo: (ids: number[], title: string) => void };

export default function ErrorBoard({ api, authToken, logado = false, disciplinas = [], onEntrar = () => {}, onIrParaMapas, onReview, onRedo }: Props) {
  const [data, setData] = useState<ErrorsData | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"assuntos" | "cadernos">("assuntos");
  const [openSubject, setOpenSubject] = useState<string | null>(null);
  const [topicFilter, setTopicFilter] = useState<string | null>(null);
  const [onlyOpen, setOnlyOpen] = useState(false);

  const load = useCallback(async () => {
    try { const r = await fetch(`${api}/errors?aluno=${(()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} }); if (!r.ok) throw new Error(); setData(await r.json()); setError(""); }
    catch { setError(`Não foi possível carregar o quadro de erros (${api}).`); }
  }, [api, authToken]);
  useEffect(() => { load(); }, [load]);

  const levelOf = useMemo(() => { const m: Record<string, TopicError["level"]> = {}; data?.topics.forEach(t => { m[t.subject + "||" + t.topic] = t.level; }); return m; }, [data]);
  const card = "min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-5";
  const notebook = data?.notebooks.find(n => n.subject === openSubject) || null;
  const items = notebook ? notebook.questions.filter(q => (!topicFilter || q.topic === topicFilter) && (!onlyOpen || !q.last_correct)) : [];
  const totalErrQ = data?.notebooks.reduce((n, b) => n + b.total_questions, 0) ?? 0;
  const totalOpen = data?.notebooks.reduce((n, b) => n + b.open_questions, 0) ?? 0;
  // Disciplinas dos erros, da que mais erra para a que menos erra: os mapas
  // dessas matérias são sugeridos primeiro na revisão. Caderno aberto vem na frente.
  const disciplinasErro = useMemo(() => {
    const porDisc: Record<string, number> = {};
    data?.topics.forEach(t => { if (t.errors > 0) porDisc[t.subject] = (porDisc[t.subject] || 0) + t.errors; });
    const ordenadas = Object.entries(porDisc).sort((a, b) => b[1] - a[1]).map(([s]) => s);
    return openSubject ? [openSubject, ...ordenadas.filter(s => s !== openSubject)] : ordenadas;
  }, [data, openSubject]);

  return <>
    <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 text-lg font-bold"><AlertTriangle size={20} className="text-red-600" /> Quadro de erros</div>
        <button onClick={load} className="flex items-center gap-1 text-xs text-slate-500 hover:text-blue-600"><RefreshCw size={14} /> Atualizar</button>
      </div>
      <p className="mt-2 text-sm leading-6 text-slate-600">Veja em quais assuntos você mais erra e abra o caderno de erros de cada disciplina. {data && <b>{totalErrQ} questão(ões) com erro, {totalOpen} ainda errada(s) na última tentativa.</b>}</p>
      <div className="mt-4 grid gap-2 sm:grid-cols-3">
        {(Object.keys(LEVELS) as (keyof typeof LEVELS)[]).map(k => <div key={k} className={`rounded-xl border p-3 text-xs ${LEVELS[k].card} ${LEVELS[k].text}`}><span className={`mr-2 inline-block rounded-full px-2 py-0.5 text-[10px] font-bold ${LEVELS[k].badge}`}>{k === "red" ? "VERMELHO" : k === "yellow" ? "AMARELO" : "VERDE"}</span><b>{LEVELS[k].label}</b><div className="mt-1 opacity-80">{LEVELS[k].rule}</div></div>)}
      </div>
    </div>

    {error && <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">{error}</div>}
    {!data && !error && <div className={card}>Carregando…</div>}

    <RevisaoHoje api={api} authToken={authToken} onRevisar={onRedo} />

    <MapasMentais api={api} authToken={authToken} logado={logado} disciplinas={disciplinas}
      onEntrar={onEntrar} variante="revisao" disciplinasErro={disciplinasErro} onIrParaMapas={onIrParaMapas} />

    {data && <div className="flex gap-2">
      {([["assuntos", "Assuntos que mais errei"], ["cadernos", "Cadernos de erros"]] as const).map(([id, label]) =>
        <button key={id} onClick={() => { setTab(id); setOpenSubject(null); setTopicFilter(null); }} className={`rounded-xl px-4 py-2 text-sm font-semibold ${tab === id ? "bg-slate-900 text-white" : "bg-white text-slate-600 shadow-sm hover:bg-slate-50"}`}>{label}</button>)}
    </div>}

    {data && tab === "assuntos" && <div className={card}>
      {data.topics.length === 0 ? <p className="text-sm text-slate-500">Responda questões do seu acervo para o quadro mostrar seus assuntos fortes e fracos.</p> :
        <div className="space-y-3">{data.topics.map(t => { const L = LEVELS[t.level]; return (
          <button key={t.subject + t.topic} onClick={() => { setTab("cadernos"); setOpenSubject(t.subject); setTopicFilter(t.topic); }} disabled={t.errors === 0}
            className={`block w-full rounded-xl border p-4 text-left transition hover:shadow-sm disabled:cursor-default ${L.card}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0"><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{t.subject}</div><div className={`truncate text-sm font-bold ${L.text}`}>{t.topic}</div></div>
              <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${L.badge}`}>{L.label}</span>
            </div>
            <div className="mt-3 flex items-center gap-3"><div className="h-2 flex-1 rounded-full bg-white/80"><div className={`h-2 rounded-full ${L.bar}`} style={{ width: `${t.error_rate}%` }} /></div><div className={`text-sm font-bold ${L.text}`}>{t.error_rate}% de erro</div></div>
            <div className="mt-1 text-xs text-slate-600">{t.errors} erro(s) em {t.attempts} resposta(s){t.errors > 0 ? " · clique para abrir o caderno" : ""}</div>
          </button>); })}</div>}
    </div>}

    {data && tab === "cadernos" && !notebook && <div className={card}>
      {data.notebooks.length === 0 ? <p className="text-sm text-slate-500">Nenhum erro registrado ainda. Quando você errar uma questão, ela entra automaticamente no caderno da disciplina.</p> :
        <div className="grid gap-3 sm:grid-cols-2">{data.notebooks.map(n => <button key={n.subject} onClick={() => { setOpenSubject(n.subject); setTopicFilter(null); }} className="rounded-xl border border-slate-200 p-4 text-left transition hover:border-blue-400 hover:bg-blue-50">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-800"><NotebookPen size={16} className="text-blue-600" /> {n.subject}</div>
          <div className="mt-2 text-xs text-slate-600">{n.total_questions} questão(ões) errada(s)</div>
          <div className="text-xs font-semibold text-red-700">{n.open_questions} ainda errada(s) na última tentativa</div>
        </button>)}</div>}
    </div>}

    {data && tab === "cadernos" && notebook && <div className={card}>
      <button onClick={() => { setOpenSubject(null); setTopicFilter(null); }} className="flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-blue-600"><ChevronLeft size={14} /> Todos os cadernos</button>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <div><div className="flex items-center gap-2 text-lg font-bold"><NotebookPen size={18} className="text-blue-600" /> Caderno de erros · {notebook.subject}</div>
          {topicFilter && <div className="mt-1 text-xs text-slate-600">Assunto: <b>{topicFilter}</b> <button className="ml-2 underline" onClick={() => setTopicFilter(null)}>ver todos</button></div>}</div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-slate-600"><input type="checkbox" checked={onlyOpen} onChange={e => setOnlyOpen(e.target.checked)} /> Só as que ainda erro</label>
          <button disabled={!items.length} onClick={() => onRedo(items.map(i => i.id), `Caderno de erros · ${notebook.subject}`)} className="flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40"><RotateCcw size={15} /> Refazer ({items.length})</button>
        </div>
      </div>
      <div className="mt-4 divide-y divide-slate-100">
        {items.length === 0 && <p className="py-3 text-sm text-slate-500">Nenhuma questão com este filtro.</p>}
        {items.map(q => { const lv = levelOf[notebook.subject + "||" + q.topic] || "red"; const L = LEVELS[lv]; return (
          <div key={q.id} className="flex flex-wrap items-start gap-3 py-3">
            <span className="w-10 shrink-0 text-xs font-bold text-slate-400">#{q.source_question_number || q.id}</span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${L.badge}`}>{L.label}</span><SeloOrigem questao={q} /><span className="truncate text-xs font-semibold text-slate-600">{q.topic}</span></div>
              <div className="mt-1 line-clamp-2 text-sm text-slate-800">{q.statement}</div>
              <div className="mt-1 text-xs text-slate-500">Errou {q.wrong_count}x em {q.attempts} tentativa(s) · {q.last_correct ? <b className="text-emerald-700">acertou na última</b> : <b className="text-red-700">errou na última</b>}</div>
            </div>
            <div className="flex shrink-0 gap-2">
              <button onClick={() => onReview(q.id)} className="flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"><Eye size={14} /> Gabarito</button>
              <button onClick={() => onRedo([q.id], `Questão #${q.source_question_number || q.id}`)} className="flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"><RotateCcw size={14} /> Refazer</button>
            </div>
          </div>); })}
      </div>
    </div>}
  </>;
}
