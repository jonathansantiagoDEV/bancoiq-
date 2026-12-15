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

export function estadoValido(x: any): x is EstadoCronometro {
  return !!x && x.v === 1 && Number.isInteger(x.faseIdx) && x.faseIdx >= 0 &&
    typeof x.rodando === "boolean" && typeof x.estudadoBaseMs === "number";
}
