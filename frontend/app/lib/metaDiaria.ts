// Meta diária de estudo — fonte única para todas as telas.
//
// Regra (v17.15i): visitante que deixou as horas em branco NÃO tem
// meta inventada (0 = "sem meta definida"); visitante que informou
// horas usa as próprias; conta logada mantém a meta da conta
// (backend) ou, sem ela, as 3h do cronograma do John.
// O simulado de 60 questões/3h é formato da prova da DPE-PB e não
// passa por aqui.

export const CHAVE_HORAS_VISITANTE = "bancoiq_horas_dia_visitante";

/** "2", "2,5", " 1.5 " -> minutos; branco/inválido/<=0 -> 0 (sem meta). */
export function parseHorasDiaMinutos(valor: unknown): number {
  if (valor === null || valor === undefined) return 0;
  const texto = String(valor).trim().replace(",", ".");
  if (!texto) return 0;
  const horas = Number(texto);
  if (!Number.isFinite(horas) || horas <= 0) return 0;
  return Math.min(24 * 60, Math.round(horas * 60));
}

export function metaDiariaMinutos(opcoes: {
  logado: boolean;
  horasVisitante?: unknown;
  metaContaMinutos?: number | null;
}): number {
  if (opcoes.logado) {
    const daConta = Number(opcoes.metaContaMinutos) || 0;
    return daConta > 0 ? daConta : 180; // conta do John: 3h preservadas
  }
  return parseHorasDiaMinutos(opcoes.horasVisitante);
}

/** Lê a meta do aparelho (visitante) sem quebrar fora do navegador. */
export function lerMetaDiariaMinutos(logado: boolean, metaContaMinutos?: number | null): number {
  let horas: string | null = null;
  try { horas = localStorage.getItem(CHAVE_HORAS_VISITANTE); } catch {}
  return metaDiariaMinutos({ logado, horasVisitante: horas, metaContaMinutos });
}

/** 180 -> "3h"; 150 -> "2h30"; 45 -> "45 min"; 0 -> "sem meta definida". */
export function fmtMetaDiaria(minutos: number): string {
  const m = Math.round(Number(minutos) || 0);
  if (m <= 0) return "sem meta definida";
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60), resto = m % 60;
  return resto ? `${h}h${String(resto).padStart(2, "0")}` : `${h}h`;
}

/** Meta semanal só existe com meta diária E dias escolhidos. */
export function metaSemanalHoras(metaDiaMinutos: number, diasEstudo: number): number {
  const dias = Math.min(7, Math.max(0, Math.round(Number(diasEstudo) || 0)));
  if (!(metaDiaMinutos > 0) || dias <= 0) return 0;
  return (metaDiaMinutos / 60) * dias;
}
