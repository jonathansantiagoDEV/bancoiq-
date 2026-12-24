"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mensagemErro } from "../lib/erroApi";
import { Brain, CheckCircle2, Download, ExternalLink, FileImage, FileText, ImagePlus, Loader2, Minus, Plus, Search, Trash2, X } from "lucide-react";

/* Biblioteca pessoal de mapas mentais (imagem ou PDF), separada do
   importador de questões. Os arquivos ficam guardados no servidor, ligados
   à conta quando logado (qualquer dispositivo) ou a este aparelho como
   visitante. Na variante "revisao", mostra os mapas das disciplinas em que
   o aluno mais erra, para abrir sem sair do Quadro de erros. */

export type Mapa = {
  id: number; titulo: string; disciplina: string; nome_original: string;
  content_type: string; tamanho: number; criado_em: string;
  duplicado?: boolean; message?: string;
};

type Props = {
  api: string;
  authToken?: string;
  logado: boolean;
  disciplinas: string[];
  onEntrar: () => void;
  variante?: "biblioteca" | "revisao";
  disciplinasErro?: string[]; // disciplinas dos erros, da que mais erra para a que menos erra
  onIrParaMapas?: () => void;
};

const alunoLocal = () => { try { return localStorage.getItem("bancoiq_aluno") || ""; } catch { return ""; } };
const comAluno = (url: string) => `${url}${url.includes("?") ? "&" : "?"}aluno=${alunoLocal()}`;
const ehPdf = (m: Mapa) => m.content_type === "application/pdf";
const ehHeic = (m: Mapa) => m.content_type === "image/heic" || m.content_type === "image/heif";
const miniaturaOk = (m: Mapa) =>
  ["image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/svg+xml", "image/avif", "image/x-icon"].includes(m.content_type)
  && m.tamanho <= 8 * 1024 * 1024;
const tamanhoTexto = (n: number) => n >= 1024 * 1024 ? `${(n / 1024 / 1024).toFixed(1).replace(".", ",")} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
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
// Nome de arquivo cru nunca vira título: separa "_" e "-" ANTES de tirar
// o bastidor, senão "Gemini_Generated_Image_..." escapa do \b.
const nomeLimpo = (nome: string) => {
  const limpo = (nome || "Mapa mental").replace(/\.[a-z0-9]{2,5}$/i, "")
    .replace(/[_-]+/g, " ")
    .replace(/\b(gemini|chatgpt|generated|image|imagem|download|copy|copia|cópia|final|v\d+)\b/gi, " ")
    .replace(/\b(?=[a-z0-9]*\d)[a-z0-9]{12,}\b/gi, " ")
    .replace(/\s+/g, " ").trim();
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "Mapa mental";
};
// Título digitado pela pessoa fica como ela escreveu; só limpa se parecer arquivo.
const tituloMapa = (m: Mapa) => {
  const t = m.titulo?.trim();
  if (!t) return nomeLimpo(m.nome_original);
  return /_|\.[a-z0-9]{2,5}$|gemini|chatgpt|generated/i.test(t) ? nomeLimpo(t) : t;
};
const rotuloTipo = (m: Mapa) => ehPdf(m) ? "PDF" : (m.content_type.split("/")[1] || "imagem").replace("jpeg", "jpg").replace("svg+xml", "svg").replace("x-icon", "ico").toUpperCase();

export default function MapasMentais({ api, authToken, logado, disciplinas, onEntrar, variante = "biblioteca", disciplinasErro = [], onIrParaMapas }: Props) {
  const [mapas, setMapas] = useState<Mapa[] | null>(null);
  const [erro, setErro] = useState("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [titulo, setTitulo] = useState("");
  const [disciplina, setDisciplina] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [aviso, setAviso] = useState<{ tipo: "ok" | "dup" | "erro"; texto: string } | null>(null);
  const [busca, setBusca] = useState("");
  const [filtroDisc, setFiltroDisc] = useState("todas");
  const [aberto, setAberto] = useState<Mapa | null>(null);
  const [confirmarExcluir, setConfirmarExcluir] = useState<Mapa | null>(null);
  const [excluindo, setExcluindo] = useState(false);
  const [urls, setUrls] = useState<Record<number, string>>({});
  const [zoom, setZoom] = useState(1);
  const urlsRef = useRef<Record<number, string>>({});
  const inputRef = useRef<HTMLInputElement>(null);

  const headers = useCallback((): Record<string, string> =>
    authToken ? { Authorization: `Bearer ${authToken}` } : {}, [authToken]);

  const carregar = useCallback(async () => {
    try {
      const r = await fetch(comAluno(`${api}/mapas`), { headers: headers() });
      if (!r.ok) throw new Error();
      setMapas(await r.json()); setErro("");
    } catch { setErro("Não foi possível carregar seus mapas agora. Confira a conexão e atualize a página."); }
  }, [api, headers]);

  useEffect(() => { carregar(); }, [carregar]);
  useEffect(() => {
    if (!confirmarExcluir && !aberto) return;
    const k = (e: KeyboardEvent) => { if (e.key !== "Escape") return; if (confirmarExcluir) { if (!excluindo) setConfirmarExcluir(null); } else setAberto(null); };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [confirmarExcluir, aberto, excluindo]);
  useEffect(() => () => { Object.values(urlsRef.current).forEach(u => URL.revokeObjectURL(u)); }, []);

  const urlDoMapa = useCallback(async (m: Mapa): Promise<string> => {
    if (urlsRef.current[m.id]) return urlsRef.current[m.id];
    const r = await fetch(comAluno(`${api}/mapas/${m.id}/arquivo`), { headers: headers() });
    if (!r.ok) throw new Error("Não foi possível abrir este mapa agora.");
    const url = URL.createObjectURL(await r.blob());
    urlsRef.current = { ...urlsRef.current, [m.id]: url };
    setUrls(urlsRef.current);
    return url;
  }, [api, headers]);

  // Miniaturas das imagens comuns (busca o arquivo uma vez e reaproveita no visualizador)
  useEffect(() => {
    if (!mapas) return;
    let vivo = true;
    (async () => {
      for (const m of mapas) {
        if (!vivo) return;
        if (miniaturaOk(m) && !urlsRef.current[m.id]) {
          try { await urlDoMapa(m); } catch { /* miniatura é opcional */ }
        }
      }
    })();
    return () => { vivo = false; };
  }, [mapas, urlDoMapa]);

  const escolher = (f: File | null) => {
    setArquivo(f); setAviso(null);
    // Título NÃO vem pré-preenchido do nome do arquivo (filename cru /
    // bastidor tipo "gemini..."): quem guarda nomeia o mapa.
  };

  const enviar = async () => {
    if (!arquivo || enviando) return;
    setEnviando(true); setAviso(null);
    try {
      const data = new FormData();
      data.append("file", arquivo);
      data.append("titulo", titulo.trim() || (disciplina ? `Mapa de ${disciplina}` : "Mapa mental"));
      data.append("disciplina", disciplina);
      const r = await fetch(comAluno(`${api}/mapas`), { method: "POST", headers: headers(), body: data });
      const result = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensagemErro(result.detail, "Falha ao enviar o mapa. Tente de novo."));
      setAviso({ tipo: result.duplicado ? "dup" : "ok", texto: result.message || "Mapa guardado." });
      setArquivo(null); setTitulo(""); setDisciplina("");
      if (inputRef.current) inputRef.current.value = "";
      await carregar();
    } catch (e) {
      setAviso({ tipo: "erro", texto: e instanceof TypeError ? "O servidor não respondeu (pode estar acordando). Espere 1 minuto e tente de novo." : (e instanceof Error ? e.message : "Falha ao enviar o mapa.") });
    } finally { setEnviando(false); }
  };

  const abrir = async (m: Mapa) => {
    setAberto(m); setZoom(1);
    try { await urlDoMapa(m); } catch (e) { setAviso({ tipo: "erro", texto: e instanceof Error ? e.message : "Não foi possível abrir o mapa." }); setAberto(null); }
  };

  const baixar = async (m: Mapa) => {
    try {
      const url = await urlDoMapa(m);
      const a = document.createElement("a");
      const ext = (m.nome_original || "").match(/\.[a-z0-9]{2,5}$/i)?.[0] || "";
      a.href = url; a.download = `${tituloMapa(m)}${ext}`;
      document.body.appendChild(a); a.click(); a.remove();
    } catch { setAviso({ tipo: "erro", texto: "Não foi possível baixar este mapa agora." }); }
  };

  const excluir = async (m: Mapa) => {
    setExcluindo(true);
    try {
      const r = await fetch(comAluno(`${api}/mapas/${m.id}`), { method: "DELETE", headers: headers() });
      const result = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensagemErro(result.detail, "Falha ao excluir."));
      if (urlsRef.current[m.id]) { URL.revokeObjectURL(urlsRef.current[m.id]); const n = { ...urlsRef.current }; delete n[m.id]; urlsRef.current = n; setUrls(n); }
      setConfirmarExcluir(null); if (aberto?.id === m.id) setAberto(null);
      setAviso({ tipo: "ok", texto: result.message || "Mapa excluído." });
      await carregar();
    } catch (e) { setAviso({ tipo: "erro", texto: e instanceof Error ? e.message : "Falha ao excluir." }); }
    finally { setExcluindo(false); }
  };

  const ordenados = useMemo(() => {
    const lista = [...(mapas || [])];
    if (variante === "revisao" && disciplinasErro.length) {
      const peso = (m: Mapa) => { const i = disciplinasErro.indexOf(m.disciplina); return i === -1 ? 999 : i; };
      lista.sort((a, b) => peso(a) - peso(b) || b.id - a.id);
    }
    return lista;
  }, [mapas, variante, disciplinasErro]);

  const visiveis = useMemo(() => ordenados.filter(m =>
    (filtroDisc === "todas" || m.disciplina === filtroDisc) &&
    (!busca.trim() || `${tituloMapa(m)} ${nomeExibicao(m.disciplina)} ${m.titulo} ${m.disciplina}`.toLowerCase().includes(busca.trim().toLowerCase()))
  ), [ordenados, filtroDisc, busca]);

  const sugeridos = variante === "revisao" ? visiveis.filter(m => disciplinasErro.includes(m.disciplina)) : [];
  const demais = variante === "revisao" ? visiveis.filter(m => !disciplinasErro.includes(m.disciplina)) : visiveis;

  const cartao = (m: Mapa, destaque = false) => (
    <div key={m.id} className={`group overflow-hidden rounded-2xl border bg-white transition hover:shadow-sm ${destaque ? "border-blue-300" : "border-slate-200"}`}>
      <button onClick={() => abrir(m)} className="block w-full text-left" aria-label={`Abrir mapa ${tituloMapa(m)}`}>
        <span className="relative block aspect-[4/3] w-full overflow-hidden bg-slate-100">
          {urls[m.id] && miniaturaOk(m)
            ? <img src={urls[m.id]} alt="" className="h-full w-full object-cover" loading="lazy" />
            : <span className="grid h-full w-full place-items-center text-slate-400">
                {ehPdf(m) ? <FileText size={28} strokeWidth={1.75} /> : <FileImage size={28} strokeWidth={1.75} />}
              </span>}
          <span className="absolute left-2 top-2 rounded-full bg-slate-900/80 px-2 py-1 text-[11px] font-bold leading-none text-white">{rotuloTipo(m)}</span>
          {destaque && <span className="absolute right-2 top-2 rounded-full bg-blue-600 px-2 py-1 text-[11px] font-bold leading-none text-white">dos seus erros</span>}
        </span>
        <span className="block p-4">
          <span className="line-clamp-2 break-words text-[15px] font-semibold leading-5 text-slate-800" title={tituloMapa(m)}>{tituloMapa(m)}</span>
          <span className="mt-1 block break-words text-[13px] font-semibold leading-5 text-blue-600">{nomeExibicao(m.disciplina) || "Sem disciplina"}</span>
          <span className="mt-1 block text-xs leading-5 text-slate-500">{tamanhoTexto(m.tamanho)}{m.criado_em ? ` · ${new Date(m.criado_em).toLocaleDateString("pt-BR")}` : ""}</span>
        </span>
      </button>
      <div className="flex items-center justify-end gap-1 border-t border-slate-100 px-2 py-1">
        <button onClick={() => baixar(m)} title="Baixar original" aria-label={`Baixar ${tituloMapa(m)}`} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-600 transition hover:bg-slate-100 hover:text-blue-700"><Download size={16} strokeWidth={1.75} /></button>
        <button onClick={() => setConfirmarExcluir(m)} title="Excluir mapa" aria-label={`Excluir ${tituloMapa(m)}`} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-500 transition hover:bg-red-50 hover:text-red-600"><Trash2 size={16} strokeWidth={1.75} /></button>
      </div>
    </div>
  );

  const grade = (lista: Mapa[], destaque = false) => (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 xl:grid-cols-4">{lista.map(m => cartao(m, destaque))}</div>
  );

  if (variante === "revisao" && mapas !== null && mapas.length === 0 && !erro) return (
    <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <Brain size={18} strokeWidth={1.75} className="shrink-0 text-blue-600" />
      <p className="min-w-0 flex-1 basis-56 text-justify text-[15px] leading-[1.65] text-slate-600">
        <b className="text-slate-900">Mapas para revisar:</b> nenhum mapa guardado ainda.
        Guarde um e ele aparece aqui, pelas matérias dos seus erros.</p>
      {onIrParaMapas && <button onClick={onIrParaMapas}
        className="min-h-[44px] shrink-0 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700">
        Adicionar mapa</button>}
      {aviso && <p role="status" className="w-full break-words text-justify text-[15px] leading-[1.65] text-slate-600">{limpaCopy(aviso.texto)}</p>}
    </div>);

  return <>
    <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="bg-blue-600 px-4 py-4 text-white sm:px-5">
        <div className="flex items-center gap-2 text-[17px] font-bold tracking-tight sm:text-lg"><Brain size={18} strokeWidth={1.75} className="shrink-0" /> {variante === "revisao" ? "Mapas para revisar" : "Mapas mentais"}</div>
        <p className="mt-1 text-justify text-[15px] leading-[1.65] text-blue-50">
          {variante === "revisao"
            ? "Abra o mapa da matéria em revisão, sem sair do quadro de erros — os das disciplinas em que você mais erra vêm primeiro."
            : "Imagem ou PDF, guardado aqui e separado das questões. Toque num mapa para abrir e dar zoom."}
        </p>
      </div>

      <div className="space-y-4 p-4 sm:p-5">
        {!logado && <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-blue-200 bg-blue-50 p-4">
          <p className="min-w-0 flex-1 text-justify text-[15px] leading-[1.65] text-blue-900">Como visitante, os mapas ficam <b>só neste aparelho</b>. Entre na sua conta para ver os mapas em qualquer dispositivo — os que você já guardou aqui vão junto.</p>
          <button onClick={onEntrar} className="min-h-[44px] shrink-0 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700">Entrar</button>
        </div>}

        {variante === "biblioteca" && <div className="rounded-2xl border border-dashed border-blue-300 bg-blue-50 p-4">
          <div className="flex items-center gap-2 text-[15px] font-bold text-slate-800"><ImagePlus size={18} strokeWidth={1.75} className="shrink-0 text-blue-600" /> Adicionar mapa mental</div>
          <p className="mt-1 text-justify text-[13px] leading-5 text-slate-500">Imagem ou PDF, até 15 MB. Só para mapas — questões continuam em <b>Importar materiais</b>.</p>
          <label role="button" tabIndex={enviando?-1:0} aria-label="Escolher imagem ou PDF do mapa mental" aria-disabled={enviando||undefined} onKeyDown={e=>{if(!enviando&&(e.key==="Enter"||e.key===" ")){e.preventDefault();inputRef.current?.click();}}} className={`mt-4 block rounded-2xl border border-slate-200 bg-white p-4 text-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${enviando ? "pointer-events-none opacity-50" : "cursor-pointer hover:border-blue-400"}`}>
            <FileImage size={18} strokeWidth={1.75} className="mx-auto text-slate-400" />
            <span className="mt-2 block break-words text-[15px] font-semibold leading-5 text-slate-700">{arquivo ? nomeLimpo(arquivo.name) : "Toque para escolher a imagem ou o PDF do mapa"}</span>
            {arquivo && <span className="mt-1 block text-xs leading-5 text-slate-500">{tamanhoTexto(arquivo.size)}</span>}
            <input ref={inputRef} type="file" className="hidden" disabled={enviando}
              accept="image/*,.pdf,.heic,.heif,.avif,.svg,.bmp,.tif,.tiff,.ico"
              onChange={e => { escolher(e.target.files?.[0] || null); e.target.value = ""; }} />
          </label>
          {arquivo && <div className="mt-4 grid gap-3 sm:grid-cols-2">
            <input type="text" value={titulo} onChange={e => setTitulo(e.target.value)} maxLength={160}
              placeholder="Título do mapa (ex.: Licitação — fases)" aria-label="Título do mapa"
              className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-[15px] text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-500/40" />
            <select value={disciplina} onChange={e => setDisciplina(e.target.value)} aria-label="Disciplina do mapa"
              className="h-11 w-full rounded-xl border border-slate-200 bg-white px-3 text-[15px] text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-500/40">
              <option value="">Disciplina (opcional)</option>
              {disciplinas.filter(d => d !== "A classificar").map(d => <option key={d} value={d}>{nomeExibicao(d)}</option>)}
            </select>
          </div>}
          <button disabled={!arquivo || enviando} onClick={enviar}
            className="mt-4 flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            {enviando ? <><Loader2 size={16} strokeWidth={1.75} className="animate-spin" /> Guardando mapa…</> : "Guardar mapa"}
          </button>
        </div>}

        {aviso && <div role="status" className={`flex items-start gap-3 rounded-2xl border p-4 ${aviso.tipo === "ok" ? "border-emerald-200 bg-emerald-50" : aviso.tipo === "dup" ? "border-amber-200 bg-amber-50" : "border-red-200 bg-red-50"}`}>
          <CheckCircle2 size={18} strokeWidth={1.75} className={`mt-0.5 shrink-0 ${aviso.tipo === "ok" ? "text-emerald-600" : aviso.tipo === "dup" ? "text-amber-600" : "text-red-600"}`} />
          <p className={`min-w-0 break-words text-justify text-[15px] leading-[1.65] ${aviso.tipo === "ok" ? "text-emerald-900" : aviso.tipo === "dup" ? "text-amber-900" : "text-red-800"}`}>{limpaCopy(aviso.texto)}</p>
        </div>}

        {erro && <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-justify text-[15px] leading-[1.65] text-red-800"><span>{erro}</span><button onClick={carregar} className="min-h-[44px] shrink-0 rounded-xl bg-red-600 px-4 text-[13px] font-bold text-white transition hover:bg-red-700">Tentar de novo</button></div>}
        {mapas === null && !erro && <div role="status" aria-label="carregando mapas" className="py-2">
          <p className="text-[15px] font-medium text-slate-600">Carregando seus mapas…</p>
          <div className="mt-2 h-3 w-40 max-w-full animate-pulse rounded-full bg-slate-200" /></div>}

        {mapas !== null && mapas.length === 0 && <div className="rounded-2xl border border-slate-100 bg-slate-50 px-4 py-8 text-center">
          <Brain size={24} strokeWidth={1.75} className="mx-auto text-slate-300" />
          <p className="mt-3 text-[15px] font-bold text-slate-700">Nenhum mapa por aqui ainda</p>
          <p className="mx-auto mt-2 max-w-sm text-justify text-[15px] leading-[1.65] text-slate-500">
            {variante === "revisao"
              ? "Guarde seus mapas mentais e eles aparecem aqui, na revisão, filtrados pelas matérias dos seus erros."
              : "Adicione o primeiro mapa acima — uma foto, uma imagem baixada ou um PDF — e ele fica guardado para revisar quando quiser."}
          </p>
          {variante === "revisao" && onIrParaMapas && <button onClick={onIrParaMapas} className="mt-4 min-h-[44px] rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700">Adicionar mapa</button>}
        </div>}

        {mapas !== null && mapas.length > 0 && <>
          {variante === "biblioteca" && <div className="flex flex-col gap-3 sm:flex-row">
            <label className="relative min-w-0 flex-1">
              <Search size={16} strokeWidth={1.75} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
              <input type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={e => setBusca(e.target.value)} aria-label="Buscar mapa pelo título" placeholder="Buscar mapa pelo título…"
                className="h-11 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-12 text-[15px] text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-500/40" />
              {busca && <button type="button" onClick={() => setBusca("")} aria-label="Limpar busca"
                className="absolute right-0 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-xl text-slate-500 transition hover:bg-blue-50 hover:text-blue-700"><X size={16} strokeWidth={1.75} /></button>}
            </label>
            <select value={filtroDisc} onChange={e => setFiltroDisc(e.target.value)} aria-label="Filtrar por disciplina"
              className="h-11 min-w-0 max-w-full rounded-xl border border-slate-200 bg-white px-3 text-[15px] text-slate-800 outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-500/40 sm:shrink-0">
              <option value="todas">Todas as disciplinas</option>
              {[...new Set((mapas ?? []).map(m => m.disciplina).filter(Boolean))].sort()
                .map(d => <option key={d} value={d}>{nomeExibicao(d)} ({(mapas ?? []).filter(m => m.disciplina === d).length})</option>)}
            </select>
          </div>}

          {variante === "revisao" && sugeridos.length > 0 && <div className="space-y-3">
            <div className="text-xs font-bold uppercase tracking-wider text-blue-600">Das disciplinas em que você mais erra</div>
            {grade(sugeridos, true)}
          </div>}
          {demais.length > 0 && <div className="space-y-3">
            {variante === "revisao" && sugeridos.length > 0 && <div className="text-xs font-bold uppercase tracking-wider text-slate-600">Outros mapas</div>}
            {grade(demais)}
          </div>}
          {visiveis.length === 0 && <p className="py-4 text-center text-[15px] leading-[1.65] text-slate-500">Nenhum mapa com esse filtro. <button onClick={() => { setBusca(""); setFiltroDisc("todas"); }} className="font-bold text-blue-700 underline">Limpar busca e filtro</button> para ver todos.</p>}
        </>}
      </div>
    </div>

    {aberto && <div className="fixed inset-0 z-50 flex flex-col bg-slate-900/95" role="dialog" aria-modal="true" aria-label={tituloMapa(aberto)}>
      <div className="flex items-center gap-2 px-4 py-3 text-white sm:px-6">
        <div className="min-w-0 flex-1">
          <div className="line-clamp-2 break-words text-[15px] font-semibold leading-5" title={tituloMapa(aberto)}>{tituloMapa(aberto)}</div>
          <div className="mt-0.5 break-words text-xs leading-5 text-slate-300">{nomeExibicao(aberto.disciplina) || "Sem disciplina"} · {rotuloTipo(aberto)} · {tamanhoTexto(aberto.tamanho)}</div>
        </div>
        {!ehPdf(aberto) && <>
          <button onClick={() => setZoom(z => Math.max(0.5, +(z - 0.25).toFixed(2)))} aria-label="Diminuir zoom" className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white/10 transition hover:bg-white/20"><Minus size={18} strokeWidth={1.75} /></button>
          <span className="w-12 shrink-0 text-center text-[13px] font-semibold" role="status" aria-label={`Zoom em ${Math.round(zoom * 100)} por cento`}>{Math.round(zoom * 100)}%</span>
          <button onClick={() => setZoom(z => Math.min(4, +(z + 0.25).toFixed(2)))} aria-label="Aumentar zoom" className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white/10 transition hover:bg-white/20"><Plus size={18} strokeWidth={1.75} /></button>
        </>}
        <button onClick={() => baixar(aberto)} title="Baixar original" aria-label="Baixar original" className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white/10 transition hover:bg-white/20"><Download size={18} strokeWidth={1.75} /></button>
        <button onClick={() => setAberto(null)} aria-label="Fechar mapa" className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white/10 transition hover:bg-white/20"><X size={18} strokeWidth={1.75} /></button>
      </div>
      <div className="min-h-0 flex-1 overflow-auto px-4 pb-4 sm:px-6">
        {!urls[aberto.id]
          ? <p role="status" className="grid h-full place-items-center text-[15px] text-slate-300">Abrindo mapa…</p>
          : ehPdf(aberto)
            ? <div className="mx-auto flex h-full max-w-4xl flex-col gap-3">
                <iframe title={aberto.titulo} src={urls[aberto.id]} className="min-h-[70vh] w-full flex-1 rounded-2xl bg-white" />
                <a href={urls[aberto.id]} target="_blank" rel="noreferrer" className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700"><ExternalLink size={16} strokeWidth={1.75} /> Abrir o PDF em tela cheia</a>
              </div>
            : ehHeic(aberto)
              ? <div className="mx-auto max-w-md rounded-2xl bg-white p-6 text-center">
                  <FileImage size={28} strokeWidth={1.75} className="mx-auto text-slate-300" />
                  <p className="mt-3 text-[15px] font-bold text-slate-800">Foto HEIC guardada</p>
                  <p className="mt-2 text-justify text-[15px] leading-[1.65] text-slate-500">Alguns navegadores não mostram HEIC/HEIF direto na tela. Baixe o original para abrir no aparelho, ou envie também uma versão em JPG/PNG para ver aqui.</p>
                  <img src={urls[aberto.id]} alt={tituloMapa(aberto)} className="mx-auto mt-4 max-h-[50vh] rounded-2xl" onError={e => { (e.target as HTMLImageElement).style.display = "none"; }} />
                  <button onClick={() => baixar(aberto)} className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white transition hover:bg-blue-700"><Download size={16} strokeWidth={1.75} /> Baixar original</button>
                </div>
              : <div className="grid min-h-full place-items-center">
                  <img src={urls[aberto.id]} alt={tituloMapa(aberto)} onDoubleClick={() => setZoom(z => z === 1 ? 2 : 1)}
                    className="rounded-2xl bg-white shadow-lg" style={{ width: `${zoom * 100}%`, maxWidth: zoom === 1 ? "min(1100px, 100%)" : "none" }} />
                </div>}
      </div>
      {!ehPdf(aberto) && !ehHeic(aberto) && <p className="px-4 pb-4 text-center text-xs leading-5 text-slate-300">Use + e − ou toque duas vezes na imagem para dar zoom; arraste para navegar.</p>}
    </div>}

    {confirmarExcluir && <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={() => setConfirmarExcluir(null)}>
      <div role="dialog" aria-modal="true" aria-label="Excluir este mapa?" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl border border-slate-200 bg-white p-6 shadow-lg" onClick={e => e.stopPropagation()}>
        <div className="mx-auto grid h-11 w-11 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={18} strokeWidth={1.75} /></div>
        <h2 className="mt-4 text-center text-[17px] font-bold text-slate-900">Excluir este mapa?</h2>
        <p className="mt-2 text-center text-[15px] leading-[1.65] text-slate-600">“{tituloMapa(confirmarExcluir)}” sai dos seus mapas para sempre. As questões e o progresso não são afetados.</p>
        <div className="mt-6 grid grid-cols-2 gap-3">
          <button onClick={() => setConfirmarExcluir(null)} className="min-h-[44px] rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700 transition hover:bg-slate-50">Cancelar</button>
          <button disabled={excluindo} onClick={() => excluir(confirmarExcluir)} className="min-h-[44px] rounded-xl bg-red-600 px-4 text-sm font-semibold text-white transition hover:bg-red-700 disabled:cursor-wait disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">{excluindo ? "Excluindo…" : "Sim, excluir"}</button>
        </div>
      </div>
    </div>}
  </>;
}
