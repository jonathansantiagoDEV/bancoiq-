// Concurso configurável por conta: a plataforma serve qualquer edital.
// O preset DPE-PB é o padrão do produto: conta logada sem concurso
// salvo nasce nele; concurso próprio salvo no servidor continua mandando.
export type Concurso = {
  nome: string; cargo: string; banca: string; dataProva: string; // AAAA-MM-DD
  materias: string[]; preset?: string;
};

export const MATERIAS_DPE = [
  "Língua Portuguesa", "Legislação da Defensoria",
  "Conhecimentos Jurídicos e Institucionais",
  "Administração Pública Aplicada às Defensorias", "Direito do Consumidor",
  "Direito Constitucional", "Direito Administrativo", "Direitos Humanos",
  "Direito da Criança e do Adolescente", "Direito do Idoso",
  "Direito da Pessoa com Deficiência", "Direito da Mulher",
  "Direito da Pessoa em Situação de Rua",
];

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
  const alvo = new Date(`${c.dataProva}T08:00:00-03:00`).getTime();
  return Math.max(0, Math.ceil((alvo - Date.now()) / 86400000));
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
