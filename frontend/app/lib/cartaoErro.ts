// Cartão de revisão do erro CURTO (ordem Jon 22:47, item 12):
// frente = só comando + trecho mínimo; verso = resposta certa +
// fundamento em até 2 linhas. Nada de crônica/enunciado inteiro na
// frente — detalhe completo só pelo botão "Ver questão".
const limpo = (s: string) => (s || "").replace(/\s+/g, " ").trim();

const frases = (s: string): string[] =>
  limpo(s).replace(/\bart\.\s/gi, "art§ ")
    .match(/[^.!?]+[.!?]+["”)]?|[^.!?]+$/g)
    ?.map(f => f.replace(/art§ /g, "art. ").trim()).filter(Boolean) ?? [];

const truncar = (s: string, max: number): string => {
  const t = limpo(s);
  if (t.length <= max) return t;
  const corte = t.slice(0, max);
  const espaco = corte.lastIndexOf(" ");
  return `${(espaco > max * 0.6 ? corte.slice(0, espaco) : corte).trim()}…`;
};

const COMANDO = /assinale|marque|julgue|é correto|é incorreto|está correto|está incorreto|exceto|de acordo com|considerando|nesse caso|diante do exposto/i;

/** Frente curta: trecho mínimo (1ª frase/contexto curto) + comando. */
export function frenteCurtaErro(contexto: string, enunciado: string): string {
  const ctx = limpo(contexto);
  const en = limpo(enunciado);
  const todas = frases(en);
  const comando = [...todas].reverse().find(f => COMANDO.test(f))
    || todas[todas.length - 1] || en;
  // trecho mínimo: contexto curto ou a primeira frase que não é o comando
  const trechoBruto = ctx && ctx.length <= 220 ? ctx
    : todas.find(f => f !== comando) || "";
  const trecho = truncar(trechoBruto, 180);
  const cmd = truncar(comando, 220);
  if (!trecho || trecho === cmd) return cmd || "Veja a questão completa no botão abaixo.";
  return `${trecho}\n\n${cmd}`;
}

/** Fundamento curto: base legal ou as 2 primeiras frases do comentário. */
export function fundamentoCurto(explanation: string, legalBasis: string): string {
  const base = limpo(legalBasis);
  if (base) return truncar(base, 220);
  const duas = frases(explanation).slice(0, 2).join(" ");
  return truncar(duas || limpo(explanation), 220);
}

export function versoCurtoErro(letra: string, textoAlt: string,
                               explanation: string, legalBasis: string): string {
  const resposta = `Resposta certa: ${letra}${textoAlt ? ` — ${truncar(textoAlt, 160)}` : ""}`;
  const fundamento = fundamentoCurto(explanation, legalBasis);
  return fundamento ? `${resposta}\n\n${fundamento}` : resposta;
}
