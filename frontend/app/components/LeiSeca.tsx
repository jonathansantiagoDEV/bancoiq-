"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import LeiPdfBar from "./LeiPdfBar";
import TextoDestaque from "./Destaque";
import { parseSelection, articleLineIndexes } from "../lib/leiPdf";
import { ChevronDown, ChevronRight, ChevronLeft, ExternalLink, RefreshCw, Search, Scale } from "lucide-react";

type Item = { key: string; title: string; url: string | null; note: string; downloaded: boolean; fetched_at: string | null };
type Group = { group: string; subject: string; topics: Item[] };
type Law = { key: string; title: string; url: string | null; fetched_at: string; text: string; warning: string };

const fmt = (iso: string | null) => iso ? new Date(iso + (iso.endsWith("Z") ? "" : "Z")).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" }) : "";
const isHead = (l: string) => /^(art\.|artigo|cap[íi]tulo|t[íi]tulo|se[çc][ãa]o|livro|subse[çc][ãa]o|disposi[çc][õo]es)/i.test(l);

export default function LeiSeca({ api }: { api: string }) {
  const [catalog, setCatalog] = useState<Group[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [law, setLaw] = useState<Law | null>(null);
  const [loading, setLoading] = useState<string | null>(null);
  const [err, setErr] = useState<{ key: string; msg: string } | null>(null);
  const [term, setTerm] = useState("");
  const [jump, setJump] = useState("");
  const [link, setLink] = useState(""); const [paste, setPaste] = useState("");
  const [arts, setArts] = useState("");
  const [zoom, setZoom] = useState(120);
  const [filtroTxt, setFiltroTxt] = useState("");
  const [filtroAtivo, setFiltroAtivo] = useState("");
  const textRef = useRef<HTMLDivElement>(null);
  useEffect(() => { try { const z = Number(localStorage.getItem("bancoiq_lei_zoom")); if (z >= 100 && z <= 220) setZoom(z); } catch {} }, []);
  const mudarZoom = (z: number) => { const v = Math.min(220, Math.max(100, z)); setZoom(v); try { localStorage.setItem("bancoiq_lei_zoom", String(v)); } catch {} };

  const loadCatalog = useCallback(async () => { try { const r = await fetch(`${api}/lei-seca`); if (r.ok) setCatalog(await r.json()); } catch {} }, [api]);
  useEffect(() => { loadCatalog(); }, [loadCatalog]);

  const call = async (key: string, path = "", init?: RequestInit) => {
    setLoading(key); setErr(null);
    try {
      const r = await fetch(`${api}/lei-seca/${key}${path}`, init);
      const j = await r.json();
      if (!r.ok) throw new Error(j.detail || "Falha");
      setLaw(j); setTerm(""); setArts(""); setFiltroTxt(""); setFiltroAtivo(""); loadCatalog();
    } catch (e) { setLaw(null); setErr({ key, msg: e instanceof TypeError ? `Não foi possível conectar à API (${api}).` : (e as Error).message }); }
    finally { setLoading(null); }
  };
  const openLaw = (key: string) => { setLaw(null); setErr({ key, msg: "" }); call(key); };
  const lines = useMemo(() => law ? law.text.split("\n") : [], [law]);
  const filtro = useMemo(() => filtroAtivo.trim() ? articleLineIndexes(lines, filtroAtivo) : null, [lines, filtroAtivo]);
  const shown = useMemo(() => {
    const base = filtro ? filtro.indexes.map(i => [i, lines[i]] as const) : lines.map((l, i) => [i, l] as const);
    const t = term.trim().toLowerCase();
    if (!t) return base;
    return base.filter(([, l]) => l.toLowerCase().includes(t)).slice(0, 400);
  }, [lines, term, filtro]);
  // rótulo de cada linha que começa um artigo ("5", "5-A", "ADCT 3"), para as caixinhas de seleção
  const artLabel = useMemo(() => {
    const m = new Map<number, { label: string; id: string }>(); let adct = false;
    lines.forEach((l, i) => {
      if (/ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS/i.test(l) && !/^art/i.test(l)) adct = true;
      const a = l.match(/^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b/);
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
    const n = jump.trim().replace(/\D/g, ""); if (!n) return;
    const re = new RegExp(`^art\\.?\\s*${n}\\s*(º|°|o|\\.|-|–|\\s|$)`, "i");
    const i = lines.findIndex(l => re.test(l));
    if (i < 0) { alert(`Art. ${n} não encontrado neste texto.`); return; }
    setTerm(""); setTimeout(() => document.getElementById(`ln-${i}`)?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
  };
  const current = catalog.flatMap(g => g.topics).find(t => t.key === (law?.key || err?.key));
  const card = "rounded-2xl bg-white p-5 shadow-sm";

  if (law || err) return <div className={card}>
    <button onClick={() => { setLaw(null); setErr(null); }} className="flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-blue-600"><ChevronLeft size={14} /> Voltar à lista</button>
    <div className="mt-2 flex items-center gap-2 text-lg font-bold"><Scale size={18} className="text-blue-600" /> {law?.title || current?.title}</div>
    {loading && <p className="mt-3 rounded-lg bg-blue-50 p-3 text-sm text-blue-900">Buscando o texto atualizado na fonte oficial… na primeira vez (ou se o servidor estava dormindo) pode levar cerca de 1 minuto.</p>}
    {err && !loading && err.msg && <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">{err.msg}</div>}
    {law?.warning && <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">{law.warning}</div>}
    {law && <>
      <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-slate-500">
        <span>Texto baixado da fonte em {fmt(law.fetched_at)}</span>
        {law.url && <a href={law.url} target="_blank" rel="noreferrer" className="flex items-center gap-1 font-semibold text-blue-600 hover:underline"><ExternalLink size={13} /> Abrir no site oficial</a>}
        {law.url && <button disabled={!!loading} onClick={() => call(law.key, "/refresh", { method: "POST" })} className="flex items-center gap-1 font-semibold text-slate-600 hover:text-blue-600 disabled:opacity-40"><RefreshCw size={13} /> Atualizar agora</button>}
      </div>
      <div className="mt-4 flex flex-wrap gap-3">
        <label className="flex min-w-[200px] flex-1 items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-sm"><Search size={15} className="text-slate-400" /><input value={term} onChange={e => setTerm(e.target.value)} placeholder="Buscar no texto…" className="w-full outline-none" /></label>
        <form onSubmit={e => { e.preventDefault(); goArt(); }} className="flex items-center gap-2"><input value={jump} onChange={e => setJump(e.target.value)} placeholder="Ir ao art. nº" className="w-32 rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none" /><button className="rounded-xl bg-slate-900 px-3 py-2 text-sm font-semibold text-white">Ir</button></form>
      </div>
      <LeiPdfBar title={law.title} text={law.text} url={law.url || undefined} fetchedAt={law.fetched_at + (law.fetched_at.endsWith("Z") ? "" : "Z")} arts={arts} setArts={setArts} term={term} />
      {term && <p className="mt-2 text-xs text-slate-500">{shown.length >= 400 ? "400+ trechos (refine a busca)" : `${shown.length} trecho(s)`}</p>}
      <form onSubmit={e => { e.preventDefault(); setFiltroAtivo(filtroTxt.trim()); }} className="mt-4 flex flex-wrap items-center gap-2">
        <input value={filtroTxt} onChange={e => setFiltroTxt(e.target.value)} placeholder="Filtrar artigos: 5, 37 ou 5-10" aria-label="Filtrar artigos" className="min-h-[44px] min-w-[220px] flex-1 rounded-xl border border-slate-300 px-3 text-base outline-none focus:border-blue-400" />
        <button type="submit" disabled={!filtroTxt.trim()} className="min-h-[44px] rounded-xl bg-blue-600 px-4 text-sm font-semibold text-white disabled:opacity-40">Mostrar só esses</button>
        {filtroAtivo && <button type="button" onClick={() => { setFiltroAtivo(""); setFiltroTxt(""); }} className="min-h-[44px] rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-700">Limpar filtro · ver lei toda</button>}
      </form>
      <p className="mt-2 text-xs text-slate-500">Marcador: selecione um trecho do texto e escolha a cor. Toque num destaque para remover.</p>
      {filtro && <p className="mt-2 rounded-lg bg-blue-50 px-3 py-2 text-sm font-semibold text-blue-900">Mostrando só: {filtro.found.length ? "art. " + filtro.found.join(", ") : "nenhum artigo"}{filtro.missing.length ? ` · não encontrei: art. ${filtro.missing.join(", ")}` : ""}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-2" aria-label="Tamanho da letra da lei">
        <span className="text-sm font-semibold text-slate-600">Letra:</span>
        <button type="button" aria-label="Diminuir a letra" disabled={zoom <= 100} onClick={() => mudarZoom(zoom - 10)} className="min-h-[44px] min-w-[52px] rounded-xl border border-slate-300 bg-white px-3 text-base font-bold text-slate-800 disabled:opacity-40">A−</button>
        <span className="min-w-[56px] text-center text-sm font-bold text-slate-700">{zoom}%</span>
        <button type="button" aria-label="Aumentar a letra" disabled={zoom >= 220} onClick={() => mudarZoom(zoom + 10)} className="min-h-[44px] min-w-[52px] rounded-xl border border-slate-300 bg-white px-3 text-xl font-bold text-slate-800 disabled:opacity-40">A+</button>
        {[100, 140, 180, 220].map(z => <button key={z} type="button" onClick={() => mudarZoom(z)} className={`min-h-[44px] rounded-xl px-3 text-sm font-semibold ${zoom === z ? "bg-blue-600 text-white" : "border border-slate-300 bg-white text-slate-700"}`}>{z}%</button>)}
      </div>
      <div ref={textRef} style={{ fontSize: `${(16 * zoom) / 100}px`, lineHeight: 1.75 }} className="mt-2 max-h-[640px] overflow-y-auto overflow-x-hidden break-words rounded-xl border border-slate-100 bg-slate-50 p-4 text-slate-800">
        {shown.map(([i, l]) => { const a = artLabel.get(i); return <p key={i} id={`ln-${i}`} className={`${isHead(l) ? "mt-3 font-semibold text-slate-900" : "text-slate-700"} ${a && selected.has(a.id) ? "rounded-md bg-blue-50 px-1" : ""}`}>
          {a && <input type="checkbox" title="Incluir no PDF" checked={selected.has(a.id)} onChange={() => toggleArt(a.label, a.id)} className="mr-2 h-4 w-4 cursor-pointer align-middle accent-blue-600" />}<TextoDestaque scope={`lei:${law.key}:${i}`} text={l} /></p>; })}
      </div>
    </>}
    {err && !loading && !law && current && <div className="mt-4 rounded-xl border border-slate-200 p-4">
      <div className="text-sm font-semibold text-slate-800">Informar a fonte desta norma</div>
      {current.note && <p className="mt-1 text-xs text-slate-500">{current.note}</p>}
      <input value={link} onChange={e => setLink(e.target.value)} placeholder="https://… (site oficial)" className="mt-3 w-full rounded-xl border border-slate-200 px-3 py-2 text-sm outline-none" />
      <button disabled={!link || !!loading} onClick={() => call(current.key, "", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url: link }) })} className="mt-2 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-40">Baixar do link</button>
      <div className="mt-4 text-xs text-slate-500">ou cole o texto da norma:</div>
      <textarea value={paste} onChange={e => setPaste(e.target.value)} rows={5} className="mt-1 w-full rounded-xl border border-slate-200 p-3 text-sm outline-none" />
      <button disabled={paste.trim().length < 20 || !!loading} onClick={() => call(current.key, "", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ content: paste }) })} className="mt-2 rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 disabled:opacity-40">Salvar texto colado</button>
    </div>}
  </div>;

  return <div className={card}>
    <div className="flex items-center gap-2 font-bold"><Scale size={18} className="text-blue-600" /> Lei seca por assunto do edital</div>
    <p className="mt-2 text-sm leading-6 text-slate-500">Textos oficiais baixados do site do Planalto (versão compilada vigente) e atualizados automaticamente a cada 7 dias. Normas da Paraíba exigem que você informe o link oficial uma vez.</p>
    {catalog.length === 0 ? <p className="mt-4 text-sm text-slate-500">Carregando catálogo…</p> :
      <div className="mt-4 space-y-2">{(() => { let last = ""; return catalog.map(g => { const head = g.group !== last; last = g.group; const isOpen = open === g.subject; return <div key={g.subject}>
        {head && <div className="mb-1 mt-4 text-xs font-semibold uppercase tracking-wider text-blue-600">{g.group}</div>}
        <button onClick={() => setOpen(isOpen ? null : g.subject)} className="flex w-full items-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-left text-sm font-semibold text-slate-800 hover:bg-slate-50">{isOpen ? <ChevronDown size={16} /> : <ChevronRight size={16} />}<span className="flex-1">{g.subject}</span><span className="text-xs font-normal text-slate-400">{g.topics.length} norma(s)</span></button>
        {isOpen && <div className="ml-4 mt-1 divide-y divide-slate-100 border-l border-slate-100 pl-3">{g.topics.map(t => <button key={t.key} onClick={() => openLaw(t.key)} className="flex w-full items-center gap-3 py-3 text-left hover:bg-slate-50"><span className="min-w-0 flex-1"><span className="block text-sm text-slate-800">{t.title}</span><span className="block text-xs text-slate-500">{t.downloaded ? `Baixada em ${fmt(t.fetched_at)}` : t.url ? "Será baixada ao abrir" : "Informe o link oficial"}</span></span><ChevronRight size={16} className="text-slate-400" /></button>)}</div>}
      </div>; }); })()}</div>}
  </div>;
}
