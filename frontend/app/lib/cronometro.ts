// Cronômetro de estudos: meta de 3h de estudo LÍQUIDO.
// Conta: 50 estudo + 10 pausa + 50 estudo + 10 pausa + 50 estudo
//        + 30 reta final (fecha as 3h líquidas; 2 pausas; 3h20 de relógio).
// O estado guarda timestamps (terminaEm), então recarregar a página ou
// fechar a aba não perde nem ganha tempo: ao voltar, `avancar` atravessa
// as fases que venceram enquanto estava fora.

export type FaseTipo = "estudo" | "pausa" | "reta-final";

export interface Fase { tipo: FaseTipo; minutos: number; rotulo: string }

export const FASES: Fase[] = [
  { tipo: "estudo", minutos: 50, rotulo: "Bloco 1 de estudo" },
  { tipo: "pausa", minutos: 10, rotulo: "Pausa" },
  { tipo: "estudo", minutos: 50, rotulo: "Bloco 2 de estudo" },
  { tipo: "pausa", minutos: 10, rotulo: "Pausa" },
  { tipo: "estudo", minutos: 50, rotulo: "Bloco 3 de estudo" },
  { tipo: "reta-final", minutos: 30, rotulo: "Reta final" },
];

export const META_MS = 180 * 60 * 1000; // 3h líquidas

export interface EstadoCronometro {
  v: 1;
  faseIdx: number;              // >= FASES.length = sessão concluída
  rodando: boolean;
  terminaEm: number | null;     // epoch ms em que a fase atual acaba (rodando)
  restanteMs: number;           // restante da fase quando pausado
  estudadoBaseMs: number;       // estudo líquido das fases já concluídas
  pos: { x: number; y: number } | null; // posição do flutuante (px)
  iniciadoEm: number;
  avisos?: string[];            // avisos antecipados já disparados (chaves)
}

export const duracaoFase = (idx: number) => (FASES[idx]?.minutos ?? 0) * 60 * 1000;
export const ehEstudo = (idx: number) => FASES[idx] && FASES[idx].tipo !== "pausa";
export const concluido = (e: EstadoCronometro) => e.faseIdx >= FASES.length;

export function novoCronometro(agora: number, pos: EstadoCronometro["pos"] = null): EstadoCronometro {
  return { v: 1, faseIdx: 0, rodando: true, terminaEm: agora + duracaoFase(0),
           restanteMs: duracaoFase(0), estudadoBaseMs: 0, pos, iniciadoEm: agora };
}

export function restanteMs(e: EstadoCronometro, agora: number): number {
  if (concluido(e)) return 0;
  if (e.rodando && e.terminaEm != null) return Math.max(0, e.terminaEm - agora);
  return Math.max(0, e.restanteMs);
}

export function estudadoMs(e: EstadoCronometro, agora: number): number {
  let total = e.estudadoBaseMs;
  if (!concluido(e) && ehEstudo(e.faseIdx)) {
    total += Math.max(0, duracaoFase(e.faseIdx) - restanteMs(e, agora));
  }
  return Math.min(META_MS, total);
}

export const faltandoMs = (e: EstadoCronometro, agora: number) =>
  Math.max(0, META_MS - estudadoMs(e, agora));

// Explosão ao zerar o bloco: ~3s de sequência (clarão, bola de fogo,
// fumaça) e SÓ DEPOIS a próxima fase (descanso) começa a contar — o
// deadline da fase seguinte ganha esses 3s, sem roubar descanso.
export const EXPLOSAO_MS = 3000;

/** Atravessa fases vencidas. Retorna o estado novo e as fases em que entrou
 *  (para o aviso sonoro/visual). Encadeia pelo deadline anterior, então o
 *  tempo com a aba fechada conta de verdade. `atrasoPrimeiraTransicaoMs`
 *  (explosão ao vivo) empurra o deadline da fase seguinte, para a pausa
 *  só começar a contar depois da explosão. */
export function avancar(e: EstadoCronometro, agora: number,
  atrasoPrimeiraTransicaoMs = 0):
  { estado: EstadoCronometro; entrouEm: FaseTipo[] } {
  if (!e.rodando || e.terminaEm == null || concluido(e) || agora < e.terminaEm) {
    return { estado: e, entrouEm: [] };
  }
  let { faseIdx, estudadoBaseMs } = e;
  let terminaEm: number | null = e.terminaEm;
  const entrouEm: FaseTipo[] = [];
  let primeira = true;
  while (faseIdx < FASES.length && terminaEm != null && agora >= terminaEm) {
    if (ehEstudo(faseIdx)) estudadoBaseMs += duracaoFase(faseIdx);
    faseIdx += 1;
    if (faseIdx >= FASES.length) { terminaEm = null; break; }
    entrouEm.push(FASES[faseIdx].tipo);
    terminaEm = terminaEm + (primeira ? atrasoPrimeiraTransicaoMs : 0)
      + duracaoFase(faseIdx);
    primeira = false;
  }
  const fim = faseIdx >= FASES.length;
  return {
    estado: { ...e, faseIdx, estudadoBaseMs: Math.min(META_MS, estudadoBaseMs),
              rodando: !fim, terminaEm,
              restanteMs: fim ? 0 : Math.max(0, (terminaEm ?? agora) - agora) },
    entrouEm,
  };
}

export function pausar(e: EstadoCronometro, agora: number): EstadoCronometro {
  if (!e.rodando || concluido(e)) return e;
  return { ...e, rodando: false, terminaEm: null, restanteMs: restanteMs(e, agora) };
}

export function retomar(e: EstadoCronometro, agora: number): EstadoCronometro {
  if (e.rodando || concluido(e)) return e;
  return { ...e, rodando: true, terminaEm: agora + Math.max(0, e.restanteMs) };
}

/** Pula a pausa atual e entra direto no próximo bloco de estudo. */
export function pularPausa(e: EstadoCronometro, agora: number): EstadoCronometro {
  if (concluido(e) || FASES[e.faseIdx].tipo !== "pausa") return e;
  const idx = e.faseIdx + 1;
  if (idx >= FASES.length) return { ...e, faseIdx: idx, rodando: false, terminaEm: null, restanteMs: 0 };
  return { ...e, faseIdx: idx, rodando: true,
           terminaEm: agora + duracaoFase(idx), restanteMs: duracaoFase(idx) };
}

/** Edição manual do tempo (só quando o John quer, ex. adiantar para
 *  testar o alerta): define quanto falta NESTE bloco e o cronômetro
 *  continua contando a partir daí. Limpa os avisos já disparados para
 *  o aviso antecipado poder tocar de novo no novo tempo. */
export function editarRestanteBloco(e: EstadoCronometro, agora: number, novoRestanteMs: number): EstadoCronometro {
  if (concluido(e)) return e;
  const restante = Math.min(duracaoFase(e.faseIdx), Math.max(0, Math.round(novoRestanteMs)));
  return { ...e, restanteMs: restante, avisos: [],
           terminaEm: e.rodando ? agora + restante : null };
}

/** Edição manual do total já estudado (líquido): reposiciona a sessão
 *  na fase coerente com esse total e continua contando dali. Pausas
 *  anteriores ao ponto editado são consideradas já feitas. */
export function editarEstudado(e: EstadoCronometro, agora: number, novoEstudadoMs: number): EstadoCronometro {
  const alvo = Math.min(META_MS, Math.max(0, Math.round(novoEstudadoMs)));
  if (alvo >= META_MS) {
    return { ...e, faseIdx: FASES.length, rodando: false, terminaEm: null,
             restanteMs: 0, estudadoBaseMs: META_MS, avisos: [] };
  }
  // segmentos de estudo: [faseIdx, base líquida antes dela]
  const segmentos: Array<[number, number]> = [[0, 0], [2, 50], [4, 100], [5, 150]];
  for (const [idx, baseMin] of segmentos) {
    const base = baseMin * 60 * 1000;
    if (alvo < base + duracaoFase(idx)) {
      const restante = base + duracaoFase(idx) - alvo;
      const rodando = e.rodando || concluido(e);
      return { ...e, faseIdx: idx, rodando, estudadoBaseMs: base,
               restanteMs: restante, avisos: [],
               terminaEm: rodando ? agora + restante : null };
    }
  }
  return e; // inalcançável: alvo < META sempre cai num segmento
}

/** Aceita "mm:ss", "h:mm:ss" ou minutos puros ("5", "1.5"). null se inválido. */
export function parseTempo(texto: string): number | null {
  const t = texto.trim().replace(",", ".");
  if (!t) return null;
  if (/^\d+(\.\d+)?$/.test(t)) return Math.round(parseFloat(t) * 60 * 1000);
  const partes = t.split(":");
  if (partes.length < 2 || partes.length > 3 || partes.some(p => !/^\d+$/.test(p))) return null;
  const nums = partes.map(Number);
  if (nums.slice(1).some(n => n >= 60)) return null;
  const seg = nums.length === 3 ? nums[0] * 3600 + nums[1] * 60 + nums[2]
                                : nums[0] * 60 + nums[1];
  return seg * 1000;
}

// Frases faladas pela voz do servidor (Comandante) nos alertas.
export const fraseAvisoAntecipado = (min: number) =>
  min === 1 ? "Atenção, soldado! Falta um minuto para o fim do bloco de estudo."
            : `Atenção, soldado! Faltam ${min} minutos para o fim do bloco de estudo.`;
export const FRASES_TRANSICAO: Record<FaseTipo | "fim", string> = {
  pausa: "Tempo de estudo encerrado, soldado. Hora da pausa de dez minutos. Levanta, bebe água e sai da tela.",
  estudo: "Pausa encerrada, soldado. De volta aos estudos!",
  "reta-final": "Reta final, soldado! Faltam trinta minutos para fechar as três horas de estudo.",
  fim: "Meta de três horas de estudo concluída. Missão cumprida, soldado!",
};

export function fmtRelogio(ms: number): string {
  const s = Math.ceil(Math.max(0, ms) / 1000);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), seg = s % 60;
  const mm = h > 0 ? String(m).padStart(2, "0") : String(m);
  return h > 0 ? `${h}:${mm}:${String(seg).padStart(2, "0")}`
               : `${mm}:${String(seg).padStart(2, "0")}`;
}

export function fmtHoras(ms: number): string {
  const min = Math.round(Math.max(0, ms) / 60000);
  const h = Math.floor(min / 60), m = min % 60;
  if (h === 0) return `${m}min`;
  return m === 0 ? `${h}h` : `${h}h${String(m).padStart(2, "0")}`;
}

// Alerta visual dos últimos 10 minutos do bloco de estudo/reta final:
// a bolinha esquenta de âmbar (10min) para laranja (5min) e vermelho
// (último minuto), pulsando cada vez mais rápido. Pausa nunca esquenta.
export const ALERTA_10MIN_MS = 10 * 60 * 1000;
export function emAlerta10Min(tipo: FaseTipo | null, rodando: boolean, restante: number): boolean {
  return !!tipo && tipo !== "pausa" && rodando && restante > 0 && restante <= ALERTA_10MIN_MS;
}
/** Cor do alerta interpolada: 10min âmbar → 5min laranja → 0 vermelho. */
export function corAlerta10Min(restante: number): string {
  const t = Math.min(1, Math.max(0, 1 - restante / ALERTA_10MIN_MS)); // 0..1
  const paradas: Array<[number, [number, number, number]]> = [
    [0, [245, 158, 11]],   // âmbar
    [0.5, [249, 115, 22]], // laranja
    [1, [239, 68, 68]],    // vermelho
  ];
  for (let i = 1; i < paradas.length; i++) {
    if (t <= paradas[i][0]) {
      const [t0, c0] = paradas[i - 1], [t1, c1] = paradas[i];
      const f = (t - t0) / (t1 - t0);
      const rgb = c0.map((v, j) => Math.round(v + (c1[j] - v) * f));
      return `rgb(${rgb[0]},${rgb[1]},${rgb[2]})`;
    }
  }
  return "rgb(239,68,68)";
}
/** Duração do pulso: 2s faltando 10min, 0,5s no último minuto. */
export function pulsoAlertaSeg(restante: number): number {
  const t = Math.min(1, Math.max(0, 1 - restante / ALERTA_10MIN_MS));
  return 2 - 1.5 * t;
}

// ---- Esfera esquentando: o CORPO da bolinha muda de cor de forma
// contínua ao longo de TODO o bloco de estudo (não só anel/texto nos
// últimos 10min — era por isso que o John não via mudança: a esfera
// continuava branca). Azul no início → roxo → magenta → laranja →
// âmbar → vermelho → bola de fogo (núcleo amarelo-branco) no fim.
// Vale rodando ou pausado (editar para faltar 0:10 já mostra fogo) e
// na reta final. Na pausa a esfera esfria para verde-azulado calmo.
export interface CalorEsfera {
  nivel: number;      // 0 frio .. 1 bola de fogo
  fundo: string;      // gradiente radial 3D do corpo da esfera
  fundoBola: string;  // gradiente da bola gigante (mais escuro, legível)
  anel: string;
  brilho: string;     // box-shadow externo (glow)
  chamas: boolean;    // halo de chamas tremulando (minutos finais)
  textoClaro: boolean;
}

type RGB = [number, number, number];
const misturar = (a: RGB, b: RGB, f: number): RGB =>
  a.map((v, j) => Math.round(v + (b[j] - v) * f)) as RGB;
const css = (c: RGB, alfa = 1) =>
  alfa >= 1 ? `rgb(${c[0]},${c[1]},${c[2]})` : `rgba(${c[0]},${c[1]},${c[2]},${alfa})`;

// Paradas por fração do bloco já decorrida: [fração, luz, meio, sombra]
const PARADAS_CALOR: Array<[number, RGB, RGB, RGB]> = [
  [0,    [147, 197, 253], [37, 99, 235],   [23, 37, 84]],    // azul
  [0.25, [196, 181, 253], [124, 58, 237],  [46, 16, 101]],   // roxo
  [0.45, [249, 168, 212], [219, 39, 119],  [80, 7, 36]],     // magenta
  [0.65, [253, 186, 116], [234, 88, 12],   [67, 20, 7]],     // laranja escuro
  [0.8,  [252, 211, 77],  [245, 158, 11],  [69, 26, 3]],     // âmbar (10min de 50)
  [0.9,  [254, 215, 170], [249, 115, 22],  [124, 45, 18]],   // laranja vivo (5min)
  [0.97, [254, 202, 202], [239, 68, 68],   [127, 29, 29]],   // vermelho (1,5min)
  [1,    [255, 251, 235], [251, 146, 60],  [153, 27, 27]],   // bola de fogo
];

export function calorEsfera(
  tipo: FaseTipo | null, restante: number, duracao: number,
): CalorEsfera {
  if (tipo === "pausa") {
    // Esfria na pausa: verde-azulado calmo, sem chamas.
    const luz: RGB = [167, 243, 208], meio: RGB = [16, 185, 129], sombra: RGB = [6, 60, 46];
    return {
      nivel: 0, chamas: false, textoClaro: true, anel: css(meio),
      fundo: `radial-gradient(circle at 32% 28%, ${css(luz)} 0%, ${css(meio)} 48%, ${css(sombra)} 100%)`,
      fundoBola: `radial-gradient(circle at 50% 38%, ${css(misturar(meio, [0, 0, 0], 0.25))} 0%, ${css(sombra)} 78%)`,
      brilho: `0 10px 30px rgba(15,23,42,0.35), 0 0 18px ${css(meio, 0.45)}`,
    };
  }
  if (!tipo || duracao <= 0) {
    // Sem sessão: esfera azul neutra (ainda não começou a esquentar).
    const [luz, meio, sombra] = [PARADAS_CALOR[0][1], PARADAS_CALOR[0][2], PARADAS_CALOR[0][3]];
    return {
      nivel: 0, chamas: false, textoClaro: true, anel: css(meio),
      fundo: `radial-gradient(circle at 32% 28%, ${css(luz)} 0%, ${css(meio)} 48%, ${css(sombra)} 100%)`,
      fundoBola: "",
      brilho: "0 10px 30px rgba(15,23,42,0.35)",
    };
  }
  // Antes do último minuto: esquenta leve ao longo do bloco (até
  // ~55% do calor). O show é nos últimos 60s: a esfera muda de cor
  // em degraus a cada 5s (12 degraus), gradiente até cor de explosão
  // / bola de fogo, e no zero explode (componente dispara).
  const fracao = Math.min(1, Math.max(0, 1 - restante / duracao));
  let nivel: number;
  if (restante > 60 * 1000) {
    nivel = 0.55 * Math.pow(fracao, 0.9);
  } else {
    const decorridoUltimoMin = 60 - Math.max(0, restante) / 1000; // 0..60s
    const degrau = Math.min(12, Math.floor(decorridoUltimoMin / 5)); // 0..12
    nivel = 0.55 + 0.45 * (degrau / 12);
  }
  let i = 1;
  while (i < PARADAS_CALOR.length - 1 && nivel > PARADAS_CALOR[i][0]) i++;
  const [t0, luz0, meio0, sombra0] = PARADAS_CALOR[i - 1];
  const [t1, luz1, meio1, sombra1] = PARADAS_CALOR[i];
  const f = t1 > t0 ? Math.min(1, Math.max(0, (nivel - t0) / (t1 - t0))) : 0;
  const luz = misturar(luz0, luz1, f);
  const meio = misturar(meio0, meio1, f);
  const sombra = misturar(sombra0, sombra1, f);
  const glow = Math.round(6 + nivel * 30);
  return {
    nivel,
    chamas: restante <= 60 * 1000,
    textoClaro: true,
    anel: css(meio),
    fundo: `radial-gradient(circle at 32% 28%, ${css(luz)} 0%, ${css(meio)} 48%, ${css(sombra)} 100%)`,
    // Bola gigante: mesmo calor, tons aprofundados para o conteúdo
    // branco continuar legível dentro dela.
    fundoBola: `radial-gradient(circle at 50% 36%, ${css(misturar(meio, [0, 0, 0], 0.18))} 0%, ${css(misturar(sombra, [0, 0, 0], 0.25))} 80%)`,
    brilho: `0 10px 30px rgba(15,23,42,0.35), 0 0 ${glow}px ${css(meio, 0.35 + nivel * 0.5)}`,
  };
}

export function estadoValido(x: any): x is EstadoCronometro {
  return !!x && x.v === 1 && Number.isInteger(x.faseIdx) && x.faseIdx >= 0 &&
    typeof x.rodando === "boolean" && typeof x.estudadoBaseMs === "number";
}
