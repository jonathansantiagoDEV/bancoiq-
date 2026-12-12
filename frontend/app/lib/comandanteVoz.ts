// Seleção da voz do Modo Comandante.
//
// O problema: pegar "a primeira voz pt" do navegador entregava a voz
// feminina padrão de muitos aparelhos (Maria/Francisca no Windows,
// Luciana no iPhone...) — o John testou e saiu feminina e feia para um
// comandante gritando. Aqui a escolha é por pontuação: pt-BR primeiro,
// vozes masculinas conhecidas no topo, femininas conhecidas por último.
// Se o aparelho só tiver voz feminina, o pitch cai bem mais para
// compensar e soar grave. Lógica pura, testável sem navegador.

export type VozInfo = {
  name: string;
  lang: string;
  voiceURI?: string;
  default?: boolean;
};

export type GeneroVoz = "masculina" | "feminina" | "desconhecida";

// Nomes masculinos comuns nas vozes pt dos navegadores/sistemas:
// Windows (Daniel), macOS/iOS (Felipe, Joaquim), Android/Google
// (Ricardo em alguns aparelhos), Edge/online (Antônio, Duarte...).
const MASCULINAS = [
  "daniel", "ricardo", "felipe", "antonio", "joaquim", "duarte",
  "fernando", "thiago", "bruno", "carlos", "paulo", "pedro",
  "rafael", "lucas", "gabriel", "marcos", "andre", "rodrigo", "diego",
  "male", "masculina", "homem",
];

// Nomes femininos comuns: Windows (Maria, Francisca), iOS (Luciana),
// Android (Camila/Vitória em alguns aparelhos), Edge (Thalita, Brenda...).
const FEMININAS = [
  "maria", "francisca", "luciana", "camila", "vitoria", "thalita",
  "brenda", "fernanda", "juliana", "mariana", "ana", "clara", "beatriz",
  "catarina", "ines", "joana", "leonor", "female", "feminina", "mulher",
];

function normalizar(s: string): string {
  return (s || "")
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "");
}

export function generoDaVoz(voz: VozInfo): GeneroVoz {
  const nome = normalizar(voz.name);
  // Palavra inteira para "ana" não casar dentro de outro nome.
  const tem = (lista: string[]) =>
    lista.some((n) => new RegExp(`(^|[^a-z])${n}([^a-z]|$)`).test(nome));
  if (tem(MASCULINAS)) return "masculina";
  if (tem(FEMININAS)) return "feminina";
  return "desconhecida";
}

export function ehPortugues(voz: VozInfo): boolean {
  return normalizar(voz.lang).startsWith("pt");
}

export function pontuarVoz(voz: VozInfo): number {
  const lang = normalizar(voz.lang);
  let pontos = 0;
  if (lang.startsWith("pt-br")) pontos += 100;
  else if (lang.startsWith("pt")) pontos += 60;
  else pontos -= 1000; // fora do português: só em último caso

  const genero = generoDaVoz(voz);
  if (genero === "masculina") pontos += 80;
  else if (genero === "feminina") pontos -= 80;

  const nome = normalizar(voz.name);
  // Daniel (Windows) é a masculina pt-BR mais comum e clara: topo.
  if (nome.includes("daniel")) pontos += 20;
  // Vozes "Google português do Brasil"/online costumam ser mais naturais
  // que as locais antigas, mas sem nome de gênero não dá para saber se
  // são masculinas — bônus pequeno, nunca passa uma masculina conhecida.
  if (nome.includes("google")) pontos += 10;
  if (nome.includes("natural") || nome.includes("online")) pontos += 5;
  if (voz.default) pontos += 1;
  return pontos;
}

/** Vozes em português ordenadas da melhor para a pior para o comandante. */
export function vozesPortuguesOrdenadas<T extends VozInfo>(vozes: T[]): T[] {
  return vozes
    .filter(ehPortugues)
    .slice()
    .sort((a, b) => pontuarVoz(b) - pontuarVoz(a));
}

/**
 * Escolhe a voz: a preferida do John (voiceURI salvo) se ainda existir
 * no aparelho; senão a melhor pt pela pontuação; sem nenhuma pt,
 * devolve null e quem fala usa a padrão do navegador com pitch grave.
 */
export function escolherVoz<T extends VozInfo>(
  vozes: T[],
  preferidaURI?: string | null,
): T | null {
  if (preferidaURI) {
    const preferida = vozes.find((v) => v.voiceURI === preferidaURI);
    if (preferida) return preferida;
  }
  const pt = vozesPortuguesOrdenadas(vozes);
  return pt[0] ?? null;
}

/**
 * Pitch/rate de comandante. Reação (elogio/esculacho) é enérgica;
 * leitura da questão é mais calma para entender o enunciado.
 * Voz feminina (única opção do aparelho) recebe pitch bem mais baixo
 * para soar grave; desconhecida fica no meio do caminho.
 */
export function parametrosVoz(
  genero: GeneroVoz,
  energetico: boolean,
): { pitch: number; rate: number } {
  if (energetico) {
    return {
      pitch: genero === "masculina" ? 0.7 : genero === "feminina" ? 0.5 : 0.6,
      rate: 1.1,
    };
  }
  // Leitura da questão no estilo Comandante Zero: muito grave, firme,
  // ritmo de comando (sem virar narrador neutro), mas inteligível.
  return {
    pitch: genero === "masculina" ? 0.6 : genero === "feminina" ? 0.45 : 0.55,
    rate: 1.02,
  };
}
