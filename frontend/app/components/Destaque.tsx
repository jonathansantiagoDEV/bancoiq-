"use client";
import { useEffect, useRef, useState } from "react";

/* Marcador de texto completo (padrão extensão tipo Zettamaker):
   - selecionar trecho (inclusive atravessando linhas/parágrafos/alternativas)
   - 8 cores nomeadas, trocar cor, remover, desfazer (botão e Ctrl+Z)
   - nota curta ligada ao destaque
   - painel com busca, filtro por cor e "ir ao trecho"
   - local-first: salva no aparelho na hora e sincroniza com a conta
     (logado aparece em outro aparelho; visitante migra ao entrar)
   - âncora por texto + contexto: se o conteúdo mudar de posição, relocaliza */

export type Hl = {
  id: string; grupo: string; scope: string; rotulo: string;
  inicio: number; fim: number; cor: string; texto: string;
  antes: string; depois: string; nota: string; atualizado: string;
};

export const CORES: Record<string, { nome: string; fundo: string; borda: string }> = {
  amarelo:  { nome: "Amarelo · importante", fundo: "rgba(250,204,21,.55)",  borda: "#ca8a04" },
  verde:    { nome: "Verde · entendi",      fundo: "rgba(74,222,128,.50)",  borda: "#16a34a" },
  rosa:     { nome: "Rosa",                 fundo: "rgba(244,114,182,.50)", borda: "#db2777" },
  azul:     { nome: "Azul · conceito",      fundo: "rgba(96,165,250,.50)",  borda: "#2563eb" },
  laranja:  { nome: "Laranja · atenção",    fundo: "rgba(251,146,60,.55)",  borda: "#ea580c" },
  roxo:     { nome: "Roxo · prazo/número",  fundo: "rgba(192,132,252,.50)", borda: "#9333ea" },
  vermelho: { nome: "Vermelho · pegadinha", fundo: "rgba(248,113,113,.50)", borda: "#dc2626" },
  turquesa: { nome: "Turquesa",             fundo: "rgba(45,212,191,.50)",  borda: "#0d9488" },
};

const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const CHAVE_V2 = "bancoiq_destaques_v2";
const agora = () => new Date().toISOString();
const novoId = () => { try { return crypto.randomUUID().replace(/-/g, ""); } catch { return Math.random().toString(36).slice(2) + Date.now().toString(36); } };
function hash(s: string) { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0; return h.toString(36); }
function alunoId() {
  try {
    let id = localStorage.getItem("bancoiq_aluno");
    if (!id || !/^[A-Za-z0-9_-]{8,64}$/.test(id)) { id = novoId(); localStorage.setItem("bancoiq_aluno", id); }
    return id;
  } catch { return "visitante"; }
}
function identidade() {
  try {
    const token = localStorage.getItem("bancoiq_token") || "";
    if (token) { const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "{}"); return `conta:${u.id || "?"}`; }
  } catch {}
  return `aluno:${alunoId()}`;
}
function cabecalhos(): Record<string, string> {
  try { const t = localStorage.getItem("bancoiq_token"); if (t) return { Authorization: `Bearer ${t}` }; } catch {}
  return {};
}
const urlSync = () => `${API}/destaques?aluno=${alunoId()}`;

/* ---------------- loja local-first ---------------- */
let itens = new Map<string, Hl>();
let sujos = new Set<string>();
let removidos = new Set<string>();
let historico: Hl[][] = [];
let identidadeAtual = "";
let carregado = false;
let sincronizando = false;
let timerSync: ReturnType<typeof setTimeout> | null = null;
const ouvintes = new Set<() => void>();
const avisar = () => ouvintes.forEach(f => f());
function usarVersao() {
  const [, setV] = useState(0);
  useEffect(() => { const f = () => setV(v => v + 1); ouvintes.add(f); garantirCarga(); return () => { ouvintes.delete(f); }; }, []);
}
function salvarLocal() {
  try {
    localStorage.setItem(CHAVE_V2, JSON.stringify({
      itens: [...itens.values()], sujos: [...sujos], removidos: [...removidos], identidade: identidadeAtual,
    }));
  } catch {}
}
function migrarLegado() {
  // formato antigo: bancoiq_destaques_<aluno> = { scope: [{start,end,color,text}] }
  try {
    for (const chave of [`bancoiq_destaques_${alunoId()}`, "bancoiq_destaques_visitante"]) {
      const bruto = localStorage.getItem(chave); if (!bruto) continue;
      const antigo = JSON.parse(bruto) as Record<string, { start: number; end: number; color: string; text: string }[]>;
      for (const [scope, lista] of Object.entries(antigo || {})) {
        for (const h of lista || []) {
          const id = `leg-${hash(`${scope}|${h.start}|${h.end}|${h.text}`)}`;
          if (!itens.has(id)) {
            itens.set(id, { id, grupo: id, scope, rotulo: "", inicio: h.start, fim: h.end,
              cor: CORES[h.color] ? h.color : "amarelo", texto: h.text, antes: "", depois: "",
              nota: "", atualizado: agora() });
            sujos.add(id);
          }
        }
      }
    }
  } catch {}
}
function garantirCarga() {
  if (carregado || typeof window === "undefined") return;
  carregado = true;
  identidadeAtual = identidade();
  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE_V2) || "null");
    if (salvo) {
      const identSalva = salvo.identidade || "";
      if (identSalva.startsWith("conta:") && identidadeAtual.startsWith("conta:") && identSalva !== identidadeAtual) {
        // outra conta neste aparelho: os destaques dela estão seguros no servidor;
        // não mistura nem empurra os da conta anterior para esta.
        itens = new Map(); sujos = new Set(); removidos = new Set();
      } else {
        itens = new Map((salvo.itens || []).map((h: Hl) => [h.id, h]));
        sujos = new Set(salvo.sujos || []);
        removidos = new Set(salvo.removidos || []);
        if (identSalva !== identidadeAtual) itens.forEach(h => sujos.add(h.id)); // visitante -> conta: migra
      }
    }
  } catch {}
  migrarLegado();
  salvarLocal(); avisar();
  void puxarServidor();
  window.addEventListener("online", () => { void puxarServidor(); });
}
async function puxarServidor() {
  try {
    const r = await fetch(urlSync(), { headers: cabecalhos() });
    if (!r.ok) return;
    const j = await r.json();
    for (const s of j.itens || []) {
      if (removidos.has(s.client_id)) continue;
      const local = itens.get(s.client_id);
      if (!local || (!sujos.has(s.client_id) && s.atualizado_em > local.atualizado)) {
        itens.set(s.client_id, { id: s.client_id, grupo: s.grupo || s.client_id, scope: s.scope,
          rotulo: s.rotulo || "", inicio: s.inicio, fim: s.fim, cor: CORES[s.cor] ? s.cor : "amarelo",
          texto: s.texto, antes: s.contexto_antes || "", depois: s.contexto_depois || "",
          nota: s.nota || "", atualizado: s.atualizado_em });
      }
    }
    salvarLocal(); avisar();
  } catch {}
  agendarSync();
}
function agendarSync() {
  if (timerSync) clearTimeout(timerSync);
  timerSync = setTimeout(() => { void empurrarServidor(); }, 700);
}
async function empurrarServidor() {
  if (sincronizando || (!sujos.size && !removidos.size)) return;
  sincronizando = true;
  const enviarItens = [...sujos].map(id => itens.get(id)).filter(Boolean) as Hl[];
  const enviarRemovidos = [...removidos];
  try {
    const r = await fetch(`${API}/destaques/sincronizar?aluno=${alunoId()}`, {
      method: "PUT", headers: { "Content-Type": "application/json", ...cabecalhos() },
      body: JSON.stringify({
        itens: enviarItens.map(h => ({ client_id: h.id, grupo: h.grupo, scope: h.scope, rotulo: h.rotulo,
          inicio: h.inicio, fim: h.fim, cor: h.cor, texto: h.texto, contexto_antes: h.antes,
          contexto_depois: h.depois, nota: h.nota, atualizado_em: h.atualizado })),
        removidos: enviarRemovidos,
      }),
    });
    if (r.ok) {
      enviarItens.forEach(h => { if (itens.get(h.id)?.atualizado === h.atualizado) sujos.delete(h.id); });
      enviarRemovidos.forEach(id => removidos.delete(id));
      salvarLocal();
    }
  } catch { /* fica sujo; tenta de novo ao voltar a internet / próxima ação */ }
  sincronizando = false;
  if (sujos.size || removidos.size) agendarSync();
}
function aplicarMudanca(novos: Hl[], idsRemover: string[]) {
  historico.push([...itens.values()].map(h => ({ ...h })));
  if (historico.length > 30) historico.shift();
  for (const id of idsRemover) { if (itens.delete(id)) { sujos.delete(id); removidos.add(id); } }
  for (const h of novos) { itens.set(h.id, h); sujos.add(h.id); removidos.delete(h.id); }
  salvarLocal(); avisar(); agendarSync();
}
function desfazer() {
  const anterior = historico.pop(); if (!anterior) return;
  const idsAnteriores = new Set(anterior.map(h => h.id));
  itens.forEach(h => { if (!idsAnteriores.has(h.id)) removidos.add(h.id); });
  itens = new Map(anterior.map(h => [h.id, h]));
  itens.forEach(h => { sujos.add(h.id); removidos.delete(h.id); });
  salvarLocal(); avisar(); agendarSync();
}

/* ---------------- seleção (inclusive multilinha) ---------------- */
type Segmento = { scope: string; rotulo: string; inicio: number; fim: number; texto: string; antes: string; depois: string };
const registro = new Map<HTMLElement, { scope: string; text: string; rotulo: string }>();
let barra: { segmentos: Segmento[]; grupoExistente?: string; top: number; left: number; abaixo: boolean } | null = null;
let listenersInstalados = false;

function offsetNoElemento(el: HTMLElement, node: Node, off: number) {
  let total = 0; const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  let n: Node | null;
  while ((n = walker.nextNode())) { if (n === node) return total + off; total += n.textContent?.length || 0; }
  return total;
}
function capturarSelecao() {
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed || !sel.anchorNode || !sel.focusNode) return;
  const range = sel.getRangeAt(0);
  const segmentos: Segmento[] = [];
  registro.forEach((info, el) => {
    if (!el.isConnected) { registro.delete(el); return; }
    // comparePoint: -1 = ponto antes da seleção, 0 = dentro, 1 = depois
    if (range.comparePoint(el, 0) === 1 || range.comparePoint(el, el.childNodes.length) === -1) return;
    // início/fim do range já vêm ordenados, mesmo selecionando de trás pra frente
    let inicio = el.contains(range.startContainer)
      ? offsetNoElemento(el, range.startContainer, range.startOffset) : 0;
    let fim = el.contains(range.endContainer)
      ? offsetNoElemento(el, range.endContainer, range.endOffset) : info.text.length;
    while (inicio < fim && /\s/.test(info.text[inicio])) inicio++;
    while (fim > inicio && /\s/.test(info.text[fim - 1])) fim--;
    if (fim - inicio >= 1) segmentos.push({ scope: info.scope, rotulo: info.rotulo, inicio, fim,
      texto: info.text.slice(inicio, fim),
      antes: info.text.slice(Math.max(0, inicio - 40), inicio),
      depois: info.text.slice(fim, fim + 40) });
  });
  if (!segmentos.length || segmentos.reduce((s, x) => s + x.texto.length, 0) < 2) return;
  // selecionar texto numa alternativa NUNCA marca a resposta: engole o clique desta seleção
  const suprimir = (e: Event) => {
    if ((e.target as HTMLElement)?.closest?.("[data-marcador-ui]")) return; // clique na barra vale
    e.stopPropagation(); e.preventDefault();
  };
  document.addEventListener("click", suprimir, { capture: true, once: true });
  setTimeout(() => document.removeEventListener("click", suprimir, { capture: true }), 400);
  const r = range.getBoundingClientRect();
  const abaixo = r.top < 150;
  barra = { segmentos, top: abaixo ? r.bottom + 10 : r.top - 10, left: Math.min(Math.max(8, r.left), Math.max(8, window.innerWidth - 340)), abaixo };
  avisar();
}
function instalarListeners() {
  if (listenersInstalados || typeof window === "undefined") return;
  listenersInstalados = true;
  const talvez = (e: Event) => {
    if ((e.target as HTMLElement)?.closest?.("[data-marcador-ui]")) return;
    setTimeout(capturarSelecao, 30);
  };
  document.addEventListener("mouseup", talvez);
  document.addEventListener("touchend", talvez);
  document.addEventListener("keyup", e => { if (e.shiftKey) talvez(e); });
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" &&
        !/INPUT|TEXTAREA/.test((e.target as HTMLElement)?.tagName || "")) { e.preventDefault(); desfazer(); }
    if (e.key === "Escape" && barra) { barra = null; avisar(); }
  });
  document.addEventListener("mousedown", e => {
    if (barra && !(e.target as HTMLElement)?.closest?.("[data-marcador-ui]")) { barra = null; avisar(); }
  });
}

/* aplicar cor sobre segmentos, recortando destaques sobrepostos sem corromper */
function aplicarCor(segmentos: Segmento[], cor: string, nota: string, grupoExistente?: string) {
  const grupo = grupoExistente || novoId();
  const novos: Hl[] = []; const remover: string[] = [];
  for (const seg of segmentos) {
    itens.forEach(h => {
      if (h.scope !== seg.scope || h.fim <= seg.inicio || h.inicio >= seg.fim) return;
      remover.push(h.id);
      if (h.inicio < seg.inicio) novos.push({ ...h, id: novoId(), fim: seg.inicio,
        texto: h.texto.slice(0, seg.inicio - h.inicio), atualizado: agora() });
      if (h.fim > seg.fim) novos.push({ ...h, id: novoId(), inicio: seg.fim,
        texto: h.texto.slice(seg.fim - h.inicio), atualizado: agora() });
    });
    novos.push({ id: novoId(), grupo, scope: seg.scope, rotulo: seg.rotulo, inicio: seg.inicio,
      fim: seg.fim, cor, texto: seg.texto, antes: seg.antes, depois: seg.depois, nota, atualizado: agora() });
  }
  aplicarMudanca(novos, remover);
}
function removerGrupo(grupo: string) {
  aplicarMudanca([], [...itens.values()].filter(h => h.grupo === grupo).map(h => h.id));
}
function trocarCorGrupo(grupo: string, cor: string) {
  aplicarMudanca([...itens.values()].filter(h => h.grupo === grupo)
    .map(h => ({ ...h, cor, atualizado: agora() })), []);
}
function salvarNotaGrupo(grupo: string, nota: string) {
  aplicarMudanca([...itens.values()].filter(h => h.grupo === grupo)
    .map(h => ({ ...h, nota, atualizado: agora() })), []);
}

/* âncora robusta: se o texto mudou de posição, relocaliza por texto+contexto */
function posicaoEfetiva(h: Hl, text: string): { inicio: number; fim: number } | null {
  if (text.slice(h.inicio, h.fim) === h.texto) return { inicio: h.inicio, fim: h.fim };
  let melhor = -1, melhorNota = -1, idx = text.indexOf(h.texto);
  while (idx >= 0) {
    let nota = -Math.abs(idx - h.inicio) / 10000;
    if (h.antes && text.slice(Math.max(0, idx - h.antes.length), idx) === h.antes) nota += 2;
    if (h.depois && text.slice(idx + h.texto.length, idx + h.texto.length + h.depois.length) === h.depois) nota += 2;
    if (nota > melhorNota) { melhorNota = nota; melhor = idx; }
    idx = text.indexOf(h.texto, idx + 1);
  }
  return melhor >= 0 ? { inicio: melhor, fim: melhor + h.texto.length } : null;
}

/** Texto com marcador. Selecione um trecho e escolha a cor. */
export default function TextoDestaque({ scope, text, rotulo = "" }: { scope: string; text: string; rotulo?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  usarVersao();
  useEffect(() => {
    instalarListeners(); garantirCarga();
    const el = ref.current; if (!el) return;
    registro.set(el, { scope, text, rotulo });
    return () => { registro.delete(el); };
  }, [scope, text, rotulo]);

  const meus = [...itens.values()].filter(h => h.scope === scope)
    .map(h => ({ h, pos: posicaoEfetiva(h, text) })).filter(x => x.pos)
    .sort((a, b) => a.pos!.inicio - b.pos!.inicio);
  const segmentos: React.ReactNode[] = []; let pos = 0;
  for (const { h, pos: p } of meus) {
    if (p!.inicio < pos) continue; // sobreposição residual: primeiro vence, nada corrompe
    if (p!.inicio > pos) segmentos.push(text.slice(pos, p!.inicio));
    const c = CORES[h.cor] || CORES.amarelo;
    segmentos.push(<mark key={h.id} data-destaque-id={h.id} data-grupo={h.grupo}
      title={h.nota ? `Nota: ${h.nota}` : "Toque para trocar a cor, anotar ou remover"}
      onClick={e => { e.stopPropagation(); e.preventDefault();
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        const abaixo = r.top < 150;
        barra = { segmentos: [{ scope, rotulo, inicio: p!.inicio, fim: p!.fim, texto: h.texto, antes: h.antes, depois: h.depois }],
          grupoExistente: h.grupo, top: abaixo ? r.bottom + 10 : r.top - 10,
          left: Math.min(Math.max(8, r.left), Math.max(8, window.innerWidth - 340)), abaixo };
        avisar(); }}
      style={{ background: c.fundo, color: "inherit", borderRadius: 3, padding: "0 1px",
        borderBottom: `2px solid ${c.borda}`, cursor: "pointer" }}>{text.slice(p!.inicio, p!.fim)}</mark>);
    pos = p!.fim;
  }
  if (pos < text.length) segmentos.push(text.slice(pos));
  return <span ref={ref}>{segmentos}</span>;
}

/** Barra flutuante do marcador. Monte uma vez na página. */
export function FerramentaDestaque() {
  usarVersao();
  const [notaAberta, setNotaAberta] = useState(false);
  const [nota, setNota] = useState("");
  useEffect(() => { instalarListeners(); garantirCarga(); }, []);
  useEffect(() => {
    if (!barra) { setNotaAberta(false); return; }
    const grupo = barra.grupoExistente;
    setNota(grupo ? ([...itens.values()].find(h => h.grupo === grupo)?.nota || "") : "");
    setNotaAberta(false);
  }, [barra?.grupoExistente, barra?.segmentos]);
  if (!barra) return null;
  const b = barra;
  const fechar = () => { barra = null; try { window.getSelection()?.removeAllRanges(); } catch {} avisar(); };
  const corAtual = b.grupoExistente ? [...itens.values()].find(h => h.grupo === b.grupoExistente)?.cor : undefined;
  return <div data-marcador-ui role="toolbar" aria-label="Marcador de texto"
    onMouseDown={e => e.stopPropagation()} onTouchEnd={e => e.stopPropagation()}
    style={{ position: "fixed", top: b.top, left: b.left, zIndex: 80,
      transform: b.abaixo ? "none" : "translateY(-100%)", maxWidth: "calc(100vw - 16px)" }}
    className="rounded-2xl border border-slate-300 bg-white p-2 shadow-xl">
    <div className="flex flex-wrap items-center gap-1.5">
      {Object.entries(CORES).map(([cor, info]) => <button key={cor} type="button"
        aria-label={`Destacar em ${info.nome}`} title={info.nome}
        onClick={() => { if (b.grupoExistente) trocarCorGrupo(b.grupoExistente, cor);
          else aplicarCor(b.segmentos, cor, nota); fechar(); }}
        className={`h-10 w-10 rounded-full border-2 ${corAtual === cor ? "border-slate-900" : "border-black/20"}`}
        style={{ background: info.fundo }} />)}
    </div>
    <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
      <button type="button" onClick={() => setNotaAberta(v => !v)}
        className="min-h-[40px] rounded-full px-3 text-sm font-bold text-slate-700 hover:bg-slate-100">
        {nota ? "✎ Nota" : "+ Nota"}</button>
      {b.grupoExistente && <button type="button" aria-label="Remover destaque"
        onClick={() => { removerGrupo(b.grupoExistente!); fechar(); }}
        className="min-h-[40px] rounded-full px-3 text-sm font-bold text-red-600 hover:bg-red-50">Remover</button>}
      {historico.length > 0 && <button type="button" aria-label="Desfazer última ação do marcador"
        onClick={() => { desfazer(); fechar(); }}
        className="min-h-[40px] rounded-full px-3 text-sm font-bold text-slate-700 hover:bg-slate-100">↩ Desfazer</button>}
      <button type="button" aria-label="Fechar marcador" onClick={fechar}
        className="min-h-[40px] rounded-full px-3 text-sm font-bold text-slate-500 hover:bg-slate-100">✕</button>
    </div>
    {notaAberta && <div className="mt-1.5">
      <textarea value={nota} onChange={e => setNota(e.target.value)} rows={2} autoFocus
        placeholder="Sua nota sobre este trecho…" aria-label="Nota do destaque"
        className="w-full min-w-[260px] rounded-xl border border-slate-300 p-2 text-sm text-slate-800 outline-none focus:border-blue-400" />
      <div className="mt-1 flex gap-1.5">
        <button type="button" className="min-h-[40px] flex-1 rounded-full bg-blue-600 px-3 text-sm font-bold text-white"
          onClick={() => { if (b.grupoExistente) { salvarNotaGrupo(b.grupoExistente, nota.trim()); fechar(); }
            else setNotaAberta(false); }}>
          {b.grupoExistente ? "Salvar nota" : "Guardar nota e escolher a cor"}</button>
        {nota && <button type="button" className="min-h-[40px] rounded-full px-3 text-sm font-bold text-red-600 hover:bg-red-50"
          onClick={() => { setNota(""); if (b.grupoExistente) { salvarNotaGrupo(b.grupoExistente, ""); fechar(); } }}>Apagar nota</button>}
      </div>
    </div>}
  </div>;
}

/** Painel de destaques: busca, filtro por cor, ir ao trecho, nota, remover. */
export function PainelDestaques({ prefixo = "", titulo = "Meus destaques", onIr }:
  { prefixo?: string; titulo?: string; onIr?: (h: Hl) => void }) {
  usarVersao();
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const [corFiltro, setCorFiltro] = useState("");
  const [editandoNota, setEditandoNota] = useState<string | null>(null);
  const [notaTxt, setNotaTxt] = useState("");
  const grupos = new Map<string, Hl[]>();
  [...itens.values()].filter(h => h.scope.startsWith(prefixo))
    .sort((a, b) => a.scope.localeCompare(b.scope) || a.inicio - b.inicio)
    .forEach(h => { const g = grupos.get(h.grupo) || []; g.push(h); grupos.set(h.grupo, g); });
  const lista = [...grupos.entries()].map(([grupo, segs]) => ({ grupo, segs, cor: segs[0].cor,
    texto: segs.map(s => s.texto).join(" … "), nota: segs.find(s => s.nota)?.nota || "",
    rotulo: segs.find(s => s.rotulo)?.rotulo || "" }))
    .filter(x => (!corFiltro || x.cor === corFiltro) &&
      (!busca.trim() || (x.texto + " " + x.nota + " " + x.rotulo).toLowerCase().includes(busca.trim().toLowerCase())));
  const ir = (segs: Hl[]) => {
    if (onIr) { onIr(segs[0]); return; }
    document.querySelector(`[data-destaque-id="${segs[0].id}"]`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  return <div data-marcador-ui className="mt-3 rounded-2xl border border-slate-200 bg-white">
    <button type="button" onClick={() => setAberto(v => !v)} aria-expanded={aberto}
      className="flex min-h-[48px] w-full items-center gap-2 px-4 text-left text-sm font-bold text-slate-800">
      <span aria-hidden>🖍</span> {titulo} ({grupos.size})
      <span className="ml-auto text-slate-400">{aberto ? "▲" : "▼"}</span>
    </button>
    {aberto && <div className="border-t border-slate-100 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <input value={busca} onChange={e => setBusca(e.target.value)} placeholder="Buscar nos destaques…"
          aria-label="Buscar nos destaques"
          className="min-h-[44px] min-w-[180px] flex-1 rounded-xl border border-slate-300 px-3 text-sm text-slate-800 outline-none focus:border-blue-400" />
        {historico.length > 0 && <button type="button" onClick={desfazer}
          className="min-h-[44px] rounded-xl border border-slate-300 px-3 text-sm font-bold text-slate-700">↩ Desfazer</button>}
      </div>
      <div className="mt-2 flex flex-wrap gap-1.5" role="group" aria-label="Filtrar por cor">
        <button type="button" onClick={() => setCorFiltro("")}
          className={`min-h-[36px] rounded-full px-3 text-xs font-bold ${!corFiltro ? "bg-slate-900 text-white" : "border border-slate-300 text-slate-600"}`}>Todas</button>
        {Object.entries(CORES).map(([cor, info]) => <button key={cor} type="button" title={info.nome}
          aria-label={`Filtrar ${info.nome}`} onClick={() => setCorFiltro(corFiltro === cor ? "" : cor)}
          className={`h-9 w-9 rounded-full border-2 ${corFiltro === cor ? "border-slate-900" : "border-black/20"}`}
          style={{ background: info.fundo }} />)}
      </div>
      {lista.length === 0 ? <p className="mt-3 text-sm text-slate-500">
        {grupos.size === 0 ? "Nenhum destaque ainda. Selecione um trecho do texto e escolha a cor." : "Nenhum destaque com esse filtro."}</p> :
        <ul className="mt-2 max-h-[380px] divide-y divide-slate-100 overflow-y-auto">
          {lista.map(x => <li key={x.grupo} className="py-2.5">
            <div className="flex items-start gap-2">
              <span aria-hidden className="mt-1 h-4 w-4 shrink-0 rounded"
                style={{ background: (CORES[x.cor] || CORES.amarelo).fundo, borderBottom: `2px solid ${(CORES[x.cor] || CORES.amarelo).borda}` }} />
              <div className="min-w-0 flex-1">
                {x.rotulo && <div className="text-[11px] font-bold uppercase tracking-wide text-blue-600">{x.rotulo}</div>}
                <div className="text-sm leading-5 text-slate-800">{x.texto}</div>
                {x.nota && editandoNota !== x.grupo && <div className="mt-1 rounded-lg bg-amber-50 px-2 py-1 text-xs text-amber-900">✎ {x.nota}</div>}
                {editandoNota === x.grupo && <div className="mt-1">
                  <textarea value={notaTxt} onChange={e => setNotaTxt(e.target.value)} rows={2} autoFocus
                    aria-label="Editar nota" className="w-full rounded-xl border border-slate-300 p-2 text-sm text-slate-800 outline-none" />
                  <div className="mt-1 flex gap-1.5">
                    <button type="button" className="min-h-[40px] rounded-full bg-blue-600 px-3 text-sm font-bold text-white"
                      onClick={() => { salvarNotaGrupo(x.grupo, notaTxt.trim()); setEditandoNota(null); }}>Salvar nota</button>
                    <button type="button" className="min-h-[40px] rounded-full px-3 text-sm font-bold text-slate-500"
                      onClick={() => setEditandoNota(null)}>Cancelar</button>
                  </div></div>}
                <div className="mt-1 flex flex-wrap gap-1">
                  <button type="button" onClick={() => ir(x.segs)}
                    className="min-h-[36px] rounded-full px-2.5 text-xs font-bold text-blue-700 hover:bg-blue-50">Ir ao trecho</button>
                  <button type="button" onClick={() => { setEditandoNota(x.grupo); setNotaTxt(x.nota); }}
                    className="min-h-[36px] rounded-full px-2.5 text-xs font-bold text-slate-600 hover:bg-slate-100">{x.nota ? "Editar nota" : "+ Nota"}</button>
                  <button type="button" onClick={() => removerGrupo(x.grupo)}
                    className="min-h-[36px] rounded-full px-2.5 text-xs font-bold text-red-600 hover:bg-red-50">Remover</button>
                </div>
              </div>
            </div>
          </li>)}
        </ul>}
      <p className="mt-2 text-[11px] text-slate-400">Destaques salvam neste aparelho e sincronizam com a sua conta quando você está logado.</p>
    </div>}
  </div>;
}
