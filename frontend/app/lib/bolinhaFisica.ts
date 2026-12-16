// Física da bolinha do cronômetro: arrasto imediato e, ao soltar com
// velocidade, inércia proporcional à força do arrasto, quicando nas
// bordas da tela até o atrito parar. Funções puras, testáveis.

export interface Ponto { x: number; y: number }
export interface Limites { minX: number; minY: number; maxX: number; maxY: number }

export const RESTITUICAO = 0.85;      // quanto da velocidade volta no quique
export const ATRITO = 1.4;            // decaimento exponencial por segundo
export const VELOCIDADE_MAX = 2800;   // px/s: arremesso forte, sem teleporte
export const VELOCIDADE_MIN_INERCIA = 90;  // abaixo disso, só pousa onde soltou
export const VELOCIDADE_PARADA = 28;       // abaixo disso, considera parada

// Área útil da bolinha: no desktop (lg, >=1024px) a sidebar esquerda
// ocupa 240px (w-60) e a barra inferior de sessão fica embaixo — a
// bolinha arrasta/quica só na área de conteúdo, nunca atrás do menu.
// No celular não há sidebar: limites são a tela menos o menu inferior.
export const LARGURA_SIDEBAR = 240;
export function limitesAreaUtil(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Limites {
  const desktop = vw >= 1024;
  // Reserva só o bastante para pousar logo acima da barra inferior
  // (sessão ~62px no desktop; menu ~62px + safe-area no celular).
  const reservaInferior = desktop ? 84 : 92;
  const minX = desktop ? larguraSidebar + 8 : 4;
  return {
    minX,
    minY: 4,
    maxX: Math.max(minX, vw - tam - 4),
    maxY: Math.max(4, vh - tam - reservaInferior),
  };
}

export function limitarPosicao(p: Ponto, l: Limites): Ponto {
  return {
    x: Math.min(Math.max(l.minX, p.x), Math.max(l.minX, l.maxX)),
    y: Math.min(Math.max(l.minY, p.y), Math.max(l.minY, l.maxY)),
  };
}

export function limitarVelocidade(v: Ponto): Ponto {
  const norma = Math.hypot(v.x, v.y);
  if (norma <= VELOCIDADE_MAX || norma === 0) return v;
  const f = VELOCIDADE_MAX / norma;
  return { x: v.x * f, y: v.y * f };
}

// Velocidade do arrasto a partir das amostras recentes do dedo/mouse
// (px/s). Janela curta: vale a força do movimento final, não o arrasto
// inteiro — é o "jogar" da bolinha.
export function velocidadeDoArrasto(
  amostras: { x: number; y: number; t: number }[],
  janelaMs = 120,
): Ponto {
  if (amostras.length < 2) return { x: 0, y: 0 };
  const ultima = amostras[amostras.length - 1];
  let primeira = amostras[0];
  for (const a of amostras) {
    if (ultima.t - a.t <= janelaMs) { primeira = a; break; }
    primeira = a;
  }
  const dt = (ultima.t - primeira.t) / 1000;
  if (dt <= 0.01) return { x: 0, y: 0 };
  return limitarVelocidade({
    x: (ultima.x - primeira.x) / dt,
    y: (ultima.y - primeira.y) / dt,
  });
}

// Um passo da inércia: move, quica nas bordas invertendo a velocidade
// com restituição e aplica atrito. Retorna posição, velocidade e se
// ainda está em movimento.
export function passoFisica(
  pos: Ponto, vel: Ponto, dtSeg: number, l: Limites,
): { pos: Ponto; vel: Ponto; movendo: boolean } {
  const dt = Math.min(Math.max(dtSeg, 0), 0.05);
  let { x, y } = pos;
  let { x: vx, y: vy } = vel;
  x += vx * dt;
  y += vy * dt;
  if (x < l.minX) { x = l.minX + (l.minX - x) * RESTITUICAO; vx = Math.abs(vx) * RESTITUICAO; }
  if (x > l.maxX) { x = l.maxX - (x - l.maxX) * RESTITUICAO; vx = -Math.abs(vx) * RESTITUICAO; }
  if (y < l.minY) { y = l.minY + (l.minY - y) * RESTITUICAO; vy = Math.abs(vy) * RESTITUICAO; }
  if (y > l.maxY) { y = l.maxY - (y - l.maxY) * RESTITUICAO; vy = -Math.abs(vy) * RESTITUICAO; }
  const p = limitarPosicao({ x, y }, l);
  const f = Math.exp(-ATRITO * dt);
  vx *= f; vy *= f;
  const movendo = Math.hypot(vx, vy) >= VELOCIDADE_PARADA;
  return { pos: p, vel: movendo ? { x: vx, y: vy } : { x: 0, y: 0 }, movendo };
}

// Dock padrão: canto inferior direito da área útil, logo acima da
// barra inferior (mobile) / barra de sessão (desktop) — nunca sobre
// o centro nem sobre o conteúdo focal da tela.
export function posicaoDock(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  return { x: Math.max(l.minX, l.maxX - 12), y: Math.max(l.minY, l.maxY - 4) };
}

// Resgate de posição salva: fora da área útil (atrás da sidebar,
// abaixo da barra inferior, fora da tela) ou pousada na zona central
// (legado de versões antigas, tampando o texto) volta para o dock.
// Posição salva nas bordas — escolha do usuário — é respeitada.
export function resgatarPosicao(p: Ponto, vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  const fora = p.x < l.minX || p.x > l.maxX || p.y < l.minY || p.y > l.maxY;
  const cx = p.x + tam / 2, cy = p.y + tam / 2;
  const larguraUtil = Math.max(1, l.maxX + tam - l.minX);
  const alturaUtil = Math.max(1, l.maxY + tam - l.minY);
  const noCentro =
    cx > l.minX + larguraUtil * 0.28 && cx < l.minX + larguraUtil * 0.72 &&
    cy > l.minY + alturaUtil * 0.22 && cy < l.minY + alturaUtil * 0.78;
  // No celular a tela é estreita: bolinha salva no meio da altura
  // (mesmo encostada na borda) tampa o conteúdo do card — volta
  // para o dock inferior, acima do menu. Arrastar continua livre
  // durante o uso; só a posição salva ao reabrir é resgatada.
  const meioMobile = vw < 1024 &&
    cy > l.minY + alturaUtil * 0.22 && cy < l.minY + alturaUtil * 0.82;
  return fora || noCentro || meioMobile ? posicaoDock(vw, vh, tam, larguraSidebar) : p;
}
