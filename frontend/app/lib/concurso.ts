// Concurso configurável por conta: a plataforma serve qualquer edital.
// O preset DPE-PB é o padrão do produto: conta logada sem concurso
// salvo nasce nele; concurso próprio salvo no servidor continua mandando.
export type Concurso = {
  nome: string; cargo: string; banca: string; dataProva: string; // AAAA-MM-DD
  materias: string[]; preset?: string;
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

export const MATERIAS_GENERICAS = [
  "Língua Portuguesa", "Raciocínio Lógico", "Informática",
  "Direito Constitucional", "Direito Administrativo",
];

export const concursoValido = (c: any): c is Concurso =>
  !!c && typeof c.nome === "string" && c.nome.trim().length > 0;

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

/** Matéria do dia genérica (concurso sem cronograma próprio): gira as
 *  matérias do edital pelos dias da semana, sem matéria nova inventada. */
export const materiaDoDiaGenerica = (c: Concurso | null) => {
  const ms = (c?.materias || []).filter(Boolean);
  if (!ms.length) return "";
  const hoje = new Date();
  const diaAno = Math.floor((hoje.getTime() - new Date(hoje.getFullYear(), 0, 0).getTime()) / 86400000);
  return ms[diaAno % ms.length];
};
