"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CheckCircle2, Download, Landmark, Play, RefreshCw, RotateCcw, Search, X } from "lucide-react";

// Fase 1 "Provas anteriores FCC": filtra o acervo por disciplina, assunto,
// banca, ano, órgão, NÍVEL (médio/superior — pedido explícito do John, cujo
// cargo é nível médio) e fonte (oficial FCC × inédita × material dele),
// mostra a contagem ao vivo (GET /questions/facetas) e monta a sessão com
// os ids do filtro. Tamanho/embaralhar/só-erros/só-não-respondidas continuam
// na tela Resolver, como já eram.

type Faceta = { valor: string | number; questoes: number };
type Facetas = {
  total: number; ids: number[];
  por_fonte?: { oficial_fcc: number; inedita: number; material_john: number; sem_fonte: number };
  oficiais_fcc?: number; oficiais_sem_ano?: number;
  disciplinas: Faceta[]; assuntos: Faceta[]; bancas: Faceta[]; anos: Faceta[];
  orgaos: Faceta[]; cargos: Faceta[]; niveis: Faceta[]; fontes: Faceta[];
};
type Filtros = { disciplina: string; assunto: string; banca: string; ano: string; orgao: string; nivel: string; fonte: string };
const VAZIO: Filtros = { disciplina: "", assunto: "", banca: "", ano: "", orgao: "", nivel: "", fonte: "" };

type ProvaCatalogo = {
  id: string; banca: string; ano: number; orgao: string; cargo: string; nivel: string;
  questoes_aproveitaveis: number;
  disciplinas: { nome: string; questoes: number }[];
  ja_no_acervo: boolean; questoes_no_acervo: number;
};
type ProvaBloqueada = { ano: number; orgao: string; cargo: string; nivel: string; data_prova?: string; motivo: string; url_oficial: string };
type Catalogo = { total: number; anos: number[]; niveis: { medio: number; superior: number }; provas: ProvaCatalogo[]; };

const MAPEADAS_BLOQUEADAS: ProvaBloqueada[] = [
 {
  "ano": 2026,
  "orgao": "Tribunal de Justiça do Ceará",
  "cargo": "Técnico Judiciário - Área Judiciária",
  "nivel": "medio",
  "data_prova": "09/08/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/tjuce125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Ministério Público de Alagoas",
  "cargo": "Técnico do Ministério Público",
  "nivel": "medio",
  "data_prova": "17/05/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mpeal125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Ministério Público de Sergipe",
  "cargo": "Técnico do Ministério Público - Área Administrativa",
  "nivel": "medio",
  "data_prova": "11/01/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mpese125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Ministério Público do Amapá",
  "cargo": "Técnico Ministerial - Apoio Administrativo",
  "nivel": "medio",
  "data_prova": "18/01/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mpeap125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Assembleia Legislativa de Mato Grosso do Sul",
  "cargo": "Técnico Legislativo - Área Administrativa",
  "nivel": "medio",
  "data_prova": "29/03/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/alems125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Assembleia Legislativa de Roraima",
  "cargo": "Técnico Legislativo - Assistente Legislativo",
  "nivel": "medio",
  "data_prova": "28/06/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/alerr125/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Câmara Municipal de Presidente Prudente",
  "cargo": "Técnico Legislativo",
  "nivel": "medio",
  "data_prova": "12/07/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/cmprp126/index.html"
 },
 {
  "ano": 2026,
  "orgao": "Manaus Previdência",
  "cargo": "Técnico Previdenciário - Administrativa",
  "nivel": "medio",
  "data_prova": "06/12/2026",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mprev126/index.html"
 },
 {
  "ano": 2025,
  "orgao": "Ministério Público do Piauí",
  "cargo": "Técnico Ministerial - Área Administrativa",
  "nivel": "medio",
  "data_prova": "27/07/2025",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mpepi124/index.html"
 },
 {
  "ano": 2025,
  "orgao": "TRT6 (PE)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "16/02/2025",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt6r124/index.html"
 },
 {
  "ano": 2025,
  "orgao": "TRT15 (Campinas)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "30/03/2025",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt15124/index.html"
 },
 {
  "ano": 2025,
  "orgao": "TRT1 (RJ)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "25/05/2025",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt1r124/index.html"
 },
 {
  "ano": 2025,
  "orgao": "TRT2 (SP)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "03/08/2025",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt2r124/index.html"
 },
 {
  "ano": 2024,
  "orgao": "Ministério Público do Amazonas",
  "cargo": "Agente de Apoio - Administrativo",
  "nivel": "medio",
  "data_prova": "03/03/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/mpeam123/index.html"
 },
 {
  "ano": 2024,
  "orgao": "Tribunal de Justiça de Alagoas",
  "cargo": "Técnico Judiciário - Área Judiciária",
  "nivel": "medio",
  "data_prova": "14/07/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/tjual124/"
 },
 {
  "ano": 2024,
  "orgao": "Prefeitura do Jaboatão dos Guararapes",
  "cargo": "Assistente em Suporte à Gestão",
  "nivel": "medio",
  "data_prova": "",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/pmjag124/index.html"
 },
 {
  "ano": 2024,
  "orgao": "CETESB (SP)",
  "cargo": "Técnico Administrativo",
  "nivel": "medio",
  "data_prova": "17/03/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/"
 },
 {
  "ano": 2024,
  "orgao": "TRT7 (CE)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "01/09/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt7r124/index.html"
 },
 {
  "ano": 2024,
  "orgao": "TRT11 (AM/RR)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "04/02/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt11123/index.html"
 },
 {
  "ano": 2024,
  "orgao": "TRT20 (SE)",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trt20124/index.html"
 },
 {
  "ano": 2024,
  "orgao": "TRF3",
  "cargo": "Técnico Judiciário - Área Administrativa (hoje exige superior)",
  "nivel": "superior",
  "data_prova": "28/07/2024",
  "motivo": "Caderno e gabarito não estão públicos na FCC hoje (só janela de recursos/portal do candidato com login); URLs antigas de prova/gabarito respondem 404.",
  "url_oficial": "https://www.concursosfcc.com.br/concursos/trf3r124/edital_de_abertura.pdf"
 }
];
const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
const fetchComTimeout = (url: string, init: RequestInit = {}, ms = 25000) => {
  const ctrl = new AbortController();
  const t = window.setTimeout(() => ctrl.abort(), ms);
  return fetch(url, { ...init, signal: ctrl.signal }).finally(() => window.clearTimeout(t));
};
const rotuloNivel = (v: string) => v === "medio" ? "Nível médio" : v === "superior" ? "Nível superior" : v ? nomeExibicao(v) : "Sem nível informado";
const rotuloFonte = (v: string) => v === "oficial_fcc" ? "Oficial" : v === "inedita" ? "Inédita" : v === "material_john" ? "Meu material" : v ? nomeExibicao(v.replace(/\bofficial\b/gi, "oficial")) : "Sem fonte informada";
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
  .replace(/\b(gemini|chatgpt)\b/gi, "")
  .replace(/\s{2,}/g, " ").trim();


export default function ProvasAnteriores({ api, authToken = "", history, onMontar }: {
  api: string; authToken?: string;
  history: { answered_ids: number[]; error_ids: number[] } | null;
  onMontar: (ids: number[], titulo: string) => void;
}) {
  const [filtros, setFiltros] = useState<Filtros>(VAZIO);
  const [facetas, setFacetas] = useState<Facetas | null>(() => {
    try { const c = JSON.parse(localStorage.getItem("bancoiq_provas_facetas") || "null");
      return c && typeof c.total === "number" ? c : null; } catch { return null; } });
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  // Catálogo de provas oficiais: pesquisar -> importar -> treinar, sem
  // baixar arquivo nem subir nada na mão.
  const [busca, setBusca] = useState("");
  const [nivelCat, setNivelCat] = useState("");
  const [anoCat, setAnoCat] = useState("");
  const [catalogo, setCatalogo] = useState<Catalogo | null>(() => {
    try { const c = JSON.parse(localStorage.getItem("bancoiq_provas_catalogo") || "null");
      return c && Array.isArray(c.provas) ? c : null; } catch { return null; } });
  const [carregandoCat, setCarregandoCat] = useState(true);
  const [erroCat, setErroCat] = useState("");
  const [importando, setImportando] = useState("");
  const [resultadoCat, setResultadoCat] = useState<Record<string, string>>({});
  const seqCatalogo = useRef(0);
  const catalogoRef = useRef<Catalogo | null>(null); catalogoRef.current = catalogo;
  const facetasRef = useRef<Facetas | null>(null); facetasRef.current = facetas;
  const seqFacetas = useRef(0);

  const buscarCatalogo = useCallback(async () => {
    const seq = ++seqCatalogo.current;
    setCarregandoCat(true);
    try {
      // Catálogo inteiro numa carga só; busca/nível/ano filtram no
      // cliente (provasFiltradas). Antes cada tecla refazia a chamada e
      // limpar a busca piscava "0 provas · atualizando…" com a lista
      // filtrada velha até a resposta chegar.
      const params = new URLSearchParams();
      params.set("aluno", (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })());
      const r = await fetchComTimeout(`${api}/provas/catalogo?${params.toString()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} }, 30000);
      if (!r.ok) throw new Error();
      const dados = await r.json();
      if (seq !== seqCatalogo.current) return; // resposta velha: ignora
      setCatalogo(dados);
      try { localStorage.setItem("bancoiq_provas_catalogo", JSON.stringify(dados)); } catch {}
      setErroCat("");
    } catch (e) {
      if (seq !== seqCatalogo.current) return;
      setErroCat(catalogoRef.current
        ? "Não consegui atualizar o catálogo agora — mostrando os últimos números conhecidos deste aparelho. Toque em Tentar de novo."
        : e instanceof DOMException && e.name === "AbortError"
        ? "O catálogo demorou mais de 30 segundos e a espera foi encerrada. Toque em Tentar de novo."
        : "Não consegui carregar o catálogo de provas agora. O servidor pode estar acordando — toque em Tentar de novo em instantes.");
    } finally { if (seq === seqCatalogo.current) setCarregandoCat(false); }
  }, [api, authToken]);

  useEffect(() => {
    const t = window.setTimeout(buscarCatalogo, 300);
    return () => window.clearTimeout(t);
  }, [buscarCatalogo]);

  const importarProva = async (prova: ProvaCatalogo) => {
    setImportando(prova.id);
    setResultadoCat(r => ({ ...r, [prova.id]: "Buscando o PDF oficial na FCC e lendo as questões…" }));
    try {
      const aluno = (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })();
      const r = await fetchComTimeout(`${api}/provas/catalogo/${encodeURIComponent(prova.id)}/importar?aluno=${aluno}`, { method: "POST", headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} }, 90000);
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(dados?.detail || "Não consegui importar esta prova agora.");
      setResultadoCat(x => ({ ...x, [prova.id]: dados.message || "Prova incorporada ao acervo." }));
      await Promise.all([buscarCatalogo(), buscar(filtros)]);
    } catch (e) {
      setResultadoCat(x => ({ ...x, [prova.id]: e instanceof DOMException && e.name === "AbortError"
        ? "A importação demorou mais de 90 segundos e foi interrompida aqui. Confira se a prova já entrou no acervo antes de tentar de novo."
        : e instanceof Error ? e.message : "Não consegui importar esta prova agora." }));
      buscarCatalogo();
    } finally { setImportando(""); }
  };

  const buscar = useCallback(async (f: Filtros) => {
    const seq = ++seqFacetas.current;
    setCarregando(true);
    try {
      const params = new URLSearchParams();
      (Object.keys(f) as (keyof Filtros)[]).forEach(k => { if (f[k]) params.set(k, f[k]); });
      params.set("aluno", (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })());
      const r = await fetchComTimeout(`${api}/questions/facetas?${params.toString()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} }, 30000);
      if (!r.ok) throw new Error();
      const dados = await r.json();
      if (seq !== seqFacetas.current) return;
      setFacetas(dados);
      if (!Object.values(f).some(Boolean)) {
        try { localStorage.setItem("bancoiq_provas_facetas", JSON.stringify(dados)); } catch {} }
      setErro("");
    } catch (e) {
      if (seq !== seqFacetas.current) return;
      setErro(facetasRef.current
        ? "Não consegui atualizar as contagens agora — mostrando os últimos números conhecidos deste aparelho. Toque em Tentar de novo."
        : e instanceof DOMException && e.name === "AbortError"
        ? "Os filtros demoraram mais de 30 segundos e a espera foi encerrada. Toque em Tentar de novo."
        : "Não consegui carregar os filtros agora. O servidor pode estar acordando — toque em Tentar de novo em instantes.");
    } finally { if (seq === seqFacetas.current) setCarregando(false); }
  }, [api, authToken]);

  useEffect(() => {
    const t = window.setTimeout(() => buscar(filtros), 250);
    return () => window.clearTimeout(t);
  }, [filtros, buscar]);

  const mudar = (campo: keyof Filtros, valor: string) =>
    setFiltros(f => ({ ...f, [campo]: valor, ...(campo === "disciplina" ? { assunto: "" } : {}) }));

  const contagem = (lista: Faceta[] | undefined, valor: string): number | null =>
    !facetas ? null : lista?.find(i => String(i.valor) === valor)?.questoes ?? 0;
  const totalNivel = facetas ? (facetas.niveis ?? []).reduce((n, i) => n + i.questoes, 0) : null;
  const totalFonte = facetas ? (facetas.fontes ?? []).reduce((n, i) => n + i.questoes, 0) : null;
  const fmtN = (n: number | null | undefined, sing: string, plur: string) =>
    n === null || n === undefined ? "contando…" : `${fmtMilhar(n)} ${plural(n, sing, plur)}`;

  const ids = facetas?.ids ?? [];
  const soErros = useMemo(() => history ? ids.filter(id => history.error_ids.includes(id)).length : null, [ids, history]);
  const naoRespondidas = useMemo(() => history ? ids.filter(id => !history.answered_ids.includes(id)).length : null, [ids, history]);
  const temFiltro = Object.values(filtros).some(Boolean);
  // Filtro local do catálogo, espelhando o do servidor (todos os termos em
  // banca/ano/órgão/cargo/nível/disciplinas, sem acento): a busca textual
  // vale na tela mesmo se a resposta vier sem filtrar.
  const provasFiltradas = useMemo(() => {
    const semAcento = (v: string) => v.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const termos = semAcento(busca).split(/\s+/).filter(Boolean);
    return (catalogo?.provas ?? []).filter(p => {
      if (nivelCat && p.nivel !== nivelCat) return false;
      if (anoCat && String(p.ano) !== anoCat) return false;
      if (!termos.length) return true;
      const texto = semAcento([p.banca, String(p.ano), p.orgao, p.cargo, p.nivel,
        ...p.disciplinas.map(d => d.nome)].join(" "));
      return termos.every(t => texto.includes(t));
    });
  }, [catalogo, busca, nivelCat, anoCat]);

  const titulo = useMemo(() => {
    const partes = ["Provas anteriores"];
    if (filtros.fonte) partes.push(rotuloFonte(filtros.fonte));
    if (filtros.nivel) partes.push(rotuloNivel(filtros.nivel).toLowerCase());
    if (filtros.orgao) partes.push(nomeExibicao(filtros.orgao));
    if (filtros.ano) partes.push(filtros.ano);
    if (filtros.disciplina) partes.push(nomeExibicao(filtros.disciplina));
    return partes.join(" · ");
  }, [filtros]);

  const card = "min-w-0 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5";
  const selectCls = "mt-2 block h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-[15px] text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40 disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400";

  const opcoes = (lista: Faceta[] | undefined, atual: string, rotulo: (v: string) => string) => {
    const itens = (lista ?? []).filter(i => String(i.valor) !== "");
    const temAtual = !atual || itens.some(i => String(i.valor) === atual);
    return <>
      {!temAtual && <option value={atual}>{rotulo(atual)} (0)</option>}
      {itens.map(i => <option key={String(i.valor)} value={String(i.valor)}>{rotulo(String(i.valor))} ({fmtMilhar(i.questoes)})</option>)}
    </>;
  };

  const segmentado = (campo: "nivel" | "fonte", opcoesSeg: { valor: string; rotulo: string; n: number | null }[]) => (
    <div className={`grid gap-2 ${campo === "fonte" ? "grid-cols-2" : "grid-cols-3"}`} role="group" aria-label={campo === "nivel" ? "Nível" : "Fonte"}>
      {opcoesSeg.map(o => {
        const ativo = filtros[campo] === o.valor;
        return <button key={o.valor || "todos"} onClick={() => mudar(campo, o.valor)} aria-pressed={ativo}
          className={`min-h-[44px] min-w-0 break-words rounded-xl border px-2 py-1.5 text-center text-[13px] font-bold leading-tight transition sm:text-sm ${ativo ? "border-violet-700 bg-violet-700 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-violet-50"}`}>
          {o.rotulo} <span className={`block text-[11px] font-normal leading-tight ${ativo ? "text-violet-100" : "text-slate-500"}`}>{fmtN(o.n, "questão", "questões")}</span>
        </button>;
      })}
    </div>
  );

  return <div className="space-y-4">
    <div className={card}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="titulo-conteudo flex items-center gap-2 font-bold"><Landmark size={18} strokeWidth={1.75} className="shrink-0 text-violet-600" /> Provas anteriores</h2>
          <p className="mt-2 text-justify text-[15px] leading-[1.65] text-slate-500">Treine com provas anteriores. Seu cargo é de <b>nível médio</b>: questões de nível superior costumam ser mais difíceis que as da sua prova — use o filtro de nível para uma referência adequada.</p>
        </div>
        <button onClick={() => buscar(filtros)} aria-label="Atualizar filtros" className="flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl px-3 text-[13px] font-semibold text-slate-500 transition hover:bg-violet-50 hover:text-violet-700"><RefreshCw size={16} strokeWidth={1.75} /> Atualizar filtros</button>
      </div>
      {erro && <div role="alert" className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-justify text-[15px] leading-[1.65] text-amber-900"><span>{erro}</span><button onClick={() => buscar(filtros)} className="min-h-[44px] shrink-0 rounded-xl bg-amber-600 px-4 text-[13px] font-bold text-white transition hover:bg-amber-700">Tentar de novo</button></div>}
    </div>

    <div className={card}>
      <div className="flex items-center gap-2 text-[17px] font-bold tracking-tight text-slate-900"><Search size={18} strokeWidth={1.75} className="shrink-0 text-violet-600" /> Buscar prova oficial FCC</div>
      <p className="mt-2 text-justify text-[15px] leading-[1.65] text-slate-500">Pesquise no catálogo e toque em <b>Importar prova</b>: ela entra no acervo sozinha.</p>
      {erroCat && <div role="alert" className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-justify text-[15px] leading-[1.65] text-amber-900"><span>{erroCat}</span><button onClick={buscarCatalogo} className="min-h-[44px] shrink-0 rounded-xl bg-amber-600 px-4 text-[13px] font-bold text-white transition hover:bg-amber-700">Tentar de novo</button></div>}
      <label className="mt-4 block text-sm font-semibold text-slate-700">Pesquisar por órgão, cargo, disciplina ou ano
        <span className="relative mt-2 block">
          <input type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={e => setBusca(e.target.value)} aria-label="Buscar provas anteriores por órgão, cargo, assunto ou ano" placeholder="Ex.: DPE, técnico, administrativo, 2019"
            className="block h-11 w-full rounded-xl border border-slate-200 bg-white pl-3 pr-12 text-[15px] text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
          {busca && <button type="button" onClick={() => setBusca("")} aria-label="Limpar pesquisa"
            className="absolute right-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-xl text-slate-500 transition hover:bg-violet-50 hover:text-violet-700"><X size={16} strokeWidth={1.75} /></button>}
        </span></label>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-2 text-sm font-bold text-slate-800">Nível</div>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Nível do catálogo">
            {[{ v: "", r: "Todos", n: catalogo ? catalogo.niveis.medio + catalogo.niveis.superior : null },
              { v: "medio", r: "Médio", n: catalogo?.niveis.medio ?? null },
              { v: "superior", r: "Superior", n: catalogo?.niveis.superior ?? null }].map(o =>
              <button key={o.v || "todos"} onClick={() => setNivelCat(o.v)} aria-pressed={nivelCat === o.v}
                className={`min-h-[44px] min-w-[104px] flex-1 basis-[104px] break-words rounded-xl border px-2 py-2 text-[13px] font-bold transition sm:text-sm ${nivelCat === o.v ? "border-violet-700 bg-violet-700 text-white" : "border-slate-300 bg-white text-slate-700 hover:bg-violet-50"}`}>
                {o.r} <span className={`font-normal ${nivelCat === o.v ? "text-violet-100" : "text-slate-500"}`}>· {fmtN(o.n, "prova", "provas")}</span>
              </button>)}
          </div>
        </div>
        <label className="block text-sm font-semibold text-slate-700">Ano da prova
          <select value={anoCat} onChange={e => setAnoCat(e.target.value)} disabled={!catalogo} className={selectCls}>
            <option value="">Todos</option>
            {(catalogo?.anos ?? []).map(a => <option key={a} value={a}>{a}</option>)}
          </select></label>
      </div>

      <div className="mt-4 space-y-3" aria-live="polite">
        {carregandoCat && !catalogo && <div role="status" aria-label="carregando catálogo" className="space-y-2">
          <p className="text-[15px] font-medium text-slate-600">Carregando provas oficiais…</p>
          {[0,1].map(i => <div key={i} className="h-11 animate-pulse rounded-2xl bg-slate-100" />)}</div>}
        {catalogo && <p className="text-xs font-semibold leading-5 text-slate-500">{fmtMilhar(provasFiltradas.length)} {plural(provasFiltradas.length,"prova encontrada","provas encontradas")} no catálogo importável{carregandoCat ? " · atualizando…" : ""} — catálogo é a lista de provas para importar, não o acervo já importado.</p>}
        {catalogo && provasFiltradas.length === 0 && <p className="text-justify text-[15px] leading-[1.65] text-amber-700">Nenhuma prova do catálogo bate com essa pesquisa. <button onClick={() => { setBusca(""); setNivelCat(""); setAnoCat(""); }} className="inline-flex min-h-[44px] items-center px-1 font-bold underline">Limpar pesquisa e filtros</button> para ver todas.</p>}
        {provasFiltradas.map(p => <div key={p.id} className="rounded-2xl border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="min-w-0 break-words text-[15px] font-bold leading-5 text-slate-900">{nomeExibicao(p.orgao)} · {p.ano}</span>
            <span className="rounded-full bg-violet-50 px-2 py-1 text-xs font-semibold leading-none text-violet-900">{nomeExibicao(p.banca)} oficial</span>
            <span className="rounded-full bg-slate-100 px-2 py-1 text-xs font-semibold leading-none text-slate-700">{rotuloNivel(p.nivel)}</span>
            {p.ja_no_acervo && <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-1 text-xs font-semibold leading-none text-emerald-800"><CheckCircle2 size={16} strokeWidth={1.75} /> Já no acervo ({fmtMilhar(p.questoes_no_acervo)} {plural(p.questoes_no_acervo,"questão","questões")})</span>}
          </div>
          <p className="mt-1 break-words text-[15px] leading-5 text-slate-600">{nomeExibicao(p.cargo)}</p>
          <p className="mt-1 break-words text-[13px] leading-5 text-slate-500" title={p.disciplinas.map(d => `${nomeExibicao(d.nome)} ${fmtMilhar(d.questoes)}`).join(" · ")}>{fmtMilhar(p.questoes_aproveitaveis)} {plural(p.questoes_aproveitaveis,"questão","questões")} do seu edital · {p.disciplinas.slice(0, 4).map(d => `${nomeExibicao(d.nome)} ${fmtMilhar(d.questoes)}`).join(" · ")}{p.disciplinas.length > 4 && <> · +{fmtMilhar(p.disciplinas.length - 4)} {plural(p.disciplinas.length - 4,"outra disciplina","outras disciplinas")}</>}</p>
          {resultadoCat[p.id] && <p className="mt-3 break-words rounded-2xl bg-violet-50 p-4 text-justify text-[15px] leading-[1.65] text-violet-900">{limpaCopy(resultadoCat[p.id])}</p>}
          {!p.ja_no_acervo && <button disabled={importando === p.id} onClick={() => importarProva(p)}
            aria-label={`Importar prova ${nomeExibicao(p.orgao)} ${p.ano} — ${nomeExibicao(p.cargo)}`}
            className={`mt-3 flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl px-4 text-sm font-bold transition sm:w-auto ${importando === p.id ? "cursor-wait bg-slate-200 text-slate-500" : "bg-violet-700 text-white hover:bg-violet-800"}`}>
            {importando === p.id ? <><RefreshCw size={18} strokeWidth={1.75} className="shrink-0 animate-spin" /> Buscando e lendo a prova…</>
              : <><Download size={18} strokeWidth={1.75} className="shrink-0" /> Importar prova</>}
          </button>}
        </div>)}
      </div>
      {(MAPEADAS_BLOQUEADAS.length ?? 0) > 0 && <div className="mt-6 rounded-2xl border border-amber-200 bg-amber-50 p-4">
        <div className="text-[15px] font-bold text-amber-950">Provas recentes 2024–2026 mapeadas, ainda sem fonte pública</div>
        <p className="mt-1 text-justify text-[15px] leading-[1.65] text-amber-900">Só entram provas com caderno e gabarito públicos oficiais. Estas ainda não estão públicos na FCC (só janela de recursos/portal do candidato com login).</p>
        <ul className="mt-3 space-y-2">
          {MAPEADAS_BLOQUEADAS.map((b, i) => <li key={i} className="rounded-xl bg-white/70 p-3 text-justify text-[15px] leading-[1.65] text-slate-700">
            <b className="text-slate-900">{nomeExibicao(b.orgao)} · {b.ano}</b> — {nomeExibicao(b.cargo)} · {rotuloNivel(b.nivel)}{b.data_prova ? ` · prova em ${b.data_prova}` : ""}
            <span className="block text-[13px] leading-5 text-slate-500"><a href={b.url_oficial} target="_blank" rel="noreferrer" aria-label={`Página oficial FCC — ${nomeExibicao(b.orgao)} ${b.ano}, ${nomeExibicao(b.cargo)}`} className="inline-flex min-h-[44px] items-center rounded-lg px-1 font-semibold text-violet-700 underline">Página oficial FCC</a></span>
          </li>)}
        </ul>
      </div>}
    </div>

    <div className={card}>
      <div className="text-[17px] font-bold tracking-tight text-slate-900">Treinar com o que já está no acervo</div>
      <div className="mt-4">
        <div className="mb-2 text-sm font-bold text-slate-800">Nível da questão</div>
        {segmentado("nivel", [
          { valor: "", rotulo: "Todos", n: totalNivel },
          { valor: "medio", rotulo: "Médio", n: contagem(facetas?.niveis, "medio") },
          { valor: "superior", rotulo: "Superior", n: contagem(facetas?.niveis, "superior") },
        ])}
        {(contagem(facetas?.niveis, "") ?? 0) > 0 && <p className="mt-2 text-justify text-[13px] leading-5 text-slate-500">{fmtMilhar(contagem(facetas?.niveis, "") ?? 0)} {plural(contagem(facetas?.niveis, "") ?? 0,"questão","questões")} ainda sem nível informado (importadas sem etiqueta) — só aparecem em “Todos”.</p>}
      </div>

      <div className="mt-4">
        <div className="mb-2 text-sm font-bold text-slate-800">Fonte</div>
        {segmentado("fonte", [
          { valor: "", rotulo: "Todas", n: totalFonte },
          { valor: "oficial_fcc", rotulo: "Só oficiais", n: contagem(facetas?.fontes, "oficial_fcc") },
          { valor: "inedita", rotulo: "Só inéditas", n: contagem(facetas?.fontes, "inedita") },
          { valor: "material_john", rotulo: "Meu material", n: contagem(facetas?.fontes, "material_john") },
        ])}
        {facetas?.por_fonte && <p className="mt-2 text-justify text-[13px] leading-5 text-slate-500">
          Neste recorte: <b>{fmtMilhar(facetas.por_fonte.oficial_fcc)}</b> {plural(facetas.por_fonte.oficial_fcc,"oficial FCC","oficiais FCC")} · <b>{fmtMilhar(facetas.por_fonte.inedita)}</b> {plural(facetas.por_fonte.inedita,"inédita","inéditas")} · <b>{fmtMilhar(facetas.por_fonte.material_john)}</b> do seu material
          {facetas.por_fonte.sem_fonte > 0 && <> · <b>{fmtMilhar(facetas.por_fonte.sem_fonte)}</b> sem fonte informada</>}.
          Banca, ano e órgão abaixo só contam as oficiais FCC — inédita e material não são da banca.
          {(facetas.oficiais_sem_ano ?? 0) > 0 && <> {fmtMilhar(facetas.oficiais_sem_ano ?? 0)} {plural(facetas.oficiais_sem_ano ?? 0,"oficial","oficiais")} sem ano informado não {plural(facetas.oficiais_sem_ano ?? 0,"entra","entram")} na soma dos anos.</>}
        </p>}
        {filtros.fonte === "oficial_fcc" && facetas && facetas.total === 0 && !carregando &&
          <p className="mt-3 rounded-2xl bg-violet-50 p-4 text-justify text-[15px] leading-[1.65] text-violet-900">Ainda não há prova oficial neste filtro. Use a <b>busca de prova oficial FCC</b> aqui em cima: pesquise, toque em <b>Importar prova</b> e ela entra no acervo sozinha, já etiquetada.</p>}
      </div>

      <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <label className="block text-sm font-semibold text-slate-700">Disciplina
          <select value={filtros.disciplina} onChange={e => mudar("disciplina", e.target.value)} disabled={!facetas} className={selectCls}>
            <option value="">Todas</option>{opcoes(facetas?.disciplinas, filtros.disciplina, nomeExibicao)}
          </select></label>
        <label className="block text-sm font-semibold text-slate-700">Assunto
          <select value={filtros.assunto} onChange={e => mudar("assunto", e.target.value)} disabled={!facetas}
            title={filtros.disciplina ? undefined : "Assuntos de todas as disciplinas; escolha uma disciplina para encurtar a lista"} className={selectCls}>
            <option value="">{filtros.disciplina ? "Todos desta disciplina" : "Todos (escolha a disciplina p/ filtrar)"}</option>{opcoes(facetas?.assuntos, filtros.assunto, nomeExibicao)}
          </select></label>
        <label className="block text-sm font-semibold text-slate-700">Banca (só oficiais)
          <select value={filtros.banca} onChange={e => mudar("banca", e.target.value)} disabled={!facetas} className={selectCls}>
            <option value="">Todas</option>{opcoes(facetas?.bancas, filtros.banca, nomeExibicao)}
          </select></label>
        <label className="block text-sm font-semibold text-slate-700">Ano da prova (só oficiais)
          <select value={filtros.ano} onChange={e => mudar("ano", e.target.value)} disabled={!facetas} className={selectCls}>
            <option value="">Todos</option>{opcoes(facetas?.anos, filtros.ano, v => v)}
          </select></label>
        <label className="block text-sm font-semibold text-slate-700 sm:col-span-2 lg:col-span-2">Órgão (só oficiais)
          <select value={filtros.orgao} onChange={e => mudar("orgao", e.target.value)} disabled={!facetas} className={selectCls}>
            <option value="">Todos</option>{opcoes(facetas?.orgaos, filtros.orgao, nomeExibicao)}
          </select></label>
      </div>
      {temFiltro && <button onClick={() => setFiltros(VAZIO)} className="mt-4 flex min-h-[44px] items-center gap-1.5 rounded-xl px-3 text-sm font-semibold text-violet-700 transition hover:bg-violet-50"><RotateCcw size={16} strokeWidth={1.75} /> Limpar filtros</button>}
    </div>

    <div className={card} aria-live="polite">
      <div className="text-sm text-slate-500">Questões neste filtro{temFiltro ? "" : " (sem filtro: acervo inteiro já importado)"}</div>
      <div className="mt-1 text-[28px] font-bold leading-8 tracking-tight text-slate-900">{!facetas ? (erro ? "—" : "contando…") : fmtMilhar(facetas.total)}{carregando && facetas ? <span className="ml-2 align-middle text-xs font-semibold text-slate-500">atualizando…</span> : null}</div>
      {history && facetas && <p className="mt-2 text-justify text-[15px] leading-[1.65] text-slate-600">Destas, <b>{fmtMilhar(soErros ?? 0)}</b> {plural(soErros ?? 0,"é dos seus erros","são dos seus erros")} e <b>{fmtMilhar(naoRespondidas ?? 0)}</b> você ainda não respondeu.</p>}
      <p className="mt-2 text-[13px] leading-5 text-slate-500">Na próxima tela: tamanho, embaralhar e modo da sessão.</p>
      <button disabled={!facetas || facetas.total === 0 || carregando} onClick={() => onMontar(ids, titulo)}
        className={`mt-4 flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl px-6 text-[15px] font-semibold transition ${!facetas || facetas.total === 0 || carregando ? "cursor-not-allowed bg-slate-200 text-slate-500" : "bg-violet-600 text-white shadow-sm hover:bg-violet-700"}`}>
        <Play size={18} strokeWidth={1.75} /> Montar sessão com este filtro
      </button>
      {facetas && facetas.total === 0 && !carregando && <p className="mt-3 text-[15px] leading-[1.65] text-amber-700">Nenhuma questão neste filtro.</p>}
    </div>
  </div>;
}
