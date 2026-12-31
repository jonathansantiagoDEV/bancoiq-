"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft, BookOpen, CalendarClock, CheckCircle2, ChevronRight, Clock3,
  Highlighter, Layers, ListChecks, Map as MapIcon, NotebookPen, Play,
  Plus, RotateCcw, Scale, Search, SearchX, Target, Trash2, X,
} from "lucide-react";
import { rolarParaTopo } from "../lib/rolagem";
import { MATERIAS_DPE, disciplinaEditalDpe } from "../lib/concurso";
import { canonBusca, casaBusca, leisDoCatalogoLocal, melhorResultado, ordenarLeis } from "../lib/busca-global";

// Cockpit do tópico + tela Hoje + busca global (Ctrl+K).
// Identidade visual do BancoIQ (azul/slate, claro/escuro): só a estrutura
// é nova — tópico do edital reunindo lei, questões, notas, mapa e score.

type Componente = { nome: string; pontos: number; maximo: number; explicacao: string };
export type TopicoScore = {
  disciplina: string; topico: string; questoes: number; tentativas: number;
  acertos: number; erros: number; taxa_acerto: number | null;
  respondidas: number; ultima_pratica: string | null;
  revisao_ativas: number; revisao_vencidas: number; revisao_concluidas: number;
  proxima_revisao: string | null; score: number | null; status: string;
  a_classificar?: boolean;
  componentes: Componente[]; motivo: string;
};
type ItemHoje = {
  tipo: string; titulo: string; disciplina: string; topico: string;
  motivo: string; minutos: number; score?: number | null;
  acao: { tipo: string; ids?: number[]; rotulo?: string; disciplina?: string;
          topico?: string; itens?: ItemRevisao[] };
};
type ItemRevisao = {
  id: number; tipo: string; ref: string; titulo: string; disciplina: string;
  topico: string; etapa: number; intervalo_dias: number;
  vencimento: string | null; concluido: boolean;
};
type Detalhe = TopicoScore & {
  sessao_ids: number[]; erros_ids: number[];
  leis: { key: string; titulo: string }[];
  anotacoes: { client_id: string; grupo: string; scope: string; cor: string;
               tipo: string; texto: string; nota: string; rotulo: string }[];
  mapas: { id: number; titulo: string; disciplina: string }[];
  erros_recentes: { question_id: number; statement: string;
                    quando: string | null; legal_basis: string }[];
  nota: string; nota_atualizada_em: string | null;
  itens_revisao: ItemRevisao[];
};

export type AcoesCockpit = {
  onDisciplina?: (disciplina: string) => void;
  onQuestoes: (ids: number[], titulo: string) => void;
  onLei: (key: string, linha?: number | null) => void;
  onQuestao: (id: number) => void;
  onMapas: () => void;
  onTopico: (disciplina: string, topico: string) => void;
};

const SIGLAS: Record<string, string> = {
  "Língua Portuguesa": "PORT", "Legislação da Defensoria": "LEG",
  "Conhecimentos Jurídicos e Institucionais": "CJI",
  "Administração Pública Aplicada às Defensorias": "ADM",
  "Direito do Consumidor": "CDC", "Direito Constitucional": "DCON",
  "Direito Administrativo": "DADM", "Direitos Humanos": "DH",
  "Direito da Criança e do Adolescente": "ECA", "Direito do Idoso": "IDOSO",
  "Direito da Pessoa com Deficiência": "PCD", "Direito da Mulher": "MULHER",
  "Direito da Pessoa em Situação de Rua": "RUA",
};
const semAcentoSigla = (v: string) => v.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const sigla = (d: string) => {
  if (SIGLAS[d]) return SIGLAS[d];
  const n = semAcentoSigla(d || "");
  // Variantes do nome no acervo não podem virar sigla improvisada
  // (ex.: "Direito da Criança e Adolescente" -> DCA, baixo contraste
  // e fora do edital; o certo é ECA).
  if (n.includes("crianca") && n.includes("idoso")) return "VULN";
  if (n.includes("crianca") || n.includes("adolescente")) return "ECA";
  if (n.includes("conhecimentos juridicos")) return "CJI";
  if (n.includes("administracao publica")) return "ADM";
  if (n.includes("constitucional")) return "DCON";
  if (n.includes("administrativo")) return "DADM";
  if (n.includes("consumidor")) return "CDC";
  if (n.includes("direitos humanos")) return "DH";
  if (n.includes("deficiencia")) return "PCD";
  if (n.includes("situacao de rua")) return "RUA";
  if (n.includes("portuguesa")) return "PORT";
  if (n.includes("legislacao")) return "LEG";
  if (n.includes("idoso")) return "IDOSO";
  if (n.includes("mulher")) return "MULHER";
  return (d || "?").split(/\s+/).filter((w) => !/^(de|da|do|das|dos|e|a|o)$/i.test(w))
    .map((w) => w[0]).join("").slice(0, 4).toUpperCase();
};
const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
const fmtNum = (n: number) => n.toLocaleString("pt-BR");
const ehNaoClassificado = (v: string) =>
  /não classificado|a classificar|sem classifica/i.test(v || "");
const rotuloDisciplina = (v: string) =>
  ehNaoClassificado(v) ? "Assuntos a classificar" : v;
// Edital DPE-PB são 9 matérias/blocos: criança/adolescente, idoso, PcD,
// mulher e pessoa em situação de rua são subtemas de UM bloco só. A
// classificação interna segue separada; só a contagem exibida agrupa.
const blocoEdital = (v: string) =>
  /crianca|adolescente|idoso|deficiencia|mulher|situacao de rua/
    .test(semAcentoSigla(v || "")) ? "Grupos vulneráveis" : v;
const contarBlocos = (nomes: string[]) =>
  new Set(nomes.map(blocoEdital)).size;
const rotuloTopico = (t: { disciplina: string; topico: string }) =>
  ehNaoClassificado(t.topico) || ehNaoClassificado(t.disciplina)
    ? "Assuntos a classificar" : t.topico;
const fmtDuracao = (min: number) => min >= 60
  ? `${Math.floor(min / 60)}h${String(min % 60).padStart(2, "0")}` : `${min}min`;

function alunoLocal() {
  try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; }
}
const comAluno = (url: string) => `${url}${url.includes("?") ? "&" : "?"}aluno=${alunoLocal()}`;
const fmtData = (iso: string | null) => {
  if (!iso) return "sem registro";
  const puro = /^\d{4}-\d{2}-\d{2}$/.test(iso);
  const d = new Date(puro ? iso + "T12:00:00"
    : /Z$|[+-]\d{2}:?\d{2}$/.test(iso) ? iso : iso + "Z");
  return Number.isNaN(d.getTime()) ? "sem registro" : d.toLocaleDateString("pt-BR");
};
const isoHoje = () => { const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`; };
const idContaLocal = () => { try {
  // Dono exato (ciclo 36): logado e user:<id>; sem id nao cai no
  // aluno/e-mail, que misturava cache/bloco de outra conta.
  const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
  return localStorage.getItem("bancoiq_token") && u?.id ? String(u.id) : "";
} catch { return ""; } };
const COR_ROTULO: Record<string,string> = { yellow:"amarelo", amarelo:"amarelo",
  purple:"roxo", violet:"roxo", roxo:"roxo", red:"vermelho", vermelho:"vermelho",
  green:"verde", verde:"verde", blue:"azul", azul:"azul", pink:"rosa", rosa:"rosa",
  orange:"laranja", laranja:"laranja" };

const STATUS: Record<string, { rotulo: string; classe: string; barra: string }> = {
  sem_dados: { rotulo: "Sem dados", classe: "bg-slate-100 text-slate-600", barra: "bg-slate-300" },
  critico: { rotulo: "Crítico", classe: "bg-red-50 text-red-700", barra: "bg-red-500" },
  poucos_dados: { rotulo: "Poucos dados", classe: "bg-slate-100 text-slate-600", barra: "bg-slate-400" },
  atencao: { rotulo: "Atenção", classe: "bg-amber-50 text-amber-800", barra: "bg-amber-500" },
  bom: { rotulo: "Bom", classe: "bg-violet-50 text-violet-700", barra: "bg-violet-500" },
  forte: { rotulo: "Forte", classe: "bg-emerald-50 text-emerald-700", barra: "bg-emerald-500" },
};

export function ScoreAnel({ score, status, tamanho = 64 }: {
  score: number | null; status: string; tamanho?: number;
}) {
  const traco = Math.max(5, Math.round(tamanho * 0.09));
  const r = (tamanho - traco) / 2 - 1;
  const circ = 2 * Math.PI * r;
  const frac = score === null ? 0 : Math.min(100, Math.max(0, score)) / 100;
  const cor = status === "critico" ? "#ef4444" : status === "atencao" ? "#f59e0b"
    : status === "bom" ? "#7c3aed" : status === "forte" ? "#10b981" : "#cbd5e1";
  // Em anel pequeno, "SEM DADOS" não cabe dentro do círculo: mostra só o traço
  // (o chip de status ao lado já diz "Sem dados"). Nada fica cortado.
  const rotulo = score === null ? (tamanho >= 64 ? "sem dados" : "") : (tamanho >= 64 ? "pontos" : "pts");
  return (
    <div className="relative shrink-0" style={{ width: tamanho, height: tamanho }}
         role="img" aria-label={score === null ? "Pontuação sem dados" : `Pontuação ${score} de 100`}>
      <svg width={tamanho} height={tamanho} viewBox={`0 0 ${tamanho} ${tamanho}`}
           className="-rotate-90 overflow-visible" aria-hidden="true">
        <circle cx={tamanho / 2} cy={tamanho / 2} r={r} fill="none"
                stroke="#e2e8f0" strokeWidth={traco} />
        {frac > 0 && <circle cx={tamanho / 2} cy={tamanho / 2} r={r} fill="none"
                stroke={cor} strokeWidth={traco} strokeLinecap="round"
                strokeDasharray={circ} strokeDashoffset={circ * (1 - frac)} />}
      </svg>
      <div className="absolute inset-0 grid place-items-center px-1 text-center">
        <div className="min-w-0">
          <div className="font-extrabold leading-none text-slate-900"
               style={{ fontSize: Math.max(15, Math.round(tamanho * 0.3)) }}>
            {score === null ? "—" : score}
          </div>
          {rotulo && <div className="mt-0.5 font-semibold uppercase leading-none tracking-wide text-slate-600"
               style={{ fontSize: Math.max(8, Math.round(tamanho * 0.115)) }}>
            {rotulo}
          </div>}
        </div>
      </div>
    </div>
  );
}

function useApi(api: string, authToken: string) {
  return useCallback(async (path: string, init?: RequestInit) => {
    const r = await fetch(comAluno(`${api}${path}`), {
      ...init,
      headers: { "Content-Type": "application/json",
                 ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
                 ...(init?.headers || {}) },
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.detail || `HTTP ${r.status}`);
    return j;
  }, [api, authToken]);
}

// ------------------------------------------------------------------ Hoje
export function TelaHoje({ api, authToken, acoes, presetDpe = false, disciplinaGenerica = "", materiasEdital = [], metaLocalMin = 0 }: {
  api: string; authToken: string; acoes: AcoesCockpit;
  presetDpe?: boolean; disciplinaGenerica?: string; materiasEdital?: string[];
  // Meta diária gravada no concurso deste aparelho: a fila usa ela quando
  // o servidor ainda não tem a meta (visitante), sem inventar meta nova.
  metaLocalMin?: number;
}) {
  const chamar = useApi(api, authToken);
  const [dados, setDados] = useState<any>(null);
  const [disciplinas, setDisciplinas] = useState<any[]>([]);
  const [erro, setErro] = useState("");
  const [feitos, setFeitos] = useState<Set<number>>(new Set());
  const [esperaSeg, setEsperaSeg] = useState(0);
  useEffect(() => {
    if (dados) return;
    const inicio = Date.now();
    const t = window.setInterval(
      () => setEsperaSeg(Math.floor((Date.now() - inicio) / 1000)), 500);
    return () => window.clearInterval(t);
  }, [dados]);
  const carregar = useCallback(() => {
    // conteúdo progressivo: mostra a última fila guardada na hora e
    // atualiza em segundo plano (1ª abertura não fica no esqueleto)
    const chaveCache = `bancoiq_hoje_cache_${authToken ? "conta" : "visitante"}_${authToken ? idContaLocal() : alunoLocal()}`;
    try {
      const cache = chaveCache.endsWith("_") ? null
        : JSON.parse(localStorage.getItem(chaveCache) || "null");
      if (cache && cache.dados) { setDados(cache.dados); setDisciplinas(cache.dados.disciplinas || []); }
    } catch {}
    // P1.7: "hoje" no fuso do aparelho (Fortaleza), não no UTC do servidor
    chamar(`/hoje?tz_offset_minutos=${-new Date().getTimezoneOffset()}${presetDpe ? "&preset=dpe-pb" : disciplinaGenerica ? `&disciplina=${encodeURIComponent(disciplinaGenerica)}` : ""}`).then((j) => {
      setDados(j); setDisciplinas(j.disciplinas || []); setErro("");
      try { if(!chaveCache.endsWith("_")) localStorage.setItem(chaveCache,
        JSON.stringify({ dados: j, em: Date.now() })); } catch {}
    }).catch((e) => setErro(
      e instanceof TypeError ? "Servidor acordando… mostrando a última fila guardada."
                             : e.message));
  }, [chamar, authToken, presetDpe, disciplinaGenerica]);
  useEffect(() => { carregar(); }, [carregar]);
  const [blocoCronograma, setBlocoCronograma] = useState<string>("");
  useEffect(() => {
    const ler = () => {
      try {
        const dono = idContaLocal() ? `user:${idContaLocal()}` : `aluno:${alunoLocal()}`;
        {
          const v = JSON.parse(localStorage.getItem(`bancoiq_proximo_bloco_${dono}`) || "null");
          // Fonte única é o cronograma (page.tsx): aceita o bloco vigente
          // dele; bloco de dia já passado sem cronograma não manda.
          // Cronograma de 76 dias é só do preset DPE-PB: visitante e
          // outro concurso não herdam a matéria dele.
          if (presetDpe && v?.disciplina && (v.cronograma || !v.data || v.data === isoHoje())) {
            setBlocoCronograma(v.disciplina); return;
          }
        }
      } catch {}
    };
    ler();
    const aoEvento = (e: Event) => {
      const d = (e as CustomEvent).detail;
      if (presetDpe && d?.disciplina) setBlocoCronograma(d.disciplina);
    };
    window.addEventListener("bancoiq:proximo-bloco", aoEvento);
    window.addEventListener("storage", ler);
    return () => { window.removeEventListener("bancoiq:proximo-bloco", aoEvento);
      window.removeEventListener("storage", ler); };
  }, [presetDpe]);

  const concluirGrifo = async (item: ItemRevisao) => {
    try {
      await chamar(`/revisao/itens/${item.id}/concluir`, { method: "POST" });
      setFeitos((s) => new Set(s).add(item.id));
    } catch { /* mantém na tela para tentar de novo */ }
  };

  if (erro && !dados) return <div role="alert" className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
    <div className="font-bold">Hoje</div>
    <p className="mt-2 text-sm leading-6 text-slate-600">Não consegui carregar a fila de hoje. {erro} Sua fila não foi apagada — é a conexão com o servidor.</p>
    <button onClick={carregar} className="mt-3 inline-flex h-11 items-center rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800">Tentar de novo</button></div>;
  if (!dados) return <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
    <div className="font-bold">Hoje</div>
    <p role="status" className="mt-2 flex items-center gap-2 text-sm font-semibold text-slate-600">
      <span className="h-2.5 w-2.5 animate-ping rounded-full bg-violet-600"/>
      Montando sua fila… {esperaSeg}s{esperaSeg >= 4 ? " (servidor acordando: a primeira abertura do dia é a lenta; depois fica guardada neste aparelho)" : ""}
    </p>
    <div className="mt-3 space-y-2" aria-hidden="true">
      {[0, 1].map((i) => <div key={i} className="h-9 animate-pulse rounded-xl bg-slate-100" />)}
    </div></div>;

  const itens: ItemHoje[] = dados.itens || [];
  const avisoErroCache = erro ? <div role="alert" className="flex flex-wrap items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900">
    <span className="min-w-0 flex-1 basis-56"><b>Sem conexão agora:</b> mostrando a última fila guardada neste aparelho. {erro}</span>
    <button onClick={carregar} className="inline-flex h-11 shrink-0 items-center rounded-xl bg-amber-600 px-4 text-sm font-bold text-white hover:bg-amber-700">Tentar de novo</button></div> : null;
  const ind = dados.indicadores || {};
  const cards = [
    { rotulo: "Revisões hoje", valor: ind.revisoes_hoje ?? 0, destaque: true,
      dica: ind.revisoes_hoje ? (ind.revisoes_hoje === 1 ? "vencida esperando" : "vencidas esperando") : "nada vencido agora" },
    { rotulo: "Tempo em questões (7 dias)",
      valor: fmtDuracao(ind.minutos_semana || 0),
      dica: ind.minutos_semana ? "questões/sessões registradas" : "sem tempo registrado ainda" },
    { rotulo: "Questões hoje", valor: ind.questoes_hoje ?? 0,
      dica: ind.questoes_hoje ? "respondidas hoje" : "nenhuma ainda hoje" },
    { rotulo: "Acerto em questões",
      valor: ind.acerto_pct === null || ind.acerto_pct === undefined ? "sem respostas" : `${ind.acerto_pct}%`,
      dica: ind.acerto_pct === null || ind.acerto_pct === undefined
        ? "nasce da primeira questão" : "sobre as tentativas" },
  ];
  // Uma entrada por matéria/bloco do edital: o bloco de vulneráveis tem
  // nome próprio no edital e subtemas separados no acervo — casar só pelo
  // nome exato apagava o bloco da tela (8 cartões em vez de 9).
  const disciplinasEdital = materiasEdital.flatMap((materia) => {
    const partes = disciplinas.filter((d) => d.disciplina === materia
      || (presetDpe && blocoEdital(materia) === "Grupos vulneráveis" && blocoEdital(d.disciplina) === "Grupos vulneráveis"));
    if (!partes.length) return [];
    const notas = partes.map((d) => d.score_medio).filter((v) => v !== null && v !== undefined);
    return [{ disciplina: materia,
      score_medio: notas.length ? Math.round(notas.reduce((a, b) => a + b, 0) / notas.length) : null,
      revisao_vencidas: partes.reduce((n, d) => n + (d.revisao_vencidas || 0), 0) }];
  });
  const materiaDoDia = presetDpe
    ? (blocoCronograma || (dados.disciplina_do_dia as string | undefined))
    : (disciplinaGenerica || undefined);
  const metaMin = dados.meta_minutos > 0 ? dados.meta_minutos
    : (metaLocalMin > 0 ? Math.round(metaLocalMin) : null);
  const somaItens = itens.reduce((n, i) => n + (Number(i.minutos) || 0), 0);
  // A soma exibida é a dos blocos listados (não um total solto do
  // backend que não fecha com a lista).
  const totalEst = itens.length ? somaItens : (dados.total_estimado || 0);
  const faltamFila = metaMin ? Math.max(0, metaMin - totalEst) : 0;
  return (
    <div className="space-y-3.5 sm:space-y-4">
    {avisoErroCache}
    {/* Saudação/H1 e data ficam no topo da tela Hoje (page.tsx), antes do Próximo bloco — aqui não repete. */}
    {/* Conta nova: KPI todo zerado não aparece — número nasce do primeiro estudo. */}
    {(ind.revisoes_hoje || ind.minutos_semana || ind.questoes_hoje || (ind.acerto_pct !== null && ind.acerto_pct !== undefined)) ? <div className="grid grid-cols-2 gap-2.5 xl:grid-cols-4">
      {cards.map((c) => (
        <div key={c.rotulo} className={`kpi-hoje min-w-0 overflow-hidden rounded-2xl border p-3.5 shadow-sm sm:p-4 ${c.destaque ? "kpi-destaque border-violet-600 bg-violet-600 text-white" : "border-slate-200/70 bg-white"}`}>
          <div className={`break-words text-[11px] font-semibold uppercase tracking-wider ${c.destaque ? "text-violet-100" : "text-slate-600"}`}>{c.rotulo}</div>
          <div className="mt-2 flex min-w-0 items-baseline gap-2">
            <span className={`min-w-0 break-words font-mono text-xl font-extrabold leading-none sm:text-2xl ${c.destaque ? "text-white" : "text-slate-900"}`}>{c.valor}</span>
            <span className={`min-w-0 break-words text-[11px] leading-snug ${c.destaque ? "text-violet-100" : "text-slate-500"}`}>{c.dica}</span>
          </div>
        </div>
      ))}
    </div> : null}
    {disciplinasEdital.length > 0 && (
      <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 className="text-base font-bold text-slate-900 sm:text-lg">Matérias do edital <span className="text-sm font-semibold text-slate-600">{presetDpe ? contarBlocos(disciplinasEdital.map((d) => d.disciplina)) : disciplinasEdital.length}</span></h2>
          <span className="hidden text-xs text-slate-500 sm:inline">toque para abrir</span>
        </div>
        <div className="mt-3 flex flex-wrap gap-2">
          {disciplinasEdital.map((d) => (
            <button key={d.disciplina} onClick={() => acoes.onDisciplina?.(d.disciplina)}
              title={rotuloDisciplina(d.disciplina)}
              className="inline-flex min-h-[44px] max-w-full items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left transition hover:border-violet-300 hover:bg-violet-50">
              <span className="sigla-disciplina shrink-0 rounded-md px-1.5 py-0.5 text-[11px] font-extrabold tracking-wide">{sigla(d.disciplina)}</span>
              <span className="min-w-0 break-words text-[13px] font-semibold leading-snug text-slate-800">{presetDpe && blocoEdital(d.disciplina) === "Grupos vulneráveis" ? "Grupos vulneráveis" : rotuloDisciplina(d.disciplina)}</span>
              <b className="shrink-0 font-mono text-sm text-slate-900">{d.score_medio === null || d.score_medio === undefined ? "—" : d.score_medio}</b>
              {d.revisao_vencidas > 0 && <span className="shrink-0 rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-bold text-red-700">{d.revisao_vencidas} vencida{d.revisao_vencidas>1?"s":""}</span>}
            </button>
          ))}
        </div>
      </div>
    )}
    {/* Conta nova sem concurso/acervo: fila vazia não vira cartão — o cartão "Comece por aqui" (page.tsx) já diz o passo. */}
    {(itens.length > 0 || materiaDoDia || disciplinas.length > 0 || metaMin) ? <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-extrabold tracking-tight text-slate-900">Fila do dia <span className="text-sm font-semibold text-slate-500">· revisões e pontos fracos</span></h2>
        <div className="rounded-full bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800">
          {metaMin ? `Fila: ${totalEst} de ${metaMin} min` : `Fila: ${totalEst} min`}
        </div>
      </div>
      {metaMin ? <div className="mt-3 h-2 rounded-full bg-slate-100" role="progressbar"
        aria-valuenow={Math.min(metaMin, totalEst)} aria-valuemin={0} aria-valuemax={metaMin}
        aria-label={`Fila do dia: ${totalEst} de ${metaMin} minutos`}>
        <div className="h-2 rounded-full bg-violet-500"
             style={{ width: `${Math.min(100, totalEst / metaMin * 100)}%` }} />
      </div> : null}
      <p className="mt-2 text-xs leading-5 text-slate-500">
        {itens.length
          ? <>{itens.length} {plural(itens.length,"bloco","blocos")} do plano de hoje
              {!metaMin
                ? <> · sem meta definida.</>
                : faltamFila > 0
                ? <> · <b>faltam {faltamFila} min</b> para a meta.</>
                : <> · fecha a meta de hoje.</>}</>
          : <>{metaMin ? "Fila vazia; o cronograma do dia completa a meta." : "Fila vazia; defina sua meta para montar o dia."}</>}
      </p>
      {itens.length === 0
        ? <div className="mt-4">
            <p className="text-sm leading-6 text-slate-600">
              Nada vencido e nenhum tópico fraco medido ainda.
              {materiaDoDia && <> Comece pela matéria do dia: <b>{rotuloDisciplina(materiaDoDia)}</b>.</>}
              {disciplinas.length > 0 && (() => { const tot = disciplinas.reduce((n,d)=>n+(d.questoes||0),0);
                const blocos = contarBlocos(disciplinas.map((d) => d.disciplina));
                return <> Seu acervo tem {tot} {plural(tot,"questão","questões")} em {blocos} {plural(blocos,"matéria","matérias")} do edital.</>; })()}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {materiaDoDia && acoes.onDisciplina &&
                <button onClick={() => acoes.onDisciplina!(materiaDoDia)}
                  className="inline-flex h-11 items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700">
                  <Play size={16} /> Estudar {rotuloDisciplina(materiaDoDia)}</button>}
              {disciplinas[0] && acoes.onDisciplina &&
                <button onClick={() => acoes.onDisciplina!(disciplinas[0].disciplina)}
                  className="inline-flex h-11 items-center rounded-xl border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-violet-50">
                  Abrir {rotuloDisciplina(disciplinas[0].disciplina)}</button>}
            </div></div>
        : <ol className="mt-2 divide-y divide-slate-100">
            {itens.map((item, i) => (
              <li key={i} className="flex flex-wrap items-center gap-3 py-3">
                <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-violet-50 text-sm font-bold text-violet-700">
                  {i + 1}
                </span>
                <div className="min-w-0 flex-1 basis-56">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">{item.titulo}</span>
                    {item.score !== undefined && item.score !== null &&
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-700">
                        pontuação {item.score}
                      </span>}
                    <span className="flex items-center gap-1 text-xs text-slate-500">
                      <Clock3 size={14} /> ~{item.minutos} min
                    </span>
                  </div>
                  <p className="mt-1 text-sm leading-5 text-slate-600">{item.motivo}</p>
                  {item.acao.tipo === "itens" && (
                    <ul className="mt-2 space-y-1.5">
                      {(item.acao.itens || []).map((g) => (
                        <li key={g.id} className="flex items-center gap-2 text-sm">
                          <Highlighter size={14} className="shrink-0 text-amber-500" />
                          <span className={`min-w-0 flex-1 break-words ${feitos.has(g.id) ? "text-slate-500 line-through" : "text-slate-700"}`}>
                            {g.titulo || "Grifo"}
                          </span>
                          {!feitos.has(g.id) &&
                            <button onClick={() => concluirGrifo(g)}
                              className="inline-flex min-h-[44px] shrink-0 items-center rounded-xl border border-emerald-200 px-3 text-xs font-semibold text-emerald-700 hover:bg-emerald-50">
                              Revisei
                            </button>}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                {item.acao.tipo === "questoes" && (
                  <button onClick={() => acoes.onQuestoes(item.acao.ids || [],
                                    item.acao.rotulo || item.titulo)}
                    className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700">
                    <Play size={16} /> Começar
                  </button>
                )}
                {item.acao.tipo === "topico" && (
                  <button onClick={() => acoes.onTopico(item.disciplina, item.topico)}
                    className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700">
                    <Play size={16} /> Começar
                  </button>
                )}
                {!["questoes","topico","itens"].includes(item.acao.tipo) &&
                  (item.disciplina && item.topico
                    ? <button onClick={() => acoes.onTopico(item.disciplina, item.topico)}
                        className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700">
                        <Play size={16} /> Começar</button>
                    : item.disciplina && acoes.onDisciplina
                    ? <button onClick={() => acoes.onDisciplina!(item.disciplina)}
                        className="inline-flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700">
                        <Play size={16} /> Começar</button>
                    : null)}
              </li>
            ))}
          </ol>}
    </div> : null}
    </div>
  );
}

// --------------------------------------------------------------- Tópicos
export function TelaTopicos({ api, authToken, acoes, abrir, disciplinaInicial, onAtivarBase, ativandoBase, preset = "" }: {
  api: string; authToken: string; acoes: AcoesCockpit; onAtivarBase?: () => void; ativandoBase?: boolean;
  preset?: string;
  abrir: { disciplina: string; topico: string; nonce: number } | null;
  disciplinaInicial?: { nome: string; nonce: number } | null;
}) {
  const chamar = useApi(api, authToken);
  // S-358 (pedido direto John): no preset DPE-PB, Disciplinas apresenta
  // os 9 blocos do edital na ordem do edital (nome igual ao cronograma);
  // subtemas vulneraveis agregam no bloco unico so na exibicao/filtro,
  // sem apagar classificacao nem questoes. Outro concurso nao herda.
  const ehDpe = preset === "dpe-pb";
  const disciplinaBloco = (nome: string) => ehDpe ? disciplinaEditalDpe(nome) : nome;
  const ordemBloco = (nome: string) => {
    const i = ehDpe ? MATERIAS_DPE.indexOf(nome) : -1;
    return i >= 0 ? i : MATERIAS_DPE.length + 1;
  };
  const [lista, setLista] = useState<TopicoScore[]>([]);
  const [disciplinas, setDisciplinas] = useState<any[]>([]);
  const [filtroDisciplina, setFiltroDisciplina] = useState("todas");
  const [busca, setBusca] = useState("");
  const [filtroStatus, setFiltroStatus] = useState("todos");
  const [mostrarSemClasse, setMostrarSemClasse] = useState(false);
  const [limite, setLimite] = useState(60);
  const [detalhe, setDetalhe] = useState<Detalhe | null>(null);
  const [abrindoTopico, setAbrindoTopico] = useState("");
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  const [nota, setNota] = useState("");
  const [notaMsg, setNotaMsg] = useState("");
  const [notaErro, setNotaErro] = useState(false);
  const [salvandoNota, setSalvandoNota] = useState(false);
  const [notaSalva, setNotaSalva] = useState("");
  const [grifoMsg, setGrifoMsg] = useState("");
  const [custom, setCustom] = useState<{ disciplina: string; topico: string }[]>([]);
  const [formAberto, setFormAberto] = useState<"" | "nova" | "lote">("");
  const [novaDisciplina, setNovaDisciplina] = useState("");
  const [novoTopico, setNovoTopico] = useState("");
  const [loteTexto, setLoteTexto] = useState("");
  const [customMsg, setCustomMsg] = useState("");
  const chaveCustom = `bancoiq_topicos_custom_${idContaLocal() || alunoLocal()}`;
  useEffect(() => {
    try { const v = localStorage.getItem(chaveCustom); if (v) setCustom(JSON.parse(v)); } catch {}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chaveCustom]);
  const salvarCustom = (itens: { disciplina: string; topico: string }[]) => {
    const limpos = itens.filter((x, i) => x.disciplina.trim() && x.topico.trim() &&
      itens.findIndex(y => y.disciplina.toLowerCase() === x.disciplina.toLowerCase() &&
        y.topico.toLowerCase() === x.topico.toLowerCase()) === i);
    setCustom(limpos);
    try { localStorage.setItem(chaveCustom, JSON.stringify(limpos)); } catch {}
    return limpos.length;
  };
  const ehCustom = (t: TopicoScore) => custom.some(c =>
    c.disciplina === t.disciplina && c.topico === t.topico);

  useEffect(() => {
    chamar(`/cockpit/topicos${preset ? `?preset=${encodeURIComponent(preset)}` : ""}`)
      .then((j) => { setLista(j.topicos || []); setDisciplinas(j.disciplinas || []); })
      .catch((e) => setErro(e instanceof TypeError
        ? "Servidor acordando… recarregue em instantes." : e.message))
      .finally(() => setCarregando(false));
  }, [chamar, preset]);

  const abrirTopico = useCallback(async (disciplina: string, topico: string) => {
    setErro(""); setNotaMsg(""); setGrifoMsg("");
    // Sobe já no toque: o cockpit nunca "abre" abaixo da dobra enquanto
    // a rede responde; o placeholder abaixo segura o lugar no topo.
    rolarParaTopo({ top: 0 });
    setAbrindoTopico(`${disciplina} · ${topico}`);
    const customLocal = (() => { try {
        return JSON.parse(localStorage.getItem(chaveCustom) || "[]"); } catch { return custom; } })();
    if ([...custom, ...customLocal].some(c => c.disciplina === disciplina && c.topico === topico) &&
        !lista.some(t => t.disciplina === disciplina && t.topico === topico)) {
      setDetalhe({ disciplina, topico, questoes: 0, tentativas: 0, acertos: 0,
        erros: 0, taxa_acerto: null, respondidas: 0, ultima_pratica: null,
        revisao_ativas: 0, revisao_vencidas: 0, revisao_concluidas: 0,
        proxima_revisao: null, score: null, status: "sem_dados", componentes: [],
        motivo: "Tópico personalizado criado por você. Importe questões com esta disciplina e assunto para ele ganhar pontuação; a nota abaixo já fica salva na sua conta.",
        sessao_ids: [], erros_ids: [], leis: [], anotacoes: [], mapas: [],
        erros_recentes: [], nota: "", nota_atualizada_em: null, itens_revisao: [] });
      setNota(""); setNotaSalva(""); setAbrindoTopico(""); rolarParaTopo({ top: 0 }); return;
    }
    try {
      const j = await chamar(`/cockpit/topico?disciplina=${encodeURIComponent(disciplina)}&topico=${encodeURIComponent(topico)}${preset ? `&preset=${encodeURIComponent(preset)}` : ""}`);
      setDetalhe(j); setNota(j.nota || ""); setNotaSalva(j.nota || "");
      rolarParaTopo({ top: 0 });
    } catch (e: any) { setErro(e.message || "Falha ao abrir o tópico."); }
    finally { setAbrindoTopico(""); }
  }, [chamar, custom, lista]);

  useEffect(() => {
    if (disciplinaInicial) { setDetalhe(null); setFiltroDisciplina(disciplinaBloco(disciplinaInicial.nome)); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [disciplinaInicial?.nonce]);
  useEffect(() => { // deep link direto para o cockpit de um topico
    try { const m = window.location.hash.match(/^#topico=(.+)$/);
      if (m) { const [d, t] = decodeURIComponent(m[1]).split("|");
        if (d && t) abrirTopico(d, t); } } catch {}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (detalhe) { try { window.history.replaceState(null, "",
      `${window.location.pathname}${window.location.search}#topico=${encodeURIComponent(`${detalhe.disciplina}|${detalhe.topico}`)}`); } catch {} }
  }, [detalhe?.disciplina, detalhe?.topico]); // eslint-disable-line
  useEffect(() => {
    if (abrir) abrirTopico(abrir.disciplina, abrir.topico);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abrir?.nonce]);

  const salvarNota = async () => {
    if (!detalhe || salvandoNota) return;
    setSalvandoNota(true); setNotaErro(false); setNotaMsg("Salvando…");
    try {
      await chamar("/cockpit/nota", { method: "PUT", body: JSON.stringify({
        disciplina: detalhe.disciplina, topico: detalhe.topico, texto: nota }) });
      setNotaSalva(nota);
      setNotaMsg(authToken ? "Nota salva na sua conta."
        : "Nota salva como visitante neste aparelho. Entre na conta para sincronizar.");
    } catch (e: any) {
      setNotaErro(true);
      setNotaMsg(e.message || "Não consegui salvar a nota. Seu texto continua aqui — tente de novo.");
    } finally { setSalvandoNota(false); }
  };

  const grifoParaRevisar = async (a: Detalhe["anotacoes"][number]) => {
    if (!detalhe) return;
    try {
      await chamar("/revisao/itens", { method: "POST", body: JSON.stringify({
        ref: a.grupo, titulo: a.texto, disciplina: detalhe.disciplina,
        topico: detalhe.topico }) });
      setGrifoMsg("Grifo entrou na fila de revisão de hoje.");
    } catch (e: any) { setGrifoMsg(e.message || "Não consegui mandar para revisão."); }
  };

  const listaEfetiva = useMemo(() => [...lista, ...custom
    .filter(c => !lista.some(t => t.disciplina === c.disciplina && t.topico === c.topico))
    .map(c => ({ disciplina: c.disciplina, topico: c.topico, questoes: 0,
      tentativas: 0, acertos: 0, erros: 0, taxa_acerto: null, respondidas: 0,
      ultima_pratica: null, revisao_ativas: 0, revisao_vencidas: 0,
      revisao_concluidas: 0, proxima_revisao: null, score: null,
      status: "sem_dados", componentes: [], motivo: "" } as TopicoScore))],
    [lista, custom]);
  const visiveis = useMemo(() => listaEfetiva.filter((t) =>
    (filtroDisciplina === "todas" || disciplinaBloco(t.disciplina) === filtroDisciplina) &&
    (filtroStatus === "todos" || t.status === filtroStatus) &&
    (!busca.trim() || `${t.disciplina} ${t.topico} ${rotuloTopico(t)}`.toLowerCase()
      .includes(busca.trim().toLowerCase()))), [listaEfetiva, filtroDisciplina, filtroStatus, busca]);
  // "Não classificado" não vira muro de cards repetidos: agrupa recolhido no fim.
  const ehSemClasse = (t: TopicoScore) => !!t.a_classificar
    || ehNaoClassificado(t.topico) || ehNaoClassificado(t.disciplina);
  const classificados = visiveis.filter((t) => !ehSemClasse(t));
  const semClasse = visiveis.filter(ehSemClasse);
  // Denominador do edital = só itens do backend; personalizado local
  // continua cartão, fora da contagem (mesma conta de Objetivos)
  const classificadosBackend = classificados.filter((t) =>
    lista.some((x) => x.disciplina === t.disciplina && x.topico === t.topico));
  const personalizadosVisiveis = classificados.length - classificadosBackend.length;
  const questoesSemClasse = semClasse.reduce((n, t) => n + t.questoes, 0);
  const buscando = busca.trim().length > 0;
  const cardTopico = (t: TopicoScore, tituloDisciplina = false, subtema = "") => {
    const st = STATUS[t.status] || STATUS.sem_dados;
    const titulo = tituloDisciplina ? t.disciplina : t.topico;
    return (
      <button key={`${t.disciplina}|${t.topico}`}
        onClick={() => abrirTopico(t.disciplina, t.topico)}
        title={`${rotuloDisciplina(t.disciplina)} · ${rotuloTopico(t)}`}
        className="cartao-topico group flex w-full min-w-0 items-center gap-3 self-start rounded-2xl border border-slate-200/70 bg-white p-3.5 text-left shadow-sm transition hover:border-violet-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
        <ScoreAnel score={t.score} status={t.status} tamanho={44} />
        <span className="flex min-w-0 flex-1 flex-col justify-center self-stretch py-0.5">
          <span className="titulo-assunto text-[15px] font-bold leading-snug text-slate-900 transition-colors group-hover:text-violet-900" title={titulo}>
            {titulo}
          </span>
          <span className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs font-medium text-slate-700">
            <span className={`rounded-full px-2 py-0.5 font-bold ${st.classe}`}>{st.rotulo}</span>
            {subtema && <span className="rounded-full bg-violet-50 px-2 py-0.5 font-bold text-violet-800">{subtema}</span>}
            <span>{t.questoes} {plural(t.questoes,"questão","questões")}</span>{ehCustom(t) && <span className="rounded-full bg-violet-100 px-2 py-0.5 font-bold text-violet-800">personalizado</span>}
            {t.tentativas > 0
              ? <span>{t.acertos}/{t.tentativas} {plural(t.tentativas,"acerto","acertos")}{t.taxa_acerto !== null ? ` · ${t.taxa_acerto}%` : ""}</span>
              : <span>ainda não praticado</span>}
          </span>
          <span className="mt-2.5 block h-1.5 overflow-hidden rounded-full bg-slate-100" aria-hidden="true">
            <span className={`block h-full rounded-full ${st.barra}`}
              style={{ width: `${t.taxa_acerto !== null ? Math.min(100, Math.max(0, t.taxa_acerto)) : t.questoes ? Math.round(t.respondidas / t.questoes * 100) : 0}%` }} />
          </span>
          {t.taxa_acerto === null && <span className="mt-1 block text-[11px] font-medium text-slate-600">
            {t.questoes ? `${t.respondidas} de ${t.questoes} ${plural(t.questoes,"questão respondida","questões respondidas")}`
              : "sem questões neste tópico ainda"}
          </span>}
          {(t.revisao_vencidas > 0 || t.ultima_pratica) &&
            <span className="mt-1 text-xs">
              {t.revisao_vencidas > 0
                ? <span className="font-bold text-red-700">{t.revisao_vencidas} {plural(t.revisao_vencidas,"revisão vencida","revisões vencidas")}</span>
                : <span className="font-medium text-slate-600">última prática em {fmtData(t.ultima_pratica)}</span>}
            </span>}
        </span>
        <ChevronRight size={16} strokeWidth={1.75} className="shrink-0 text-slate-300 transition group-hover:text-violet-600" />
      </button>
    );
  };
  // Agrupa por disciplina: o nome aparece uma vez no cabeçalho da seção,
  // não repetido em caixa alta dentro de cada card.
  const gruposTopicos = (() => {
    const mapa = new Map<string, TopicoScore[]>();
    // Ordem do edital tambem na carga: sem isso o corte de 60 topicos
    // escondia blocos inteiros (CJI sumia da tela, queixa do John).
    const ordenados = ehDpe
      ? [...classificados].sort((a, b) =>
          ordemBloco(disciplinaBloco(a.disciplina)) - ordemBloco(disciplinaBloco(b.disciplina)))
      : classificados;
    ordenados.slice(0, limite).forEach((t) => {
      const bloco = disciplinaBloco(t.disciplina);
      const arr = mapa.get(bloco) || [];
      arr.push(t); mapa.set(bloco, arr);
    });
    return [...mapa.entries()]
      .sort(([a], [b]) => ordemBloco(a) - ordemBloco(b))
      .map(([disciplina, topicos]) => {
      const todos = classificadosBackend.filter((t) => disciplinaBloco(t.disciplina) === disciplina);
      return {
        disciplina, topicos,
        // "questoes" é só dos tópicos exibidos nesta carga; o total da
        // disciplina vai separado para o cabeçalho não parecer divergente
        // do filtro (ex.: 36 exibidas x 346 na disciplina).
        questoes: topicos.reduce((n, t) => n + t.questoes, 0),
        total: todos.length,
        totalQuestoes: todos.reduce((n, t) => n + t.questoes, 0),
        questoesSemAssunto: semClasse
          .filter((t) => disciplinaBloco(t.disciplina) === disciplina)
          .reduce((n, t) => n + t.questoes, 0),
      };
    });
  })();

  if (abrindoTopico && !detalhe) return (
    <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5" role="status">
      <p className="flex items-center gap-2 text-sm font-semibold text-slate-700">
        <span className="h-2.5 w-2.5 animate-ping rounded-full bg-violet-600" />
        Abrindo {abrindoTopico}…</p>
      <div className="mt-3 space-y-2" aria-hidden="true">
        {[0, 1].map((i) => <div key={i} className="h-11 animate-pulse rounded-xl bg-slate-100" />)}
      </div>
    </div>);

  if (detalhe) {
    const st = STATUS[detalhe.status] || STATUS.sem_dados;
    return (
      <div className="space-y-4">
        <button onClick={() => { setDetalhe(null);
            try { window.history.replaceState(null, "",
              `${window.location.pathname}${window.location.search}`); } catch {}
            rolarParaTopo({ top: 0 }); }}
          className="flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 shadow-sm hover:bg-slate-50">
          <ArrowLeft size={17} strokeWidth={1.75} /> Todos os tópicos
        </button>
        <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[minmax(0,1fr)_360px]">
          <div className="min-w-0 space-y-4">
            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="break-words text-xs font-semibold uppercase tracking-wider text-violet-700">
                {rotuloDisciplina(detalhe.disciplina)}
              </div>
              <h2 className="mt-1 break-words text-[24px] font-extrabold leading-tight tracking-tight text-slate-900 sm:text-[28px]">
                {rotuloTopico(detalhe)}
              </h2>
              {(ehNaoClassificado(detalhe.topico) || ehNaoClassificado(detalhe.disciplina)) &&
                <p className="mt-1 text-xs leading-5 text-slate-500">
                  Questões ainda sem assunto etiquetado em {detalhe.disciplina}. Dá para resolver normalmente; a pontuação entra quando forem classificadas.
                </p>}
              <p className="mt-2 text-sm leading-6 text-slate-600">{detalhe.motivo}</p>
              <div className="mt-4 flex flex-wrap gap-2">
                <button disabled={!detalhe.sessao_ids.length}
                  onClick={() => acoes.onQuestoes(detalhe.sessao_ids,
                    `${detalhe.disciplina} · ${detalhe.topico}`)}
                  className="inline-flex h-11 items-center gap-2 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
                  <Play size={16} /> Resolver questões do tópico
                </button>
                {detalhe.erros_ids.length > 0 &&
                  <button onClick={() => acoes.onQuestoes(detalhe.erros_ids,
                      `Erros · ${detalhe.topico}`)}
                    className="inline-flex h-11 items-center gap-2 rounded-xl bg-red-600 px-4 text-sm font-semibold text-white hover:bg-red-700">
                    <RotateCcw size={16} /> Refazer meus erros ({detalhe.erros_ids.length})
                  </button>}
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-4">
                {[
                  ["Questões", detalhe.questoes],
                  ["Tentativas", detalhe.tentativas],
                  ["Acerto", detalhe.taxa_acerto === null ? "—" : `${detalhe.taxa_acerto}%`],
                  ["Última prática", fmtData(detalhe.ultima_pratica)],
                ].map(([rotulo, valor]) => (
                  <div key={rotulo as string} className="border-l-2 border-violet-100 pl-3">
                    <div className="text-xs text-slate-500">{rotulo}</div>
                    <div className="mt-0.5 text-[15px] font-bold text-slate-900">{valor}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <Scale size={17} strokeWidth={1.75} className="text-violet-600" /> Lei seca relacionada
              </div>
              {detalhe.leis.length === 0
                ? <p className="mt-2 text-sm leading-6 text-slate-500">
                    Sem lei mapeada para esta disciplina no catálogo. Enquanto isso,
                    o tópico tem {detalhe.questoes} {plural(detalhe.questoes,"questão","questões")}
                    {detalhe.erros_ids.length ? ` e ${detalhe.erros_ids.length} ${plural(detalhe.erros_ids.length,"erro seu","erros seus")} para refazer acima` : ""}.</p>
                : <div className="mt-2 divide-y divide-slate-100">
                    {detalhe.leis.map((lei) => (
                      <button key={lei.key} onClick={() => acoes.onLei(lei.key)}
                        className="flex min-h-[44px] w-full items-center justify-between gap-3 py-2.5 text-left text-sm font-medium text-slate-800 hover:text-violet-800">
                        <span className="min-w-0 flex-1">{lei.titulo}</span>
                        <ChevronRight size={16} className="shrink-0 text-slate-400" />
                      </button>
                    ))}
                  </div>}
            </div>

            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <NotebookPen size={17} strokeWidth={1.75} className="text-violet-600" /> Minha nota do tópico
              </div>
              <p id="nota-topico-dica" className="mt-1 text-xs leading-5 text-slate-500">
                Amarelo: importante. Roxo: prazo. Vermelho: pegadinha.
              </p>
              <textarea value={nota} onChange={(e) => setNota(e.target.value)}
                rows={4} placeholder="Regra, exceção, prazo seco, pegadinha…"
                aria-label="Minha nota do tópico" aria-describedby="nota-topico-dica"
                className="mt-3 max-h-56 w-full resize-y rounded-xl border border-slate-300 p-3 text-base leading-6 text-slate-800 outline-none focus:border-violet-500 focus:ring-2 focus:ring-violet-100 sm:text-sm" />
              <div className="mt-2 flex flex-wrap items-center gap-3">
                <button onClick={salvarNota} disabled={salvandoNota || nota === notaSalva}
                  className="inline-flex h-11 items-center rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500">
                  {salvandoNota ? "Salvando…" : nota === notaSalva ? "Nota salva" : "Salvar nota"}
                </button>
                <span className="text-xs text-slate-600">
                  {nota.length} caracteres{nota !== notaSalva ? " · alterações não salvas" : ""}
                  {detalhe.nota_atualizada_em ? ` · atualizada em ${fmtData(detalhe.nota_atualizada_em)}` : ""}
                  {!authToken ? " · visitante: fica neste aparelho" : ""}
                </span>
                {notaMsg && <span role="status"
                  className={`text-sm font-medium ${notaErro ? "text-red-700" : "text-emerald-700"}`}>{notaMsg}</span>}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <Highlighter size={17} strokeWidth={1.75} className="text-violet-600" /> Anotações e grifos
              </div>
              {grifoMsg && <p role="status" className="mt-2 text-sm text-emerald-700">{grifoMsg}</p>}
              {detalhe.anotacoes.length === 0
                ? <p className="mt-2 text-sm text-slate-500">
                    Nenhum grifo ainda.</p>
                : <ul className="mt-2 divide-y divide-slate-100">
                    {detalhe.anotacoes.map((a) => (
                      <li key={a.grupo} className="py-3">
                        <div className="flex w-full min-w-0 items-start justify-between gap-3">
                          <p className="min-w-0 text-sm leading-6 text-slate-800">
                            <span className="mr-2 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-600">
                              {COR_ROTULO[String(a.cor).toLowerCase()] || a.cor}
                            </span>{a.texto}
                          </p>
                          <button onClick={() => grifoParaRevisar(a)}
                            className="inline-flex min-h-[44px] shrink-0 items-center rounded-xl border border-violet-200 px-3 text-xs font-semibold text-violet-700 hover:bg-violet-50">
                            Revisar depois
                          </button>
                        </div>
                        {a.nota && <p className="mt-1 text-sm text-slate-600">Nota: {a.nota}</p>}
                      </li>
                    ))}
                  </ul>}
            </div>

            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <MapIcon size={17} strokeWidth={1.75} className="text-violet-600" /> Mapas mentais da disciplina
              </div>
              {detalhe.mapas.length === 0
                ? <p className="mt-2 text-sm leading-6 text-slate-500">
                    Nenhum mapa aqui ainda.</p>
                : <ul className="mt-2 divide-y divide-slate-100">
                    {detalhe.mapas.map((m) => (
                      <li key={m.id} className="py-2.5 text-sm font-medium text-slate-800">
                        {m.titulo}
                      </li>
                    ))}
                  </ul>}
              <button onClick={acoes.onMapas}
                className="mt-2 inline-flex min-h-[44px] items-center text-sm font-semibold text-violet-600 underline">
                Abrir biblioteca de mapas
              </button>
            </div>

            {detalhe.erros_recentes.length > 0 && (
              <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
                <div className="flex items-center gap-2 font-bold text-slate-900">
                  <Target size={17} strokeWidth={1.75} className="text-red-700" /> Erros recentes
                </div>
                <ul className="mt-3 divide-y divide-slate-100">
                  {detalhe.erros_recentes.map((e, i) => (
                    <li key={i} className="py-3">
                      <button onClick={() => acoes.onQuestao(e.question_id)}
                        className="block w-full text-left">
                        <span className="line-clamp-3 break-words text-sm leading-6 text-slate-800">
                          {e.statement}
                        </span>
                        <span className="mt-1 block text-xs text-slate-500">
                          {fmtData(e.quando)}{e.legal_basis ? ` · ${e.legal_basis}` : ""}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <aside aria-label="Pontuação e próxima revisão do tópico" className="min-w-0 space-y-3">
            <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex items-center gap-4">
                <ScoreAnel score={detalhe.score} status={detalhe.status} />
                <div>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${st.classe}`}>
                    {st.rotulo}
                  </span>
                  <div className="mt-2 flex items-center gap-1.5 text-sm text-slate-600">
                    <CalendarClock size={16} />
                    Próxima revisão: {fmtData(detalhe.proxima_revisao)}
                  </div>
                  <div className="mt-1 text-sm text-slate-600">
                    {detalhe.revisao_vencidas} {plural(detalhe.revisao_vencidas,"vencida","vencidas")} · {detalhe.revisao_ativas} na fila
                  </div>
                </div>
              </div>
              {detalhe.componentes.length > 0 && (
                <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
                  <div className="text-sm font-bold text-slate-900">
                    De onde vem a pontuação
                  </div>
                  {detalhe.componentes.map((c) => (
                    <div key={c.nome}>
                      <div className="flex justify-between text-sm">
                        <span className="font-medium text-slate-700">{c.nome}</span>
                        <b>{c.pontos}/{c.maximo}</b>
                      </div>
                      <div className="mt-1 h-1.5 rounded-full bg-slate-100">
                        <div className={`h-1.5 rounded-full ${st.barra}`}
                             style={{ width: `${c.maximo ? c.pontos / c.maximo * 100 : 0}%` }} />
                      </div>
                      <p className="mt-1 text-xs leading-5 text-slate-500">{c.explicacao}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
            {detalhe.itens_revisao.length > 0 && (
              <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
                <div className="flex items-center gap-2 font-bold text-slate-900">
                  <RotateCcw size={17} strokeWidth={1.75} className="text-violet-600" /> Cartões de revisão
                </div>
                <ul className="mt-2 divide-y divide-slate-100 text-sm">
                  {detalhe.itens_revisao.slice(0, 10).map((i) => (
                    <li key={i.id} className="py-2.5">
                      <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[11px] font-bold text-slate-700">
                        {i.tipo === "erro" ? "erro" : "grifo"}
                      </span>
                      <span className="ml-2 text-xs text-slate-500">
                        vence {fmtData(i.vencimento)}
                      </span>
                      <p className="mt-1 line-clamp-3 break-words leading-5 text-slate-700">{i.titulo}</p>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </aside>
        </div>
      </div>
    );
  }

  const disciplinasBase = ehDpe
    ? [...MATERIAS_DPE.map((nome) => {
        const partes = disciplinas.filter((x: any) => disciplinaBloco(x.disciplina) === nome);
        const notas = partes.map((x: any) => x.score_medio)
          .filter((v: any) => v !== null && v !== undefined);
        return { disciplina: nome,
          topicos: partes.reduce((n: number, x: any) => n + (x.topicos || 0), 0),
          questoes: partes.reduce((n: number, x: any) => n + (x.questoes || 0), 0),
          score_medio: notas.length
            ? Math.round(notas.reduce((a: number, b: number) => a + b, 0) / notas.length) : null,
          revisao_vencidas: partes.reduce((n: number, x: any) => n + (x.revisao_vencidas || 0), 0) };
      }),
      ...disciplinas.filter((x: any) => !MATERIAS_DPE.includes(disciplinaBloco(x.disciplina)))]
    : disciplinas;
  const disciplinasEfetivas = [...disciplinasBase,
    ...[...new Set(custom.map(c => disciplinaBloco(c.disciplina)))]
      .filter(d => !disciplinasBase.some((x: any) => x.disciplina === d))
      .map(d => ({ disciplina: d, topicos: 0, score_medio: null }))]
    .map((d: any) => {
      // Seletor conta só o backend (denominador do edital); tópico
      // personalizado local vai rotulado à parte, fora da contagem.
      const daDisc = lista.filter(t => disciplinaBloco(t.disciplina) === d.disciplina);
      const semAssunto = daDisc.filter(ehSemClasse);
      const totalQuestoes = daDisc.length ? daDisc.reduce((n, t) => n + t.questoes, 0) : (d.questoes ?? 0);
      const semAssuntoQ = semAssunto.reduce((n, t) => n + t.questoes, 0);
      const personalizados = custom.filter(c => disciplinaBloco(c.disciplina) === d.disciplina
        && !lista.some(t => t.disciplina === c.disciplina && t.topico === c.topico)).length;
      return { ...d,
        topicos: d.topicos ?? daDisc.filter(t => !ehSemClasse(t)).length,
        personalizados,
        questoes: totalQuestoes,
        questoesClassificadas: Math.max(0, totalQuestoes - semAssuntoQ),
        questoesSemAssunto: semAssuntoQ };
    });
  const criarNova = () => {
    const d = novaDisciplina.trim(), t = novoTopico.trim();
    if (!d || !t) return;
    const n = salvarCustom([...custom, { disciplina: d, topico: t }]);
    setCustomMsg(n > custom.length ? `“${t}” entrou em ${d}.` : "Esse tópico já existe.");
    setNovaDisciplina(""); setNovoTopico(""); setFormAberto("");
    setFiltroDisciplina(disciplinaBloco(d));
  };
  const criarLote = () => {
    const itens = loteTexto.split("\n").map(l => l.trim()).filter(Boolean).map(l => {
      const [a, b] = l.split("|").map(x => x.trim());
      return b ? { disciplina: a, topico: b }
        : { disciplina: filtroDisciplina !== "todas" ? filtroDisciplina : "Meus tópicos", topico: a };
    });
    if (!itens.length) return;
    const n = salvarCustom([...custom, ...itens]);
    setCustomMsg(`${n - custom.length} ${plural(n - custom.length, "tópico criado", "tópicos criados")} em lote.`);
    setLoteTexto(""); setFormAberto("");
  };
  return (
    <div className="space-y-3.5">
      <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Layers size={18} strokeWidth={1.75} className="text-violet-600" />
              <h2 className="titulo-conteudo text-[24px] font-extrabold leading-tight tracking-tight text-slate-900 sm:text-[28px]">Disciplinas</h2>
            </div>
            <p className="mt-1 text-sm text-slate-600">{ehDpe ? "Os 9 blocos do edital DPE-PB, na ordem do edital." : "Matérias do seu edital. Fracos primeiro."}</p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <button onClick={() => setFormAberto(formAberto === "lote" ? "" : "lote")}
              aria-expanded={formAberto === "lote"}
              className="inline-flex h-11 items-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-800 transition hover:border-violet-300 hover:bg-violet-50">
              Criar em lote</button>
            <button onClick={() => setFormAberto(formAberto === "nova" ? "" : "nova")}
              aria-expanded={formAberto === "nova"}
              className="inline-flex h-11 items-center gap-1.5 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white transition hover:bg-violet-800">
              <Plus size={16} strokeWidth={1.75} /> Nova disciplina</button>
          </div>
        </div>
        {formAberto === "nova" && (
          <form className="mt-4 grid gap-2.5 border-t border-slate-100 pt-4 sm:grid-cols-[1fr_1fr_auto]"
            onSubmit={e => { e.preventDefault(); criarNova(); }}>
            <input autoFocus value={novaDisciplina} onChange={e => setNovaDisciplina(e.target.value)}
              maxLength={80} placeholder="Nome da disciplina" aria-label="Nome da nova disciplina"
              className="min-h-[44px] min-w-0 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-base sm:text-sm" />
            <input value={novoTopico} onChange={e => setNovoTopico(e.target.value)}
              maxLength={100} placeholder="Primeiro tópico" aria-label="Primeiro tópico"
              className="min-h-[44px] min-w-0 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-base sm:text-sm" />
            <button type="submit" disabled={!novaDisciplina.trim() || !novoTopico.trim()}
              className="inline-flex h-11 items-center justify-center rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 disabled:opacity-40">
              Criar</button>
          </form>)}
        {formAberto === "lote" && (
          <form className="mt-4 border-t border-slate-100 pt-4"
            onSubmit={e => { e.preventDefault(); criarLote(); }}>
            <label className="block text-sm font-semibold text-slate-800">
              Um tópico por linha
              <span className="mt-0.5 block text-xs font-normal leading-5 text-slate-500">
                Um por linha. Outra disciplina: Disciplina | Tópico</span>
              <textarea autoFocus value={loteTexto} onChange={e => setLoteTexto(e.target.value)}
                rows={5} placeholder={"Licitação\nDireito Constitucional | Direitos fundamentais"}
                className="mt-2 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-base sm:text-sm" />
            </label>
            <div className="mt-2.5 flex flex-wrap gap-2">
              <button type="submit" disabled={!loteTexto.trim()}
                className="inline-flex h-11 items-center rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 disabled:opacity-40">
                Criar tópicos</button>
              <button type="button" onClick={() => setFormAberto("")}
                className="inline-flex h-11 items-center rounded-xl border border-slate-200 bg-white px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50">
                Cancelar</button>
            </div>
          </form>)}
        {customMsg && <p role="status" className="mt-3 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-900">{customMsg}</p>}
        <div className="mt-4 grid min-w-0 items-end gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(280px,420px)]">
          <div className="flex min-h-[48px] min-w-0 items-center gap-2.5 rounded-xl border border-slate-300 bg-white px-3.5 transition focus-within:border-violet-500 focus-within:ring-2 focus-within:ring-violet-200">
            <Search size={17} strokeWidth={1.75} className="shrink-0 text-slate-400" />
            <input type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={(e) => setBusca(e.target.value)}
              aria-label="Filtrar disciplinas e tópicos" placeholder="Filtrar disciplinas e tópicos: licitação, crase, art. 5º…"
              className="min-w-0 flex-1 bg-transparent py-2.5 text-[15px] outline-none" />
            {busca && <button onClick={() => setBusca("")} aria-label="Limpar busca"
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 hover:bg-slate-100">
              <X size={16} /></button>}
          </div>
          <label className="block min-w-0 text-sm font-medium text-slate-700">Disciplina
            <select value={filtroDisciplina}
              onChange={(e) => setFiltroDisciplina(e.target.value)}
              className="filtro-disciplina mt-1 block min-h-[44px] w-full min-w-0 max-w-full truncate rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-base sm:text-sm">
              <option value="todas">Todas as disciplinas</option>
              {disciplinasEfetivas.map((d: any) => (
                <option key={d.disciplina} value={d.disciplina}>
                  {rotuloDisciplina(d.disciplina)} ({d.topicos > 0
                    ? `${fmtNum(d.topicos)} ${plural(d.topicos,"tópico do edital","tópicos do edital")} · ${fmtNum(d.questoes)} ${plural(d.questoes,"questão no total","questões no total")} (${fmtNum(d.questoesClassificadas)} com assunto${d.questoesSemAssunto ? ` · ${fmtNum(d.questoesSemAssunto)} a classificar` : ""})`
                    : d.questoes > 0
                    ? `${fmtNum(d.questoes)} ${plural(d.questoes,"questão","questões")} ainda a classificar (sem assunto)`
                    : d.personalizados
                    ? `${d.personalizados} ${plural(d.personalizados,"tópico personalizado","tópicos personalizados")} (fora da contagem do edital)`
                    : "sem questões"}
                  {d.score_medio !== null && d.score_medio !== undefined ? ` · pontuação ${d.score_medio}` : ""})
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-1.5" role="group" aria-label="Filtrar por situação da pontuação">
          {([["todos","Todos"],["poucos_dados","Poucos dados"],["critico","Crítico"],["atencao","Atenção"],["bom","Bom"],["forte","Forte"],["sem_dados","Sem dados"]] as const).map(([v,rotulo]) => (
            <button key={v} onClick={() => { setFiltroStatus(v); setLimite(60); }} aria-pressed={filtroStatus === v}
              className={`inline-flex min-h-[44px] items-center rounded-full border px-3 py-1.5 text-xs font-semibold ${filtroStatus === v ? "border-violet-700 bg-violet-700 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-violet-50"}`}>
              {rotulo}</button>))}
          <span className="ml-auto text-xs font-medium text-slate-500" aria-live="polite">
            {carregando ? "Carregando…" : `${fmtNum(classificadosBackend.length)} ${plural(classificadosBackend.length,"tópico com assunto","tópicos com assunto")} · ${fmtNum(classificadosBackend.reduce((n,t)=>n+t.questoes,0))} ${plural(classificadosBackend.reduce((n,t)=>n+t.questoes,0),"questão com assunto","questões com assunto")}${personalizadosVisiveis?` · ${personalizadosVisiveis} ${plural(personalizadosVisiveis,"personalizado","personalizados")} fora da contagem do edital`:""}${semClasse.length?` · ${fmtNum(questoesSemClasse)} ${plural(questoesSemClasse,"questão","questões")} a classificar (sem assunto)`:""}`}
          </span>
          {(busca || filtroDisciplina !== "todas" || filtroStatus !== "todos") &&
            <button onClick={() => { setBusca(""); setFiltroDisciplina("todas"); setFiltroStatus("todos"); }}
              className="inline-flex min-h-[44px] items-center px-2 text-xs font-bold text-violet-700 underline">Limpar filtros</button>}
        </div>
        {erro && <p role="alert" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{erro}</p>}
      </div>
      {carregando
        ? <div className="space-y-3" role="status" aria-label="Carregando disciplinas e tópicos">
            <p className="text-sm font-medium text-slate-600">Carregando disciplinas e tópicos…</p>
            {[0, 1, 2].map((i) => <div key={i} aria-hidden className="h-14 animate-pulse rounded-2xl bg-white" />)}
          </div>
        : visiveis.length === 0
          ? <div className="rounded-2xl border border-slate-200/70 bg-white px-4 py-8 text-center shadow-sm">
              <span className="mx-auto grid h-11 w-11 place-items-center rounded-xl bg-violet-100 text-violet-700">
                <SearchX size={18} strokeWidth={1.75} /></span>
              <div className="mt-3 text-base font-extrabold text-slate-900">
                {listaEfetiva.length === 0 && !erro
                  ? "Seu banco de questões ainda está zerado"
                  : <>Nada encontrado{busca.trim() ? ` para “${busca.trim()}”` : " neste filtro"}</>}</div>
              <p className="mx-auto mt-1.5 max-w-md text-sm leading-6 text-slate-600">
                {listaEfetiva.length === 0 && !erro
                  ? "Por isso ainda não há disciplinas nem tópicos aqui. Importe seu material ou crie um tópico personalizado."
                  : "Confira a escrita, limpe os filtros ou crie esse tópico como personalizado — grátis, sem cadeado."}</p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {listaEfetiva.length === 0 && !erro && onAtivarBase &&
                  <button onClick={onAtivarBase} disabled={ativandoBase}
                    className="inline-flex h-11 items-center gap-1.5 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800 disabled:opacity-50">
                    {ativandoBase ? "Adicionando…" : "Adicionar acervo base grátis"}</button>}
                <button onClick={() => { setNovoTopico(busca.trim()); setFormAberto("nova"); rolarParaTopo({ top: 0, behavior: "smooth" }); }}
                  className="inline-flex h-11 items-center gap-1.5 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800">
                  <Plus size={16} /> Criar como personalizado</button>
              </div>
            </div>
          : <div className="space-y-4">
              {classificados.length > 0 && <>
                {classificados.length > limite && (
                  <p className="rounded-xl bg-violet-50 px-3.5 py-2.5 text-xs font-medium leading-5 text-violet-900" role="status">
                    Mostrando {Math.min(limite, classificados.length)} de {classificados.length} tópicos. Toque em “Mostrar mais” para o restante.
                  </p>)}
                <div className="space-y-5">
                  {gruposTopicos.map((g) => (
                    <section key={g.disciplina} aria-label={g.disciplina}>
                      <div className="mb-2.5 flex flex-wrap items-center gap-x-2.5 gap-y-1">
                        <span className="sigla-disciplina rounded-lg px-2 py-1 text-[11px] font-extrabold tracking-wide" title={g.disciplina} role="img" aria-label={`Sigla ${sigla(g.disciplina)}: ${g.disciplina}`}>{sigla(g.disciplina)}</span>
                        <h3 className="min-w-0 break-words text-base font-extrabold text-slate-900 sm:text-lg">{g.disciplina}</h3>
                        <span className="text-xs font-semibold text-slate-700">
                          {g.total === 0
                            ? <>personalizado · fora da contagem do edital</>
                            : g.total > g.topicos.filter(t=>lista.some(x=>x.disciplina===t.disciplina&&x.topico===t.topico)).length
                            ? <>exibindo {g.topicos.filter(t=>lista.some(x=>x.disciplina===t.disciplina&&x.topico===t.topico)).length} de {g.total} {plural(g.total,"tópico","tópicos")} nesta carga · {g.questoes} {plural(g.questoes,"questão","questões")} nos exibidos · {g.totalQuestoes} {plural(g.totalQuestoes,"questão com assunto","questões com assunto")} na disciplina</>
                            : <>{g.total} {plural(g.total,"tópico","tópicos")} · {g.totalQuestoes} {plural(g.totalQuestoes,"questão com assunto","questões com assunto")} na disciplina</>}
                          {g.questoesSemAssunto > 0 && <> · {fmtNum(g.questoesSemAssunto)} a classificar</>}
                        </span>
                        <span className="hidden h-px min-w-8 flex-1 bg-slate-200 sm:block" aria-hidden="true" />
                      </div>
                      <div className="grade-topicos grid grid-cols-1 items-start gap-2.5 md:grid-cols-2 xl:grid-cols-3">
                        {g.topicos.map((t) => cardTopico(t, false, ehDpe && t.disciplina !== g.disciplina ? t.disciplina : ""))}
                      </div>
                    </section>))}
                </div>
                {classificados.length > limite &&
                  <button onClick={() => setLimite((n) => n + 60)}
                    className="inline-flex min-h-[44px] w-full items-center justify-center rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-700 hover:bg-violet-50">
                    Mostrar mais {Math.min(60, classificados.length - limite)} tópicos ({Math.min(limite, classificados.length)} de {classificados.length} exibidos nesta carga)
                  </button>}
              </>}
              {semClasse.length > 0 && (
                <section className="assuntos-classificar rounded-2xl border border-dashed border-violet-300 bg-violet-50/60 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <h3 className="font-extrabold text-violet-950">Assuntos a classificar</h3>
                      <p className="mt-0.5 text-sm font-medium leading-6 text-slate-800">
                        {semClasse.length} {plural(semClasse.length,"grupo","grupos")} · {questoesSemClasse} {plural(questoesSemClasse,"questão","questões")} sem assunto etiquetado, fora da contagem acima.
                      </p>
                    </div>
                    {!(buscando || filtroDisciplina !== "todas") &&
                    <button onClick={() => setMostrarSemClasse((v) => !v)} aria-expanded={mostrarSemClasse}
                      className="inline-flex h-11 shrink-0 items-center rounded-xl border border-violet-300 bg-white px-4 text-xs font-extrabold text-violet-900 hover:bg-violet-100">
                      {mostrarSemClasse ? "Recolher" : "Ver grupos"}
                    </button>}
                  </div>
                  {(mostrarSemClasse || buscando || filtroDisciplina !== "todas") &&
                    <div className="grade-topicos mt-3 grid grid-cols-1 items-start gap-2.5 md:grid-cols-2 xl:grid-cols-3">
                      {semClasse.map((t) => cardTopico(t, true))}
                    </div>}
                </section>)}
            </div>}
    </div>
  );
}

// ------------------------------------------------------------ busca global
/** Texto exibível: sem caracteres de controle/invisíveis, espaços únicos.
 *  O título em si nunca é cortado nem reescrito. */
const limparTexto = (v: unknown): string => String(v ?? "")
  .replace(/[\u0000-\u001F\u007F-\u009F\u200B-\u200D\uFEFF]/g, " ")
  .replace(/\s+/g, " ").trim();
const semAcento = (v: string) => v.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
/** Relevância: título exato > título contém > detalhe contém; sem duplicados. */
function ordenarRelevantes<T>(itens: T[], termo: string,
    titulo: (x: T) => string, detalhe: (x: T) => string, chave: (x: T) => string): T[] {
  const t = semAcento(termo);
  const vistos = new Set<string>(); const unicos: T[] = [];
  for (const item of itens || []) {
    const k = chave(item);
    if (vistos.has(k)) continue;
    vistos.add(k); unicos.push(item);
  }
  const pontos = (x: T) => {
    const tit = semAcento(limparTexto(titulo(x)));
    if (tit === t) return 0;
    if (tit.startsWith(t)) return 1;
    if (tit.includes(t)) return 2;
    if (semAcento(limparTexto(detalhe(x))).includes(t)) return 3;
    return 4;
  };
  return unicos.map((x, i) => ({ x, i, p: pontos(x) }))
    .sort((a, b) => a.p - b.p || a.i - b.i).slice(0, 8).map(({ x }) => x);
}
function normalizarBusca(j: any, termo: string) {
  const lista = (v: any) => Array.isArray(v) ? v : [];
  return {
    topicos: ordenarRelevantes(lista(j?.topicos), termo,
      (t: any) => rotuloTopico(t), (t: any) => rotuloDisciplina(t.disciplina || ""),
      (t: any) => `t|${semAcento(limparTexto(rotuloTopico(t)))}|${semAcento(limparTexto(t.disciplina))}`),
    leis: ordenarLeis(ordenarRelevantes(lista(j?.leis), termo,
      (l: any) => l.titulo || "", (l: any) => l.trecho || "",
      (l: any) => `l|${l.key}|${semAcento(limparTexto(l.trecho)).slice(0, 180) || (l.linha ?? "")}`), termo),
    questoes: ordenarRelevantes(lista(j?.questoes), termo,
      (q: any) => `${q.disciplina || ""} ${q.topico || ""}`, (q: any) => q.trecho || "",
      (q: any) => `q|${semAcento(limparTexto(q.trecho)).slice(0, 180) || q.id}`),
    anotacoes: ordenarRelevantes(lista(j?.anotacoes), termo,
      (a: any) => a.texto || a.nota || "", (a: any) => `${a.rotulo || ""} ${a.nota || ""}`,
      (a: any) => `a|${a.grupo}`),
    mapas: ordenarRelevantes(lista(j?.mapas), termo,
      (m: any) => m.titulo || "", (m: any) => m.disciplina || "",
      (m: any) => `m|${m.id}`),
  };
}
/* Busca imediata: índice pré-carregado uma vez (questões, leis,
   tópicos, mapas, grifos) e filtro local a cada tecla — sem esperar
   o servidor. Sem índice ainda, cai para /busca com debounce curto
   e cache por termo (apagar/repetir é instantâneo). */
type ItemIndice = { item: any; palheiro: string };
type IndiceBusca = Record<"questoes"|"leis"|"topicos"|"mapas"|"anotacoes", ItemIndice[]>;
let indiceCache: { chave: string; dados: IndiceBusca } | null = null;
/* Promessa também chaveada: em voo de outra conta/preset não é
   reaproveitada (F-G08). */
let indicePromessa: { chave: string; promessa: Promise<IndiceBusca | null> } | null = null;
const resultadosCache = new Map<string, any>();
function montarIndice(j: any): IndiceBusca {
  const prep = (lista: any[], texto: (x: any) => string): ItemIndice[] =>
    (Array.isArray(lista) ? lista : []).map((item) => ({ item, palheiro: canonBusca(texto(item)) }));
  return {
    questoes: prep(j?.questoes, (q) => `${q.disciplina || ""} ${q.topico || ""} ${q.trecho || ""}`),
    leis: prep(j?.leis, (l) => `${l.titulo || ""} ${l.trecho || ""}`),
    topicos: prep(j?.topicos, (t) => `${t.disciplina || ""} ${t.topico || ""}`),
    mapas: prep(j?.mapas, (m) => `${m.titulo || ""} ${m.disciplina || ""}`),
    anotacoes: prep(j?.anotacoes, (a) => `${a.texto || ""} ${a.nota || ""} ${a.rotulo || ""}`),
  };
}
function buscarNoIndice(indice: IndiceBusca, termo: string) {
  const filtrar = (itens: ItemIndice[], limite = 24) => {
    const achados: any[] = [];
    for (const { item, palheiro } of itens) {
      if (casaBusca(palheiro, termo)) { achados.push(item); if (achados.length >= limite) break; }
    }
    return achados;
  };
  // leis: título que casa vem antes do trecho que casa (1 por lei)
  const leisTitulo = filtrar(indice.leis.filter(({ item }) => !item.trecho), 8);
  const chavesTitulo = new Set(leisTitulo.map((l) => l.key));
  const leisTrecho: any[] = []; const leisVistas = new Set<string>();
  for (const { item, palheiro } of indice.leis) {
    if (!item.trecho || chavesTitulo.has(item.key) || leisVistas.has(item.key)) continue;
    if (casaBusca(palheiro, termo)) { leisVistas.add(item.key); leisTrecho.push(item); }
    if (leisTrecho.length >= 8) break;
  }
  return normalizarBusca({
    questoes: filtrar(indice.questoes), leis: [...leisTitulo, ...leisTrecho],
    topicos: filtrar(indice.topicos), mapas: filtrar(indice.mapas),
    anotacoes: filtrar(indice.anotacoes),
  }, termo);
}
/* S-774: leis do catalogo ja baixado neste aparelho respondem na
   mesma tecla, sem rede — servidor acordando nao trava a busca. */
function leisLocaisDoAparelho(termo: string) {
  try {
    const grupos = JSON.parse(localStorage.getItem("bancoiq_lei_catalogo") || "null");
    return ordenarLeis(leisDoCatalogoLocal(grupos).filter((l) => casaBusca(l.titulo, termo)), termo);
  } catch { return []; }
}
function resultadosLocais(termo: string, indice: IndiceBusca | null) {
  const doIndice = indice ? buscarNoIndice(indice, termo) : null;
  const leis = ordenarLeis([...leisLocaisDoAparelho(termo), ...(doIndice?.leis || [])]
    .filter((l: any, i: number, arr: any[]) =>
      arr.findIndex((x: any) => x.key === l.key && (x.trecho || "") === (l.trecho || "")) === i), termo);
  return { topicos: doIndice?.topicos || [], leis,
    questoes: doIndice?.questoes || [], anotacoes: doIndice?.anotacoes || [],
    mapas: doIndice?.mapas || [] };
}
/* Servidor complementa sem apagar nem atrasar o que ja esta na tela. */
function mesclarResultados(local: any, servidor: any, termo: string) {
  const juntar = (a: any[], b: any[], chave: (x: any) => string) => {
    const vistos = new Set<string>(); const saida: any[] = [];
    for (const item of [...(a || []), ...(b || [])]) {
      const k = chave(item); if (vistos.has(k)) continue;
      vistos.add(k); saida.push(item);
    }
    return saida.slice(0, 8);
  };
  return {
    topicos: juntar(local.topicos, servidor.topicos, (t: any) => `t|${t.disciplina}|${t.topico}`),
    leis: ordenarLeis(juntar(local.leis, servidor.leis,
      (l: any) => `l|${l.key}|${(l.trecho || "").slice(0, 120)}`), termo),
    questoes: juntar(local.questoes, servidor.questoes, (q: any) => `q|${q.id}`),
    anotacoes: juntar(local.anotacoes, servidor.anotacoes, (a: any) => `a|${a.grupo}`),
    mapas: juntar(local.mapas, servidor.mapas, (m: any) => `m|${m.id}`),
  };
}
function totalResultadosAtual(r: any) {
  return r ? r.topicos.length + r.leis.length + r.questoes.length
    + r.anotacoes.length + r.mapas.length : 0;
}
export function BuscaGlobal({ api, authToken, aberta, fechar, acoes, preset = "" }: {
  api: string; authToken: string; aberta: boolean; fechar: () => void;
  acoes: AcoesCockpit; preset?: string;
}) {
  const chamar = useApi(api, authToken);
  const [termo, setTermo] = useState("");
  const [resultados, setResultados] = useState<any>(null);
  const [buscando, setBuscando] = useState(false);
  const [erroBusca, setErroBusca] = useState("");
  const [tentativaBusca, setTentativaBusca] = useState(0);
  const [naoAchei, setNaoAchei] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const pedidoRef = useRef(0);

  const [indicePronto, setIndicePronto] = useState(false);
  // Pré-carrega o índice em segundo plano (não compete com a abertura).
  const chaveIndice = `${api}|${authToken || "visitante"}|${preset}`;
  useEffect(() => {
    const chave = chaveIndice;
    if (indiceCache?.chave === chave) { setIndicePronto(true); return; }
    setIndicePronto(false);
    let vivo = true;
    const t = setTimeout(() => { // sem atraso: indice comeca ja
      if (!indicePromessa || indicePromessa.chave !== chave) {
        const promessa = chamar(`/busca/indice${preset ? `?preset=${encodeURIComponent(preset)}` : ""}`)
          .then((j) => { const dados = montarIndice(j);
            indiceCache = { chave, dados }; return dados; })
          .catch(() => null)
          .finally(() => { if (indicePromessa?.promessa === promessa) indicePromessa = null; });
        indicePromessa = { chave, promessa };
      }
      indicePromessa.promessa.then((dados) => {
        if (vivo && dados && indiceCache?.chave === chave) setIndicePronto(true);
      });
    }, 0);
    return () => { vivo = false; clearTimeout(t); };
  }, [api, authToken, chamar, preset, chaveIndice]);

  useEffect(() => {
    if (aberta) { setTermo(""); setResultados(null); setErroBusca(""); setNaoAchei("");
      setTimeout(() => inputRef.current?.focus(), 50); }
  }, [aberta]);

  useEffect(() => {
    const limpo = limparTexto(termo);
    if (!aberta || limpo.length < 2) { setResultados(null); setBuscando(false); return; }
    // S-774: local primeiro, na mesma tecla — catalogo de leis do
    // aparelho + indice desta conta/preset (cache de outra identidade
    // nunca responde). Servidor so complementa, sem travar a lista.
    const indice = indicePronto && indiceCache?.chave === chaveIndice
      ? indiceCache.dados : null;
    const local = resultadosLocais(limpo, indice);
    const temLocal = local.leis.length + local.topicos.length + local.questoes.length
      + local.anotacoes.length + local.mapas.length > 0;
    if (temLocal) { setResultados(local); setErroBusca(""); }
    if (indice) { setBuscando(false); return; }
    const chaveCache = `${chaveIndice}|${canonBusca(limpo)}`;
    const guardado = resultadosCache.get(chaveCache);
    if (guardado) {
      setResultados(mesclarResultados(local, guardado, limpo));
      setBuscando(false); return;
    }
    setBuscando(true);
    const pedido = ++pedidoRef.current;
    const t = setTimeout(() => {
      chamar(`/busca?q=${encodeURIComponent(limpo)}${preset ? `&preset=${encodeURIComponent(preset)}` : ""}`)
        .then((j) => { const r = normalizarBusca(j, limpo);
          resultadosCache.set(chaveCache, r); setErroBusca("");
          if (pedidoRef.current === pedido)
            setResultados(mesclarResultados(local, r, limpo)); })
        .catch(() => { if (pedidoRef.current === pedido && !temLocal) {
          setErroBusca("Não consegui buscar agora — falha de conexão com o servidor, não é que não exista resultado."); } })
        .finally(() => { if (pedidoRef.current === pedido) setBuscando(false); });
    }, 30);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [termo, aberta, chamar, indicePronto, tentativaBusca, chaveIndice, preset]); // eslint-disable-line

  // Voltar do aparelho fecha a busca (sem X na tela).
  const fechouPeloVoltarRef = useRef(false);
  useEffect(() => {
    if (!aberta) return;
    fechouPeloVoltarRef.current = false;
    try { window.history.pushState({ buscaGlobal: true }, ""); } catch {}
    const aoVoltar = () => { fechouPeloVoltarRef.current = true; fechar(); };
    window.addEventListener("popstate", aoVoltar);
    return () => { window.removeEventListener("popstate", aoVoltar); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aberta]);

  if (!aberta) return null;
  const ir = (fn: () => void) => { fechar(); fn(); };
  const abrirMelhorResultado = () => {
    const limpo = limparTexto(termo);
    if (limpo.length < 2) return;
    const indice = indicePronto && indiceCache?.chave === chaveIndice
      ? indiceCache.dados : null;
    const base = resultados && totalResultadosAtual(resultados) > 0
      ? resultados : resultadosLocais(limpo, indice);
    const melhor = melhorResultado(base, limpo);
    if (!melhor) {
      setNaoAchei(`Não achei nada para “${limpo}”. Confira o número/ano ou tente outro termo.`);
      return;
    }
    setNaoAchei("");
    const item: any = melhor.item;
    if (melhor.tipo === "lei") ir(() => acoes.onLei(item.key, item.linha ?? null));
    else if (melhor.tipo === "topico") ir(() => acoes.onTopico(item.disciplina, item.topico));
    else if (melhor.tipo === "questao") ir(() => acoes.onQuestao(item.id));
    else if (melhor.tipo === "mapa") ir(() => acoes.onMapas());
    else {
      const mq = String(item.scope).match(/^q:(\d+):/);
      const ml = String(item.scope).match(/^lei:([^:]+):(\d+)?/);
      if (mq) ir(() => acoes.onQuestao(Number(mq[1])));
      else if (ml) ir(() => acoes.onLei(ml[1], ml[2] ? Number(ml[2]) : null));
    }
  };
  const secao = (titulo: string, itens: any[], render: (x: any) => any) =>
    itens?.length ? (
      <div key={titulo} className="mt-4">
        <div className="text-xs font-bold uppercase tracking-wider text-slate-600">{titulo}</div>
        <ul className="mt-2 divide-y divide-slate-100">{itens.map(render)}</ul>
      </div>
    ) : null;
  const linha = (chave: string, titulo: string, detalhe: string, fn?: () => void) => (
    <li key={chave}>
      <button data-busca-resultado onClick={() => fn && ir(fn)} disabled={!fn}
        title={fn ? undefined : "Este item não tem tela de destino"}
        className="block min-h-[44px] w-full rounded-xl px-2.5 py-2.5 text-left hover:bg-violet-50 disabled:cursor-not-allowed disabled:opacity-50 disabled:grayscale disabled:hover:bg-transparent">
        <span className="block break-words text-sm font-semibold leading-snug text-slate-900">{limparTexto(titulo)}</span>
        {limparTexto(detalhe) && <span className="mt-1 line-clamp-3 block break-words text-sm leading-5 text-slate-600">{limparTexto(detalhe)}</span>}
        {!fn && <span className="mt-0.5 block text-xs text-slate-600">sem tela de destino para este item</span>}
      </button>
    </li>
  );

  const totalResultados = resultados
    ? resultados.topicos.length + resultados.leis.length + resultados.questoes.length
      + resultados.anotacoes.length + resultados.mapas.length : 0;
  const buscandoVisivel = buscando && !resultados;
  const semResultado = !buscando && termo.trim().length >= 2 && resultados && totalResultados === 0;
  const listaAberta = !!(resultados || buscandoVisivel);
  const estadoBusca = erroBusca && !buscando ? ""
    : buscando ? (resultados ? "Atualizando resultados…" : "Buscando…")
    : semResultado ? `Não achei nada para “${termo.trim()}”. Confira o número/ano ou tente outro termo.`
    : resultados && termo.trim().length >= 2
      ? `${totalResultados} ${totalResultados === 1 ? "resultado" : "resultados"} para “${termo.trim()}”.`
    : termo.trim().length === 1 ? "Digite pelo menos 2 letras para buscar."
    : "";
  return (
    <div className="fixed inset-0 z-[70] bg-slate-900/50 p-2 sm:p-6" onClick={fechar}>
      <div role="dialog" aria-modal="true" aria-label="Busca global"
        className="mx-auto max-h-[92dvh] w-full max-w-2xl overflow-y-auto overscroll-contain rounded-2xl border border-slate-200/70 bg-white p-3 shadow-xl sm:p-4"
        onKeyDown={(e) => { if (e.key === "Escape") fechar(); }}
        onClick={(e) => e.stopPropagation()}>
        <div className="flex min-h-[52px] items-center gap-2.5 rounded-xl border border-slate-200 px-3.5 transition focus-within:border-violet-500 focus-within:ring-2 focus-within:ring-violet-200">
          <Search size={17} strokeWidth={1.75} className="shrink-0 text-slate-400" aria-hidden />
          <input ref={inputRef} value={termo} type="search" enterKeyHint="search" autoComplete="off" aria-label="Buscar em lei, questões, grifos, mapas e tópicos"
            role="combobox" aria-autocomplete="list" aria-expanded={listaAberta}
            aria-controls="busca-global-resultados" aria-describedby="busca-global-estado"
            onKeyDown={(e) => {
              if (e.key === "Enter") { e.preventDefault(); abrirMelhorResultado(); }
              else if (e.key === "ArrowDown") { const primeiro = document.querySelector<HTMLButtonElement>("#busca-global-resultados [data-busca-resultado]:not(:disabled)");
                if (primeiro) { e.preventDefault(); primeiro.focus(); } } }}
            onChange={(e) => { setNaoAchei(""); setTermo(e.target.value.replace(/[\u0000-\u001F\u007F-\u009F\u200B-\u200D\uFEFF]/g, "")); }}
            placeholder="Buscar lei, questão, tópico…"
            className="busca-global-campo min-w-0 flex-1 bg-transparent py-3 text-base outline-none" />
        </div>
        {naoAchei && <p role="status" className="mt-3 rounded-xl bg-amber-50 px-3.5 py-3 text-sm leading-6 text-amber-900">{naoAchei}</p>}
        <p id="busca-global-estado" role="status" aria-live="polite"
          className={estadoBusca && !(buscando && resultados) ? "mt-3 text-sm text-slate-500" : "sr-only"}>{estadoBusca}</p>
        {erroBusca && !buscando && <div role="alert" className="mt-3 flex flex-wrap items-center gap-3 rounded-xl border border-red-200 bg-red-50 px-3.5 py-3 text-sm leading-6 text-red-900">
          <span className="min-w-0 flex-1 basis-52">{erroBusca}</span>
          <button onClick={() => { setErroBusca(""); setTentativaBusca(t => t + 1); }}
            className="inline-flex h-11 shrink-0 items-center rounded-xl bg-red-600 px-4 text-sm font-bold text-white hover:bg-red-700">Tentar de novo</button></div>}
        <div id="busca-global-resultados" role="region" aria-label="Resultados da busca">
        {resultados && <>
          {secao("Tópicos", resultados.topicos, (t: TopicoScore) =>
            linha(`t-${t.disciplina}-${t.topico}`, rotuloTopico(t),
              `${rotuloDisciplina(t.disciplina)}${t.score !== null ? ` · pontuação ${t.score}` : " · sem dados"}`,
              () => acoes.onTopico(t.disciplina, t.topico)))}
          {secao("Lei seca", resultados.leis, (l: any) =>
            linha(`l-${l.key}`, l.titulo, l.trecho, () => acoes.onLei(l.key, l.linha)))}
          {secao("Questões", resultados.questoes, (q: any) =>
            linha(`q-${q.id}`, `${rotuloDisciplina(q.disciplina)} · ${ehNaoClassificado(q.topico) ? "Assuntos a classificar" : q.topico}`, q.trecho,
              () => acoes.onQuestao(q.id)))}
          {secao("Minhas anotações e grifos", resultados.anotacoes, (a: any) => {
            const mq = String(a.scope).match(/^q:(\d+):/);
            const ml = String(a.scope).match(/^lei:([^:]+):(\d+)?/);
            return linha(`a-${a.grupo}`, a.texto || a.nota,
              [a.rotulo, a.nota].filter(Boolean).join(" · "),
              mq ? () => acoes.onQuestao(Number(mq[1]))
                 : ml ? () => acoes.onLei(ml[1], ml[2] ? Number(ml[2]) : null) : undefined);
          })}
          {secao("Mapas mentais", resultados.mapas, (m: any) =>
            linha(`m-${m.id}`, limparTexto(m.titulo) || "Mapa mental", rotuloDisciplina(m.disciplina || ""), () => acoes.onMapas()))}
        </>}
        </div>
        <p className="mt-4 hidden flex-wrap items-center gap-x-4 gap-y-1.5 text-xs leading-5 text-slate-500 sm:flex">
          <span className="inline-flex items-center gap-1.5"><BookOpen size={14} aria-hidden /> Atalho: Ctrl+K em qualquer tela.</span>
          <span className="inline-flex items-center gap-1.5"><ListChecks size={14} aria-hidden /> Questão abre no gabarito comentado.</span>
          <span className="inline-flex items-center gap-1.5"><CheckCircle2 size={14} aria-hidden /> Grifo leva à lei ou à questão.</span>
        </p>
      </div>
    </div>
  );
}
