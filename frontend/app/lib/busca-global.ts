// Busca global (S-774): lógica pura, sem rede.
// Lei conhecida responde do catálogo local na mesma tecla; o servidor
// só complementa. "80/1994", "LC 80" e "Lei Complementar 80/1994"
// encontram a mesma lei, com a exata por número/ano primeiro.

export type LeiBusca = { key: string; titulo: string; trecho: string; linha?: number | null };

const EXPANSOES: Record<string, string> = {
  lc: "lei complementar",
  cf: "constituicao federal",
  cdc: "codigo de defesa do consumidor",
  cpc: "codigo de processo civil",
  cpp: "codigo de processo penal",
  clt: "consolidacao das leis do trabalho",
  eca: "estatuto da crianca e do adolescente",
  lgpd: "lei geral de protecao de dados",
  lai: "lei de acesso a informacao",
};

/** Forma comparável: sem acento, sem "nº", pontuação vira espaço,
 *  sigla conhecida expandida (LC -> lei complementar). */
export function canonBusca(v: unknown): string {
  const base = String(v ?? "")
    .normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/\bn[ºo°.]?\s*/g, " ")
    .replace(/[^a-z0-9]+/g, " ")
    .trim().replace(/\s+/g, " ");
  if (!base) return "";
  return base.split(" ").map((t) => EXPANSOES[t] || t).join(" ");
}

export function tokensBusca(termo: string): string[] {
  return canonBusca(termo).split(" ").filter(Boolean);
}

/** Casa quando todos os tokens do termo estão no texto (ordem livre):
 *  "defensoria publica" e "LC 80" funcionam sem frase exata. */
export function casaBusca(texto: unknown, termo: string): boolean {
  const tokens = tokensBusca(termo);
  if (!tokens.length) return false;
  const palheiro = ` ${canonBusca(texto)} `;
  return tokens.every((t) => palheiro.includes(t));
}

function numeroAno(texto: string): { numero: string; ano: string } | null {
  const m = String(texto).match(/(\d[\d.]*)\s*\/\s*(\d{4})/);
  if (!m) return null;
  return { numero: m[1].replace(/\./g, "").replace(/^0+(?=\d)/, ""), ano: m[2] };
}

/** Menor = melhor. Lei exata por número/ano ganha de tudo. */
export function pontuarLei(titulo: string, termo: string): number {
  const alvo = numeroAno(termo);
  const daLei = numeroAno(titulo);
  if (alvo && daLei && alvo.numero === daLei.numero && alvo.ano === daLei.ano) return 0;
  const tokens = tokensBusca(termo);
  const numeros = tokens.filter((t) => /^\d+$/.test(t));
  const canonTitulo = canonBusca(titulo);
  const tokensTitulo = canonTitulo.split(" ");
  // "LC 80" / "lei 14133": número da lei presente como token do título
  if (numeros.length && numeros.every((n) =>
      tokensTitulo.includes(n.replace(/\./g, "")) || tokensTitulo.includes(n))
      && casaBusca(titulo, termo)) return 1;
  if (canonTitulo === canonBusca(termo)) return 1;
  if (canonTitulo.startsWith(canonBusca(termo))) return 2;
  if (casaBusca(titulo, termo)) return 3;
  return 4;
}

export function ordenarLeis<T extends { titulo?: string }>(leis: T[], termo: string): T[] {
  return leis.map((l, i) => ({ l, i, p: pontuarLei(l.titulo || "", termo) }))
    .sort((a, b) => a.p - b.p || a.i - b.i).map(({ l }) => l);
}

/** Catálogo de leis já baixado neste aparelho (bancoiq_lei_catalogo):
 *  grupos com topics {key,title}. Sem rede, sem esperar servidor. */
export function leisDoCatalogoLocal(grupos: unknown): LeiBusca[] {
  if (!Array.isArray(grupos)) return [];
  const leis: LeiBusca[] = [];
  const vistas = new Set<string>();
  for (const g of grupos) {
    const topics = (g as any)?.topics;
    if (!Array.isArray(topics)) continue;
    for (const t of topics) {
      const key = typeof t?.key === "string" ? t.key : "";
      const titulo = typeof t?.title === "string" ? t.title.trim() : "";
      if (!key || !titulo || vistas.has(key)) continue;
      vistas.add(key);
      leis.push({ key, titulo, trecho: "" });
    }
  }
  return leis;
}

export type ResultadosBusca = {
  topicos: any[]; leis: any[]; questoes: any[]; anotacoes: any[]; mapas: any[];
};

/** Melhor destino do Enter: lei exata primeiro, depois lei, tópico,
 *  questão, anotação e mapa — sempre um item que abre alguma tela. */
export function melhorResultado(
  r: ResultadosBusca | null, termo: string,
): { tipo: "lei" | "topico" | "questao" | "anotacao" | "mapa"; item: any } | null {
  if (!r) return null;
  const leis = ordenarLeis(r.leis || [], termo);
  if (leis.length) return { tipo: "lei", item: leis[0] };
  if (r.topicos?.length) return { tipo: "topico", item: r.topicos[0] };
  if (r.questoes?.length) return { tipo: "questao", item: r.questoes[0] };
  const anotacao = (r.anotacoes || []).find((a: any) =>
    /^q:\d+:/.test(String(a.scope)) || /^lei:[^:]+:/.test(String(a.scope)));
  if (anotacao) return { tipo: "anotacao", item: anotacao };
  if (r.mapas?.length) return { tipo: "mapa", item: r.mapas[0] };
  return null;
}
