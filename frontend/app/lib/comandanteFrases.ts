// Frases do Modo Comandante: elogio forte no acerto, esculacho engraçado
// no erro — nunca humilhante, sempre apontando para o gabarito comentado
// e para a revisão espaçada. Lógica pura, testável fora do navegador.
export type ContextoFrase = {
  disciplina?: string;
  assunto?: string;
  sequencia?: number; // acertos (ou erros) seguidos, incluindo o atual
};

type Molde = (c: ContextoFrase) => string;
const disc = (c: ContextoFrase) => c.disciplina || "essa matéria";
const tema = (c: ContextoFrase) => c.assunto || disc(c);

export const ELOGIOS: Molde[] = [
  () => "É ASSIM, SOLDADO! A Defensoria já tá separando tua cadeira!",
  (c) => `ACERTOU! ${disc(c)} tá dominada, e a FCC que se cuide!`,
  () => "PERFEITO! Se a prova fosse hoje, tu já tava dentro!",
  (c) => `Isso aí! ${tema(c)} não te pega mais, SOLDADO!`,
  () => "BOA! Esse é o ritmo de quem vai passar, sem choro!",
  (c) => c.sequencia && c.sequencia >= 3
    ? `${c.sequencia} ACERTOS SEGUIDOS! Tá impossível hoje, SOLDADO!`
    : "ACERTOU, SOLDADO! Continua nesse passo firme!",
  () => "EXCELENTE! Teu filho vai ter orgulho desse pai concursado!",
  (c) => `Mandou bem em ${disc(c)}! A banca tentou, mas não conseguiu!`,
  () => "ISSO! Questão resolvida como manda o regulamento!",
  () => "ACERTOU! Nem precisou de gel, foi direto no alvo!",
  (c) => `${tema(c)}: CONQUISTADO! Próxima missão, SOLDADO!`,
  () => "BRILHANTE! Se manter esse ritmo, a vaga é tua!",
  (c) => c.sequencia && c.sequencia >= 5
    ? `${c.sequencia} SEGUIDAS! Isso não é sorte, é PREPARAÇÃO!`
    : "CERTO, SOLDADO! É assim que se constrói a aprovação!",
  () => "ACERTOU! O comandante aqui tá quase emocionado. QUASE!",
];

export const ESCULACHOS: Molde[] = [
  () => "NEGATIVO, SOLDADO! Lê o gabarito comentado e essa volta amanhã na revisão!",
  (c) => `ERROU! ${tema(c)} te derrubou, mas na revisão tu dá o troco!`,
  () => "ATENÇÃO! A FCC te pegou nessa. Estuda o comentário que ela não pega de novo!",
  (c) => `Que isso, SOLDADO?! ${disc(c)} exige mais de ti. Revisão nela!`,
  () => "NÃO, NÃO, NÃO! Respira, lê o gabarito e aprende onde tropeçou!",
  (c) => c.sequencia && c.sequencia >= 3
    ? `${c.sequencia} ERROS SEGUIDOS! Pausa, água, e volta focado, SOLDADO!`
    : "ERROU, SOLDADO! Mas erro revisado vira acerto na prova!",
  () => "CAIU NA PEGADINHA! Acontece. Agora lê o comentário e nunca mais!",
  (c) => `${tema(c)}: 1 x 0 pra banca. Na revisão espaçada tu empata e vira!`,
  () => "NEGATIVO! Não é pra desanimar, é pra REVISAR. Avante!",
  () => "ERROU! Se fosse Free Fire, tu tinha caído sem gel. Levanta e revisa!",
  (c) => `SOLDADO, ${disc(c)} não se decora no grito, se fixa na revisão!`,
  () => "QUASE! Mas quase não aprova. Lê o gabarito comentado com atenção!",
  () => "ERROU ESSA, mas a próxima igual a ela é tua. Confia no processo!",
  (c) => c.sequencia && c.sequencia >= 2
    ? "OUTRA ERRADA! Tá com a cabeça onde, SOLDADO? Foco e revisão!"
    : "NEGATIVO, SOLDADO! Marca esse erro e volta nele amanhã!",
];

// Escolhe uma frase sem repetir a anterior (comparada já montada).
export function escolherFrase(
  tipo: "elogio" | "esculacho",
  ctx: ContextoFrase,
  anterior?: string | null,
  rng: () => number = Math.random,
): string {
  const moldes = tipo === "elogio" ? ELOGIOS : ESCULACHOS;
  const opcoes = moldes.map((m) => m(ctx)).filter((f) => f !== anterior);
  const lista = opcoes.length ? opcoes : moldes.map((m) => m(ctx));
  return lista[Math.min(lista.length - 1, Math.floor(rng() * lista.length))];
}

// Reação única no resultado do simulado (durante a prova, silêncio).
export function fraseSimulado(nota: number): string {
  if (nota >= 85) return `NOTA ${nota}! ISSO É PADRÃO APROVAÇÃO, SOLDADO! Mantém esse ritmo até fevereiro!`;
  if (nota >= 70) return `NOTA ${nota}! Tá no caminho certo, SOLDADO! Agora ataca os assuntos fracos e sobe mais!`;
  if (nota >= 55) return `NOTA ${nota}. Nem bom, nem desastre, SOLDADO. Os erros já estão na revisão: é lá que a nota sobe!`;
  if (nota >= 40) return `NOTA ${nota}?! SOLDADO, a gente precisa conversar... com o gabarito comentado. Revisa os erros e volta mais forte!`;
  return `NOTA ${nota}. Respira, SOLDADO. Simulado ruim hoje é melhor que surpresa na prova. Revisão espaçada neles, um dia de cada vez!`;
}
