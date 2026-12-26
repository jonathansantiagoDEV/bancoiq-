"use client";

// Desempenhos em 3D (pedido direto do Jon, 2026-12-26): colunas e barras
// com profundidade de verdade — frente, topo e lateral desenhados, não
// só sombra. Mesmos dados de antes; nada de número inventado: valor 0
// vira coluna/barra zerada visível no eixo, nunca altura falsa.

export type Coluna3D = {
  rotulo: string;        // disciplina
  valor: number;         // percentual 0..100
  cor: string;           // hex da faixa
  detalhe: string;       // ex.: "12/20 · reforçar"
};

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
  const passo = 84, larguraColuna = 46, dx = 13, dy = 9;
  const margemEsq = 34, margemDir = 18, topo = 30, alturaGrafico = 150, base = topo + alturaGrafico;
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
              <ellipse cx={x + larguraColuna / 2 + dx / 2} cy={base + 3} rx={larguraColuna / 2 + 4} ry={4}
                fill="currentColor" fillOpacity="0.12" />
              {h > 0 && <>
                {/* lateral direita (mais escura) */}
                <polygon
                  points={`${x + larguraColuna},${yTopo} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna + dx},${base - dy} ${x + larguraColuna},${base}`}
                  fill={d.cor} />
                <polygon
                  points={`${x + larguraColuna},${yTopo} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna + dx},${base - dy} ${x + larguraColuna},${base}`}
                  fill="#000" fillOpacity="0.28" />
                {/* frente */}
                <rect x={x} y={yTopo} width={larguraColuna} height={h} fill={d.cor} rx={2} />
                <rect x={x} y={yTopo} width={larguraColuna / 3} height={h} fill="#fff" fillOpacity="0.16" rx={2} />
                {/* topo (mais claro) */}
                <polygon
                  points={`${x},${yTopo} ${x + dx},${yTopo - dy} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna},${yTopo}`}
                  fill={d.cor} />
                <polygon
                  points={`${x},${yTopo} ${x + dx},${yTopo - dy} ${x + larguraColuna + dx},${yTopo - dy} ${x + larguraColuna},${yTopo}`}
                  fill="#fff" fillOpacity="0.38" />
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
  const largura = v > 0 ? `max(10px, calc(${v}% - 8px))` : "0px";
  return (
    <div className="relative mt-2 h-[20px]" role="progressbar" aria-label={rotuloAria}
      aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v)}>
      {/* trilho com profundidade */}
      <div aria-hidden className="absolute bottom-0 left-0 right-[8px] h-[12px] rounded-[3px] bg-slate-200/80" />
      <div aria-hidden className="absolute bottom-[12px] left-[4px] right-[4px] h-[6px] origin-bottom-left -skew-x-[45deg] rounded-[2px] bg-slate-200/50" />
      {v > 0 && <>
        {/* face de cima */}
        <div aria-hidden className="absolute bottom-[12px] left-[4px] h-[6px] origin-bottom-left -skew-x-[45deg] rounded-[2px]"
          style={{ width: largura, background: cor, filter: "brightness(1.45)" }} />
        {/* frente */}
        <div aria-hidden className="absolute bottom-0 left-0 h-[12px] rounded-[3px]"
          style={{
            width: largura,
            background: `linear-gradient(180deg, ${cor} 0%, ${cor} 55%, rgba(0,0,0,.28) 130%)`,
            boxShadow: "0 2px 3px rgba(15,23,42,.25)",
          }} />
        {/* ponta lateral */}
        <div aria-hidden className="absolute bottom-0 h-[12px] w-[8px] origin-bottom-left -skew-y-[37deg] rounded-[2px]"
          style={{ left: largura, background: cor, filter: "brightness(.68)" }} />
      </>}
    </div>
  );
}
