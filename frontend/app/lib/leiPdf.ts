// Geração de PDF da lei seca, 100% no navegador (jsPDF). Sem mexer no backend.

export type Block = { num: number; suffix: string; adct: boolean; lines: string[] };

// "Art. 5º, VIII" é cabeçalho de página do PDF do STF, não artigo.
// Título só com numeral ("CAPÍTULO II"): fragmento "parte."/"título,"
// no meio da frase não encerra o artigo (era o deslocamento de rótulos).
const ART_RE = /^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?(?!\s*,\s*(?:[IVXLC]+\b|§|caput\b))(?:[\s.]|$)/;
const HEAD_RE = /^((T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|LIVRO|PARTE)\s+([IVXLC]+|\d+|[ÚU]NICO)\b|ATO DAS DISPOSI[ÇC][ÕO]ES)/i;
const NEW_PARA_RE = /^(Art\.?\s*\d|§|Par[áa]grafo [úu]nico|[IVXLC]+\s*[-–—.]|[a-z]\)|\d+\s*[-–.)]|\(|(T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|LIVRO|PARTE)\s+([IVXLC]+|\d+|[ÚU]NICO)\b|ATO DAS|PRE[ÂA]MBULO)/i;

/** Só o título em maiúsculas abre o ADCT. O link "Ato das Disposições..." do cabeçalho do Planalto NÃO abre
 *  (senão a Constituição inteira era marcada como ADCT). */
export const isAdctHeading = (l: string) => {
  const t = l.trim();
  return /^ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS\b/.test(t) && t === t.toUpperCase();
};

const clean = (s: string) =>
  s.replace(/[   ]/g, " ").replace(/[​-‍﻿]/g, "").replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/\s+$/g, "");

/** Junta linhas quebradas no meio da frase (o texto vem com quebra fixa) em parágrafos. */
export function reflow(raw: string): string[] {
  const out: string[] = [];
  let cur = "";
  for (const l0 of raw.split(/\r?\n/)) {
    const l = clean(l0).replace(/\u00ad/g, "").trim();
    if (/^(sum[áa]rio|Art\.\s*\d+\s*[º°o]?\s*,\s*([IVXLC]+|§.*|caput.*))$/i.test(l)) continue;
    if (!l) { if (cur) out.push(cur); cur = ""; continue; }
    // mesmo algoritmo do backend (lei_seca.reflow_text): os índices de
    // parágrafo precisam bater com a busca global
    if (cur === "Art." && /^\d/.test(l)) cur += " " + l;
    else if (!cur || NEW_PARA_RE.test(l) || cur.startsWith("(")) { if (cur) out.push(cur); cur = l; }
    else if (cur.endsWith("-") && /^[a-zà-ÿ]/.test(l)) cur = cur.slice(0, -1) + l;
    else cur += " " + l;
  }
  if (cur) out.push(cur);
  return out;
}

/** Divide a lei em artigos. Artigos do ADCT ficam marcados à parte (também começam em "Art. 1º"). */
export function splitArticles(raw: string): Block[] {
  const paras = reflow(raw);
  const blocks: Block[] = [];
  let cur: Block | null = null;
  let adct = false;
  for (const p of paras) {
    if (isAdctHeading(p)) adct = true;
    const m = p.match(ART_RE);
    if (m) {
      cur = { num: parseInt(m[1], 10), suffix: (m[2] || "").toUpperCase(), adct, lines: [p] };
      blocks.push(cur);
    } else if (HEAD_RE.test(p)) {
      cur = null; // título/capítulo encerra o artigo anterior
    } else if (cur) cur.lines.push(p);
    // linhas soltas após um título (ex.: "DOS DIREITOS...") são descartadas
  }
  return blocks;
}

export type Selection = { keys: { num: number; suffix: string; adct: boolean }[]; invalid: string[] };

/** Intervalo do jeito que o John digita: "2º–6º", "2 - 6", "2 a 6", "2 até 6"
 *  viram "2-6" (idem incisos "XXII – XXIII"). Não mexe em sufixo "5-A" nem alínea. */
export const normalizarIntervalos = (s: string) => s
  .replace(/[–—−]/g, "-").replace(/[º°]/g, "")
  .replace(/(\d+)\s+(?:a|até|ate)\s+(\d+)/gi, "$1-$2")
  .replace(/\b([IVXLC]+)\s+(?:a|até|ate)\s+([IVXLC]+)\b/g, "$1-$2")
  .replace(/(\d)\s*-\s*(\d)/g, "$1-$2")
  .replace(/\b([IVXLCivxlc]+)\s*-\s*([IVXLCivxlc]+)\b/g, "$1-$2");

/** Aceita: "5, 37, 144", "150-152", "2º–6º, 98, 101", "5-A", "ADCT 10", "adct 3-5" (separadores: vírgula, ; ou espaço). */
export function parseSelection(input: string): Selection {
  const keys: Selection["keys"] = []; const invalid: string[] = [];
  for (const group of normalizarIntervalos(input).replace(/\b(art(?:igos?|s)?\.?)\b/gi, " ").split(/[,;]+/)) {
    let adct = false; // "ADCT" vale só dentro do grupo entre vírgulas
    for (const t of group.split(/\s+/).filter(Boolean)) {
      if (/^adct$/i.test(t)) { adct = true; continue; }
      if (/^(e|a|até)$/i.test(t)) continue;
      let m = t.match(/^(\d+)-(\d+)$/);
      if (m) {
        const a = +m[1], b = +m[2];
        if (b >= a && b - a <= 400) for (let n = a; n <= b; n++) keys.push({ num: n, suffix: "", adct });
        else invalid.push(t);
        continue;
      }
      m = t.match(/^(\d+)(?:-?([A-Za-z]{1,2}))?$/);
      if (m) keys.push({ num: +m[1], suffix: (m[2] || "").toUpperCase(), adct });
      else invalid.push(t);
    }
  }
  return { keys, invalid };
}

/** Artigos cujo texto contém o termo (busca simples, sem acento/maiúscula). */
export function pickByTerm(raw: string, term: string): Block[] {
  const norm = (x: string) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const t = norm(term.trim()); if (!t) return [];
  return splitArticles(raw).filter(b => norm(b.lines.join(" ")).includes(t));
}

export type Picked = { blocks: Block[]; missing: string[]; invalid: string[]; labels: string[] };

export function pickArticles(raw: string, input: string): Picked {
  const all = splitArticles(raw);
  const { keys, invalid } = parseTrechos(input);
  const blocks: Block[] = []; const missing: string[] = []; const labels: string[] = [];
  for (const k of keys) {
    const found = all.filter(b => b.num === k.num && b.suffix === k.suffix && b.adct === k.adct);
    // se pediu sem "ADCT" e só existe no ADCT (leis que não são a CF), usa mesmo assim
    const fallback = !found.length && !k.adct ? all.filter(b => b.num === k.num && b.suffix === k.suffix) : [];
    const use = found.length ? found : fallback;
    if (!use.length) { missing.push(trechoLabel(k)); continue; }
    if (!k.partes) { blocks.push(...use); labels.push(trechoLabel(k)); continue; }
    // trechos dentro do artigo: só caput/incisos/parágrafos/alíneas pedidos, identificados
    const lines: string[] = []; const achadas: Parte[] = []; const faltantes: Parte[] = [];
    for (const b of use) {
      const segs = segmentize(b.lines);
      const sel = selectSegments(segs, k.partes);
      for (const g of sel.grupos) {
        achadas.push(g.parte);
        if (g.parte.kind !== "caput") lines.push(`${artLabel(k).replace(/^art\./, "Art.")}, ${parteLabel(g.parte)}`);
        for (const si of g.segs) lines.push(...b.lines.slice(segs[si].start, segs[si].end));
      }
      faltantes.push(...sel.faltantes);
    }
    // parte achada numa ocorrência não é "não encontrei" por faltar noutra (CF × ADCT)
    for (const p of faltantes) if (!achadas.some(a => a.kind === p.kind && a.id === p.id && a.pai === p.pai))
      missing.push(`${artLabel(k)}, ${parteLabel(p)}`);
    if (lines.length) { blocks.push({ num: k.num, suffix: k.suffix, adct: k.adct, lines }); labels.push(trechoLabel({ ...k, partes: achadas.length ? achadas : k.partes })); }
  }
  return { blocks, missing, invalid, labels };
}

// ---------- Trechos dentro do artigo: caput, incisos, parágrafos, alíneas ----------

export type Parte = { kind: "caput" | "inciso" | "paragrafo" | "alinea" | "item" | "incisos" | "paragrafos" | "itens"; id?: string; pai?: string };
export type TrechoKey = { num: number; suffix: string; adct: boolean; partes: Parte[] | null };
export type TrechoSelection = { keys: TrechoKey[]; invalid: string[] };

const ROMAN_RE = /^(M{0,3})(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$/;
export const isRoman = (s: string) => s.length > 0 && ROMAN_RE.test(s.toUpperCase());
export function romanToInt(s: string): number {
  const v: Record<string, number> = { I: 1, V: 5, X: 10, L: 50, C: 100, D: 500, M: 1000 };
  let n = 0; const u = s.toUpperCase();
  for (let i = 0; i < u.length; i++) n += (v[u[i + 1]] || 0) > v[u[i]] ? -v[u[i]] : v[u[i]];
  return n;
}
export function intToRoman(n: number): string {
  const t: [number, string][] = [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]];
  let r = ""; for (const [v, s] of t) while (n >= v) { r += s; n -= v; } return r;
}

export const artLabel = (k: { num: number; suffix: string; adct: boolean }) =>
  `${k.adct ? "ADCT " : ""}art. ${k.num}${k.suffix ? "-" + k.suffix : k.num <= 9 ? "º" : ""}`;
export function parteLabel(p: Parte): string {
  switch (p.kind) {
    case "caput": return "caput";
    case "inciso": return `${p.pai ? `§ ${p.pai}º, ` : ""}${p.id}`;
    case "incisos": return "incisos";
    case "paragrafo": return p.id === "unico" ? "parágrafo único" : `§ ${p.id}º`;
    case "paragrafos": return "parágrafos";
    case "alinea": return `${p.pai ? (/^\d+$/.test(p.pai) ? `§ ${p.pai}º, ` : p.pai + ", ") : ""}alínea ${p.id}`;
    case "item": return `item ${p.id}`;
    case "itens": return "itens";
  }
}
export const trechoLabel = (k: TrechoKey) =>
  k.partes?.length ? `${artLabel(k)}, ${k.partes.map(parteLabel).join(", ")}` : artLabel(k);

/**
 * Sintaxe tolerante, tudo no mesmo campo:
 * "5, 37" · "5-10" · "5-A" · "ADCT 10" (artigos inteiros)
 * "5 caput" · "5 XXIII" · "5, XXII, XXIII" · "5 caput + XXIII" · "5 XXII-XXIII"
 * "37 §6" · "37 § 6º" · "134 §§" (todos os parágrafos) · "5 incisos"
 * "5 XXII a" (alínea a do inciso XXII) · "37 §6 I" (inciso I do § 6º)
 * Combinações: "5 XXIII, 37 caput".
 */
export function parseTrechos(input: string): TrechoSelection {
  const invalid: string[] = [];
  const byId = new Map<string, TrechoKey>();
  const order: TrechoKey[] = [];
  let cur: TrechoKey | null = null;
  let adctPending = false;
  let expect: "inciso" | "paragrafo" | "alinea" | "item" | null = null;
  let lastParte: Parte | null = null; // última parte adicionada sem separador (contexto de pai)
  let rangeArticles = false;

  const getKey = (num: number, suffix: string, adct: boolean): TrechoKey => {
    const id = `${adct ? "A" : "C"}${num}${suffix}`;
    let k = byId.get(id);
    if (!k) { k = { num, suffix, adct, partes: null }; byId.set(id, k); order.push(k); }
    return k;
  };
  const addParte = (p: Parte) => {
    if (!cur) { invalid.push(parteLabel(p)); return; }
    if (rangeArticles) { invalid.push(parteLabel(p)); return; }
    if (!cur.partes) cur.partes = [];
    // "5 XXII a" = alínea do inciso (não o inciso inteiro); "37 §6 I" = inciso do parágrafo
    if ((p.kind === "alinea" || p.kind === "inciso") && !p.pai && lastParte &&
        ((p.kind === "alinea" && (lastParte.kind === "inciso" || lastParte.kind === "paragrafo")) ||
         (p.kind === "inciso" && lastParte.kind === "paragrafo"))) {
      p.pai = lastParte.kind === "paragrafo" ? (lastParte.id === "unico" ? "único" : lastParte.id) : lastParte.id;
      cur.partes = cur.partes.filter(x => x !== lastParte);
    }
    if (!cur.partes.some(x => x.kind === p.kind && x.id === p.id && x.pai === p.pai)) cur.partes.push(p);
    lastParte = p;
  };

  const tokens = normalizarIntervalos(input)
    .replace(/§§/g, " \u0001 ").replace(/§\s*(?=\d)/g, " § ").replace(/§/g, " § ").replace(/\u0001/g, "§§")
    .replace(/([,;+])/g, " $1 ")
    .split(/\s+/).filter(Boolean);

  for (let i = 0; i < tokens.length; i++) {
    const t = tokens[i]; const low = t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const next = tokens[i + 1] || "";
    if (t === "," || t === ";" || t === "+" || low === "e") {
      if (expect) { invalid.push(t); expect = null; }
      lastParte = null; continue;
    }
    if (/^art(?:igos?|s)?\.?$/.test(low)) { lastParte = null; continue; }
    if (low === "adct") { adctPending = true; lastParte = null; continue; }
    if (low === "caput") { if (expect) invalid.push(t); expect = null; addParte({ kind: "caput" }); continue; }
    if (low === "inciso") { expect = "inciso"; continue; }
    if (low === "incisos") { if (isRoman(next) && next.length > 1 || /^[IVXLC]+$/.test(next)) expect = "inciso"; else addParte({ kind: "incisos" }); continue; }
    if (low === "paragrafo") { expect = "paragrafo"; continue; }
    if (low === "paragrafos" || t === "§§") { addParte({ kind: "paragrafos" }); continue; }
    if (t === "§") { expect = "paragrafo"; continue; }
    if (low === "alinea") { expect = "alinea"; continue; }
    if (low === "item") { expect = "item"; continue; }
    if (low === "itens") { if (/^\d+$/.test(next)) expect = "item"; else addParte({ kind: "itens" }); continue; }
    if (low === "unico" && expect === "paragrafo") { expect = null; addParte({ kind: "paragrafo", id: "unico" }); continue; }

    if (expect === "paragrafo") {
      const m = t.match(/^(\d+)(?:-(\d+))?$/);
      expect = null;
      if (m) { const a = +m[1], b = m[2] ? +m[2] : a; if (b >= a && b - a <= 60) for (let n = a; n <= b; n++) addParte({ kind: "paragrafo", id: String(n) }); else invalid.push(t); }
      else invalid.push(t);
      continue;
    }
    if (expect === "item") {
      expect = null;
      if (/^\d+$/.test(t)) addParte({ kind: "item", id: String(+t) }); else invalid.push(t);
      continue;
    }
    if (expect === "alinea") {
      expect = null;
      if (/^[a-zA-Z]$/.test(t)) addParte({ kind: "alinea", id: t.toLowerCase() }); else invalid.push(t);
      continue;
    }
    // intervalo de incisos: XXII-XXIII
    let m = t.match(/^([IVXLCivxlc]+)-([IVXLCivxlc]+)$/);
    if (m && isRoman(m[1]) && isRoman(m[2]) && cur) {
      expect = null;
      const a = romanToInt(m[1]), b = romanToInt(m[2]);
      if (b >= a && b - a <= 80) for (let n = a; n <= b; n++) addParte({ kind: "inciso", id: intToRoman(n) });
      else invalid.push(t);
      continue;
    }
    // intervalo de artigos: 5-10
    m = t.match(/^(\d+)-(\d+)$/);
    if (m) {
      const a = +m[1], b = +m[2];
      if (b >= a && b - a <= 400) { for (let n = a; n <= b; n++) cur = getKey(n, "", adctPending); rangeArticles = b > a; }
      else invalid.push(t);
      adctPending = false; lastParte = null; expect = null; continue;
    }
    // artigo: 5 · 5-A · 5A
    m = t.match(/^(\d+)(?:-?([A-Za-z]{1,2}))?$/);
    if (m && expect !== "inciso") {
      cur = getKey(+m[1], (m[2] || "").toUpperCase(), adctPending);
      adctPending = false; lastParte = null; rangeArticles = false; continue;
    }
    // inciso em romano (maiúsculo, ou minúsculo com 2+ letras): XXIII · xxiii
    if (cur && isRoman(t) && (/^[IVXLC]+$/.test(t) || t.length > 1)) {
      expect = null; addParte({ kind: "inciso", id: t.toUpperCase() }); continue;
    }
    // alínea solta depois do artigo/inciso: "5 XXII a" (a/e só viram alínea se não ligarem outro trecho)
    if (cur && /^[a-z]$/.test(t) && !(t === "a" && /^(\d|art|adct)/i.test(next))) {
      addParte({ kind: "alinea", id: t }); continue;
    }
    invalid.push(t); expect = null;
  }
  if (expect) invalid.push(expect);
  if (adctPending && !order.length) invalid.push("ADCT");
  return { keys: order, invalid };
}

type Seg = { kind: Parte["kind"]; id?: string; pai?: string; start: number; end: number };

/** Divide as linhas/parágrafos de um artigo em caput, incisos, parágrafos, alíneas e itens. */
function segmentize(items: string[]): Seg[] {
  const segs: Seg[] = [{ kind: "caput", start: 0, end: items.length }];
  let parAtual: string | undefined; let incAtual: string | undefined;
  items.forEach((l, i) => {
    if (i === 0) return;
    let kind: Seg["kind"] | null = null; let id: string | undefined; let pai: string | undefined;
    let m: RegExpMatchArray | null;
    if ((m = l.match(/^§\s*(\d+)/))) { kind = "paragrafo"; id = String(+m[1]); parAtual = id; incAtual = undefined; }
    else if (/^Par[áa]grafo [úu]nico/i.test(l)) { kind = "paragrafo"; id = "unico"; parAtual = "único"; incAtual = undefined; }
    else if ((m = l.match(/^([IVXLC]+)\s*[-–—.]\s/)) && isRoman(m[1])) { kind = "inciso"; id = m[1].toUpperCase(); pai = parAtual; incAtual = id; }
    else if ((m = l.match(/^([a-z])\)\s/))) { kind = "alinea"; id = m[1]; pai = incAtual || parAtual; }
    else if ((m = l.match(/^(\d{1,2})\s*[-–.)]\s/))) { kind = "item"; id = String(+m[1]); pai = incAtual || parAtual; }
    if (kind) { segs[segs.length - 1].end = i; segs.push({ kind, id, pai, start: i, end: items.length }); }
  });
  return segs;
}

/** Segmentos de cada parte pedida (inciso leva suas alíneas; parágrafo leva seus incisos/alíneas). */
function selectSegments(segs: Seg[], partes: Parte[]): { grupos: { parte: Parte; segs: number[] }[]; faltantes: Parte[] } {
  const grupos: { parte: Parte; segs: number[] }[] = []; const faltantes: Parte[] = [];
  const comFilhos = (idx: number, paraEm: string[]) => {
    const out = [idx];
    for (let j = idx + 1; j < segs.length && !paraEm.includes(segs[j].kind); j++) out.push(j);
    return out;
  };
  for (const p of partes) {
    let idxs: number[] = [];
    if (p.kind === "caput") idxs = [0];
    else if (p.kind === "incisos") segs.forEach((s, i) => { if (s.kind === "inciso") idxs.push(...comFilhos(i, ["inciso", "paragrafo"])); });
    else if (p.kind === "paragrafos") segs.forEach((s, i) => { if (s.kind === "paragrafo") idxs.push(...comFilhos(i, ["paragrafo"])); });
    else if (p.kind === "itens") segs.forEach((s, i) => { if (s.kind === "item") idxs.push(i); });
    else {
      let achou = segs.map((s, i) => [s, i] as const).filter(([s]) =>
        s.kind === p.kind && s.id === p.id && (!p.pai || s.pai === p.pai));
      // sem pai indicado, inciso/alínea do caput ganha do homônimo dentro de parágrafo
      if (!p.pai && achou.some(([s]) => !s.pai)) achou = achou.filter(([s]) => !s.pai);
      for (const [, i] of achou) {
        if (p.kind === "paragrafo") idxs.push(...comFilhos(i, ["paragrafo"]));
        else if (p.kind === "inciso") idxs.push(...comFilhos(i, ["inciso", "paragrafo"]));
        else idxs.push(i);
      }
    }
    idxs = [...new Set(idxs)].sort((a, b) => a - b);
    if (idxs.length) grupos.push({ parte: p, segs: idxs }); else faltantes.push(p);
  }
  return { grupos, faltantes };
}

export type LinhaFiltrada = { index: number; header?: string };

/**
 * Linhas dos artigos/trechos pedidos ("5, 37", "5-10", "5 XXIII", "37 §6"), só eles, sem vizinhos.
 * Trecho dentro do artigo vem com `header` identificando (ex.: "Art. 5º, XXIII").
 */
export function articleLineIndexes(lines: string[], input: string): { entries: LinhaFiltrada[]; indexes: number[]; found: string[]; missing: string[] } {
  const ocorrencias = new Map<string, number[][]>(); let adct = false; let cur: number[] | null = null;
  lines.forEach((l, i) => {
    if (isAdctHeading(l)) { adct = true; cur = null; }
    // "Art." sozinho numa linha e o número na seguinte (formato do Planalto)
    const m = l.match(ART_RE) || (l.trim() === "Art." && lines[i + 1]
      ? lines[i + 1].match(/^(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b/) : null);
    if (m) {
      const id = `${adct ? "A" : "C"}${parseInt(m[1], 10)}${(m[2] || "").toUpperCase()}`;
      cur = []; if (!ocorrencias.has(id)) ocorrencias.set(id, []); ocorrencias.get(id)!.push(cur);
    } else if (HEAD_RE.test(l)) cur = null;
    if (cur) cur.push(i);
  });
  const entries: LinhaFiltrada[] = []; const found: string[] = []; const missing: string[] = [];
  const jaFoi = new Set<number>();
  const push = (index: number, header?: string) => { if (!jaFoi.has(index)) { jaFoi.add(index); entries.push(header ? { index, header } : { index }); } };
  for (const k of parseTrechos(input).keys) {
    const id = `${k.adct ? "A" : "C"}${k.num}${k.suffix}`;
    const use = ocorrencias.get(id) || (!k.adct ? ocorrencias.get(`A${k.num}${k.suffix}`) : undefined);
    if (!use?.length) { missing.push(trechoLabel(k)); continue; }
    if (!k.partes) { use.forEach(occ => occ.forEach(i => push(i))); found.push(trechoLabel(k)); continue; }
    const achadas: Parte[] = []; const faltantes: Parte[] = [];
    for (const occ of use) {
      const segs = segmentize(occ.map(i => lines[i]));
      const sel = selectSegments(segs, k.partes);
      for (const g of sel.grupos) {
        if (!achadas.some(p => p.kind === g.parte.kind && p.id === g.parte.id && p.pai === g.parte.pai)) achadas.push(g.parte);
        let primeiro = true;
        for (const si of g.segs) for (let j = segs[si].start; j < segs[si].end; j++) {
          push(occ[j], primeiro && g.parte.kind !== "caput" ? `${artLabel(k).replace(/^art\./, "Art.")}, ${parteLabel(g.parte)}` : undefined);
          primeiro = false;
        }
      }
      faltantes.push(...sel.faltantes);
    }
    for (const p of faltantes) if (!achadas.some(a => a.kind === p.kind && a.id === p.id && a.pai === p.pai))
      missing.push(`${artLabel(k)}, ${parteLabel(p)}`);
    if (achadas.length) found.push(trechoLabel({ ...k, partes: achadas }));
  }
  return { entries, indexes: entries.map(e => e.index), found, missing };
}

const slug = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-zA-Z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);

export type PdfInput = { title: string; text: string; url?: string; fetchedAt?: string; articles?: string; term?: string };

/** Gera e baixa o PDF. Sem `articles` = lei inteira. Retorna avisos (artigos não encontrados). */
export async function saveLawPdf({ title, text, url, fetchedAt, articles, term }: PdfInput): Promise<{ warnings: string[] }> {
  const { jsPDF } = await import("jspdf");
  const doc = new jsPDF({ unit: "mm", format: "a4" });
  const W = 210, H = 297, M = 20, maxW = W - 2 * M, LH = 5.6;
  const warnings: string[] = [];
  let y = M;

  const ensure = (h: number) => { if (y + h > H - M) { doc.addPage(); y = M; } };
  const setF = (style: "normal" | "bold" | "italic", size: number, gray = 0) => { doc.setFont("times", style); doc.setFontSize(size); doc.setTextColor(gray); };

  // Parágrafo com prefixo opcional em negrito (ex.: "Art. 5º") e quebra manual de linha.
  const para = (txt: string, o: { size?: number; style?: "normal" | "italic"; gray?: number; boldPrefix?: string; indent?: number; gap?: number; align?: "left" | "center" } = {}) => {
    const size = o.size ?? 12, indent = o.indent ?? 0, width = maxW - indent;
    const words: { w: string; bold: boolean }[] = [];
    let rest = txt;
    if (o.boldPrefix && txt.startsWith(o.boldPrefix)) { o.boldPrefix.split(" ").forEach(w => words.push({ w, bold: true })); rest = txt.slice(o.boldPrefix.length); }
    rest.split(" ").filter(Boolean).forEach(w => words.push({ w, bold: false }));
    const lines: { w: string; bold: boolean }[][] = []; let line: typeof words = []; let lw = 0;
    const meas = (w: string, bold: boolean) => { setF(bold ? "bold" : (o.style ?? "normal"), size); return doc.getTextWidth(w); };
    setF("normal", size); const space = doc.getTextWidth(" ");
    for (const wd of words) {
      const ww = meas(wd.w, wd.bold);
      if (line.length && lw + space + ww > width) { lines.push(line); line = []; lw = 0; }
      lw += (line.length ? space : 0) + ww; line.push(wd);
    }
    if (line.length) lines.push(line);
    const lh = size * 0.47;
    for (const ln of lines) {
      ensure(lh);
      let x = M + indent;
      if (o.align === "center") { const tw = ln.reduce((a, w) => a + meas(w.w, w.bold), 0) + space * (ln.length - 1); x = (W - tw) / 2; }
      for (const wd of ln) { setF(wd.bold ? "bold" : (o.style ?? "normal"), size, o.gray ?? 0); doc.text(wd.w, x, y); x += meas(wd.w, wd.bold) + space; }
      y += lh;
    }
    y += o.gap ?? 1.6;
  };

  const drawLine = (p: string, boldNums: boolean) => {
    if (/^\(/.test(p)) return para(p, { size: 9.5, style: "italic", gray: 110, indent: 4, gap: 1.4 });
    const art = p.match(ART_RE);
    if (art) return para(p, { boldPrefix: boldNums ? art[0].replace(/\s+/g, " ") + (p[art[0].length] === "." ? "." : "") : undefined, gap: 1.8 });
    if (HEAD_RE.test(p)) { y += 2; return para(p, { style: "normal", align: "center", boldPrefix: p, gap: 2 }); }
    if (/^§|^Par[áa]grafo/i.test(p)) return para(p, { indent: 4 });
    if (/^([IVXLC]+\s*[-–—.]|[a-z]\)|\d+\s*[-–.)])/.test(p)) return para(p, { indent: 8 });
    return para(p);
  };

  // Cabeçalho
  setF("bold", 15); const tl = doc.splitTextToSize(title, maxW) as string[];
  tl.forEach(t => { doc.text(t, W / 2, y, { align: "center" }); y += 7; });
  const when = fetchedAt ? new Date(fetchedAt).toLocaleString("pt-BR") : "";
  const sub = [url ? `Fonte: ${url}` : "", when ? `Texto baixado em ${when}` : ""].filter(Boolean).join("  |  ");
  if (sub) { setF("italic", 8.5, 110); (doc.splitTextToSize(sub, maxW) as string[]).forEach(t => { doc.text(t, W / 2, y, { align: "center" }); y += 4; }); }
  let label = "Lei seca completa";
  let body: { lines: string[] }[];
  if (term && term.trim() && !(articles && articles.trim())) {
    const bl = pickByTerm(text, term);
    if (!bl.length) return { warnings: [`Nenhum artigo contém "${term.trim()}".`] };
    body = bl;
    label = `Artigos que contêm "${term.trim()}" (${bl.length}): ` + bl.map(b => `${b.adct ? "ADCT " : ""}${b.num}${b.suffix ? "-" + b.suffix : ""}`).join(", ");
  } else if (articles && articles.trim()) {
    const pk = pickArticles(text, articles);
    if (pk.missing.length) warnings.push(`Não encontrei: ${pk.missing.join(", ")}`);
    if (pk.invalid.length) warnings.push(`Ignorado: ${pk.invalid.join(", ")}`);
    if (!pk.blocks.length) return { warnings: warnings.length ? warnings : ["Nenhum artigo encontrado."] };
    body = pk.blocks;
    label = "Trechos selecionados: " + pk.labels.join(" · ");
  } else {
    body = [{ lines: reflow(text) }];
  }
  y += 2; setF("normal", 10, 90); (doc.splitTextToSize(label, maxW) as string[]).forEach(t => { doc.text(t, W / 2, y, { align: "center" }); y += 4.4; });
  doc.setDrawColor(200); doc.line(M, y, W - M, y); y += 6;

  body.forEach((b, i) => { b.lines.forEach(p => drawLine(p, true)); if (body.length > 1 || articles?.trim()) { if (i < body.length - 1) y += 3; } });

  // Rodapé com numeração
  const n = doc.getNumberOfPages();
  for (let i = 1; i <= n; i++) { doc.setPage(i); setF("normal", 8.5, 130); doc.text(`${title} - página ${i} de ${n}`, W / 2, H - 10, { align: "center" }); }

  const suffix = articles?.trim() ? "-artigos-" + slug(articles) : term?.trim() ? "-busca-" + slug(term) : "";
  doc.save(`${slug(title) || "lei-seca"}${suffix}.pdf`);
  return { warnings };
}
