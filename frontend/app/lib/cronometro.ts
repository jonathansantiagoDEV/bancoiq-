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

/** Atravessa fases vencidas. Retorna o estado novo e as fases em que entrou
 *  (para o aviso sonoro/visual). Encadeia pelo deadline anterior, então o
 *  tempo com a aba fechada conta de verdade. */
export function avancar(e: EstadoCronometro, agora: number):
  { estado: EstadoCronometro; entrouEm: FaseTipo[] } {
  if (!e.rodando || e.terminaEm == null || concluido(e) || agora < e.terminaEm) {
    return { estado: e, entrouEm: [] };
  }
  let { faseIdx, estudadoBaseMs } = e;
  let terminaEm: number | null = e.terminaEm;
  const entrouEm: FaseTipo[] = [];
  while (faseIdx < FASES.length && terminaEm != null && agora >= terminaEm) {
    if (ehEstudo(faseIdx)) estudadoBaseMs += duracaoFase(faseIdx);
    faseIdx += 1;
    if (faseIdx >= FASES.length) { terminaEm = null; break; }
    entrouEm.push(FASES[faseIdx].tipo);
    terminaEm = terminaEm + duracaoFase(faseIdx);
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

export function estadoValido(x: any): x is EstadoCronometro {
  return !!x && x.v === 1 && Number.isInteger(x.faseIdx) && x.faseIdx >= 0 &&
    typeof x.rodando === "boolean" && typeof x.estudadoBaseMs === "number";
}
