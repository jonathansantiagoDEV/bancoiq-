"use client";
import { useEffect, useRef, useState } from "react";

type Hl = { start: number; end: number; color: string; text: string };
const CORES: Record<string, string> = {
  amarelo: "rgba(250,204,21,.55)",
  verde: "rgba(74,222,128,.50)",
  rosa: "rgba(244,114,182,.50)",
  azul: "rgba(96,165,250,.50)",
};
const chave = () => {
  try { return `bancoiq_destaques_${localStorage.getItem("bancoiq_aluno") || "visitante"}`; } catch { return "bancoiq_destaques_visitante"; }
};
function lerTodos(): Record<string, Hl[]> {
  try { return JSON.parse(localStorage.getItem(chave()) || "{}"); } catch { return {}; }
}
function salvar(scope: string, hls: Hl[]) {
  try { const t = lerTodos(); if (hls.length) t[scope] = hls; else delete t[scope]; localStorage.setItem(chave(), JSON.stringify(t)); } catch {}
}

/** Texto com marcador: selecione um trecho e escolha a cor. Destaques ficam salvos neste aparelho. */
export default function TextoDestaque({ scope, text }: { scope: string; text: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const [hls, setHls] = useState<Hl[]>([]);
  const [bar, setBar] = useState<{ start: number; end: number; top: number; left: number } | null>(null);

  useEffect(() => {
    setBar(null);
    setHls((lerTodos()[scope] || []).filter(h => h.start >= 0 && h.end <= text.length && text.slice(h.start, h.end) === h.text));
  }, [scope, text]);

  const aplicar = (next: Hl[]) => { const ord = [...next].sort((a, b) => a.start - b.start); setHls(ord); salvar(scope, ord); setBar(null); try { window.getSelection()?.removeAllRanges(); } catch {} };

  const capturar = () => {
    const sel = window.getSelection(); const el = ref.current;
    if (!sel || sel.isCollapsed || !el || !sel.anchorNode || !sel.focusNode || !el.contains(sel.anchorNode) || !el.contains(sel.focusNode)) return;
    const offset = (node: Node, off: number) => {
      let total = 0; const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      let n: Node | null;
      while ((n = walker.nextNode())) { if (n === node) return total + off; total += n.textContent?.length || 0; }
      return total;
    };
    const a = offset(sel.anchorNode, sel.anchorOffset), b = offset(sel.focusNode, sel.focusOffset);
    const start = Math.min(a, b), end = Math.max(a, b);
    if (end - start < 2) return;
    const r = sel.getRangeAt(0).getBoundingClientRect();
    setBar({ start, end, top: Math.max(8, r.top - 56), left: Math.min(Math.max(8, r.left), window.innerWidth - 260) });
  };

  const segmentos: React.ReactNode[] = []; let pos = 0;
  hls.forEach((h, i) => {
    if (h.start > pos) segmentos.push(text.slice(pos, h.start));
    segmentos.push(<mark key={i} title="Toque para remover ou trocar a cor"
      onClick={e => { e.stopPropagation(); const r = (e.target as HTMLElement).getBoundingClientRect(); setBar({ start: h.start, end: h.end, top: Math.max(8, r.top - 56), left: Math.min(Math.max(8, r.left), window.innerWidth - 260) }); }}
      style={{ background: CORES[h.color] || CORES.amarelo, color: "inherit", borderRadius: 3, padding: "0 1px", cursor: "pointer" }}>{text.slice(h.start, h.end)}</mark>);
    pos = h.end;
  });
  if (pos < text.length) segmentos.push(text.slice(pos));

  return <span ref={ref} onMouseUp={capturar} onTouchEnd={() => setTimeout(capturar, 60)} onKeyUp={capturar}>
    {segmentos}
    {bar && <span role="toolbar" aria-label="Marcador de texto" onMouseDown={e => e.preventDefault()} onClick={e => e.stopPropagation()}
      style={{ position: "fixed", top: bar.top, left: bar.left, zIndex: 60 }}
      className="flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-2 py-1.5 shadow-lg">
      {Object.keys(CORES).map(c => <button key={c} type="button" aria-label={`Destacar em ${c}`} title={c}
        onClick={() => aplicar([...hls.filter(h => h.end <= bar.start || h.start >= bar.end), { start: bar.start, end: bar.end, color: c, text: text.slice(bar.start, bar.end) }])}
        className="h-8 w-8 rounded-full border border-black/20" style={{ background: CORES[c] }} />)}
      <button type="button" aria-label="Remover destaque"
        onClick={() => aplicar(hls.filter(h => h.end <= bar.start || h.start >= bar.end))}
        className="min-h-[32px] rounded-full px-2 text-xs font-bold text-slate-700 hover:bg-slate-100">Remover</button>
      <button type="button" aria-label="Fechar marcador" onClick={() => setBar(null)}
        className="min-h-[32px] rounded-full px-2 text-xs font-bold text-slate-500 hover:bg-slate-100">✕</button>
    </span>}
  </span>;
}
