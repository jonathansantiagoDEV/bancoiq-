/* Funções equivalentes às da A Bússola Draw, pedidas pelo John em
   2026-12-23 19:55, com identidade Editalize (sem copiar código,
   assets ou marca de lá). Lógica pura e testável: atalhos de
   teclado, marca-texto que segue a linha, borracha que apaga
   rabiscando, borrão de gabarito arrastável e captura da questão
   com o raciocínio por cima (flashcard / caderno de erros).
   Regra que não muda: riscar/grifar/atalho de letra só MARCA —
   responder continua exigindo o botão Confirmar. */

export type LinhaTexto = { top: number; bottom: number };
export type TracoCaptura = {
  pontos: [number, number][]; cor: string; espessura: number; marcador?: boolean;
};

const semAcento = (s: string) =>
  (s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").trim().toLowerCase();

/* Tecla -> alternativa a MARCAR (nunca confirmar). A–E direto; em
   questão Certo/Errado, C/V = Certo e E/F = Errado, qualquer que
   seja a letra exibida (A/B ou C/E). */
export function teclaParaAlternativa(
  tecla: string, letras: string[], textos: Record<string, string>,
): string | null {
  const t = (tecla || "").toUpperCase();
  if (t.length !== 1) return null;
  const certo = letras.find((l) => semAcento(textos[l] || "") === "certo");
  const errado = letras.find((l) => semAcento(textos[l] || "") === "errado");
  if (certo && errado) {
    if (t === "C" || t === "V") return certo;
    if (t === "E" || t === "F") return errado;
  }
  return letras.includes(t) ? t : null;
}

/* Enter confirma a marcada; já no gabarito, Enter/seta avança. */
export function acaoTecla(
  tecla: string, estado: { podeConfirmar: boolean; podeProxima: boolean },
): "confirmar" | "proxima" | "anterior" | null {
  if (tecla === "Enter") {
    if (estado.podeConfirmar) return "confirmar";
    return estado.podeProxima ? "proxima" : null;
  }
  if (tecla === "ArrowRight" || tecla === "n" || tecla === "N")
    return estado.podeProxima ? "proxima" : null;
  if (tecla === "ArrowLeft") return "anterior";
  return null;
}

/* Marca-texto livre: o traço gruda no centro da linha de texto mais
   próxima (dentro da tolerância), seguindo a linha em vez de
   atravessar o texto torto. Longe de qualquer linha, fica livre. */
export function snapLinha(y: number, linhas: LinhaTexto[], tolerancia = 20): number {
  let melhor: number | null = null; let dist = Infinity;
  for (const l of linhas) {
    const centro = (l.top + l.bottom) / 2;
    const d = Math.abs(y - centro);
    if (d < dist) { dist = d; melhor = centro; }
  }
  return melhor !== null && dist <= tolerancia ? Math.round(melhor) : y;
}


/* Traco como no caderno: curva suave pelos pontos medios
   (quadratica), em vez de segmentos retos serrilhados entre os
   pontos do dedo. 1 ponto vira pingo, 2 pontos linha reta. */
export function caminhoSuave(
  pontos: [number, number][], deslocY = 0,
): string {
  if (!pontos.length) return "";
  const p = pontos.map(([x, y]) => [x, y + deslocY] as [number, number]);
  const f = (n: number) => Math.round(n * 100) / 100;
  if (p.length === 1) return `M${f(p[0][0])},${f(p[0][1])} L${f(p[0][0])},${f(p[0][1])}`;
  if (p.length === 2)
    return `M${f(p[0][0])},${f(p[0][1])} L${f(p[1][0])},${f(p[1][1])}`;
  /* S-673 (John 30/12 precisao do lapis): Catmull-Rom -> Bezier
     passando EXATAMENTE por cada ponto do dedo. A quadratica por
     pontos medios cortava a esquina (curva nao passava no ponto)
     e o traco "andava" ao soltar, diferente do rascunho. */
  let d = `M${f(p[0][0])},${f(p[0][1])}`;
  for (let i = 0; i < p.length - 1; i++) {
    const p0 = p[Math.max(0, i - 1)], p1 = p[i], p2 = p[i + 1];
    const p3 = p[Math.min(p.length - 1, i + 2)];
    const c1x = p1[0] + (p2[0] - p0[0]) / 6, c1y = p1[1] + (p2[1] - p0[1]) / 6;
    const c2x = p2[0] - (p3[0] - p1[0]) / 6, c2y = p2[1] - (p3[1] - p1[1]) / 6;
    d += ` C${f(c1x)},${f(c1y)} ${f(c2x)},${f(c2y)} ${f(p2[0])},${f(p2[1])}`;
  }
  return d;
}

function distanciaPontoSegmento(
  px: number, py: number, ax: number, ay: number, bx: number, by: number,
): number {
  const dx = bx - ax, dy = by - ay;
  const len2 = dx * dx + dy * dy;
  const t = len2 ? Math.min(1, Math.max(0, ((px - ax) * dx + (py - ay) * dy) / len2)) : 0;
  const cx = ax + t * dx, cy = ay + t * dy;
  return Math.hypot(px - cx, py - cy);
}

/* Borracha rabiscando: pontos do traço têm x em % da largura da
   superfície e y em px; o ponto da borracha idem. Atingiu se
   passar a até `raio` px de qualquer segmento do traço. */
export function tracoAtingido(
  pontos: [number, number][], ponto: { x: number; y: number },
  raio: number, larguraPx: number,
): boolean {
  if (!pontos.length) return false;
  const px = (ponto.x / 100) * larguraPx, py = ponto.y;
  const conv = pontos.map(([x, y]) => [(x / 100) * larguraPx, y] as [number, number]);
  if (conv.length === 1) return Math.hypot(px - conv[0][0], py - conv[0][1]) <= raio;
  for (let i = 1; i < conv.length; i++)
    if (distanciaPontoSegmento(px, py, conv[i - 1][0], conv[i - 1][1], conv[i][0], conv[i][1]) <= raio)
      return true;
  return false;
}

/* Borracha localizada (Jon 2026-12-24 14:04: "tem que limpar a
   onde eu tocar"): apaga só os pontos do traço dentro do raio do
   dedo e devolve os trechos que sobram (o traço pode se partir
   em dois). null = não encostou, traço intacto. [] = apagou o
   traço inteiro porque o dedo passou por ele todo. Antes, tocar
   num ponto removía o traço inteiro — "limpando tudo". */
export function apagarDoTraco(
  pontos: [number, number][], ponto: { x: number; y: number },
  raio: number, larguraPx: number,
): [number, number][][] | null {
  if (!pontos.length) return null;
  const px = (ponto.x / 100) * larguraPx, py = ponto.y;
  /* Ciclo 44 performance: rejeicao rapida — se nenhum segmento do
     traco original passa a <= raio do ponto, nenhum ponto fino
     (que vive sobre os segmentos) seria tocado; nao interpolar o
     traco inteiro a toa a cada passo da borracha. */
  let perto = pontos.length === 1
    && Math.hypot((pontos[0][0] / 100) * larguraPx - px, pontos[0][1] - py) <= raio;
  for (let i = 1; i < pontos.length && !perto; i++)
    perto = distanciaPontoSegmento(px, py,
      (pontos[i - 1][0] / 100) * larguraPx, pontos[i - 1][1],
      (pontos[i][0] / 100) * larguraPx, pontos[i][1]) <= raio;
  if (!perto) return null;
  /* Borracha digital precisa (Jon 2026-12-25 09:44): interpola o
     traco em passos de ~2px antes de recortar — com pontos
     esparsos, tocar no meio de um segmento longo ou nao apagava
     nada ou derrubava o trecho inteiro. Agora apaga so o pedaco
     dentro do raio do dedo; pontas e vizinhos ficam. */
  /* Ciclo 45 (Jon 20:37 borracha mais leve): interpolacao fina
     SO nos segmentos perto do ponto (janela do raio); longe fica
     a densidade original — reinterpolar o traco inteiro a cada
     passo era o engasgo residual em traco longo. */
  const fino: [number, number][] = [];
  for (let i = 0; i < pontos.length; i++) {
    if (i === 0) { fino.push(pontos[0]); continue; }
    const [ax, ay] = pontos[i - 1], [bx, by] = pontos[i];
    const pertoSeg = distanciaPontoSegmento(px, py,
      (ax / 100) * larguraPx, ay, (bx / 100) * larguraPx, by) <= raio + 4;
    if (!pertoSeg) { fino.push([bx, by]); continue; }
    const dist = Math.hypot(((bx - ax) / 100) * larguraPx, by - ay);
    const passos = Math.max(1, Math.ceil(dist / 2));
    for (let k = 1; k <= passos; k++)
      fino.push([ax + ((bx - ax) * k) / passos, ay + ((by - ay) * k) / passos]);
  }
  const tocado = fino.map(([x, y]) =>
    Math.hypot((x / 100) * larguraPx - px, y - py) <= raio);
  if (!tocado.some(Boolean)) return null;
  const trechos: [number, number][][] = [];
  let atual: [number, number][] = [];
  fino.forEach((pt, i) => {
    if (tocado[i]) {
      if (atual.length) { trechos.push(atual); atual = []; }
    } else atual.push(pt);
  });
  if (atual.length) trechos.push(atual);
  // trecho de 1 ponto solto nao vira traco fantasma; simplifica
  // de volta a densidade original (pontas do corte preservadas)
  const simplificar = (t: [number, number][]) => {
    if (t.length <= 2) return t;
    const out: [number, number][] = [t[0]];
    for (let i = 1; i < t.length - 1; i++) {
      const ult = out[out.length - 1];
      /* ciclo 42: perto das pontas do corte (primeiros/ultimos
         ~14px) mantem a densidade fina — simplificar ali deslocava
         a borda do corte e a borracha parecia imprecisa */
      const distPonta = Math.min(
        Math.hypot(((t[i][0] - t[0][0]) / 100) * larguraPx, t[i][1] - t[0][1]),
        Math.hypot(((t[i][0] - t[t.length - 1][0]) / 100) * larguraPx,
          t[i][1] - t[t.length - 1][1]));
      if (distPonta <= 14 || Math.hypot(((t[i][0] - ult[0]) / 100) * larguraPx,
          t[i][1] - ult[1]) >= 9) out.push(t[i]);
    }
    out.push(t[t.length - 1]);
    return out;
  };
  return trechos.filter(t => t.length >= 2 ||
      (t.length === 1 && pontos.length === 1)).map(simplificar);
}

/* Ciclo 45 (Jon 20:37 borracha mais leve, ainda engasgava):
   corte pelo CAMINHO inteiro da borracha num flush, em UMA
   passada sobre o traco — antes era um apagarDoTraco por passo
   de ~4px, cada um varrendo/reinterpolando o traco todo.
   Mesma precisao: tocado = a <= raio de qualquer segmento do
   caminho; interpolacao fina (~2px) so nos segmentos do traco
   dentro da janela (bbox do caminho + raio), longe fica a
   densidade original. null = nao encostou; [] = apagou tudo. */
export function apagarDoTracoCaminho(
  pontos: [number, number][],
  caminho: { x: number; y: number }[],
  raio: number, larguraPx: number,
): [number, number][][] | null {
  if (!pontos.length || !caminho.length) return null;
  const conv = (x: number) => (x / 100) * larguraPx;
  const segBorracha: [number, number, number, number][] = [];
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (let i = 0; i < caminho.length; i++) {
    const cx = conv(caminho[i].x), cy = caminho[i].y;
    if (cx < minX) minX = cx; if (cx > maxX) maxX = cx;
    if (cy < minY) minY = cy; if (cy > maxY) maxY = cy;
    if (i > 0) segBorracha.push([conv(caminho[i - 1].x), caminho[i - 1].y, cx, cy]);
  }
  if (!segBorracha.length)
    segBorracha.push([conv(caminho[0].x), caminho[0].y, conv(caminho[0].x), caminho[0].y]);
  const distCaminho = (px: number, py: number): number => {
    if (px < minX - raio || px > maxX + raio || py < minY - raio || py > maxY + raio)
      return Infinity;
    let d = Infinity;
    for (const [ax, ay, bx, by] of segBorracha) {
      if (px < Math.min(ax, bx) - raio || px > Math.max(ax, bx) + raio
          || py < Math.min(ay, by) - raio || py > Math.max(ay, by) + raio) continue;
      const dd = distanciaPontoSegmento(px, py, ax, ay, bx, by);
      if (dd < d) d = dd;
      if (d <= raio) break;
    }
    return d;
  };
  // rejeicao rapida: nenhum segmento do traco na janela do caminho
  let perto = false;
  for (let i = 0; i < pontos.length && !perto; i++) {
    const [x, y] = pontos[i];
    const cx = conv(x);
    if (cx >= minX - raio - 8 && cx <= maxX + raio + 8
        && y >= minY - raio - 8 && y <= maxY + raio + 8) perto = true;
    else if (i > 0) {
      const [ax, ay] = pontos[i - 1];
      // segmento longo pode cruzar a janela sem ponto dentro dela
      if (Math.max(conv(ax), cx) >= minX - raio && Math.min(conv(ax), cx) <= maxX + raio
          && Math.max(ay, y) >= minY - raio && Math.min(ay, y) <= maxY + raio
          && distCaminho((conv(ax) + cx) / 2, (ay + y) / 2) <= raio + Math.hypot(cx - conv(ax), y - ay) / 2)
        perto = true;
    }
  }
  if (!perto) return null;
  const fino: [number, number][] = [];
  for (let i = 0; i < pontos.length; i++) {
    if (i === 0) { fino.push(pontos[0]); continue; }
    const [ax, ay] = pontos[i - 1], [bx, by] = pontos[i];
    const naJanela = Math.max(conv(ax), conv(bx)) >= minX - raio - 4
      && Math.min(conv(ax), conv(bx)) <= maxX + raio + 4
      && Math.max(ay, by) >= minY - raio - 4 && Math.min(ay, by) <= maxY + raio + 4;
    if (!naJanela) { fino.push([bx, by]); continue; }
    const dist = Math.hypot(conv(bx - ax), by - ay);
    const passos = Math.max(1, Math.ceil(dist / 2));
    for (let k = 1; k <= passos; k++)
      fino.push([ax + ((bx - ax) * k) / passos, ay + ((by - ay) * k) / passos]);
  }
  const tocado = fino.map(([x, y]) => distCaminho(conv(x), y) <= raio);
  if (!tocado.some(Boolean)) return null;
  const trechos: [number, number][][] = [];
  let atual: [number, number][] = [];
  fino.forEach((pt, i) => {
    if (tocado[i]) { if (atual.length) { trechos.push(atual); atual = []; } }
    else atual.push(pt);
  });
  if (atual.length) trechos.push(atual);
  const simplificar = (t: [number, number][]) => {
    if (t.length <= 2) return t;
    const out: [number, number][] = [t[0]];
    for (let i = 1; i < t.length - 1; i++) {
      const ult = out[out.length - 1];
      const distPonta = Math.min(
        Math.hypot(conv(t[i][0] - t[0][0]), t[i][1] - t[0][1]),
        Math.hypot(conv(t[i][0] - t[t.length - 1][0]), t[i][1] - t[t.length - 1][1]));
      if (distPonta <= 14 || Math.hypot(conv(t[i][0] - ult[0]), t[i][1] - ult[1]) >= 9)
        out.push(t[i]);
    }
    out.push(t[t.length - 1]);
    return out;
  };
  return trechos.filter(t => t.length >= 2 ||
      (t.length === 1 && pontos.length === 1)).map(simplificar);
}

/* Borrão arrastável preso dentro da caixa do gabarito. */
export function clampBorrao(
  pos: { x: number; y: number }, caixa: { w: number; h: number },
  borrao: { w: number; h: number },
): { x: number; y: number } {
  return {
    x: Math.min(Math.max(0, pos.x), Math.max(0, caixa.w - borrao.w)),
    y: Math.min(Math.max(0, pos.y), Math.max(0, caixa.h - borrao.h)),
  };
}

const escapar = (s: string) => (s || "")
  .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
  .replace(/"/g, "&quot;");

function quebrar(texto: string, largura = 74): string[] {
  const linhas: string[] = [];
  for (const paragrafo of (texto || "").split(/\n+/)) {
    let atual = "";
    for (const palavra of paragrafo.split(/\s+/).filter(Boolean)) {
      if (atual && atual.length + 1 + palavra.length > largura) { linhas.push(atual); atual = palavra; }
      else atual = atual ? `${atual} ${palavra}` : palavra;
    }
    if (atual) linhas.push(atual);
  }
  return linhas;
}

/* Captura da questão com o raciocínio por cima: SVG autossuficiente
   (enunciado + alternativas + traços na posição relativa + notas),
   guardado por conta no caderno de erros. Texto sempre escapado. */
export function montarCapturaSvg(dados: {
  titulo: string; enunciado: string;
  alternativas: { letra: string; texto: string }[];
  tracos: TracoCaptura[]; notas: string[]; altura: number;
}): string {
  const W = 800;
  const linhasTexto: { texto: string; negrito?: boolean }[] = [
    { texto: dados.titulo, negrito: true },
    ...quebrar(dados.enunciado).map((texto) => ({ texto })),
    ...dados.alternativas.flatMap((a) =>
      quebrar(`${a.letra}) ${a.texto}`, 72).map((texto) => ({ texto }))),
    ...dados.notas.flatMap((n) => quebrar(`Nota: ${n}`, 72).map((texto) => ({ texto }))),
  ];
  const alturaTexto = 28 + linhasTexto.length * 22 + 16;
  const H = Math.max(alturaTexto, Math.min(1600, Math.round(dados.altura) || alturaTexto));
  const textos = linhasTexto.map((l, i) =>
    `<text x="24" y="${36 + i * 22}" font-family="sans-serif" font-size="15" ${l.negrito ? 'font-weight="bold"' : ""} fill="#1e1b2e">${escapar(l.texto)}</text>`,
  ).join("");
  /* ciclo 42: mesma regra da tela — marcador num grupo unico com
     opacidade uma vez (passadas nao acumulam nem na captura),
     ponta quadrada; caneta em grupo proprio. */
  const pathTraco = (t: TracoCaptura) => {
    const d = caminhoSuave(t.pontos.map(([x, y]) =>
      [(x / 100) * W, y] as [number, number]));
    return `<path d="${d}" fill="none" stroke="${escapar(t.cor)}" stroke-width="${t.espessura}" stroke-linecap="${t.marcador ? "butt" : "round"}" stroke-linejoin="round"/>`;
  };
  const tracos = `<g opacity="0.38">${dados.tracos.filter((t) => t.marcador).map(pathTraco).join("")}</g>`
    + `<g opacity="0.92">${dados.tracos.filter((t) => !t.marcador).map(pathTraco).join("")}</g>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><rect width="${W}" height="${H}" fill="#ffffff"/>${textos}${tracos}</svg>`;
}

/* Flashcard da captura: frente = questão; verso = gabarito
   comentado + raciocínio anotado. Sem gabarito oficial, não
   inventa letra. Id determinístico por questão: capturar de novo
   atualiza o mesmo cartão, sem duplicar. */
export function montarCardCaptura(dados: {
  questaoId: number; disciplina: string; enunciado: string;
  alternativas: { letra: string; texto: string }[];
  gabarito: string | null; gabaritoTexto: string; comentario: string;
  notas: string[]; nTracos: number;
}): { id: string; frente: string; verso: string; disciplina: string; origem: string; tipo: string; tags: string; questaoId: number } {
  const alts = dados.alternativas.map((a) => `${a.letra}) ${a.texto}`).join("\n");
  const raciocinio = [
    dados.notas.length ? `Meu raciocínio anotado:\n${dados.notas.map((n) => `• ${n}`).join("\n")}` : "",
    dados.nTracos ? `(${dados.nTracos} ${dados.nTracos === 1 ? "traço" : "traços"} riscados na questão — captura completa no caderno de erros.)` : "",
  ].filter(Boolean).join("\n\n");
  const verso = dados.gabarito
    ? `**Gabarito: ${dados.gabarito}${dados.gabaritoTexto ? ` — ${dados.gabaritoTexto}` : ""}**`
      + (dados.comentario ? `\n\n${dados.comentario}` : "")
      + (raciocinio ? `\n\n${raciocinio}` : "")
    : `Questão sem gabarito cadastrado — confira na fonte antes de revisar por este cartão.`
      + (raciocinio ? `\n\n${raciocinio}` : "");
  return {
    id: `captura-q${dados.questaoId}`,
    frente: alts ? `${dados.enunciado}\n\n${alts}` : dados.enunciado,
    verso,
    disciplina: dados.disciplina || "Capturas",
    origem: "Captura da questão",
    tipo: "captura",
    tags: "captura, raciocinio",
    questaoId: dados.questaoId,
  };
}

/* Superfície de anotação do PDF importado: mesmo arquivo (nome +
   tamanho + modificação) reabre com os mesmos traços guardados. */
export function chavePdf(nome: string, tamanho: number, modificadoEm: number): string {
  const bruto = `${nome}|${tamanho}|${modificadoEm}`;
  let h = 5381;
  for (let i = 0; i < bruto.length; i++) h = ((h << 5) + h + bruto.charCodeAt(i)) >>> 0;
  return `pdf:${h.toString(36)}:superficie`;
}
