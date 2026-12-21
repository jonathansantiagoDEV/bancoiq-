// Concurso configurável por conta: a plataforma serve qualquer edital.
// Conta nova cadastra o próprio concurso e as próprias matérias, do
// zero: não existe matéria padrão nem preset para quem acabou de criar
// a conta. O preset DPE-PB abaixo só preserva contas antigas que já o
// tinham salvo (conta principal do John); concurso salvo manda.
export type MateriaEdital = { nome: string; topicos: string[] };
export type BlocoEdital = { nome: string; materias: MateriaEdital[] };
export type Concurso = {
  nome: string; cargo: string; banca: string; dataProva: string; // AAAA-MM-DD
  materias: string[]; preset?: string;
  horasDia?: number; // meta da própria conta; ausente = sem meta
  blocos?: BlocoEdital[]; // edital verticalizado revisado pela pessoa
};

// Edital DPE-PB Técnico sem especialidade: 3 matérias de Conhecimentos
// Gerais + 6 blocos de Conhecimentos Específicos = 9 matérias/blocos.
// Os grupos vulneráveis são UM bloco do edital; os cinco nomes abaixo
// seguem existindo só como subtemas internos de classificação do acervo.
export const BLOCO_VULNERAVEIS_DPE = "Direito da Criança, do Adolescente, do Idoso, da Pessoa com Deficiência, da Mulher e da Pessoa em Situação de Rua";
export const SUBTEMAS_VULNERAVEIS_DPE = [
  "Direito da Criança e do Adolescente", "Direito do Idoso",
  "Direito da Pessoa com Deficiência", "Direito da Mulher",
  "Direito da Pessoa em Situação de Rua",
];
export const MATERIAS_DPE = [
  "Língua Portuguesa", "Legislação da Defensoria",
  "Conhecimentos Jurídicos e Institucionais",
  "Administração Pública Aplicada às Defensorias", "Direito do Consumidor",
  "Direito Constitucional", "Direito Administrativo", "Direitos Humanos",
  BLOCO_VULNERAVEIS_DPE,
];
/** Nome de apresentação no escopo do edital: subtema vulnerável conta
 *  dentro do bloco único; qualquer outro nome passa intacto. */
export const disciplinaEditalDpe = (nome: string) =>
  SUBTEMAS_VULNERAVEIS_DPE.includes(nome) ? BLOCO_VULNERAVEIS_DPE : nome;
/** Lista de matérias no escopo do edital (conta antiga salva com os 13
 *  nomes fatiados volta a 9, sem apagar a configuração salva). */
export const materiasEditalDpe = (lista: string[]) =>
  [...new Set((lista || []).filter(Boolean).map(disciplinaEditalDpe))];

export const CONCURSO_DPE: Concurso = {
  nome: "DPE-PB", cargo: "Técnico da Defensoria", banca: "FCC",
  dataProva: "2027-02-28", materias: MATERIAS_DPE, preset: "dpe-pb",
};

/** Concurso só vale com nome E matérias cadastradas pela pessoa.
 *  Sem matérias não há cronograma: nada de grade padrão emprestada. */
export const concursoValido = (c: any): c is Concurso =>
  !!c && typeof c.nome === "string" && c.nome.trim().length > 0
  && Array.isArray(c.materias)
  && c.materias.some((m: any) => typeof m === "string" && m.trim().length > 0);

export const materiasDoConcurso = (c: Concurso | null): string[] =>
  [...new Set([...(c?.materias || []),
    ...((c?.blocos || []).flatMap((b) => (b.materias || []).map((m) => m.nome)))]
    .map((m) => (m || "").trim()).filter(Boolean))];

export const blocosDoConcurso = (c: Concurso | null): BlocoEdital[] =>
  (c?.blocos || []).map((b) => ({
    nome: (b.nome || "Edital").trim() || "Edital",
    materias: (b.materias || [])
      .map((m) => ({ nome: (m.nome || "").trim(),
                     topicos: [...new Set((m.topicos || []).map((t) => (t || "").trim()).filter(Boolean))] }))
      .filter((m) => m.nome),
  })).filter((b) => b.materias.length);

/** Grade seg–dom da própria conta: gira SOMENTE as matérias que a
 *  pessoa cadastrou. O deslocamento inicial sai do concurso dela
 *  (nome/cargo/banca/data/horas), então contas com editais ou metas
 *  diferentes não nascem com a mesma grade; duas contas com tudo
 *  igual têm a mesma base, mas progresso/metas seguem individuais.
 *  Sem matérias cadastradas, grade vazia — nunca matéria padrão. */
export const gradeSemanaConta = (c: Concurso | null): string[] => {
  const ms = materiasDoConcurso(c);
  if (!ms.length) return [];
  const semente = [c?.nome, c?.cargo, c?.banca, c?.dataProva,
    c?.horasDia ? String(c.horasDia) : ""].filter(Boolean).join("|");
  let h = 0;
  for (let i = 0; i < semente.length; i++) h = ((h << 5) - h + semente.charCodeAt(i)) >>> 0;
  const inicio = ms.length ? h % ms.length : 0;
  return Array.from({ length: 7 }, (_, i) => ms[(inicio + i) % ms.length]);
};

export const rotuloConcurso = (c: Concurso | null) =>
  c ? [c.nome, c.cargo].filter(Boolean).join(" · ") : "Configure seu concurso";

export const dataProvaBR = (c: Concurso | null) => {
  if (!c?.dataProva) return "";
  const [a, m, d] = c.dataProva.split("-");
  return d && m && a ? `${d}/${m}/${a}` : c.dataProva;
};

export const diasAteProva = (c: Concurso | null) => {
  if (!c?.dataProva) return 0;
  // Diferença de datas do calendário (não de horas): 21/12 até a prova
  // em 28/02 = 69, igual aos dias de estudo restantes contando hoje
  // até a véspera. Não é o tamanho do cronograma (76 dias desde 14/12).
  const [a, m, d] = c.dataProva.split("-").map(Number);
  const hoje = new Date();
  const prova = Date.UTC(a, m - 1, d);
  const hojeData = Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
  return Math.max(0, Math.round((prova - hojeData) / 86400000));
};

/** Matéria do dia da conta: sai da grade dela (matérias cadastradas).
 *  Sem matérias, vazio — o Hoje pede o cadastro em vez de emprestar
 *  matéria de outro concurso/conta. */
export const materiaDoDiaGenerica = (c: Concurso | null) => {
  const grade = gradeSemanaConta(c);
  if (!grade.length) return "";
  return grade[(new Date().getDay() + 6) % 7] || "";
};
