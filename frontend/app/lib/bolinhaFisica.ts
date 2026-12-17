// Física da bolinha do cronômetro: arrasto imediato e, ao soltar com
// velocidade, inércia proporcional à força do arrasto, quicando nas
// bordas da área útil até o atrito parar. Funções puras, testáveis.

export interface Ponto { x: number; y: number }
export interface Limites { minX: number; minY: number; maxX: number; maxY: number }
export interface Retangulo { x: number; y: number; largura: number; altura: number }

export const RESTITUICAO = 0.85;      // quanto da velocidade volta no quique
export const ATRITO = 1.4;            // decaimento exponencial por segundo
export const VELOCIDADE_MAX = 2800;   // px/s: arremesso forte, sem teleporte
export const VELOCIDADE_MIN_INERCIA = 90;  // abaixo disso, só pousa onde soltou
export const VELOCIDADE_PARADA = 28;       // abaixo disso, considera parada

// Área útil da bolinha: livre dentro do conteúdo, mas NUNCA sobre o
// menu lateral (desktop) nem sobre o menu inferior (celular) / barra
// de sessão (desktop). Durante o arrasto e o quique ela pode passar
// por cima do conteúdo; ao pousar, posicaoSemSobreposicao desvia dos
// elementos clicáveis para não deixar botão inclicável embaixo dela.
export const LARGURA_SIDEBAR = 240;
export const RESERVA_INFERIOR_DESKTOP = 90; // barra flutuante: 60 + 14 + respiro
export const RESERVA_INFERIOR_MOBILE = 92;  // menu inferior + safe-area + respiro
export function limitesAreaUtil(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Limites {
  const desktop = vw >= 1024;
  const minX = desktop ? Math.max(12, larguraSidebar + 12) : 12;
  const minY = 12;
  const reservaInferior = desktop ? RESERVA_INFERIOR_DESKTOP : RESERVA_INFERIOR_MOBILE;
  return {
    minX,
    minY,
    maxX: Math.max(minX, vw - tam - 12),
    maxY: Math.max(minY, vh - tam - reservaInferior),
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

// Dock padrão (reset): canto inferior direito da área útil, acima da
// barra/menu inferior e fora da sidebar. É o pouso inicial e o
// destino do botão "recolocar"; o arrasto/quique continua livre.
export function posicaoDock(vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  return { x: l.maxX, y: l.maxY };
}

// Resgate de posição salva: qualquer posição fora da área útil atual
// (sob a sidebar, sobre o menu inferior, fora da tela ou de um
// aparelho maior) volta para o dock. Dentro da área útil, a escolha
// do usuário é respeitada.
export function resgatarPosicao(p: Ponto, vw: number, vh: number, tam: number, larguraSidebar = LARGURA_SIDEBAR): Ponto {
  const l = limitesAreaUtil(vw, vh, tam, larguraSidebar);
  const fora = p.x < l.minX || p.x > l.maxX || p.y < l.minY || p.y > l.maxY;
  return fora ? posicaoDock(vw, vh, tam, larguraSidebar) : p;
}

// A bolinha (quadrado tam×tam em `pos`) cobre algum retângulo?
// Margem extra para o alvo continuar tocável ao redor dela.
export function sobrepoeAlgum(pos: Ponto, tam: number, obstaculos: Retangulo[], margem = 10): boolean {
  return obstaculos.some(o =>
    pos.x - margem < o.x + o.largura && pos.x + tam + margem > o.x
    && pos.y - margem < o.y + o.altura && pos.y + tam + margem > o.y);
}

// Pouso seguro: se onde soltou (ou onde a inércia parou) há elemento
// clicável embaixo, procura o ponto livre mais próximo — com leve
// preferência pelas bordas, para tampar menos conteúdo — sem sair da
// área útil. Sem sobreposição, devolve a posição intacta (arrasto
// livre de verdade). Se a tela estiver toda ocupada, devolve o dock
// (ou o ponto de menor sobreposição) em vez de travar.
export function posicaoSemSobreposicao(
  pos: Ponto, l: Limites, tam: number, obstaculos: Retangulo[],
): Ponto {
  const atual = limitarPosicao(pos, l);
  if (!obstaculos.length || !sobrepoeAlgum(atual, tam, obstaculos)) return atual;
  const passo = 8;
  let melhor: Ponto | null = null;
  let melhorCusto = Infinity;
  const avaliar = (c: Ponto) => {
    if (sobrepoeAlgum(c, tam, obstaculos)) return;
    const dist = Math.hypot(c.x - atual.x, c.y - atual.y);
    const distBorda = Math.min(c.x - l.minX, l.maxX - c.x, c.y - l.minY, l.maxY - c.y);
    const custo = dist + Math.max(0, distBorda - 24) * 0.35;
    if (custo < melhorCusto) { melhorCusto = custo; melhor = c; }
  };
  for (let x = l.minX; x <= l.maxX; x += passo) {
    for (let y = l.minY; y <= l.maxY; y += passo) avaliar({ x, y });
    avaliar({ x, y: l.maxY });
  }
  for (let y = l.minY; y <= l.maxY; y += passo) avaliar({ x: l.maxX, y });
  avaliar({ x: l.maxX, y: l.maxY });
  avaliar({ x: l.minX, y: l.minY });
  if (melhor) return melhor;
  let menor: Ponto = { x: l.maxX, y: l.maxY }; let menorArea = Infinity;
  for (let x = l.minX; x <= l.maxX; x += passo) {
    for (let y = l.minY; y <= l.maxY; y += passo) {
      let area = 0;
      for (const o of obstaculos) {
        const ox = Math.max(0, Math.min(x + tam, o.x + o.largura) - Math.max(x, o.x));
        const oy = Math.max(0, Math.min(y + tam, o.y + o.altura) - Math.max(y, o.y));
        area += ox * oy;
      }
      if (area < menorArea) { menorArea = area; menor = { x, y }; }
    }
  }
  return menor;
}
