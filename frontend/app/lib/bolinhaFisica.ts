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

// Área útil da bolinha: a tela inteira, desktop e celular. Ela pode
// percorrer qualquer canto, inclusive por cima do menu lateral e do
// rodapé (o z-index dela fica acima dos dois, nunca atrás).
export const LARGURA_SIDEBAR = 240;
export function limitesAreaUtil(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Limites {
  void larguraSidebar;
  return {
    minX: 4,
    minY: 4,
    maxX: Math.max(4, vw - tam - 4),
    maxY: Math.max(4, vh - tam - 4),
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

// Dock padrão: canto inferior direito, logo acima da barra inferior
// (mobile) / barra de sessão (desktop). É só o pouso inicial: depois
// o arrasto/quique é livre pela tela inteira.
export function posicaoDock(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  const reservaInferior = vw >= 1024 ? 84 : 92;
  return { x: Math.max(l.minX, l.maxX - 12),
    y: Math.max(l.minY, Math.min(l.maxY - 4, vh - tam - reservaInferior)) };
}

// Resgate de posição salva: só corrige o que ficou fora da tela
// (ex.: aparelho menor que o da sessão anterior). Qualquer canto
// dentro da tela — inclusive sobre o menu lateral — é escolha do
// usuário e é respeitado ao reabrir.
export function resgatarPosicao(p: Ponto, vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  const fora = p.x < l.minX - tam || p.x > l.maxX + tam || p.y < l.minY - tam || p.y > l.maxY + tam;
  return fora ? posicaoDock(vw, vh, tam, larguraSidebar) : limitarPosicao(p, l);
}
