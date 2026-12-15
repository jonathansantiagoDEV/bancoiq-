// Geração de PDF da lei seca, 100% no navegador (jsPDF). Sem mexer no backend.

export type Block = { num: number; suffix: string; adct: boolean; lines: string[] };

const ART_RE = /^Art\.?\s*(\d+)\s*[º°o]?\s*(?:-\s*([A-Z]{1,2}))?\b/;
const HEAD_RE = /^(PARTE|LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|ATO DAS DISPOSI|DISPOSI[ÇC][ÕO]ES)\b/i;
const NEW_PARA_RE = /^(Art\.?\s*\d|§|Par[áa]grafo [úu]nico|[IVXLC]+\s*[-–—.]|[a-z]\)|\d+\s*[-–.)]|\(|PARTE|LIVRO|T[ÍI]TULO|CAP[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|ATO DAS)/i;

const clean = (s: string) =>
  s.replace(/[   ]/g, " ").replace(/[​-‍﻿]/g, "").replace(/[“”]/g, '"').replace(/[‘’]/g, "'").replace(/\s+$/g, "");

/** Junta linhas quebradas no meio da frase (o texto vem com quebra fixa) em parágrafos. */
export function reflow(raw: string): string[] {
  const out: string[] = [];
  let cur = "";
  for (const l0 of raw.split(/\r?\n/)) {
    const l = clean(l0).trim();
    if (!l) { if (cur) out.push(cur); cur = ""; continue; }
    const isAnnotation = /^\(/.test(l) || /^\(/.test(cur) && /\)$/.test(cur);
    if (!cur || NEW_PARA_RE.test(l) || isAnnotation) { if (cur) out.push(cur); cur = l; }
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
    if (/ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS/i.test(p) && !ART_RE.test(p)) adct = true;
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

/** Aceita: "5, 37, 144", "150-152", "5-A", "ADCT 10", "adct 3-5" (separadores: vírgula, ; ou espaço). */
export function parseSelection(input: string): Selection {
  const keys: Selection["keys"] = []; const invalid: string[] = [];
  for (const group of input.replace(/\b(art(igos?)?\.?)\b/gi, " ").replace(/[º°]/g, "").split(/[,;]+/)) {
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

export type Picked = { blocks: Block[]; missing: string[]; invalid: string[] };

export function pickArticles(raw: string, input: string): Picked {
  const all = splitArticles(raw);
  const { keys, invalid } = parseSelection(input);
  const blocks: Block[] = []; const missing: string[] = []; const seen = new Set<string>();
  for (const k of keys) {
    const id = `${k.adct ? "A" : "C"}${k.num}${k.suffix}`;
    if (seen.has(id)) continue; seen.add(id);
    const found = all.filter(b => b.num === k.num && b.suffix === k.suffix && b.adct === k.adct);
    // se pediu sem "ADCT" e só existe no ADCT (leis que não são a CF), usa mesmo assim
    const fallback = !found.length && !k.adct ? all.filter(b => b.num === k.num && b.suffix === k.suffix) : [];
    const use = found.length ? found : fallback;
    if (use.length) blocks.push(...use); else missing.push(`${k.adct ? "ADCT " : ""}${k.num}${k.suffix ? "-" + k.suffix : ""}`);
  }
  return { blocks, missing, invalid };
}

/** Índices das linhas dos artigos pedidos ("5, 37", "5-10", "ADCT 10"), só eles, sem vizinhos. */
export function articleLineIndexes(lines: string[], input: string): { indexes: number[]; found: string[]; missing: string[] } {
  const ranges = new Map<string, number[]>(); let adct = false; let cur: string | null = null;
  lines.forEach((l, i) => {
    if (/ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS/i.test(l) && !ART_RE.test(l)) { adct = true; cur = null; }
    const m = l.match(ART_RE);
    if (m) { cur = `${adct ? "A" : "C"}${parseInt(m[1], 10)}${(m[2] || "").toUpperCase()}`; if (!ranges.has(cur)) ranges.set(cur, []); }
    else if (HEAD_RE.test(l)) cur = null;
    if (cur) ranges.get(cur)!.push(i);
  });
  const indexes: number[] = []; const found: string[] = []; const missing: string[] = []; const seen = new Set<string>();
  for (const k of parseSelection(input).keys) {
    const id = `${k.adct ? "A" : "C"}${k.num}${k.suffix}`;
    if (seen.has(id)) continue; seen.add(id);
    const use = ranges.get(id) || (!k.adct ? ranges.get(`A${k.num}${k.suffix}`) : undefined);
    if (use) { indexes.push(...use); found.push(`${k.adct ? "ADCT " : ""}${k.num}${k.suffix ? "-" + k.suffix : ""}`); }
    else missing.push(`${k.adct ? "ADCT " : ""}${k.num}${k.suffix ? "-" + k.suffix : ""}`);
  }
  return { indexes, found, missing };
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
    if (pk.missing.length) warnings.push(`Não encontrei: art. ${pk.missing.join(", ")}`);
    if (pk.invalid.length) warnings.push(`Ignorado: ${pk.invalid.join(", ")}`);
    if (!pk.blocks.length) return { warnings: warnings.length ? warnings : ["Nenhum artigo encontrado."] };
    body = pk.blocks;
    label = "Artigos selecionados: " + pk.blocks.map(b => `${b.adct ? "ADCT " : ""}${b.num}${b.suffix ? "-" + b.suffix : ""}`).join(", ");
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
