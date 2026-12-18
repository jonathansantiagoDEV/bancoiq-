/* Questões geradas (IA e banco de inéditas) viram flashcards
   automaticamente: frente = pergunta com alternativas, verso =
   gabarito comentado. Deck por lei/artigo, sem duplicar (id
   determinístico pelo conteúdo), revisão espaçada vencendo hoje e
   sincronia pela conta (bancoiq_flash_manuais/agenda já sobem pelo
   estadoConta; métricas idem). Métricas reais do dashboard de IA:
   geradas, respostas, acertos, sessões — só o que aconteceu. */

export type QuestaoGeradaLike = {
  id?: string; statement: string; options: Record<string, string>;
  answer: string; explanation: string; artigo?: string;
};
export type CardIa = {
  id: string; frente: string; verso: string; disciplina: string;
  origem: string; tipo: string; tags: string;
};
type MetaGeracao = { lei: string; labels?: string[]; fonte: "ia" | "banco" | "mista" };

const normalizar = (s: string) => (s || "").toLowerCase()
  .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
  .replace(/[^a-z0-9]+/g, " ").trim();
const hash = (s: string) => {
  let h1 = 5381, h2 = 52711;
  for (let i = 0; i < s.length; i++) {
    h1 = ((h1 << 5) + h1 + s.charCodeAt(i)) >>> 0;
    h2 = ((h2 << 5) + h2 + s.charCodeAt(i)) >>> 0;
  }
  return `${h1.toString(36)}${h2.toString(36)}`;
};
export const idCardIa = (q: QuestaoGeradaLike) =>
  `ia-${hash(normalizar(q.statement) + "|" + normalizar(q.options?.[q.answer] || q.answer))}`;

export function donoAtual(): string {
  try {
    const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
    if (u?.id && localStorage.getItem("bancoiq_token")) return `user:${u.id}`;
    const aluno = localStorage.getItem("bancoiq_aluno") || "";
    return aluno ? `aluno:${aluno}` : "visitante";
  } catch { return "visitante"; }
}
const lerJson = <T,>(chave: string, padrao: T): T => {
  try { const v = JSON.parse(localStorage.getItem(chave) || "null"); return v ?? padrao; }
  catch { return padrao; }
};
const gravarJson = (chave: string, valor: unknown) => {
  try { localStorage.setItem(chave, JSON.stringify(valor)); } catch {}
};
const isoDia = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

export function montarCardIa(q: QuestaoGeradaLike, meta: MetaGeracao): CardIa {
  const alternativas = "ABCDE".split("")
    .filter((L) => q.options?.[L])
    .map((L) => `${L}) ${q.options[L]}`).join("\n");
  const artigo = (q.artigo || "").trim() || (meta.labels || []).join(", ");
  const deck = [meta.lei, artigo].filter(Boolean).join(" · ");
  return {
    id: idCardIa(q),
    frente: alternativas ? `${q.statement}\n\n${alternativas}` : q.statement,
    verso: `**Gabarito: ${q.answer}${q.options?.[q.answer] ? ` — ${q.options[q.answer]}` : ""}**`
      + (q.explanation ? `\n\n${q.explanation}` : "")
      + (artigo ? `\n\nFundamentação: ${meta.lei}${artigo ? `, ${artigo}` : ""}.` : ""),
    disciplina: deck || "Geradas por IA",
    origem: meta.fonte === "banco" ? "Banco de inéditas" : "Gerada por IA",
    tipo: "lei",
    tags: [meta.lei, artigo, "gerada-ia"].filter(Boolean).join(", "),
  };
}

/* ---- métricas reais (dashboard só de IA em Estatísticas) ---- */
export type MetricasIa = {
  geradas: Record<string, { lei: string; artigo: string; fonte: string; em: number }>;
  respostas: Record<string, { cardId: string; lei: string; artigo: string; correta: boolean; em: number }>;
  sessoes: Record<string, { lei: string; labels: string[]; total: number; em: number }>;
};
const chaveMetricas = (dono: string) => `bancoiq_ia_metricas_${dono}`;
export const lerMetricasIa = (dono: string): MetricasIa =>
  lerJson<MetricasIa>(chaveMetricas(dono), { geradas: {}, respostas: {}, sessoes: {} });

function registrarGeradas(cards: CardIa[], meta: MetaGeracao, dono: string) {
  const m = lerMetricasIa(dono);
  let mudou = false;
  for (const c of cards) {
    if (!m.geradas[c.id]) {
      m.geradas[c.id] = { lei: meta.lei, artigo: c.disciplina, fonte: meta.fonte, em: Date.now() };
      mudou = true;
    }
  }
  if (mudou) gravarJson(chaveMetricas(dono), m);
}
export function registrarSessaoIa(sessaoId: string, meta: MetaGeracao, total: number) {
  const dono = donoAtual();
  const m = lerMetricasIa(dono);
  if (!m.sessoes[sessaoId]) {
    m.sessoes[sessaoId] = { lei: meta.lei, labels: meta.labels || [], total, em: Date.now() };
    gravarJson(chaveMetricas(dono), m);
  }
}
export function registrarRespostaIa(
  sessaoId: string, indice: number, q: QuestaoGeradaLike,
  meta: MetaGeracao, letra: string,
) {
  const dono = donoAtual();
  const m = lerMetricasIa(dono);
  const chave = `${sessaoId}:${indice}:${idCardIa(q)}`;
  if (m.respostas[chave]) return;
  m.respostas[chave] = {
    cardId: idCardIa(q), lei: meta.lei,
    artigo: (q.artigo || "").trim() || (meta.labels || []).join(", "),
    correta: letra === q.answer, em: Date.now(),
  };
  gravarJson(chaveMetricas(dono), m);
}

/* Salva os cards no baralho do dono (mesma chave que a tela
   Flashcards lê e que sincroniza pela conta). Dedup por id e por
   frente normalizada. Card novo entra vencendo hoje na revisão
   espaçada; agenda existente nunca é resetada. */
export function salvarFlashcardsIa(
  questoes: QuestaoGeradaLike[], meta: MetaGeracao,
): { novos: number; total: number } {
  const validas = (questoes || []).filter((q) => q?.statement && q?.answer);
  if (!validas.length) return { novos: 0, total: 0 };
  const dono = donoAtual();
  const chaveCards = `bancoiq_flash_manuais_${dono}`;
  const existentes = lerJson<CardIa[]>(chaveCards, []);
  const ids = new Set(existentes.map((c) => c.id));
  const frentes = new Set(existentes.map((c) => normalizar(c.frente)));
  const cards = validas.map((q) => montarCardIa(q, meta));
  const novosCards = cards.filter((c) => !ids.has(c.id) && !frentes.has(normalizar(c.frente)));
  registrarGeradas(cards, meta, dono);
  if (novosCards.length) {
    gravarJson(chaveCards, [...existentes, ...novosCards]);
    const chaveAgenda = `bancoiq_flash_agenda_${dono}`;
    const agenda = lerJson<Record<string, { etapa: number; vence: string }>>(chaveAgenda, {});
    const hoje = isoDia(new Date());
    for (const c of novosCards) if (!agenda[c.id]) agenda[c.id] = { etapa: 0, vence: hoje };
    gravarJson(chaveAgenda, agenda);
    try {
      window.dispatchEvent(new CustomEvent("bancoiq:estado-sincronizado",
        { detail: { chaves: ["bancoiq_flash_manuais", "bancoiq_flash_agenda"] } }));
    } catch {}
  }
  return { novos: novosCards.length, total: cards.length };
}

/* Retroativo: a sessão gerada guardada no aparelho/conta (a que o
   John já está respondendo) vira flashcards questão por questão e
   as respostas já dadas entram nas métricas, sem duplicar. */
const NOMES_LEIS: Record<string, string> = {
  cf88: "Constituição Federal de 1988", "cf88-b": "Constituição Federal de 1988",
  "lc80-1994": "Lei Complementar nº 80/1994", "ec45-2004": "Emenda Constitucional nº 45/2004",
  "ec80-2014": "Emenda Constitucional nº 80/2014", cepb: "Constituição do Estado da Paraíba",
  "lc205-2024-pb": "Lei Complementar nº 205/2024 (Paraíba)",
  "lc58-2003-pb": "Lei Complementar nº 58/2003 (Paraíba)",
  lai: "Lei nº 12.527/2011 – Lei de Acesso à Informação",
  lgpd: "Lei nº 13.709/2018 – LGPD", l13460: "Lei nº 13.460/2017",
  cdc: "Lei nº 8.078/1990 – Código de Defesa do Consumidor",
  l14133: "Lei nº 14.133/2021 – Licitações e Contratos",
  l8429: "Lei nº 8.429/1992 – Improbidade Administrativa",
  d678: "Decreto nº 678/1992 – Pacto de São José",
  eca: "Lei nº 8.069/1990 – ECA", sinase: "Lei nº 12.594/2012 – SINASE",
  pni: "Lei nº 8.842/1994 – Política Nacional do Idoso",
  idoso: "Lei nº 10.741/2003 – Estatuto da Pessoa Idosa",
  l7853: "Lei nº 7.853/1989", epd: "Lei nº 13.146/2015 – Estatuto da Pessoa com Deficiência",
  mdp: "Lei nº 11.340/2006 – Lei Maria da Penha", l12845: "Lei nº 12.845/2013",
  d7053: "Decreto nº 7.053/2009 – População em Situação de Rua",
};
export function converterHistoricoIa(nomeLei?: string): number {
  try {
    const estado = lerJson<any>("bancoiq_lei_estado_v1", null);
    const sessao = estado?.sessao;
    if (!sessao?.questions?.length) return 0;
    const meta: MetaGeracao = {
      lei: nomeLei || NOMES_LEIS[estado.key] || estado.key || "Lei seca",
      labels: sessao.labels || [], fonte: sessao.fonte || "ia",
    };
    const { total } = salvarFlashcardsIa(sessao.questions, meta);
    registrarSessaoIa(sessao.id, meta, sessao.questions.length);
    Object.entries(estado.respostasGeradas || {}).forEach(([i, letra]) => {
      const q = sessao.questions[Number(i)];
      if (q) registrarRespostaIa(sessao.id, Number(i), q, meta, String(letra));
    });
    return total;
  } catch { return 0; }
}
