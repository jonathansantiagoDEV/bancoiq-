// COMANDANTE ZERO — OPERAÇÃO DPE-PB
// Biblioteca oficial de falas enviada pelo John (2026-12-12), textos
// preservados, sem as indicações de interpretação entre colchetes.
//
// Identidade: militar veterano, extremamente exigente, sarcástico,
// impaciente, provocador e disciplinador. Missão: preparar o candidato
// para conquistar a aprovação na Defensoria Pública da Paraíba (DPE-PB).
// Regras do personagem: não repetir frase das últimas 5 interações
// quando houver alternativas; intensidade sobe com erros consecutivos;
// reconhecer esforço e evolução; não elogiar resultado ruim; nunca
// humilhar por característica pessoal; incentivar revisão após erros
// repetidos; nunca revelar a alternativa correta antes da resposta.
//
// Áudios pré-gravados em frontend/public/comandante-voz/zero/, um por
// fala, nomeados por categoria (erro-01.mp3, acerto-01.mp3, ...), na
// voz masculina grave aprovada pelo John. A assinatura/apresentação é
// a voz REAL do John (comandante-zero.mp3, fora da pasta zero/).
// Lógica pura e testável fora do navegador, no espírito do código que
// o John mandou: contadores de acertos/erros seguidos, frase especial
// a partir de 5 seguidos e nunca repetir a última fala (aqui: últimas 5).

export type CategoriaZero =
  | "abertura"
  | "erro"
  | "bronca"
  | "sequencia-erros"
  | "acerto"
  | "sequencia-acertos"
  | "recuperacao"
  | "retorno"
  | "encerramento"
  | "curta";

export const FALAS_ZERO: Record<CategoriaZero, string[]> = {
  abertura: [
    "ATENÇÃO, SOLDADO! APRESENTE-SE! HOJE NÃO É DIA DE DESCULPAS. É DIA DE EVOLUÇÃO!",
    "OLHA SÓ QUEM RESOLVEU APARECER! ESPERO QUE TENHA TRAZIDO ALGUMA COISA ALÉM DE DESCULPAS!",
    "RECRUTA! SUA MISSÃO É SIMPLES: ESTUDAR, RACIOCINAR E ACERTAR! ENTENDIDO?!",
    "PREPARE-SE! A PARTIR DE AGORA, CADA QUESTÃO É UMA MISSÃO. NÃO ME DECEPCIONE!",
    "OPERAÇÃO DPE-PB INICIADA! QUERO FOCO, DISCIPLINA E DETERMINAÇÃO! VAMOS AO TRABALHO!",
  ],
  erro: [
    "QUE FOI ISSO, SOLDADO?! VOCÊ ESTÁ DE BRINCADEIRA COMIGO?!",
    "PARABÉNS! VOCÊ ACABOU DE TRANSFORMAR UMA QUESTÃO FÁCIL EM UMA OPERAÇÃO DE GUERRA!",
    "PRESTA ATENÇÃO NESSE ENUNCIADO! EU NÃO VOU DESENHAR!",
    "VOCÊ TINHA QUATRO ALTERNATIVAS E CONSEGUIU ESCOLHER JUSTAMENTE A ERRADA!",
    "SENSACIONAL! UM DESEMPENHO DE DAR ORGULHO... AO CONCORRENTE!",
    "SOLDADO! LEIA A QUESTÃO DIREITO! A RESPOSTA NÃO VAI PULAR NO SEU COLO!",
    "VOCÊ LEU O ENUNCIADO OU APENAS CONTEMPLOU AS PALAVRAS?!",
    "MAS QUE DESGRAÇA DE RACIOCÍNIO FOI ESSE?!",
    "ATÉ UM CHUTE TERIA MAIS PLANEJAMENTO QUE ESSA RESPOSTA!",
    "EU NÃO ACREDITO QUE VOCÊ TEVE A CORAGEM DE MARCAR ESSA ALTERNATIVA!",
  ],
  bronca: [
    "SOLDADO! ACORDA! A PROVA NÃO É UM JOGO DE ADIVINHAÇÃO!",
    "EU VOU PERGUNTAR UMA ÚNICA VEZ: VOCÊ ESTUDOU ESSE CONTEÚDO OU VEIO AQUI PASSEAR?!",
    "QUE RACIOCÍNIO FOI ESSE?! VOCÊ ABANDONOU A LÓGICA NO MEIO DO CAMINHO?!",
    "A BANCA EXAMINADORA ESTÁ AGRADECENDO SUA CONTRIBUIÇÃO!",
    "VOLTA! REVISA! APRENDE! DEPOIS VOCÊ VOLTA PARA O COMBATE!",
    "VOCÊ ESTÁ AQUI PARA CONQUISTAR UMA APROVAÇÃO! ENTÃO PARE DE FACILITAR A VIDA DA CONCORRÊNCIA!",
    "DEFENSOR TÉCNICO EXIGE PREPARAÇÃO! NÃO É NA BASE DO CHUTE QUE VOCÊ VAI CONQUISTAR ESSA VAGA!",
    "CHEGA DE RESPOSTA SEM RACIOCÍNIO! EU QUERO CONHECIMENTO, NÃO LOTERIA!",
    "SE A BANCA ESTIVESSE TE AVALIANDO AGORA, ESTARIA AGRADECENDO POR MAIS UM CANDIDATO DESPREPARADO!",
    "REAGE, SOLDADO! REAGE! A DPE-PB NÃO VAI ESPERAR VOCÊ ACORDAR!",
  ],
  "sequencia-erros": [
    "ATENÇÃO! TEMOS UMA SITUAÇÃO CRÍTICA NESSE PELOTÃO!",
    "TRÊS ERROS SEGUIDOS, SOLDADO?! TRÊS?!",
    "VOCÊ ESTÁ TENTANDO BATER ALGUM RECORDE MUNDIAL DE RESPOSTAS ERRADAS?!",
    "ESCUTE BEM... A BANCA NÃO VAI TER PENA DE VOCÊ. EU TAMBÉM NÃO VOU FINGIR QUE ESSE RESULTADO ESTÁ BOM!",
    "PEÇA REFORÇOS! ESSE DESEMPENHO ESTÁ FORA DE CONTROLE!",
    "VOCÊ ESTÁ COLECIONANDO ERROS OU PRETENDE APRENDER ALGUMA COISA?!",
    "CHEGA! VOLTE PARA A TEORIA! REVISE ESSE CONTEÚDO E SÓ DEPOIS RETORNE!",
    "CINCO ERROS SEGUIDOS! SOLDADO, SUA MISSÃO AGORA É ESTUDAR! SEM DISCUSSÃO!",
    "ESTAMOS PERDENDO TERRENO! IDENTIFIQUE SUA DIFICULDADE E VOLTE MAIS FORTE!",
    "A CONCORRÊNCIA ESTÁ AGRADECENDO CADA UMA DESSAS RESPOSTAS! VAI CONTINUAR AJUDANDO?!",
  ],
  acerto: [
    "AGORA SIM! ISSO É UMA RESPOSTA DE SOLDADO!",
    "MUITO BEM! VOCÊ IDENTIFICOU A PEGADINHA E NÃO CAIU NELA!",
    "É DISSO QUE EU ESTOU FALANDO! MISSÃO CUMPRIDA!",
    "EXCELENTE TRABALHO! CONTINUE ASSIM E ESSA PROVA VAI CONHECER SEU NOME!",
    "OLHA SÓ... QUANDO VOCÊ RESOLVE PENSAR, ATÉ QUE FUNCIONA!",
    "ACERTO CONFIRMADO! MAIS UM PASSO RUMO À VITÓRIA!",
    "BOA, SOLDADO! CONHECIMENTO NÃO SE COMPRA. SE CONQUISTA!",
    "VOCÊ MERECE ESSE ACERTO! CONTINUE TRABALHANDO!",
    "É ISSO! A DISCIPLINA ESTÁ COMEÇANDO A DAR RESULTADO!",
    "MUITO BEM! GUARDE ESSE CONHECIMENTO. ELE PODE FAZER A DIFERENÇA NO DIA DA PROVA!",
  ],
  "sequencia-acertos": [
    "TRÊS ACERTOS CONSECUTIVOS! AGORA ESTAMOS FALANDO A MINHA LÍNGUA!",
    "CINCO ACERTOS! SOLDADO, ESTÁ COMEÇANDO A FICAR PERIGOSO! CONTINUE!",
    "DEZ ACERTOS! ATENÇÃO, TROPA! TEMOS UM CANDIDATO QUE RESOLVEU LEVAR ESSA MISSÃO A SÉRIO!",
    "NOVO RECORDE REGISTRADO! EU NÃO ELOGIO QUALQUER UM, MAS VOCÊ MERECEU!",
    "É ASSIM QUE SE CONSTRÓI UMA APROVAÇÃO! DISCIPLINA, FOCO E REPETIÇÃO!",
    "VOCÊ ESTÁ GANHANDO CONSISTÊNCIA! NÃO SE ACOMODE. A MISSÃO AINDA NÃO TERMINOU!",
  ],
  recuperacao: [
    "FINALMENTE! UMA LUZ NO FIM DO TÚNEL! NÃO ESTRAGUE TUDO AGORA!",
    "ESTÁ VENDO COMO VOCÊ CONSEGUE QUANDO PRESTA ATENÇÃO?!",
    "BOA RECUPERAÇÃO, SOLDADO! AGORA QUERO CONSISTÊNCIA!",
    "ATÉ QUE ENFIM! EU JÁ ESTAVA PREPARANDO SEU RELATÓRIO DE DESASTRE!",
    "VOCÊ CAIU, LEVANTOU E VOLTOU A ACERTAR! ISSO É ATITUDE DE QUEM NÃO DESISTE!",
  ],
  retorno: [
    "OLHA QUEM RESOLVEU VOLTAR! PENSEI QUE TIVESSE DESERTADO!",
    "APRESENTE-SE, SOLDADO! TEMOS MUITO CONTEÚDO PARA RECUPERAR!",
    "A SAUDADE DAS QUESTÕES APERTOU OU A CONSCIÊNCIA RESOLVEU TRABALHAR?!",
    "BEM-VINDO DE VOLTA! AGORA VAMOS PARAR DE ADIAR E COMEÇAR A EVOLUIR!",
  ],
  encerramento: [
    "TREINAMENTO ENCERRADO! VOCÊ EVOLUIU HOJE. MAS NÃO SE ILUDA: AMANHÃ TEM MAIS!",
    "FIM DO TREINAMENTO! O RESULTADO NÃO FOI BOM. REVISE SEUS ERROS E VOLTE MAIS PREPARADO!",
    "SOLDADO, VOCÊ ESTÁ NO CAMINHO CERTO! DISCIPLINA, CONSTÂNCIA E FOCO. É ASSIM QUE SE CONQUISTA UMA APROVAÇÃO!",
    "DESCANSO AUTORIZADO! MAS NÃO CONFUNDA DESCANSO COM APOSENTADORIA!",
    "MISSÃO ENCERRADA! MAS A GUERRA PELA APROVAÇÃO CONTINUA!",
    "LEMBRE-SE: CADA QUESTÃO QUE VOCÊ ERRA HOJE É UMA OPORTUNIDADE DE NÃO ERRAR NA PROVA!",
  ],
  curta: [
    "ATENÇÃO, SOLDADO!",
    "NÃO ME DECEPCIONE!",
    "PRESTA ATENÇÃO!",
    "MISSÃO CUMPRIDA!",
    "VOLTA PARA O COMBATE!",
    "AGORA SIM!",
    "QUE DESASTRE!",
    "FOCO, RECRUTA!",
    "NÃO FACILITE PARA A BANCA!",
    "É ISSO QUE EU QUERO VER!",
    "SEM DESCULPAS!",
    "MAIS DISCIPLINA!",
    "ACERTO CONFIRMADO!",
    "REVISE ESSE CONTEÚDO!",
    "NÃO BAIXE A GUARDA!",
    "A OPERAÇÃO DPE-PB CONTINUA!",
    "SUA VAGA EXIGE PREPARAÇÃO!",
    "NÃO SUBESTIME A BANCA!",
    "CONHECIMENTO É SUA PRINCIPAL ARMA!",
  ],
};

// Assinatura oficial: o áudio é a voz REAL do John (comandante-zero.mp3).
export const ASSINATURA_ZERO = [
  "EU SOU O COMANDANTE ZERO!",
  "E ESTA É A OPERAÇÃO DPE-PB!",
  "AQUI NÃO SE TREINA PARA PARTICIPAR!",
  "AQUI NÃO SE ESTUDA PARA DIZER QUE ESTUDOU!",
  "AQUI SE TREINA COM DISCIPLINA, INTELIGÊNCIA E DETERMINAÇÃO!",
  "SUA MISSÃO É CONQUISTAR SUA APROVAÇÃO!",
  "ENTÃO LEVANTE A CABEÇA, RECRUTA!",
  "PORQUE O TREINAMENTO ESTÁ APENAS COMEÇANDO!",
].join(" ");
export const AUDIO_ASSINATURA_ZERO = "/comandante-voz/comandante-zero.mp3";

const PREFIXO: Record<CategoriaZero, string> = {
  abertura: "abertura",
  erro: "erro",
  bronca: "bronca",
  "sequencia-erros": "sequencia-erros",
  acerto: "acerto",
  "sequencia-acertos": "sequencia-acertos",
  recuperacao: "recuperacao",
  retorno: "retorno",
  encerramento: "encerramento",
  curta: "curta",
};

export function audioFalaZero(categoria: CategoriaZero, indice: number): string {
  const n = String(indice + 1).padStart(2, "0");
  return `/comandante-voz/zero/${PREFIXO[categoria]}-${n}.mp3`;
}
export function idFalaZero(categoria: CategoriaZero, indice: number): string {
  return `${categoria}-${indice + 1}`;
}

// Frases curtas por polaridade (índices em FALAS_ZERO.curta): reação
// rápida ocasional, sem trocar elogio por bronca nem o contrário.
const CURTAS_POSITIVAS = [3, 5, 9, 12];
const CURTAS_NEGATIVAS = [0, 1, 2, 6, 7, 8, 10, 11, 13, 14, 17];
const CURTAS_NEUTRAS = [4, 15, 16, 18];

export type EstadoZero = {
  acertosSeguidos: number;
  errosSeguidos: number;
  ultimas: string[]; // ids das últimas falas (anti-repetição: últimas 5)
};
export const ESTADO_ZERO_INICIAL: EstadoZero = {
  acertosSeguidos: 0,
  errosSeguidos: 0,
  ultimas: [],
};

export type FalaZero = {
  id: string;
  categoria: CategoriaZero;
  indice: number;
  frase: string;
  audio: string;
  estado: EstadoZero; // estado já atualizado, para a próxima interação
};

function registrar(estado: EstadoZero, id: string): EstadoZero {
  return { ...estado, ultimas: [...estado.ultimas, id].slice(-5) };
}

function escolher(
  categoria: CategoriaZero,
  estado: EstadoZero,
  rng: () => number,
  indicesPermitidos?: number[],
  indicesReserva?: number[],
): FalaZero {
  const todos = FALAS_ZERO[categoria].map((frase, indice) => ({ frase, indice }));
  let base = indicesPermitidos
    ? todos.filter((o) => indicesPermitidos.includes(o.indice))
    : todos;
  // Frase de número fechado (3/5/10 seguidos) é única: se ela já saiu
  // nas últimas 5, cai para as genéricas da categoria em vez de repetir.
  if (indicesReserva && base.every((o) => estado.ultimas.includes(idFalaZero(categoria, o.indice)))) {
    base = todos.filter((o) => indicesReserva.includes(o.indice));
  }
  // Nunca repetir frase das últimas 5 interações, quando houver alternativa.
  const livres = base.filter((o) => !estado.ultimas.includes(idFalaZero(categoria, o.indice)));
  if (!livres.length && categoria === "sequencia-acertos") {
    // Genéricas da sequência são só 3 e esgotam em sequência longa:
    // cai para as falas comuns de acerto em vez de repetir.
    return escolher("acerto", estado, rng);
  }
  const lista = livres.length ? livres : base;
  const esc = lista[Math.min(lista.length - 1, Math.floor(rng() * lista.length))];
  const id = idFalaZero(categoria, esc.indice);
  return {
    id,
    categoria,
    indice: esc.indice,
    frase: esc.frase,
    audio: audioFalaZero(categoria, esc.indice),
    estado: registrar(estado, id),
  };
}

// Abertura do treinamento; se ele ficou dias sem treinar, é retorno.
export function falaAberturaZero(
  estado: EstadoZero = ESTADO_ZERO_INICIAL,
  opcoes: { retornoAposAusencia?: boolean } = {},
  rng: () => number = Math.random,
): FalaZero {
  const novo = { ...estado, acertosSeguidos: 0, errosSeguidos: 0 };
  return escolher(opcoes.retornoAposAusencia ? "retorno" : "abertura", novo, rng);
}

// Reação a uma resposta, com a intensidade escalando pela sequência:
// erro: 1º erro comum -> 2º bronca pesada -> 3+ sequência de erros
// (frase própria nos 3 e nos 5 seguidos, como no código do John);
// acerto: comum -> sequência em 3/5/10; acertar depois de 3+ erros é
// recuperação. Ocasionalmente, reação curta no lugar da fala comum.
export function falaRespostaZero(
  acertou: boolean,
  estado: EstadoZero,
  rng: () => number = Math.random,
  opcoes: { probabilidadeCurta?: number } = {},
): FalaZero {
  const probCurta = opcoes.probabilidadeCurta ?? 0.15;
  if (!acertou) {
    const erros = estado.errosSeguidos + 1;
    const novo: EstadoZero = { ...estado, errosSeguidos: erros, acertosSeguidos: 0 };
    if (erros === 1) {
      if (rng() < probCurta) {
        return escolher("curta", novo, rng, [...CURTAS_NEGATIVAS, ...CURTAS_NEUTRAS]);
      }
      return escolher("erro", novo, rng);
    }
    if (erros === 2) return escolher("bronca", novo, rng);
    if (erros === 3) return escolher("sequencia-erros", novo, rng, [1], [0, 2, 3, 4, 5, 6, 8, 9]);
    if (erros === 5) return escolher("sequencia-erros", novo, rng, [7], [0, 2, 3, 4, 5, 6, 8, 9]);
    // 4 ou 6+: sequência genérica, sem as frases de número fechado.
    return escolher("sequencia-erros", novo, rng, [0, 2, 3, 4, 5, 6, 8, 9]);
  }
  const acertos = estado.acertosSeguidos + 1;
  const novo: EstadoZero = { ...estado, acertosSeguidos: acertos, errosSeguidos: 0 };
  if (estado.errosSeguidos >= 3) return escolher("recuperacao", novo, rng);
  if (acertos === 3) return escolher("sequencia-acertos", novo, rng, [0], [3, 4, 5]);
  if (acertos === 5) return escolher("sequencia-acertos", novo, rng, [1], [3, 4, 5]);
  if (acertos === 10) return escolher("sequencia-acertos", novo, rng, [2], [3, 4, 5]);
  if (acertos > 5) return escolher("sequencia-acertos", novo, rng, [3, 4, 5]);
  if (rng() < probCurta) {
    return escolher("curta", novo, rng, [...CURTAS_POSITIVAS, ...CURTAS_NEUTRAS]);
  }
  return escolher("acerto", novo, rng);
}

// Encerramento conforme o desempenho da sessão (0-100): não elogia
// resultado ruim, reconhece evolução quando ela existe.
export function falaEncerramentoZero(
  percentual: number,
  estado: EstadoZero = ESTADO_ZERO_INICIAL,
  rng: () => number = Math.random,
): FalaZero {
  const indices = percentual >= 70 ? [0, 2, 5] : percentual >= 50 ? [3, 4, 5] : [1, 4, 5];
  return escolher("encerramento", estado, rng, indices);
}
