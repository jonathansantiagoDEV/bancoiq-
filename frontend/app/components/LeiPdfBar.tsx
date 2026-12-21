"use client";
import { useState } from "react";
import { FileDown } from "lucide-react";
import { saveLawPdf } from "../lib/leiPdf";

/** Salvar como PDF: lei toda, artigos digitados/marcados, ou todos os artigos que contêm o termo buscado. */
export default function LeiPdfBar({ title, text, url, fetchedAt, arts, setArts, term }: { title: string; text: string; url?: string; fetchedAt?: string; arts: string; setArts: (v: string) => void; term: string }) {
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  async function go(opts: { articles?: string; term?: string }) {
    setBusy(true); setMsg("");
    try {
      const { warnings } = await saveLawPdf({ title, text, url, fetchedAt, ...opts });
      setMsg(warnings.join(" · "));
    } catch (e: any) { setMsg("Não consegui gerar o PDF: " + (e?.message || e)); }
    setBusy(false);
  }
  const btn = "flex min-h-[44px] items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold text-white disabled:opacity-40";

  return (
    <div className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3">
      <div className="text-xs font-semibold text-slate-600">Salvar como PDF</div>
      <p className="mt-1 text-xs text-slate-500">Marque as caixinhas dos artigos no texto abaixo, ou digite qualquer número (ex.: 5, 37, 144, 150-152, 5-A, ADCT 10).</p>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <input value={arts} aria-label="Artigos para o PDF" autoComplete="off" enterKeyHint="done" onChange={e => setArts(e.target.value)} onKeyDown={e => { if (e.key === "Enter" && arts.trim()) go({ articles: arts }); }}
          placeholder="Artigos: 5, 37, 144…" className="min-w-0 flex-1 basis-[200px] rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm outline-none focus:border-blue-400 focus:ring-2 focus:ring-blue-500/40" />
        <button type="button" disabled={busy || !arts.trim()} onClick={() => go({ articles: arts })} className={`${btn} bg-blue-600`}><FileDown size={16} /> PDF dos artigos</button>
        {arts && <button type="button" onClick={() => setArts("")} className="min-h-[44px] px-2 text-xs font-semibold text-slate-600 hover:text-blue-600">Limpar</button>}
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2">
        {term.trim() && <button type="button" disabled={busy} onClick={() => go({ term })} className={`${btn} bg-emerald-600`}><FileDown size={16} /> PDF dos artigos que contêm “{term.trim()}”</button>}
        <button type="button" disabled={busy || !text} onClick={() => go({})} className={`${btn} bg-slate-900`}><FileDown size={16} /> PDF da lei toda</button>
      </div>
      {msg && <div role="status" className="mt-2 text-xs text-amber-700">{msg}</div>}
    </div>
  );
}
