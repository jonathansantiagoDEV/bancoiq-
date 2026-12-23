"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, NotebookPen, ChevronLeft, Eye, RotateCcw, AlertTriangle, X } from "lucide-react";
import MapasMentais from "./MapasMentais";
import { RevisaoHoje } from "./Revisao";
import SeloOrigem from "./SeloOrigem";
import { donoAtual } from "../lib/flashcardsIa";
import type { CapturaEntrada } from "./BussolaQuestao";

export type TopicError = { subject: string; topic: string; attempts: number; errors: number; error_rate: number; level: "red" | "yellow" | "green" };
export type ErrorQuestion = { id: number; topic: string; statement: string; source_question_number?: string | null; wrong_count: number; attempts: number; last_correct: boolean; fonte?: string; exam_board?: string; year?: number | null; orgao?: string; nivel?: string };
export type Notebook = { subject: string; total_questions: number; open_questions: number; questions: ErrorQuestion[] };
type ErrorsData = { topics: TopicError[]; notebooks: Notebook[] };

export const LEVELS = {
  red:    { label: "Estudar mais",        rule: "50% ou mais de erro", card: "border-red-300 bg-red-50",       text: "text-red-800",     badge: "bg-red-600 text-white",     bar: "bg-red-500" },
  yellow: { label: "Estudar um pouco menos", rule: "25% a 49% de erro", card: "border-amber-300 bg-amber-50",  text: "text-amber-900",   badge: "bg-amber-700 text-white",   bar: "bg-amber-500" },
  green:  { label: "Apenas revisar",      rule: "menos de 25% de erro", card: "border-emerald-300 bg-emerald-50", text: "text-emerald-900", badge: "bg-emerald-600 text-white", bar: "bg-emerald-500" },
} as const;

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
type Props = { api: string; authToken?: string; logado?: boolean; disciplinas?: string[]; onEntrar?: () => void; onIrParaMapas?: () => void; onReview: (id: number) => void; onRedo: (ids: number[], title: string) => void };

export default function ErrorBoard({ api, authToken, logado = false, disciplinas = [], onEntrar = () => {}, onIrParaMapas, onReview, onRedo }: Props) {
  const [data, setData] = useState<ErrorsData | null>(null);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<"assuntos" | "cadernos">("assuntos");
  const [openSubject, setOpenSubject] = useState<string | null>(null);
  const [topicFilter, setTopicFilter] = useState<string | null>(null);
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [busca, setBusca] = useState("");
  const [limite, setLimite] = useState(30);
  const [refreshKey, setRefreshKey] = useState(0);
  /* Bussola S-111: capturas da questao com tracos/notas, por conta. */
  const [capturas, setCapturas] = useState<CapturaEntrada[]>([]);
  useEffect(() => {
    const ler = () => { try {
      const j = JSON.parse(localStorage.getItem(
        `bancoiq_capturas_questao_${donoAtual()}`) || "[]");
      setCapturas(Array.isArray(j) ? j.filter((c: any) => c && typeof c.svg === "string") : []);
    } catch { setCapturas([]); } };
    ler();
    window.addEventListener("bancoiq:estado-sincronizado", ler);
    return () => window.removeEventListener("bancoiq:estado-sincronizado", ler);
  }, [authToken]);

  const load = useCallback(async () => {
    try { const r = await fetchComTimeout(`${api}/errors?aluno=${(()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} }); if (!r.ok) throw new Error(); setData(await r.json()); setError(""); }
    catch { setError("Não foi possível carregar o quadro de erros. O servidor pode estar acordando — toque em Tentar de novo em instantes."); }
  }, [api, authToken]);
  useEffect(() => { load(); }, [load]);

  const levelOf = useMemo(() => { const m: Record<string, TopicError["level"]> = {}; data?.topics.forEach(t => { m[t.subject + "||" + t.topic] = t.level; }); return m; }, [data]);
  const card = "min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5";
  const notebook = data?.notebooks.find(n => n.subject === openSubject) || null;
  const items = notebook ? notebook.questions.filter(q => (!topicFilter || q.topic === topicFilter) && (!onlyOpen || !q.last_correct)) : [];
  const totalErrQ = data?.notebooks.reduce((n, b) => n + b.total_questions, 0) ?? 0;
  const totalOpen = data?.notebooks.reduce((n, b) => n + b.open_questions, 0) ?? 0;
  // Disciplinas dos erros, da que mais erra para a que menos erra: os mapas
  // dessas matérias são sugeridos primeiro na revisão. Caderno aberto vem na frente.
  // Um filtro só: contagem, lista e "mostrar mais" usam o mesmo recorte.
  const termoBusca = busca.trim().toLowerCase();
  const topicosFiltrados = (data?.topics ?? []).filter(t =>
    !termoBusca || `${t.subject} ${t.topic} ${rotuloAssunto(t.subject)} ${rotuloAssunto(t.topic)}`.toLowerCase().includes(termoBusca));
  const temAbasQuadro = !!data && (data.topics.length > 0 || data.notebooks.length > 0);
  const disciplinasErro = useMemo(() => {
    const porDisc: Record<string, number> = {};
    data?.topics.forEach(t => { if (t.errors > 0) porDisc[t.subject] = (porDisc[t.subject] || 0) + t.errors; });
    const ordenadas = Object.entries(porDisc).sort((a, b) => b[1] - a[1]).map(([s]) => s);
    return openSubject ? [openSubject, ...ordenadas.filter(s => s !== openSubject)] : ordenadas;
  }, [data, openSubject]);

  return <>
    <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="titulo-conteudo flex items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900"><AlertTriangle size={18} strokeWidth={1.8} className="shrink-0 text-red-600" /> Quadro de erros</h2>
        <button onClick={() => { load(); setRefreshKey(k => k + 1); }} aria-label="Atualizar quadro e revisão" className="flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-500 hover:bg-violet-50 hover:text-violet-700"><RefreshCw size={16} strokeWidth={1.8} /> Atualizar</button>
      </div>
      <p className="mt-1 text-sm leading-6 text-slate-600">Assuntos que você mais erra e caderno por disciplina. {data && <b>{fmtMilhar(totalErrQ)} {plural(totalErrQ,"questão","questões")} com erro, {fmtMilhar(totalOpen)} ainda {plural(totalOpen,"errada","erradas")} na última tentativa.</b>}</p>
      {data && <div className="mt-3 grid grid-cols-3 divide-x divide-slate-200 border-y border-slate-200 py-2.5 text-center">
        <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-slate-900">{fmtMilhar(totalErrQ)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">com erro</div></div>
        <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-red-700">{fmtMilhar(totalOpen)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">ainda erradas</div></div>
        <div className="px-1"><div className="text-lg font-extrabold tabular-nums text-slate-900">{fmtMilhar(data.topics.length)}</div><div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">assuntos</div></div>
      </div>}
      <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
        {(Object.keys(LEVELS) as (keyof typeof LEVELS)[]).map(k => <span key={k} className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 ${LEVELS[k].card} ${LEVELS[k].text}`}><span className={`rounded-full px-1.5 py-0.5 text-[10px] font-bold ${LEVELS[k].badge}`}>{k === "red" ? "VERMELHO" : k === "yellow" ? "AMARELO" : "VERDE"}</span><b>{LEVELS[k].label}</b><span className="opacity-80">· {LEVELS[k].rule}</span></span>)}
      </div>
    </div>

    {error && <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800"><span>{error}</span><button onClick={load} className="min-h-[44px] shrink-0 rounded-xl bg-red-600 px-4 text-sm font-bold text-white">Tentar de novo</button></div>}
    {!data && !error && <div className={card} role="status" aria-label="carregando quadro de erros"><p className="text-sm font-medium text-slate-600">Carregando seus erros…</p><div className="mt-3 space-y-2">{[0,1].map(i => <div key={i} className="h-9 animate-pulse rounded-xl bg-slate-100" />)}</div></div>}

    <RevisaoHoje key={refreshKey} api={api} authToken={authToken} onRevisar={onRedo} ocultarAtualizar />

    {data && (data.topics.length > 0 || data.notebooks.length > 0) && <div className="grid grid-cols-2 gap-1 rounded-2xl border border-slate-200 bg-white p-1" role="tablist" aria-label="Quadro de erros">
      {([["assuntos", "Assuntos que mais errei"], ["cadernos", "Cadernos de erros"]] as const).map(([id, label]) =>
        <button key={id} role="tab" id={`quadro-aba-${id}`} aria-selected={tab === id}
          aria-controls={`quadro-painel-${id}`} tabIndex={tab === id ? 0 : -1}
          onClick={() => { setTab(id); setOpenSubject(null); setTopicFilter(null); }}
          onKeyDown={(e) => { if (!["ArrowLeft","ArrowRight","Home","End"].includes(e.key)) return;
            e.preventDefault(); const abas = Array.from(e.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]') ?? []);
            const i = abas.indexOf(e.currentTarget);
            const alvo = e.key === "Home" ? abas[0] : e.key === "End" ? abas[abas.length - 1]
              : abas[(i + (e.key === "ArrowRight" ? 1 : -1) + abas.length) % abas.length];
            alvo?.focus(); alvo?.click(); }}
          className={`min-h-[44px] rounded-xl px-3 text-sm font-bold ${tab === id ? "bg-violet-700 text-white" : "text-slate-600 hover:bg-violet-50"}`}>{label}</button>)}
    </div>}

    {data && (tab === "assuntos" || (data.topics.length === 0 && data.notebooks.length === 0)) && <div className={card} {...(temAbasQuadro ? { role: "tabpanel", id: "quadro-painel-assuntos", "aria-labelledby": "quadro-aba-assuntos" } : {})}>
      {data.topics.length === 0 ? <p className="text-sm leading-6 text-slate-600">Nenhum erro ainda.</p> : <>
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <input type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={e => { setBusca(e.target.value); setLimite(30); }}
            placeholder="Buscar assunto ou disciplina" aria-label="Buscar assunto ou disciplina"
            className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-4 text-sm text-slate-800 placeholder:text-slate-500 focus:border-violet-500 focus:outline-none focus:ring-2 focus:ring-violet-200" />
          {busca && <button onClick={() => { setBusca(""); setLimite(30); }}
            className="flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl border border-slate-300 px-3.5 text-sm font-bold text-slate-700 hover:bg-violet-50">
            <X size={16} strokeWidth={1.8} /> Limpar</button>}
          <span className="text-xs font-medium text-slate-500">
            {fmtMilhar(topicosFiltrados.length)} {plural(topicosFiltrados.length,"assunto","assuntos")}
          </span>
        </div>
        <div className="divide-y divide-slate-100">{topicosFiltrados.slice(0, limite).map(t => { const L = LEVELS[t.level]; return (
          <button key={t.subject + t.topic} onClick={() => { setTab("cadernos"); setOpenSubject(t.subject); setTopicFilter(t.topic); }} disabled={t.errors === 0}
            className={`block min-h-[44px] w-full border-l-4 px-3 py-3 text-left transition enabled:hover:bg-slate-50 disabled:cursor-default disabled:opacity-70 disabled:saturate-50 ${t.level === "red" ? "border-l-red-500" : t.level === "yellow" ? "border-l-amber-500" : "border-l-emerald-500"}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="min-w-0"><div className="break-words text-[11px] font-semibold uppercase tracking-wide text-slate-500">{rotuloAssunto(t.subject)}</div><div className={`line-clamp-3 break-words text-sm font-bold leading-snug ${L.text}`} title={rotuloAssunto(t.topic)}>{rotuloAssunto(t.topic)}</div></div>
              <span className={`shrink-0 rounded-full px-3 py-1 text-xs font-bold ${L.badge}`}>{L.label}</span>
            </div>
            <div className="mt-2.5 flex items-center gap-3"><div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100"><div className={`h-2 rounded-full ${L.bar}`} style={{ width: fmtPct(t.error_rate), minWidth: t.error_rate > 0 ? 6 : 0 }} /></div><div className={`shrink-0 text-sm font-bold tabular-nums ${L.text}`}>{fmtPct(t.error_rate)} de erro</div></div>
            <div className="mt-1 text-xs text-slate-600">{fmtMilhar(t.errors)} {plural(t.errors,"erro","erros")} em {fmtMilhar(t.attempts)} {plural(t.attempts,"resposta","respostas")}{t.errors > 0 ? " · toque para abrir o caderno" : ""}</div>
          </button>); })}</div>
        {topicosFiltrados.length > limite &&
          <button onClick={() => setLimite(n => n + 30)} className="mt-3 min-h-[44px] w-full rounded-xl border border-slate-300 text-sm font-bold text-slate-700 hover:bg-violet-50">Mostrar mais assuntos ({fmtMilhar(topicosFiltrados.length - limite)} restantes)</button>}
        {topicosFiltrados.length === 0 &&
          <p className="py-2 text-sm text-slate-500">Nenhum assunto com esse texto. <button onClick={() => { setBusca(""); setLimite(30); }} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Limpar a busca</button> para ver todos.</p>}
      </>}
    </div>}

    {data && tab === "cadernos" && !notebook && !(data.topics.length === 0 && data.notebooks.length === 0) && <div className={card} role="tabpanel" id="quadro-painel-cadernos" aria-labelledby="quadro-aba-cadernos">
      {data.notebooks.length === 0 ? <p className="text-sm text-slate-500">Nenhum erro ainda.</p> :
        <div className="grid gap-2.5 sm:grid-cols-2">{data.notebooks.map(n => <button key={n.subject} onClick={() => { setOpenSubject(n.subject); setTopicFilter(null); }} className="min-h-[44px] rounded-2xl border border-slate-200 p-4 text-left transition hover:border-violet-400 hover:bg-violet-50">
          <div className="flex items-center gap-2 break-words text-sm font-bold text-slate-800"><NotebookPen size={16} strokeWidth={1.8} className="shrink-0 text-violet-700" /> {rotuloAssunto(n.subject)}</div>
          <div className="mt-2 text-xs text-slate-600">{fmtMilhar(n.total_questions)} {plural(n.total_questions,"questão errada","questões erradas")}</div>
          <div className="text-xs font-semibold text-red-700">{fmtMilhar(n.open_questions)} ainda {plural(n.open_questions,"errada","erradas")} na última tentativa</div>
        </button>)}</div>}
    </div>}

    {data && tab === "cadernos" && notebook && <div className={card} role="tabpanel" id="quadro-painel-cadernos" aria-labelledby="quadro-aba-cadernos">
      <button onClick={() => { setOpenSubject(null); setTopicFilter(null); }} className="flex min-h-[44px] items-center gap-1.5 rounded-xl px-2 text-sm font-semibold text-slate-500 hover:bg-violet-50 hover:text-violet-700"><ChevronLeft size={16} strokeWidth={1.8} /> Todos os cadernos</button>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0"><h3 className="flex items-center gap-2 break-words text-xl font-extrabold tracking-tight text-slate-900"><NotebookPen size={18} strokeWidth={1.8} className="shrink-0 text-violet-600" /> Caderno de erros · {rotuloAssunto(notebook.subject)}</h3>
          {topicFilter && <div className="mt-1 text-xs text-slate-600">Assunto: <b>{rotuloAssunto(topicFilter)}</b> <button className="ml-2 inline-flex min-h-[44px] items-center font-semibold text-violet-700 underline" onClick={() => setTopicFilter(null)}>ver todos</button></div>}</div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-xs text-slate-600"><input type="checkbox" className="h-5 w-5 accent-violet-600" checked={onlyOpen} onChange={e => setOnlyOpen(e.target.checked)} /> Só as que ainda erro</label>
          <button disabled={!items.length} onClick={() => onRedo(items.map(i => i.id), `Caderno de erros · ${rotuloAssunto(notebook.subject)}`)} className={`flex min-h-[44px] items-center gap-2 rounded-xl px-4 text-sm font-bold ${items.length ? "bg-violet-600 text-white hover:bg-violet-700" : "cursor-not-allowed bg-slate-200 text-slate-500"}`}><RotateCcw size={16} strokeWidth={1.8} /> Refazer ({fmtMilhar(items.length)})</button>
        </div>
      </div>
      <div className="mt-4 divide-y divide-slate-100">
        {items.length === 0 && <p className="py-3 text-sm text-slate-500">Nenhuma questão com este filtro.</p>}
        {items.map(q => { const lv = levelOf[notebook.subject + "||" + q.topic] || "red"; const L = LEVELS[lv]; return (
          <div key={q.id} className="flex flex-wrap items-start gap-3 py-3">
            <span className="w-10 shrink-0 text-xs font-bold text-slate-600">#{q.source_question_number || q.id}</span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2"><span className={`rounded-full px-2 py-0.5 text-[11px] font-bold ${L.badge}`}>{L.label}</span><SeloOrigem questao={q} /><span className="min-w-0 break-words text-xs font-semibold text-slate-600">{rotuloAssunto(q.topic)}</span></div>
              <div className="mt-1 line-clamp-3 break-words text-sm leading-6 text-slate-800" title={q.statement}>{q.statement}</div>
              <div className="mt-1 text-xs text-slate-500">Errou {fmtMilhar(q.wrong_count)}x em {fmtMilhar(q.attempts)} {plural(q.attempts,"tentativa","tentativas")} · {q.last_correct ? <b className="text-emerald-700">acertou na última</b> : <b className="text-red-700">errou na última</b>}</div>
            </div>
            <div className="flex shrink-0 gap-2">
              <button onClick={() => onReview(q.id)} className="flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 text-[13px] font-semibold text-slate-700 hover:bg-slate-50"><Eye size={16} strokeWidth={1.8} /> Gabarito</button>
              <button onClick={() => onRedo([q.id], `Questão #${q.source_question_number || q.id}`)} className="flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 text-[13px] font-semibold text-slate-700 hover:bg-slate-50"><RotateCcw size={16} strokeWidth={1.8} /> Refazer</button>
            </div>
          </div>); })}
      </div>
    </div>}
  
    {capturas.length > 0 && <div className={card}>
      <h3 className="flex items-center gap-2 text-lg font-extrabold tracking-tight text-slate-900">
        <NotebookPen size={18} strokeWidth={1.8} className="shrink-0 text-violet-600" />
        Capturas com meu raciocínio ({fmtMilhar(capturas.length)})</h3>
      <p className="mt-1 text-sm leading-6 text-slate-600">Questões capturadas com os traços e notas por cima, guardadas na sua conta.</p>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {[...capturas].reverse().map((c) => <figure key={c.id} className="min-w-0 rounded-2xl border border-slate-200 p-3">
          {/* svg gerado pela captura com texto escapado; img nao executa script */}
          <img alt={`Captura da questão de ${c.disciplina} com raciocínio riscado`}
            src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(c.svg)}`}
            className="w-full rounded-xl border border-slate-100 bg-white" />
          <figcaption className="mt-2 flex flex-wrap items-center justify-between gap-2">
            <span className="min-w-0 break-words text-xs font-semibold text-slate-600">
              {c.disciplina}{c.topico ? ` · ${c.topico}` : ""}</span>
            <button onClick={() => onReview(c.questaoId)}
              className="flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 text-[13px] font-semibold text-slate-700 hover:bg-slate-50">
              <Eye size={16} strokeWidth={1.8} /> Abrir questão</button>
          </figcaption>
        </figure>)}
      </div>
    </div>}

    <MapasMentais api={api} authToken={authToken} logado={logado} disciplinas={disciplinas}
      onEntrar={onEntrar} variante="revisao" disciplinasErro={disciplinasErro} onIrParaMapas={onIrParaMapas} />
  </>;
}
