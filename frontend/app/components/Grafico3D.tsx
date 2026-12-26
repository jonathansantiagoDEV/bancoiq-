"use client";

// Desempenhos em 3D (pedido direto do Jon, 2026-12-26; S-272 aprofunda
// depois que ele reprovou a v17.27j no aparelho: "isso é 3D?"): colunas
// e barras com profundidade evidente — frente com gradiente, topo claro
// bem inclinado, lateral larga e escura, piso em perspectiva e sombra.
// Mesmos dados; valor 0 vira base zerada visível, nunca altura falsa.

export type Coluna3D = {
  rotulo: string;        // disciplina
  valor: number;         // percentual 0..100
  cor: string;           // hex da faixa
  detalhe: string;       // ex.: "12/20 · reforçar"
};

/** Escurece/clareia um hex por fator (gradiente da frente da coluna). */
function tom(hex: string, f: number): string {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255]
    .map(v => Math.min(255, Math.max(0, Math.round(v * f))));
  return `#${c.map(v => v.toString(16).padStart(2, "0")).join("")}`;
}

const clamp = (v: number) => Math.min(100, Math.max(0, Number.isFinite(v) ? v : 0));

/** Quebra o rótulo em até 2 linhas curtas para caber sob a coluna. */
function linhas(rotulo: string): string[] {
  const palavras = rotulo.split(/\s+/).filter(Boolean);
  if (palavras.length <= 1) return [rotulo];
  const meio = Math.ceil(palavras.length / 2);
  const a = palavras.slice(0, meio).join(" ");
  const b = palavras.slice(meio).join(" ");
  return b ? [a, b] : [a];
}

/**
 * Colunas 3D do acerto por disciplina. SVG com frente/topo/lateral por
 * coluna, grade 0/50/100 e valor no topo. No celular a fileira rola na
 * horizontal dentro do cartão (largura mínima por coluna), sem estourar
 * a página nem espremer o texto.
 */
export function Colunas3D({ dados, rotuloAria }: { dados: Coluna3D[]; rotuloAria: string }) {
  const n = dados.length;
  const passo = 96, larguraColuna = 48, dx = 24, dy = 17;
  const margemEsq = 36, margemDir = 20, topo = 38, alturaGrafico = 168, base = topo + alturaGrafico;
  const alturaRotulo = 44;
  const largura = margemEsq + Math.max(1, n) * passo + margemDir;
  const altura = base + alturaRotulo;
  const y = (v: number) => base - (clamp(v) / 100) * alturaGrafico;

  return (
    <div className="overflow-x-auto pb-1" role="img" aria-label={rotuloAria}>
      <svg
        viewBox={`0 0 ${largura} ${altura}`}
        style={{ width: "100%", minWidth: Math.min(largura, Math.max(300, n * 76)), height: "auto", display: "block" }}
        aria-hidden
      >
        <defs>
          {dados.map((d, i) => (
            <linearGradient key={i} id={`col3d-${i}-${d.cor.replace("#", "")}`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={tom(d.cor, 1.3)} />
              <stop offset="30%" stopColor={d.cor} />
              <stop offset="100%" stopColor={tom(d.cor, 0.66)} />
            </linearGradient>
          ))}
        </defs>
        {/* parede do fundo em perspectiva */}
        <polygon aria-hidden
          points={`${margemEsq + dx},${base - dy} ${margemEsq + dx},${topo - dy} ${largura - margemDir},${topo - dy} ${largura - margemDir},${base - dy}`}
          fill="currentColor" fillOpacity="0.045" />
        {/* grade 0 / 50 / 100 com profundidade no piso */}
        {[0, 50, 100].map((g) => (
          <g key={g}>
            <line x1={margemEsq} x2={largura - margemDir} y1={y(g)} y2={y(g)}
              stroke="currentColor" strokeOpacity={g === 0 ? 0.35 : 0.14} strokeDasharray={g === 0 ? undefined : "3 4"} />
            <text x={margemEsq - 6} y={y(g) + 4} textAnchor="end" fontSize="11" fontWeight="600"
              fill="currentColor" fillOpacity="0.55">{g}%</text>
          </g>
        ))}
        {/* piso 3D */}
        <polygon
          points={`${margemEsq},${base} ${margemEsq + dx},${base - dy} ${largura - margemDir},${base - dy} ${largura - margemDir - dx},${base}`}
          fill="currentColor" fillOpacity="0.07" />
        {dados.map((d, i) => {
          const v = clamp(d.valor);
          const x = margemEsq + i * passo + (passo - larguraColuna - dx) / 2;
          const yTopo = y(v);
          const h = Math.max(0, base - yTopo);
          const ls = linhas(d.rotulo);
          return (
            <g key={`${d.rotulo}-${i}`}>
              <title>{`${d.rotulo}: ${Math.round(v)}% (${d.detalhe})`}</title>
              {/* sombra no piso */}
              <ellipse cx={x + larguraColuna / 2 + dx / 2} cy={base + 3} rx={larguraColuna / 2 + 12} ry={6}
                fill="#000" fillOpacity="0.28" />
              {h > 0 && <>
                {/* lateral direita (mais escura) */}
                <polygon
                  points={`${x + larguraColuna},${yTopo} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna + dx},${base - dy} ${x + larguraColuna},${base}`}
                  fill={d.cor} />
                <polygon
                  points={`${x + larguraColuna},${yTopo} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna + dx},${base - dy} ${x + larguraColuna},${base}`}
                  fill="#000" fillOpacity="0.42" />
                {/* frente */}
                <rect x={x} y={yTopo} width={larguraColuna} height={h} fill={`url(#col3d-${i}-${d.cor.replace("#", "")})`} rx={2} />
                <rect x={x + 3} y={yTopo + 3} width={larguraColuna / 4} height={Math.max(0, h - 6)} fill="#fff" fillOpacity="0.22" rx={3} />
                {/* topo (mais claro) */}
                <polygon
                  points={`${x},${yTopo} ${x + dx},${yTopo - dy} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna},${yTopo}`}
                  fill={d.cor} />
                <polygon
                  points={`${x},${yTopo} ${x + dx},${yTopo - dy} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna},${yTopo}`}
                  fill="#fff" fillOpacity="0.52" />
              </>}
              {h === 0 && (
                <polygon
                  points={`${x},${base} ${x + dx},${base - dy} ${x + larguraColuna + dx},${base - dy} ${x + larguraColuna},${base}`}
                  fill={d.cor} fillOpacity="0.45" />
              )}
              <text x={x + larguraColuna / 2 + dx / 2} y={yTopo - dy - 6} textAnchor="middle"
                fontSize="13" fontWeight="800" fill="currentColor">{Math.round(v)}%</text>
              {ls.map((linha, j) => (
                <text key={j} x={x + larguraColuna / 2 + dx / 2} y={base + 18 + j * 14} textAnchor="middle"
                  fontSize={linha.length > 14 ? 9.5 : linha.length > 11 ? 10.5 : 11.5} fontWeight="600" fill="currentColor" fillOpacity="0.75">{linha}</text>
              ))}
            </g>
          );
        })}
      </svg>
    </div>
  );
}

/**
 * Barra horizontal 3D (assuntos): frente com brilho, face de cima em
 * perspectiva e ponta lateral. Valor 0 = só o trilho, sem preenchimento.
 */
export function Barra3D({ valor, cor, rotuloAria }: { valor: number; cor: string; rotuloAria: string }) {
  const v = clamp(valor);
  const largura = v > 0 ? `max(14px, calc(${v}% - 14px))` : "0px";
  return (
    <div className="relative mt-2 h-[34px]" role="progressbar" aria-label={rotuloAria}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v)}>
      {/* trilho com profundidade */}
      <div aria-hidden className="absolute bottom-0 left-0 right-[14px] h-[19px] rounded-[4px] bg-slate-200/80" />
      <div aria-hidden className="absolute bottom-[19px] left-[7px] right-[7px] h-[11px] origin-bottom-left -skew-x-[52deg] rounded-[3px] bg-slate-200/50" />
      {v > 0 && <>
        {/* face de cima */}
        <div aria-hidden className="absolute bottom-[19px] left-[7px] h-[11px] origin-bottom-left -skew-x-[52deg] rounded-[3px]"
          style={{ width: largura, background: `linear-gradient(90deg, ${tom(cor, 1.55)}, ${tom(cor, 1.25)})` }} />
        {/* frente */}
        <div aria-hidden className="absolute bottom-0 left-0 h-[19px] rounded-[4px]"
          style={{
            width: largura,
            background: `linear-gradient(180deg, ${tom(cor, 1.22)} 0%, ${cor} 45%, ${tom(cor, 0.62)} 100%)`,
            boxShadow: "0 5px 7px rgba(15,23,42,.38), inset 0 2px 2px rgba(255,255,255,.35)",
          }} />
        {/* ponta lateral */}
        <div aria-hidden className="absolute bottom-0 h-[19px] w-[14px] origin-bottom-left -skew-y-[38deg] rounded-[3px]"
          style={{ left: largura, background: `linear-gradient(180deg, ${tom(cor, 0.72)}, ${tom(cor, 0.42)})` }} />
      </>}
    </div>
  );
}
