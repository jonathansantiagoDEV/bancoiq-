"use client";
import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { snapLinha, apagarDoTraco, apagarDoTracoCaminho, caminhoSuave, type TracoCaptura } from "../lib/bussola";
import { Hand, MousePointer2, Highlighter, Paintbrush, Underline, Strikethrough, Waves, ChevronDown, ChevronUp,
  StickyNote, SquareDashed, MessageSquare, Pencil, Eraser, Square, Search,
  Undo2, Redo2, Copy, X, MessageSquareText, Palette, Check, Trash2, Plus, ListChecks, Crosshair, Layers } from "lucide-react";

/* Marcador de texto completo (padrão extensão tipo Zettamaker) + barra
   "Comentários" estilo Foxit (faixa recolhível, sem poluir a tela):
   - selecionar trecho (inclusive atravessando linhas/parágrafos/alternativas)
   - 8 cores nomeadas, trocar cor, remover, desfazer (botão e Ctrl+Z)
   - tipos de texto: destaque, sublinhado, tachado, sublinhado ondulado
   - tipos sobre a página: nota (pino), caixa de texto, balão de comentário,
     desenho/lápis livre, destacar área (retângulo)
   - mão (rolar sem selecionar), apagador, pesquisar & destacar tudo
   - nota curta ligada ao destaque; painel com busca, filtro e "ir ao trecho"
   - local-first: salva no aparelho na hora e sincroniza com a conta
     (logado aparece em outro aparelho; visitante migra ao entrar)
   - âncora por texto + contexto; anotação espacial ancorada na linha/bloco */

export type TipoAnotacao = "destaque" | "sublinhado" | "tachado" | "ondulado"
  | "nota" | "caixa" | "balao" | "desenho" | "area";
export const TIPOS_TEXTO: TipoAnotacao[] = ["destaque", "sublinhado", "tachado", "ondulado"];
export const ROTULO_TIPO: Record<string, string> = {
  destaque: "Destaque", sublinhado: "Sublinhado", tachado: "Tachado",
  ondulado: "Ondulado", nota: "Nota", caixa: "Caixa de texto",
  balao: "Balão de comentário", desenho: "Desenho", area: "Área destacada",
};

export type Hl = {
  id: string; grupo: string; scope: string; rotulo: string;
  inicio: number; fim: number; cor: string; texto: string;
  antes: string; depois: string; nota: string; atualizado: string;
  tipo: TipoAnotacao; dados: string; // JSON livre (geometria espacial)
};
const normalizar = (h: Hl): Hl => ({ ...h,
  tipo: (ROTULO_TIPO[h.tipo] ? h.tipo : "destaque") as TipoAnotacao, dados: h.dados || "" });

export const CORES: Record<string, { nome: string; fundo: string; borda: string; solido: string }> = {
  amarelo:  { nome: "Amarelo · geral", fundo: "rgba(250,204,21,.55)",  borda: "#ca8a04", solido: "#eab308" },
  verde:    { nome: "Verde · prazo/requisito",      fundo: "rgba(74,222,128,.50)",  borda: "#16a34a", solido: "#22c55e" },
  rosa:     { nome: "Rosa · nota pessoal",                 fundo: "rgba(244,114,182,.50)", borda: "#db2777", solido: "#ec4899" },
  azul:     { nome: "Azul · conceito",      fundo: "rgba(96,165,250,.50)",  borda: "#2563eb", solido: "#3b82f6" },
  laranja:  { nome: "Laranja · atenção",    fundo: "rgba(251,146,60,.55)",  borda: "#ea580c", solido: "#f97316" },
  roxo:     { nome: "Roxo · jurisprudência",  fundo: "rgba(192,132,252,.50)", borda: "#9333ea", solido: "#a855f7" },
  vermelho: { nome: "Vermelho · exceção/atenção", fundo: "rgba(248,113,113,.50)", borda: "#dc2626", solido: "#ef4444" },
  turquesa: { nome: "Turquesa · livre",             fundo: "rgba(45,212,191,.50)",  borda: "#0d9488", solido: "#14b8a6" },
};
/* Ciclo 47 (Jon 30/12): paleta semantica fixa da Lei seca —
   amarelo geral, verde prazo/requisito, azul conceito,
   vermelho excecao/atencao, roxo jurisprudencia, laranja
   atencao. Cor customizada so atras do + discreto. */
export const PALETA_SEMANTICA = ["amarelo", "verde", "azul", "vermelho", "roxo", "laranja"];
export const corValida = (c: string) => !!CORES[c] || /^#[0-9a-f]{6}$/i.test(c || "");
export function infoCor(c: string) {
  if (CORES[c]) return CORES[c];
  if (/^#[0-9a-f]{6}$/i.test(c || "")) {
    const n = parseInt(c.slice(1), 16);
    return { nome: `Personalizada ${c}`, fundo: `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},.5)`, borda: c, solido: c };
  }
  return CORES.amarelo;
}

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
let historicoRefazer: Hl[][] = []; // ciclo 47: Ctrl+Y
let identidadeAtual = "";
let carregado = false;
let sincronizando = false;
let timerSync: ReturnType<typeof setTimeout> | null = null;
/* Ciclo 46 fluidez: ouvintes com filtro de escopo — mudanca da
   borracha avisa so quem mostra aquele escopo/base (lei), nao
   todos os TextoDestaque da pagina a cada flush */
const ouvintes = new Set<{ f: () => void; filtro?: string }>();
const avisar = () => ouvintes.forEach(o => o.f());
const escopoCasa = (filtro: string, escopo: string) => {
  if (filtro === escopo || escopo.startsWith(filtro) || filtro.startsWith(escopo)) return true;
  const base = (x: string) => x.split(":").slice(0, -1).join(":");
  const bf = base(filtro), be = base(escopo);
  return !!bf && bf === be;
};
const avisarEscopos = (escopos: string[]) => {
  if (!escopos.length) { avisar(); return; }
  ouvintes.forEach(o => {
    if (!o.filtro || escopos.some(e => escopoCasa(o.filtro!, e))) o.f();
  });
};
function usarVersao(filtro?: string) {
  const [v, setV] = useState(0);
  useEffect(() => { const o = { f: () => setV(v => v + 1), filtro };
    ouvintes.add(o); garantirCarga(); return () => { ouvintes.delete(o); }; }, [filtro]);
  return v;
}
function salvarLocal() {
  try {
    localStorage.setItem(CHAVE_V2, JSON.stringify({
      itens: [...itens.values()], sujos: [...sujos], removidos: [...removidos], identidade: identidadeAtual,
      // S-218 (Jon 08:42): historico do Desfazer persiste — antes ele
      // vivia so na memoria e recarregar a pagina matava o Desfazer
      historico: historico.slice(-10),
      historicoRefazer: historicoRefazer.slice(-10),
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
              cor: corValida(h.color) ? h.color : "amarelo", texto: h.text, antes: "", depois: "",
              nota: "", atualizado: agora(), tipo: "destaque", dados: "" });
            sujos.add(id);
          }
        }
      }
    }
  } catch {}
}
function carregarParaIdentidade(novaIdentidade: string, migrarVisitante: boolean) {
  identidadeAtual = novaIdentidade;
  itens = new Map(); sujos = new Set(); removidos = new Set(); historico = []; historicoRefazer = [];
  try {
    const salvo = JSON.parse(localStorage.getItem(CHAVE_V2) || "null");
    if (salvo) {
      const identSalva = salvo.identidade || "";
      const mesmaOuVisitante = identSalva === identidadeAtual
        || (migrarVisitante && !identSalva.startsWith("conta:"));
      if (mesmaOuVisitante) {
        itens = new Map((salvo.itens || []).map((h: Hl) => [h.id, normalizar(h)]));
        sujos = new Set(salvo.sujos || []);
        removidos = new Set(salvo.removidos || []);
        historico = Array.isArray(salvo.historico)
          ? salvo.historico.filter(Array.isArray).slice(-10)
              .map((snap: Hl[]) => snap.map(normalizar)) : [];
        historicoRefazer = Array.isArray(salvo.historicoRefazer)
          ? salvo.historicoRefazer.filter(Array.isArray).slice(-10)
              .map((snap: Hl[]) => snap.map(normalizar)) : [];
        if (identSalva !== identidadeAtual) itens.forEach(h => sujos.add(h.id)); // visitante -> conta: migra
      }
      // outra conta (ou conta -> visitante): os destaques dela estão
      // seguros no servidor; não mostra nem empurra os dela aqui.
    }
  } catch {}
  if (migrarVisitante) migrarLegado();
  salvarLocal(); avisar();
}
/* Troca de login/logout sem reload: a loja global precisa trocar de
   identidade junto, senão grifo da conta anterior continua visível
   e é empurrado com o token novo (F-G06). */
function conferirIdentidade() {
  if (!carregado || typeof window === "undefined") return;
  const agoraId = identidade();
  if (agoraId === identidadeAtual) return;
  if (timerSync) { clearTimeout(timerSync); timerSync = null; }
  const migrarVisitante = !identidadeAtual.startsWith("conta:")
    && agoraId.startsWith("conta:");
  carregarParaIdentidade(agoraId, migrarVisitante);
  void puxarServidor();
}
function garantirCarga() {
  if (typeof window === "undefined") return;
  if (carregado) { conferirIdentidade(); return; }
  carregado = true;
  carregarParaIdentidade(identidade(), true);
  void puxarServidor();
  window.addEventListener("online", () => { conferirIdentidade(); void puxarServidor(); });
  // Tela já montada na troca de conta: confere a identidade de tempos
  // em tempos (leitura local barata) e troca a loja junto.
  window.setInterval(conferirIdentidade, 1500);
}
async function puxarServidor() {
  const identidadePedido = identidadeAtual;
  try {
    const r = await fetch(urlSync(), { headers: cabecalhos() });
    if (!r.ok || identidadeAtual !== identidadePedido) return;
    const j = await r.json();
    if (identidadeAtual !== identidadePedido) return;
    for (const s of j.itens || []) {
      if (removidos.has(s.client_id)) continue;
      const local = itens.get(s.client_id);
      if (!local || (!sujos.has(s.client_id) && s.atualizado_em > local.atualizado)) {
        itens.set(s.client_id, { id: s.client_id, grupo: s.grupo || s.client_id, scope: s.scope,
          rotulo: s.rotulo || "", inicio: s.inicio, fim: s.fim, cor: corValida(s.cor) ? s.cor : "amarelo",
          texto: s.texto, antes: s.contexto_antes || "", depois: s.contexto_depois || "",
          nota: s.nota || "", atualizado: s.atualizado_em,
          tipo: ROTULO_TIPO[s.tipo] ? s.tipo : "destaque", dados: s.dados || "" });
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
  conferirIdentidade();
  if (sincronizando || (!sujos.size && !removidos.size)) return;
  sincronizando = true;
  const identidadePedido = identidadeAtual;
  const enviarItens = [...sujos].map(id => itens.get(id)).filter(Boolean) as Hl[];
  const enviarRemovidos = [...removidos];
  try {
    const r = await fetch(`${API}/destaques/sincronizar?aluno=${alunoId()}`, {
      method: "PUT", headers: { "Content-Type": "application/json", ...cabecalhos() },
      body: JSON.stringify({
        itens: enviarItens.map(h => ({ client_id: h.id, grupo: h.grupo, scope: h.scope, rotulo: h.rotulo,
          inicio: h.inicio, fim: h.fim, cor: h.cor, texto: h.texto, contexto_antes: h.antes,
          contexto_depois: h.depois, nota: h.nota, tipo: h.tipo || "destaque",
          dados: h.dados || "", atualizado_em: h.atualizado })),
        removidos: enviarRemovidos,
      }),
    });
    if (r.ok && identidadeAtual === identidadePedido) {
      enviarItens.forEach(h => { if (itens.get(h.id)?.atualizado === h.atualizado) sujos.delete(h.id); });
      enviarRemovidos.forEach(id => removidos.delete(id));
      salvarLocal();
    }
  } catch { /* fica sujo; tenta de novo ao voltar a internet / próxima ação */ }
  sincronizando = false;
  if (sujos.size || removidos.size) agendarSync();
}
let ultimoSnapshotBorracha = 0;
function persistirAgora() { salvarLocal(); agendarSync(); }
function aplicarMudanca(novos: Hl[], idsRemover: string[], coalescer = false,
  opts?: { adiarPersistencia?: boolean; preservarRefazer?: boolean; semSnapshot?: boolean }) {
  conferirIdentidade();
  // arrasto da borracha gera dezenas de mudancas: um snapshot so,
  // senao o Desfazer volta um pedacinho por clique e parece quebrado
  const agoraMs = Date.now();
  /* ciclo 45: snapshot 1x por gesto da borracha (reset no
     pointerdown/clique) — antes a cada 900ms copiava TODOS os
     itens no meio do arrasto e engasgava */
  if (!opts?.semSnapshot && (!coalescer || !ultimoSnapshotBorracha || !historico.length)) {
    historico.push([...itens.values()].map(h => ({ ...h })));
    if (historico.length > 30) historico.shift();
    if (!opts?.preservarRefazer) historicoRefazer = []; // mudanca nova invalida o refazer
  }
  if (coalescer) ultimoSnapshotBorracha = agoraMs;
  const escopos = new Set<string>(novos.map(h => h.scope));
  for (const id of idsRemover) { const antes = itens.get(id);
    if (antes) escopos.add(antes.scope);
    if (itens.delete(id)) { sujos.delete(id); removidos.add(id); } }
  for (const h of novos) { itens.set(h.id, h); sujos.add(h.id); removidos.delete(h.id); }
  /* ciclo 44: borracha em lote adia salvarLocal (JSON de tudo) p/ o
     fim do gesto/intervalo — avisar continua imediato p/ sumir na tela */
  if (!opts?.adiarPersistencia) { salvarLocal(); agendarSync(); }
  avisarEscopos([...escopos]);
}
function restaurarSnapshot(snap: Hl[]) {
  const idsSnap = new Set(snap.map(h => h.id));
  itens.forEach(h => { if (!idsSnap.has(h.id)) removidos.add(h.id); });
  itens = new Map(snap.map(h => [h.id, h]));
  itens.forEach(h => { sujos.add(h.id); removidos.delete(h.id); });
  salvarLocal(); avisar(); agendarSync();
}
function desfazer(prefixo = "") {
  conferirIdentidade();
  const anterior = historico.pop();
  if (!anterior) {
    // S-218: sem historico (marcacao de outra sessao/aparelho), o
    // Desfazer remove a marcacao mais recente desta superficie —
    // clicar e nao acontecer nada era o defeito relatado pelo Jon
    const candidatos = [...itens.values()]
      .filter(h => !prefixo || h.scope.startsWith(prefixo));
    if (!candidatos.length) return;
    const recente = candidatos.sort((a, b) =>
      (b.atualizado || "").localeCompare(a.atualizado || ""))[0];
    /* S-673 (John 30/12 "essa seta nao funciona"): o fallback
       chamava aplicarMudanca comum, que LIMPA o refazer e empilha
       snapshot — desfazer marcacao de outra sessao matava o
       refazer. Agora guarda o estado p/ refazer restaurar exato
       e nao empilha snapshot (desfazer de novo remove a proxima). */
    historicoRefazer.push([...itens.values()].map(h => ({ ...h })));
    if (historicoRefazer.length > 30) historicoRefazer.shift();
    aplicarMudanca([], [...itens.values()]
      .filter(h => h.grupo === recente.grupo).map(h => h.id), false,
      { semSnapshot: true, preservarRefazer: true });
    return;
  }
  historicoRefazer.push([...itens.values()].map(h => ({ ...h })));
  if (historicoRefazer.length > 30) historicoRefazer.shift();
  restaurarSnapshot(anterior);
}
function refazer() {
  conferirIdentidade();
  const proximo = historicoRefazer.pop();
  if (!proximo) return;
  historico.push([...itens.values()].map(h => ({ ...h })));
  if (historico.length > 30) historico.shift();
  restaurarSnapshot(proximo);
}
/* Remover marcacao pelo trecho selecionado (lixeira da barra): sem
   grupo conhecido, remove o que sobrepoe a selecao — antes o clique
   so fechava a barra e a marcacao ficava (Jon 08:42). */
function removerNosSegmentos(segmentos: Segmento[]) {
  const ids: string[] = [];
  for (const seg of segmentos)
    itens.forEach(h => {
      if (h.scope === seg.scope && TIPOS_TEXTO.includes(h.tipo || "destaque")
        && h.fim > seg.inicio && h.inicio < seg.fim) ids.push(h.id);
    });
  if (ids.length) aplicarMudanca([], [...new Set(ids)]);
}

/* ---------------- seleção (inclusive multilinha) ---------------- */
type Segmento = { scope: string; rotulo: string; inicio: number; fim: number; texto: string; antes: string; depois: string };
const registro = new Map<HTMLElement, { scope: string; text: string; rotulo: string }>();
let barra: { segmentos: Segmento[]; grupoExistente?: string; top: number; left: number; abaixo: boolean } | null = null;
/* Posição da barra de cores. Desktop: acima da seleção (spec do John).
   Celular (toque): ABAIXO do texto selecionado — o menu nativo do
   Chrome/Android (Traduzir/Copiar/Selecionar tudo) abre acima e não dá
   pra remover sem matar a seleção/alças; abaixo, com folga pras alças,
   a nossa barra fica livre e clicável. Perto do rodapé, sobe pra cima
   com folga extra pra não brigar com o menu nativo nem com a navegação. */
function posicaoBarra(r: DOMRect): { top: number; left: number; abaixo: boolean } {
  const toque = typeof window !== "undefined" &&
    (window.innerWidth < 640 || window.matchMedia?.("(pointer: coarse)").matches);
  if (toque) {
    const abaixo = window.innerHeight - r.bottom > 170;
    return { top: abaixo ? r.bottom + 30 : r.top - 64,
      left: r.left + r.width / 2, abaixo };
  }
  const abaixo = r.top < 170 && r.bottom + 56 < window.innerHeight;
  return { top: abaixo ? r.bottom + 8 : r.top - 8, left: r.left + r.width / 2, abaixo };
}
let listenersInstalados = false;
let ultimaAssinatura = "";

/* ferramenta ativa da barra "Comentários" (global: uma superfície por vez) */
export type Ferramenta = "selecionar" | "mao" | TipoAnotacao | "marcador" | "apagador" | "pesquisar";
let ferramenta: Ferramenta = "selecionar";
let corAtiva = "amarelo";
let espessura = 3;
let modoEscrita: "desenho" | "sublinhar" = "desenho";
let superficieAtiva = "";
function definirFerramenta(f: Ferramenta) { ferramenta = f; if (f !== "selecionar") barra = null; avisar(); }

/* Cursor da ferramenta na ponta do mouse (Jon 2026-12-29 09:42:
   padrao de editor — caneta selecionada vira caneta no cursor,
   borracha vira borracha). SVG gerado na cor/espessura ativas,
   hotspot EXATO na ponta que escreve/apaga; trocar cor ou
   espessura troca o cursor na hora (avisar re-renderiza). */
function cursorFerramenta(): string {
  const cor = infoCor(corAtiva).solido;
  const raio = Math.max(1, espessura / 2);
  let svg = "", hx = 4, hy = 28;
  if (ferramenta === "apagador") {
    hx = 16; hy = 16;
    svg = `<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>`
      + `<circle cx='16' cy='16' r='12' fill='rgba(236,72,153,.14)' stroke='#db2777' stroke-width='1.4' stroke-dasharray='3 3'/>`
      + `<g transform='rotate(-30 16 16)'><rect x='7' y='11' width='18' height='10' rx='2' fill='#f9a8d4' stroke='#9d174d' stroke-width='1.4'/>`
      + `<rect x='7' y='11' width='7' height='10' fill='#ffffff' stroke='#9d174d' stroke-width='1.4'/></g></svg>`;
  } else if (ferramenta === "marcador") {
    hx = 5; hy = 27;
    svg = `<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>`
      + `<polygon points='5,27 10,16 22,4 28,10 16,22 11,27' fill='${cor}' fill-opacity='.55' stroke='#261847' stroke-width='1.4' stroke-linejoin='round'/>`
      + `<polygon points='5,27 11,27 16,22 10,16' fill='${cor}' stroke='#261847' stroke-width='1.2' stroke-linejoin='round'/>`
      + `<rect x='3' y='28.6' width='14' height='2.6' rx='1.3' fill='${cor}' fill-opacity='.45'/></svg>`;
  } else {
    svg = `<svg xmlns='http://www.w3.org/2000/svg' width='32' height='32' viewBox='0 0 32 32'>`
      + `<polygon points='4,28 7,18 20,5 27,12 14,25' fill='#261847' stroke='#ffffff' stroke-width='1.4' stroke-linejoin='round'/>`
      + `<polygon points='4,28 7,18 14,25' fill='${cor}' stroke='#ffffff' stroke-width='1' stroke-linejoin='round'/>`
      + (modoEscrita === "sublinhar"
        ? `<line x1='2' y1='30.6' x2='17' y2='30.6' stroke='${cor}' stroke-width='2.2' stroke-linecap='round'/>` : "")
      + `<circle cx='4' cy='28' r='${raio}' fill='${cor}' stroke='#ffffff' stroke-width='.8'/></svg>`;
  }
  return `url("data:image/svg+xml,${encodeURIComponent(svg)}") ${hx} ${hy}, crosshair`;
}
/* Marca amarela livre da Lei expandida (Jon 21:11): ativa o destaque
   amarelo nesta superficie; tocar de novo volta ao selecionar. */
export function alternarMarcaAmarela(superficie: string): boolean {
  superficieAtiva = superficie; corAtiva = "amarelo";
  const ativar = ferramenta !== "destaque";
  definirFerramenta(ativar ? "destaque" : "selecionar");
  return ativar;
}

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
  // mesma seleção recapturada (ex.: touchend do toque seguinte, com a seleção
  // ainda viva): não reinstala o supressor — era isso que engolia o clique na
  // alternativa e obrigava a clicar fora antes de responder
  const assinatura = segmentos.map(x => `${x.scope}:${x.inicio}-${x.fim}`).join("|");
  const posicao = () => posicaoBarra(range.getBoundingClientRect());
  if (assinatura === ultimaAssinatura && !barra) return; // fechada: não reabre sozinha
  if (assinatura === ultimaAssinatura && barra) {
    // mesma seleção (ajuste das alças no celular, rolagem): só reposiciona
    const nova = posicao();
    if (Math.abs(nova.top - barra.top) > 2 || Math.abs(nova.left - barra.left) > 2) {
      barra = { ...barra, ...nova }; avisar();
    }
    return;
  }
  ultimaAssinatura = assinatura;
  // selecionar texto numa alternativa NUNCA marca a resposta: engole só o
  // clique que encerra ESTA seleção e cai dentro do trecho selecionado.
  // Clique em outro controle (alternativa, botão) nunca é engolido.
  const ancora = range.commonAncestorContainer;
  const suprimir = (e: Event) => {
    const alvo = e.target as Node | null;
    if ((alvo as HTMLElement)?.closest?.("[data-marcador-ui]")) return; // clique na barra vale
    const dentroDoTrecho = !!alvo && (ancora === alvo || ancora.contains(alvo) ||
      (alvo instanceof Element && alvo.contains(ancora)));
    if (!dentroDoTrecho) return;
    e.stopPropagation(); e.preventDefault();
  };
  document.addEventListener("click", suprimir, { capture: true, once: true });
  setTimeout(() => document.removeEventListener("click", suprimir, { capture: true }), 400);
  // ferramenta de texto ativa na barra Comentários: selecionar já aplica (Foxit)
  if (TIPOS_TEXTO.includes(ferramenta as TipoAnotacao)) {
    aplicarTipo(segmentos, ferramenta as TipoAnotacao, corAtiva, "");
    try { sel.removeAllRanges(); } catch {}
    return;
  }
  if (ferramenta !== "selecionar") return; // mão/apagador/desenho etc.: sem barrinha
  barra = { segmentos, ...posicao() };
  avisar();
}
function instalarListeners() {
  if (listenersInstalados || typeof window === "undefined") return;
  listenersInstalados = true;
  const talvez = (e: Event) => {
    if ((e.target as HTMLElement)?.closest?.("[data-marcador-ui]")) return;
    // duplo toque no celular: a seleção da palavra finaliza depois do
    // touchend; tentar de novo em seguida em vez de perder a barrinha
    setTimeout(capturarSelecao, 30);
    setTimeout(capturarSelecao, 180);
    setTimeout(() => { const sel = window.getSelection();
      if (barra && (!sel || sel.isCollapsed)) { barra = null; ultimaAssinatura = ""; avisar(); }
      else capturarSelecao(); }, 380);
  };
  document.addEventListener("mouseup", talvez);
  document.addEventListener("touchend", talvez);
  // ajustar as alças da seleção no celular não gera touchend no texto:
  // selectionchange recaptura/reposiciona a barra sobre a seleção nova
  let timerSel: ReturnType<typeof setTimeout> | undefined;
  document.addEventListener("selectionchange", () => {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) return;
    if ((sel.anchorNode as HTMLElement)?.parentElement?.closest?.("[data-marcador-ui]")) return;
    clearTimeout(timerSel); timerSel = setTimeout(capturarSelecao, 280);
  });
  document.addEventListener("scroll", () => { if (barra) capturarSelecao(); }, { capture: true, passive: true });
  document.addEventListener("keyup", e => { if (e.shiftKey) talvez(e); });
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !e.shiftKey &&
        !/INPUT|TEXTAREA/.test((e.target as HTMLElement)?.tagName || "")) { e.preventDefault(); desfazer(); }
    if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === "y" ||
        (e.shiftKey && e.key.toLowerCase() === "z")) &&
        !/INPUT|TEXTAREA/.test((e.target as HTMLElement)?.tagName || "")) { e.preventDefault(); refazer(); }
    if (e.key === "Escape" && barra) { barra = null; avisar(); }
  });
  // pointerdown (mouse E toque) fora da barra: fecha a barra e limpa a
  // seleção na hora, para o clique/toque seguinte executar no mesmo gesto
  // (alternativa responde sem precisar clicar fora antes) e para o
  // mouseup/touchend não recapturar a seleção velha e reabrir a barra
  document.addEventListener("pointerdown", e => {
    if ((e.target as HTMLElement)?.closest?.("[data-marcador-ui]")) return;
    // toque: NÃO limpar a seleção no pointerdown — é assim que as alças do
    // celular ajustam o trecho; limpar aqui matava o duplo toque/alças.
    // Toque fora com seleção colapsada fecha a barra no touchend (acima).
    if (e.pointerType === "touch") return;
    const sel = window.getSelection();
    const tinhaSelecao = !!sel && !sel.isCollapsed;
    if (!barra && !tinhaSelecao) return;
    if (barra) { barra = null; avisar(); }
    if (tinhaSelecao) { try { sel!.removeAllRanges(); } catch {} ultimaAssinatura = ""; }
  });
}

/* aplicar tipo+cor sobre segmentos, recortando sobrepostos DO MESMO TIPO
   sem corromper (destaque + sublinhado no mesmo trecho convivem) */
function aplicarTipo(segmentos: Segmento[], tipo: TipoAnotacao, cor: string, nota: string, grupoExistente?: string) {
  const grupo = grupoExistente || novoId();
  const novos: Hl[] = []; const remover: string[] = [];
  for (const seg of segmentos) {
    itens.forEach(h => {
      if (h.scope !== seg.scope || (h.tipo || "destaque") !== tipo || h.fim <= seg.inicio || h.inicio >= seg.fim) return;
      remover.push(h.id);
      if (h.inicio < seg.inicio) novos.push({ ...h, id: novoId(), fim: seg.inicio,
        texto: h.texto.slice(0, seg.inicio - h.inicio), atualizado: agora() });
      if (h.fim > seg.fim) novos.push({ ...h, id: novoId(), inicio: seg.fim,
        texto: h.texto.slice(seg.fim - h.inicio), atualizado: agora() });
    });
    novos.push({ id: novoId(), grupo, scope: seg.scope, rotulo: seg.rotulo, inicio: seg.inicio,
      fim: seg.fim, cor, texto: seg.texto, antes: seg.antes, depois: seg.depois, nota,
      atualizado: agora(), tipo, dados: "" });
  }
  aplicarMudanca(novos, remover);
  return grupo;
}
const aplicarCor = (segmentos: Segmento[], cor: string, nota: string, grupoExistente?: string) =>
  aplicarTipo(segmentos, "destaque", cor, nota, grupoExistente);
function trocarTipoGrupo(grupo: string, tipo: TipoAnotacao) {
  aplicarMudanca([...itens.values()].filter(h => h.grupo === grupo)
    .map(h => ({ ...h, tipo, atualizado: agora() })), []);
}
/* anotação espacial (nota/caixa/balão/desenho/área) numa superfície */
function adicionarEspacial(superficie: string, rotulo: string, tipo: TipoAnotacao,
    cor: string, texto: string, dados: Record<string, unknown>, nota = "") {
  const id = novoId();
  aplicarMudanca([{ id, grupo: id, scope: superficie, rotulo, inicio: 0, fim: 1, cor,
    texto: texto.slice(0, 4000) || ROTULO_TIPO[tipo], antes: "", depois: "", nota,
    atualizado: agora(), tipo, dados: JSON.stringify(dados) }], []);
  return id;
}
function atualizarEspacial(id: string, patch: Partial<Hl>) {
  const h = itens.get(id); if (!h) return;
  aplicarMudanca([{ ...h, ...patch, atualizado: agora() }], []);
}
/* Pesquisar & Destacar: todas as ocorrências visíveis sob o prefixo */
function pesquisarEDestacar(prefixo: string, termo: string, cor: string): number {
  const t = termo.trim().toLowerCase(); if (t.length < 2) return 0;
  const segmentos: Segmento[] = [];
  registro.forEach(info => {
    if (!info.scope.startsWith(prefixo)) return;
    const baixo = info.text.toLowerCase(); let idx = baixo.indexOf(t);
    while (idx >= 0 && segmentos.length < 300) {
      segmentos.push({ scope: info.scope, rotulo: info.rotulo, inicio: idx, fim: idx + t.length,
        texto: info.text.slice(idx, idx + t.length),
        antes: info.text.slice(Math.max(0, idx - 40), idx),
        depois: info.text.slice(idx + t.length, idx + t.length + 40) });
      idx = baixo.indexOf(t, idx + t.length);
    }
  });
  if (!segmentos.length) return 0;
  aplicarTipo(segmentos, "destaque", cor, "");
  return segmentos.length;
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


/* Borracha digital precisa no destaque (Jon 09:44): recorta so
   os caracteres dentro do raio do dedo (12px), nao o segmento
   inteiro do <mark> — era isso que "apagava tudo" no aparelho:
   destaque longo = um segmento so, ini/fim do mark = tudo. */
const cacheRectsMark = new WeakMap<HTMLElement, { chave: string;
  lista: ({ left: number; right: number; top: number; bottom: number } | null)[] }>();
function faixaApagadaNoMark(marca: HTMLElement, clientX: number,
  clientY: number, raio = 12): { ini: number; fim: number } | null {
  const ini = Number(marca.dataset.destaqueIni);
  const fim = Number(marca.dataset.destaqueFim);
  if (!Number.isFinite(ini) || !Number.isFinite(fim)) return null;
  const no = [...marca.childNodes].find(n => n.nodeType === 3);
  if (!no || !no.textContent) return { ini, fim };
  /* ciclo 44: pre-check do rect do mark inteiro antes de medir
     caractere a caractere (era o custo da borracha em mark longo) */
  const rm = marca.getBoundingClientRect();
  if (clientX < rm.left - raio || clientX > rm.right + raio
      || clientY < rm.top - raio || clientY > rm.bottom + raio) return null;
  /* ciclo 45: rects de caractere em cache por mark (chave =
     posicao/tamanho do mark + faixa) — medir caractere a
     caractere forcando layout a cada ponto da borracha era
     custo residual do engasgo; cache invalida se o mark move */
  const chaveRects = `${ini}:${fim}:${Math.round(rm.left)},${Math.round(rm.top)},${Math.round(rm.width)}x${Math.round(rm.height)}:${no.textContent.length}`;
  let rects = cacheRectsMark.get(marca);
  if (!rects || rects.chave !== chaveRects) {
    const lista: ({ left: number; right: number; top: number; bottom: number } | null)[] = [];
    const range = document.createRange();
    for (let i = 0; i < no.textContent.length; i++) {
      try {
        range.setStart(no, i); range.setEnd(no, i + 1);
        const r = range.getBoundingClientRect();
        lista.push(!r.width && !r.height ? null
          : { left: r.left, right: r.right, top: r.top, bottom: r.bottom });
      } catch { lista.push(null); }
    }
    rects = { chave: chaveRects, lista };
    cacheRectsMark.set(marca, rects);
  }
  let menor = Infinity, maior = -Infinity;
  for (let i = 0; i < rects.lista.length; i++) {
    const r = rects.lista[i]; if (!r) continue;
    const cx = Math.max(r.left, Math.min(clientX, r.right));
    const cy = Math.max(r.top, Math.min(clientY, r.bottom));
    if (Math.hypot(clientX - cx, clientY - cy) <= raio) {
      menor = Math.min(menor, i); maior = Math.max(maior, i);
    }
  }
  if (maior < 0) return null; // dedo nao encostou neste trecho
  return { ini: ini + menor, fim: ini + maior + 1 };
}
/* S-673 precisao borracha: o anel tem raio 12, mas o grifo so era
   achado com o dedo EXATAMENTE sobre ele (elementsFromPoint no
   centro) — encostar o anel ao lado nao apagava nada. Amostras
   dentro do raio acham o mark; faixaApagadaNoMark recorta so os
   caracteres dentro do raio, vizinho fora do raio intacto. */
const amostrasBorracha = (clientX: number, clientY: number) =>
  [[0, 0], [8, 0], [-8, 0], [0, 8], [0, -8], [6, 6], [-6, 6], [6, -6], [-6, -6]]
    .map(([dx, dy]) => [clientX + dx, clientY + dy] as const);
function marcasNoRaioBorracha(clientX: number, clientY: number): HTMLElement[] {
  const achadas = new Set<HTMLElement>();
  for (const [x, y] of amostrasBorracha(clientX, clientY))
    for (const el of document.elementsFromPoint?.(x, y) || []) {
      const m = (el as HTMLElement).closest?.("mark[data-destaque-ids]") as HTMLElement | null;
      if (m) achadas.add(m);
    }
  return [...achadas];
}
function coletarApagarDestaque(clientX: number, clientY: number,
  vistos: Set<string> = new Set()): { restos: Hl[]; ids: string[] } {
  const marcas = marcasNoRaioBorracha(clientX, clientY);
  const ids: string[] = []; const restos: Hl[] = [];
  for (const marca of marcas) {
    const faixa = faixaApagadaNoMark(marca, clientX, clientY);
    if (!faixa) continue;
    const scope = marca.dataset.destaqueScope || "";
    for (const id of (marca.dataset.destaqueIds || "").split(",").filter(Boolean)) {
      if (vistos.has(id)) continue;
      const h = itens.get(id);
      if (!h || h.scope !== scope) continue;
      const textoScope = [...registro.values()].find(r => r.scope === scope)?.text || "";
      const pos = textoScope ? posicaoEfetiva(h, textoScope)
        : { inicio: h.inicio, fim: h.fim };
      if (!pos || faixa.fim <= pos.inicio || faixa.ini >= pos.fim) continue;
      vistos.add(id); ids.push(id);
      const corteIni = Math.max(faixa.ini, pos.inicio);
      const corteFim = Math.min(faixa.fim, pos.fim);
      if (pos.inicio < corteIni) restos.push({ ...h, id: novoId(),
        fim: corteIni,
        texto: textoScope.slice(pos.inicio, corteIni) || h.texto.slice(0, corteIni - pos.inicio),
        atualizado: agora() });
      if (pos.fim > corteFim) restos.push({ ...h, id: novoId(),
        inicio: corteFim,
        texto: textoScope.slice(corteFim, pos.fim) || h.texto.slice(corteFim - pos.inicio),
        atualizado: agora() });
    }
  }
  return { restos, ids };
}
function apagarDestaqueNoPonto(clientX: number, clientY: number) {
  ultimoSnapshotBorracha = 0; // clique solto = 1 desfazer proprio
  const { restos, ids } = coletarApagarDestaque(clientX, clientY);
  if (ids.length) aplicarMudanca(restos, ids, true);
  return ids.length > 0;
}
/* Ciclo 44 + Jon 20:28: borracha apaga ONDE PASSAR, em qualquer
   marcacao — grifo/sublinhado/tachado/ondulado de texto tambem, ao
   longo de todo o caminho do gesto. Lote: junta as faixas tocadas
   de cada marcacao e subtrai TODAS de uma vez (algebra de faixas),
   p/ grifo longo apagado em varios pontos do mesmo frame nao
   ressuscitar trecho ja apagado nem deixar buraco. */
function coletarApagarDestaqueLote(pontos: { clientX: number; clientY: number }[]):
  { restos: Hl[]; ids: string[] } {
  const porId = new Map<string, { h: Hl; inicio: number; fim: number;
    textoScope: string; faixas: { ini: number; fim: number }[] }>();
  /* ciclo 45: amostrar o caminho a cada ~8px p/ achar mark
     (raio 12 cobre o intervalo) — elementsFromPoint a cada
     passo de 4px era layout forcado repetido no gesto */
  let ultimoAmostra: { clientX: number; clientY: number } | null = null;
  for (const p of pontos) {
    if (ultimoAmostra && Math.hypot(p.clientX - ultimoAmostra.clientX,
        p.clientY - ultimoAmostra.clientY) < 8
        && p !== pontos[pontos.length - 1]) continue;
    ultimoAmostra = p;
    const marcas = marcasNoRaioBorracha(p.clientX, p.clientY);
    for (const marca of marcas) {
      const faixa = faixaApagadaNoMark(marca, p.clientX, p.clientY);
      if (!faixa) continue;
      const scope = marca.dataset.destaqueScope || "";
      for (const id of (marca.dataset.destaqueIds || "").split(",").filter(Boolean)) {
        const h = itens.get(id);
        if (!h || h.scope !== scope) continue;
        let reg = porId.get(id);
        if (!reg) {
          const textoScope = [...registro.values()].find(r => r.scope === scope)?.text || "";
          const pos = textoScope ? posicaoEfetiva(h, textoScope)
            : { inicio: h.inicio, fim: h.fim };
          if (!pos) continue;
          reg = { h, inicio: pos.inicio, fim: pos.fim, textoScope, faixas: [] };
          porId.set(id, reg);
        }
        const ini = Math.max(faixa.ini, reg.inicio), fim = Math.min(faixa.fim, reg.fim);
        if (fim > ini) reg.faixas.push({ ini, fim });
      }
    }
  }
  const restos: Hl[] = []; const ids: string[] = [];
  for (const reg of porId.values()) {
    if (!reg.faixas.length) continue;
    ids.push(reg.h.id);
    const faixas = reg.faixas.sort((a, b) => a.ini - b.ini);
    let cursor = reg.inicio;
    const sobras: { ini: number; fim: number }[] = [];
    for (const f of faixas) {
      if (f.ini > cursor) sobras.push({ ini: cursor, fim: Math.min(f.ini, reg.fim) });
      cursor = Math.max(cursor, f.fim);
    }
    if (cursor < reg.fim) sobras.push({ ini: cursor, fim: reg.fim });
    for (const sobra of sobras) {
      if (sobra.fim <= sobra.ini) continue;
      restos.push({ ...reg.h, id: novoId(), inicio: sobra.ini, fim: sobra.fim,
        texto: reg.textoScope.slice(sobra.ini, sobra.fim)
          || reg.h.texto.slice(sobra.ini - reg.inicio, sobra.fim - reg.inicio),
        atualizado: agora() });
    }
  }
  return { restos, ids };
}

/** Texto com marcador. Selecione um trecho e escolha a cor. */
export default function TextoDestaque({ scope, text, rotulo = "" }: { scope: string; text: string; rotulo?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  usarVersao(scope);
  useEffect(() => {
    instalarListeners(); garantirCarga();
    const el = ref.current; if (!el) return;
    registro.set(el, { scope, text, rotulo });
    return () => { registro.delete(el); };
  }, [scope, text, rotulo]);

  const meus = [...itens.values()]
    .filter(h => h.scope === scope && TIPOS_TEXTO.includes(h.tipo || "destaque"))
    .map(h => ({ h, pos: posicaoEfetiva(h, text) })).filter(x => x.pos)
    .sort((a, b) => a.pos!.inicio - b.pos!.inicio);
  // fatia o texto nas fronteiras de todas as anotações: tipos diferentes
  // sobre o mesmo trecho combinam (fundo + sublinhado + tachado + ondulado)
  const fronteiras = new Set<number>([0, text.length]);
  meus.forEach(({ pos: p }) => { fronteiras.add(p!.inicio); fronteiras.add(p!.fim); });
  const cortes = [...fronteiras].sort((a, b) => a - b);
  const segmentos: React.ReactNode[] = [];
  for (let i = 0; i + 1 < cortes.length; i++) {
    const ini = cortes[i], fim = cortes[i + 1]; if (fim <= ini) continue;
    const cobrindo = meus.filter(({ pos: p }) => p!.inicio <= ini && p!.fim >= fim);
    if (!cobrindo.length) { segmentos.push(text.slice(ini, fim)); continue; }
    const porTipo = (t: TipoAnotacao) => cobrindo.find(({ h }) => (h.tipo || "destaque") === t)?.h;
    const dest = porTipo("destaque"), sub = porTipo("sublinhado"),
          tac = porTipo("tachado"), ond = porTipo("ondulado");
    const principal = dest || sub || tac || ond || cobrindo[0].h;
    const decoracoes: string[] = []; const coresDecor: string[] = [];
    if (sub) { decoracoes.push("underline"); coresDecor.push(infoCor(sub.cor).borda); }
    if (tac) { decoracoes.push("line-through"); coresDecor.push(infoCor(tac.cor).borda); }
    if (ond) { if (!sub) decoracoes.push("underline"); coresDecor.push(infoCor(ond.cor).borda); }
    const notaTxt = cobrindo.map(({ h }) => h.nota).find(Boolean);
    segmentos.push(<mark key={`${principal.id}-${ini}`} data-destaque-id={principal.id} data-grupo={principal.grupo}
      data-destaque-ids={cobrindo.map(({ h }) => h.id).join(",")}
      data-destaque-scope={scope} data-destaque-ini={ini} data-destaque-fim={fim}
      title={ferramenta === "apagador" ? "Apagar anotação" :
        notaTxt ? `Nota: ${notaTxt}` : "Toque para trocar cor/tipo, anotar ou remover"}
      onClick={e => { e.stopPropagation(); e.preventDefault();
        if (ferramenta === "apagador") { // borracha precisa: so o raio do dedo
          apagarDestaqueNoPonto(e.clientX, e.clientY); return;
        }
        if (ferramenta !== "selecionar") return;
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        barra = { segmentos: [{ scope, rotulo, inicio: ini, fim, texto: text.slice(ini, fim),
            antes: principal.antes, depois: principal.depois }],
          grupoExistente: principal.grupo, ...posicaoBarra(r) };
        avisar(); }}
      style={{ background: dest ? infoCor(dest.cor).fundo : "transparent",
        color: "inherit", borderRadius: 3, padding: 0, margin: 0, cursor: "pointer",
        boxShadow: dest ? `inset 0 -2px 0 ${infoCor(dest.cor).borda}` : undefined,
        textDecorationLine: decoracoes.length ? decoracoes.join(" ") : undefined,
        textDecorationStyle: ond ? "wavy" : undefined,
        textDecorationColor: coresDecor[0], textDecorationThickness: "2px",
        textUnderlineOffset: "3px" }}>{text.slice(ini, fim)}</mark>);
  }
  return <span ref={ref}>{segmentos}</span>;
}


/* Roda de cor circular (pedido Jon 2026-12-25 09:41: paleta
   circular principal, hexa secundario). Componente unico,
   reaproveitado na barra de selecao e no painel da lei —
   antes a roda vivia so na barra e o painel pedia hexa. */
const hslHexRoda = (hue: number, sat: number, luzV: number) => {
  const f = (n: number) => { const k = (n + hue / 30) % 12;
    const a = (sat / 100) * Math.min(luzV / 100, 1 - luzV / 100);
    return Math.round(255 * ((luzV / 100) - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)))).toString(16).padStart(2, "0"); };
  return `#${f(0)}${f(8)}${f(4)}`;
};
const corDaPosicaoRoda = (x: number, y: number, luzV: number) => {
  const dx = x - 50, dy = y - 50, dist = Math.min(50, Math.hypot(dx, dy));
  const ang = Math.atan2(dy, dx), hue = ((ang * 180 / Math.PI) + 360) % 360;
  return { px: 50 + Math.cos(ang) * dist, py: 50 + Math.sin(ang) * dist,
    cor: hslHexRoda(hue, (dist / 50) * 100, luzV) };
};
function RodaCor({ cor, onCor, onSoltar, tamanho = 132 }:
  { cor: string; onCor: (c: string) => void;
    onSoltar?: (c: string) => void; tamanho?: number }) {
  const [pos, setPos] = useState({ x: 42.7, y: 15.8 });
  const [luz, setLuz] = useState(58);
  const gerar = (e: React.PointerEvent<HTMLDivElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const x = Math.min(100, Math.max(0, ((e.clientX - r.left) / r.width) * 100));
    const y = Math.min(100, Math.max(0, ((e.clientY - r.top) / r.height) * 100));
    const { px, py, cor: c } = corDaPosicaoRoda(x, y, luz);
    setPos({ x: px, y: py }); onCor(c); return c;
  };
  const teclado = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const passo = e.shiftKey ? 12 : 4;
    const delta: Record<string, [number, number]> = {
      ArrowLeft: [-passo, 0], ArrowRight: [passo, 0],
      ArrowUp: [0, -passo], ArrowDown: [0, passo] };
    if (e.key === "Enter" && onSoltar) { e.preventDefault(); onSoltar(cor); return; }
    if (e.key === "Home") { e.preventDefault();
      const { px, py, cor: c } = corDaPosicaoRoda(50, 50, luz);
      setPos({ x: px, y: py }); onCor(c); return; }
    const d = delta[e.key]; if (!d) return;
    e.preventDefault();
    const { px, py, cor: c } = corDaPosicaoRoda(
      Math.min(100, Math.max(0, pos.x + d[0])),
      Math.min(100, Math.max(0, pos.y + d[1])), luz);
    setPos({ x: px, y: py }); onCor(c);
  };
  return <div>
    <div data-roda-cor role="slider" aria-label="Paleta circular de cores"
      tabIndex={0} aria-valuemin={0} aria-valuemax={100}
      aria-valuenow={Math.round(Math.min(100, Math.hypot(pos.x - 50, pos.y - 50) * 2))}
      aria-valuetext={`Cor ${cor}. Arraste na paleta ou use as setas.`}
      title="Arraste na paleta para escolher a cor"
      onKeyDown={teclado}
      onPointerDown={e => { e.currentTarget.setPointerCapture(e.pointerId); gerar(e); }}
      onPointerMove={e => { if (e.buttons) gerar(e); }}
      onPointerUp={e => { const c = gerar(e); if (onSoltar) onSoltar(c); }}
      className="relative mx-auto cursor-crosshair touch-none rounded-full shadow-[inset_0_0_0_1px_rgba(0,0,0,.18)] outline-none focus:ring-2 focus:ring-violet-400"
      style={{ width: tamanho, height: tamanho,
        background: "radial-gradient(circle, rgba(255,255,255,.85) 0%, rgba(255,255,255,0) 72%), conic-gradient(from 90deg, #f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00)" }}>
      <span className="pointer-events-none absolute h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white shadow"
        style={{ left: `${pos.x}%`, top: `${pos.y}%`, background: cor }} />
    </div>
    <input type="range" min={25} max={80} value={luz} aria-label="Claro ou escuro da cor"
      onChange={e => { const v = Number(e.target.value); setLuz(v);
        onCor(corDaPosicaoRoda(pos.x, pos.y, v).cor); }}
      className="mt-0.5 block h-6 w-full cursor-pointer accent-violet-500" />
  </div>;
}

/** Barra flutuante do marcador. Monte uma vez na página. */
export function FerramentaDestaque() {
  usarVersao();
  const [notaAberta, setNotaAberta] = useState(false);
  const [nota, setNota] = useState("");
  const [coresAbertas, setCoresAbertas] = useState(false);
  const [corCustom, setCorCustom] = useState("#8b5cf6");
  const [desloc, setDesloc] = useState({ x: 0, y: 0 });
  const arrastoBarra = useRef<{ x: number; y: number; dx: number; dy: number } | null>(null);
  const [larguraTela, setLarguraTela] = useState(1200);
  useEffect(() => { const medir = () => setLarguraTela(window.innerWidth);
    medir(); window.addEventListener("resize", medir);
    return () => window.removeEventListener("resize", medir); }, []);
  /* Tela inteira da lei: o navegador só mostra/interage com a subárvore
     do elemento em fullscreen. A barra é montada na página (fora da área
     de leitura), então sem portal ela some/não clica no modo ampliado —
     o marcador aparecia mas não marcava. Com fullscreen ativo, a barra
     é portada para DENTRO do elemento em tela inteira. */
  const [elementoTelaInteira, setElementoTelaInteira] = useState<Element | null>(null);
  useEffect(() => { const f = () => setElementoTelaInteira(document.fullscreenElement);
    f(); document.addEventListener("fullscreenchange", f);
    return () => document.removeEventListener("fullscreenchange", f); }, []);
  useEffect(() => { instalarListeners(); garantirCarga(); }, []);
  useEffect(() => {
    if (!barra) { setNotaAberta(false); return; }
    const grupo = barra.grupoExistente;
    const existente = grupo ? [...itens.values()].find(h => h.grupo === grupo) : undefined;
    setNota(existente?.nota || "");
    setNotaAberta(false); setCoresAbertas(false); setDesloc({ x: 0, y: 0 });
  }, [barra?.grupoExistente, barra?.segmentos]);
  if (!barra) return null;
  const b = barra;
  const fechar = () => { barra = null; try { window.getSelection()?.removeAllRanges(); } catch {} avisar(); };
  const corAtual = b.grupoExistente ? [...itens.values()].find(h => h.grupo === b.grupoExistente)?.cor : undefined;
  // Barra de seleção — especificação exata do John (v17.14v):
  // fit-content, 40px, radius 8, #1e1b2e, borda #383354, padding 4x8,
  // logo acima do trecho (8px). Itens: 4 bolinhas 18px, botão + 18px,
  // divisória 1x20, ícones 28x28 (sublinhado, riscado, comentário, lixeira).
  // Popovers logo abaixo da barra: cor personalizada 200px, comentário 260px.
  // Arrastar: pelo fundo da barra (sem alça ocupando espaço).
  const CORES_RAPIDAS = PALETA_SEMANTICA.map(id =>
    ({ id, nome: CORES[id].nome, hex: CORES[id].solido }));
  const aplicarDestaque = (cor: string) => {
    if (b.grupoExistente) { trocarTipoGrupo(b.grupoExistente, "destaque"); trocarCorGrupo(b.grupoExistente, cor); }
    else aplicarTipo(b.segmentos, "destaque", cor, nota);
    fechar();
  };
  const iconeBtn = "flex h-10 w-10 shrink-0 items-center justify-center rounded-md text-slate-300 transition hover:bg-white/10 hover:text-white";
  const popoverBase = "absolute left-1/2 top-full z-[81] mt-2 -translate-x-1/2 rounded-2xl border shadow-[0_12px_28px_rgba(0,0,0,.4)]";
  const popoverEstilo = { background: "#1E1B2E", borderColor: "#3B3556", color: "#e7e5f4" } as const;
  const conteudo = <div data-marcador-ui data-mini-toolbar role="toolbar" aria-label="Marcador de texto"
    onMouseDown={e => e.stopPropagation()} onTouchEnd={e => e.stopPropagation()}
    onPointerDown={e => {
      // arrastar pelo fundo da barra; botões/inputs/popovers não arrastam
      if ((e.target as HTMLElement).closest("button,input,textarea,[role='dialog']")) return;
      e.currentTarget.setPointerCapture(e.pointerId);
      arrastoBarra.current = { x: e.clientX, y: e.clientY, dx: desloc.x, dy: desloc.y };
    }}
    onPointerMove={e => { const a = arrastoBarra.current; if (!a) return;
      const meia = Math.min(264, Math.max(120, larguraTela / 2 - 4));
      const nx = Math.max(meia - b.left, Math.min(a.dx + e.clientX - a.x, larguraTela - meia - b.left));
      const ny = Math.max(48 - b.top, Math.min(a.dy + e.clientY - a.y, window.innerHeight - 48 - b.top));
      setDesloc({ x: nx, y: ny }); }}
    onPointerUp={() => { arrastoBarra.current = null; }}
    onPointerCancel={() => { arrastoBarra.current = null; }}
    style={{ position: "fixed", top: b.top + desloc.y,
      // zIndex acima da leitura ampliada reserva (.lei-leitura-tela-inteira, z-80):
      // com z-80 a camada da lei cobria a barra e engolia os cliques
      left: (() => { const meia = Math.min(264, Math.max(120, larguraTela / 2 - 4));
        return Math.max(meia, Math.min(b.left + desloc.x, larguraTela - meia)); })(), zIndex: 120,
      transform: `translate(-50%, ${b.abaixo ? "0" : "-100%"})`,
      width: "fit-content", maxWidth: "calc(100vw - 16px)", borderRadius: 999, minHeight: 40,
      background: "#1E1B2E", border: "1px solid #3B3556", padding: "0 6px" }}
    className="relative flex max-w-[calc(100vw-16px)] cursor-grab touch-none flex-wrap items-center justify-center gap-1 shadow-[0_8px_24px_rgba(0,0,0,.35)] active:cursor-grabbing">
    {CORES_RAPIDAS.map(c => <button key={c.id} type="button" title={`Destacar em ${c.nome.toLowerCase()}`}
      aria-label={`Destacar em ${c.nome.toLowerCase()}`} onClick={() => aplicarDestaque(c.id)}
      className="grid h-10 w-10 shrink-0 place-items-center rounded-full transition hover:scale-110">
      <span aria-hidden className="pointer-events-none h-4 w-4 rounded-full" style={{ background: c.hex }} /></button>)}
    <button type="button" title="Cor personalizada" aria-label="Cor personalizada" aria-expanded={coresAbertas}
      onClick={() => { setCoresAbertas(v => !v); setNotaAberta(false); }}
      className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-full border transition hover:scale-110 ${coresAbertas ? "border-violet-300 bg-violet-600 text-white" : "border-slate-500 text-slate-300 hover:border-slate-300"}`}>
      <Plus size={13} strokeWidth={2.5} /></button>
    <span aria-hidden className="h-[18px] w-px shrink-0" style={{ background: "#3B3556" }} />
    <button type="button" title="Adicionar nota" aria-label="Adicionar nota" aria-expanded={notaAberta}
      onClick={() => { setNotaAberta(v => !v); setCoresAbertas(false); }}
      className={`${iconeBtn} ${notaAberta ? "bg-white/10 text-white" : ""}`}>
      <MessageSquare size={16} strokeWidth={1.75} /></button>
    <button type="button" title="Copiar trecho" aria-label="Copiar trecho"
      onClick={() => { const texto = b.segmentos.map(x => x.texto).join(" ");
        try { void navigator.clipboard?.writeText(texto); } catch {} fechar(); }}
      className={iconeBtn}>
      <Copy size={16} strokeWidth={1.75} /></button>
    {b.grupoExistente && <button type="button" title="Remover marcação" aria-label="Remover marcação"
      onClick={() => { removerGrupo(b.grupoExistente!); fechar(); }}
      className={`${iconeBtn} hover:bg-red-500/15 hover:text-red-300`}>
      <Trash2 size={16} strokeWidth={1.75} /></button>}
    {coresAbertas && <div data-marcador-ui role="dialog" aria-label="Cor personalizada"
      className={`${popoverBase} w-[190px] max-w-[calc(100vw-16px)] cursor-default p-3`}
      style={popoverEstilo}>
      <RodaCor cor={corCustom} onCor={setCorCustom} tamanho={100} />
      <div className="mt-2 flex items-center gap-1.5">
        <span className="h-5 w-5 shrink-0 rounded-full ring-1 ring-white/20" style={{ background: corCustom }} />
        <input value={corCustom} onChange={e => setCorCustom(e.target.value)} aria-label="Código hex da cor" spellCheck={false} autoComplete="off" autoCapitalize="characters"
          className="h-11 min-w-0 flex-1 rounded-xl border bg-transparent px-2 text-xs font-bold uppercase outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40"
          style={{ borderColor: "#3B3556", color: "#e7e5f4" }} />
        <button type="button" disabled={!/^#[0-9a-f]{6}$/i.test(corCustom)}
          onClick={() => aplicarDestaque(corCustom.toLowerCase())}
          aria-label="Aplicar cor" title="Aplicar cor"
          className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-500 disabled:opacity-40">
          <Check size={17} strokeWidth={2.5} aria-hidden /></button>
      </div>
    </div>}
    {notaAberta && <div data-marcador-ui role="dialog" aria-label="Adicionar comentário"
      className={`${popoverBase} w-[260px] max-w-[calc(100vw-16px)] cursor-default p-3`}
      style={popoverEstilo}>
      <textarea value={nota} onChange={e => setNota(e.target.value)} rows={2} autoFocus
        placeholder="Seu comentário sobre este trecho…" aria-label="Comentário do trecho"
        className="w-full min-w-0 resize-none rounded-xl border bg-transparent p-3 text-[15px] leading-[1.65] outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40"
        style={{ borderColor: "#3B3556", color: "#e7e5f4" }} />
      <button type="button"
        aria-label="Salvar comentário" title="Salvar"
        className="mt-2 flex h-11 w-full items-center justify-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-500"
        onClick={() => { if (b.grupoExistente) salvarNotaGrupo(b.grupoExistente, nota.trim());
          else aplicarTipo(b.segmentos, "destaque", corAtual || "amarelo", nota.trim());
          fechar(); }}>
        <Check size={18} strokeWidth={2.5} aria-hidden /></button>
    </div>}
  </div>;
  return elementoTelaInteira ? createPortal(conteudo, elementoTelaInteira) : conteudo;
}


/** Cor da marcação por linha de uma superfície (ex.: lei:<key>:<linha>),
    para a borda lateral dos trechos anotados na leitura da lei seca. */
export function usarCoresPorLinha(prefixo: string): Map<number, string> {
  usarVersao(prefixo);
  const mapa = new Map<number, string>();
  if (!prefixo) return mapa;
  for (const h of itens.values()) {
    if (!h.scope.startsWith(prefixo)) continue;
    const resto = h.scope.slice(prefixo.length);
    if (!/^\d+$/.test(resto)) continue;
    const linha = Number(resto);
    if (h.nota) mapa.set(linha, "#8B5CF6");
    else if (!mapa.has(linha)) mapa.set(linha, infoCor(h.cor).solido);
  }
  return mapa;
}

/* A barra de seleção nova grava a cor em hex (#FACC15…) e o painel filtra
   pelas cores nomeadas: sem canonizar, filtrar esvaziava a lista mesmo com
   anotações existentes (título contava 1, lista dizia "nenhum com filtro"). */
/* Ciclo 48: contagem real de anotacoes por linha (grupos), p/ chips
   de artigos anotados no topo da lei — sem numero inventado. */
export function usarContagemLinhasAnotadas(prefixo: string): Map<number, number> {
  usarVersao(prefixo);
  const gruposPorLinha = new Map<number, Set<string>>();
  if (!prefixo) return new Map();
  for (const h of itens.values()) {
    if (!h.scope.startsWith(prefixo)) continue;
    const resto = h.scope.slice(prefixo.length);
    if (!/^\d+$/.test(resto)) continue;
    const linha = Number(resto);
    const g = gruposPorLinha.get(linha) || new Set<string>();
    g.add(h.grupo); gruposPorLinha.set(linha, g);
  }
  return new Map([...gruposPorLinha.entries()].map(([l, g]) => [l, g.size]));
}

const HEX_PARA_COR: Record<string, string> = {
  "#facc15": "amarelo", "#eab308": "amarelo", "#4ade80": "verde", "#22c55e": "verde",
  "#f472b6": "rosa", "#ec4899": "rosa", "#60a5fa": "azul", "#3b82f6": "azul",
  "#fb923c": "laranja", "#f97316": "laranja", "#a855f7": "roxo", "#c084fc": "roxo",
  "#f87171": "vermelho", "#ef4444": "vermelho", "#2dd4bf": "turquesa", "#14b8a6": "turquesa",
};
const corCanonica = (c: string) => CORES[c] ? c : (HEX_PARA_COR[(c || "").toLowerCase()] || (c || "").toLowerCase());
const semAcento = (t: string) => t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");


/** Painel de destaques: busca, filtro por cor, ir ao trecho, nota, remover. */
export function PainelDestaques({ prefixo = "", titulo = "Meus destaques", onIr, modoIcone = false }:
  { prefixo?: string; titulo?: string; onIr?: (h: Hl) => void; modoIcone?: boolean }) {
  usarVersao(prefixo || undefined);
  const [aberto, setAberto] = useState(false);
  const [busca, setBusca] = useState("");
  const [corFiltro, setCorFiltro] = useState("");
  const [editandoNota, setEditandoNota] = useState<string | null>(null);
  const [notaTxt, setNotaTxt] = useState("");
  /* Marcar na lei como no papel (Jon 2026-12-24 10:51): no painel
     da lei (modoIcone), escolher a cor ATIVA o modo marcar sobre o
     texto (marca-texto seguindo a linha ou caneta, traco de
     caderno do S-159) — antes a cor so filtrava a lista e o
     desenho ficava escondido na barra Comentarios. */
  const [instrumento, setInstrumento] = useState<"marcador" | "desenho" | "sublinhar">("marcador");
  /* S-218 (Jon 08:46): nada de 8 cores gigantes expandidas nem
     duplicadas no filtro — UM botao de cor (mostra a atual) abre
     painel compacto RGB/hexa com presets pequenos. */
  const [corAberta, setCorAberta] = useState(false);
  const [legendaAberta, setLegendaAberta] = useState(false);
  const [listaAberta, setListaAberta] = useState(false);
  const [filtroAberto, setFiltroAberto] = useState(false);
  const [corHex, setCorHex] = useState(infoCor(corAtiva).solido);
  const [marcando, setMarcando] = useState<{ cor: string;
    instrumento: "marcador" | "desenho" | "sublinhar" | "apagador" } | null>(null);
  /* Ciclo 40 (Jon 29/12 video): tocar Caneta/Marca-texto/Sublinhar
     ATIVA na hora com a cor atual e ja escreve como papel — antes
     so trocava o instrumento local e nada acontecia ao arrastar.
     Selecionar uma cor tambem ativa/escreve com ela. */
  const ativarMarcarNaLei = (cor: string,
      inst: "marcador" | "desenho" | "sublinhar" = instrumento) => {
    superficieAtiva = `${prefixo}superficie`;
    corAtiva = cor;
    setInstrumento(inst);
    if (inst === "sublinhar") espessura = 2.5;
    definirFerramenta(inst === "marcador" ? "marcador" : "desenho");
    modoEscrita = inst === "sublinhar" ? "sublinhar" : "desenho";
    setMarcando({ cor, instrumento: inst });
    setAberto(false); setCorAberta(false);
  };
  /* Borracha visivel no modo marcar (Jon 2026-12-24 10:59): a
     ferramenta apagador existia so na BarraComentarios. Aqui ela
     ativa direto, sem precisar escolher cor, e apaga o traco ao
     arrastar sobre ele (destaque de texto so tocando nele). */
  const ativarBorrachaNaLei = () => {
    superficieAtiva = `${prefixo}superficie`;
    definirFerramenta("apagador");
    setMarcando({ cor: corAtiva || "amarelo", instrumento: "apagador" });
    setAberto(false);
  };
  const sairDoMarcar = () => {
    definirFerramenta("selecionar");
    if (superficieAtiva === `${prefixo}superficie`) superficieAtiva = "";
    setMarcando(null);
  };
  const marcandoAtivo = !!marcando
    && ferramenta === (marcando.instrumento === "sublinhar" ? "desenho" : marcando.instrumento)
    && corAtiva === marcando.cor
    && superficieAtiva === `${prefixo}superficie`;
  useEffect(() => {
    if (!marcandoAtivo) return;
    const esc = (e: KeyboardEvent) => { if (e.key !== "Escape") return;
      if (corAberta) setCorAberta(false); else sairDoMarcar(); };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [marcandoAtivo, corAberta]);
  const grupos = new Map<string, Hl[]>();
  [...itens.values()].filter(h => h.scope.startsWith(prefixo))
    .sort((a, b) => a.scope.localeCompare(b.scope) || a.inicio - b.inicio)
    .forEach(h => { const g = grupos.get(h.grupo) || []; g.push(h); grupos.set(h.grupo, g); });
  const lista = [...grupos.entries()].map(([grupo, segs]) => ({ grupo, segs, cor: segs[0].cor,
    tipo: segs[0].tipo || "destaque",
    texto: segs.map(s => s.texto).join(" … "), nota: segs.find(s => s.nota)?.nota || "",
    rotulo: segs.find(s => s.rotulo)?.rotulo || "" }))
    .filter(x => (!corFiltro || corCanonica(x.cor) === corCanonica(corFiltro)) &&
      (!busca.trim() || semAcento(x.texto + " " + x.nota + " " + x.rotulo + " " + (ROTULO_TIPO[x.tipo] || ""))
        .includes(semAcento(busca.trim()))));
  const alternar = () => { if (!aberto) { setBusca(""); setCorFiltro(""); setEditandoNota(null);
    setListaAberta(false); setCorAberta(false); setFiltroAberto(false); } setAberto(v => !v); };
  const escolherFiltro = (c: string) => {
    setCorFiltro(corCanonica(corFiltro) === c ? "" : c);
    setListaAberta(true); setCorAberta(false); setFiltroAberto(false);
  };
  /* Palheta de filtro (dentro do icone de cor): Todas + pontinhos
     pequenos, sem fileira exposta no painel. */
  const palhetaFiltro = <div>
    <div className="flex flex-wrap items-center gap-1" role="group" aria-label="Filtrar por cor">
      <button type="button" onClick={() => escolherFiltro("")} aria-pressed={!corFiltro}
        title="Todas as cores" aria-label="Filtrar: todas as cores"
        className={`grid h-7 w-7 place-items-center rounded-full transition ${!corFiltro ? "bg-white text-slate-900" : "bg-white/10 text-white/70 hover:bg-white/20"}`}>
        <Layers size={15} strokeWidth={2} aria-hidden /></button>
      {Object.entries(CORES).map(([cor, info]) => <button key={cor} type="button" title={info.nome}
        aria-label={`Filtrar ${info.nome}`} aria-pressed={corCanonica(corFiltro) === cor}
        onClick={() => escolherFiltro(cor)}
        className={`grid h-7 w-7 place-items-center rounded-full transition hover:scale-110 ${corCanonica(corFiltro) === cor ? "ring-2 ring-white" : ""}`}>
        <span aria-hidden className="h-4 w-4 rounded-full border border-white/30" style={{ background: info.solido }} /></button>)}
      {[...new Set([...grupos.values()].flat().map(h => corCanonica(h.cor)))]
        .filter(c => c && !CORES[c]).map(c => <button key={c} type="button" title={`Cor personalizada ${c}`}
        aria-label={`Filtrar cor personalizada ${c}`} aria-pressed={corCanonica(corFiltro) === c}
        onClick={() => escolherFiltro(c)}
        className={`grid h-7 w-7 place-items-center rounded-full transition hover:scale-110 ${corCanonica(corFiltro) === c ? "ring-2 ring-white" : ""}`}>
        <span aria-hidden className="h-4 w-4 rounded-full border border-white/30" style={{ background: c }} /></button>)}
    </div></div>;
  const painelRef = useRef<HTMLDivElement>(null);
  /* Ciclo 48 (Jon 10:29): dock LIVRE igual a bolinha do cronometro —
     arrasta p/ qualquer lugar (mouse/dedo), posicao salva no aparelho,
     clique continua clique (limiar de 6px; arrastar NAO ativa caneta
     nem abre a lista). */
  const [dockPos, setDockPos] = useState<{ x: number; y: number } | null>(null);
  const dockArrasto = useRef<{ x: number; y: number; dx: number; dy: number; moveu: boolean;
    acao: "lista" | "caneta" | null } | null>(null);
  const dockArrastou = useRef(false);
  /* Ciclo 49 (Jon 11:08 lapis nao abre): a captura no pointerdown
     redirecionava o click ao contenedor e o onClick do botao nunca
     disparava. Agora captura so apos o limiar; clique sem arrasto
     executa no pointerup e o click seguinte e suprimido 1x. */
  const dockSuprimirClique = useRef(0);
  const acaoDock = (acao: "lista" | "caneta") => {
    if (acao === "lista") { setAberto(v => !v); setListaAberta(true); }
    else if (marcandoAtivo) sairDoMarcar();
    else ativarMarcarNaLei(corAtiva, "desenho"); };
  const cliqueDock = (acao: "lista" | "caneta") => (e: { detail: number }) => {
    if (dockArrastou.current) return;
    if (e.detail > 0 && Date.now() - dockSuprimirClique.current < 700) return;
    acaoDock(acao); };
  const limitarDock = (x: number, y: number) => ({
    x: Math.max(4, Math.min(x, window.innerWidth - 60)),
    y: Math.max(4, Math.min(y, window.innerHeight - 104)) });
  useEffect(() => {
    try { const bruto = localStorage.getItem("editalize_dock_anotacoes_pos");
      if (bruto) { const pos = JSON.parse(bruto);
        if (Number.isFinite(pos?.x) && Number.isFinite(pos?.y))
          setDockPos(limitarDock(pos.x, pos.y)); } } catch {}
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  /* S-735 (John 20:08): dock MOVEL igual a bolinha, tambem dentro
     da lei expandida. Posicao salva reclampada ao girar/expandir
     p/ nunca ficar fora da tela ou atras do menu inferior. */
  useEffect(() => {
    const reclamparDock = () => setDockPos(pos => pos ? limitarDock(pos.x, pos.y) : pos);
    window.addEventListener("resize", reclamparDock);
    document.addEventListener("fullscreenchange", reclamparDock);
    return () => { window.removeEventListener("resize", reclamparDock);
      document.removeEventListener("fullscreenchange", reclamparDock); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  /* Ciclo 47: dock lateral discreto + drawer; fullscreen porta
     dock/drawer/barra p/ dentro do elemento em tela inteira. */
  const [elementoTelaInteira, setElementoTelaInteira] = useState<Element | null>(null);
  useEffect(() => { const f = () => setElementoTelaInteira(document.fullscreenElement);
    f(); document.addEventListener("fullscreenchange", f);
    return () => document.removeEventListener("fullscreenchange", f); }, []);
  useEffect(() => {
    if (!aberto || !modoIcone) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setAberto(false); };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [aberto, modoIcone]);
  /* modo caneta explicito: leitura sem selecao de texto */
  useEffect(() => {
    if (!modoIcone) return;
    document.documentElement.classList.toggle("modo-caneta-lei", marcandoAtivo);
    return () => document.documentElement.classList.remove("modo-caneta-lei");
  }, [modoIcone, marcandoAtivo]);
  const ir = (segs: Hl[]) => {
    if (modoIcone) setAberto(false);
    if (onIr) { onIr(segs[0]); return; }
    (document.querySelector(`[data-destaque-id="${segs[0].id}"]`) ||
     document.querySelector(`[data-anotacao-id="${segs[0].id}"]`))
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  };
  const corpo = aberto && <div className={modoIcone ? "p-4" : "border-t border-slate-100 p-4"}>
      {(modoIcone || listaAberta) && <div data-lista-marcacoes className={modoIcone ? "" : "mt-3 border-t border-slate-100 pt-3"}>
      <div className="relative flex flex-wrap items-center gap-2">
        <input type="search" enterKeyHint="search" autoComplete="off" value={busca} onChange={e => setBusca(e.target.value)} aria-label="Buscar nos destaques" placeholder="Buscar nos destaques…"
          className="h-11 min-w-0 flex-1 basis-40 rounded-xl border border-slate-200 px-3 text-[15px] text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
        {<button type="button" data-icone-paleta-filtro aria-expanded={filtroAberto}
          aria-label="Filtrar marcações por cor" title="Filtrar por cor"
          onClick={() => setFiltroAberto(v => !v)}
          className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-600 transition hover:bg-slate-50">
          <Palette size={17} strokeWidth={1.75} aria-hidden /></button>}
        {filtroAberto && <div data-palheta-filtro role="dialog" aria-label="Filtrar por cor"
          className="absolute right-0 top-full z-30 mt-1.5 w-[min(248px,calc(100vw-48px))] rounded-2xl bg-[#2B2733] p-3 shadow-2xl ring-1 ring-white/10">
          {palhetaFiltro}</div>}
      </div>
      {corFiltro && <button type="button" onClick={() => setCorFiltro("")}
        title="Limpar filtro" aria-label={`Limpar filtro ${infoCor(corFiltro).nome}`}
        className="mt-2 flex min-h-[32px] items-center gap-1.5 rounded-full bg-slate-100 px-2.5 text-[12px] font-bold text-slate-700 transition hover:bg-slate-200">
        <span aria-hidden className="h-3.5 w-3.5 rounded-full border border-black/20"
          style={{ background: infoCor(corFiltro).solido }} />
        <X size={13} strokeWidth={2.5} aria-hidden /></button>}
      {lista.length === 0 ? <div className="mt-3 text-justify text-[15px] leading-[1.65] text-slate-500">
        <p>{grupos.size === 0 ? "Nenhum destaque ainda. Selecione um trecho do texto e escolha a cor." : "Nenhum destaque com esse filtro."}</p>
        {grupos.size > 0 && <button type="button" onClick={() => { setBusca(""); setCorFiltro(""); }}
          title="Limpar busca e filtro" aria-label="Limpar busca e filtro"
          className="mt-1 grid h-11 w-11 place-items-center rounded-xl text-violet-700 transition hover:bg-violet-50">
          <Undo2 size={17} strokeWidth={1.75} aria-hidden /></button>}
      </div> :
        <ul className={`mt-2 ${modoIcone ? "space-y-2" : "max-h-[380px] divide-y divide-slate-100 overflow-y-auto"}`}>
          {lista.map(x => <li key={x.grupo} data-card-anotacao className={modoIcone ? "rounded-2xl border border-slate-200 bg-white p-3 shadow-sm" : "py-3"}>
            <div className="flex items-start gap-2">
              <span aria-hidden className="mt-1.5 h-4 w-4 shrink-0 rounded"
                style={{ background: infoCor(x.cor).fundo, borderBottom: `2px solid ${infoCor(x.cor).borda}` }} />
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span data-tag-artigo className="rounded-full bg-violet-50 px-2 py-0.5 text-[11px] font-bold text-violet-700 ring-1 ring-violet-200">{x.rotulo || ROTULO_TIPO[x.tipo] || "Destaque"}</span>
                  {x.rotulo && <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">{ROTULO_TIPO[x.tipo] || "Destaque"}</span>}
                </div>
                <div className="mt-1 text-justify text-[15px] leading-[1.65] text-slate-800">{x.texto}</div>
                {x.nota && editandoNota !== x.grupo && <div className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-justify text-[13px] leading-5 text-amber-900">{x.nota}</div>}
                {editandoNota === x.grupo && <div className="mt-1">
                  <textarea value={notaTxt} onChange={e => setNotaTxt(e.target.value)} rows={2} autoFocus
                    aria-label="Editar nota" className="w-full rounded-xl border border-slate-200 p-3 text-[15px] leading-[1.65] text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
                  <div className="mt-2 flex gap-2">
                    <button type="button" title="Salvar nota" aria-label="Salvar nota"
                      className="grid h-11 w-11 place-items-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-700"
                      onClick={() => { salvarNotaGrupo(x.grupo, notaTxt.trim()); setEditandoNota(null); }}>
                      <Check size={17} strokeWidth={2.5} aria-hidden /></button>
                    <button type="button" title="Cancelar" aria-label="Cancelar edição da nota"
                      className="grid h-11 w-11 place-items-center rounded-xl text-slate-500 transition hover:bg-slate-100"
                      onClick={() => setEditandoNota(null)}>
                      <X size={17} strokeWidth={2} aria-hidden /></button>
                  </div></div>}
                <div className="mt-2 flex flex-wrap gap-1">
                  <button type="button" onClick={() => ir(x.segs)}
                    title="Ir ao trecho" aria-label="Ir ao trecho"
                    className="grid h-11 w-11 place-items-center rounded-xl text-violet-700 transition hover:bg-violet-50">
                    <Crosshair size={17} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" onClick={() => { setEditandoNota(x.grupo); setNotaTxt(x.nota); }}
                    title={x.nota ? "Editar nota" : "Adicionar nota"}
                    aria-label={x.nota ? "Editar nota" : "Adicionar nota"}
                    className="grid h-11 w-11 place-items-center rounded-xl text-slate-600 transition hover:bg-slate-100">
                    <StickyNote size={17} strokeWidth={1.75} aria-hidden /></button>
                  <button type="button" onClick={() => removerGrupo(x.grupo)}
                    title="Remover marcação" aria-label="Remover marcação"
                    className="grid h-11 w-11 place-items-center rounded-xl text-red-600 transition hover:bg-red-50">
                    <Trash2 size={17} strokeWidth={1.75} aria-hidden /></button>
                </div>
              </div>
            </div>
          </li>)}
        </ul>}
      </div>}
    </div>;
  if (modoIcone) {
    const btnDock = "relative grid h-11 w-11 place-items-center rounded-full transition";
    const btnBarra = "grid h-9 w-9 shrink-0 place-items-center rounded-full transition sm:h-10 sm:w-10";
    const conteudo = <div ref={painelRef} data-marcador-ui>
    {/* dock lateral recolhido: anotacoes (badge) + caneta */}
    <div data-dock-anotacoes data-dock-livre role="toolbar" aria-label="Anotações da lei (arraste para mover)"
      title="Arraste para mover"
      onPointerDown={e => { if (!e.isPrimary || (e.pointerType === "mouse" && e.button !== 0)) return;
        const r = e.currentTarget.getBoundingClientRect();
        const alvo = (e.target as Element).closest?.("[data-dock-lista],[data-dock-caneta]");
        dockArrasto.current = { x: e.clientX, y: e.clientY, dx: r.left, dy: r.top, moveu: false,
          acao: alvo?.hasAttribute("data-dock-caneta") ? "caneta"
            : alvo?.hasAttribute("data-dock-lista") ? "lista" : null };
        dockArrastou.current = false; }}
      onPointerMove={e => { const a = dockArrasto.current; if (!a) return;
        if (!a.moveu && Math.hypot(e.clientX - a.x, e.clientY - a.y) < 6) return;
        if (!a.moveu) { try { e.currentTarget.setPointerCapture(e.pointerId); } catch {} }
        a.moveu = true; dockArrastou.current = true;
        setDockPos(limitarDock(a.dx + e.clientX - a.x, a.dy + e.clientY - a.y)); }}
      onPointerUp={() => { const a = dockArrasto.current; dockArrasto.current = null;
        if (!a) return;
        if (a.moveu) { setDockPos(pos => { if (pos) { try {
          localStorage.setItem("editalize_dock_anotacoes_pos", JSON.stringify(pos)); } catch {} } return pos; });
          setTimeout(() => { dockArrastou.current = false; }, 0); }
        else if (a.acao) { dockSuprimirClique.current = Date.now(); acaoDock(a.acao); } }}
      onPointerCancel={() => { dockArrasto.current = null; dockArrastou.current = false; }}
      style={dockPos ? { left: dockPos.x, top: dockPos.y } : undefined}
      className={`fixed z-40 flex touch-none select-none flex-col gap-1 rounded-full border border-slate-200 bg-white/95 p-1 shadow-md backdrop-blur ${dockPos ? "" : "right-3 top-1/2 -translate-y-1/2"}`}>
      <button type="button" data-dock-lista aria-expanded={aberto}
        title={`${titulo} (${grupos.size})`} aria-label={`${titulo}: ${grupos.size} ${grupos.size === 1 ? "anotação" : "anotações"}`}
        onClick={cliqueDock("lista")}
        className={`${btnDock} ${aberto ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <ListChecks size={18} strokeWidth={1.75} aria-hidden />
        {grupos.size > 0 && <span aria-hidden className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-amber-300 px-0.5 text-[10px] font-extrabold leading-none text-slate-900">{grupos.size}</span>}
      </button>
      <button type="button" data-dock-caneta aria-pressed={marcandoAtivo}
        title="Caneta" aria-label="Caneta: desenho livre sobre a lei"
        onClick={cliqueDock("caneta")}
        className={`${btnDock} ${marcandoAtivo ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <Pencil size={18} strokeWidth={1.75} aria-hidden />
      </button>
    </div>
    {/* drawer lateral de anotacoes desta lei */}
    {aberto && <>
      <div aria-hidden onClick={() => setAberto(false)}
        className="fixed inset-0 z-40 bg-slate-900/25" />
      <aside data-drawer-anotacoes role="dialog" aria-label={titulo}
        className="fixed inset-y-0 right-0 z-50 flex w-[min(360px,92vw)] flex-col border-l border-slate-200 bg-white shadow-xl">
        <div className="flex items-center gap-2 border-b border-slate-100 py-2 pl-4 pr-2">
          <span className="min-w-0 flex-1 truncate text-[15px] font-bold text-slate-800">{titulo}</span>
          <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[12px] font-bold text-slate-600">{grupos.size}</span>
          <button type="button" aria-label="Fechar anotações" title="Fechar"
            onClick={() => setAberto(false)}
            className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 transition hover:bg-slate-100">
            <X size={17} strokeWidth={1.75} aria-hidden /></button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">{corpo}</div>
      </aside>
    </>}
    {/* barra fina do modo caneta: sem banner, so icones + Concluir */}
    {marcandoAtivo && marcando && <div data-barra-caneta role="toolbar"
      aria-label="Ferramentas de desenho"
      className="fixed bottom-[84px] left-1/2 z-50 flex w-[min(430px,calc(100vw-12px))] max-w-[calc(100vw-12px)] -translate-x-1/2 flex-col items-center justify-center gap-1 rounded-[20px] border border-[#3B3556] bg-[#1E1B2E]/97 px-1.5 py-1.5 shadow-lg backdrop-blur sm:bottom-5 sm:w-auto sm:flex-row sm:flex-wrap sm:rounded-full sm:py-1">
      {/* S-673 (John 30/12 design mobile horrivel): era pill
          rounded-full com ~700px de conteudo quebrando em 3
          fileiras = oval gigante cobrindo a lei. Mobile: 2
          fileiras compactas (ferramentas+desfazer/refazer/? e
          cores+espessura+Concluir), cabem em 320px; desktop
          volta a pill de 1 fileira. Nenhuma funcao removida. */}
      <span className="flex items-center gap-0.5 sm:contents">
      <button type="button" data-barra-caneta-btn aria-pressed={marcando.instrumento === "desenho"}
        title="Caneta" aria-label="Caneta"
        onClick={() => ativarMarcarNaLei(corAtiva, "desenho")}
        className={`${btnBarra} ${marcando.instrumento === "desenho" ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <Pencil size={17} strokeWidth={1.75} aria-hidden /></button>
      <button type="button" data-barra-marcador aria-pressed={marcando.instrumento === "marcador"}
        title="Marca-texto livre" aria-label="Marca-texto livre"
        onClick={() => ativarMarcarNaLei(corAtiva, "marcador")}
        className={`${btnBarra} ${marcando.instrumento === "marcador" ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <Paintbrush size={17} strokeWidth={1.75} aria-hidden /></button>
      <button type="button" data-barra-sublinhar aria-pressed={marcando.instrumento === "sublinhar"}
        title="Sublinhar livre" aria-label="Sublinhar livre"
        onClick={() => ativarMarcarNaLei(corAtiva, "sublinhar")}
        className={`${btnBarra} ${marcando.instrumento === "sublinhar" ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <Underline size={17} strokeWidth={1.75} aria-hidden /></button>
      <button type="button" data-borracha-na-lei aria-pressed={marcando.instrumento === "apagador"}
        title="Borracha" aria-label="Borracha: apagar qualquer marcação onde passar"
        onClick={ativarBorrachaNaLei}
        className={`${btnBarra} ${marcando.instrumento === "apagador" ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
        <Eraser size={17} strokeWidth={1.75} aria-hidden /></button>
      <span aria-hidden className="mx-0.5 hidden h-5 w-px shrink-0 bg-white/15 sm:block" />
      <button type="button" data-chip-desfazer onClick={() => desfazer(prefixo)}
        disabled={historico.length === 0 && grupos.size === 0}
        aria-label="Desfazer (Ctrl+Z)" title="Desfazer (Ctrl+Z)"
        className={`${btnBarra} text-slate-300 hover:bg-white/10 disabled:opacity-35`}>
        <Undo2 size={16} strokeWidth={1.75} aria-hidden /></button>
      <button type="button" data-chip-refazer onClick={() => refazer()}
        disabled={historicoRefazer.length === 0}
        aria-label="Refazer (Ctrl+Y)" title="Refazer (Ctrl+Y)"
        className={`${btnBarra} text-slate-300 hover:bg-white/10 disabled:opacity-35`}>
        <Redo2 size={16} strokeWidth={1.75} aria-hidden /></button>
      <span className="relative shrink-0">
      <button type="button" data-barra-legenda aria-expanded={legendaAberta}
        title="Legenda" aria-label="Legenda das ferramentas"
        onClick={() => setLegendaAberta(v => !v)}
        className={`${btnBarra} text-slate-300 hover:bg-white/10 ${legendaAberta ? "bg-violet-600 text-white" : ""}`}>
        <span aria-hidden className="text-[15px] font-extrabold leading-none">?</span></button>
      {legendaAberta && <div data-painel-legenda role="dialog" aria-label="Legenda das ferramentas"
        className="fixed bottom-[196px] left-1/2 z-[70] w-[248px] max-w-[calc(100vw-16px)] -translate-x-1/2 rounded-2xl bg-[#2B2733] p-3 text-[13px] leading-6 text-[#e7e5f4] shadow-2xl ring-1 ring-white/10 sm:bottom-[84px]">
        <p><Pencil size={13} className="mr-1.5 inline" aria-hidden />Caneta: desenho livre</p>
        <p><Paintbrush size={13} className="mr-1.5 inline" aria-hidden />Marca-texto: segue a linha</p>
        <p><Underline size={13} className="mr-1.5 inline" aria-hidden />Sublinhar livre</p>
        <p><Eraser size={13} className="mr-1.5 inline" aria-hidden />Borracha: apaga onde passar</p>
        <p><Undo2 size={13} className="mr-1.5 inline" aria-hidden />Desfazer · <Redo2 size={13} className="mx-0.5 inline" aria-hidden />Refazer</p>
        <p>P/M/G: espessura · +: cor personalizada</p>
      </div>}
      </span>
      </span>
      <span className="flex flex-wrap items-center justify-center gap-0.5 sm:contents">
      <span className="flex shrink-0 items-center" role="group" aria-label="Cores">
      {PALETA_SEMANTICA.map(cor => <button key={cor} type="button"
        title={CORES[cor].nome} aria-label={`Escrever de ${CORES[cor].nome}`}
        aria-pressed={corAtiva === cor}
        onClick={() => ativarMarcarNaLei(cor, marcando.instrumento === "apagador" ? instrumento : marcando.instrumento)}
        className="grid h-9 w-[28px] shrink-0 place-items-center rounded-full transition hover:scale-110 sm:h-10 sm:w-8">
        <span aria-hidden className={`h-5 w-5 rounded-full border ${corAtiva === cor ? "border-violet-700 ring-2 ring-violet-400" : "border-black/20"}`}
          style={{ background: CORES[cor].solido }} /></button>)}
      </span>
      <span className="relative shrink-0">
      <button type="button" data-botao-cor aria-expanded={corAberta}
        title="Cor personalizada" aria-label="Cor personalizada"
        onClick={() => { setCorHex(infoCor(corAtiva).solido); setCorAberta(v => !v); }}
        className={`${btnBarra} w-[28px] text-slate-300 hover:bg-white/10 sm:w-8 ${corAberta ? "bg-violet-600 text-white" : ""}`}>
        <Plus size={15} strokeWidth={2.25} aria-hidden /></button>
      {corAberta && <div data-painel-cor role="dialog" aria-label="Cor personalizada"
        className="fixed bottom-[196px] left-1/2 z-[70] w-[190px] max-w-[calc(100vw-16px)] -translate-x-1/2 rounded-2xl bg-[#2B2733] p-3 shadow-2xl ring-1 ring-white/10 sm:bottom-[84px]">
        <RodaCor tamanho={100} cor={/^#[0-9a-f]{6}$/i.test(corHex) ? corHex : "#8b5cf6"}
          onCor={setCorHex}
          onSoltar={c => { setCorAberta(false); ativarMarcarNaLei(c, marcando.instrumento === "apagador" ? instrumento : marcando.instrumento); }} />
        <div className="mt-2 flex items-center gap-1.5">
          <span aria-hidden className="h-5 w-5 shrink-0 rounded-full ring-1 ring-white/20" style={{ background: corHex }} />
          <input value={corHex} onChange={e => setCorHex(e.target.value)} aria-label="Código hex da cor" spellCheck={false} autoComplete="off" autoCapitalize="characters"
            className="h-11 min-w-0 flex-1 rounded-xl border border-[#3B3556] bg-transparent px-2 text-xs font-bold uppercase text-[#e7e5f4] outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
          <button type="button" data-aplicar-cor-custom disabled={!/^#[0-9a-f]{6}$/i.test(corHex)}
            onClick={() => { setCorAberta(false); ativarMarcarNaLei(corHex.toLowerCase(), marcando.instrumento === "apagador" ? instrumento : marcando.instrumento); }}
            aria-label="Aplicar cor" title="Aplicar cor"
            className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-500 disabled:opacity-40">
            <Check size={17} strokeWidth={2.5} aria-hidden /></button>
        </div>
      </div>}
      </span>
      <span className="flex shrink-0 items-center" role="group" aria-label="Espessura da caneta">
      {([["P", 2], ["M", 3.5], ["G", 6]] as const).map(([rotuloE, e]) =>
        <button key={rotuloE} type="button" data-chip-espessura aria-pressed={espessura === e}
          aria-label={`Espessura ${rotuloE === "P" ? "fina" : rotuloE === "M" ? "média" : "grossa"}`}
          title={`Espessura ${rotuloE}`}
          onClick={() => { espessura = e; avisar(); }}
          className={`grid h-9 w-[26px] shrink-0 place-items-center rounded-full text-[12px] font-extrabold transition sm:h-10 sm:w-8 ${espessura === e ? "bg-violet-600 text-white" : "text-slate-300 hover:bg-white/10"}`}>
          {rotuloE}</button>)}
      </span>
      <button type="button" data-barra-concluir onClick={sairDoMarcar}
        aria-label="Concluir (Esc)" title="Concluir (Esc)"
        className="h-9 shrink-0 rounded-full bg-violet-600 px-2.5 text-[12px] font-bold text-white transition hover:bg-violet-500 sm:h-10 sm:px-3.5 sm:text-[13px]">
        Concluir</button>
      </span>
    </div>}
  </div>;
    return elementoTelaInteira ? createPortal(conteudo, elementoTelaInteira) : conteudo;
  }
  return <div data-marcador-ui className="mt-3 rounded-2xl border border-slate-200 bg-white">
    <div className="flex items-center gap-1 py-1 pl-4 pr-2">
      <button type="button" onClick={alternar} aria-expanded={aberto}
        className="flex min-h-[44px] min-w-0 flex-1 items-center gap-2 text-left text-[15px] font-bold text-slate-800">
        <Highlighter size={16} strokeWidth={1.75} aria-hidden className="shrink-0 text-violet-600" />
        <span className="min-w-0 truncate">{titulo}</span>
        <span className="shrink-0 text-slate-400">{aberto ? <ChevronUp size={16} strokeWidth={1.75} /> : <ChevronDown size={16} strokeWidth={1.75} />}</span>
      </button>
      {aberto && (historico.length > 0 || grupos.size > 0) && <button type="button" data-desfazer-cabecalho
        aria-label="Desfazer última marcação" title="Desfazer"
        onClick={() => desfazer(prefixo)}
        className="grid h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-500 transition hover:bg-slate-100">
        <Undo2 size={17} strokeWidth={1.75} aria-hidden /></button>}
      {aberto && <button type="button" data-icone-marcacoes aria-expanded={listaAberta}
        aria-label={`Marcações (${grupos.size})`} title="Ver marcações"
        onClick={() => setListaAberta(v => !v)}
        className={`relative grid h-11 w-11 shrink-0 place-items-center rounded-xl transition ${listaAberta ? "bg-violet-100 text-violet-700" : "text-slate-500 hover:bg-slate-100"}`}>
        <ListChecks size={18} strokeWidth={1.75} aria-hidden />
        {grupos.size > 0 && <span aria-hidden className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-amber-300 px-0.5 text-[10px] font-extrabold leading-none text-slate-900">{grupos.size}</span>}
      </button>}
    </div>
    {corpo}
  </div>;
}

/* =====================================================================
   Barra "Comentários" estilo Foxit: botão discreto abre o leque de
   ferramentas; fechar volta ao visual limpo. A camada de anotações
   espaciais (nota/caixa/balão/desenho/área) fica sobre o conteúdo,
   ancorada na linha/bloco mais próximo para acompanhar zoom e filtro.
   ===================================================================== */
type Geo = { x: number; y: number; ancora?: string; dy?: number;
  w?: number; h?: number; pontos?: [number, number][]; espessura?: number;
  marcador?: boolean };
const lerGeo = (h: Hl): Geo => { try { return JSON.parse(h.dados || "{}"); } catch { return { x: 0, y: 0 }; } };
const DICAS: Record<string, string> = {
  mao: "Arraste para rolar sem selecionar texto nem marcar alternativa.",
  selecionar: "Selecione um trecho para destacar, ou toque numa anotação para editar.",
  destaque: "Selecione o trecho: o destaque entra na hora, na cor escolhida.",
  sublinhado: "Selecione o trecho para sublinhar na cor escolhida.",
  tachado: "Selecione o trecho para tachar na cor escolhida.",
  ondulado: "Selecione o trecho para o sublinhado ondulado na cor escolhida.",
  nota: "Toque no ponto do texto onde quer deixar a nota.",
  caixa: "Toque onde quer a caixa e escreva sua anotação.",
  balao: "Toque onde quer o balão de comentário e escreva.",
  desenho: "Desenhe com o dedo ou o mouse sobre o texto: circule o comando, elimine alternativa, anote na margem.",
  marcador: "Arraste sobre a linha: o marca-texto segue a linha do texto.",
  area: "Arraste para destacar uma área retangular.",
  apagador: "Arraste/rabisque sobre o traço para apagar, ou toque numa anotação.",
  pesquisar: "Digite um termo e destaque todas as ocorrências visíveis de uma vez.",
};

export function BarraComentarios({ superficie, rotulo = "", prefixoBusca, emFaixa = false }:
  { superficie: string; rotulo?: string; prefixoBusca: string; emFaixa?: boolean }) {
  usarVersao(superficie);
  const [aberto, setAberto] = useState(false);
  const [grupoAtivo, setGrupoAtivo] = useState("Marcar");
  const [termo, setTermo] = useState("");
  const [msg, setMsg] = useState("");
  useEffect(() => { instalarListeners(); garantirCarga(); }, []);
  useEffect(() => { if (superficieAtiva !== superficie) definirFerramenta("selecionar"); }, [superficie]);
  const fechar = () => { setAberto(false); setMsg(""); definirFerramenta("selecionar");
    if (superficieAtiva === superficie) superficieAtiva = ""; };
  const abrir = () => { setAberto(true); superficieAtiva = superficie; };
  /* S-175 (Jon 16:53 "Velho isso ta muito ruim" + "tem intens que
     n funcionam"): o painel nascia dentro da fileira estreita do
     selo, espremido, rotulo cortado e cobrindo a questao — escolher
     a ferramenta nao liberava a tela para usa-la. Agora: folha
     inferior compacta em largura inteira no celular, abas
     Marcar/Escrever/Apagar, rotulo inteiro sem corte, cores
     visiveis sem toque extra; ao escolher, o painel recolhe para
     um chip da ferramenta ativa (Trocar/Sair) e a questao fica
     livre. Nada removido: 14 ferramentas + desfazer + cores. */
  const grupos: { titulo: string; ferramentas: { id: Ferramenta; rotulo: string; curto: string; Icone: any; cor: string }[] }[] = [
    { titulo: "Marcar", ferramentas: [
      { id: "destaque", rotulo: "Destaque", curto: "Destaque", Icone: Highlighter, cor: "text-amber-500" },
      { id: "sublinhado", rotulo: "Sublinhado", curto: "Sublinha", Icone: Underline, cor: "text-emerald-500" },
      { id: "tachado", rotulo: "Tachado", curto: "Risca", Icone: Strikethrough, cor: "text-rose-500" },
      { id: "ondulado", rotulo: "Ondulado", curto: "Ondula", Icone: Waves, cor: "text-cyan-500" },
      { id: "marcador", rotulo: "Marca-texto (segue a linha)", curto: "Marcador", Icone: Paintbrush, cor: "text-amber-400" },
      { id: "area", rotulo: "Destacar área", curto: "Área", Icone: Square, cor: "text-teal-500" } ] },
    { titulo: "Escrever", ferramentas: [
      { id: "nota", rotulo: "Nota", curto: "Nota", Icone: StickyNote, cor: "text-yellow-500" },
      { id: "caixa", rotulo: "Caixa de texto", curto: "Caixa", Icone: SquareDashed, cor: "text-indigo-500" },
      { id: "balao", rotulo: "Balão", curto: "Balão", Icone: MessageSquare, cor: "text-fuchsia-500" },
      { id: "desenho", rotulo: "Caneta", curto: "Caneta", Icone: Pencil, cor: "text-orange-500" } ] },
    { titulo: "Apagar", ferramentas: [
      { id: "apagador", rotulo: "Apagador", curto: "Borracha", Icone: Eraser, cor: "text-pink-500" },
      { id: "mao", rotulo: "Mão", curto: "Mão", Icone: Hand, cor: "text-sky-500" },
      { id: "selecionar", rotulo: "Selecionar", curto: "Cursor", Icone: MousePointer2, cor: "text-violet-500" },
      { id: "pesquisar", rotulo: "Pesquisar & destacar", curto: "Lupa", Icone: Search, cor: "text-blue-500" } ] },
  ];
  const todas = grupos.flatMap(g => g.ferramentas);
  const ativaInfo = todas.find(f => f.id === ferramenta);
  const mostraCores = ["destaque", "sublinhado", "tachado", "ondulado", "nota",
    "caixa", "balao", "desenho", "marcador", "area", "pesquisar"].includes(ferramenta);
  const escolher = (id: Ferramenta) => {
    superficieAtiva = superficie; setMsg(""); definirFerramenta(id);
    if (id === "desenho") modoEscrita = "desenho";
    if (id !== "pesquisar") setAberto(false); // recolhe: questao livre p/ usar
  };
  const cores = mostraCores && <div className="flex items-center gap-1" role="group" aria-label="Cor da ferramenta">
    {Object.entries(CORES).map(([cor, info]) => <button key={cor} type="button"
      aria-label={`Cor ${info.nome}`} aria-pressed={corAtiva === cor} title={info.nome}
      onClick={() => { corAtiva = cor; avisar(); }}
      className="grid h-11 min-w-0 flex-1 place-items-center rounded-lg transition hover:bg-white/10">
      <span aria-hidden className={`h-6 w-6 rounded-full border-2 ${corAtiva === cor ? "border-white ring-2 ring-violet-300" : "border-white/25"}`}
        style={{ background: info.fundo }} /></button>)}
    {ferramenta === "desenho" && [2, 3.5, 6].map(e => <button key={e} type="button" aria-pressed={espessura === e}
      aria-label={`Espessura ${e}`} onClick={() => { espessura = e; avisar(); }}
      className={`grid h-11 w-11 shrink-0 place-items-center rounded-lg transition ${espessura === e ? "bg-violet-600/40 ring-1 ring-violet-300" : "hover:bg-white/10"}`}>
      <span className="w-5 rounded-full" style={{ height: e, background: infoCor(corAtiva).solido }} />
    </button>)}
  </div>;
  const grupo = grupos.find(g => g.titulo === grupoAtivo) || grupos[0];
  return <div data-marcador-ui className={emFaixa ? "static z-40 shrink-0" : "sticky top-2 z-40 max-w-full"}>
    <div className="flex justify-end">
      <button type="button" aria-expanded={aberto} title="Comentários" aria-label="Comentários"
        onClick={() => aberto ? fechar() : abrir()}
        className={`flex ${emFaixa ? "h-8 w-8 rounded-lg" : "h-11 w-11 rounded-xl"} justify-center items-center gap-1.5 text-sm font-bold shadow-sm transition ${
          aberto ? "bg-violet-600 text-white" : emFaixa ? "bg-violet-50 text-violet-900 ring-1 ring-violet-200 hover:bg-violet-100" : "border border-violet-200 bg-white text-violet-800 hover:border-violet-300"}`}>
        <MessageSquareText size={15} strokeWidth={1.75} />
      </button>
    </div>
    {aberto && <div role="toolbar" aria-label="Ferramentas de comentário"
      className="fixed inset-x-2 bottom-[84px] z-50 max-h-[min(72dvh,540px)] overflow-y-auto rounded-2xl bg-[#211539]/97 p-3 shadow-2xl ring-1 ring-violet-400/30 backdrop-blur sm:inset-x-auto sm:bottom-6 sm:right-6 sm:w-[380px]">
      <div className="flex items-center justify-between gap-2 pb-2">
        <span className="text-[12px] font-bold uppercase tracking-wider text-violet-200">Comentários</span>
        <button type="button" onClick={fechar} title="Fechar" aria-label="Fechar comentários"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-white/10 text-violet-50 ring-1 ring-white/15 transition hover:bg-white/20">
          <X size={16} strokeWidth={1.75} /></button>
      </div>
      <div className="grid grid-cols-3 gap-1 rounded-xl bg-white/5 p-1" role="tablist" aria-label="Grupo de ferramentas">
        {grupos.map(g => <button key={g.titulo} type="button" role="tab" aria-selected={grupoAtivo === g.titulo}
          onClick={() => setGrupoAtivo(g.titulo)}
          className={`min-h-[44px] rounded-lg px-2 text-[13px] font-bold transition ${grupoAtivo === g.titulo ? "bg-violet-600 text-white" : "text-violet-100/80 hover:bg-white/10"}`}>
          {g.titulo}</button>)}
      </div>
      <div className="mt-2 grid grid-cols-4 gap-1.5" role="group" aria-label={grupo.titulo}>
        {grupo.ferramentas.map(({ id, rotulo: r, curto, Icone, cor }) => <button key={id} type="button"
          aria-label={r} aria-pressed={ferramenta === id} title={`${r} — ${DICAS[id]}`}
          onClick={() => escolher(id)}
          className={`flex min-h-[48px] min-w-0 flex-col items-center justify-center gap-1 rounded-xl px-1 py-1.5 transition ${
            ferramenta === id ? "bg-violet-600/40 text-white ring-1 ring-violet-300" : "bg-white/5 text-violet-100/90 hover:bg-white/10"}`}>
          <Icone size={18} strokeWidth={1.75} className={cor} />
          <span className="text-center text-[11px] font-semibold leading-tight">{curto}</span>
        </button>)}
        {grupo.titulo === "Apagar" && <button type="button" title="Desfazer última anotação" aria-label="Desfazer última anotação"
          onClick={() => desfazer(prefixoBusca)}
          className="flex min-h-[48px] min-w-0 flex-col items-center justify-center gap-1 rounded-xl bg-white/5 px-1 py-1.5 text-violet-100/90 transition hover:bg-white/10 disabled:opacity-35">
          <Undo2 size={18} strokeWidth={1.75} className="text-red-400" />
          <span className="text-center text-[11px] font-semibold leading-tight">Desfazer</span>
        </button>}
      </div>
      {mostraCores && <div className="mt-2 border-t border-white/10 pt-2">{cores}</div>}
      {ferramenta === "pesquisar" && <form className="mt-2 flex flex-nowrap items-center gap-2 border-t border-white/10 pt-2"
        onSubmit={e => { e.preventDefault();
          if (termo.trim().length < 2) { setMsg("Digite pelo menos 2 letras para destacar."); return; }
          const n = pesquisarEDestacar(prefixoBusca, termo, corAtiva);
          setMsg(n ? `${n} ${n===1?'ocorrência destacada':'ocorrências destacadas'}. Desfazer volta atrás.`
                   : "Nenhuma ocorrência visível desse termo aqui."); }}>
        <input type="search" enterKeyHint="search" autoComplete="off" value={termo} onChange={e => setTermo(e.target.value)} autoFocus
          placeholder="Termo para destacar em tudo…" aria-label="Termo para pesquisar e destacar"
          className="h-11 min-w-0 flex-1 rounded-xl bg-white/10 px-3 text-[15px] text-violet-50 outline-none ring-1 ring-white/15 placeholder:text-violet-200/50 focus:ring-violet-300" />
        <button type="submit" className="flex h-11 shrink-0 items-center gap-1.5 rounded-xl bg-violet-600 px-3 text-[13px] font-bold text-white transition hover:bg-violet-500">
          <Search size={16} strokeWidth={1.75} /> Destacar</button>
      </form>}
      <p className="mt-2 px-1 text-[13px] leading-5 text-violet-100/90" role="status">{msg || DICAS[ferramenta]}</p>
    </div>}
    {!aberto && superficieAtiva === superficie && ferramenta !== "selecionar" && ativaInfo &&
      <div role="status" aria-label={`Ferramenta ativa: ${ativaInfo.rotulo}`}
        className="fixed inset-x-2 bottom-[84px] z-50 rounded-2xl bg-[#211539]/97 p-2.5 shadow-2xl ring-1 ring-violet-400/30 backdrop-blur sm:inset-x-auto sm:bottom-6 sm:right-6 sm:w-[380px]">
        <div className="flex items-center gap-2">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-violet-600/40 ring-1 ring-violet-300">
            <ativaInfo.Icone size={18} strokeWidth={1.75} className={ativaInfo.cor} /></span>
          <span className="min-w-0 flex-1">
            <span className="block text-[13px] font-bold leading-tight text-white">{ativaInfo.curto} ativo</span>
            <span className="block text-[12px] leading-tight text-violet-100/85">{DICAS[ferramenta]}</span>
          </span>
          <button type="button" onClick={abrir}
            className="min-h-[44px] shrink-0 rounded-xl bg-white/10 px-3 text-[13px] font-bold text-violet-50 ring-1 ring-white/15 transition hover:bg-white/20">Trocar</button>
          <button type="button" onClick={fechar}
            className="min-h-[44px] shrink-0 rounded-xl bg-violet-600 px-3 text-[13px] font-bold text-white transition hover:bg-violet-500">Sair</button>
        </div>
        {mostraCores && <div className="mt-1.5 border-t border-white/10 pt-1.5">{cores}</div>}
      </div>}
  </div>;
}

/** Camada espacial sobre o conteúdo. O pai deve ser position:relative. */
export function CamadaAnotacoes({ superficie, rotulo = "" }:
  { superficie: string; rotulo?: string }) {
  const versao = usarVersao(superficie);
  const camadaRef = useRef<HTMLDivElement>(null);
  const [altura, setAltura] = useState(0);
  const [topos, setTopos] = useState<Record<string, number>>({});
  const [rascunho, setRascunho] = useState<Geo | null>(null); // só área
  const [editor, setEditor] = useState<{ id: string | null; tipo: TipoAnotacao;
    geo: Geo; texto: string } | null>(null);
  const arrasto = useRef<{ x: number; y: number; pontos: [number, number][];
    rolagem: HTMLElement | null; ultimoX: number; ultimoY: number;
    largura?: number; ret?: { left: number; top: number; width: number; larguraLayout?: number; escalaY?: number };
    desenhadosAte?: number } | null>(null);
  /* Ciclo 44 (Jon 20:26 travando muito caneta/borracha): gesto NAO
     passa por estado React. Rascunho e indicador sao DOM direto via
     ref (append incremental + flush em requestAnimationFrame, no
     maximo 1 pintura por frame); borracha acumula o caminho e apaga
     em lote 1x por frame. Antes cada pointermove rerenderizava a
     camada inteira, remedindo ancoras e recalculando todos os tracos. */
  const rascunhoCanvasRef = useRef<HTMLCanvasElement>(null);
  const indicadorRef = useRef<HTMLDivElement>(null);
  const rafRef = useRef(0);
  const previewBorrachaRef = useRef<HTMLElement | null>(null);
  const filaBorrachaRef = useRef<{ x: number; y: number; clientX: number; clientY: number }[]>([]);
  /* S-736 (John 20:18 traco deslocado na lei expandida): altura e
     coordenadas do desenho sao px de LAYOUT. O retangulo visual
     (getBoundingClientRect) muda com zoom/escala do expandido;
     misturar os dois escalava rascunho e traco salvo longe do
     dedo/cursor. Conversao sempre dividindo pela escala visual
     (rect/offset) e altura remedida de offsetHeight. */
  const alturaLayoutRef = useRef(0);

  const espaciais = useMemo(() => [...itens.values()].filter(h => h.scope === superficie &&
    ["nota", "caixa", "balao", "desenho", "area"].includes(h.tipo || "")),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [versao, superficie]);
  const espaciaisRef = useRef(espaciais); espaciaisRef.current = espaciais;
  const toposRef = useRef(topos); toposRef.current = topos;
  const ativa = superficieAtiva === superficie;
  const captura = ativa && ["mao", "nota", "caixa", "balao", "desenho", "marcador", "area", "apagador"].includes(ferramenta);
  const cursorAtual = !captura ? undefined : ferramenta === "mao" ? "grab"
    : ["desenho", "marcador", "apagador"].includes(ferramenta) ? cursorFerramenta() : "crosshair";

  useLayoutEffect(() => {
    const camada = camadaRef.current; const pai = camada?.parentElement; if (!pai) return;
    const medir = () => {
      const base = pai.getBoundingClientRect();
      const alturaLayout = pai.offsetHeight || base.height;
      const escalaVisualY = alturaLayout > 0 ? base.height / alturaLayout : 1;
      if (Math.abs(alturaLayout - alturaLayoutRef.current) > 1) {
        alturaLayoutRef.current = alturaLayout; setAltura(alturaLayout);
      }
      const novos: Record<string, number> = {};
      pai.querySelectorAll<HTMLElement>("[data-anotacao-ancora], [id^='ln-']").forEach(el => {
        const chave = el.dataset.anotacaoAncora || el.id;
        novos[chave] = (el.getBoundingClientRect().top - base.top)
          / (escalaVisualY || 1);
      });
      setTopos(prev => {
        const chaves = Object.keys(novos);
        if (chaves.length === Object.keys(prev).length
            && chaves.every(k => Math.abs((prev[k] ?? -1e9) - novos[k]) < 1)) return prev;
        return novos;
      });
    };
    medir();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(medir) : null;
    ro?.observe(pai);
    window.addEventListener("resize", medir);
    /* S-736: expandir/girar/zoom muda a escala visual e a altura
       real sem sempre disparar RO/resize — remediar tambem nesses
       eventos para o SVG/canvas nunca escalarem o traco. */
    document.addEventListener("fullscreenchange", medir);
    const vv = typeof window !== "undefined" ? window.visualViewport : null;
    vv?.addEventListener("resize", medir);
    vv?.addEventListener("scroll", medir);
    return () => { ro?.disconnect(); window.removeEventListener("resize", medir);
      document.removeEventListener("fullscreenchange", medir);
      vv?.removeEventListener("resize", medir);
      vv?.removeEventListener("scroll", medir); };
    // ciclo 44: medir so mount/resize/RO — nunca a cada render/gesto
  }, [superficie]);

  const topoDe = (g: Geo, mapa: Record<string, number> = topos): number | null => {
    if (!g.ancora) return g.y;
    return g.ancora in mapa ? mapa[g.ancora] + (g.dy || 0) : null; // âncora fora do filtro: esconde
  };
  /* tracos prontos p/ render: geo parseada + caminho 1x por
     versao/topos, nao a cada render (ciclo 44) */
  /* ciclo 45: caminho memoizado por identidade do item — flush
     da borracha rerenderiza, mas traco intocado (mesmo objeto)
     nao recalcula lerGeo/caminhoSuave de novo */
  const cacheRenderRef = useRef(new Map<string, { h: Hl; topo: number | null;
    g: Geo; d: string }>());
  const renderizaveis = useMemo(() => {
    const cache = cacheRenderRef.current;
    if (cache.size > espaciais.length * 2 + 50) cache.clear();
    return espaciais.map(h => {
      const topoCache = cache.get(h.id);
      const g = topoCache && topoCache.h === h ? topoCache.g : lerGeo(h);
      const topo = topoDe(g);
      if (topoCache && topoCache.h === h && topoCache.topo === topo)
        return { h, g, topo, d: topoCache.d };
      const d = h.tipo === "desenho" && topo !== null
        ? caminhoSuave(g.pontos || [], topo - g.y) : "";
      cache.set(h.id, { h, topo, g, d });
      return { h, g, topo, d };
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [espaciais, topos]);
  const ponto = (e: { clientX: number; clientY: number }) => {
    const r = arrasto.current?.ret
      || camadaRef.current!.parentElement!.getBoundingClientRect();
    /* S-736: x em % ja e invariante a escala; y precisa virar px
       de layout dividindo pela escala visual do gesto. */
    const escalaVisualY = (r as { escalaY?: number }).escalaY || 1;
    return { x: Math.min(100, Math.max(0, ((e.clientX - r.left) / r.width) * 100)),
             y: Math.max(0, (e.clientY - r.top) / escalaVisualY),
             clientX: e.clientX, clientY: e.clientY };
  };
  const mostrarIndicador = (q: { x: number; y: number }) => {
    const el = indicadorRef.current; if (!el) return;
    const largura = arrasto.current?.ret?.larguraLayout
      || camadaRef.current?.parentElement?.offsetWidth || 360;
    el.style.display = "block";
    el.style.transform = `translate(${(q.x / 100) * largura}px, ${q.y}px)`;
  };
  const esconderIndicador = () => {
    const el = indicadorRef.current; if (el) el.style.display = "none";
  };
  const ancorar = (clientX: number, clientY: number, y: number) => {
    const pai = camadaRef.current!.parentElement!;
    const base = pai.getBoundingClientRect();
    const els = document.elementsFromPoint?.(clientX, clientY) || [];
    for (const el of els) {
      const alvo = (el as HTMLElement).closest?.("[data-anotacao-ancora], [id^='ln-']") as HTMLElement | null;
      if (alvo && pai.contains(alvo)) {
        const chave = alvo.dataset.anotacaoAncora || alvo.id;
        const escalaY = pai.offsetHeight > 0 ? base.height / pai.offsetHeight : 1;
        return { ancora: chave,
          dy: y - (alvo.getBoundingClientRect().top - base.top) / (escalaY || 1) };
      }
    }
    return {};
  };
  const rolavel = (): HTMLElement | null => {
    let el = camadaRef.current?.parentElement || null;
    while (el) { const st = getComputedStyle(el);
      if (/(auto|scroll)/.test(st.overflowY) && el.scrollHeight > el.clientHeight) return el;
      el = el.parentElement; }
    return null;
  };
  const linhasRef = useRef<{ top: number; bottom: number }[]>([]);
  const linhasChaveRef = useRef("");
  const coletarLinhas = () => {
    const pai = camadaRef.current?.parentElement; if (!pai) { linhasRef.current = []; return; }
    const base = pai.getBoundingClientRect();
    /* ciclo 44: cache das linhas por tamanho/estrutura — coletar
       (TreeWalker+rects da lei inteira) a cada toque do marcador
       travava o inicio do gesto */
    const chave = `${Math.round(base.width)}x${Math.round(base.height)}:${pai.childElementCount}`;
    if (chave === linhasChaveRef.current && linhasRef.current.length) return;
    linhasChaveRef.current = chave;
    const linhas: { top: number; bottom: number }[] = [];
    const walker = document.createTreeWalker(pai, NodeFilter.SHOW_TEXT);
    let no: Node | null;
    while ((no = walker.nextNode()) && linhas.length < 400) {
      if (!(no.textContent || "").trim()) continue;
      if ((no.parentElement as HTMLElement)?.closest?.("[data-marcador-ui]")) continue;
      try { const r = document.createRange(); r.selectNodeContents(no);
        const escalaY = pai.offsetHeight > 0 ? base.height / pai.offsetHeight : 1;
        for (const rect of Array.from(r.getClientRects()))
          if (rect.height > 4) linhas.push({
            top: (rect.top - base.top) / (escalaY || 1),
            bottom: (rect.bottom - base.top) / (escalaY || 1) });
      } catch {}
    }
    linhasRef.current = linhas;
  };
  /* Borracha localizada e precisa (Jon 2026-12-24 14:04 + 20:28:
     apagar onde passar, qualquer marcacao/rabisco): traco livre
     (caneta/marca-texto/sublinhar) recorta so o trecho dentro do
     raio 12 do caminho, resto fica dividido, vizinhos intactos;
     area/nota/caixa/balao apaga encostando; grifo de texto recorta
     as faixas tocadas. Ciclo 44: lote por frame sobre lista de
     trabalho (cortes sequenciais no mesmo gesto valem), bbox
     pre-check por traco e UMA aplicarMudanca por flush. */
  type Trab = { h: Hl; g: Geo; topo: number; origem: string | null;
    bbox: [number, number, number, number] | null; aplicado?: boolean };
  /* ciclo 45: lista de trabalho da borracha montada 1x por gesto
     e reusada entre flushes (lerGeo/bbox de todos os tracos a
     cada frame era engasgo); limpa no soltar/cancelar */
  const trabalhoBorrachaRef = useRef<{ trab: Trab[];
    removidos: Set<string> } | null>(null);
  const bboxDe = (g: Geo, topo: number): Trab["bbox"] => {
    if (!g.pontos?.length) return null;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    const desloc = topo - g.y;
    for (const [x, y] of g.pontos) {
      if (x < minX) minX = x; if (x > maxX) maxX = x;
      const yy = y + desloc;
      if (yy < minY) minY = yy; if (yy > maxY) maxY = yy;
    }
    return [minX, minY, maxX, maxY];
  };
  const apagarAoLongo = (pontos: { x: number; y: number; clientX: number; clientY: number }[]) => {
    if (!pontos.length) return;
    const pai = camadaRef.current?.parentElement; if (!pai) return;
    const largura = arrasto.current?.ret?.larguraLayout || pai.offsetWidth || 1;
    const raioX = (12 / largura) * 100;
    /* ciclo 45 incremental: trabalho montado 1x por gesto; cada
       flush e UMA passada com o caminho inteiro da borracha
       (apagarDoTracoCaminho), nao ponto x traco inteiro */
    if (!trabalhoBorrachaRef.current) {
      const trab: Trab[] = [];
      for (const h of espaciaisRef.current) {
        const g = lerGeo(h); const topo = topoDe(g, toposRef.current);
        if (topo === null) continue;
        trab.push({ h, g, topo, origem: h.id, bbox: bboxDe(g, topo), aplicado: true });
      }
      trabalhoBorrachaRef.current = { trab, removidos: new Set<string>() };
    }
    const estado = trabalhoBorrachaRef.current;
    const minPX = Math.min(...pontos.map(p => p.x)), maxPX = Math.max(...pontos.map(p => p.x));
    const minPY = Math.min(...pontos.map(p => p.y)), maxPY = Math.max(...pontos.map(p => p.y));
    let mudou = false;
    const proxima: Trab[] = [];
    for (const t of estado.trab) {
      const { h, g, topo } = t;
      if (h.tipo === "desenho" && g.pontos) {
        if (t.bbox && (maxPX < t.bbox[0] - raioX || minPX > t.bbox[2] + raioX
            || maxPY < t.bbox[1] - 12 || minPY > t.bbox[3] + 12)) { proxima.push(t); continue; }
        const desloc = topo - g.y;
        const ajustados = desloc === 0 ? g.pontos
          : g.pontos.map(([x, y]) => [x, y + desloc] as [number, number]);
        const caminho = desloc === 0 ? pontos
          : pontos.map(p => ({ x: p.x, y: p.y }));
        const trechos = apagarDoTracoCaminho(ajustados, caminho, 12, largura);
        if (trechos === null) { proxima.push(t); continue; }
        mudou = true;
        estado.removidos.add(t.origem || h.id);
        for (const trecho of trechos) {
          const pts = desloc === 0 ? trecho
            : trecho.map(([x, y]) => [x, y - desloc] as [number, number]);
          const id = novoId();
          const resto: Hl = { ...h, id, grupo: id, atualizado: agora(),
            dados: JSON.stringify({ ...g, x: pts[0][0], y: pts[0][1],
              dy: g.ancora ? (g.dy || 0) + (pts[0][1] - g.y) : g.dy, pontos: pts }) };
          const gResto: Geo = { ...g, x: pts[0][0], y: pts[0][1], pontos: pts };
          proxima.push({ h: resto, g: gResto, topo, origem: null,
            bbox: bboxDe(gResto, topo), aplicado: false });
        }
      } else if (h.tipo === "area") {
        const encostou = maxPX >= g.x && minPX <= g.x + (g.w || 0)
          && maxPY >= topo && minPY <= topo + (g.h || 0)
          && pontos.some(p => p.x >= g.x && p.x <= g.x + (g.w || 0)
            && p.y >= topo && p.y <= topo + (g.h || 0));
        if (encostou) { mudou = true; estado.removidos.add(t.origem || h.id); }
        else proxima.push(t);
      } else if (pontos.some(p => Math.abs(p.x - g.x) < 6 && Math.abs(p.y - topo) < 28)) {
        mudou = true; estado.removidos.add(t.origem || h.id);
      } else proxima.push(t);
    }
    estado.trab = proxima;
    const destaque = typeof document !== "undefined"
      ? coletarApagarDestaqueLote(pontos) : { restos: [] as Hl[], ids: [] as string[] };
    if (!mudou && !destaque.ids.length) return;
    const restos = [...estado.trab.filter(t => !t.origem && !t.aplicado).map(t => t.h),
      ...destaque.restos];
    const ids = [...estado.removidos, ...destaque.ids];
    /* ciclo 45: persistencia so no fim do gesto (flushBorrachaAgora)
       — salvarLocal JSON de tudo no meio do arrasto engasgava */
    aplicarMudanca(restos, ids, true, { adiarPersistencia: true });
    estado.trab.forEach(t => { t.aplicado = true; });
  };
  const agendarFlushBorracha = () => {
    if (rafRef.current) return;
    rafRef.current = requestAnimationFrame(() => {
      rafRef.current = 0;
      const fila = filaBorrachaRef.current; filaBorrachaRef.current = [];
      apagarAoLongo(fila);
    });
  };
  const flushBorrachaAgora = () => {
    if (rafRef.current) { cancelAnimationFrame(rafRef.current); rafRef.current = 0; }
    const fila = filaBorrachaRef.current; filaBorrachaRef.current = [];
    apagarAoLongo(fila);
    trabalhoBorrachaRef.current = null; // proximo gesto remonta
    persistirAgora(); // salvarLocal+sync 1x, no fim do gesto
  };
  /* Ciclo 46 fluidez de referencia (Jon 21:02 video): rascunho
     em CANVAS, desenhando SO o segmento novo, SINCRONO no
     pointermove — tinta sob o dedo, sem esperar frame e sem
     reescrever/parsear o path SVG inteiro a cada frame.
     Opacidade no elemento canvas (marcador 0.38, caneta 0.92):
     passadas opacas dentro nao acumulam, igual ao grupo SVG. */
  const prepararCanvas = () => {
    const canvas = rascunhoCanvasRef.current; const a = arrasto.current;
    if (!canvas || !a?.ret) return null;
    const pai = camadaRef.current?.parentElement;
    const alturaPx = Math.max(alturaLayoutRef.current || pai?.offsetHeight || 1, 1);
    /* S-673 precisao lapis: lei longa = altura de dezenas de
       milhares de px; canvas altura*dpr passava do limite do
       navegador e o rascunho sumia/deslocava enquanto desenhava.
       Escala com teto por eixo (8192) mantem a geometria exata:
       CSS h-full/w-full estica de volta, so a resolucao cai. */
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const escalaX = Math.min(dpr, 4096 / Math.max(a.ret.larguraLayout || a.ret.width, 1));
    const escalaY = Math.min(dpr, 8192 / Math.max(alturaPx, 1));
    canvas.width = Math.max(1, Math.round((a.ret.larguraLayout || a.ret.width) * escalaX));
    canvas.height = Math.max(1, Math.round(alturaPx * escalaY));
    canvas.style.display = "block";
    canvas.style.opacity = ferramenta === "marcador" ? "0.38" : "0.92";
    const ctx = canvas.getContext("2d");
    if (!ctx) return null;
    ctx.setTransform(escalaX, 0, 0, escalaY, 0, 0);
    ctx.strokeStyle = infoCor(corAtiva).solido;
    ctx.lineWidth = ferramenta === "marcador" ? 18 : espessura;
    ctx.lineCap = ferramenta === "marcador" ? "butt" : "round";
    ctx.lineJoin = "round";
    return ctx;
  };
  const desenharRascunho = () => {
    const a = arrasto.current; if (!a?.ret) return;
    const canvas = rascunhoCanvasRef.current;
    const ctx = canvas?.getContext("2d"); if (!ctx) return;
    const de = a.desenhadosAte || 0;
    if (de >= a.pontos.length) return;
    const largura = a.ret.larguraLayout || a.ret.width;
    ctx.beginPath();
    const inicio = Math.max(0, de - 1);
    ctx.moveTo((a.pontos[inicio][0] / 100) * largura, a.pontos[inicio][1]);
    for (let i = inicio + 1; i < a.pontos.length; i++)
      ctx.lineTo((a.pontos[i][0] / 100) * largura, a.pontos[i][1]);
    if (a.pontos.length === 1)
      ctx.lineTo((a.pontos[0][0] / 100) * largura + 0.4, a.pontos[0][1]);
    ctx.stroke();
    a.desenhadosAte = a.pontos.length;
  };
  const limparRascunhoDom = () => {
    const canvas = rascunhoCanvasRef.current; if (!canvas) return;
    canvas.getContext("2d")?.clearRect(0, 0, canvas.width, canvas.height);
    canvas.style.display = "none";
  };
  const aoDescer = (e: React.PointerEvent) => {
    if (!captura) return;
    e.preventDefault(); e.stopPropagation();
    try { window.getSelection()?.removeAllRanges(); } catch {}
    (e.currentTarget as HTMLElement).setPointerCapture?.(e.pointerId);
    /* ciclo 44: retangulo do pai medido 1x no gesto e reusado —
       medir a cada evento forcava layout no meio do desenho */
    const pai = camadaRef.current!.parentElement!;
    const r = pai.getBoundingClientRect();
    /* S-736: remediar a altura de layout no inicio do gesto —
       expandir/girar/zoom entre a medicao e o toque nao pode
       escalar o traco; escala visual do gesto fica no ret. */
    const alturaLayout = pai.offsetHeight || r.height;
    if (Math.abs(alturaLayout - alturaLayoutRef.current) > 1) {
      alturaLayoutRef.current = alturaLayout; setAltura(alturaLayout);
    }
    const ret = { left: r.left, top: r.top, width: r.width || 360,
      larguraLayout: pai.offsetWidth || r.width || 360,
      escalaY: alturaLayout > 0 ? r.height / alturaLayout : 1 };
    arrasto.current = { x: 0, y: 0, pontos: [], rolagem: null,
      ultimoX: e.clientX, ultimoY: e.clientY, largura: ret.larguraLayout, ret };
    const p = ponto(e);
    if (e.pointerType !== "mouse"
        && ["desenho", "marcador", "apagador"].includes(ferramenta)) mostrarIndicador(p);
    if (ferramenta === "apagador") {
      arrasto.current.x = p.x; arrasto.current.y = p.y;
      ultimoSnapshotBorracha = 0; // cada toque/arrasto = 1 desfazer
      trabalhoBorrachaRef.current = null; // gesto novo, trabalho novo
      apagarAoLongo([p]); return; // toque apaga na hora, onde encostou
    }
    if (ferramenta === "marcador") coletarLinhas();
    if (ferramenta === "mao") {
      arrasto.current.x = p.x; arrasto.current.y = p.y;
      arrasto.current.rolagem = rolavel(); return;
    }
    if (ferramenta === "nota" || ferramenta === "caixa" || ferramenta === "balao") {
      arrasto.current = null;
      setEditor({ id: null, tipo: ferramenta, texto: "",
        geo: { x: p.x, y: p.y, ...ancorar(e.clientX, e.clientY, p.y) } }); return;
    }
    const y0 = ferramenta === "marcador" ? snapLinha(p.y, linhasRef.current) : p.y;
    arrasto.current.x = p.x; arrasto.current.y = y0;
    arrasto.current.pontos = [[p.x, y0]];
    arrasto.current.desenhadosAte = 0;
    if (ferramenta === "desenho" || ferramenta === "marcador") {
      prepararCanvas();
      desenharRascunho(); // sincrono: tinta ja no toque
    } else setRascunho({ x: p.x, y: p.y, w: 0, h: 0 });
  };
  const aoMover = (e: React.PointerEvent) => {
    /* ciclo 47 borracha previsivel: hover mostra contorno
       tracejado do que sera apagado (raio ja vai no cursor) */
    if (captura && ferramenta === "apagador" && !arrasto.current
        && e.pointerType === "mouse") {
      const alvo = (document.elementsFromPoint?.(e.clientX, e.clientY) || [])
        .map(el => (el as HTMLElement).closest?.("mark[data-destaque-ids]") as HTMLElement | null)
        .find(Boolean) || null;
      if (previewBorrachaRef.current !== alvo) {
        if (previewBorrachaRef.current) {
          previewBorrachaRef.current.style.outline = "";
          previewBorrachaRef.current.removeAttribute("data-preview-borracha");
        }
        previewBorrachaRef.current = alvo;
        if (alvo) { alvo.style.outline = "2px dashed #db2777";
          alvo.style.outlineOffset = "1px";
          alvo.setAttribute("data-preview-borracha", "1"); }
      }
    }
    const a = arrasto.current;
    /* toque/caneta digital: indicador acompanha o dedo via ref,
       sem rerender (mouse usa o cursor customizado) */
    if (captura && e.pointerType !== "mouse"
        && ["desenho", "marcador", "apagador"].includes(ferramenta)) mostrarIndicador(ponto(e));
    if (!a) return;
    e.preventDefault();
    if (ferramenta === "mao") {
      const dx = e.clientX - a.ultimoX, dy = e.clientY - a.ultimoY;
      a.ultimoX = e.clientX; a.ultimoY = e.clientY;
      if (a.rolagem) { a.rolagem.scrollTop -= dy; a.rolagem.scrollLeft -= dx; }
      else window.scrollBy(-dx, -dy);
      return;
    }
    if (ferramenta === "apagador") {
      /* Precisao (ciclos 42+44, Jon 20:28 apagar onde passar):
         caminho inteiro entre eventos (coalescidos + interpolacao
         ~4px, raio 12 = circulo do cursor), mas acumulado e
         apagado em LOTE 1x por frame — antes cada passo varria
         tudo, salvava tudo e rerenderizava tudo (travamento). */
      const eventos = (e.nativeEvent as PointerEvent).getCoalescedEvents?.()
        || [e.nativeEvent as PointerEvent];
      const largura = a.largura || 360;
      for (const ev of eventos) {
        const q = ponto(ev);
        const distPx = Math.hypot(((q.x - a.x) / 100) * largura, q.y - a.y);
        const passos = Math.max(1, Math.ceil(distPx / 4));
        for (let k = 1; k <= passos; k++)
          filaBorrachaRef.current.push({ x: a.x + ((q.x - a.x) * k) / passos,
            y: a.y + ((q.y - a.y) * k) / passos,
            clientX: a.ultimoX + ((ev.clientX - a.ultimoX) * k) / passos,
            clientY: a.ultimoY + ((ev.clientY - a.ultimoY) * k) / passos });
        a.x = q.x; a.y = q.y; a.ultimoX = ev.clientX; a.ultimoY = ev.clientY;
      }
      agendarFlushBorracha();
      return;
    }
    if (ferramenta === "desenho" || ferramenta === "marcador") {
      /* como no caderno: coalescidos + interpolacao ~4px seguindo
         a mao; pontos so no ref e pintura 1x por frame (ciclo 44) */
      const eventos = (e.nativeEvent as PointerEvent).getCoalescedEvents?.()
        || [e.nativeEvent as PointerEvent];
      const largura = a.largura || 360;
      for (const ev of eventos) {
        const q = ponto(ev);
        const y = ferramenta === "marcador" ? snapLinha(q.y, linhasRef.current) : q.y;
        const ult = a.pontos[a.pontos.length - 1];
        const distPx = Math.hypot(((q.x - ult[0]) / 100) * largura, y - ult[1]);
        if (distPx > 1.5 && a.pontos.length < 1200) {
          const passos = Math.max(1, Math.ceil(distPx / 4));
          for (let k = 1; k <= passos && a.pontos.length < 1200; k++)
            a.pontos.push([Math.round((ult[0] + ((q.x - ult[0]) * k) / passos) * 100) / 100,
              Math.round((ult[1] + ((y - ult[1]) * k) / passos) * 10) / 10]);
        }
      }
      desenharRascunho(); // sincrono no pointermove, sem atraso de frame
    } else if (ferramenta === "area") {
      const p = ponto(e);
      setRascunho({ x: Math.min(a.x, p.x), y: Math.min(a.y, p.y),
        w: Math.abs(p.x - a.x), h: Math.abs(p.y - a.y) });
    }
  };
  const aoSoltar = (e: React.PointerEvent) => {
    esconderIndicador();
    const a = arrasto.current;
    if (ferramenta === "apagador") { flushBorrachaAgora(); arrasto.current = null; return; }
    arrasto.current = null;
    if (!a || ferramenta === "mao") { limparRascunhoDom(); setRascunho(null); return; }
    if ((ferramenta === "desenho" || ferramenta === "marcador") && a.pontos.length >= 1) {
      if (a.pontos.length === 1) a.pontos.push([a.pontos[0][0] + 0.4, a.pontos[0][1]]);
      adicionarEspacial(superficie, rotulo, "desenho", corAtiva,
        ferramenta === "marcador" ? "Marca-texto" : "Desenho à mão livre",
        { x: a.x, y: a.y, pontos: a.pontos,
          espessura: ferramenta === "marcador" ? 18 : espessura,
          marcador: ferramenta === "marcador",
          ...ancorar(e.clientX, e.clientY, a.y) });
    } else if (ferramenta === "area" && rascunho && (rascunho.w || 0) > 1 && (rascunho.h || 0) > 8) {
      adicionarEspacial(superficie, rotulo, "area", corAtiva, "Área destacada",
        { ...rascunho, ...ancorar(e.clientX, e.clientY, rascunho.y) });
    }
    limparRascunhoDom();
    setRascunho(null);
  };
  const clicarEspacial = (h: Hl) => (e: React.MouseEvent) => {
    e.stopPropagation(); e.preventDefault();
    if (ferramenta === "apagador") {
      // traço: quem apaga é o apagarAoLongo, só onde a borracha passar
      // (clicar não pode remover o traço inteiro — Jon 14:04)
      if (h.tipo !== "desenho") aplicarMudanca([], [h.id]);
      return;
    }
    if (ferramenta !== "selecionar") return;
    if (h.tipo === "nota" || h.tipo === "caixa" || h.tipo === "balao")
      setEditor({ id: h.id, tipo: h.tipo, geo: lerGeo(h), texto: h.texto });
  };
  const salvarEditor = () => {
    if (!editor) return;
    const texto = editor.texto.trim();
    if (editor.id) {
      if (texto) atualizarEspacial(editor.id, { texto, cor: corAtiva });
      else aplicarMudanca([], [editor.id]);
    } else if (texto) {
      adicionarEspacial(superficie, rotulo, editor.tipo, corAtiva, texto,
        { ...editor.geo, w: editor.tipo === "nota" ? undefined : 46 });
    }
    setEditor(null);
  };
  const clicavel = ferramenta === "selecionar" || ferramenta === "apagador";
  const desenhos = renderizaveis.filter(r => r.h.tipo === "desenho" && r.topo !== null);

  return <div ref={camadaRef} data-marcador-ui data-superficie={superficie} className="absolute inset-0 z-20"
    style={{ pointerEvents: captura ? "auto" : "none",
      touchAction: captura ? "none" : undefined,
      userSelect: captura ? "none" : undefined,
      WebkitUserSelect: captura ? "none" : undefined,
      WebkitTouchCallout: captura ? "none" : undefined,
      cursor: cursorAtual }}
    onPointerDown={aoDescer} onPointerMove={aoMover} onPointerUp={aoSoltar}
    onPointerCancel={() => { if (ferramenta === "apagador") flushBorrachaAgora();
      arrasto.current = null; limparRascunhoDom(); setRascunho(null); esconderIndicador(); }}
    onPointerLeave={() => { esconderIndicador();
      if (previewBorrachaRef.current) { previewBorrachaRef.current.style.outline = "";
        previewBorrachaRef.current.removeAttribute("data-preview-borracha");
        previewBorrachaRef.current = null; } }}
    onClick={e => { if (captura) { e.stopPropagation(); e.preventDefault(); } }}>
    {/* desenhos à mão livre. Ciclo 42 (Jon 09:52): marca-texto
        num grupo SVG unico com a opacidade aplicada UMA vez no
        grupo e tracos opacos dentro — passar de novo por cima
        NAO acumula (antes cada passada era opacity .45 empilhada:
        .45 -> .70 -> .83 ate cobrir a letra). Idem caneta. Ponta
        do marcador quadrada (butt, como a ponta real): o corte da
        borracha fica exato, sem a ponta redonda vazar 9px alem do
        corte e sobrepor/escurecer o trecho vizinho. */}
    <svg className="absolute inset-0 h-full w-full" viewBox={`0 0 100 ${Math.max(altura, 1)}`}
      preserveAspectRatio="none" style={{ pointerEvents: "none" }} aria-hidden>
      <g data-grupo-marcador opacity={0.38}>
        {desenhos.filter(r => r.g.marcador).map(({ h, g, d }) =>
          <path key={h.id} data-anotacao-id={h.id} d={d}
            fill="none" stroke={infoCor(h.cor).solido}
            strokeWidth={g.espessura || 18} strokeLinecap="butt" strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
            style={{ pointerEvents: clicavel ? "stroke" : "none",
              cursor: ferramenta === "apagador" ? cursorAtual : undefined }}
            onClick={clicarEspacial(h)} />)}
      </g>
      <g data-grupo-caneta opacity={0.92}>
        {desenhos.filter(r => !r.g.marcador).map(({ h, g, d }) =>
          <path key={h.id} data-anotacao-id={h.id} d={d}
            fill="none" stroke={infoCor(h.cor).solido}
            strokeWidth={g.espessura || 3} strokeLinecap="round" strokeLinejoin="round"
            vectorEffect="non-scaling-stroke"
            style={{ pointerEvents: clicavel ? "stroke" : "none",
              cursor: ferramenta === "apagador" ? cursorAtual : undefined }}
            onClick={clicarEspacial(h)} />)}
      </g>
    </svg>
    {/* rascunho caneta/marca-texto/sublinhar em canvas (ciclo 46):
        segmento novo sincrono, opacidade no elemento */}
    <canvas ref={rascunhoCanvasRef} data-rascunho-canvas aria-hidden
      className="absolute inset-0 h-full w-full"
      style={{ display: "none", pointerEvents: "none" }} />
    {/* áreas, notas, caixas e balões */}
    {renderizaveis.filter(r => r.h.tipo !== "desenho").map(({ h, g, topo }) => {
      if (topo === null) return null;
      const c = infoCor(h.cor);
      const comum = { "data-anotacao-id": h.id, onClick: clicarEspacial(h),
        style: { left: `${g.x}%`, top: topo, pointerEvents: clicavel ? "auto" as const : "none" as const,
          cursor: ferramenta === "apagador" ? cursorAtual : "pointer" } };
      if (h.tipo === "area") return <div key={h.id} {...comum} title="Área destacada"
        className="absolute rounded-md"
        style={{ ...comum.style, width: `${g.w || 10}%`, height: g.h || 24,
          background: c.fundo, border: `2px solid ${c.borda}` }} />;
      if (h.tipo === "nota") return <button key={h.id} type="button" {...comum}
        title={h.texto} aria-label={`Nota: ${h.texto}`}
        className="absolute grid h-11 w-11 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full text-white shadow-md"
        style={{ ...comum.style, background: c.solido }}>
        <StickyNote size={16} strokeWidth={1.75} /></button>;
      if (h.tipo === "balao") return <div key={h.id} {...comum} title={h.texto}
        className="absolute max-w-[240px] rounded-2xl px-3 py-2 text-justify text-[15px] font-medium leading-[1.65] text-slate-800 shadow-md"
        style={{ ...comum.style, width: `${Math.min(g.w || 46, 70)}%`, background: c.fundo,
          border: `2px solid ${c.borda}` }}>
        {h.texto}
        <span aria-hidden className="absolute -bottom-[7px] left-5 h-3 w-3 rotate-45"
          style={{ background: c.fundo, borderRight: `2px solid ${c.borda}`,
            borderBottom: `2px solid ${c.borda}` }} /></div>;
      return <div key={h.id} {...comum} title={h.texto}
        className="absolute max-w-[260px] rounded-2xl bg-white/95 px-3 py-2 text-justify text-[15px] font-medium leading-[1.65] text-slate-800 shadow-md"
        style={{ ...comum.style, width: `${Math.min(g.w || 46, 70)}%`,
          border: `2px dashed ${c.borda}` }}>{h.texto}</div>;
    })}
    {rascunho && !rascunho.pontos && <div aria-hidden className="absolute rounded-md"
      style={{ left: `${rascunho.x}%`, top: rascunho.y, width: `${rascunho.w || 0}%`,
        height: rascunho.h || 0, background: infoCor(corAtiva).fundo,
        border: `2px solid ${infoCor(corAtiva).borda}` }} />}

    {/* indicador da ferramenta no toque: anel no ponto exato
        (raio real da borracha/marca) + icone acima do dedo */}
    {captura && ["desenho", "marcador", "apagador"].includes(ferramenta) && (() => {
      const d = ferramenta === "apagador" ? 24 : ferramenta === "marcador" ? 18 : Math.max(6, espessura * 2);
      const IconeInd = ferramenta === "apagador" ? Eraser
        : ferramenta === "marcador" ? Highlighter
        : modoEscrita === "sublinhar" ? Underline : Pencil;
      return <div ref={indicadorRef} data-indicador-ferramenta aria-hidden
        className="pointer-events-none absolute left-0 top-0 z-30 will-change-transform"
        style={{ display: "none" }}>
        <span className="absolute rounded-full border-2 border-dashed"
          style={{ width: d, height: d, left: -d / 2, top: -d / 2,
            borderColor: ferramenta === "apagador" ? "#db2777" : infoCor(corAtiva).solido,
            background: ferramenta === "apagador" ? "rgba(236,72,153,.14)" : "transparent" }} />
        <span className="absolute grid h-8 w-8 place-items-center rounded-full text-white shadow-lg ring-1 ring-white/70"
          style={{ left: 6, top: -38,
            background: ferramenta === "apagador" ? "#db2777" : infoCor(corAtiva).solido }}>
          <IconeInd size={16} strokeWidth={2} /></span>
      </div>; })()}
    {/* editor de nota/caixa/balão */}
    {editor && (() => { const topo = topoDe(editor.geo) ?? editor.geo.y; return <div
      ref={el => { el?.scrollIntoView({ block: "center", behavior: "smooth" }); }}
      className="absolute z-30 w-[min(300px,86%)] rounded-2xl border border-slate-200 bg-white p-3 shadow-lg"
      style={{ left: `${Math.min(editor.geo.x, 52)}%`, top: topo + 14, pointerEvents: "auto" }}
      onPointerDown={e => e.stopPropagation()} onClick={e => e.stopPropagation()}>
      <div className="px-1 pb-2 text-xs font-bold uppercase tracking-wider text-slate-500">
        {ROTULO_TIPO[editor.tipo]}</div>
      <textarea value={editor.texto} autoFocus rows={3}
        onChange={e => setEditor({ ...editor, texto: e.target.value })}
        placeholder={editor.tipo === "nota" ? "Escreva a nota…" : "Escreva sua anotação…"}
        aria-label={`Texto da ${ROTULO_TIPO[editor.tipo].toLowerCase()}`}
        className="w-full rounded-xl border border-slate-200 p-3 text-[15px] leading-[1.65] text-slate-800 outline-none focus:border-violet-400 focus:ring-2 focus:ring-violet-500/40" />
      <div className="mt-2 flex gap-2">
        <button type="button" onClick={salvarEditor}
          title={editor.texto.trim() ? "Salvar" : editor.id ? "Apagar" : "Cancelar"}
          aria-label={editor.texto.trim() ? "Salvar anotação" : editor.id ? "Apagar anotação" : "Cancelar"}
          className="grid min-h-[44px] flex-1 place-items-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-700">
          {editor.texto.trim() ? <Check size={18} strokeWidth={2.5} aria-hidden />
            : editor.id ? <Trash2 size={17} strokeWidth={1.75} aria-hidden />
            : <X size={17} strokeWidth={2} aria-hidden />}</button>
        {editor.id && <button type="button"
          onClick={() => { aplicarMudanca([], [editor.id!]); setEditor(null); }}
          title="Remover" aria-label="Remover anotação"
          className="grid min-h-[44px] w-11 place-items-center rounded-xl text-red-600 transition hover:bg-red-50">
          <Trash2 size={17} strokeWidth={1.75} aria-hidden /></button>}
        <button type="button" onClick={() => setEditor(null)} aria-label="Fechar editor"
          className="grid min-h-[44px] w-11 place-items-center rounded-xl text-slate-500 transition hover:bg-slate-100"><X size={16} strokeWidth={1.75} /></button>
      </div>
    </div>; })()}
  </div>;
}

/* Captura da superfície (questão/lei/PDF): traços com a posição
   ajustada pela âncora atual, notas/caixas/balões e destaques de
   texto do prefixo — o raciocínio que vai p/ flashcard/caderno.
   Só lê a loja da conta atual (identidade já conferida). */
export function capturarSuperficie(superficie: string, prefixo: string): {
  tracos: TracoCaptura[]; notas: string[]; altura: number;
} {
  garantirCarga(); conferirIdentidade();
  const camada = typeof document !== "undefined"
    ? document.querySelector<HTMLElement>(`[data-superficie="${CSS.escape(superficie)}"]`) : null;
  const pai = camada?.parentElement || null;
  const base = pai?.getBoundingClientRect();
  const topos: Record<string, number> = {};
  if (pai && base) { const escalaY = pai.offsetHeight > 0
      ? base.height / pai.offsetHeight : 1;
    pai.querySelectorAll<HTMLElement>("[data-anotacao-ancora], [id^='ln-']")
    .forEach((el) => { topos[el.dataset.anotacaoAncora || el.id] =
      (el.getBoundingClientRect().top - base.top) / (escalaY || 1); }); }
  const tracos: TracoCaptura[] = []; const notas: string[] = [];
  for (const h of itens.values()) {
    if (h.scope === superficie && h.tipo === "desenho") {
      const g = lerGeo(h); if (!g.pontos?.length) continue;
      const topo = g.ancora ? (g.ancora in topos ? topos[g.ancora] + (g.dy || 0) : null) : g.y;
      if (topo === null) continue;
      tracos.push({ pontos: g.pontos.map(([x, y]) => [x, y + topo - g.y] as [number, number]),
        cor: infoCor(h.cor).solido, espessura: g.espessura || 3, marcador: !!g.marcador });
    } else if (h.scope === superficie && ["nota", "caixa", "balao"].includes(h.tipo)) {
      if (h.texto.trim()) notas.push(h.texto.trim());
    } else if (prefixo && h.scope.startsWith(prefixo) && TIPOS_TEXTO.includes(h.tipo)) {
      if (h.nota.trim()) notas.push(h.nota.trim());
      else if (h.texto.trim()) notas.push(`Destacado: “${h.texto.trim().slice(0, 160)}”`);
    }
  }
  return { tracos, notas: [...new Set(notas)].slice(0, 30),
    altura: pai ? Math.round(pai.offsetHeight || base?.height || 400) : 400 };
}
