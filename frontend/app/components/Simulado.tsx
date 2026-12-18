"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { rolarParaTopo } from "../lib/rolagem";
import SeloOrigem from "./SeloOrigem";
import { AlternativasQuestao, BotaoConfirmar } from "./Alternativas";
import TextoDestaque from "./Destaque";
import { AlarmClock, Bookmark, ChevronDown, ChevronLeft, ChevronRight, ClipboardCheck, Flag, Play, RefreshCw, Timer, Trash2, Trophy } from "lucide-react";

// Simulado estilo prova DPE-PB (Fase 4): 60 questões em 3 horas,
// 20 de Conhecimentos Gerais (peso 1) + 40 de Específicos (peso 2),
// nota máxima 100. Sem feedback durante — o gabarito só aparece na
// entrega. Respostas salvas no servidor: sair e voltar retoma onde
// parou, com o relógio correndo (prova de verdade não pausa).

type Questao = { ordem: number; id: number; bloco: string; peso: number;
  subject: string; topic: string; statement: string;
  option_a: string; option_b: string; option_c: string; option_d: string; option_e: string;
  contexto?: string; enunciado?: string;
  resposta: string | null; marcada_revisar: boolean;
  exam_board?: string; year?: number | null; orgao?: string; nivel?: string; fonte?: string;
  correct_option?: string; acertou?: boolean; explanation?: string; legal_basis?: string };
type Composicao = { total?: number; nao_respondidas?: number;
  fontes?: Record<string, number>;
  blocos?: Record<string, { rotulo: string; esperado: number; montadas: number;
    completado_com?: Record<string, number> }> };
type Resultado = { nota: number; nota_maxima: number;
  acertos_gerais: number; total_gerais: number;
  acertos_especificos: number; total_especificos: number;
  em_branco: number; tempo_usado_segundos: number | null; tempo_esgotado: boolean;
  por_disciplina: { subject: string; total: number; correct: number; accuracy: number }[];
  por_assunto: { subject: string; topic: string; total: number; correct: number; accuracy: number }[];
  erros: Questao[]; composicao: Composicao };
type Simulado = { id: number; status: string; prazo_em: string | null;
  restante_segundos: number; duracao_segundos?: number; total: number; respondidas: number; em_branco: number;
  marcadas_revisar: number; total_gerais: number; total_especificos: number;
  nota: number | null; nota_maxima: number; acertos_gerais: number | null;
  acertos_especificos: number | null; tempo_usado_segundos: number | null;
  tempo_esgotado: boolean; entregue_em: string | null; iniciado_em: string | null;
  composicao: Composicao; questoes?: Questao[]; resultado?: Resultado; retomado?: boolean };

const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
const fetchComTimeout = (url: string, init: RequestInit = {}, ms = 25000) => {
  const ctrl = new AbortController();
  const t = window.setTimeout(() => ctrl.abort(), ms);
  return fetch(url, { ...init, signal: ctrl.signal }).finally(() => window.clearTimeout(t));
};
const rotuloAssunto = (v: string) =>
  /não classificado|a classificar|sem classifica/i.test(v || "") ? "Assuntos a classificar" : v;
const alunoLocal = () => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } };
// O servidor guarda UTC. Sem o "Z", o navegador lia o prazo como hora
// local (UTC-3) e o cronômetro de 3h abria com 6h. Aceita com e sem Z
// (servidor antigo) e nunca mostra mais que a duração da prova.
// Formato atual (edital): 60 questões em 3h. Simulado antigo já em
// andamento (70 questões / 3h30) termina como começou — o teto legado
// abaixo só impede relógio absurdo, nunca encurta prova em curso.
const DURACAO_MAX_SEGUNDOS = 3 * 60 * 60;
const DURACAO_LEGADO_MAX_SEGUNDOS = 3 * 60 * 60 + 30 * 60;
const TOTAL_QUESTOES = 60;
const parseDataServidor = (v: string | null | undefined): number => {
  if (!v) return NaN;
  const comFuso = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(v.trim()) ? v.trim() : `${v.trim()}Z`;
  return new Date(comFuso).getTime();
};
const blocoLabel = (b: string) => b === "gerais" ? "Conhecimentos Gerais · peso 1" : "Conhecimentos Específicos · peso 2";
const hms = (s: number) => {
  s = Math.max(0, Math.floor(s));
  return `${String(Math.floor(s / 3600)).padStart(2, "0")}:${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
};
const tempoLegivel = (s: number | null) => s === null ? "—"
  : s >= 3600 ? `${Math.floor(s / 3600)}h ${String(Math.floor(s % 3600 / 60)).padStart(2, "0")}min`
  : `${Math.floor(s / 60)}min ${String(s % 60).padStart(2, "0")}s`;
const fonteLabel = (f: string) => f === "oficial_fcc" ? "oficiais FCC"
  : f === "inedita" ? "inéditas" : f === "material_john" ? "do seu material" : "sem etiqueta";

// Contexto órfão: questão importada de prova em bloco ("considere o texto
// para as questões 12 a 15") sem o texto-base no cadastro. Sem contexto,
// a referência a outras questões/texto ausente sai do enunciado; se não
// sobrar enunciado aproveitável, quem chama mostra o aviso honesto.
const limparContextoOrfao = (texto: string | undefined, temContexto: boolean) => {
  const original = (texto || "").trim();
  if (!original || temContexto) return { texto: original, orfao: false };
  let t = original;
  const padroes = [
    /[^.!?\n]*\bquest(?:ão|ões)\s+(?:de\s+)?\d+\s*(?:a|à|e|-|–)\s*\d+\b[^.!?\n]*[.!?]?/gi,
    /[^.!?\n]*\b(?:considere|leia|observe|analise)\b[^.!?\n]*\b(?:texto|tirinha|charge|quadro|tabela|gráfico|imagem|figura)\b[^.!?\n]*\b(?:a seguir|acima|abaixo)\b[^.!?\n]*[.!?]?/gi,
    /[^.!?\n]*\b(?:texto|tirinha|charge|quadro|tabela|gráfico|imagem|figura)\s+(?:a seguir|acima|abaixo)\b[^.!?\n]*[.!?]?/gi,
    /^\s*(?:quest(?:ão|ões)\s+(?:de\s+)?\d+\s*(?:a|à|e|-|–)\s*\d+)\s*[:.\-–]?\s*/i,
  ];
  for (const p of padroes) t = t.replace(p, " ");
  t = t.replace(/\s{2,}/g, " ").replace(/\s+([,.;:!?])/g, "$1").trim();
  return { texto: t, orfao: t !== original };
};

export default function Simulado({ api, authToken, onRevisarErros, onEntregue, onAbandonar, concurso = null }:
  { api: string; authToken?: string; concurso?: { nome: string; cargo: string; banca: string; materias: string[] } | null;
    onRevisarErros: (ids: number[], title: string) => void; onEntregue?: () => void;
    /** NOVO (opcional): pai deve liberar a sidebar ao abandonar. Sem ele,
        caímos no onEntregue existente para não prender o usuário. */
    onAbandonar?: () => void }) {
  const [simulado, setSimulado] = useState<Simulado | null>(null);
  const [historico, setHistorico] = useState<Simulado[]>([]);
  const [carregando, setCarregando] = useState(true);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [idx, setIdx] = useState(0);
  const [restante, setRestante] = useState(0);
  const [confirmEntregar, setConfirmEntregar] = useState(false);
  const [confirmAbandonar, setConfirmAbandonar] = useState(false);
  const [verErros, setVerErros] = useState(false);
  const [mapaAberto, setMapaAberto] = useState(false);
  // Tesourinha + confirmar (v17.14k): marcar não salva; só o Confirmar
  // grava a resposta (sem revelar gabarito). Cortadas por questão.
  const [pendentes, setPendentes] = useState<Record<number, string | null>>({});
  const [cortadasSim, setCortadasSim] = useState<Record<number, string[]>>({});
  const entregandoRef = useRef(false);
  // Callbacks do pai mudam a cada render (inline): guardar em ref para
  // load() não mudar de identidade e recarregar/piscar a prova inteira.
  const onEntregueRef = useRef(onEntregue); onEntregueRef.current = onEntregue;
  const onAbandonarRef = useRef(onAbandonar); onAbandonarRef.current = onAbandonar;
  const carregouRef = useRef(false);

  const headers = useCallback((): Record<string, string> =>
    authToken ? { Authorization: `Bearer ${authToken}` } : {}, [authToken]);
  const url = useCallback((path: string) =>
    `${api}${path}${path.includes("?") ? "&" : "?"}aluno=${alunoLocal()}`, [api]);

  const loadHistorico = useCallback(async () => {
    try {
      const r = await fetch(url("/simulados/historico"), { headers: headers() });
      if (r.ok) setHistorico((await r.json()).simulados || []);
    } catch { /* histórico é secundário */ }
  }, [url, headers]);

  const load = useCallback(async () => {
    if (!carregouRef.current) setCarregando(true); // recarga silenciosa: sem piscar
    try {
      const r = await fetchComTimeout(url("/simulados/atual"), { headers: headers() });
      if (!r.ok) throw new Error();
      const data = await r.json();
      const atual: Simulado | null = data.simulado;
      setSimulado(atual && atual.status === "em_andamento" ? atual : null);
      if (atual?.status === "entregue") { // tempo zerou enquanto estava fora
        setSimulado(atual); setVerErros(false); onEntregueRef.current?.();
      }
      setErro("");
    } catch { setErro("Não foi possível carregar o simulado agora. Confira a conexão e toque em Tentar de novo em instantes."); }
    finally { carregouRef.current = true; setCarregando(false); }
    loadHistorico();
  }, [url, headers, loadHistorico]);
  useEffect(() => { load(); }, [load]);

  const emProva = simulado?.status === "em_andamento";
  useEffect(() => { try { window.dispatchEvent(new CustomEvent("bancoiq:simulado", { detail: { emProva } })); } catch {} }, [emProva]);
  // Cronômetro regressivo pelo prazo gravado no servidor.
  useEffect(() => {
    if (!emProva || !simulado?.prazo_em) return;
    const prazo = parseDataServidor(simulado.prazo_em);
    const teto = Math.min(simulado.duracao_segundos || DURACAO_MAX_SEGUNDOS, DURACAO_LEGADO_MAX_SEGUNDOS);
    if (typeof simulado.restante_segundos === "number")
      setRestante(Math.max(0, Math.min(teto, simulado.restante_segundos)));
    const tick = () => setRestante(Math.max(0, Math.min(teto, Math.round((prazo - Date.now()) / 1000))));
    tick();
    const t = window.setInterval(tick, 1000);
    return () => window.clearInterval(t);
  }, [emProva, simulado?.prazo_em, simulado?.duracao_segundos, simulado?.restante_segundos]);

  const entregar = useCallback(async (automatico = false) => {
    if (!simulado || entregandoRef.current) return;
    entregandoRef.current = true;
    setBusy(true); setConfirmEntregar(false);
    try {
      const r = await fetchComTimeout(url(`/simulados/${simulado.id}/entregar`),
        { method: "POST", headers: headers() });
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || "Não foi possível entregar o simulado.");
      setSimulado(data); setVerErros(false); setIdx(0);
      loadHistorico(); onEntregueRef.current?.();
      rolarParaTopo({ top: 0 });
    } catch (e) {
      if (!automatico) setErro(e instanceof Error ? e.message : "Não foi possível entregar.");
    } finally { setBusy(false); entregandoRef.current = false; }
  }, [simulado, url, headers, loadHistorico]);

  // Entrega automática ao zerar o tempo.
  useEffect(() => {
    if (emProva && restante === 0 && simulado?.prazo_em
        && Date.now() >= parseDataServidor(simulado.prazo_em)) entregar(true);
  }, [emProva, restante, simulado?.prazo_em, entregar]);

  const iniciar = async () => {
    if (busy) return;
    setBusy(true); setErro("");
    try {
      const r = await fetchComTimeout(url("/simulados"), {
        method: "POST", headers: { "Content-Type": "application/json", ...headers() },
        body: JSON.stringify({}),
      }, 60000);
      const data = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(data.detail || "Não foi possível montar o simulado.");
      setSimulado(data); setIdx(0); setVerErros(false); setPendentes({}); setCortadasSim({});
      rolarParaTopo({ top: 0 });
    } catch (e) { setErro(e instanceof Error ? e.message : "Não foi possível montar o simulado."); }
    finally { setBusy(false); }
  };

  const salvar = async (questao: Questao, mudanca: { resposta?: string | null; marcada_revisar?: boolean }) => {
    if (!simulado || !emProva) return;
    setSimulado(s => s ? { ...s, questoes: (s.questoes || []).map(x =>
      x.ordem === questao.ordem ? { ...x, ...mudanca } : x) } : s);
    try {
      const r = await fetchComTimeout(url(`/simulados/${simulado.id}/questoes/${questao.ordem}`), {
        method: "PUT", headers: { "Content-Type": "application/json", ...headers() },
        body: JSON.stringify(mudanca),
      }, 15000);
      if (r.status === 409) { entregar(true); return; } // tempo acabou no servidor
      if (!r.ok) throw new Error();
    } catch { setErro("Uma resposta ainda não foi confirmada. Ela continua marcada aqui — confira a conexão antes de entregar."); }
  };

  const abandonar = async () => {
    if (!simulado || busy) return;
    setBusy(true); setErro("");
    try {
      const r = await fetchComTimeout(url(`/simulados/${simulado.id}/abandonar`), { method: "POST", headers: headers() }, 30000);
      // 404 = já não existe (abandonado/entregue em outra aba): libera igual.
      if (!r.ok && r.status !== 404) throw new Error();
      // Volta à tela inicial do simulado e libera a sidebar no pai.
      setSimulado(null); setIdx(0); setRestante(0); setPendentes({}); setCortadasSim({});
      setConfirmAbandonar(false); setConfirmEntregar(false);
      setMapaAberto(false); setVerErros(false); setErro("");
      loadHistorico();
      (onAbandonarRef.current ?? onEntregueRef.current)?.();
      rolarParaTopo({ top: 0 });
    } catch {
      // Modal continua aberto com o erro: nunca fecha fingindo que saiu.
      setErro("Não foi possível abandonar agora. Confira a conexão e toque em Abandonar de novo — ou continue a prova.");
    }
    finally { setBusy(false); }
  };

  const abrirHistorico = async (id: number) => {
    setBusy(true); setErro("");
    try {
      const r = await fetchComTimeout(url(`/simulados/${id}`), { headers: headers() }, 30000);
      if (!r.ok) throw new Error();
      setSimulado(await r.json()); setVerErros(false); rolarParaTopo({ top: 0 });
    } catch { setErro("Não foi possível abrir esse simulado do histórico."); }
    finally { setBusy(false); }
  };

  const card = "min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-5";
  if (carregando) return <div className={card} aria-label="carregando simulado">
    <div className="h-3.5 w-44 max-w-full animate-pulse rounded bg-slate-200" />
    <div className="mt-2.5 h-3.5 w-64 max-w-full animate-pulse rounded bg-slate-200" />
    <p className="mt-3 text-sm text-slate-500">Carregando seu simulado…</p>
    <button onClick={load} className="mt-3 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">
      Demorando? Tentar de novo</button></div>;

  // Em andamento mas sem questões carregadas: nunca prender sem saída.
  if (emProva && !simulado?.questoes?.length) return <div className="space-y-4">
    {erro && <div role="alert" className="rounded-xl bg-red-50 p-4 text-sm font-medium text-red-800">{erro}</div>}
    <div className={`${card} sm:p-6`}>
      <h1 className="text-xl font-extrabold text-slate-900">Simulado em andamento</h1>
      <p className="mt-2 text-sm leading-6 text-slate-600">
        Há uma prova aberta ({simulado?.respondidas ?? 0} de {simulado?.total ?? 60} respondidas),
        mas as questões não carregaram agora. Retome para continuar de onde parou — o relógio segue
        correndo — ou abandone para voltar à tela inicial do simulado.</p>
      <div className="mt-5 flex flex-wrap gap-3">
        <button onClick={load} disabled={busy} className="flex items-center gap-2 rounded-xl bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
          <Play size={16} /> Retomar simulado</button>
        <button onClick={() => setConfirmAbandonar(true)} disabled={busy}
          className="flex items-center gap-2 rounded-xl border border-red-300 px-5 py-3 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
          <Trash2 size={16} /> Abandonar simulado</button>
      </div>
    </div>
    {confirmAbandonar && <div className="fixed inset-0 z-[90] grid place-items-center bg-slate-900/50 p-4" onClick={() => !busy && setConfirmAbandonar(false)}>
      <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e => e.stopPropagation()}>
        <h3 className="text-center text-lg font-bold text-slate-900">Abandonar este simulado?</h3>
        <p className="mt-2 text-center text-sm leading-6 text-slate-600">As respostas marcadas serão descartadas e nada fica registrado no seu estudo.</p>
        {erro && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm font-medium text-red-800">{erro}</p>}
        <div className="mt-6 grid grid-cols-2 gap-3">
          <button autoFocus onClick={() => setConfirmAbandonar(false)} disabled={busy} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Continuar prova</button>
          <button onClick={abandonar} disabled={busy} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            {busy ? "Abandonando…" : "Abandonar"}</button>
        </div>
      </div></div>}
  </div>;

  // ---------------------------------------------------------- resultado
  if (simulado?.status === "entregue" && simulado.resultado) {
    const r = simulado.resultado;
    const comp = r.composicao || {};
    const completados = Object.entries(comp.blocos || {})
      .flatMap(([bloco, b]) => Object.entries(b.completado_com || {})
        .map(([d, n]) => `${n} de ${d} completando ${b.rotulo}`));
    const fontes = Object.entries(comp.fontes || {})
      .map(([f, n]) => `${n} ${fonteLabel(f)}`).join(" · ");
    return <div className="space-y-4">
      {erro && <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-red-50 p-4 text-sm font-medium text-red-800"><span>{erro}</span><button onClick={load} className="shrink-0 rounded-full bg-red-600 px-3 py-1.5 text-xs font-bold text-white">Tentar de novo</button></div>}
      <div className={`${card} sm:p-8`}>
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-600">
          <Trophy size={16} className="shrink-0" /> Simulado entregue{r.tempo_esgotado ? " (tempo esgotado)" : ""}
        </div>
        <div className="mt-3 flex flex-wrap items-end gap-x-4 gap-y-1">
          <span className="text-5xl font-extrabold text-slate-900">{r.nota}</span>
          <span className="pb-1.5 text-lg font-semibold text-slate-500">de {r.nota_maxima} pontos</span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Conhecimentos Gerais (peso 1)</div>
            <div className="mt-1 text-lg font-bold">{r.acertos_gerais}/{r.total_gerais} <span className="text-sm font-semibold text-slate-500">= {r.acertos_gerais} pts</span></div></div>
          <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Conhecimentos Específicos (peso 2)</div>
            <div className="mt-1 text-lg font-bold">{r.acertos_especificos}/{r.total_especificos} <span className="text-sm font-semibold text-slate-500">= {r.acertos_especificos * 2} pts</span></div></div>
          <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Tempo usado</div>
            <div className="mt-1 text-lg font-bold">{tempoLegivel(r.tempo_usado_segundos)}</div></div>
          <div className="rounded-xl bg-slate-50 p-3"><div className="text-xs text-slate-500">Em branco (conta como erro)</div>
            <div className="mt-1 text-lg font-bold">{r.em_branco}</div></div>
        </div>
        <p className="mt-4 text-xs leading-5 text-slate-500">
          Composição real desta prova: {comp.total ?? (r.total_gerais + r.total_especificos)} {plural(comp.total ?? (r.total_gerais + r.total_especificos),"questão","questões")}
          {fontes ? <> ({fontes})</> : ""}{typeof comp.nao_respondidas === "number" ? <>, {comp.nao_respondidas} que você ainda não tinha respondido</> : ""}.
          {completados.length > 0 && <> Faltou questão em alguma disciplina e o bloco foi completado: {completados.join("; ")}.</>}
          {(comp.total ?? (r.total_gerais + r.total_especificos)) !== TOTAL_QUESTOES
            && <> Esta prova foi montada no formato anterior; as próximas são de 60 questões em 3 horas, como no edital.</>}
          {" "}As respostas ficam registradas no seu estudo: estatísticas por assunto e erros na revisão espaçada. Como visitante, esse registro fica neste navegador.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          {r.erros.length > 0 && <button onClick={() => onRevisarErros(r.erros.map(e => e.id), "Erros do simulado")}
            className="rounded-xl bg-red-600 px-5 py-3 text-sm font-semibold text-white hover:bg-red-700">
            Revisar erros ({r.erros.length})</button>}
          <button onClick={() => setVerErros(v => !v)} className="rounded-xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            {verErros ? "Ocultar gabarito comentado" : "Ver gabarito comentado dos erros"}</button>
          <button onClick={iniciar} disabled={busy} className="rounded-xl bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            {busy ? "Montando…" : "Novo simulado"}</button>
          <button onClick={() => { setSimulado(null); loadHistorico(); }} className="rounded-xl border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            Voltar</button>
        </div>
      </div>

      <div className="grid items-start gap-5 lg:grid-cols-2">
        <div className={card}><div className="font-bold">Por disciplina (mais fracas primeiro)</div>
          <div className="mt-4 space-y-3">{r.por_disciplina.map(d => <div key={d.subject}>
            <div className="flex justify-between gap-2 text-sm"><span className="min-w-0 break-words text-slate-700">{rotuloAssunto(d.subject)}</span>
              <b className="shrink-0 tabular-nums">{d.correct}/{d.total} ({d.accuracy.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%)</b></div>
            <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
              <div className={`h-2 rounded-full ${d.accuracy < 50 ? "bg-red-500" : d.accuracy < 75 ? "bg-amber-500" : "bg-emerald-500"}`}
                style={{ width: `${Math.min(100, Math.max(0, d.accuracy))}%`, minWidth: d.accuracy > 0 ? 6 : 0 }} /></div></div>)}</div>
          {r.por_disciplina.length === 0 && <p className="mt-3 text-sm text-slate-500">Sem quebra por disciplina nesta prova.</p>}</div>
        <div className={card}><div className="font-bold">Assuntos mais fracos neste simulado</div>
          <div className="mt-4 space-y-2">{r.por_assunto.slice(0, 10).map(a =>
            <div key={a.subject + a.topic} className="flex items-center justify-between gap-3 rounded-xl bg-slate-50 p-3">
              <div className="min-w-0"><div className="break-words text-[11px] font-semibold uppercase tracking-wide text-slate-500">{rotuloAssunto(a.subject)}</div>
                <div className="line-clamp-2 break-words text-sm font-bold leading-snug text-slate-800" title={rotuloAssunto(a.topic)}>{rotuloAssunto(a.topic)}</div></div>
              <div className={`shrink-0 text-base font-extrabold ${a.accuracy < 50 ? "text-red-700" : a.accuracy < 75 ? "text-amber-700" : "text-emerald-700"}`}>
                {a.correct}/{a.total}</div></div>)}
          {r.por_assunto.length === 0 && <p className="text-sm text-slate-500">Sem quebra por assunto nesta prova.</p>}</div></div>
      </div>

      {verErros && <div className={card}><div className="font-bold">Erros com gabarito comentado ({r.erros.length})</div>
        {r.erros.length === 0 ? <p className="mt-3 text-sm text-slate-500">Nenhum erro nesta prova.</p>
        : <div className="mt-4 space-y-4">{r.erros.map(e => <div key={e.ordem} className="rounded-xl border border-slate-200 p-4">
            <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold uppercase tracking-wide text-violet-600">
              <span className="min-w-0 break-words">Questão {e.ordem} · {rotuloAssunto(e.subject)}</span>
              <SeloOrigem questao={e} className="normal-case" />
            </div>
            {e.contexto && <div className="mt-2 rounded-lg bg-violet-50 p-3">
              <div className="text-[11px] font-bold uppercase tracking-wider text-violet-700">Texto-base</div>
              <p className="mt-1 whitespace-pre-wrap break-words text-sm leading-6 text-slate-800">{e.contexto}</p></div>}
            <p className="mt-2 break-words text-sm font-semibold leading-6 text-slate-900">
              {limparContextoOrfao(e.enunciado || e.statement, !!e.contexto?.trim()).texto
                || "Questão sem texto-base no cadastro — confira o gabarito e a fundamentação abaixo."}</p>
            <p className="mt-2 text-sm text-slate-700">Sua resposta: <b className="text-red-700">{e.resposta || "em branco"}</b>
              {" "}· Gabarito: <b className="text-emerald-700">{e.correct_option}</b>
              {e.correct_option && <> — {({ A: e.option_a, B: e.option_b, C: e.option_c, D: e.option_d, E: e.option_e } as Record<string, string>)[e.correct_option]}</>}</p>
            {e.explanation && <p className="mt-2 text-sm leading-6 text-slate-700">{e.explanation}</p>}
            {e.legal_basis && <p className="mt-2 text-xs font-semibold text-slate-600">Fundamentação: {e.legal_basis}</p>}
          </div>)}</div>}
      </div>}
    </div>;
  }

  // ---------------------------------------------------------- em prova
  if (emProva && simulado?.questoes?.length) {
    const questoes = simulado.questoes;
    const q = questoes[Math.min(idx, questoes.length - 1)];
    const respondidas = questoes.filter(x => x.resposta).length;
    const emBranco = questoes.length - respondidas;
    const marcadas = questoes.filter(x => x.marcada_revisar).length;
    const opcoes: Record<string, string> = { A: q.option_a, B: q.option_b, C: q.option_c, D: q.option_d, E: q.option_e };
    const urgente = restante <= 15 * 60;
    const formatoLegado = questoes.length !== TOTAL_QUESTOES
      || (simulado.duracao_segundos ?? DURACAO_MAX_SEGUNDOS) > DURACAO_MAX_SEGUNDOS;
    const temContexto = !!q.contexto?.trim();
    const bruto = q.enunciado || (temContexto && q.contexto && q.statement?.includes(q.contexto.trim().slice(0, 80))
      ? q.statement.replace(q.contexto.trim(), "") : q.statement);
    const limpo = limparContextoOrfao(bruto, temContexto);
    const enunciado = limpo.texto;
    return <div className="space-y-4">
      {/* Saída sempre visível: abandonar/entregar sem rolar até o fim. */}
      <div className="sticky top-2 z-40 flex items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-sm">
        <span className="min-w-0 truncate pl-2 text-sm font-bold text-slate-800" title={`Simulado · questão ${q.ordem} de ${questoes.length}`}>
          Simulado · questão {q.ordem}/{questoes.length} · <span className={`font-mono ${urgente ? "text-red-700" : "text-slate-600"}`}>{hms(restante)}</span></span>
        <span className="flex shrink-0 gap-2">
          <button onClick={() => setConfirmAbandonar(true)} disabled={busy}
            className="flex items-center gap-1.5 rounded-xl border border-red-300 bg-white px-3 py-2.5 text-sm font-semibold text-red-700 hover:bg-red-50 hover:text-red-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            <Trash2 size={15} className="shrink-0" /> Abandonar</button>
          <button onClick={() => setConfirmEntregar(true)} disabled={busy}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            <ClipboardCheck size={15} className="shrink-0" /> Entregar</button>
        </span>
      </div>
      {erro && <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-red-50 p-4 text-sm font-medium text-red-800"><span>{erro}</span><button onClick={load} className="shrink-0 rounded-full bg-red-600 px-3 py-1.5 text-xs font-bold text-white">Tentar de novo</button></div>}
      {formatoLegado && <p role="note" className="rounded-xl bg-amber-50 p-3 text-xs leading-5 text-amber-900">
        Este simulado começou no formato anterior ({questoes.length} questões
        {simulado.duracao_segundos ? <> em {tempoLegivel(simulado.duracao_segundos)}</> : ""}) e termina
        como começou, sem perder respostas nem tempo. Os próximos já são no formato do edital:
        60 questões (20 Gerais peso 1 + 40 Específicos peso 2) em 3 horas.</p>}
      <div className="grid grid-cols-3 gap-2 sm:gap-3">
        <div className={`rounded-2xl p-4 shadow-sm sm:p-5 ${urgente ? "bg-red-600 text-white" : "bg-violet-950 text-white"}`}>
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide opacity-80"><Timer size={14} className="shrink-0" /> Tempo restante</div>
          <div className="mt-1 font-mono text-2xl font-extrabold sm:text-3xl">{hms(restante)}</div>
        </div>
        <div className={card}><div className="text-xs font-semibold uppercase tracking-wide text-slate-500">Respondidas</div>
          <div className="mt-1 text-2xl font-extrabold">{respondidas}<span className="text-base font-semibold text-slate-400">/{questoes.length}</span></div>
          <div className="text-xs text-slate-500">{emBranco} em branco · {marcadas} {plural(marcadas,"marcada","marcadas")}</div></div>
        <button onClick={() => setConfirmEntregar(true)} disabled={busy}
          className="flex flex-col items-center justify-center gap-1 rounded-2xl bg-emerald-600 p-4 font-bold text-white shadow-sm hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
          <ClipboardCheck size={22} /> Entregar prova</button>
      </div>

      <div className={card}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <button onClick={() => setMapaAberto(v => !v)} aria-expanded={mapaAberto}
            className="font-bold text-slate-900 hover:text-violet-700">
            <span className="flex items-center gap-1.5">Mapa de questões {mapaAberto ? <ChevronDown size={16} className="shrink-0" /> : <ChevronRight size={16} className="shrink-0" />}</span></button>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-500">
            <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded bg-violet-600" />respondida</span>
            <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded bg-slate-200" />em branco</span>
            <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded bg-amber-500" />marcada p/ revisar</span>
          </div>
        </div>
        {mapaAberto && <div className="mt-3 grid grid-cols-6 gap-1.5 min-[430px]:grid-cols-8 sm:grid-cols-12 lg:grid-cols-[repeat(15,minmax(0,1fr))]">
          {questoes.map((x, i) => <button key={x.ordem} onClick={() => setIdx(i)}
            aria-label={`Questão ${x.ordem}${x.resposta ? ", respondida" : ", em branco"}${x.marcada_revisar ? ", marcada para revisar" : ""}`}
            aria-current={i === idx ? "true" : undefined}
            className={`relative grid h-9 place-items-center rounded-lg text-xs font-bold transition ${
              x.marcada_revisar ? "bg-amber-500 text-white"
              : x.resposta ? "bg-violet-600 text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"} ${
              i === idx ? "ring-2 ring-slate-900 ring-offset-1" : ""}`}>{x.ordem}</button>)}
        </div>}
        {mapaAberto && <p className="mt-2 text-xs text-slate-500">Questões 1–{simulado.total_gerais}: Gerais (peso 1) · {simulado.total_gerais + 1}–{questoes.length}: Específicos (peso 2).</p>}
      </div>

      <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <div className="text-xs font-semibold uppercase tracking-wider text-violet-700">{blocoLabel(q.bloco)}</div>
          <div className="text-sm font-semibold text-slate-600">Questão {q.ordem} de {questoes.length}</div>
        </div>
        {temContexto && <div className="mt-4 rounded-xl border border-violet-100 bg-violet-50 p-4">
            <div className="text-[11px] font-bold uppercase tracking-wider text-violet-700">Texto-base — considere para responder a esta questão</div>
            <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-800">{q.contexto}</p>
          </div>}
        {enunciado
          ? <h1 className="mt-4 break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg sm:leading-8">{enunciado}</h1>
          : <>
            <div role="note" className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm leading-6 text-amber-900">
              O texto-base desta questão não veio no cadastro dela. Responda pelo que as alternativas
              permitem concluir — ou marque para revisar e siga para a próxima, sem travar a prova.</div>
            <h1 className="mt-4 break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg sm:leading-8">
              Assinale a alternativa correta.</h1>
          </>}
        {(() => { const pendente = q.ordem in pendentes ? pendentes[q.ordem] : q.resposta;
          const jaConfirmada = pendente === q.resposta;
          return <>
        <AlternativasQuestao
          letras={["A","B","C","D","E"].filter(l=>opcoes[l])}
          ancora={(l)=>`q:${q.id}:alt:${l}`}
          renderTexto={(l)=><TextoDestaque scope={`q:${q.id}:alt:${l}`} text={opcoes[l]} rotulo={q.subject} />}
          marcada={pendente}
          onMarcar={(l)=>setPendentes(prev=>({...prev,[q.ordem]:prev[q.ordem]===l||(!(q.ordem in prev)&&q.resposta===l)?null:l}))}
          cortadas={cortadasSim[q.ordem]||[]}
          onCortar={(l)=>{ setCortadasSim(prev=>{ const at=prev[q.ordem]||[];
              return {...prev,[q.ordem]:at.includes(l)?at.filter(x=>x!==l):[...at,l]}; });
            setPendentes(prev=>(q.ordem in prev?prev[q.ordem]:q.resposta)===l?{...prev,[q.ordem]:null}:prev); }} />
        <BotaoConfirmar marcada={jaConfirmada?null:(pendente||" ")}
          rotulo={jaConfirmada ? (q.resposta ? `Resposta ${q.resposta} confirmada` : "Confirmar resposta")
            : pendente ? `Confirmar resposta ${pendente}` : "Confirmar em branco"}
          onConfirmar={()=>{ if(!jaConfirmada) salvar(q,{resposta:pendente}); }} />
        <p className="mt-3 text-xs text-slate-400">Marcar não salva: a resposta só vale no Confirmar (dá para trocar e confirmar de novo até entregar). Tesourinha corta a alternativa descartada. Sem correção durante a prova, como no dia real.</p>
          </>; })()}
        <div className="mt-5 flex flex-wrap gap-2 sm:gap-3">
          <button onClick={() => setIdx(i => Math.max(0, i - 1))} disabled={idx === 0}
            className="flex items-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            <ChevronLeft size={18} /> Anterior</button>
          <button onClick={() => salvar(q, { marcada_revisar: !q.marcada_revisar })} aria-pressed={q.marcada_revisar}
            className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-sm font-semibold ${
              q.marcada_revisar ? "border-amber-300 bg-amber-50 text-amber-800"
              : "border-slate-200 text-slate-700 hover:bg-slate-50"}`}>
            <Bookmark size={16} /> {q.marcada_revisar ? "Marcada p/ revisar" : "Marcar p/ revisar"}</button>
          {idx < questoes.length - 1
            ? <button onClick={() => setIdx(i => i + 1)}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 py-3 font-semibold text-white hover:bg-violet-700">
                Próxima questão <ChevronRight size={18} /></button>
            : <button onClick={() => setConfirmEntregar(true)}
                className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 font-semibold text-white hover:bg-emerald-700">
                <Flag size={16} /> Entregar prova</button>}
        </div>
        <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4">
          <span className="text-xs text-slate-400">Suas respostas são salvas automaticamente. Se sair, a prova continua aqui para retomar — mas o relógio não para. Como visitante, a retomada é neste navegador.</span>
          <button onClick={() => setConfirmAbandonar(true)}
            className="flex items-center gap-1.5 text-xs font-semibold text-red-700 hover:underline">
            <Trash2 size={14} /> Abandonar simulado</button>
        </div>
      </div>

      {confirmEntregar && <div className="fixed inset-0 z-[90] grid place-items-center bg-slate-900/50 p-4" onClick={() => setConfirmEntregar(false)}>
        <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e => e.stopPropagation()}>
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-emerald-100 text-emerald-700"><ClipboardCheck size={22} /></div>
          <h3 className="mt-4 text-center text-lg font-bold text-slate-900">Entregar a prova?</h3>
          <p className="mt-2 text-center text-sm leading-6 text-slate-600">
            {respondidas} {plural(respondidas,"respondida","respondidas")} de {questoes.length}
            {emBranco > 0 && <> · <b className="text-red-700">{emBranco} em branco</b> (branco conta como erro)</>}
            {marcadas > 0 && <> · {marcadas} {plural(marcadas,"marcada","marcadas")} para revisar</>}.
            {" "}Faltam <b>{hms(restante)}</b>. Depois de entregar não dá para mudar resposta.</p>
          <div className="mt-6 grid grid-cols-2 gap-3">
            <button autoFocus onClick={() => setConfirmEntregar(false)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar prova</button>
            <button onClick={() => entregar()} disabled={busy} className="rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
              {busy ? "Corrigindo…" : "Entregar"}</button>
          </div>
        </div></div>}
      {confirmAbandonar && <div className="fixed inset-0 z-[90] grid place-items-center bg-slate-900/50 p-4" onClick={() => !busy && setConfirmAbandonar(false)}>
        <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e => e.stopPropagation()}>
          <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={22} /></div>
          <h3 className="mt-4 text-center text-lg font-bold text-slate-900">Abandonar este simulado?</h3>
          <p className="mt-2 text-center text-sm leading-6 text-slate-600">
            As {respondidas} {plural(respondidas,"resposta marcada será descartada","respostas marcadas serão descartadas")} e nada fica registrado no seu estudo.
            Se só precisa parar um pouco, feche a página: a prova fica salva para retomar neste aparelho (o relógio continua).</p>
          {erro && <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm font-medium text-red-800">{erro}</p>}
          <div className="mt-6 grid grid-cols-2 gap-3">
            <button autoFocus onClick={() => setConfirmAbandonar(false)} disabled={busy} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Continuar prova</button>
            <button onClick={abandonar} disabled={busy} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">{busy ? "Abandonando…" : "Abandonar"}</button>
          </div>
        </div></div>}
    </div>;
  }

  // ---------------------------------------------------------- início + histórico
  const melhor = historico.reduce((m, s) => Math.max(m, s.nota ?? 0), 0);
  return <div className="space-y-4">
    {erro && <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-red-50 p-4 text-sm font-medium text-red-800"><span>{erro}</span><button onClick={load} className="shrink-0 rounded-full bg-red-600 px-3 py-1.5 text-xs font-bold text-white">Tentar de novo</button></div>}
    <div className={`${card} sm:p-6`}>
      <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-violet-700">
        <AlarmClock size={16} className="shrink-0" /> Simulado estilo prova{concurso ? ` · ${[concurso.nome, concurso.cargo].filter(Boolean).join(" ")}${concurso.banca ? ` (${concurso.banca})` : ""}` : ""}</div>
      <h1 className="mt-2 text-[26px] font-extrabold leading-tight tracking-tight sm:text-[32px]">60 questões, 3 horas, nota de 0 a 100</h1>
      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl bg-slate-50 p-4"><div className="font-bold">Conhecimentos Gerais · 20 questões · peso 1</div>
          <p className="mt-1 text-sm leading-6 text-slate-600">{concurso?.materias?.length ? concurso.materias.slice(0, 3).join(", ") : "Conhecimentos gerais do seu edital"}. Vale até 20 pontos.</p></div>
        <div className="rounded-xl bg-slate-50 p-4"><div className="font-bold">Conhecimentos Específicos · 40 questões · peso 2</div>
          <p className="mt-1 text-sm leading-6 text-slate-600">{(concurso?.materias?.length ?? 0) > 3 ? concurso!.materias.slice(3).join(", ") : "Conhecimentos específicos do seu edital"}. Vale até 80 pontos.</p></div>
      </div>
      <ul className="mt-4 list-disc space-y-1.5 pl-5 text-sm leading-6 text-slate-600">
        <li>Sem correção durante a prova e sem pausa no relógio — igual ao dia real. Ao zerar o tempo, entrega sozinho.</li>
        <li>Questão em branco conta como erro. Você pode marcar para revisar e trocar resposta até entregar.</li>
        <li>A montagem prioriza <b>questões oficiais da banca</b> e as que você ainda não respondeu, completando com inéditas e seu material.</li>
        <li>Ao entregar, as respostas ficam registradas no seu estudo e os erros vão para a revisão espaçada. Como visitante, o registro fica neste navegador — com conta, acompanha você em qualquer aparelho.</li>
      </ul>
      <button onClick={iniciar} disabled={busy}
        className="mt-6 flex items-center gap-2 rounded-xl bg-violet-600 px-6 py-4 font-semibold text-white shadow-sm hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
        <Play size={18} /> {busy ? "Montando sua prova…" : "Iniciar simulado"}</button>
      <p className="mt-3 text-xs text-slate-400">Reserve as 3 horas de uma vez: é o treino de ritmo que mais se aproxima da prova de fevereiro.</p>
    </div>

    <div className={card}>
      <div className="flex items-center justify-between gap-2">
        <div className="font-bold">Histórico de simulados</div>
        <button onClick={loadHistorico} className="flex items-center gap-1 text-xs text-slate-500 hover:text-violet-600">
          <RefreshCw size={14} className="shrink-0" /> Atualizar</button>
      </div>
      {historico.length === 0
        ? <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-violet-50 p-4">
            <p className="min-w-0 flex-1 basis-64 text-sm leading-6 text-slate-700">
              Nenhum simulado entregue ainda. O primeiro vira seu termômetro — a meta de trabalho é
              <b> 32 a 34 acertos nas 40 de Específicos</b>. Reserve 3 horas e comece quando puder terminar de uma vez.
            </p>
            <button onClick={iniciar} disabled={busy}
              className="flex shrink-0 items-center gap-2 rounded-xl bg-violet-700 px-5 py-3 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
              <Play size={16} /> {busy ? "Montando…" : "Fazer o primeiro"}
            </button>
          </div>
        : <>
          <p className="mt-2 text-sm text-slate-600">{historico.length} {plural(historico.length,"simulado","simulados")} · melhor nota <b>{melhor}/100</b>
            {historico.length > 1 && <> · último <b>{historico[0].nota}/100</b></>}</p>
          <div className="mt-3 space-y-2">{historico.map(s => (
            <button key={s.id} onClick={() => abrirHistorico(s.id)} disabled={busy}
              className="flex w-full flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3 text-left transition hover:border-violet-400 hover:bg-violet-50 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
              <div className="min-w-0">
                <div className="break-words text-sm font-bold text-slate-800">
                  {s.entregue_em ? new Date(s.entregue_em).toLocaleDateString("pt-BR") : ""} · nota {s.nota}/{s.nota_maxima}</div>
                <div className="text-xs text-slate-500">Gerais {s.acertos_gerais}/{s.total_gerais} · Específicos {s.acertos_especificos}/{s.total_especificos}
                  {" "}· {tempoLegivel(s.tempo_usado_segundos)}{s.tempo_esgotado ? " · tempo esgotado" : ""}</div>
              </div>
              <div className="h-2 w-28 shrink-0 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-2 rounded-full ${(s.nota ?? 0) < 50 ? "bg-red-500" : (s.nota ?? 0) < 75 ? "bg-amber-500" : "bg-emerald-500"}`}
                  style={{ width: `${s.nota_maxima ? Math.min(100, (s.nota ?? 0) / s.nota_maxima * 100) : 0}%`, minWidth: (s.nota ?? 0) > 0 ? 6 : 0 }} /></div>
            </button>))}</div>
        </>}
    </div>
  </div>;
}
