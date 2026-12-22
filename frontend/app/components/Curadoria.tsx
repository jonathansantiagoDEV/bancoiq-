"use client";
import { useEffect, useState } from "react";
import { ShieldCheck, AlertTriangle } from "lucide-react";

type Relatorio = {
  aplicado: boolean; antes_total: number; duplicadas_removidas: number; grupos_com_duplicata: number;
  grupos_com_gabarito_divergente: number; questoes_curadoria_conflito?: number; campos_limpos: number; depois_total: number; depois_validas: number;
  com_problema: number; motivos_problema: Record<string, number>;
  por_disciplina: { disciplina: string; questoes: number; recuperadas?: number; comentario_a_revisar?: number }[];
  antes_ativas?: number; recuperadas?: number; comentarios_recuperados?: number; com_selo_comentario?: number;
  problemas_por_motivo?: { motivo: string; questoes: number; ids: number[] }[];
  grupos_duplicadas?: { fica: number; removidas: number[]; conflito?: boolean; ids?: number[]; gabaritos?: string[]; disciplina: string; criterio: string; enunciado: string }[];
  mapa_conversao: { rotulo_antigo: string; destino: Record<string, number> }[];
  a_classificar: { id: number; numero: string | null; rotulo_antigo: string; enunciado: string }[];
  exemplos_duplicatas: { id_mantido: number; copias: number; disciplina: string; enunciado: string; gabaritos_divergentes: boolean }[];
};
type Problema = { id: number; numero: string | null; disciplina: string; motivos: string; enunciado: string; comentario: string; arquivo?: string; alternativas?: Record<string, string>; gabarito?: string | null; sem_gabarito?: boolean };

const box = "min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5";
const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
const fmtMilhar = (n: number) => n.toLocaleString("pt-BR");
// Nome cru do banco (snake_case, inglês) não vai para a tela.
const nomeExibicao = (v: string) => {
  const limpo = (v || "").replace(/_+/g, " ").replace(/\s+/g, " ").trim()
    .replace(/\bstate court\b/gi, "Tribunal de Justiça")
    .replace(/\bpublic defender('s office)?\b/gi, "Defensoria Pública")
    .replace(/\bstate\b/gi, "Estado")
    .replace(/\bportuguese\b/gi, "Português")
    .replace(/\bmathematics\b/gi, "Matemática")
    .replace(/\benglish\b/gi, "Inglês")
    .replace(/\badministrative law\b/gi, "Direito Administrativo")
    .replace(/\bconstitutional law\b/gi, "Direito Constitucional")
    .replace(/\bcriminal law\b/gi, "Direito Penal")
    .replace(/\bcivil law\b/gi, "Direito Civil");
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "";
};
// Mensagem vinda do servidor: sem "questão(ões)", sem bastidor de IA.
const limpaCopy = (v: string) => (v || "")
  .replace(/questão\(ões\)/gi, "questões")
  .replace(/oficial\(is\)/gi, "oficiais")
  .replace(/\b(gemini|chatgpt)\b/gi, "")
  .replace(/\s{2,}/g, " ").trim();

const nomeArquivo = (v: string) => nomeExibicao((v || "").replace(/\.[a-z0-9]{2,5}$/i, "").replace(/\b(gemini|chatgpt|generated)\b/gi, " "));

export default function Curadoria({ api, authToken = "", onChange }: { api: string; authToken?: string; onChange: () => void }) {
  const alunoQ = () => { try { return `?aluno=${localStorage.getItem("bancoiq_aluno")||""}`; } catch { return ""; } };
  const cab = (): Record<string,string> => authToken ? { Authorization: `Bearer ${authToken}` } : {};
  const [rel, setRel] = useState<Relatorio | null>(null);
  const [busy, setBusy] = useState(false);
  const [erro, setErro] = useState("");
  const [probs, setProbs] = useState<Problema[] | null>(null);
  const [probsErro, setProbsErro] = useState("");
  const [verProbs, setVerProbs] = useState(false);

  const [marcando, setMarcando] = useState<number | null>(null);
  const [aviso, setAviso] = useState("");
  const loadProbs = async () => {
    try {
      const r = await fetch(`${api}/acervo/problemas${alunoQ()}`, { headers: cab() });
      if (!r.ok) throw new Error();
      setProbs(await r.json()); setProbsErro("");
    } catch { setProbsErro("Não consegui conferir as questões com problema agora. Toque em Tentar de novo."); }
  };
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
  const aguardando = (probs ?? []).filter(p => p.sem_gabarito || /gabarito conflitante/i.test(p.motivos || ""));
  const outros = (probs ?? []).filter(p => !p.sem_gabarito && !/gabarito conflitante/i.test(p.motivos || ""));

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
    <h2 className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900"><ShieldCheck size={18} strokeWidth={1.8} aria-hidden className="text-blue-600" /> Questões repetidas</h2>
    <p className="mt-1 text-sm leading-6 text-slate-600">Iguais viram <b>uma</b>; só as cópias saem e suas respostas passam para a que fica. Sem repetição, nada é apagado.</p>
    <button type="button" disabled={busy} onClick={() => rodar(true)} className="mt-3 min-h-[48px] w-full rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-wait disabled:opacity-50 sm:w-auto sm:min-w-[240px]">{busy ? "Filtrando…" : "Filtrar questões repetidas"}</button>
    {erro && <p role="alert" className="mt-3 break-words rounded-lg bg-red-50 p-3 text-xs text-red-800">{limpaCopy(erro)}</p>}

    {rel && <div className="mt-4 space-y-4 text-sm">
      <div role="status" className={`rounded-xl border border-slate-200 p-3.5 text-sm leading-6 ${rel.aplicado ? "bg-emerald-50 text-emerald-900" : "bg-amber-50 text-amber-900"}`}>
        {rel.duplicadas_removidas === 0 ? "Nenhuma questão repetida encontrada." : <>Havia <b>{fmtMilhar(rel.antes_total)}</b> {plural(rel.antes_total,"questão","questões")}; <b>{fmtMilhar(rel.duplicadas_removidas)}</b> {plural(rel.duplicadas_removidas,"cópia repetida foi removida","cópias repetidas foram removidas")}, mantendo uma de cada ({fmtMilhar(rel.grupos_com_duplicata)} {plural(rel.grupos_com_duplicata,"questão tinha","questões tinham")} cópia).</>}
        {" "}Agora há <b>{fmtMilhar(rel.depois_validas)}</b> {plural(rel.depois_validas,"questão","questões")} no banco{rel.antes_ativas !== undefined && <> (antes: {fmtMilhar(rel.antes_ativas)})</>}
        {(rel.recuperadas ?? 0) > 0 && <>, <b>{fmtMilhar(rel.recuperadas ?? 0)}</b> {plural(rel.recuperadas ?? 0,"recuperada","recuperadas")} de “Questões com problema”</>}
        {(rel.comentarios_recuperados ?? 0) > 0 && <>, <b>{fmtMilhar(rel.comentarios_recuperados ?? 0)}</b> {plural(rel.comentarios_recuperados ?? 0,"comentário completado","comentários completados")} a partir do arquivo original</>}
        {rel.com_problema > 0 && <>; <b>{fmtMilhar(rel.com_problema)}</b> {plural(rel.com_problema,"continua","continuam")} com problema</>}.
        {(rel.com_selo_comentario ?? 0) > 0 && <> {fmtMilhar(rel.com_selo_comentario ?? 0)} {plural(rel.com_selo_comentario ?? 0,"questão está","questões estão")} no banco com o selo “comentário a revisar”.</>}
        {rel.grupos_com_gabarito_divergente > 0 && <> Atenção: {fmtMilhar(rel.grupos_com_gabarito_divergente)} {plural(rel.grupos_com_gabarito_divergente,"questão tinha","questões tinham")} cópias com gabaritos diferentes (nenhuma foi removida: as cópias foram para a Curadoria para você decidir a letra certa).</>}
      </div>
      <details><summary className="flex min-h-[44px] cursor-pointer items-center text-sm font-semibold text-slate-700">Questões por disciplina</summary>
      <div className="mt-2 overflow-x-auto"><table className="w-full min-w-[272px] text-[13px]"><caption className="sr-only">Questões por disciplina do edital: total no banco, recuperadas e comentários a revisar</caption><thead><tr className="text-left text-slate-500"><th scope="col" className="py-2">Disciplina (edital)</th><th scope="col" className="py-2 text-right">No banco</th><th scope="col" className="py-2 text-right">Recuperadas</th><th scope="col" className="py-2 text-right">Coment. a revisar</th></tr></thead>
        <tbody>{rel.por_disciplina.map(d => <tr key={d.disciplina} className="border-t border-slate-100"><td className="py-2 pr-2">{nomeExibicao(d.disciplina)}</td><td className={`py-2 text-right font-semibold tabular-nums ${d.questoes === 0 ? "text-red-600" : ""}`}>{fmtMilhar(d.questoes)}</td><td className="py-2 text-right tabular-nums">{fmtMilhar(d.recuperadas ?? 0)}</td><td className="py-2 text-right tabular-nums">{fmtMilhar(d.comentario_a_revisar ?? 0)}</td></tr>)}</tbody></table></div></details>
      {(rel.problemas_por_motivo ?? []).length > 0 && <div className="text-xs text-slate-600"><b>Ainda com problema, por motivo:</b><ul className="mt-1 space-y-1">{rel.problemas_por_motivo!.map(m => <li key={m.motivo} className="break-words">{nomeExibicao(m.motivo)}: {fmtMilhar(m.questoes)} {plural(m.questoes,"questão","questões")} (Q{m.ids.join(", Q")}{m.questoes > m.ids.length ? "…" : ""})</li>)}</ul></div>}
      {(rel.grupos_duplicadas ?? []).length > 0 && <details><summary className="flex min-h-[44px] cursor-pointer items-center text-sm font-semibold text-slate-700">Grupos de repetidas encontrados ({fmtMilhar(rel.grupos_duplicadas!.length)})</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.grupos_duplicadas!.map(g => <li key={g.fica} className="break-words">{g.conflito ? <>Gabarito conflitante ({(g.gabaritos ?? []).join(" × ")}): Q{(g.ids ?? []).join(", Q")} foram para a Curadoria, nenhuma removida</> : <>Ficou Q{g.fica}, saiu Q{g.removidas.join(", Q")}</>} · {nomeExibicao(g.criterio)} · {nomeExibicao(g.disciplina)}: {g.enunciado}</li>)}</ul></details>}
      <details><summary className="flex min-h-[44px] cursor-pointer items-center text-sm font-semibold text-slate-700">Mapa de conversão dos rótulos antigos</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.mapa_conversao.map(m => <li key={m.rotulo_antigo}><span className="text-slate-500">{nomeExibicao(m.rotulo_antigo)}</span> → {Object.entries(m.destino).map(([d, n]) => `${nomeExibicao(d)} (${fmtMilhar(n)})`).join(", ")}</li>)}</ul></details>
      {rel.a_classificar.length > 0 && <details><summary className="flex min-h-[44px] cursor-pointer items-center text-sm font-semibold text-slate-700">Questões em “A classificar” ({fmtMilhar(rel.a_classificar.length)})</summary>
        <ul className="mt-2 space-y-1 text-xs">{rel.a_classificar.map(q => <li key={q.id} className="break-words">#{q.id} (rótulo antigo: {nomeExibicao(q.rotulo_antigo) || "—"}) — {q.enunciado}</li>)}</ul></details>}
    </div>}

    {aguardando.length > 0 && <div className="mt-5 border-t border-slate-100 pt-4">
      <h3 className="flex items-center gap-2 text-base font-extrabold text-amber-800"><AlertTriangle size={16} strokeWidth={1.8} aria-hidden /> Aguardando gabarito ({fmtMilhar(aguardando.length)})</h3>
      <p className="mt-1 text-xs leading-5 text-slate-500">Sem gabarito ou com conflito: escolha a alternativa correta. Nada é inventado.</p>
      {aviso && <p role="status" className="mt-2 break-words rounded-lg bg-emerald-50 p-2 text-xs text-emerald-900">{limpaCopy(aviso)}</p>}
      <div className="mt-3 max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">{aguardando.map(p =>
        <div key={p.id} className="py-3 text-xs">
          <div className="break-words font-semibold text-amber-800">Q{p.id}{p.numero ? ` (questão ${p.numero} do arquivo)` : ""} · {nomeExibicao(p.disciplina)}{p.arquivo ? ` · ${nomeArquivo(p.arquivo)}` : ""}{p.motivos ? ` · ${nomeExibicao(p.motivos)}` : ""}{p.gabarito ? ` · gabarito atual: ${p.gabarito}` : ""}</div>
          <div className="mt-1 whitespace-pre-line break-words text-sm leading-6 text-slate-700">{p.enunciado}</div>
          <div className="mt-2 space-y-1">{["A", "B", "C", "D", "E"].map(L => {
            const texto = p.alternativas?.[L];
            if (!texto) return null;
            return <button type="button" key={L} disabled={marcando === p.id} onClick={() => marcarGabarito(p.id, L)}
              className="flex min-h-[48px] w-full items-center gap-2.5 rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-left text-sm leading-6 text-slate-700 hover:border-emerald-500 hover:bg-emerald-50 disabled:cursor-wait disabled:opacity-50">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] border border-current/20 text-sm font-bold">{L}</span>
              <span className="break-words">{texto}</span>
              <span className="ml-auto shrink-0 font-semibold text-emerald-700">{marcando === p.id ? "gravando…" : "é a correta"}</span>
            </button>;
          })}</div>
          {p.comentario && <div className="mt-1 break-words text-slate-500"><b>Comentário:</b> {p.comentario}</div>}
        </div>)}</div>
    </div>}

    <div className="mt-5 border-t border-slate-100 pt-4">
      <button type="button" onClick={() => setVerProbs(!verProbs)} aria-expanded={verProbs} className="flex min-h-[44px] items-center gap-2 text-base font-extrabold text-amber-800"><AlertTriangle size={16} strokeWidth={1.8} aria-hidden /> Questões com problema ({probs === null && !probsErro ? "…" : fmtMilhar(outros.length)}) <span aria-hidden>{verProbs ? "▲" : "▼"}</span></button>
      <p className="mt-1 text-xs text-slate-500">Ficam fora do Resolver e das contagens até o arquivo ser reprocessado ou corrigido.</p>
      {probs === null && !probsErro && <p role="status" className="mt-2 text-xs font-medium text-slate-500">Conferindo as questões com problema…</p>}
      {probsErro && <div role="alert" className="mt-2 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-amber-50 p-3 text-xs text-amber-900"><span>{probsErro}</span><button type="button" onClick={loadProbs} className="min-h-[44px] shrink-0 rounded-xl bg-amber-600 px-4 font-bold text-white">Tentar de novo</button></div>}
      {verProbs && probs !== null && <div className="mt-3 max-h-[70vh] divide-y divide-slate-100 overflow-y-auto">{outros.length === 0 ? <p className="text-xs text-slate-500">Nenhuma.</p> : outros.map(p =>
        <div key={p.id} className="py-3 text-sm"><div className="break-words font-semibold text-amber-800">Q{p.id}{p.numero ? ` (questão ${p.numero} do arquivo)` : ""} · {nomeExibicao(p.disciplina)} · {nomeExibicao(p.motivos)}</div><div className="mt-1 whitespace-pre-line break-words leading-6 text-slate-700">{p.enunciado}</div>{p.comentario && <div className="mt-1 break-words text-slate-500"><b>Comentário:</b> {p.comentario}</div>}</div>)}</div>}
    </div>
  </div>;
}
