"use client";
import { useEffect, useState } from "react";
import { ShieldCheck, AlertTriangle } from "lucide-react";

type Relatorio = {
  aplicado: boolean; antes_total: number; duplicadas_removidas: number; grupos_com_duplicata: number;
  grupos_com_gabarito_divergente: number; campos_limpos: number; depois_total: number; depois_validas: number;
  com_problema: number; motivos_problema: Record<string, number>;
  por_disciplina: { disciplina: string; questoes: number; recuperadas?: number; comentario_a_revisar?: number }[];
  antes_ativas?: number; recuperadas?: number; comentarios_recuperados?: number; com_selo_comentario?: number;
  problemas_por_motivo?: { motivo: string; questoes: number; ids: number[] }[];
  grupos_duplicadas?: { fica: number; removidas: number[]; disciplina: string; criterio: string; enunciado: string }[];
  mapa_conversao: { rotulo_antigo: string; destino: Record<string, number> }[];
  a_classificar: { id: number; numero: string | null; rotulo_antigo: string; enunciado: string }[];
  exemplos_duplicatas: { id_mantido: number; copias: number; disciplina: string; enunciado: string; gabaritos_divergentes: boolean }[];
};
type Problema = { id: number; numero: string | null; disciplina: string; motivos: string; enunciado: string; comentario: string; arquivo?: string; alternativas?: Record<string, string>; gabarito?: string | null; sem_gabarito?: boolean };

const box = "rounded-2xl bg-white p-4 shadow-sm sm:p-5";

export default function Curadoria({ api, authToken = "", onChange }: { api: string; authToken?: string; onChange: () => void }) {
  const alunoQ = () => { try { return `?aluno=${localStorage.getItem("bancoiq_aluno")||""}`; } catch { return ""; } };
  const cab = (): Record<string,string> => authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const [rel, setRel] = useState<Relatorio | null>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [probs, setProbs] = useState<Problema[]>([]);
  const [verProbs, setVerProbs] = useState(false);

  const [marcando, setMarcando] = useState<number | null>(null);
  const [aviso, setAviso] = useState("");
  const loadProbs = () => fetch(`${api}/acervo/problemas${alunoQ()}`, { headers: cab() }).then(r => r.ok ? r.json() : []).then(setProbs).catch(() => {});
  useEffect(() => { loadProbs(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const marcarGabarito = async (id: number, letra: string) => {
    setMarcando(id); setErro("");
    try {
      const r = await fetch(`${api}/acervo/problemas/${id}/gabarito${alunoQ()}`, {
        method: "POST", headers: { "Content-Type": "application/json", ...cab() }, body: JSON.stringify({ letra }),
      });
      const result = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(result.detail || `Erro ${r.status}`);
      setAviso(result.message || `Gabarito ${letra} gravado.`);
      await loadProbs(); onChange();
    } catch (e: any) { setErro(e.message || "Não foi possível gravar o gabarito."); }
    setMarcando(null);
  };
  const aguardando = probs.filter(p => p.sem_gabarito);
  const outros = probs.filter(p => !p.sem_gabarito);

  const rodar = async (aplicar: boolean) => {
    setBusy(true); setErro("");
    try {
      const r = await fetch(`${api}/acervo/saneamento?aplicar=${aplicar}&aluno=${(()=>{ try{ return localStorage.getItem("bancoiq_aluno")||""; }catch{ return ""; } })()}`, { method: "POST", headers: cab() });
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
        {" "}Agora há <b>{rel.depois_validas}</b> questões no banco{rel.antes_ativas !== undefined && <> (antes: {rel.antes_ativas})</>}
        {(rel.recuperadas ?? 0) > 0 && <>, <b>{rel.recuperadas}</b> recuperadas de “Questões com problema”</>}
        {(rel.comentarios_recuperados ?? 0) > 0 && <>, <b>{rel.comentarios_recuperados}</b> comentários completados a partir do arquivo original</>}
        {rel.com_problema > 0 && <>; <b>{rel.com_problema}</b> continuam com problema</>}.
        {(rel.com_selo_comentario ?? 0) > 0 && <> {rel.com_selo_comentario} questões estão no banco com o selo “comentário a revisar”.</>}
        {rel.grupos_com_gabarito_divergente > 0 && <> Atenção: {rel.grupos_com_gabarito_divergente} questões tinham cópias com gabaritos diferentes (ficou a de comentário mais completo).</>}
      </div>
      <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Questões por disciplina</summary>
      <div className="mt-2 overflow-x-auto"><table className="w-full min-w-[420px] text-xs"><thead><tr className="text-left text-slate-500"><th className="py-1">Disciplina (edital)</th><th className="py-1 text-right">No banco</th><th className="py-1 text-right">Recuperadas</th><th className="py-1 text-right">Coment. a revisar</th></tr></thead>
        <tbody>{rel.por_disciplina.map(d => <tr key={d.disciplina} className="border-t border-slate-100"><td className="py-1 pr-2">{d.disciplina}</td><td className={`py-1 text-right font-semibold ${d.questoes === 0 ? "text-red-600" : ""}`}>{d.questoes}</td><td className="py-1 text-right">{d.recuperadas ?? 0}</td><td className="py-1 text-right">{d.comentario_a_revisar ?? 0}</td></tr>)}</tbody></table></div></details>
      {(rel.problemas_por_motivo ?? []).length > 0 && <div className="text-xs text-slate-600"><b>Ainda com problema, por motivo:</b><ul className="mt-1 space-y-1">{rel.problemas_por_motivo!.map(m => <li key={m.motivo} className="break-words">{m.motivo}: {m.questoes} (Q{m.ids.join(", Q")}{m.questoes > m.ids.length ? "…" : ""})</li>)}</ul></div>}
      {(rel.grupos_duplicadas ?? []).length > 0 && <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Grupos de repetidas encontrados ({rel.grupos_duplicadas!.length})</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.grupos_duplicadas!.map(g => <li key={g.fica} className="break-words">Ficou Q{g.fica}, saiu Q{g.removidas.join(", Q")} · {g.criterio} · {g.disciplina}: {g.enunciado}</li>)}</ul></details>}
      <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Mapa de conversão dos rótulos antigos</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.mapa_conversao.map(m => <li key={m.rotulo_antigo}><span className="text-slate-500">{m.rotulo_antigo}</span> → {Object.entries(m.destino).map(([d, n]) => `${d} (${n})`).join(", ")}</li>)}</ul></details>
      {rel.a_classificar.length > 0 && <details><summary className="cursor-pointer text-xs font-semibold text-slate-700">Questões em “A classificar” ({rel.a_classificar.length})</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.a_classificar.map(q => <li key={q.id}>#{q.id} (rótulo antigo: {q.rotulo_antigo || "—"}) — {q.enunciado}</li>)}</ul></details>}
    </div>}

    {aguardando.length > 0 && <div className="mt-5 border-t border-slate-100 pt-4">
      <div className="flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertTriangle size={16} /> Aguardando gabarito ({aguardando.length})</div>
      <p className="mt-1 text-xs leading-5 text-slate-500">Estas questões foram lidas do arquivo, mas o gabarito não estava nele — e o sistema não inventa resposta. Selecione a alternativa correta para a questão entrar no acervo. Se preferir, envie depois o arquivo de gabarito com o mesmo nome + “_gabarito”.</p>
      {aviso && <p className="mt-2 rounded-lg bg-emerald-50 p-2 text-xs text-emerald-900">{aviso}</p>}
      <div className="mt-3 max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">{aguardando.map(p =>
        <div key={p.id} className="py-3 text-xs">
          <div className="break-words font-semibold text-amber-800">Q{p.id}{p.numero ? ` (questão ${p.numero} do arquivo)` : ""} · {p.disciplina}{p.arquivo ? ` · ${p.arquivo}` : ""}</div>
          <div className="mt-1 whitespace-pre-line break-words text-sm leading-6 text-slate-700">{p.enunciado}</div>
          <div className="mt-2 space-y-1">{["A", "B", "C", "D", "E"].map(L => {
            const texto = p.alternativas?.[L];
            if (!texto) return null;
            return <button key={L} disabled={marcando === p.id} onClick={() => marcarGabarito(p.id, L)}
              className="flex w-full items-start gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-left text-xs leading-5 text-slate-700 hover:border-emerald-500 hover:bg-emerald-50 disabled:opacity-50">
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md border border-current/20 text-[11px] font-bold">{L}</span>
              <span className="break-words">{texto}</span>
              <span className="ml-auto shrink-0 font-semibold text-emerald-700">{marcando === p.id ? "gravando…" : "é a correta"}</span>
            </button>;
          })}</div>
          {p.comentario && <div className="mt-1 break-words text-slate-500"><b>Comentário:</b> {p.comentario}</div>}
        </div>)}</div>
    </div>}

    <div className="mt-5 border-t border-slate-100 pt-4">
      <button onClick={() => setVerProbs(!verProbs)} className="flex items-center gap-2 text-sm font-semibold text-amber-800"><AlertTriangle size={16} /> Questões com problema ({outros.length}) {verProbs ? "▲" : "▼"}</button>
      <p className="mt-1 text-xs text-slate-500">Ficam fora do Resolver e das contagens até o arquivo ser reprocessado ou corrigido.</p>
      {verProbs && <div className="mt-3 max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">{outros.length === 0 ? <p className="text-xs text-slate-500">Nenhuma.</p> : outros.map(p =>
        <div key={p.id} className="py-2 text-xs"><div className="break-words font-semibold text-amber-800">Q{p.id}{p.numero ? ` (questão ${p.numero} do arquivo)` : ""} · {p.disciplina} · {p.motivos}</div><div className="mt-1 whitespace-pre-line break-words text-slate-700">{p.enunciado}</div>{p.comentario && <div className="mt-1 break-words text-slate-500"><b>Comentário:</b> {p.comentario}</div>}</div>)}</div>}
    </div>
  </div>;
}
