"use client";
import { useId, useState } from "react";
import Rosca3D from "./Rosca3D";

export type Slice = { label: string; value: number; color: string };

// Paleta distinguível fatia a fatia (inclusive fatias iguais/lado a lado):
// matizes diferentes em vez de 8 tons de roxo quase idênticos. Ordem fixa,
// nunca reciclada; "Outras" em cinza neutro. Legenda traz número, valor e %.
export const CAT = ["#7c3aed", "#0284c7", "#d97706", "#059669", "#db2777", "#4f46e5", "#ea580c", "#0f766e"];
export const OK_COLOR = "#10B981"; // verde esmeralda (spec Jon)
export const ERR_COLOR = "#EF4444"; // vermelho coral (spec Jon)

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

/** Escurece/clareia um hex por fator (parede lateral, corte, brilho). */
function tom(hex: string, f: number): string {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255]
    .map(v => Math.min(255, Math.max(0, Math.round(v * f))));
  return `#${c.map(v => v.toString(16).padStart(2, "0")).join("")}`;
}

export default function Pie({ title, data, empty = "Sem dados ainda.", unidade }: {
  title: string; data: Slice[]; empty?: string;
  /** Unidade real do total (ex.: "questões", "erros"). Sem ela, inferimos
      do título/rótulos — progresso no acervo NÃO é "respostas". */
  unidade?: string;
}) {
  const [hover, setHover] = useState<number | null>(null);
  // S-273: fatia fixada pelo toque no celular (hover nao existe la);
  // legenda e rosca compartilham para nao dessincronizar.
  const [fixada, setFixada] = useState<number | null>(null);
  const [webglFalhou, setWebglFalhou] = useState(false);
  // S-359: SVG 3D aparece na hora; o Three so entra quando pronto.
  // Sem internet/chunk pendurado, nunca caixa vazia.
  const [pronto3d, setPronto3d] = useState(false);
  const total = data.reduce((n, d) => n + d.value, 0);
  // fatias com valor 0 não são desenhadas: com uma só fatia (ex.: 0 acertos e 5 erros) o arco
  // de 360° não aparece no SVG, então desenhamos um círculo inteiro
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  // 3D de verdade (S-272; Jon reprovou a extrusão rasa da v17.27j):
  // rosca inclinada em perspectiva (elipse), extrusão profunda com
  // parede lateral alta sombreada, parede interna visível pelo furo,
  // face de corte entre fatias e brilho no topo.
  const W = 184, H = 164, CX = W / 2, CY = 64, RX = 84, RY = 54, RI = 47, PROF = 36;
  const pt = (a: number, r: number, dy = 0): [number, number] =>
    [CX + r * Math.sin(a), CY - RY * (r / RX) * Math.cos(a) + dy];
  const amostra = (a0: number, a1: number, r: number, dy = 0): [number, number][] => {
    const n = Math.max(2, Math.ceil(Math.abs(a1 - a0) / 0.07));
    return Array.from({ length: n + 1 }, (_, i) => pt(a0 + (a1 - a0) * i / n, r, dy));
  };
  const poli = (pts: [number, number][]) =>
    pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  type Fatia = { d: Slice; i: number; a0: number; a1: number; dx: number; dy: number };
  const fatias: Fatia[] = [];
  if (total > 0) {
    let acc = 0;
    data.forEach((d, i) => {
      if (d.value <= 0) return;
      const a0 = acc / total * Math.PI * 2; acc += d.value;
      const a1 = acc / total * Math.PI * 2;
      const meio = (a0 + a1) / 2, fora = hover === i ? 6 : 0;
      fatias.push({ d, i, a0, a1, dx: Math.sin(meio) * fora, dy: -Math.cos(meio) * fora * 0.65 });
    });
  }
  // parede externa só na metade da frente; interna só na de trás
  const parede = (f: Fatia, r: number, de: number, ate: number) => {
    const lo = Math.max(f.a0, de), hi = Math.min(f.a1, ate);
    return hi > lo ? poli([...amostra(lo, hi, r), ...amostra(hi, lo, r, PROF)]) : null;
  };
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
        <div className="mt-3 flex flex-col items-center gap-2">
          {!webglFalhou && (
            <div className={pronto3d ? "relative w-full" : "hidden"} aria-hidden={!pronto3d}>
              <Rosca3D data={data} total={total} hover={hover} setHover={setHover}
                fixada={fixada} setFixada={setFixada}
                fmt={fmt} fmtPct={fmtPct} onFalha={() => setWebglFalhou(true)}
                onPronto={() => setPronto3d(true)} />
              <div className="pointer-events-none absolute inset-x-0 top-0 grid place-items-center text-center" style={{ height: 218 }}>
                <div>
                  <div className="text-[24px] font-extrabold leading-none tabular-nums text-slate-900">
                    {shown ? fmtPct(shown.value) : fmt(total)}</div>
                  <div title={shown ? shown.label : unidadeReal}
                    className="mx-auto mt-1 line-clamp-2 max-w-[92px] break-words text-[11px] font-semibold leading-tight text-slate-600">
                    {shown ? shown.label : unidadeReal}</div>
                </div>
              </div>
              <p className="mt-0.5 text-center text-[11px] font-medium text-slate-500">
                Arraste para girar e inspecionar em 3D</p>
            </div>
          )}
          {(webglFalhou || !pronto3d) && (
          <div className="relative shrink-0">
            <svg width={W} height={H} viewBox={`0 0 ${W} ${H}`} role="img"
              aria-label={`${title}: ` + data.map(d => `${d.label} ${d.value}`).join(", ")}>
              <defs>
                <clipPath id={`anel-${uid}`}>
                  <path clipRule="evenodd" d={`M${CX - RX},${CY} a${RX},${RY} 0 1,0 ${RX * 2},0 a${RX},${RY} 0 1,0 ${-RX * 2},0 M${CX - RI},${CY} a${RI},${RI * RY / RX} 0 1,0 ${RI * 2},0 a${RI},${RI * RY / RX} 0 1,0 ${-RI * 2},0`} />
                </clipPath>
                <linearGradient id={`sombra-${uid}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#000" stopOpacity="0.05" />
                  <stop offset="100%" stopColor="#000" stopOpacity="0.42" />
                </linearGradient>
              </defs>
              {/* sombra no chão */}
              <ellipse cx={CX} cy={CY + RY + PROF + 7} rx={RX * 0.9} ry={RY * 0.3}
                fill="#000" fillOpacity="0.32" aria-hidden />
              {/* paredes laterais externas (frente) */}
              {fatias.map(f => { const w = parede(f, RX, Math.PI / 2, Math.PI * 1.5); return w && (
                <g key={`ext-${f.i}`} transform={`translate(${f.dx} ${f.dy})`} aria-hidden>
                  <polygon points={w} fill={tom(f.d.color, 0.5)} />
                  <polygon points={w} fill={`url(#sombra-${uid})`} />
                </g>); })}
              {/* paredes internas (trás, vistas pelo furo) */}
              {fatias.map(f => [parede(f, RI, -Math.PI / 2, Math.PI / 2), parede(f, RI, Math.PI * 1.5, Math.PI * 2)]
                .filter(Boolean).map((w, k) => (
                <g key={`int-${f.i}-${k}`} transform={`translate(${f.dx} ${f.dy})`} aria-hidden>
                  <polygon points={w as string} fill={tom(f.d.color, 0.6)} />
                  <polygon points={w as string} fill={`url(#sombra-${uid})`} />
                </g>)))}
              {/* faces de corte entre fatias */}
              {fatias.length > 1 && fatias.map(f => {
                const [x0, y0] = pt(f.a0, RI), [x1, y1] = pt(f.a0, RX);
                return <polygon key={`corte-${f.i}`} aria-hidden
                  transform={`translate(${f.dx} ${f.dy})`}
                  points={poli([[x0, y0], [x1, y1], [x1, y1 + PROF], [x0, y0 + PROF]])}
                  fill={tom(f.d.color, 0.58)} />;
              })}
              {/* topo inclinado de cada fatia */}
              {fatias.map(f => (
                <g key={`topo-${f.i}`} transform={`translate(${f.dx} ${f.dy})`}>
                  <polygon
                    points={poli([...amostra(f.a0, f.a1, RX), ...amostra(f.a1, f.a0, RI)])}
                    fill={f.d.color} stroke="var(--superficie,#fff)"
                    strokeWidth={f.d.value / total < 0.02 ? 1.2 : 2} strokeLinejoin="round"
                    onPointerEnter={e => { if (e.pointerType === "mouse" && fixada === null) setHover(f.i); }}
                    onPointerLeave={e => { if (e.pointerType === "mouse" && fixada === null) setHover(null); }}
                    onClick={() => { const nova = fixada === f.i ? null : f.i; setFixada(nova); setHover(nova); }}>
                    <title>{`${f.d.label}: ${fmt(f.d.value)} (${fmtPct(f.d.value)})`}</title>
                  </polygon>
                </g>
              ))}
              {/* brilho no topo, recortado no anel */}
              <g clipPath={`url(#anel-${uid})`} aria-hidden pointerEvents="none">
                <ellipse cx={CX - RX * 0.36} cy={CY - RY * 0.55} rx={RX * 0.52} ry={RY * 0.36}
                  fill="#fff" fillOpacity="0.16"
                  transform={`rotate(-14 ${CX - RX * 0.36} ${CY - RY * 0.55})`} />
              </g>
            </svg>
            <div className="pointer-events-none absolute inset-x-0 top-0 grid place-items-center text-center"
              style={{ height: CY * 2 }}>
              <div>
                <div className="text-[19px] font-extrabold leading-none tabular-nums text-slate-900">
                  {shown ? fmtPct(shown.value) : fmt(total)}</div>
                <div title={shown ? shown.label : unidadeReal}
                  className="mx-auto mt-1 line-clamp-2 max-w-[72px] break-words text-[11px] font-semibold leading-tight text-slate-600">
                  {shown ? shown.label : unidadeReal}</div>
              </div>
            </div>
          </div>
          )}
          <ul className="w-full min-w-0 flex-1 space-y-0.5 text-sm">
            {data.map((d, i) => (
              <li key={`${d.label}-${i}`}>
                <button type="button" disabled={d.value === 0}
                  onPointerEnter={e => { if (e.pointerType === "mouse" && fixada === null) setHover(i); }}
                  onPointerLeave={e => { if (e.pointerType === "mouse" && fixada === null) setHover(null); }}
                  onFocus={() => setHover(i)} onBlur={() => { if (fixada === null) setHover(null); }}
                  onClick={() => { const nova = fixada === i ? null : i; setFixada(nova); setHover(nova); }} aria-pressed={hover === i}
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
