"use client";
import { useEffect, useState } from "react";
import { ShieldCheck, AlertTriangle } from "lucide-react";

type Relatorio = {
  aplicado: boolean; antes_total: number; duplicadas_removidas: number; grupos_com_duplicata: number;
  grupos_com_gabarito_divergente: number; campos_limpos: number; depois_total: number; depois_validas: number;
  com_problema: number; motivos_problema: Record<string, number>;
  por_disciplina: { disciplina: string; questoes: number }[];
  mapa_conversao: { rotulo_antigo: string; destino: Record<string, number> }[];
  a_classificar: { id: number; numero: string | null; rotulo_antigo: string; enunciado: string }[];
  exemplos_duplicatas: { id_mantido: number; copias: number; disciplina: string; enunciado: string; gabaritos_divergentes: boolean }[];
};
type Problema = { id: number; numero: string | null; disciplina: string; motivos: string; enunciado: string; comentario: string };

const box = "rounded-2xl bg-white p-4 shadow-sm sm:p-5";

export default function Curadoria({ api, onChange }: { api: string; onChange: () => void }) {
  const [rel, setRel] = useState<Relatorio | null>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [probs, setProbs] = useState<Problema[]>([]);
  const [verProbs, setVerProbs] = useState(false);

  const loadProbs = () => fetch(`${api}/acervo/problemas`).then(r => r.ok ? r.json() : []).then(setProbs).catch(() => {});
  useEffect(() => { loadProbs(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const rodar = async (aplicar: boolean) => {
    setBusy(true); setErro("");
    try {
      const r = await fetch(`${api}/acervo/saneamento?aplicar=${aplicar}`, { method: "POST" });
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Erro ${r.status}`);
      setRel(await r.json());
      if (aplicar) { onChange(); loadProbs(); }
    } catch (e: any) { setErro(e.message || "Não foi possível conectar ao servidor."); }
    setBusy(false);
  };

  return <div className={box}>
    <div className="flex items-center gap-2 font-bold"><ShieldCheck size={18} className="text-blue-600" /> Questões repetidas</div>
    <p className="mt-2 text-sm text-slate-600">Quando houver questões iguais, fica <b>uma</b> no banco e só as cópias saem. As respostas que você já deu nas cópias passam para a que fica. Pode clicar quantas vezes quiser: questão sem repetição nunca é apagada.</p>
    <button disabled={busy} onClick={() => rodar(true)} className="mt-3 w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-50 sm:w-auto">{busy ? "Filtrando…" : "Filtrar questões repetidas"}</button>
    {erro && <p className="mt-3 rounded-lg bg-red-50 p-3 text-xs text-red-800">{erro}</p>}

    {rel && <div className="mt-4 space-y-4 text-sm">
      <div className={`rounded-lg p-3 text-xs ${rel.aplicado ? "bg-emerald-50 text-emerald-900" : "bg-amber-50 text-amber-900"}`}>
        {rel.duplicadas_removidas === 0 ? "Nenhuma questão repetida encontrada." : <>Havia <b>{rel.antes_total}</b> questões; <b>{rel.duplicadas_removidas}</b> cópias repetidas foram removidas, mantendo uma de cada ({rel.grupos_com_duplicata} questões tinham cópia).</>}
        {" "}Agora há <b>{rel.depois_validas}</b> questões no banco{rel.com_problema > 0 && <> e <b>{rel.com_problema}</b> em “Questões com problema”</>}.
        {rel.grupos_com_gabarito_divergente > 0 && <> Atenção: {rel.grupos_com_gabarito_divergente} questões tinham cópias com gabaritos diferentes (ficou a de comentário mais completo).</>}
      </div>
      <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Questões por disciplina</summary>
      <table className="mt-2 w-full text-xs"><thead><tr className="text-left text-slate-500"><th className="py-1">Disciplina (edital)</th><th className="py-1 text-right">Questões</th></tr></thead>
        <tbody>{rel.por_disciplina.map(d => <tr key={d.disciplina} className="border-t border-slate-100"><td className="py-1">{d.disciplina}</td><td className={`py-1 text-right font-semibold ${d.questoes === 0 ? "text-red-600" : ""}`}>{d.questoes}</td></tr>)}</tbody></table></details>
      {Object.keys(rel.motivos_problema).length > 0 && <div className="text-xs text-slate-600">Motivos dos problemas: {Object.entries(rel.motivos_problema).map(([m, n]) => `${m} (${n})`).join(" · ")}</div>}
      <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Mapa de conversão dos rótulos antigos</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.mapa_conversao.map(m => <li key={m.rotulo_antigo}><span className="text-slate-500">{m.rotulo_antigo}</span> → {Object.entries(m.destino).map(([d, n]) => `${d} (${n})`).join(", ")}</li>)}</ul></details>
      {rel.a_classificar.length > 0 && <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Questões em “A classificar” ({rel.a_classificar.length})</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.a_classificar.map(q => <li key={q.id}>#{q.id} (rótulo antigo: {q.rotulo_antigo || "—"}) — {q.enunciado}</li>)}</ul></details>}
      {rel.exemplos_duplicatas.length > 0 && <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Exemplos de duplicatas</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.exemplos_duplicatas.map(e => <li key={e.id_mantido}>{e.copias}× {e.disciplina}: {e.enunciado}{e.gabaritos_divergentes && <b className="text-red-600"> (gabaritos divergentes)</b>}</li>)}</ul></details>}
    </div>}

    <div className="mt-5 border-t border-slate-100 pt-4">
      <button onClick={() => setVerProbs(!verProbs)} className="flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertTriangle size={16} /> Questões com problema ({probs.length}) {verProbs ? "▲" : "▼"}</button>
      <p className="mt-1 text-xs text-slate-500">Ficam fora do Resolver e das contagens até o arquivo ser reprocessado ou corrigido.</p>
      {verProbs && <div className="mt-3 max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">{probs.length === 0 ? <p className="text-xs text-slate-500">Nenhuma.</p> : probs.map(p =>
        <div key={p.id} className="py-2 text-xs"><div className="break-words font-semibold text-amber-800">#{p.id}{p.numero ? ` (questão ${p.numero} do arquivo)` : ""} · {p.disciplina} · {p.motivos}</div><div className="mt-1 whitespace-pre-line break-words text-slate-700">{p.enunciado}</div>{p.comentario && <div className="mt-1 break-words text-slate-500"><b>Comentário:</b> {p.comentario}</div>}</div>)}</div>}
    </div>
  </div>;
}
