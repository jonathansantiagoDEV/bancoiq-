"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mensagemErro } from "../lib/erroApi";
import TextoDestaque, { PainelDestaques, BarraComentarios, CamadaAnotacoes, usarCoresPorLinha, usarContagemLinhasAnotadas, type Hl } from "./Destaque";
import { parseSelection, parseTrechos, articleLineIndexes, saveLawPdf, isAdctHeading, reflow } from "../lib/leiPdf";
import { salvarFlashcardsIa, registrarSessaoIa, registrarRespostaIa } from "../lib/flashcardsIa";
import { AlternativasQuestao, BotaoConfirmar } from "./Alternativas";
import { AtalhosQuestao, DicaAtalhos, RiscarPdf } from "./BussolaQuestao";
import { lerPrefDono, gravarPrefDono } from "../lib/estadoConta";
import { ChevronDown, ChevronRight, ChevronLeft, ExternalLink, RefreshCw, Search, Scale, FileDown, X, Sparkles, CheckCircle2, XCircle, ArrowLeft, Library, BookOpen, Menu, List, Maximize2, Minimize2 } from "lucide-react";

type Item = { key: string; title: string; url: string | null; note: string; downloaded: boolean; fetched_at: string | null };
type Group = { group: string; subject: string; topics: Item[] };
type Law = { key: string; title: string; url: string | null; fetched_at: string; text: string; warning: string };
type QuestaoGerada = { id?: string; statement: string; options: Record<string, string>; answer: string; explanation: string; artigo: string };
type SessaoGerada = { id: string; labels: string[]; questions: QuestaoGerada[]; fonte?: "banco" | "ia" | "mista" };

const fmt = (iso: string | null) => { if (!iso || typeof iso !== "string") return "";
  const d = new Date(iso + (iso.endsWith("Z") ? "" : "Z"));
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }); };
// Busca sem acento dos dois lados: "constituicao" acha "Constituição".
const semAcento = (v: string) => (v || "").normalize("NFD")
  .replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();
const isHead = (l: string) => /^(art\.|artigo|cap[íi]tulo|t[íi]tulo|se[çc][ãa]o|livro|subse[çc][ãa]o|disposi[çc][õo]es)/i.test(l);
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
// Mensagem vinda do servidor: sem "questão(ões)", sem bastidor de IA.
const limpaCopy = (v: string) => (v || "")
  .replace(/questão\(ões\)/gi, "questões")
  .replace(/oficial\(is\)/gi, "oficiais")
  .replace(/https?:\/\/\S+/gi, "fonte oficial")
  .replace(/\b(gemini|chatgpt|render|api)\b/gi, "")
  .replace(/\s{2,}/g, " ").trim();


/* F5 no mesmo local exato: lei aberta, busca/filtro de trecho,
   artigos marcados, ocorrência, rolagem interna da caixa do texto
   e sessão de questões geradas ficam guardados neste aparelho.
   Marcadores/anotações já persistem no Destaque (local + sync). */
/* Estado da lei é por dono: conta nova neste aparelho não herda
   lei aberta/busca/respostas geradas da conta principal. */
const chaveEstadoLei = () => { try {
  const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
  const dono = u?.id ? `user:${u.id}` : `aluno:${localStorage.getItem("bancoiq_aluno") || "visitante"}`;
  return `bancoiq_lei_estado_v1_${dono}`;
} catch { return "bancoiq_lei_estado_v1_visitante"; } };
type EstadoLeiSalvo = { key: string; busca?: string; filtroAtivo?: string;
  arts?: string; ocorrencia?: number; scroll?: number; linha?: number;
  sessao?: SessaoGerada | null; qAtual?: number;
  respostasGeradas?: Record<number, string>; savedAt?: number };
// Estado salvo com forma errada (legado/corrompido) nao derruba a
// tela: texto so se for texto, numero so finito >=0, sessao so com
// questoes completas e respostas dentro dela. Nada e apagado do
// aparelho aqui; o invalido so nao entra na tela.
const questaoGeradaOk = (q: any): q is QuestaoGerada => !!q
  && typeof q.statement === "string" && q.statement.trim() !== ""
  && q.options && typeof q.options === "object" && !Array.isArray(q.options)
  && typeof q.answer === "string" && typeof q.options[q.answer] === "string"
  && Object.values(q.options).every((o: any) => typeof o === "string");
const sessaoGeradaOk = (s: any): SessaoGerada | null => {
  if (!s || typeof s.id !== "string" || !s.id || !Array.isArray(s.questions)) return null;
  const questions = s.questions.filter(questaoGeradaOk).map((q: any) => ({
    ...(typeof q.id === "string" ? { id: q.id } : {}),
    statement: q.statement, options: q.options, answer: q.answer,
    explanation: typeof q.explanation === "string" ? q.explanation : "",
    artigo: typeof q.artigo === "string" ? q.artigo : "" }));
  if (!questions.length) return null;
  return { id: s.id, questions,
    labels: Array.isArray(s.labels) ? s.labels.filter((l: any) => typeof l === "string") : [],
    ...(s.fonte === "banco" || s.fonte === "ia" || s.fonte === "mista" ? { fonte: s.fonte } : {}) };
};
const lerEstadoLei = (): EstadoLeiSalvo | null => { try {
  const v = JSON.parse(localStorage.getItem(chaveEstadoLei()) || "null");
  if (!v || typeof v.key !== "string" || !v.key) return null;
  const texto = (x: any) => typeof x === "string" ? x : undefined;
  const numero = (x: any) => Number.isFinite(Number(x)) && x !== null && x !== ""
    ? Math.max(0, Math.trunc(Number(x))) : undefined;
  const sessao = sessaoGeradaOk(v.sessao);
  const respostas: Record<number, string> = {};
  if (sessao && v.respostasGeradas && typeof v.respostasGeradas === "object")
    Object.entries(v.respostasGeradas).forEach(([i, letra]) => {
      const idx = Number(i);
      if (Number.isInteger(idx) && idx >= 0 && idx < sessao.questions.length
        && typeof letra === "string" && sessao.questions[idx].options[letra])
        respostas[idx] = letra; });
  return { key: v.key, busca: texto(v.busca), filtroAtivo: texto(v.filtroAtivo),
    arts: texto(v.arts), ocorrencia: numero(v.ocorrencia),
    scroll: numero(v.scroll), linha: numero(v.linha), sessao,
    qAtual: sessao ? Math.min(numero(v.qAtual) ?? 0, sessao.questions.length) : 0,
    respostasGeradas: respostas,
    savedAt: Number.isFinite(Number(v.savedAt)) ? Number(v.savedAt) : undefined };
  } catch { return null; } };
// cf88-b (lista Direito Constitucional) e cf88 (lei aberta) sao a
// mesma lei: sem canonizar, salvar a rolagem comparava cf88-b com
// cf88, nunca casava e a posicao ficava 0 ao reabrir pela lista.
const chaveCanonicaLei = (k: string) => k === "cf88-b" ? "cf88" : k;
const gravarEstadoLei = (patch: Partial<EstadoLeiSalvo>) => { try {
  const atual = lerEstadoLei() || ({} as EstadoLeiSalvo);
  const patchCanonico = patch.key
    ? { ...patch, key: chaveCanonicaLei(patch.key) } : patch;
  // Trocou de lei: nunca herda scroll/busca/sessao da lei anterior.
  const base = !patchCanonico.key
    || chaveCanonicaLei(atual.key || "") === patchCanonico.key
    ? atual : ({} as EstadoLeiSalvo);
  localStorage.setItem(chaveEstadoLei(),
    JSON.stringify({ ...base, ...patchCanonico, savedAt: Date.now() })); } catch {} };

/* Cache local vencido: cópia guardada antes da correção do tachado
   repetia redações históricas (LGPD art. 5º, VIII 4x) até clicar em
   Atualizar. Agora a cópia é validada ao ler: com histórico/duplicado
   ela é limpa na hora (só a vigente, que no Planalto é a última) e
   o refresh automático substitui pelo texto oficial, sem clique. */
const ROTULO_TRECHO = /^(Art\.?\s*\d+[º°o]?(?:-[A-Z])?|[IVXLC]+(?:-[A-Z])?|§\s*\d+[º°o]?(?:-[A-Z])?)(?=[\s\-–—.])/i;
const textoComHistorico = (text: string) => {
  const linhas = (text || "").split("\n").map(l => l.trim()).filter(Boolean);
  return linhas.some((a, i) => {
    const b = linhas[i + 1]; if (!b) return false;
    const ma = ROTULO_TRECHO.exec(a), mb = ROTULO_TRECHO.exec(b);
    return !!(ma && mb && ma[1].toLowerCase() === mb[1].toLowerCase()
      && (/\(reda/i.test(a) || /\(reda/i.test(b) || /\(inclu/i.test(a)));
  });
};
const limparHistoricoLocal = (text: string) => {
  const linhas = (text || "").split("\n");
  return linhas.filter((linha, i) => {
    const atual = linha.trim(), proxima = (linhas[i + 1] || "").trim();
    const ma = ROTULO_TRECHO.exec(atual), mb = ROTULO_TRECHO.exec(proxima);
    if (ma && mb && ma[1].toLowerCase() === mb[1].toLowerCase()
      && (/\(reda/i.test(atual) || /\(reda/i.test(proxima) || /\(inclu/i.test(atual)
        || atual.length <= ma[1].length + 3)) return false;
    return !(atual && atual === (linhas[i - 1] || "").trim());
  }).join("\n");
};
const donoLei = () => { try {
  const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
  return u?.id ? `user:${u.id}` : `aluno:${localStorage.getItem("bancoiq_aluno") || "visitante"}`;
} catch { return "visitante"; } };
// Cache por dono (ciclo 52): conta nova neste aparelho nao le lei
// guardada da conta anterior.
const CHAVE_CACHE_LEI = (key: string) => `bancoiq_lei_cache_v3_${donoLei()}_${key}`;
const CHAVE_CATALOGO_LEI = () => `bancoiq_lei_catalogo_${donoLei()}`;
// v17.22i: mesma junta curada do backend (lei_seca.py), aplicada ja na
// leitura da copia guardada e na resposta do servidor. Sem isso, a
// primeira exibicao apos a v17.22h mostrava a copia antiga do aparelho
// com "jurisdicio nal"/"Consti tuicao" ate a revalidacao silenciosa
// chegar (auditoria ao vivo 22/12: quebrado na 1a carga, inteiro depois).
const PALAVRAS_QUEBRADAS: [RegExp, string][] = [
  [/jurisdicio nal/g, "jurisdicional"],
  [/Consti tui\u00e7\u00e3o/g, "Constitui\u00e7\u00e3o"],
  [/consti tui\u00e7\u00e3o/g, "constitui\u00e7\u00e3o"],
  [/admi nistrativ/g, "administrativ"],
  [/funcio nal/g, "funcional"],
  [/or\u00e7ament\u00e1 ria/g, "or\u00e7ament\u00e1ria"],
  [/Defen soria/g, "Defensoria"],
  [/defen soria/g, "defensoria"],
];
const juntarPalavrasQuebradas = (texto: string): string =>
  PALAVRAS_QUEBRADAS.reduce((acc, [padrao, junta]) => acc.replace(padrao, junta), texto || "");
// P0.2: gerar por IA e atualizar a lei exigem login (refresh, só o dono)
const cabecalhoAuth = (): Record<string, string> => {
  try { const t = localStorage.getItem("bancoiq_token") || "";
        return t ? { Authorization: `Bearer ${t}` } : {}; } catch { return {}; }
};
// Copia guardada so entra com texto e titulo de verdade; data/url/
// aviso com forma errada viram vazio, nao "Invalid Date" nem quebra.
const leiGuardadaOk = (v: any, key = ""): Law | null => v
  && typeof v.text === "string" && v.text.trim() !== ""
  && typeof v.title === "string" && v.title.trim() !== ""
  ? { key: typeof v.key === "string" && v.key ? v.key : key,
      title: v.title, text: juntarPalavrasQuebradas(v.text),
      url: typeof v.url === "string" && v.url ? v.url : null,
      fetched_at: typeof v.fetched_at === "string" ? v.fetched_at : "",
      warning: typeof v.warning === "string" ? v.warning : "" }
  : null;
const lerCacheLei = (key: string): { law: Law | null; vencido: boolean } => {
  try {
    // geração antiga (sem validação): migra já limpa e purga a chave velha
    const antiga = localStorage.getItem(`bancoiq_lei_cache_${key}`);
    if (antiga) {
      localStorage.removeItem(`bancoiq_lei_cache_${key}`);
      if (!localStorage.getItem(CHAVE_CACHE_LEI(key))) {
        const velha = leiGuardadaOk(JSON.parse(antiga), key);
        if (velha) {
          const limpo = { ...velha, text: limparHistoricoLocal(velha.text) };
          try { localStorage.setItem(CHAVE_CACHE_LEI(key), JSON.stringify(limpo)); } catch {}
          return { law: limpo, vencido: true };
        }
      }
    }
    const cache = leiGuardadaOk(JSON.parse(localStorage.getItem(CHAVE_CACHE_LEI(key)) || "null"), key);
    if (!cache) return { law: null, vencido: false };
    if (!textoComHistorico(cache.text)) return { law: cache, vencido: false };
    const limpo = { ...cache, text: limparHistoricoLocal(cache.text) };
    try { localStorage.setItem(CHAVE_CACHE_LEI(key), JSON.stringify(limpo)); } catch {}
    return { law: limpo, vencido: true };
  } catch { return { law: null, vencido: false }; }
};

export default function LeiSeca({ api, abrirLei, onLeiAberta }: { api: string; abrirLei?: { key: string; linha?: number | null; nonce: number } | null; onLeiAberta?: (titulo: string | null) => void }) {
  const [catalog, setCatalog] = useState<Group[] | null>(null);
  const [novaLei, setNovaLei] = useState({ titulo: "", disciplina: "", texto: "", url: "" });
  const [novaLeiMsg, setNovaLeiMsg] = useState("");
  const [salvandoLei, setSalvandoLei] = useState(false);
  const [catalogErro, setCatalogErro] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [law, setLaw] = useState<Law | null>(null);
  useEffect(() => { onLeiAberta?.(law ? nomeExibicao(law.title) : null); }, [law?.title]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onLeiAberta?.(null), []); // eslint-disable-line react-hooks/exhaustive-deps
  const [loading, setLoading] = useState<string | null>(null);
  const [err, setErr] = useState<{ key: string; msg: string } | null>(null);
  const [busca, setBusca] = useState("");
  const [ocorrencia, setOcorrencia] = useState(0);
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfMsg, setPdfMsg] = useState("");
  const [link, setLink] = useState(""); const [paste, setPaste] = useState("");
  const [arts, setArts] = useState("");
  const [zoom, setZoom] = useState(115);
  const [filtroAtivo, setFiltroAtivo] = useState("");
  const [qtdGeradas, setQtdGeradas] = useState(10);
  const [menuQtd, setMenuQtd] = useState<"" | "banco" | "ia" | "spider">("");
  const [gerando, setGerando] = useState(false);
  const [gerandoSeg, setGerandoSeg] = useState(0);
  const [geradasChegaram, setGeradasChegaram] = useState(0);
  const [carregandoSeg, setCarregandoSeg] = useState(0);
  const [faltamGeradas, setFaltamGeradas] = useState(0);
  const [gerarMsg, setGerarMsg] = useState("");
  const [dicaLei, setDicaLei] = useState("");
  const [atualizandoLei, setAtualizandoLei] = useState(false);
  const [atualizacaoLeiMsg, setAtualizacaoLeiMsg] = useState("");
  const buscaLeiRef = useRef<HTMLInputElement>(null);
  const [bancoSemQuestao, setBancoSemQuestao] = useState(false);
  const [sessao, setSessao] = useState<SessaoGerada | null>(null);
  const [cardsIa, setCardsIa] = useState(0);
  /* Toda questão gerada vira flashcard automaticamente (frente
     pergunta, verso gabarito comentado), deck lei/artigo, sem
     duplicar — inclusive a sessão restaurada no F5. Respostas já
     dadas entram nas métricas reais do dashboard de IA. */
  useEffect(() => {
    if (!sessao?.questions.length || !law) return;
    const meta = { lei: nomeExibicao(law.title), labels: sessao.labels,
      fonte: sessao.fonte || "ia" } as const;
    const { total } = salvarFlashcardsIa(sessao.questions, meta);
    setCardsIa(total);
    registrarSessaoIa(sessao.id, meta, sessao.questions.length);
    Object.entries(respostasGeradas).forEach(([i, letra]) => {
      const q = sessao.questions[Number(i)];
      if (q) registrarRespostaIa(sessao.id, Number(i), q, meta, letra);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sessao, law?.key]);
  const [qAtual, setQAtual] = useState(0);
  const [respostasGeradas, setRespostasGeradas] = useState<Record<number, string>>({});
  // Tesourinha + confirmar (v17.14k): clicar só marca; resposta só no confirmar.
  const [marcadasGeradas, setMarcadasGeradas] = useState<Record<number, string>>({});
  const [cortadasGeradas, setCortadasGeradas] = useState<Record<number, string[]>>({});
  const [comentarioLiberado, setComentarioLiberado] = useState<Record<number, boolean>>({});
  const textRef = useRef<HTMLDivElement>(null);
  const leituraRef = useRef<HTMLDivElement>(null);
  const [menuLei, setMenuLei] = useState(false);
  const [painelArtigosAberto, setPainelArtigosAberto] = useState(false);
  const menuLeiBtnRef = useRef<HTMLButtonElement | null>(null);
  const menuQtdBtnRefs = useRef<Record<string, HTMLButtonElement | null>>({});
  const [telaInteira, setTelaInteira] = useState(false);
  // Ciclo 43 (Jon 29/12): icone amarelo flutuante retirado da Lei
  // expandida (sem serventia/inadequado). Grifos seguem pela selecao
  // de texto e pelo painel Marcar na lei (ferramentas livres).
  useEffect(() => { const f = () => setTelaInteira(!!document.fullscreenElement);
    document.addEventListener("fullscreenchange", f);
    return () => document.removeEventListener("fullscreenchange", f); }, []);
  // Relogio transita junto (Jon 23/12 10:36): a tela inteira e da
  // raiz do site, nao so do bloco da lei, entao barra do cronometro
  // e bolinha livre continuam visiveis/acessiveis na leitura.
  useEffect(() => {
    if (telaInteira) document.documentElement.dataset.leiTelaInteira = "1";
    else delete document.documentElement.dataset.leiTelaInteira;
    return () => { delete document.documentElement.dataset.leiTelaInteira; };
  }, [telaInteira]);
  // Menu aberto manda no Escape: fecha só o menu (efeito abaixo),
  // sem sair da tela cheia junto.
  useEffect(() => { if (!telaInteira || menuLei || menuQtd) return;
    const f = (e: KeyboardEvent) => { if (e.key === "Escape" && !document.fullscreenElement) setTelaInteira(false); };
    document.addEventListener("keydown", f);
    return () => document.removeEventListener("keydown", f); }, [telaInteira, menuLei, menuQtd]);
  useEffect(() => { if (!menuLei && !menuQtd) return;
    const f = (e: KeyboardEvent) => { if (e.key !== "Escape") return;
      const alvo = menuLei ? menuLeiBtnRef.current : menuQtdBtnRefs.current[menuQtd];
      setMenuLei(false); setMenuQtd(""); alvo?.focus(); };
    document.addEventListener("keydown", f);
    return () => document.removeEventListener("keydown", f); }, [menuLei, menuQtd]);
  const alternarTelaInteira = async () => {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else if (telaInteira) setTelaInteira(false);
      else await document.documentElement.requestFullscreen();
    } catch { setTelaInteira(v => !v); }
  };
  const pendenteRef = useRef<number | null>(null);
  const scrollSalvoRef = useRef(0);
  // Última rolagem conhecida: ao sair, a caixa já desmontou e o
  // scrollTop dela volta a 0 — salvar do DOM apagava a posição.
  const ultimoScrollRef = useRef(0);
  const usuarioMexeuScrollRef = useRef(false);
  // Navegacao explicita (buscar, limpar, ir ao trecho) cancela a
  // retomada: sem isso o efeito de restaurar, que depende de
  // shown.length, puxava a caixa de volta a linha salva por ate 5s
  // depois de ele digitar na busca (que rola ao topo).
  const linhaSalvaRef = useRef(0);
  const restaurouScrollRef = useRef(false);
  const cancelouRetomadaRef = useRef(false);
  const restaurouLeiRef = useRef(false);
  const pedidoLeiRef = useRef(0);
  // Gerar/banco/atualizar de uma lei nao pode cair na tela de outra:
  // trocar de lei ou voltar a lista invalida a operacao em andamento.
  const operacaoLeiRef = useRef(0);
  const pdfLeiRef = useRef(0);
  const invalidarOperacaoLei = () => { operacaoLeiRef.current++;
    setGerando(false); setAtualizandoLei(false); pdfLeiRef.current++; setPdfBusy(false); };
  const rolarAteLinha = useCallback((linha: number, destaqueId?: string) => {
    cancelouRetomadaRef.current = true;
    // A lei tem milhares de parágrafos: o elemento pode demorar a entrar
    // no DOM. Retenta por até ~6s em vez de desistir no topo (busca
    // global abria a CF no art. 1º sem ir ao trecho).
    let tentativas = 0;
    const tentar = () => {
      const alvo = (destaqueId && document.querySelector(`[data-destaque-id="${destaqueId}"]`))
        || document.getElementById(`ln-${linha}`);
      if (alvo) {
        const caixa = textRef.current;
        if (caixa && caixa.contains(alvo)) {
          caixa.scrollTo({ top: (alvo as HTMLElement).offsetTop - caixa.clientHeight / 3, behavior: "smooth" });
        }
        alvo.scrollIntoView({ behavior: "smooth", block: "center" });
        setLinhaDestacada(linha);
        setTimeout(() => setLinhaDestacada(null), 6000);
        return;
      }
      if (++tentativas < 30) setTimeout(tentar, 200);
    };
    setTimeout(tentar, 60);
  }, []);
  const irAoDestaque = (h: Hl) => {
    const m = h.scope.match(/^lei:([^:]+):(\d+)$/);
    if (m) {
      const linha = Number(m[2]);
      if (law && law.key === m[1]) { setBusca(""); setFiltroAtivo(""); rolarAteLinha(linha, h.id); }
      else { pendenteRef.current = linha; openLaw(m[1]); }
      return;
    }
    // anotação espacial (nota/caixa/balão/desenho/área): scope é a superfície;
    // a âncora guardada nos dados aponta a linha, senão rola até o elemento
    const sup = h.scope.match(/^lei:([^:]+):superficie$/);
    if (!sup) return;
    let ancora = "";
    try { ancora = JSON.parse(h.dados || "{}").ancora || ""; } catch {}
    const linhaAncora = ancora.match(/^ln-(\d+)$/);
    if (law && law.key === sup[1]) {
      setBusca(""); setFiltroAtivo("");
      if (linhaAncora) rolarAteLinha(Number(linhaAncora[1]), h.id);
      else { cancelouRetomadaRef.current = true;
        setTimeout(() => document.querySelector(`[data-anotacao-id="${h.id}"]`)
          ?.scrollIntoView({ behavior: "smooth", block: "center" }), 80); }
    } else if (linhaAncora) { pendenteRef.current = Number(linhaAncora[1]); openLaw(sup[1]); }
    else openLaw(sup[1]);
  };
  const [linhaDestacada, setLinhaDestacada] = useState<number | null>(null);
  useEffect(() => {
    if (law && pendenteRef.current !== null) {
      const linha = pendenteRef.current; pendenteRef.current = null;
      rolarAteLinha(linha);
    }
  }, [law, rolarAteLinha]);
  useEffect(() => { try { const z = Number(lerPrefDono("bancoiq_lei_zoom")); if (z >= 100 && z <= 220) setZoom(z); } catch {} }, []);
  const mudarZoom = (z: number) => { const v = Math.min(220, Math.max(100, z)); setZoom(v); gravarPrefDono("bancoiq_lei_zoom", String(v)); };

  const loadCatalog = useCallback(async () => {
    try {
      const alunoLocal = (() => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } })();
      const r = await fetch(`${api}/lei-seca${alunoLocal ? `?aluno=${alunoLocal}` : ""}`, { headers: cabecalhoAuth() });
      if (!r.ok) throw new Error();
      const j = await r.json();
      // Catalogo com forma errada nao derruba a lista: so grupo com
      // topicos de verdade entra; resto vira erro com Tentar de novo.
      if (!Array.isArray(j)) throw new Error();
      const grupos: Group[] = j.filter((g: any) => g && Array.isArray(g.topics))
        .map((g: any) => ({ group: typeof g.group === "string" ? g.group : "",
          subject: typeof g.subject === "string" && g.subject ? g.subject : "Normas",
          topics: g.topics.filter((t: any) => t && typeof t.key === "string" && t.key
            && typeof t.title === "string" && t.title.trim() !== "")
            .map((t: any) => ({ key: t.key, title: t.title,
              url: typeof t.url === "string" && t.url ? t.url : null,
              note: typeof t.note === "string" ? t.note : "",
              downloaded: !!t.downloaded,
              fetched_at: typeof t.fetched_at === "string" ? t.fetched_at : null })) }))
        .filter(g => g.topics.length > 0);
      setCatalog(grupos); setCatalogErro("");
      try { localStorage.setItem(CHAVE_CATALOGO_LEI(), JSON.stringify(grupos)); } catch {}
    } catch {
      // S-359 offline: lista guardada abre as leis ja baixadas.
      try { const copia = JSON.parse(localStorage.getItem(CHAVE_CATALOGO_LEI()) || "null");
        if (Array.isArray(copia) && copia.length) { setCatalog(copia);
          setCatalogErro("Sem internet agora: mostrando a lista de leis guardada neste aparelho. Leis já abertas abrem da cópia local."); return; } } catch {}
      setCatalogErro("Não consegui carregar o catálogo de leis agora. O servidor pode estar acordando — toque em Tentar de novo em instantes."); }
  }, [api]);
  useEffect(() => { loadCatalog(); }, [loadCatalog]);

  const call = async (key: string, path = "", init?: RequestInit, manter = false, silencioso = false) => {
    const pedido = ++pedidoLeiRef.current;
    const vigente = () => pedidoLeiRef.current === pedido;
    if (!silencioso) setLoading(key); setErr(null); setCarregandoSeg(0);
    const inicio = Date.now();
    const relogio = window.setInterval(
      () => setCarregandoSeg(Math.floor((Date.now() - inicio) / 1000)), 500);
    const alunoLocal = (() => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } })();
    const initAuth: RequestInit = { ...init,
      headers: { ...(init?.headers as Record<string, string> || {}), ...cabecalhoAuth() } };
    const urlCall = `${api}/lei-seca/${key}${path}${alunoLocal ? `?aluno=${alunoLocal}` : ""}`;
    const ctrl = new AbortController();
    const teto = window.setTimeout(() => ctrl.abort(), 45000);
    const initTeto: RequestInit = { ...initAuth, signal: ctrl.signal };
    try {
      let r = await fetch(urlCall, initTeto);
      if (!r.ok && !path && !lerCacheLei(key).law) {
        // sem cache e servidor tropeçou (ex.: Planalto fechou a conexão):
        // uma nova tentativa automática antes de mostrar erro
        await new Promise(res => setTimeout(res, 2000));
        r = await fetch(urlCall, initTeto);
      }
      let j = await r.json();
      if (!r.ok) throw new Error(mensagemErro(j.detail, "Falha"));
      // cópia do servidor ainda com histórico: refresh automático, sem clique
      if (!path && j?.text && textoComHistorico(j.text)) {
        try {
          const r2 = await fetch(`${api}/lei-seca/${key}/refresh`,
            { method: "POST", headers: cabecalhoAuth() });
          const j2 = await r2.json();
          if (r2.ok && j2?.text) j = j2;
        } catch {}
        if (textoComHistorico(j.text)) j = { ...j, text: limparHistoricoLocal(j.text) };
      }
      if (j?.text && typeof j.text === "string") j = { ...j, text: juntarPalavrasQuebradas(j.text) };
      if (!vigente()) return; // resposta antiga nao troca a lei escolhida depois
      setLaw(j);
      if (!manter) { setBusca(""); setArts(""); setFiltroAtivo(""); setSessao(null); }
      setPdfMsg(""); setGerarMsg(""); loadCatalog();
      try { localStorage.setItem(CHAVE_CACHE_LEI(key), JSON.stringify(j)); } catch {}
    } catch (e) {
      if (!vigente()) return;
      // sem rede/servidor: mostra a cópia guardada neste aparelho, se houver
      const { law: cache } = lerCacheLei(key);
      if (cache && !path) { setLaw({ ...cache, warning: "Mostrando a cópia guardada neste aparelho (servidor sem responder agora)." }); }
      else { setLaw(null); setErr({ key, msg: e instanceof TypeError ? "Não foi possível falar com o servidor agora. Ele pode estar acordando: tente de novo em instantes." : limpaCopy((e as Error).message) }); }
    }
    finally { window.clearTimeout(teto); window.clearInterval(relogio); if (!silencioso && vigente()) setLoading(null); }
  };
  const openLaw = (key: string, manter = false) => {
    invalidarOperacaoLei();
    // Reabrir a MESMA lei pela lista retoma onde parou (rolagem/busca
    // salvas); lei diferente começa do topo, sem herdar nada. Pedido
    // com linha-âncora (busca/link interno) manda mais que a retomada.
    if (!manter && pendenteRef.current === null) {
      const salvo = lerEstadoLei();
      // cf88-b (Direito Constitucional) e cf88 são a mesma lei: a
      // chave salva é a canônica cf88, a da lista pode ser cf88-b.
      if (salvo && chaveCanonicaLei(salvo.key) === chaveCanonicaLei(key)) { manter = true;
        scrollSalvoRef.current = salvo.scroll || 0;
        ultimoScrollRef.current = salvo.scroll || 0;
        linhaSalvaRef.current = salvo.linha || 0;
        restaurouScrollRef.current = false;
        usuarioMexeuScrollRef.current = false; cancelouRetomadaRef.current = false;
        setBusca(salvo.busca || ""); setFiltroAtivo(salvo.filtroAtivo || "");
        setArts(salvo.arts || ""); setOcorrencia(salvo.ocorrencia || 0); }
    }
    // cópia guardada aparece na hora; a versão do servidor substitui ao chegar
    if (!manter) { scrollSalvoRef.current = 0; ultimoScrollRef.current = 0; linhaSalvaRef.current = 0; restaurouScrollRef.current = false; usuarioMexeuScrollRef.current = false; cancelouRetomadaRef.current = false;
      // grava a escolha ja no clique: sair antes de carregar nao volta a lei anterior
      gravarEstadoLei({ key, busca: "", filtroAtivo: "", arts: "", ocorrencia: 0,
        scroll: 0, sessao: null, qAtual: 0, respostasGeradas: {} }); }
    const { law: cache, vencido } = lerCacheLei(key);
    if (cache) { setLaw(cache); setErr(null);
      if (!manter) { setBusca(""); setFiltroAtivo(""); } }
    else { setLaw(null); setErr({ key, msg: "" }); }
    // cache vencido já foi limpo/migrado na leitura; busca a vigente no
    // servidor sem Atualizar manual (refresh forçado exige login/admin)
    // copia valida: revalida em silencio, sem selo "Atualizando" preso
    call(key, "", undefined, manter, !!cache && !vencido);
  };
  // Busca global / cockpit: abrir direto na lei pedida.
  useEffect(() => { if (abrirLei) {
      // Pedido antigo (busca global) nao reabre lei anterior ao voltar ao
      // Acervo se depois dele o John ja escolheu/rolou outra lei.
      const salvo = lerEstadoLei();
      if (salvo && (salvo.savedAt || 0) > abrirLei.nonce) return;
      if (abrirLei.linha !== null && abrirLei.linha !== undefined)
        pendenteRef.current = abrirLei.linha;
      openLaw(abrirLei.key);
    } // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abrirLei?.nonce]);
  // Restaura o local exato no F5/login (abrirLei explícito manda mais).
  useEffect(() => {
    if (restaurouLeiRef.current) return;
    restaurouLeiRef.current = true;
    const salvo = lerEstadoLei();
    if (abrirLei && (!salvo || (salvo.savedAt || 0) <= abrirLei.nonce)) return;
    if (!salvo) return;
    setBusca(salvo.busca || ""); setFiltroAtivo(salvo.filtroAtivo || "");
    setArts(salvo.arts || ""); setOcorrencia(salvo.ocorrencia || 0);
    if (salvo.sessao) { setSessao(salvo.sessao); setQAtual(salvo.qAtual || 0);
      setRespostasGeradas(salvo.respostasGeradas || {}); setComentarioLiberado(Object.fromEntries(Object.keys(salvo.respostasGeradas || {}).map(k=>[k,true]))); }
    scrollSalvoRef.current = salvo.scroll || 0;
    ultimoScrollRef.current = salvo.scroll || 0;
    linhaSalvaRef.current = salvo.linha || 0;
    restaurouScrollRef.current = false;
    usuarioMexeuScrollRef.current = false; cancelouRetomadaRef.current = false;
    openLaw(salvo.key, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  // Salva o local exato a cada mudança (sem apagar na abertura).
  useEffect(() => {
    if (!law?.key) return;
    gravarEstadoLei({ key: law.key, busca, filtroAtivo, arts, ocorrencia,
      sessao, qAtual, respostasGeradas });
  }, [law?.key, busca, filtroAtivo, arts, ocorrencia, sessao, qAtual, respostasGeradas]);
  const lines = useMemo(() => law ? reflow(law.text) : [], [law]);
  // UM campo tudo-em-um: "5, 37" / "5-10" = artigos; "5 XXIII" / "5 caput" / "37 §6" = trechos; resto = texto
  // Busca AO VIVO (pedido do John): digitou, já aparece — sem Enter.
  // Token incompleto no fim ("37 §", "5,", "5-") não apaga o resultado
  // anterior: vale o que já dá para entender enquanto ele digita.
  const buscaArtigos = useMemo(() => {
    const b = busca.trim().replace(/[\s,;\-–—§]+$/, ""); if (!b) return null;
    const sel = parseTrechos(b);
    return sel.keys.length && sel.invalid.length === 0 ? sel : null;
  }, [busca]);
  // Artigo/trecho digitado filtra na hora; filtroAtivo (Enter/restaurado)
  // só manda quando o campo não tem uma busca de artigo válida.
  const filtro = useMemo(() => {
    // Digitando texto, a busca vale na lei toda (filtro antigo não prende).
    const alvo = buscaArtigos ? busca.trim().replace(/[\s,;\-–—§]+$/, "")
      : busca.trim() ? "" : filtroAtivo.trim();
    return alvo ? articleLineIndexes(lines, alvo) : null;
  }, [lines, filtroAtivo, buscaArtigos, busca]);
  const temPartes = !!buscaArtigos?.keys.some(k => k.partes?.length);
  const term = buscaArtigos ? "" : busca.trim();
  const shown = useMemo(() => {
    const base = filtro ? filtro.entries.map(e => [e.index, lines[e.index], e.header] as const) : lines.map((l, i) => [i, l, undefined] as const);
    const t = semAcento(term);
    if (!t) return base;
    return base.filter(([, l]) => semAcento(l).includes(t)).slice(0, 400);
  }, [lines, term, filtro]);
  const primeiraBuscaRef = useRef(true);
  useEffect(() => { // não zera a ocorrência restaurada na abertura
    if (primeiraBuscaRef.current) { primeiraBuscaRef.current = false; return; }
    setOcorrencia(0); }, [busca, filtroAtivo]);
  // Rolagem interna da caixa: salva ao rolar e restaura no F5
  // (conteúdo/filtro chegam async: tenta por alguns segundos,
  // até o John rolar manualmente).
  useEffect(() => {
    const caixa = textRef.current;
    if (!caixa || !law?.key) return;
    let pendente = 0;
    const salvarScroll = () => { const salvo = lerEstadoLei();
      if (!salvo || chaveCanonicaLei(salvo.key) !== chaveCanonicaLei(law.key)) return;
      const topo = caixa.isConnected ? caixa.scrollTop : ultimoScrollRef.current;
      if (caixa.isConnected) ultimoScrollRef.current = topo;
      // Ancora por linha: scrollTop sozinho se perde se a caixa
      // remontar/clamp; a linha visivel sobrevive a qualquer altura.
      let linha = linhaSalvaRef.current;
      if (caixa.isConnected && topo > 20) {
        const els = caixa.querySelectorAll<HTMLElement>('[id^="ln-"]');
        for (const el of els) { if (el.offsetTop >= topo - 4) {
          linha = Number(el.id.slice(3)) || linha; break; } }
        linhaSalvaRef.current = linha;
      }
      gravarEstadoLei({ key: law.key, scroll: topo, linha }); };
    const aoRolar = () => { if (!caixa.isConnected) return;
      ultimoScrollRef.current = caixa.scrollTop; if (pendente) return;
      pendente = window.setTimeout(() => { pendente = 0; salvarScroll(); }, 150); };
    const aoMexer = () => { usuarioMexeuScrollRef.current = true; };
    caixa.addEventListener("scroll", aoRolar, { passive: true });
    caixa.addEventListener("wheel", aoMexer, { passive: true });
    caixa.addEventListener("touchmove", aoMexer, { passive: true });
    window.addEventListener("pagehide", salvarScroll);
    document.addEventListener("visibilitychange", salvarScroll);
    return () => { salvarScroll(); caixa.removeEventListener("scroll", aoRolar);
      document.removeEventListener("visibilitychange", salvarScroll);
      caixa.removeEventListener("wheel", aoMexer);
      caixa.removeEventListener("touchmove", aoMexer);
      window.removeEventListener("pagehide", salvarScroll);
      if (pendente) window.clearTimeout(pendente); };
  }, [law?.key, sessao]);
  useEffect(() => {
    const alvo = scrollSalvoRef.current;
    const linha = linhaSalvaRef.current;
    if (!law?.key || ((!alvo || alvo < 20) && !linha)) return;
    const tentativas = [0, 150, 400, 900, 1800, 3200, 5000].map(ms =>
      window.setTimeout(() => {
        // Wheel da automacao/usuario ANTES de restaurar nao cancela:
        // so para de insistir depois que ja retomou e ele mexeu.
        if (cancelouRetomadaRef.current) return;
        if (restaurouScrollRef.current && usuarioMexeuScrollRef.current) return;
        const caixa = textRef.current;
        if (!caixa) return;
        const el = linha ? document.getElementById(`ln-${linha}`) : null;
        const destino = el && caixa.contains(el)
          ? Math.max(0, (el as HTMLElement).offsetTop - 12) : alvo;
        if (destino > 20 && Math.abs(caixa.scrollTop - destino) > 4)
          caixa.scrollTo({ top: destino, behavior: "instant" as ScrollBehavior });
        if (destino > 20 && Math.abs(caixa.scrollTop - destino) <= 8)
          restaurouScrollRef.current = true;
      }, ms));
    return () => tentativas.forEach(t => window.clearTimeout(t));
  }, [law, shown.length, filtroAtivo, sessao]);
  // Ocorrencia restaurada pode passar do total atual (lei atualizada/
  // busca menor): exibicao e navegacao partem do limite real.
  const ocorrenciaOk = shown.length
    ? Math.min(Math.max(0, Math.trunc(ocorrencia) || 0), shown.length - 1) : 0;
  const irOcorrencia = (delta: number) => {
    if (!shown.length) return;
    cancelouRetomadaRef.current = true;
    const n = ((ocorrenciaOk + delta) % shown.length + shown.length) % shown.length;
    setOcorrencia(n);
    document.getElementById(`ln-${shown[n][0]}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  const atualizarLeiOficial = async () => {
    if (!law || atualizandoLei) return;
    const key = law.key; const scroll = textRef.current?.scrollTop || 0;
    const operacao = ++operacaoLeiRef.current;
    const vigente = () => operacaoLeiRef.current === operacao;
    setAtualizandoLei(true); setAtualizacaoLeiMsg("");
    try {
      const r = await fetch(`${api}/lei-seca/${key}/refresh`, { method: "POST", headers: cabecalhoAuth() });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j?.text) throw new Error(j?.detail || "Não consegui atualizar agora.");
      j.text = juntarPalavrasQuebradas(j.text);
      // Trocou de lei no meio: guarda a copia, mas nao reabre a antiga.
      try { localStorage.setItem(CHAVE_CACHE_LEI(key), JSON.stringify(j)); } catch {}
      if (!vigente()) return;
      // Atualizar troca o objeto da lei e reagendaria a retomada, puxando
      // de volta a linha salva; aqui manda a posicao atual (scroll abaixo).
      cancelouRetomadaRef.current = true;
      setLaw(j); try { localStorage.setItem(CHAVE_CACHE_LEI(key), JSON.stringify(j)); } catch {}
      loadCatalog();
      const artigos = (j.text.match(/^Art\.?\s*\d+/gim) || []).length;
      setAtualizacaoLeiMsg(`Lei atualizada da fonte oficial em ${fmt(j.fetched_at)} · texto completo recarregado${artigos ? ` · ${fmtMilhar(artigos)} artigos` : ""}. Seus grifos foram mantidos.`);
      requestAnimationFrame(() => { if (textRef.current) textRef.current.scrollTop = scroll; });
    } catch (e) { if (vigente()) setAtualizacaoLeiMsg(limpaCopy((e as Error).message) || "Não consegui atualizar agora. A cópia atual foi mantida."); }
    finally { if (vigente()) setAtualizandoLei(false); }
  };
  const gerarPdf = async (opts: { articles?: string; term?: string }) => {
    if (!law) return;
    const pdf = ++pdfLeiRef.current;
    const vigente = () => pdfLeiRef.current === pdf;
    setPdfBusy(true); setPdfMsg("");
    try {
      const baixado = typeof law.fetched_at === "string" && law.fetched_at
        ? law.fetched_at + (law.fetched_at.endsWith("Z") ? "" : "Z")
        : new Date().toISOString();
      const { warnings } = await saveLawPdf({ title: law.title, text: law.text, url: law.url || undefined,
        fetchedAt: baixado, ...opts });
      if (vigente()) setPdfMsg(warnings.join(" · "));
    } catch (e: any) { if (vigente()) setPdfMsg("Não consegui gerar o PDF: " + (e?.message || e)); }
    if (vigente()) setPdfBusy(false);
  };
  // artigos para gerar questões: caixinhas marcadas, ou o filtro/busca de artigos ativo
  const selecaoGeracao = arts.trim() || filtroAtivo.trim() || (buscaArtigos ? busca.trim() : "");
  const pdfBuscaVazia = !!term && shown.length === 0;
  // Botão nunca morto: sem artigo selecionado, clicar leva à busca com dica visível.
  const pedirArtigo = (acao: string) => {
    cancelouRetomadaRef.current = true;
    setDicaLei(`${acao}: digite o artigo ou trecho na busca abaixo (ex.: 5,11 ou 37 §6) ou marque as caixinhas dos artigos — aí clique de novo.`);
    buscaLeiRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    window.setTimeout(() => buscaLeiRef.current?.focus({ preventScroll: true }), 250);
  };
  const gerarQuestoes = async (completar = false, novo = false, qtdOverride?: number, retentou = false) => {
    if (!law || !selecaoGeracao) return;
    if (!cabecalhoAuth().Authorization) {
      setBancoSemQuestao(false);
      setGerarMsg("Gerar por IA pede conta grátis. Entre ou crie sua conta e tente de novo — a lei e as inéditas seguem abertas para visitante.");
      return;
    }
    const pedir = completar && faltamGeradas > 0 ? faltamGeradas : (qtdOverride ?? qtdGeradas);
    const operacao = ++operacaoLeiRef.current;
    const vigente = () => operacaoLeiRef.current === operacao;
    setGerando(true); setGerarMsg(""); setGerandoSeg(0); setGeradasChegaram(0);
    const inicio = Date.now();
    const relogio = window.setInterval(
      () => { if (vigente()) setGerandoSeg(Math.floor((Date.now() - inicio) / 1000)); }, 250);
    const base: QuestaoGerada[] = completar && sessao ? sessao.questions : [];
    let recebidas: QuestaoGerada[] = [];
    try {
      // streaming: cada questão entra na tela assim que fica pronta,
      // sem esperar o lote inteiro (antes: 1-3min olhando "Gerando…")
      const r = await fetch(`${api}/lei-seca/${law.key}/questoes/stream`, {
        method: "POST", headers: { "Content-Type": "application/json", ...cabecalhoAuth() },
        body: JSON.stringify({ articles: selecaoGeracao, quantidade: pedir, novo }) });
      if (!r.ok || !r.body) {
        const j = await r.json().catch(() => ({}));
        throw new Error(mensagemErro(j.detail, "Falha ao gerar questões"));
      }
      const leitor = r.body.getReader();
      const dec = new TextDecoder();
      let resto = "";
      let fim: any = null;
      const tratar = (linha: string) => {
        if (!linha.trim() || !vigente()) return;
        const ev = JSON.parse(linha);
        if (ev.tipo === "questao") {
          // Questao incompleta do stream nao entra nem quebra a sessao.
          if (!questaoGeradaOk(ev.question)) return;
          recebidas = [...recebidas, { ...ev.question,
            explanation: typeof ev.question.explanation === "string" ? ev.question.explanation : "",
            artigo: typeof ev.question.artigo === "string" ? ev.question.artigo : "" }];
          setGeradasChegaram(recebidas.length);
          setSessao(prev => ({
            id: completar && prev ? prev.id : `${law.key}-${inicio}`,
            labels: prev && (completar || recebidas.length > 1) ? prev.labels : [],
            questions: [...base, ...recebidas],
            fonte: completar && prev?.fonte === "banco" ? "mista" : "ia",
          }));
          if (!completar && recebidas.length === 1) { setQAtual(0); setRespostasGeradas({}); setMarcadasGeradas({}); setCortadasGeradas({}); setComentarioLiberado({}); }
        } else if (ev.tipo === "fim") fim = ev;
        else if (ev.tipo === "erro") throw new Error(mensagemErro(ev.detail, "Falha ao gerar questões"));
      };
      for (;;) {
        const { done, value } = await leitor.read();
        if (done) break;
        resto += dec.decode(value, { stream: true });
        const partes = resto.split("\n");
        resto = partes.pop() || "";
        partes.forEach(tratar);
      }
      if (resto.trim()) tratar(resto);
      if (!vigente()) return;
      // S-124: stream que acaba sem fim/erro = conexao caiu no meio
      // (servidor reiniciou/deploy). Retenta 1x sozinho; depois,
      // mensagem honesta com a causa, nunca generico sem saida.
      if (!recebidas.length && !fim && !retentou) {
        window.clearInterval(relogio);
        return gerarQuestoes(completar, novo, qtdOverride, true);
      }
      if (!recebidas.length) throw new Error(fim
        ? "A IA terminou sem entregar questão válida desta vez. Tente de novo ou selecione outros artigos."
        : "A conexão caiu no meio da geração (o servidor pode ter reiniciado). Toque em Gerar IA de novo — ou use Inéditas/Gerar Spider.");
      if (Array.isArray(fim?.labels) && fim.labels.length)
        setSessao(prev => prev ? { ...prev,
          labels: fim.labels.filter((l: any) => typeof l === "string") } : prev);
      if (fim?.fonte === "banco")
        setSessao(prev => prev ? { ...prev, fonte: "banco" } : prev);
      const entregues = fim?.entregues ?? recebidas.length;
      setFaltamGeradas(Math.max(0, pedir - entregues));
      const avisos = [fim?.aviso || "", fim?.cache ? "Questões da última geração desta seleção (cache). Toque em Gerar novas para outras." : "",
        fim?.missing?.length ? `Não encontrei: ${fim.missing.join(", ")}` : ""].filter(Boolean);
      setGerarMsg(avisos.join(" · "));
    } catch (e: any) {
      if (vigente()) {
        if (!recebidas.length) setSessao(completar ? sessao : null);
        setGerarMsg(e instanceof TypeError ? "Não foi possível conectar ao servidor. Tente de novo." : (e?.message || String(e)));
      }
    }
    window.clearInterval(relogio);
    if (vigente()) setGerando(false);
  };
  // S-124 (ordem John 21:26): Spider gerador neste mesmo espaco.
  // Pedido entra em fila; estado honesto enviado/gerando/pronto/erro
  // com polling; questoes chegam aqui e viram flashcard automatico.
  const gerarSpider = async (qtdOverride?: number) => {
    if (!law || !selecaoGeracao) return;
    if (!cabecalhoAuth().Authorization) {
      setGerarMsg("Gerar pelo Spider pede a conta do dono do acervo. Entre e tente de novo.");
      return;
    }
    const pedir = qtdOverride ?? qtdGeradas;
    const operacao = ++operacaoLeiRef.current;
    const vigente = () => operacaoLeiRef.current === operacao;
    setGerando(true); setGerarMsg("Enviando pedido ao Spider…");
    setGerandoSeg(0); setGeradasChegaram(0); setBancoSemQuestao(false);
    const inicio = Date.now();
    const relogio = window.setInterval(
      () => { if (vigente()) setGerandoSeg(Math.floor((Date.now() - inicio) / 1000)); }, 500);
    try {
      const r = await fetch(`${api}/lei-seca/${law.key}/questoes/spider`, {
        method: "POST", headers: { "Content-Type": "application/json", ...cabecalhoAuth() },
        body: JSON.stringify({ articles: selecaoGeracao, quantidade: pedir }) });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensagemErro(j.detail, "Falha ao enviar o pedido ao Spider"));
      const taskId = j.task_id;
      // polling ate pronto/erro (teto ~12 min; pedido fica guardado)
      for (let i = 0; i < 144; i++) {
        if (!vigente()) return;
        const rs = await fetch(`${api}/lei-seca/questoes/spider/${taskId}`,
          { headers: cabecalhoAuth() });
        const st = await rs.json().catch(() => ({}));
        if (!rs.ok) throw new Error(mensagemErro(st.detail, "Falha ao conferir o pedido"));
        if (st.estado === "pronto") {
          const questoes = (Array.isArray(st.questions) ? st.questions : [])
            .filter(questaoGeradaOk);
          if (!questoes.length) throw new Error(st.erro || "O Spider não entregou questão válida.");
          setSessao({ id: `${law.key}-spider-${taskId}`,
            labels: Array.isArray(st.labels) ? st.labels : [],
            questions: questoes, fonte: "ia" });
          setQAtual(0); setRespostasGeradas({}); setMarcadasGeradas({});
          setCortadasGeradas({}); setComentarioLiberado({});
          setGeradasChegaram(questoes.length);
          setFaltamGeradas(Math.max(0, pedir - questoes.length));
          setGerarMsg([st.aviso || "",
            "Questões do Spider salvas também no seu banco (selo GERADA PELO SPIDER)."]
            .filter(Boolean).join(" · "));
          return;
        }
        if (st.estado === "erro") throw new Error(st.erro || "O Spider não conseguiu gerar.");
        setGerarMsg(st.aviso || (st.estado === "gerando"
          ? "O Spider está gerando as questões do trecho…"
          : "Pedido enviado ao Spider — ele acorda de 5 em 5 minutos."));
        await new Promise(res => setTimeout(res, 5000));
      }
      setGerarMsg("O pedido continua na fila do Spider (guardado). Volte daqui a pouco e peça de novo para conferir — ou use Inéditas/Gerar IA agora.");
    } catch (e: any) {
      if (vigente()) setGerarMsg(e instanceof TypeError
        ? "Não foi possível conectar ao servidor. Tente de novo."
        : (e?.message || String(e)));
    } finally {
      window.clearInterval(relogio);
      if (vigente()) setGerando(false);
    }
  };
  // Banco do Spider: pré-geradas e etiquetadas por artigo, instantâneo.
  // Só entrega questão do artigo/trecho selecionado; se faltar, avisa e
  // oferece completar por IA (nunca questão de outro artigo disfarçada).
  const buscarBanco = async (novas = false, qtdOverride?: number) => {
    if (!law || !selecaoGeracao) return;
    const operacao = ++operacaoLeiRef.current;
    const vigente = () => operacaoLeiRef.current === operacao;
    setGerando(true); setGerarMsg(""); setBancoSemQuestao(false);
    try {
      const excluir = novas && sessao ? sessao.questions.map(q => q.id).filter(Boolean) : [];
      const r = await fetch(`${api}/lei-seca/${law.key}/questoes/banco`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ articles: selecaoGeracao, quantidade: qtdOverride ?? qtdGeradas, excluir_ids: excluir }) });
      const j = await r.json().catch(() => ({}));
      if (!vigente()) return;
      if (!r.ok) throw new Error(mensagemErro(j.detail, "Falha ao buscar no banco"));
      const questoesBanco: QuestaoGerada[] = (Array.isArray(j.questions) ? j.questions : [])
        .filter(questaoGeradaOk).map((q: any) => ({ ...q,
          explanation: typeof q.explanation === "string" ? q.explanation : "",
          artigo: typeof q.artigo === "string" ? q.artigo : "" }));
      if (!questoesBanco.length) {
        setSessao(null); setFaltamGeradas(qtdOverride ?? qtdGeradas); setBancoSemQuestao(true);
        setGerarMsg(j.aviso || "O banco de inéditas ainda não tem questão desta seleção.");
        return;
      }
      setSessao({ id: `${law.key}-banco-${Date.now()}`,
        labels: Array.isArray(j.labels) ? j.labels.filter((l: any) => typeof l === "string") : [],
        questions: questoesBanco, fonte: "banco" });
      setQAtual(0); setRespostasGeradas({}); setMarcadasGeradas({}); setCortadasGeradas({}); setComentarioLiberado({});
      setFaltamGeradas(Math.max(0, Number.isFinite(Number(j.faltam)) && j.faltam !== null
        ? Math.trunc(Number(j.faltam))
        : (qtdOverride ?? qtdGeradas) - questoesBanco.length));
      setGerarMsg(j.aviso || "");
    } catch (e: any) {
      if (vigente()) setGerarMsg(e instanceof TypeError ? "Não foi possível conectar ao servidor. Tente de novo." : (e?.message || String(e)));
    }
    if (vigente()) setGerando(false);
  };
  // rótulo de cada linha que começa um artigo ("5", "5-A", "ADCT 3"), para as caixinhas de seleção
  const artLabel = useMemo(() => {
    const m = new Map<number, { label: string; id: string }>(); let adct = false;
    lines.forEach((l, i) => {
      if (isAdctHeading(l)) adct = true;
      const a = l.match(/^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b/)
        || (l.trim() === "Art." && lines[i + 1] ? lines[i + 1].match(/^(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b/) : null);
      if (a) { const suf = (a[2] || "").toUpperCase(); m.set(i, { label: `${adct ? "ADCT " : ""}${a[1]}${suf ? "-" + suf : ""}`, id: `${adct ? "A" : "C"}${a[1]}${suf}` }); }
    });
    return m;
  }, [lines]);
  const selected = useMemo(() => new Set(parseSelection(arts).keys.map(k => `${k.adct ? "A" : "C"}${k.num}${k.suffix}`)), [arts]);
  const toggleArt = (label: string, id: string) => {
    const parts = arts.split(/[,;]+/).map(x => x.trim()).filter(Boolean);
    if (selected.has(id)) {
      // remove só se foi digitado exatamente; intervalos continuam valendo
      const rest = parts.filter(x => x.replace(/\s+/g, " ").toLowerCase() !== label.toLowerCase());
      setArts(rest.join(", "));
    } else setArts([...parts, label].join(", "));
  };
  const goArt = () => {
    const alvo = articleLineIndexes(lines, busca.trim());
    const i = alvo.entries[0]?.index;
    if (i === undefined) { setDicaLei(`Não encontrei "${busca.trim()}" neste texto. Confira o número do artigo ou busque por uma palavra do trecho.`); return; }
    cancelouRetomadaRef.current = true;
    setFiltroAtivo(""); setBusca(""); setTimeout(() => document.getElementById(`ln-${i}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  };
  const coresLinha = usarCoresPorLinha(law ? `lei:${law.key}:` : "");
  const contagemLinhas = usarContagemLinhasAnotadas(law ? `lei:${law.key}:` : "");
  /* Ciclo 48 (referencia visual Jon): chips no topo so dos artigos
     COM anotacao, contagem real por artigo; sem anotacao, sem linha. */
  const chipsAnotados = useMemo(() => {
    const artsOrdenados = [...artLabel.entries()].sort((a, b) => a[0] - b[0]);
    const porArtigo = new Map<string, { label: string; linha: number; total: number }>();
    for (const [linha, total] of contagemLinhas.entries()) {
      let atual: [number, { label: string; id: string }] | undefined;
      for (const entrada of artsOrdenados) { if (entrada[0] <= linha) atual = entrada; else break; }
      if (!atual) continue;
      const chip = porArtigo.get(atual[1].id) || { label: atual[1].label, linha: atual[0], total: 0 };
      chip.total += total; porArtigo.set(atual[1].id, chip);
    }
    return [...porArtigo.values()].sort((a, b) => a.linha - b.linha);
  }, [artLabel, contagemLinhas]);
  const current = (catalog ?? []).flatMap(g => g.topics).find(t => t.key === (law?.key || err?.key));
  const card = "acervo-lei-card min-w-0 max-w-full overflow-x-clip rounded-2xl border border-slate-200 bg-white p-3 shadow-sm sm:p-4";

  if (law || err) return <div className={card}>
    <div className="lei-topo-mobile relative flex flex-wrap items-center gap-1.5 sm:gap-1">
    <button onClick={() => { if (law) { const caixa = textRef.current;
        const topo = caixa?.isConnected ? caixa.scrollTop : ultimoScrollRef.current;
        let linha = linhaSalvaRef.current;
        if (caixa?.isConnected && topo > 20) {
          const els = caixa.querySelectorAll<HTMLElement>('[id^="ln-"]');
          for (const el of els) { if (el.offsetTop >= topo - 4) {
            linha = Number(el.id.slice(3)) || linha; break; } } }
        gravarEstadoLei({ key: law.key, scroll: topo, linha,
          busca, filtroAtivo, arts, ocorrencia }); }
      invalidarOperacaoLei(); setLaw(null); setErr(null); setSessao(null); }}
      className="lei-voltar-linha order-2 flex h-11 shrink-0 items-center justify-center gap-0.5 rounded-xl bg-violet-50 px-3 text-[13px] font-bold text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-100 sm:order-1 sm:h-8 sm:rounded-lg sm:px-3 sm:text-xs"><ChevronLeft size={14} strokeWidth={1.75} /> Voltar<span className="hidden sm:inline">&nbsp;à lista</span></button>
    {law && <div className="lei-acoes-mobile order-1 flex w-full min-w-0 items-center gap-1.5 text-xs sm:order-2 sm:w-auto sm:flex-1 sm:flex-wrap sm:justify-end sm:gap-1">
        <button type="button" disabled={pdfBuscaVazia} onClick={() => { if (pdfBusy) { setDicaLei("Gerando o PDF… aguarde um instante."); return; } setDicaLei(""); arts.trim() && !buscaArtigos && !term ? gerarPdf({ articles: arts }) : buscaArtigos ? gerarPdf({ articles: busca.trim() }) : term ? gerarPdf({ term }) : gerarPdf({}); }}
          title={pdfBuscaVazia ? "Nenhum trecho encontrado nesta busca: PDF indisponível" : buscaArtigos ? (temPartes ? `PDF dos trechos ${busca.trim()}` : `PDF dos artigos ${busca.trim()}`) : term ? `PDF dos artigos com “${term}”` : arts.trim() ? `PDF dos artigos marcados (${fmtMilhar(selected.size)})` : "Sem artigo selecionado: gera o PDF da lei toda"}
          aria-label="PDF dos artigos selecionados ou da lei toda"
          className="lei-acao-44 flex h-11 min-w-0 flex-[0.7] items-center justify-center gap-1 whitespace-nowrap rounded-xl bg-violet-50 px-1 font-semibold text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-100 disabled:cursor-not-allowed disabled:opacity-40 sm:h-8 sm:flex-none sm:rounded-lg sm:px-3"><FileDown size={14} strokeWidth={1.75} className="shrink-0" /> PDF</button>
        {!buscaArtigos && term && <>
          <span className="order-first min-w-0 font-semibold text-violet-700 sm:order-none sm:w-auto">{shown.length >= 400 ? "400+ trechos" : `${fmtMilhar(shown.length)} ${shown.length===1?'trecho':'trechos'}`}{shown.length > 0 && ` · ${fmtMilhar(ocorrenciaOk + 1)} de ${fmtMilhar(shown.length)}`}</span>
          <button type="button" disabled={!shown.length} onClick={() => irOcorrencia(-1)} aria-label="Trecho anterior"
            className="grid h-8 w-9 shrink-0 place-items-center rounded-lg bg-violet-50 font-bold text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-100 disabled:cursor-not-allowed disabled:opacity-40">↑</button>
          <button type="button" disabled={!shown.length} onClick={() => irOcorrencia(1)} aria-label="Próximo trecho"
            className="grid h-8 w-9 shrink-0 place-items-center rounded-lg bg-violet-50 font-bold text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-100 disabled:cursor-not-allowed disabled:opacity-40">↓</button>
        </>}
        {arts.trim() && <button type="button" onClick={() => setArts("")}
          className="flex min-h-8 min-w-0 items-center justify-center rounded-lg px-1.5 text-[11px] sm:text-xs font-semibold text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-50">desmarcar</button>}
        {([["banco","Inéditas","Questões do banco de inéditas: clique e escolha a quantidade (5, 10 ou 20)","bg-violet-50 ring-1 ring-violet-200 text-violet-900"], ["ia","Gerar IA","Gerar por IA: clique e escolha a quantidade (5, 10 ou 20)","bg-violet-600 text-white"], ["spider","Gerar Spider","Spider gera dos artigos selecionados: clique e escolha a quantidade (5, 10 ou 20). Entra em fila e ele acorda de 5 em 5 minutos.","bg-violet-800 ring-1 ring-violet-300/40 text-white"]] as const).map(([tipo,rotulo,titulo,cor]) => (
          <span key={tipo} className={`relative min-w-0 sm:flex-none ${tipo === "spider" ? "flex-[1.28]" : tipo === "ia" ? "flex-[1.08]" : "flex-[0.95]"}`} onBlur={e => { if (menuQtd === tipo && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node | null)) setMenuQtd(""); }}>
            <button type="button" ref={el => { menuQtdBtnRefs.current[tipo] = el; }} aria-haspopup="menu" aria-expanded={menuQtd === tipo}
              onClick={() => { if (gerando) { setDicaLei("Já estou criando as questões… aguarde terminar."); return; } setMenuLei(false); setMenuQtd(menuQtd === tipo ? "" : tipo); }}
              title={selecaoGeracao ? titulo : `${rotulo}: clique, escolha a quantidade e depois o artigo/trecho`}
              aria-label={titulo}
              className={`lei-acao-44 relative flex h-11 w-full min-w-0 items-center justify-center gap-0.5 whitespace-nowrap rounded-xl ${cor} px-1 text-[11px] font-bold shadow-sm transition hover:brightness-125 sm:h-8 sm:w-auto sm:gap-1 sm:rounded-lg sm:px-3 sm:text-xs`}>{!selecaoGeracao && <span aria-hidden title="Selecione um artigo" className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-amber-300" />}
              <span className="hidden shrink-0 sm:inline-flex">{tipo === "banco" ? <Library size={14} strokeWidth={1.75} /> : <Sparkles size={14} strokeWidth={1.75} />}</span> {tipo === "ia" && gerando ? `Gerando… ${geradasChegaram}/${qtdGeradas} · ${gerandoSeg}s` : rotulo} <ChevronDown size={14} strokeWidth={1.75} /></button>
            {menuQtd === tipo && <><div aria-hidden onClick={() => setMenuQtd("")} className="fixed inset-0 z-30 cursor-default" /><span role="menu" aria-label="Quantidade de questões" className="absolute right-0 top-full z-40 mt-2 flex max-w-[calc(100vw-24px)] items-center gap-1 rounded-2xl bg-white p-1 shadow-lg ring-1 ring-violet-200 sm:left-0 sm:right-auto">
              {[5, 10, 20].map(n => <button key={n} type="button" role="menuitemradio" aria-checked={qtdGeradas === n} aria-label={`${n} questões`} title={`${n} questões`}
                onClick={() => { setQtdGeradas(n); setMenuQtd(""); menuQtdBtnRefs.current[tipo]?.focus(); if (!selecaoGeracao) { pedirArtigo(tipo === "banco" ? `Inéditas (${n} questões)` : tipo === "spider" ? `Gerar Spider (${n} questões)` : `Gerar IA (${n} questões)`); return; } setDicaLei(""); if (tipo === "banco") buscarBanco(false, n); else if (tipo === "spider") gerarSpider(n); else gerarQuestoes(false, false, n); }}
                className={`h-8 min-w-[36px] rounded-lg px-2 text-sm font-bold ${qtdGeradas === n ? "bg-violet-600 text-white" : "text-violet-900 hover:bg-violet-50"}`}>{n}</button>)}
            </span></>}
          </span>))}
      </div>}
    {law && <div className="order-3 ml-auto flex shrink-0 items-center gap-1 sm:ml-0">
      <button type="button" onClick={() => { cancelouRetomadaRef.current = true; setFiltroAtivo(""); setBusca(""); setDicaLei(""); textRef.current?.scrollTo({ top: 0, behavior: "smooth" }); }}
        className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-50 text-violet-900 ring-1 ring-violet-200 transition hover:bg-violet-100 sm:h-8 sm:w-9 sm:rounded-lg" title="Ver lei toda (limpa o filtro e volta ao início)" aria-label="Ver lei toda"><BookOpen size={14} strokeWidth={1.75} /></button>
    </div>}
    </div>
    {dicaLei && <p role="status" className="mt-3 flex items-center gap-2 rounded-2xl border border-violet-200 bg-violet-50 py-2 pl-4 pr-2 text-[15px] font-semibold leading-[1.65] text-violet-900"><span className="min-w-0 flex-1 text-justify">{dicaLei}</span><button type="button" aria-label="Fechar dica" onClick={() => setDicaLei("")} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl transition hover:bg-violet-100"><X size={16} strokeWidth={1.75} /></button></p>}
    <div className="mt-1.5 flex min-w-0 items-center gap-2 text-[16px] font-bold leading-snug tracking-tight text-slate-900 sm:mt-4 sm:text-[19px]"><Scale size={16} strokeWidth={1.75} className="shrink-0 text-violet-600" /> <span className="min-w-0 flex-1 break-words">{nomeExibicao(law?.title || current?.title || "")}</span></div>
    {loading && <div role="status" className="mt-4 rounded-2xl border border-violet-100 bg-violet-50 p-4 text-[15px] leading-[1.65] text-violet-900">
      <p className="flex items-center gap-2 font-semibold"><span className="h-2 w-2 shrink-0 animate-ping rounded-full bg-violet-600"/>
      {law ? "Atualizando o texto na fonte oficial…" : "Abrindo a lei…"} {carregandoSeg}s</p>
      <p className="mt-1 text-justify text-[13px] leading-5 text-violet-800">Na primeira vez (ou se o servidor estava dormindo) pode levar cerca de 1 minuto. Depois fica guardada neste aparelho e abre na hora.</p>
      {!law && <div className="mt-3 space-y-2" aria-hidden>{[0,1,2,3].map(i => <div key={i} className="h-4 animate-pulse rounded-lg bg-violet-100" style={{ width: `${92 - i * 9}%` }}/>)}</div>}
    </div>}
    {err && !loading && err.msg && <div role="alert" className="mt-4 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-justify text-[15px] leading-[1.65] text-amber-900">{err.msg}</div>}
    {law?.warning && <div role="status" className="mt-4 break-words rounded-2xl border border-amber-200 bg-amber-50 p-4 text-justify text-[13px] leading-5 text-amber-900">{limpaCopy(law.warning)}</div>}
    {law?.key === "eca" && !/Art\. 267\s*\.\s*Revogam-se/.test(law.text) && <div role="alert" className="mt-4 rounded-2xl border border-red-200 bg-red-50 p-4 text-justify text-[15px] font-semibold leading-[1.65] text-red-900">Esta cópia do ECA está incompleta: não chegou ao art. 267. Feche e abra de novo para conferir na fonte oficial; não estude por esta cópia cortada.</div>}
    {law && <>
      <div className="lei-meta-linha mt-0.5 flex min-h-11 flex-nowrap items-center gap-x-2 text-[11px] leading-4 text-slate-500 sm:mt-2 sm:min-h-0 sm:flex-wrap sm:gap-x-3 sm:text-xs sm:leading-5">
        <span className="min-w-0 truncate">{fmt(law.fetched_at) ? `Baixado em ${fmt(law.fetched_at)}` : "Cópia guardada neste aparelho"}</span>
        {law.url && <a href={law.url} target="_blank" rel="noreferrer" aria-label="Abrir o texto no site oficial" className="flex min-h-11 shrink-0 items-center gap-1 font-semibold text-violet-700 hover:underline"><ExternalLink size={13} strokeWidth={1.75} /> Site oficial</a>}
        <button type="button" onClick={atualizarLeiOficial} disabled={atualizandoLei} className="flex min-h-11 shrink-0 items-center gap-1 rounded-lg px-1 font-bold text-violet-700 transition hover:bg-violet-50 disabled:cursor-wait disabled:opacity-60 sm:gap-1.5 sm:rounded-xl sm:px-2" title="Baixar de novo o texto completo do site oficial, sem apagar grifos. Conferência automática a cada 7 dias." aria-label="Atualizar lei da fonte oficial"><RefreshCw size={13} strokeWidth={1.75} className={atualizandoLei ? "animate-spin" : ""} /> {atualizandoLei ? "Atualizando…" : "Atualizar lei"}</button><span className="hidden min-h-[44px] items-center text-slate-500 sm:flex">Conferência automática a cada 7 dias</span>
      </div>
      {atualizacaoLeiMsg && <p role="status" className="mt-1 break-words text-[13px] font-semibold leading-5 text-emerald-700">{atualizacaoLeiMsg}</p>}
      <form onSubmit={e => { e.preventDefault(); cancelouRetomadaRef.current = true; if (buscaArtigos) setFiltroAtivo(busca.trim()); else irOcorrencia(1); }}
        className="mt-1.5 flex flex-nowrap items-center gap-2 sm:mt-2">
        <label className="acervo-controle flex h-11 min-w-0 flex-1 items-center gap-2 rounded-xl border border-slate-200 bg-white pl-3 pr-1 transition focus-within:border-violet-400 focus-within:ring-2 focus-within:ring-violet-500/40">
          <Search size={18} strokeWidth={1.75} className="shrink-0 text-slate-400" />
          <input ref={buscaLeiRef} type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={e => { cancelouRetomadaRef.current = true; setBusca(e.target.value); if (e.target.value.trim()) setDicaLei(""); else setFiltroAtivo(""); textRef.current?.scrollTo({ top: 0 }); }}
            placeholder="Buscar artigo ou trecho…"
            aria-label="Buscar na lei: texto, artigos ou trechos (caput, inciso, parágrafo)"
            className="w-full bg-transparent text-base text-slate-800 outline-none placeholder:text-slate-500" />
          {busca && <button type="button" aria-label="Limpar busca" onClick={() => { cancelouRetomadaRef.current = true; setBusca(""); setFiltroAtivo(""); }}
            className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-600 transition hover:bg-slate-100"><X size={16} strokeWidth={1.75} /></button>}
        </label>
        <div className="relative shrink-0" onBlur={e => { if (menuLei && e.relatedTarget && !e.currentTarget.contains(e.relatedTarget as Node | null)) setMenuLei(false); }}>
          <button type="button" ref={menuLeiBtnRef} aria-haspopup="menu" aria-expanded={menuLei} aria-label="Opções da lei: fonte e PDF"
            title="Opções: tamanho da fonte e PDF" onClick={() => { setMenuQtd(""); setMenuLei(v => !v); }}
            className="acervo-controle grid h-11 w-11 place-items-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-100">
            <Menu size={18} strokeWidth={1.75} />
          </button>
          {menuLei && <>
            <div aria-hidden onClick={() => setMenuLei(false)} className="fixed inset-0 z-30 cursor-default" />
            <div role="menu" aria-label="Opções da lei" className="absolute right-0 top-full z-40 mt-2 w-64 max-w-[calc(100vw-24px)] rounded-2xl border border-slate-200 bg-white p-2 shadow-lg">
              <div role="group" className="flex items-center gap-1 px-2" aria-label="Tamanho da letra">
                <span className="min-w-0 flex-1 text-sm font-semibold text-slate-600">Fonte</span>
                <button type="button" role="menuitem" aria-label="Diminuir a letra" disabled={zoom <= 100} onClick={() => mudarZoom(zoom - 10)}
                  className="grid h-11 w-11 place-items-center rounded-xl text-sm font-bold text-slate-600 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-30">A−</button>
                <span aria-live="polite" className="w-10 text-center text-xs font-bold text-slate-500"><span className="sr-only">Fonte em </span>{zoom}%</span>
                <button type="button" role="menuitem" aria-label="Aumentar a letra" disabled={zoom >= 220} onClick={() => mudarZoom(zoom + 10)}
                  className="grid h-11 w-11 place-items-center rounded-xl text-base font-bold text-slate-700 hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-30">A+</button>
              </div>
              <div aria-hidden className="my-1.5 h-px bg-slate-100" />
              {(buscaArtigos || term || arts.trim()) && <button type="button" role="menuitem" disabled={pdfBusy || pdfBuscaVazia}
                onClick={() => { setMenuLei(false); menuLeiBtnRef.current?.focus(); setDicaLei(""); buscaArtigos ? gerarPdf({ articles: busca.trim() }) : term ? gerarPdf({ term }) : gerarPdf({ articles: arts }); }}
                className="flex min-h-[44px] w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40">
                <FileDown size={16} strokeWidth={1.75} className="shrink-0" /> PDF da seleção{buscaArtigos ? ` (${busca.trim()})` : term ? ` (trechos com “${term}”)` : ` (${fmtMilhar(selected.size)} marcados)`}
              </button>}
              <button type="button" role="menuitem" disabled={pdfBusy}
                onClick={() => { setMenuLei(false); menuLeiBtnRef.current?.focus(); gerarPdf({}); }}
                className="flex min-h-[44px] w-full items-center gap-2 rounded-xl px-3 text-left text-sm font-semibold text-slate-700 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-40">
                <FileDown size={16} strokeWidth={1.75} className="shrink-0" /> PDF da lei toda
              </button>
            </div>
          </>}
        </div>
      </form>
      {chipsAnotados.length > 0 && <div data-chips-artigos-anotados className="chips-artigos-anotados mt-2 hidden max-w-full items-center gap-1.5 overflow-x-auto pb-0.5 sm:flex" role="group" aria-label="Artigos com anotações">
        {chipsAnotados.map(chip => <button key={chip.linha} type="button"
          title={`Ir ao ${chip.label.startsWith("ADCT") ? chip.label : `Art. ${chip.label}`} (${chip.total} ${chip.total === 1 ? "anotação" : "anotações"})`}
          aria-label={`Ir ao ${chip.label.startsWith("ADCT") ? chip.label : `Art. ${chip.label}`}, ${chip.total} ${chip.total === 1 ? "anotação" : "anotações"}`}
          onClick={() => { cancelouRetomadaRef.current = true; setFiltroAtivo(""); setBusca("");
            setTimeout(() => { const el = document.getElementById(`ln-${chip.linha}`); const caixa = textRef.current;
              if (el && caixa) caixa.scrollTo({ top: (el as HTMLElement).offsetTop - 12, behavior: "smooth" });
              else el?.scrollIntoView({ behavior: "smooth", block: "start" }); }, 50); }}
          className="flex h-9 shrink-0 items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 text-[12px] font-bold text-slate-700 shadow-sm transition hover:border-violet-300 hover:text-violet-700">
          {chip.label.startsWith("ADCT") ? chip.label : `Art. ${chip.label}`}
          <span aria-hidden className="grid h-4 min-w-4 place-items-center rounded-full bg-violet-600 px-1 text-[10px] font-extrabold leading-none text-white">{chip.total}</span>
        </button>)}
      </div>}

      {/* S-734 (John 30/12 spec 6-7): linha unica mobile Art./lista/
          marcacoes/anotar sem flutuar; painel suspenso 3 colunas com
          artigos da busca atual (contador dinamico, sem valor fixo).
          Desktop intocado: chips e lista antiga seguem em sm+. */}
      <div className="lei-linha-artigos relative mt-1.5 flex items-center gap-1.5 sm:hidden">
        {chipsAnotados[0] ? <button type="button"
          title={`Ir ao ${chipsAnotados[0].label.startsWith("ADCT") ? chipsAnotados[0].label : `Art. ${chipsAnotados[0].label}`} (${chipsAnotados[0].total} ${chipsAnotados[0].total === 1 ? "anotação" : "anotações"})`}
          aria-label={`Ir ao ${chipsAnotados[0].label.startsWith("ADCT") ? chipsAnotados[0].label : `Art. ${chipsAnotados[0].label}`}, ${chipsAnotados[0].total} ${chipsAnotados[0].total === 1 ? "anotação" : "anotações"}`}
          onClick={() => { cancelouRetomadaRef.current = true; setFiltroAtivo(""); setBusca("");
            setTimeout(() => { const el = document.getElementById(`ln-${chipsAnotados[0].linha}`); const caixa = textRef.current;
              if (el && caixa) caixa.scrollTo({ top: (el as HTMLElement).offsetTop - 12, behavior: "smooth" });
              else el?.scrollIntoView({ behavior: "smooth", block: "start" }); }, 50); }}
          className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-[13px] font-bold text-slate-700 shadow-sm">
          {chipsAnotados[0].label.startsWith("ADCT") ? chipsAnotados[0].label : `Art. ${chipsAnotados[0].label}`}
          <span aria-hidden className="grid h-5 min-w-5 place-items-center rounded-full bg-violet-600 px-1 text-[11px] font-extrabold leading-none text-white">{chipsAnotados[0].total}</span>
        </button> : filtro && filtro.found[0] ? <button type="button" aria-expanded={painelArtigosAberto}
          aria-label={`${filtro.found[0]}: ver artigos selecionados`}
          onClick={() => setPainelArtigosAberto(v => !v)}
          className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-[13px] font-bold text-slate-700 shadow-sm">
          {filtro.found[0]}
          <span aria-hidden className="grid h-5 min-w-5 place-items-center rounded-full bg-violet-600 px-1 text-[11px] font-extrabold leading-none text-white">{filtro.found.length}</span>
        </button> : null}
        <button type="button" aria-expanded={painelArtigosAberto} aria-haspopup="dialog"
          aria-label={`Artigos selecionados: ${filtro ? filtro.found.length : selected.size}`}
          title="Artigos selecionados"
          onClick={() => setPainelArtigosAberto(v => !v)}
          className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-[13px] font-bold text-slate-700 shadow-sm">
          <List size={17} strokeWidth={1.75} aria-hidden />
          <span aria-hidden>{filtro ? filtro.found.length : selected.size}</span>
        </button>
        <span className="min-w-0 flex-1" />
        <PainelDestaques modoIcone linhaMobile prefixo={`lei:${law.key}:`} titulo="Anotações da Lei" onIr={irAoDestaque}/>
        {painelArtigosAberto && <div role="dialog" aria-label="Artigos selecionados"
          className="lei-painel-artigos absolute inset-x-0 top-full z-40 mt-1.5 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl">
          {filtro && filtro.found.length > 0 ? <div className="grid grid-cols-3 gap-1.5">
            {filtro.found.map((rotulo) => {
              const num = (rotulo.match(/\d+/) || [""])[0];
              const alvo = shown.find(([i]) => { const a = artLabel.get(i); return a && a.label.replace(/\D/g, "") === num; });
              return <button key={rotulo} type="button" disabled={!alvo}
                title={alvo ? `Ir para ${rotulo}` : rotulo}
                onClick={() => { if (!alvo) return; cancelouRetomadaRef.current = true; setPainelArtigosAberto(false);
                  const el = document.getElementById(`ln-${alvo[0]}`); const caixa = textRef.current;
                  if (el && caixa) caixa.scrollTo({ top: (el as HTMLElement).offsetTop - 12, behavior: "smooth" }); }}
                className="lei-chip min-h-[44px] rounded-xl px-2 text-[13px] font-semibold transition disabled:cursor-default">{rotulo}</button>;
            })}
          </div> : <p className="px-2 py-1 text-[13px] font-semibold text-slate-500">{filtro ? "Nenhum trecho encontrado nesta busca." : "Busque um artigo ou marque as caixinhas para selecionar."}</p>}
          {filtro && filtro.missing.length > 0 && <p className="px-2 pt-1.5 text-[13px] font-semibold text-amber-700">não encontrei: {filtro.missing.join(", ")}</p>}
          {chipsAnotados.length > 0 && <div className="mt-2 grid grid-cols-3 gap-1.5 border-t border-slate-100 pt-2" role="group" aria-label="Artigos com anotações">
            {chipsAnotados.map(chip => <button key={chip.linha} type="button"
              aria-label={`Ir ao ${chip.label.startsWith("ADCT") ? chip.label : `Art. ${chip.label}`}, ${chip.total} ${chip.total === 1 ? "anotação" : "anotações"}`}
              onClick={() => { cancelouRetomadaRef.current = true; setPainelArtigosAberto(false); setFiltroAtivo(""); setBusca("");
                setTimeout(() => { const el = document.getElementById(`ln-${chip.linha}`); const caixa = textRef.current;
                  if (el && caixa) caixa.scrollTo({ top: (el as HTMLElement).offsetTop - 12, behavior: "smooth" });
                  else el?.scrollIntoView({ behavior: "smooth", block: "start" }); }, 50); }}
              className="flex min-h-[44px] items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2 text-[12px] font-bold text-slate-700">
              {chip.label.startsWith("ADCT") ? chip.label : `Art. ${chip.label}`}
              <span aria-hidden className="grid h-4 min-w-4 place-items-center rounded-full bg-violet-600 px-1 text-[10px] font-extrabold leading-none text-white">{chip.total}</span>
            </button>)}
          </div>}
        </div>}
      </div>
      {gerando && <p className="mt-3 text-[13px] font-semibold leading-5 text-violet-700" role="status">Criando questões no padrão da banca só dos artigos selecionados, em paralelo — cada uma aparece assim que fica pronta: {geradasChegaram} de {qtdGeradas} · {gerandoSeg}s</p>}
      {gerarMsg && !sessao && <p role="status" className="mt-3 flex flex-wrap items-center gap-2 text-[13px] font-semibold leading-5 text-amber-700">
        <span className="min-w-0 break-words">{limpaCopy(gerarMsg)}</span>
        {bancoSemQuestao && <button type="button" disabled={gerando} onClick={() => gerarQuestoes(false)}
          className="flex min-h-[44px] items-center gap-1.5 rounded-xl bg-violet-600 px-4 font-bold text-white transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50">
          <Sparkles size={16} strokeWidth={1.75} /> Gerar por IA</button>}
      </p>}
      {filtro && <div className="mt-3 hidden flex-wrap items-center gap-2 text-sm font-semibold text-slate-500 sm:flex">
        <span className="mr-0.5">Mostrando só:</span>
        {filtro.found.length === 0 && <span>nenhum trecho</span>}
        {filtro.found.map((rotulo) => {
          const num = (rotulo.match(/\d+/) || [""])[0];
          const alvo = shown.find(([i]) => { const a = artLabel.get(i); return a && a.label.replace(/\D/g, "") === num; });
          return <button key={rotulo} type="button" disabled={!alvo}
            title={alvo ? `Ir para ${rotulo}` : rotulo}
            onClick={() => { if (!alvo) return; cancelouRetomadaRef.current = true; const el = document.getElementById(`ln-${alvo[0]}`); const caixa = textRef.current;
              if (el && caixa) caixa.scrollTo({ top: (el as HTMLElement).offsetTop - 12, behavior: "smooth" }); }}
            className="lei-chip min-h-[44px] rounded-xl px-3 text-[13px] font-semibold transition disabled:cursor-default">{rotulo}</button>;
        })}
        {filtro.missing.length > 0 && <span className="text-amber-700">não encontrei: {filtro.missing.join(", ")}</span>}
      </div>}
      {pdfMsg && <p role="status" className="mt-3 break-words text-[13px] font-semibold leading-5 text-amber-700">{limpaCopy(pdfMsg)}</p>}
      {sessao ? (() => {
        const total = sessao.questions.length;
        const respondidas = Object.keys(respostasGeradas).length;
        const acertos = sessao.questions.filter((q, i) => respostasGeradas[i] === q.answer).length;
        const q = sessao.questions[qAtual];
        const resp = respostasGeradas[qAtual];
        const fim = qAtual >= total;
        return <div className="mt-4">
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={() => setSessao(null)}
              className="flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 text-sm font-bold text-slate-700 transition hover:bg-slate-50">
              <ArrowLeft size={16} strokeWidth={1.75} /> Voltar à lei</button>
            <span className={`rounded-full px-3 py-1 text-xs font-bold ${sessao.fonte === "banco" ? "bg-emerald-100 text-emerald-800" : "bg-violet-100 text-violet-800"}`}>
              {sessao.fonte === "banco" ? "BANCO DE INÉDITAS · INÉDITAS — não são oficiais da banca"
                : sessao.fonte === "mista" ? "BANCO DE INÉDITAS + IA · INÉDITAS — não são oficiais da banca"
                : "GERADAS POR IA · INÉDITAS — não são oficiais da banca"}</span>
            <span className="min-w-0 break-words text-xs font-semibold text-slate-500">{sessao.labels.map(nomeExibicao).join(" · ")}</span>
          </div>
          <p className="mt-3 text-justify text-[13px] leading-5 text-slate-500">Questão gerada salva no seu banco marcada como gerada (selo próprio, nunca oficial) e fora da estatística de oficiais.{cardsIa > 0 && <> <b className="text-violet-700">{fmtMilhar(cardsIa)} {cardsIa === 1 ? "flashcard criado" : "flashcards criados"} automaticamente</b> desta geração — frente pergunta, verso gabarito comentado, em Flashcards na revisão espaçada.</>}</p>
          {gerarMsg && <p role="status" className="mt-2 flex flex-wrap items-center gap-2 text-[13px] font-semibold leading-5 text-amber-700">
            <span className="min-w-0 break-words">{limpaCopy(gerarMsg)}</span>
            {faltamGeradas > 0 && <button type="button" disabled={gerando}
              onClick={() => gerarQuestoes(true)}
              className="min-h-[44px] rounded-xl bg-amber-600 px-4 font-bold text-white transition hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-50">
              {gerando ? `Completando… ${gerandoSeg}s` : sessao.fonte === "banco" ? `Completar por IA (${fmtMilhar(faltamGeradas)})` : `Completar (${fmtMilhar(faltamGeradas)})`}</button>}
          </p>}
          {!fim && q && <>
            <div className="mt-4 flex items-center gap-3 text-sm font-bold text-slate-700">
              <span>Questão {fmtMilhar(qAtual + 1)} de {fmtMilhar(total)}</span>
              <span className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200">
                <span className="block h-full rounded-full bg-violet-600 transition-all" style={{ width: `${(respondidas / total) * 100}%` }} /></span>
              <span>{fmtMilhar(acertos)} {acertos===1?'acerto':'acertos'}</span>
            </div>
            <div className="relative z-30"><BarraComentarios superficie={`gerada:${sessao.id}:${qAtual}:superficie`} rotulo={law.title} prefixoBusca={`gerada:${sessao.id}:${qAtual}:`}/></div>
            <div className="relative mt-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:p-5">
              <p data-anotacao-ancora={`gerada:${sessao.id}:${qAtual}:enunciado`} className="text-justify text-[16px] font-medium leading-[1.65] text-slate-900">
                <TextoDestaque scope={`gerada:${sessao.id}:${qAtual}:enunciado`} text={q.statement} rotulo={law.title} /></p>
              <AlternativasQuestao
                letras={"ABCDE".split("").filter(L=>q.options[L])}
                ancora={(L)=>`gerada:${sessao.id}:${qAtual}:alt:${L}`}
                renderTexto={(L)=><span data-anotacao-ancora={`gerada:${sessao.id}:${qAtual}:alt:${L}`}><TextoDestaque scope={`gerada:${sessao.id}:${qAtual}:alt:${L}`} text={q.options[L]} rotulo={law.title} /></span>}
                marcada={resp || marcadasGeradas[qAtual] || null}
                onMarcar={(L)=>setMarcadasGeradas(prev=>({...prev,[qAtual]:prev[qAtual]===L?"":L}))}
                cortadas={cortadasGeradas[qAtual]||[]}
                onCortar={(L)=>{ setCortadasGeradas(prev=>{ const at=prev[qAtual]||[];
                    return {...prev,[qAtual]:at.includes(L)?at.filter(x=>x!==L):[...at,L]}; });
                  setMarcadasGeradas(prev=>prev[qAtual]===L?{...prev,[qAtual]:""}:prev); }}
                bloqueado={!!resp}
                resultado={resp?{gabarito:q.answer,resposta:resp}:null} />
              {!resp && <BotaoConfirmar marcada={marcadasGeradas[qAtual]||null} onConfirmar={()=>{
                const L=marcadasGeradas[qAtual]; if(!L) return;
                setRespostasGeradas(prev=>({...prev,[qAtual]:L}));
                registrarRespostaIa(sessao.id,qAtual,q,
                  { lei: nomeExibicao(law.title), labels: sessao.labels, fonte: sessao.fonte || "ia" }, L);
                const idx=qAtual;
                window.setTimeout(()=>setComentarioLiberado(prev=>({...prev,[idx]:true})),2000);
              }} />}
              {resp && !comentarioLiberado[qAtual] && <div role="status" aria-live="polite" className={`mt-4 rounded-2xl border p-4 text-justify text-[15px] font-semibold leading-[1.65] ${resp === q.answer ? "border-green-200 bg-green-50 text-green-950" : "border-red-200 bg-red-50 text-red-950"}`}>{resp === q.answer ? "Resposta correta!" : "Resposta incorreta."} Exibindo o gabarito comentado em 2 segundos…</div>}
              {resp && comentarioLiberado[qAtual] && <div className={`mt-4 rounded-2xl border p-4 text-justify text-[15px] leading-[1.65] ${resp === q.answer ? "border-green-200 bg-green-50 text-green-950" : "border-red-200 bg-red-50 text-red-950"}`}>
                <p className="font-bold">{resp === q.answer ? "Correto." : `Errado. Gabarito: ${q.answer}.`}{q.artigo ? ` (${q.artigo})` : ""}</p>
                <p className="mt-1"><TextoDestaque scope={`gerada:${sessao.id}:${qAtual}:comentario`} text={q.explanation} rotulo={law.title} /></p>
              </div>}
              <CamadaAnotacoes superficie={`gerada:${sessao.id}:${qAtual}:superficie`} rotulo={law.title}/>
              <AtalhosQuestao ativo letras={"ABCDE".split("").filter(L=>q.options[L])} textos={q.options}
                onMarcar={(L)=>setMarcadasGeradas(prev=>({...prev,[qAtual]:prev[qAtual]===L?"":L}))}
                podeMarcar={!resp} podeConfirmar={!resp && !!marcadasGeradas[qAtual]}
                onConfirmar={()=>{ const L=marcadasGeradas[qAtual]; if(!L||resp) return;
                  setRespostasGeradas(prev=>({...prev,[qAtual]:L}));
                  registrarRespostaIa(sessao.id,qAtual,q,
                    { lei: nomeExibicao(law.title), labels: sessao.labels, fonte: sessao.fonte || "ia" }, L);
                  const idx=qAtual;
                  window.setTimeout(()=>setComentarioLiberado(prev=>({...prev,[idx]:true})),2000); }}
                podeProxima={!!resp} onProxima={()=>setQAtual(qAtual+1)}
                onAnterior={()=>setQAtual(Math.max(0,qAtual-1))} />
              <DicaAtalhos/>
            </div>
            <div className="mt-4 flex flex-wrap gap-2">
              {qAtual > 0 && <button type="button" onClick={() => setQAtual(qAtual - 1)}
                className="min-h-[44px] rounded-xl border border-slate-200 bg-white px-4 text-sm font-bold text-slate-700 transition hover:bg-slate-50">Anterior</button>}
              <button type="button" disabled={!resp} onClick={() => setQAtual(qAtual + 1)}
                className="min-h-[44px] rounded-xl bg-violet-600 px-5 text-sm font-bold text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-40">
                {qAtual + 1 >= total ? "Ver resultado" : "Próxima"}</button>
            </div>
          </>}
          {fim && <div className="mt-4 rounded-2xl border border-violet-200 bg-violet-50 p-5 text-center sm:p-6">
            <p className="text-[17px] font-bold text-violet-950">Você acertou {fmtMilhar(acertos)} de {fmtMilhar(total)}</p>
            <p className="mt-2 text-justify text-[15px] leading-[1.65] text-violet-800">Questões inéditas geradas de {sessao.labels.map(nomeExibicao).join(", ")}. Revise os erros no texto da lei e gere outra rodada para reforçar o conteúdo.</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              <button type="button" onClick={() => { setQAtual(0); setRespostasGeradas({}); setMarcadasGeradas({}); setCortadasGeradas({}); setComentarioLiberado({}); }}
                className="min-h-[44px] rounded-xl border border-violet-300 bg-white px-4 text-sm font-bold text-violet-800 transition hover:bg-violet-100">Refazer estas</button>
              <button type="button" disabled={gerando}
                onClick={() => sessao.fonte === "banco" ? buscarBanco(true) : gerarQuestoes(false, true)}
                className="flex min-h-[44px] items-center gap-1.5 rounded-xl bg-violet-600 px-4 text-sm font-bold text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-not-allowed disabled:opacity-50">
                <Sparkles size={16} strokeWidth={1.75} /> {gerando ? `Gerando… ${geradasChegaram}/${qtdGeradas}` : sessao.fonte === "banco" ? "Outras do banco" : "Gerar novas"}</button>
              <button type="button" onClick={() => setSessao(null)}
                className="flex min-h-[44px] items-center gap-1.5 rounded-xl bg-slate-900 px-4 text-sm font-bold text-white transition hover:bg-slate-800">
                <ArrowLeft size={16} strokeWidth={1.75} /> Voltar à lei</button>
            </div>
          </div>}
        </div>;
      })() : <>
      <div ref={leituraRef} className={`lei-leitura relative z-0 mt-2 sm:mt-3 overflow-hidden rounded-2xl border border-slate-200 text-slate-800 ${telaInteira && typeof document !== "undefined" && !document.fullscreenElement ? "lei-leitura-tela-inteira" : ""}`}>
<button type="button" onClick={alternarTelaInteira}
          title={telaInteira ? "Sair da tela inteira (Esc)" : "Ver a lei em tela inteira"}
          aria-label={telaInteira ? "Sair da tela inteira" : "Ver a lei em tela inteira"}
          className="lei-expandir absolute right-3 top-3 z-20 grid h-11 w-11 place-items-center rounded-xl bg-white/90 text-slate-600 shadow-sm ring-1 ring-slate-200 backdrop-blur transition hover:bg-white">
          {telaInteira ? <Minimize2 size={17} strokeWidth={1.75} /> : <Maximize2 size={17} strokeWidth={1.75} />}
        </button>
      <div ref={textRef} style={{ fontSize: `calc(var(--lei-fonte, 15.5px) * ${zoom / 100})` }} className={`lei-texto-rolagem relative ${telaInteira ? "h-[100dvh]" : "max-h-[max(480px,calc(100dvh-215px))] sm:max-h-[max(460px,calc(100dvh-275px))]"} overflow-y-auto overflow-x-hidden break-words [scrollbar-gutter:stable]`}>
        <div className="lei-texto-interno relative min-h-full w-full px-3 py-3 sm:px-6 sm:py-4">
        {shown.length === 0 && <div role="status" className="py-8 text-center">
          <p className="text-[15px] font-semibold text-slate-700">Nenhum trecho encontrado{term ? <> para “{term}”</> : ""} nesta lei.</p>
          <p className="mt-1 text-[15px] leading-[1.65] text-slate-500">Confira a grafia ou limpe a busca para ver o texto todo.</p>
          <button type="button" onClick={() => { cancelouRetomadaRef.current = true; setBusca(""); setFiltroAtivo(""); }}
            className="mt-4 min-h-[44px] rounded-xl bg-violet-600 px-4 text-sm font-bold text-white transition hover:bg-violet-700">Limpar busca</button>
        </div>}
        {shown.map(([i, l, header]) => { const a = artLabel.get(i); return <div key={i}>
          {header && <div className="mb-2 mt-6 text-xs font-bold uppercase tracking-wider text-violet-600">{header}</div>}
          <p id={`ln-${i}`} style={{ marginBottom: 12, ...(coresLinha.has(i) ? { borderLeft: `3px solid ${coresLinha.get(i)}`, paddingLeft: 12, marginLeft: -15 } : {}) }} className={`text-justify [hyphens:manual] ${isHead(l) ? "mt-6 font-semibold text-slate-900" : "text-slate-700"} ${a && selected.has(a.id) ? "-mx-1 rounded-lg bg-violet-50 px-1" : ""} ${linhaDestacada === i ? "-mx-1 rounded-lg bg-amber-200 px-1 ring-2 ring-amber-400" : ""}`}>
          {a && <input type="checkbox" title={`Incluir no PDF — ${a.label.startsWith("ADCT") ? a.label : `Art. ${a.label}`}`} aria-label={`Incluir no PDF — ${a.label.startsWith("ADCT") ? a.label : `Art. ${a.label}`}`} checked={selected.has(a.id)} onChange={() => toggleArt(a.label, a.id)} className={`mr-2 h-5 w-5 cursor-pointer align-middle accent-violet-600 transition-opacity ${selected.has(a.id) ? "opacity-100" : "opacity-60 hover:opacity-100"}`} />}<TextoDestaque scope={`lei:${law.key}:${i}`} text={l} rotulo={law.title} /></p></div>; })}
        <CamadaAnotacoes superficie={`lei:${law.key}:superficie`} rotulo={law.title}/>
        </div>
      </div>
      </div>
      <RiscarPdf/>
      </>}
    </>}
    {err && !loading && !law && current && <div className="mt-4 rounded-2xl border border-slate-200 p-4">
      <div className="text-[15px] font-bold text-slate-800">Informar a fonte desta norma</div>
      {current.note && <p className="mt-1 text-justify text-[13px] leading-5 text-slate-500">{current.note}</p>}
      <input value={link} onChange={e => setLink(e.target.value)} type="url" inputMode="url" autoComplete="off" spellCheck={false} aria-label="Link oficial da norma" placeholder="https://… (site oficial)" className="mt-3 h-11 w-full rounded-xl border border-slate-200 px-3 text-[15px] outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
      <button disabled={!link || !!loading} onClick={() => call(current.key, "", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: link }) })} className="mt-3 min-h-[44px] rounded-xl bg-slate-900 px-4 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40">Baixar do link</button>
      <div className="mt-4 text-[13px] font-semibold text-slate-500">ou cole o texto da norma:</div>
      <textarea value={paste} onChange={e => setPaste(e.target.value)} rows={5} aria-label="Texto da norma" className="mt-2 w-full rounded-xl border border-slate-200 p-3 text-[15px] leading-[1.65] outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
      <button disabled={paste.trim().length < 20 || !!loading} onClick={() => call(current.key, "", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: paste }) })} className="mt-3 min-h-[44px] rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40">Salvar texto colado</button>
    </div>}
  </div>;

  return <div className={card}>
    <div className="flex items-center gap-2 text-[17px] font-bold tracking-tight text-slate-900"><Scale size={18} strokeWidth={1.75} className="shrink-0 text-violet-600" /> Lei seca oficial</div>
    <PainelDestaques titulo="Todos os meus destaques" onIr={irAoDestaque}/>
    {catalogErro && catalog === null
      ? <div role="alert" className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-justify text-[15px] leading-[1.65] text-amber-900"><span>{catalogErro}</span><button type="button" onClick={loadCatalog} className="min-h-[44px] shrink-0 rounded-xl bg-amber-600 px-4 text-[13px] font-bold text-white transition hover:bg-amber-700">Tentar de novo</button></div>
      : catalog === null ? <div role="status" aria-label="carregando catálogo de leis" className="mt-4"><p className="text-[15px] font-medium text-slate-500">Carregando catálogo de leis…</p><div className="mt-3 space-y-2" aria-hidden="true">{[0,1,2].map(i=><div key={i} className="h-11 animate-pulse rounded-2xl bg-slate-100"/>)}</div></div>
      : catalog.length === 0 ? <div className="mt-4">
          <p className="text-[15px] leading-[1.65] text-slate-500">Sua conta começa sem leis: cadastre a sua, do seu edital.</p>
          <div className="mt-3 grid gap-2">
            <input value={novaLei.titulo} onChange={e => setNovaLei({ ...novaLei, titulo: e.target.value })} aria-label="Título da lei" placeholder="Título da lei (ex.: Lei nº 8.112/1990)" className="h-11 w-full rounded-xl border border-slate-200 px-3 text-[15px] outline-none focus:border-violet-400" />
            <input value={novaLei.disciplina} onChange={e => setNovaLei({ ...novaLei, disciplina: e.target.value })} aria-label="Disciplina" placeholder="Disciplina (opcional)" className="h-11 w-full rounded-xl border border-slate-200 px-3 text-[15px] outline-none focus:border-violet-400" />
            <input value={novaLei.url} onChange={e => setNovaLei({ ...novaLei, url: e.target.value })} type="url" inputMode="url" aria-label="Link oficial da lei" placeholder="Link oficial (https://…)" className="h-11 w-full rounded-xl border border-slate-200 px-3 text-[15px] outline-none focus:border-violet-400" />
            <textarea value={novaLei.texto} onChange={e => setNovaLei({ ...novaLei, texto: e.target.value })} rows={5} aria-label="Texto da lei" placeholder="…ou cole o texto da lei aqui" className="w-full rounded-xl border border-slate-200 p-3 text-[15px] leading-[1.65] outline-none focus:border-violet-400" />
            {novaLeiMsg && <p role="status" className="text-sm font-semibold text-slate-600">{novaLeiMsg}</p>}
            <button type="button" disabled={salvandoLei || novaLei.titulo.trim().length < 2 || (!novaLei.texto.trim() && !novaLei.url.trim())}
              onClick={async () => { setSalvandoLei(true); setNovaLeiMsg("");
                try { const alunoLocal = localStorage.getItem("bancoiq_aluno") || "";
                  const r = await fetch(`${api}/lei-seca${alunoLocal ? `?aluno=${alunoLocal}` : ""}`, { method: "POST", headers: { "Content-Type": "application/json", ...cabecalhoAuth() }, body: JSON.stringify(novaLei) });
                  const j = await r.json().catch(() => null);
                  if (!r.ok) throw new Error(j?.detail || "Não consegui cadastrar a lei agora.");
                  setNovaLei({ titulo: "", disciplina: "", texto: "", url: "" }); setNovaLeiMsg("Lei cadastrada na sua conta."); await loadCatalog();
                } catch (e) { setNovaLeiMsg((e as Error).message); } finally { setSalvandoLei(false); } }}
              className="min-h-[44px] rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800 disabled:opacity-50">{salvandoLei ? "Cadastrando…" : "Cadastrar minha lei"}</button>
          </div>
        </div> :
      <div className="mt-4 space-y-2">{(() => { let last = ""; return catalog.map(g => { const head = g.group !== last; last = g.group; const isOpen = open === g.subject; return <div key={g.subject}>
        {head && <div className="mb-2 mt-6 break-words text-xs font-bold uppercase tracking-wider text-violet-600">{nomeExibicao(g.group)}</div>}
        <button type="button" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : g.subject)} className="flex min-h-[44px] w-full items-center gap-2 rounded-2xl border border-slate-200 px-4 py-2 text-left text-[15px] font-semibold text-slate-800 transition hover:bg-slate-50">{isOpen ? <ChevronDown aria-hidden size={16} strokeWidth={1.75} /> : <ChevronRight aria-hidden size={16} strokeWidth={1.75} />}<span className="min-w-0 flex-1 break-words">{nomeExibicao(g.subject)}</span><span className="shrink-0 text-xs font-normal text-slate-500">{fmtMilhar(g.topics.length)} {g.topics.length===1?'norma':'normas'}</span></button>
        {isOpen && <div className="ml-2 mt-2 divide-y divide-slate-100 border-l border-slate-100 pl-2 sm:ml-4 sm:pl-3">{g.topics.map(t => !t.downloaded && !t.url
          ? <div key={t.key} className="flex min-h-[44px] w-full flex-wrap items-center gap-3 rounded-xl px-3 py-2 text-left">
              <span className="min-w-0 flex-1"><span className="block break-words text-[15px] leading-5 text-slate-500">{nomeExibicao(t.title)}</span>
              <span className="mt-0.5 block text-xs leading-5 text-slate-500">Indisponível — ainda sem fonte oficial cadastrada</span></span>
              <span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-xs font-semibold text-amber-800">Indisponível</span>
              <button type="button" onClick={() => openLaw(t.key)} aria-label={`Informar link oficial de ${nomeExibicao(t.title)}`}
                className="min-h-[44px] shrink-0 rounded-xl border border-slate-200 px-3 text-[13px] font-bold text-slate-700 transition hover:bg-slate-50">Informar link oficial</button>
            </div>
          : <button type="button" key={t.key} onClick={() => openLaw(t.key)} className="flex min-h-[44px] w-full items-center gap-3 rounded-xl px-3 py-2 text-left transition hover:bg-slate-50"><span className="min-w-0 flex-1"><span className="block break-words text-[15px] leading-5 text-slate-800">{nomeExibicao(t.title)}</span><span className="mt-0.5 block text-xs leading-5 text-slate-500">{t.downloaded ? (fmt(t.fetched_at) ? `Baixada em ${fmt(t.fetched_at)}` : "Baixada neste aparelho") : "Será baixada ao abrir"}</span></span><ChevronRight aria-hidden size={16} strokeWidth={1.75} className="text-slate-400" /></button>)}</div>}
      </div>; }); })()}</div>}
  </div>;
}
