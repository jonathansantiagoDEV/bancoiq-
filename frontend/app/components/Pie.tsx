"use client";
import { useState } from "react";

export type Slice = { label: string; value: number; color: string };

// Paleta distinguível fatia a fatia (inclusive fatias iguais/lado a lado):
// matizes diferentes em vez de 8 tons de roxo quase idênticos. Ordem fixa,
// nunca reciclada; "Outras" em cinza neutro. Legenda traz número, valor e %.
export const CAT = ["#7c3aed", "#0284c7", "#d97706", "#059669", "#db2777", "#4f46e5", "#ea580c", "#0f766e"];
export const OK_COLOR = "#16a34a";
export const ERR_COLOR = "#dc2626";

/** Agrupa em no máximo 8 fatias (o resto vira "Outras"), cores por ordem fixa. */
export function toSlices(items: { label: string; value: number }[]): Slice[] {
  const sorted = items.filter(i => i.value > 0).sort((a, b) => b.value - a.value);
  const head = sorted.slice(0, 7), rest = sorted.slice(7);
  const out = head.map((s, i) => ({ ...s, color: CAT[i] }));
  const restSum = rest.reduce((n, r) => n + r.value, 0);
  if (rest.length === 1) out.push({ ...rest[0], color: CAT[7] });
  else if (restSum > 0) out.push({ label: "Outras", value: restSum, color: "#94a3b8" });
  return out;
}

const textoNaFatia = (hex: string) => {
  const n = parseInt(hex.slice(1), 16);
  const lum = (0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255)) / 255;
  return lum > 0.62 ? "#1c2433" : "#ffffff";
};

function arc(cx: number, cy: number, r: number, a0: number, a1: number) {
  const p = (a: number) => [cx + r * Math.sin(a), cy - r * Math.cos(a)];
  const [x0, y0] = p(a0), [x1, y1] = p(a1);
  return `M${cx},${cy} L${x0},${y0} A${r},${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1},${y1} Z`;
}

export default function Pie({ title, data, empty = "Sem dados ainda.", unidade }: {
  title: string; data: Slice[]; empty?: string;
  /** Unidade real do total (ex.: "questões", "erros"). Sem ela, inferimos
      do título/rótulos — progresso no acervo NÃO é "respostas". */
  unidade?: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  const total = data.reduce((n, d) => n + d.value, 0);
  // fatias com valor 0 não são desenhadas: com uma só fatia (ex.: 0 acertos e 5 erros) o arco
  // de 360° não aparece no SVG, então desenhamos um círculo inteiro
  const visible = data.filter(d => d.value > 0);
  const S = 128, C = S / 2, R = 56, PROF = 13; // profundidade 3D da rosca
  let acc = 0;
  const shown = hover !== null && data[hover]?.value > 0 ? data[hover] : null;
  const rotulos = data.map(d => d.label.toLowerCase()).join(" ");
  const unidadeReal = unidade
    || (/acervo|progresso/.test(title.toLowerCase()) || /respondidas|restantes/.test(rotulos) ? "questões"
      : /erros por/.test(title.toLowerCase()) ? "erros" : "respostas");
  const unidadeSingular = unidadeReal === "questões" ? "questão"
    : unidadeReal === "erros" ? "erro" : "resposta";
  const fmt = (n: number) => n.toLocaleString("pt-BR");
  const fmtPct = (v: number) => {
    if (!total || v <= 0) return "0%";
    const pct = v / total * 100;
    if (pct < 0.5) return "<1%";
    if (pct > 99.5 && v < total) return ">99%";
    if (pct < 10) return `${pct.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;
    return `${Math.round(pct)}%`;
  };
  return (
    <div className="min-w-0 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="text-[15px] font-bold leading-snug text-slate-900">{title}</div>
        {total > 0 && <div className="text-xs font-semibold text-slate-500">
          {fmt(total)} {total === 1 ? unidadeSingular : unidadeReal} no total</div>}
      </div>
      {total === 0 ? <div className="mt-3 flex items-center gap-3">
          <svg width="44" height="44" viewBox="0 0 52 52" aria-hidden className="shrink-0">
            <circle cx="26" cy="26" r="21" fill="none" stroke="#cbd5e1" strokeWidth="7" strokeDasharray="4 5" />
          </svg>
          <p className="min-w-0 text-sm leading-6 text-slate-500">{empty}</p>
        </div> : (
        <div className="mt-3 flex flex-col items-center gap-3">
          <div className="relative shrink-0">
            <svg width={S} height={S + PROF} viewBox={`0 0 ${S} ${S + PROF}`} role="img" aria-label={`${title}: ` + data.map(d => `${d.label} ${d.value}`).join(", ")}>
              {/* extrusão 3D: mesmas fatias deslocadas p/ baixo, mais escuras */}
              <g transform={`translate(0 ${PROF})`} aria-hidden>
                {visible.length === 1
                  ? <circle cx={C} cy={C} r={R} fill={visible[0].color} />
                  : (() => { let a = 0; return data.map((d, i) => { if (d.value <= 0) return null; const a0 = a / total * Math.PI * 2; a += d.value; const a1 = a / total * Math.PI * 2; return <path key={`fundo-${i}`} d={arc(C, C, R, a0, a1)} fill={d.color} />; }); })()}
                <circle cx={C} cy={C} r={R} fill="#000" fillOpacity="0.34" />
              </g>
              {visible.length === 1
                ? <circle cx={C} cy={C} r={R} fill={visible[0].color} stroke="var(--superficie,#fff)" strokeWidth={2.5}
                    onMouseEnter={() => setHover(data.indexOf(visible[0]))} onMouseLeave={() => setHover(null)}>
                    <title>{`${visible[0].label}: ${fmt(visible[0].value)} (100%)`}</title></circle>
                : data.map((d, i) => d.value <= 0 ? null : (() => {
                    const a0 = acc / total * Math.PI * 2; acc += d.value; const a1 = acc / total * Math.PI * 2;
                    return <g key={`${d.label}-${i}`}>
                      <path d={arc(C, C, hover === i ? R + 3 : R, a0, a1)} fill={d.color}
                        stroke="var(--superficie,#fff)" strokeWidth={d.value / total < 0.02 ? 1 : 2.5}
                        onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
                        <title>{`${d.label}: ${fmt(d.value)} (${fmtPct(d.value)})`}</title></path>
                    </g>;
                  })())}
              {/* centro na cor do card (claro/escuro): texto nunca branco sobre branco */}
              <circle cx={C} cy={C} r={R * 0.58} fill="var(--superficie,#fff)" pointerEvents="none" />
            </svg>
            <div className="pointer-events-none absolute inset-x-0 top-0 grid place-items-center text-center" style={{ height: S }}>
              <div>
                <div className="text-[18px] font-extrabold leading-none tabular-nums text-slate-900">
                  {shown ? fmtPct(shown.value) : fmt(total)}</div>
                <div title={shown ? shown.label : unidadeReal}
                  className="mx-auto mt-1 line-clamp-2 max-w-[68px] break-words text-[11px] font-semibold leading-tight text-slate-600">
                  {shown ? shown.label : unidadeReal}</div>
              </div>
            </div>
          </div>
          <ul className="w-full min-w-0 flex-1 space-y-0.5 text-sm">
            {data.map((d, i) => (
              <li key={`${d.label}-${i}`}>
                <button type="button" disabled={d.value === 0}
                  onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
                  onFocus={() => setHover(i)} onBlur={() => setHover(null)}
                  onClick={() => setHover(h => h === i ? null : i)} aria-pressed={hover === i}
                  className={`flex min-h-[44px] w-full items-center gap-2 rounded-xl px-2 py-2 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 ${hover === i ? "bg-violet-50" : ""} ${d.value === 0 ? "cursor-default opacity-70" : ""}`}>
                  <span aria-hidden className="h-3 w-3 shrink-0 rounded-full"
                    style={{ background: d.color, boxShadow: "inset 0 0 0 1px rgba(15,23,42,.18)" }} />
                  <span className="min-w-0 flex-1 break-words leading-5 text-slate-700" title={d.label}>{d.label}</span>
                  <span className="shrink-0 font-bold tabular-nums text-slate-900">{fmt(d.value)}</span>
                  <span className="w-11 shrink-0 text-right tabular-nums text-slate-600">{fmtPct(d.value)}</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
