"use client";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CheckCircle2, Download, Landmark, Play, RefreshCw, RotateCcw, Search } from "lucide-react";

// Fase 1 "Provas anteriores FCC": filtra o acervo por disciplina, assunto,
// banca, ano, órgão, NÍVEL (médio/superior — pedido explícito do John, cujo
// cargo é nível médio) e fonte (oficial FCC × inédita × material dele),
// mostra a contagem ao vivo (GET /questions/facetas) e monta a sessão com
// os ids do filtro. Tamanho/embaralhar/só-erros/só-não-respondidas continuam
// na tela Resolver, como já eram.

type Faceta = { valor: string | number; questoes: number };
type Facetas = {
  total: number; ids: number[];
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
type Catalogo = { total: number; anos: number[]; niveis: { medio: number; superior: number }; provas: ProvaCatalogo[] };

const rotuloNivel = (v: string) => v === "medio" ? "Nível médio" : v === "superior" ? "Nível superior" : "Sem nível informado";
const rotuloFonte = (v: string) => v === "oficial_fcc" ? "Oficial FCC" : v === "inedita" ? "Inédita" : v === "material_john" ? "Meu material" : "Sem fonte informada";

export default function ProvasAnteriores({ api, authToken = "", history, onMontar }: {
  api: string; authToken?: string;
  history: { answered_ids: number[]; error_ids: number[] } | null;
  onMontar: (ids: number[], titulo: string) => void;
}) {
  const [filtros, setFiltros] = useState<Filtros>(VAZIO);
  const [facetas, setFacetas] = useState<Facetas | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState("");
  // Catálogo de provas oficiais: pesquisar -> importar -> treinar, sem
  // baixar arquivo nem subir nada na mão.
  const [busca, setBusca] = useState("");
  const [nivelCat, setNivelCat] = useState("");
  const [anoCat, setAnoCat] = useState("");
  const [catalogo, setCatalogo] = useState<Catalogo | null>(null);
  const [erroCat, setErroCat] = useState("");
  const [importando, setImportando] = useState("");
  const [resultadoCat, setResultadoCat] = useState<Record<string, string>>({});

  const buscarCatalogo = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (busca.trim()) params.set("q", busca.trim());
      if (nivelCat) params.set("nivel", nivelCat);
      if (anoCat) params.set("ano", anoCat);
      params.set("aluno", (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })());
      const r = await fetch(`${api}/provas/catalogo?${params.toString()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setCatalogo(await r.json());
      setErroCat("");
    } catch {
      setErroCat("Não consegui carregar o catálogo de provas agora. O servidor pode estar acordando: espere 1 minuto e toque em Atualizar.");
    }
  }, [api, busca, nivelCat, anoCat]);

  useEffect(() => {
    const t = window.setTimeout(buscarCatalogo, 300);
    return () => window.clearTimeout(t);
  }, [buscarCatalogo]);

  const importarProva = async (prova: ProvaCatalogo) => {
    setImportando(prova.id);
    setResultadoCat(r => ({ ...r, [prova.id]: "Buscando o PDF oficial na FCC e lendo as questões…" }));
    try {
      const aluno = (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })();
      const r = await fetch(`${api}/provas/catalogo/${encodeURIComponent(prova.id)}/importar?aluno=${aluno}`, { method: "POST", headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      const dados = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(dados?.detail || "Não consegui importar esta prova agora.");
      setResultadoCat(x => ({ ...x, [prova.id]: dados.message || "Prova incorporada ao acervo." }));
      await Promise.all([buscarCatalogo(), buscar(filtros)]);
    } catch (e) {
      setResultadoCat(x => ({ ...x, [prova.id]: e instanceof Error ? e.message : "Não consegui importar esta prova agora." }));
      buscarCatalogo();
    } finally { setImportando(""); }
  };

  const buscar = useCallback(async (f: Filtros) => {
    setCarregando(true);
    try {
      const params = new URLSearchParams();
      (Object.keys(f) as (keyof Filtros)[]).forEach(k => { if (f[k]) params.set(k, f[k]); });
      params.set("aluno", (()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })());
      const r = await fetch(`${api}/questions/facetas?${params.toString()}`, { headers: authToken ? { Authorization: `Bearer ${authToken}` } : {} });
      if (!r.ok) throw new Error();
      setFacetas(await r.json());
      setErro("");
    } catch {
      setErro("Não consegui carregar os filtros agora. O servidor pode estar acordando: espere 1 minuto e toque em Atualizar.");
    } finally { setCarregando(false); }
  }, [api]);

  useEffect(() => {
    const t = window.setTimeout(() => buscar(filtros), 250);
    return () => window.clearTimeout(t);
  }, [filtros, buscar]);

  const mudar = (campo: keyof Filtros, valor: string) =>
    setFiltros(f => ({ ...f, [campo]: valor, ...(campo === "disciplina" ? { assunto: "" } : {}) }));

  const contagem = (lista: Faceta[] | undefined, valor: string) =>
    lista?.find(i => String(i.valor) === valor)?.questoes ?? 0;
  const totalNivel = (facetas?.niveis ?? []).reduce((n, i) => n + i.questoes, 0);
  const totalFonte = (facetas?.fontes ?? []).reduce((n, i) => n + i.questoes, 0);

  const ids = facetas?.ids ?? [];
  const soErros = useMemo(() => history ? ids.filter(id => history.error_ids.includes(id)).length : null, [ids, history]);
  const naoRespondidas = useMemo(() => history ? ids.filter(id => !history.answered_ids.includes(id)).length : null, [ids, history]);
  const temFiltro = Object.values(filtros).some(Boolean);

  const titulo = useMemo(() => {
    const partes = ["Provas anteriores"];
    if (filtros.fonte) partes.push(rotuloFonte(filtros.fonte));
    if (filtros.nivel) partes.push(rotuloNivel(filtros.nivel).toLowerCase());
    if (filtros.orgao) partes.push(filtros.orgao);
    if (filtros.ano) partes.push(filtros.ano);
    if (filtros.disciplina) partes.push(filtros.disciplina);
    return partes.join(" · ");
  }, [filtros]);

  const card = "min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-5";
  const selectCls = "mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800";

  const opcoes = (lista: Faceta[] | undefined, atual: string, rotulo: (v: string) => string) => {
    const itens = (lista ?? []).filter(i => String(i.valor) !== "");
    const temAtual = !atual || itens.some(i => String(i.valor) === atual);
    return <>
      {!temAtual && <option value={atual}>{rotulo(atual)} (0)</option>}
      {itens.map(i => <option key={String(i.valor)} value={String(i.valor)}>{rotulo(String(i.valor))} ({i.questoes})</option>)}
    </>;
  };

  const segmentado = (campo: "nivel" | "fonte", opcoesSeg: { valor: string; rotulo: string; n: number }[]) => (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" role="group" aria-label={campo === "nivel" ? "Nível" : "Fonte"}>
      {opcoesSeg.map(o => {
        const ativo = filtros[campo] === o.valor;
        return <button key={o.valor || "todos"} onClick={() => mudar(campo, o.valor)} aria-pressed={ativo}
          className={`rounded-xl border px-2 py-2.5 text-sm font-semibold ${ativo ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>
          {o.rotulo}<span className={`block text-xs font-normal ${ativo ? "text-blue-100" : "text-slate-500"}`}>{o.n} questão(ões)</span>
        </button>;
      })}
    </div>
  );

  return <div className="space-y-5">
    <div className={card}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 font-bold"><Landmark size={18} className="text-blue-600" /> Provas anteriores</div>
          <p className="mt-2 text-sm leading-6 text-slate-500">Monte um treino apenas com questões de provas anteriores ou separe questões oficiais de inéditas. Seu cargo é de <b>nível médio</b>: questões de nível superior costumam ser mais difíceis que as da sua prova — use o filtro de nível para uma referência adequada.</p>
        </div>
        <button onClick={() => buscar(filtros)} className="flex shrink-0 items-center gap-1 text-xs text-slate-500 hover:text-blue-600"><RefreshCw size={14} /> Atualizar</button>
      </div>
      {erro && <p role="alert" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{erro}</p>}
    </div>

    <div className={card}>
      <div className="flex items-center gap-2 font-bold"><Search size={18} className="text-blue-600" /> Buscar prova oficial FCC</div>
      <p className="mt-2 text-sm leading-6 text-slate-500">Pesquise no catálogo de provas oficiais anteriores, toque em <b>Importar prova</b> e o site busca o PDF oficial na FCC, lê as questões do seu edital com o gabarito oficial e incorpora ao acervo sozinho. Nada de baixar arquivo nem subir na mão.</p>
      {erroCat && <p role="alert" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{erroCat}</p>}
      <label className="mt-4 block text-sm font-medium text-slate-700">Pesquisar por órgão, cargo, disciplina ou ano
        <input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Ex.: DPE, técnico, administrativo, 2019"
          className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800" /></label>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        <div>
          <div className="mb-2 text-sm font-bold text-slate-800">Nível</div>
          <div className="grid grid-cols-3 gap-2" role="group" aria-label="Nível do catálogo">
            {[{ v: "", r: "Todos", n: (catalogo?.niveis.medio ?? 0) + (catalogo?.niveis.superior ?? 0) },
              { v: "medio", r: "Médio", n: catalogo?.niveis.medio ?? 0 },
              { v: "superior", r: "Superior", n: catalogo?.niveis.superior ?? 0 }].map(o =>
              <button key={o.v || "todos"} onClick={() => setNivelCat(o.v)} aria-pressed={nivelCat === o.v}
                className={`rounded-xl border px-2 py-2.5 text-sm font-semibold ${nivelCat === o.v ? "border-blue-600 bg-blue-600 text-white" : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>
                {o.r}<span className={`block text-xs font-normal ${nivelCat === o.v ? "text-blue-100" : "text-slate-500"}`}>{o.n} prova(s)</span>
              </button>)}
          </div>
        </div>
        <label className="block text-sm font-medium text-slate-700">Ano da prova
          <select value={anoCat} onChange={e => setAnoCat(e.target.value)} className={selectCls}>
            <option value="">Todos</option>
            {(catalogo?.anos ?? []).map(a => <option key={a} value={a}>{a}</option>)}
          </select></label>
      </div>

      <div className="mt-5 space-y-3" aria-live="polite">
        {!catalogo && !erroCat && <p className="text-sm text-slate-500">Carregando o catálogo de provas oficiais…</p>}
        {catalogo && catalogo.provas.length === 0 && <p className="text-sm text-amber-700">Nenhuma prova do catálogo bate com essa pesquisa. Tente outro termo ou volte o nível para “Todos”.</p>}
        {(catalogo?.provas ?? []).map(p => <div key={p.id} className="rounded-2xl border border-slate-200 bg-white p-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-bold text-slate-900">{p.orgao} · {p.ano}</span>
            <span className="rounded-full bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-900">{p.banca} oficial</span>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">{rotuloNivel(p.nivel)}</span>
            {p.ja_no_acervo && <span className="flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800"><CheckCircle2 size={13} /> Já no acervo ({p.questoes_no_acervo})</span>}
          </div>
          <p className="mt-1 text-sm text-slate-600">{p.cargo}</p>
          <p className="mt-1 text-xs leading-5 text-slate-500">{p.questoes_aproveitaveis} questões do seu edital · {p.disciplinas.slice(0, 4).map(d => `${d.nome} ${d.questoes}`).join(" · ")}</p>
          {resultadoCat[p.id] && <p className="mt-2 rounded-lg bg-blue-50 p-3 text-sm leading-6 text-blue-900">{resultadoCat[p.id]}</p>}
          <button disabled={p.ja_no_acervo || importando === p.id} onClick={() => importarProva(p)}
            className="mt-3 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-3 font-semibold text-white hover:bg-blue-700 disabled:opacity-40 sm:w-auto">
            {p.ja_no_acervo ? <><CheckCircle2 size={17} /> No acervo</>
              : importando === p.id ? <><RefreshCw size={17} className="animate-spin" /> Buscando e lendo a prova…</>
              : <><Download size={17} /> Importar prova</>}
          </button>
        </div>)}
      </div>
      <p className="mt-4 text-xs leading-5 text-slate-500">O catálogo é curado com provas oficiais públicas da FCC relevantes ao seu edital — não é uma busca infinita na internet. Prova nova entra quando o catálogo for atualizado.</p>
    </div>

    <div className={card}>
      <div className="font-bold">Treinar com o que já está no acervo</div>
      <div className="mt-5">
        <div className="mb-2 text-sm font-bold text-slate-800">Nível da questão</div>
        {segmentado("nivel", [
          { valor: "", rotulo: "Todos", n: totalNivel },
          { valor: "medio", rotulo: "Médio", n: contagem(facetas?.niveis, "medio") },
          { valor: "superior", rotulo: "Superior", n: contagem(facetas?.niveis, "superior") },
        ])}
        {contagem(facetas?.niveis, "") > 0 && <p className="mt-2 text-xs text-slate-500">{contagem(facetas?.niveis, "")} questão(ões) ainda sem nível informado (importadas sem etiqueta) — elas só aparecem em “Todos”.</p>}
      </div>

      <div className="mt-5">
        <div className="mb-2 text-sm font-bold text-slate-800">Fonte</div>
        {segmentado("fonte", [
          { valor: "", rotulo: "Todas", n: totalFonte },
          { valor: "oficial_fcc", rotulo: "Só oficiais FCC", n: contagem(facetas?.fontes, "oficial_fcc") },
          { valor: "inedita", rotulo: "Só inéditas", n: contagem(facetas?.fontes, "inedita") },
          { valor: "material_john", rotulo: "Meu material", n: contagem(facetas?.fontes, "material_john") },
        ])}
        {filtros.fonte === "oficial_fcc" && facetas && facetas.total === 0 && !carregando &&
          <p className="mt-2 rounded-lg bg-blue-50 p-3 text-sm leading-6 text-blue-900">Ainda não há prova oficial neste filtro. Use a <b>busca de prova oficial FCC</b> aqui em cima: pesquise, toque em <b>Importar prova</b> e ela entra no acervo sozinha, já etiquetada.</p>}
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <label className="block text-sm font-medium text-slate-700">Disciplina
          <select value={filtros.disciplina} onChange={e => mudar("disciplina", e.target.value)} className={selectCls}>
            <option value="">Todas</option>{opcoes(facetas?.disciplinas, filtros.disciplina, v => v)}
          </select></label>
        <label className="block text-sm font-medium text-slate-700">Assunto
          <select value={filtros.assunto} onChange={e => mudar("assunto", e.target.value)} className={selectCls}>
            <option value="">Todos</option>{opcoes(facetas?.assuntos, filtros.assunto, v => v)}
          </select></label>
        <label className="block text-sm font-medium text-slate-700">Banca
          <select value={filtros.banca} onChange={e => mudar("banca", e.target.value)} className={selectCls}>
            <option value="">Todas</option>{opcoes(facetas?.bancas, filtros.banca, v => v)}
          </select></label>
        <label className="block text-sm font-medium text-slate-700">Ano da prova
          <select value={filtros.ano} onChange={e => mudar("ano", e.target.value)} className={selectCls}>
            <option value="">Todos</option>{opcoes(facetas?.anos, filtros.ano, v => v)}
          </select></label>
        <label className="block text-sm font-medium text-slate-700 sm:col-span-2">Órgão
          <select value={filtros.orgao} onChange={e => mudar("orgao", e.target.value)} className={selectCls}>
            <option value="">Todos</option>{opcoes(facetas?.orgaos, filtros.orgao, v => v)}
          </select></label>
      </div>
      {temFiltro && <button onClick={() => setFiltros(VAZIO)} className="mt-4 flex items-center gap-1.5 text-sm font-semibold text-blue-600"><RotateCcw size={15} /> Limpar filtros</button>}
    </div>

    <div className={card} aria-live="polite">
      <div className="text-sm text-slate-500">Questões neste filtro</div>
      <div className="mt-1 text-3xl font-bold text-slate-900">{carregando && !facetas ? "…" : facetas?.total ?? 0}</div>
      {history && facetas && <p className="mt-2 text-sm leading-6 text-slate-600">Destas, <b>{soErros}</b> são só dos seus erros e <b>{naoRespondidas}</b> você ainda não respondeu.</p>}
      <p className="mt-2 text-xs leading-5 text-slate-500">Na próxima tela você escolhe o tamanho da sessão (10/20/50/todas), embaralhar questões/alternativas e o modo (todas, só meus erros ou só não respondidas) — a sessão só traz questões deste filtro.</p>
      <button disabled={!facetas || facetas.total === 0 || carregando} onClick={() => onMontar(ids, titulo)}
        className="mt-4 flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-4 font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-40">
        <Play size={18} /> Montar sessão com este filtro
      </button>
      {facetas && facetas.total === 0 && !carregando && <p className="mt-3 text-sm text-amber-700">Nenhuma questão neste filtro. Afrouxe um dos filtros (por exemplo, volte o nível para “Todos”).</p>}
    </div>
  </div>;
}
