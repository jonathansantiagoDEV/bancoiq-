"use client";
import { useState } from "react";

export type Slice = { label: string; value: number; color: string };

// Cores categóricas validadas (modo claro) – ordem fixa, nunca reciclada.
export const CAT = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"];
export const OK_COLOR = "#16a34a";
export const ERR_COLOR = "#dc2626";

/** Agrupa em no máximo 8 fatias (o resto vira "Outras"), cores por ordem fixa. */
export function toSlices(items: { label: string; value: number }[]): Slice[] {
  const sorted = items.filter(i => i.value > 0).sort((a, b) => b.value - a.value);
  const head = sorted.slice(0, 7), rest = sorted.slice(7);
  const out = head.map((s, i) => ({ ...s, color: CAT[i] }));
  const restSum = rest.reduce((n, r) => n + r.value, 0);
  if (rest.length === 1) out.push({ ...rest[0], color: CAT[7] });
  else if (restSum > 0) out.push({ label: "Outras", value: restSum, color: "#8a8a8a" });
  return out;
}

function arc(cx: number, cy: number, r: number, a0: number, a1: number) {
  const p = (a: number) => [cx + r * Math.sin(a), cy - r * Math.cos(a)];
  const [x0, y0] = p(a0), [x1, y1] = p(a1);
  return `M${cx},${cy} L${x0},${y0} A${r},${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${x1},${y1} Z`;
}

export default function Pie({ title, data, empty = "Sem dados ainda." }: { title: string; data: Slice[]; empty?: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const total = data.reduce((n, d) => n + d.value, 0);
  // fatias com valor 0 não são desenhadas: com uma só fatia (ex.: 0 acertos e 5 erros) o arco
  // de 360° não aparece no SVG, então desenhamos um círculo inteiro
  const visible = data.filter(d => d.value > 0);
  const S = 168, C = S / 2, R = 78;
  let acc = 0;
  const shown = hover !== null ? data[hover] : null;
  return (
    <div className="rounded-2xl bg-white p-5 shadow-sm">
      <div className="font-bold">{title}</div>
      {total === 0 ? <p className="mt-3 text-sm text-slate-500">{empty}</p> : (
        <div className="mt-4 flex flex-col items-center gap-4">
          <div className="relative shrink-0">
            <svg width={S} height={S} viewBox={`0 0 ${S} ${S}`} role="img" aria-label={`${title}: ` + data.map(d => `${d.label} ${d.value}`).join(", ")}>
              {visible.length === 1
                ? <circle cx={C} cy={C} r={R} fill={visible[0].color} stroke="#fff" strokeWidth={2}><title>{`${visible[0].label}: ${visible[0].value} (100%)`}</title></circle>
                : data.map((d, i) => d.value <= 0 ? null : (() => {
                    const a0 = acc / total * Math.PI * 2; acc += d.value; const a1 = acc / total * Math.PI * 2;
                    return <path key={d.label} d={arc(C, C, hover === i ? R + 4 : R, a0, a1)} fill={d.color} stroke="#fff" strokeWidth={2}
                      onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} style={{ transition: "d .15s" }}><title>{`${d.label}: ${d.value} (${Math.round(d.value / total * 100)}%)`}</title></path>;
                  })())}
            </svg>
            {shown && <div className="pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-lg bg-slate-900/90 px-2 py-1 text-center text-xs font-semibold text-white">{Math.round(shown.value / total * 100)}%<div className="font-normal">{shown.value}</div></div>}
          </div>
          <ul className="w-full min-w-0 space-y-2 text-sm">
            {data.map((d, i) => (
              <li key={d.label} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} className={`flex items-center gap-2 rounded-md px-1 py-0.5 ${hover === i ? "bg-slate-100" : ""}`}>
                <span className="h-3 w-3 shrink-0 rounded-sm" style={{ background: d.color }} />
                <span className="min-w-0 flex-1 break-words text-slate-700" title={d.label}>{d.label}</span>
                <span className="font-semibold text-slate-900">{d.value}</span>
                <span className="w-10 text-right text-slate-500">{Math.round(d.value / total * 100)}%</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
