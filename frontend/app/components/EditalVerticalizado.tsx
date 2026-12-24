"use client";
import { useState } from "react";
import { mensagemErro } from "../lib/erroApi";
import { BookOpenCheck, FileUp, Layers, ListTree, Paperclip, Plus, Sparkles, Trash2 } from "lucide-react";
import { blocosDoConcurso, materiasDoConcurso, type BlocoEdital, type Concurso } from "../lib/concurso";

type Props = {
  api: string;
  logado: boolean;
  concurso: Concurso | null;
  carregando?: boolean;
  authHeaders: () => Record<string, string>;
  onSalvar: (c: Concurso) => Promise<void>;
  onManual: () => void;
  irImportar: () => void;
};

const card = "min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5";
const campo = "mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm leading-6 text-slate-800";
const rotulo = "block text-sm font-semibold text-slate-700";

/** Importar conteúdo do edital: colar ou anexar, IA mapeia e
 *  verticaliza, pessoa revisa/edita e só então confirma. Nada é
 *  salvo antes da confirmação; sem matéria padrão em nenhum passo. */
export function ImportarEdital({ api, logado, concurso, authHeaders, onSalvar, onManual }: Props) {
  const [texto, setTexto] = useState("");
  const [arquivo, setArquivo] = useState<File | null>(null);
  const [mapeando, setMapeando] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [erro, setErro] = useState("");
  const [avisos, setAvisos] = useState<string[]>([]);
  const [previa, setPrevia] = useState<null | {
    nome: string; cargo: string; banca: string; dataProva: string; horasDia: string;
    blocos: { nome: string; materias: { nome: string; topicos: string }[] }[];
  }>(null);

  const mapear = async () => {
    if (mapeando) return;
    if (!logado) { setErro("Entre ou crie sua conta para a IA mapear seu edital."); return; }
    if (!texto.trim() && !arquivo) { setErro("Cole o texto do edital ou anexe o arquivo."); return; }
    setMapeando(true); setErro(""); setAvisos([]);
    try {
      const dados = new FormData();
      if (texto.trim()) dados.append("texto", texto.trim());
      if (arquivo) dados.append("file", arquivo);
      const r = await fetch(`${api}/edital/mapear`, { method: "POST", body: dados, headers: authHeaders() });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensagemErro(j.detail, "Não consegui mapear este edital agora."));
      const blocos = (j.blocos || []).map((b: any) => ({
        nome: b.nome || "Edital",
        materias: (b.materias || []).map((m: any) => ({
          nome: m.nome || "", topicos: (m.topicos || []).join("\n"),
        })),
      })).filter((b: any) => b.materias.length);
      if (!blocos.length) throw new Error("Nenhuma matéria conferiu neste edital. Confira o conteúdo programático ou cadastre manualmente.");
      setPrevia({
        nome: j.concurso?.nome || concurso?.nome || "",
        cargo: j.concurso?.cargo || concurso?.cargo || "",
        banca: j.concurso?.banca || concurso?.banca || "",
        dataProva: j.concurso?.dataProva || concurso?.dataProva || "",
        horasDia: concurso?.horasDia ? String(concurso.horasDia) : "",
        blocos,
      });
      setAvisos(Array.isArray(j.avisos) ? j.avisos : []);
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não consegui mapear este edital agora.");
    } finally { setMapeando(false); }
  };

  const confirmar = async () => {
    if (!previa || salvando) return;
    const blocos: BlocoEdital[] = previa.blocos.map((b) => ({
      nome: b.nome.trim() || "Edital",
      materias: b.materias.map((m) => ({
        nome: m.nome.trim(),
        topicos: [...new Set(m.topicos.split("\n").map((t) => t.trim()).filter(Boolean))],
      })).filter((m) => m.nome),
    })).filter((b) => b.materias.length);
    const materias = [...new Set(blocos.flatMap((b) => b.materias.map((m) => m.nome)))];
    if (!previa.nome.trim() || !materias.length) {
      setErro("Informe o nome do concurso e deixe pelo menos uma matéria revisada."); return;
    }
    const horas = Number(String(previa.horasDia).replace(",", "."));
    setSalvando(true);
    try {
      await onSalvar({
        nome: previa.nome.trim(), cargo: previa.cargo.trim(), banca: previa.banca.trim(),
        dataProva: previa.dataProva, materias, blocos,
        ...(horas > 0 ? { horasDia: Math.min(24, horas) } : {}),
      });
    } catch (e) {
      setErro(e instanceof Error ? e.message : "Não consegui salvar agora. Sua prévia continua aqui.");
      return;
    } finally { setSalvando(false); }
    setPrevia(null); setTexto(""); setArquivo(null); setAvisos([]);
  };

  return <div className={card}>
    <h2 className="flex items-center gap-2 text-[22px] font-extrabold leading-7 tracking-tight text-slate-900"><ListTree size={18} strokeWidth={1.8} className="shrink-0 text-violet-700" /> Importe aqui seu edital</h2>
    <p className="mt-1 text-sm leading-6 text-slate-600">
      Cole ou anexe. A IA separa blocos, matérias e tópicos do texto. Você revisa antes de salvar.
    </p>
    {!logado && <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm leading-6 text-amber-900">
      Entre ou crie sua conta para usar o mapeamento. O edital mapeado fica só na sua conta.</p>}
    <label className={`${rotulo} mt-4`}>Texto do edital
      <textarea rows={7} value={texto} onChange={(e) => setTexto(e.target.value)}
        placeholder="Cole aqui o conteúdo programático do seu edital"
        aria-label="Texto do edital" className={campo} /></label>
    <div className="mt-3 flex flex-wrap items-center gap-2">
      <label className="inline-flex min-h-[44px] cursor-pointer items-center gap-2 rounded-xl border border-violet-300 bg-white px-4 text-sm font-bold text-violet-800 hover:bg-violet-50">
        <Paperclip size={16} strokeWidth={1.8} /> Anexar edital
        <input type="file" className="hidden" aria-label="Anexar edital"
          accept=".pdf,.doc,.docx,.odt,.rtf,.txt,.md,.csv,.html,.htm,.png,.jpg,.jpeg,.webp,image/*"
          onChange={(e) => { setArquivo(e.target.files?.[0] || null); e.target.value = ""; }} />
      </label>
      {arquivo && <span className="min-w-0 break-words text-sm text-slate-600">{arquivo.name}</span>}
      {arquivo && <button type="button" onClick={() => setArquivo(null)}
        className="min-h-[44px] rounded-xl px-3 text-sm font-semibold text-slate-600 underline">Remover anexo</button>}
    </div>
    <p className="mt-2 text-xs leading-5 text-slate-500">
      PDF, Word, ODT, RTF, TXT, HTML ou foto, até 15 MB. O arquivo é lido para mapear e não entra no acervo de questões.
    </p>
    {erro && <p role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-6 text-red-900">{erro}</p>}
    <div className="mt-4 grid gap-2 sm:grid-cols-2">
      <button type="button" disabled={mapeando || !logado} aria-busy={mapeando} onClick={mapear}
        className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800 disabled:opacity-50">
        <Sparkles size={17} strokeWidth={1.8} /> {mapeando ? "Mapeando seu edital…" : "Mapear com IA"}
      </button>
      <button type="button" onClick={onManual}
        className="inline-flex min-h-[48px] items-center justify-center rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-700 hover:bg-slate-50">
        Cadastrar matérias manualmente
      </button>
    </div>

    {previa && <div className="mt-5 border-t border-slate-200 pt-4">
      <h3 className="text-xl font-extrabold tracking-tight text-slate-900">Revise seu edital verticalizado</h3>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Edite, remova ou acrescente. Nada foi salvo ainda
        {concurso?.materias?.length ? " e suas matérias atuais só mudam se você confirmar abaixo." : "."}
      </p>
      {avisos.length > 0 && <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm leading-6 text-amber-900">
        <b>Conferência:</b><ul className="mt-1 list-disc pl-5">{avisos.map((a) => <li key={a}>{a}</li>)}</ul></div>}
      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className={rotulo}>Concurso<input required value={previa.nome}
          onChange={(e) => setPrevia({ ...previa, nome: e.target.value })} className={campo} /></label>
        <label className={rotulo}>Cargo<input value={previa.cargo}
          onChange={(e) => setPrevia({ ...previa, cargo: e.target.value })} className={campo} /></label>
        <label className={rotulo}>Banca<input value={previa.banca}
          onChange={(e) => setPrevia({ ...previa, banca: e.target.value })} className={campo} /></label>
        <label className={rotulo}>Data da prova<input type="date" value={previa.dataProva}
          onChange={(e) => setPrevia({ ...previa, dataProva: e.target.value })} className={campo} /></label>
        <label className={rotulo}>Horas por dia (opcional)<input type="number" min={0} max={24} step={0.5}
          value={previa.horasDia} onChange={(e) => setPrevia({ ...previa, horasDia: e.target.value })}
          placeholder="Sem meta definida" className={campo} /></label>
      </div>
      {previa.blocos.map((bloco, bi) => <fieldset key={bi} className="mt-5 border-t-2 border-violet-200 pt-4">
        <legend className="pr-2 text-sm font-extrabold uppercase tracking-wide text-violet-800">Bloco {bi + 1} · {bloco.materias.length} {bloco.materias.length === 1 ? "matéria" : "matérias"}</legend>
        <label className={rotulo}>Nome do bloco<input value={bloco.nome} className={campo}
          onChange={(e) => { const blocos = [...previa.blocos]; blocos[bi] = { ...bloco, nome: e.target.value }; setPrevia({ ...previa, blocos }); }} /></label>
        {bloco.materias.map((mat, mi) => <div key={mi} className="mt-3 border-l-2 border-slate-200 pl-3 sm:pl-4">
          <div className="flex items-end gap-2">
            <label className={`${rotulo} min-w-0 flex-1`}>Matéria<input value={mat.nome} className={campo}
              onChange={(e) => { const blocos = structuredClone(previa.blocos); blocos[bi].materias[mi].nome = e.target.value; setPrevia({ ...previa, blocos }); }} /></label>
            <button type="button" aria-label={`Remover matéria ${mat.nome || mi + 1}`}
              onClick={() => { const blocos = structuredClone(previa.blocos); blocos[bi].materias.splice(mi, 1); setPrevia({ ...previa, blocos }); }}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-xl border border-slate-200 bg-white text-red-700 hover:bg-red-50"><Trash2 size={17} strokeWidth={1.8} /></button>
          </div>
          <label className={`${rotulo} mt-2`}>Tópicos, um por linha<textarea rows={4} value={mat.topicos} className={campo}
            aria-label={`Tópicos de ${mat.nome || "matéria"}`}
            onChange={(e) => { const blocos = structuredClone(previa.blocos); blocos[bi].materias[mi].topicos = e.target.value; setPrevia({ ...previa, blocos }); }} /></label>
        </div>)}
        <div className="mt-3 flex flex-wrap gap-2">
          <button type="button" className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-violet-300 px-4 text-sm font-bold text-violet-800 hover:bg-violet-50"
            onClick={() => { const blocos = structuredClone(previa.blocos); blocos[bi].materias.push({ nome: "", topicos: "" }); setPrevia({ ...previa, blocos }); }}>
            <Plus size={16} strokeWidth={1.8} /> Adicionar matéria</button>
          <button type="button" className="min-h-[44px] rounded-xl px-3 text-sm font-semibold text-red-700 underline"
            onClick={() => setPrevia({ ...previa, blocos: previa.blocos.filter((_, i) => i !== bi) })}>Remover bloco</button>
        </div>
      </fieldset>)}
      <button type="button" className="mt-3 inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-violet-300 px-4 text-sm font-bold text-violet-800 hover:bg-violet-50"
        onClick={() => setPrevia({ ...previa, blocos: [...previa.blocos, { nome: "", materias: [{ nome: "", topicos: "" }] }] })}>
        <Plus size={16} strokeWidth={1.8} /> Adicionar bloco</button>
      <div className="mt-4 grid gap-2 sm:grid-cols-2">
        <button type="button" onClick={confirmar} disabled={salvando} aria-busy={salvando}
          className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-wait disabled:opacity-60">
          <BookOpenCheck size={17} strokeWidth={1.8} /> {salvando ? "Salvando seu edital…" : "Confirmar e salvar na minha conta"}</button>
        <button type="button" disabled={salvando} onClick={() => setPrevia(null)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-4 text-sm font-bold text-slate-700">
          Descartar prévia</button>
      </div>
    </div>}
  </div>;
}

/** Tela Edital verticalizado: árvore da conta (blocos > matérias >
 *  tópicos). Conta antiga só com matérias mostra as matérias dela,
 *  sem inventar tópico; conta sem cadastro é chamada a importar. */
export function TelaEditalVerticalizado({ concurso, carregando, irImportar, onManual }: Props) {
  const blocos = blocosDoConcurso(concurso);
  const materias = materiasDoConcurso(concurso);
  return <div className="space-y-4">
    <div>
      <h1 className="titulo-tela titulo-conteudo text-2xl font-extrabold tracking-tight text-slate-900">Edital verticalizado</h1>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        {concurso?.nome ? `${concurso.nome}${concurso.cargo ? ` · ${concurso.cargo}` : ""}` : "Matérias e tópicos mapeados do edital da sua conta."}
      </p>
    </div>
    {carregando && blocos.length === 0 && materias.length === 0
    ? <section className={card} role="status" aria-label="carregando seu edital">
        <p className="text-sm font-semibold text-slate-700">Carregando seu edital…</p>
        <p className="mt-1 text-sm leading-6 text-slate-500">Conferindo o concurso salvo na sua conta antes de mostrar as matérias.</p>
        <div className="mt-4 space-y-2" aria-hidden="true">{[0,1,2].map((i) => <div key={i} className="h-9 animate-pulse rounded-xl bg-slate-100" />)}</div>
      </section>
    : blocos.length > 0 ? blocos.map((bloco) => <section key={bloco.nome} className={card} aria-label={bloco.nome}>
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <h2 className="flex min-w-0 items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900"><Layers size={18} strokeWidth={1.8} className="shrink-0 text-violet-700" /> <span className="break-words">{bloco.nome}</span></h2>
        <span className="shrink-0 rounded-full bg-violet-50 px-2.5 py-1 text-xs font-bold text-violet-800">{bloco.materias.length} {bloco.materias.length === 1 ? "matéria" : "matérias"} · {bloco.materias.reduce((s, m) => s + m.topicos.length, 0)} tópicos</span>
      </div>
      <div className="divide-y divide-slate-100">
        {bloco.materias.map((mat) => <div key={mat.nome} className="py-3.5">
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
            <h3 className="min-w-0 break-words text-[15px] font-extrabold text-slate-900">{mat.nome}</h3>
            <span className="shrink-0 text-xs font-semibold tabular-nums text-slate-500">{mat.topicos.length} {mat.topicos.length === 1 ? "tópico" : "tópicos"}</span>
          </div>
          {mat.topicos.length
            ? <ol className="mt-2 grid gap-x-6 gap-y-1.5 sm:grid-cols-2">
                {mat.topicos.map((t, i) => <li key={t} className="flex min-w-0 items-start gap-2 text-sm leading-6 text-slate-700"><span className="mt-0.5 grid h-5 min-w-5 shrink-0 place-items-center rounded-md bg-slate-100 px-1 text-[11px] font-bold tabular-nums text-slate-600">{i + 1}</span><span className="min-w-0 break-words">{t.replace(/^\s*\d+(?:\.\d+)*\.?\s*[-–—:]?\s+/, "")}</span></li>)}</ol>
            : <p className="mt-1 text-sm text-slate-500">Sem tópicos mapeados nesta matéria.</p>}
        </div>)}
      </div>
    </section>)
    : materias.length > 0 ? <section className={card}>
      <h2 className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900"><Layers size={18} strokeWidth={1.8} className="shrink-0 text-violet-700" /> Matérias da sua conta</h2>
      <ol className="mt-2 divide-y divide-slate-100">
        {materias.map((m, i) => <li key={m} className="flex min-h-[44px] items-center gap-2.5 py-2 text-sm leading-6 text-slate-700"><span className="grid h-5 min-w-5 shrink-0 place-items-center rounded-md bg-slate-100 px-1 text-[11px] font-bold tabular-nums text-slate-600">{i + 1}</span><span className="min-w-0 break-words font-semibold">{m}</span></li>)}</ol>
      <p className="mt-3 text-sm leading-6 text-slate-600">Ainda sem tópicos mapeados. Importe seu edital para verticalizar blocos, matérias e tópicos.</p>
      <button type="button" onClick={irImportar}
        className="mt-3 inline-flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 sm:w-auto">
        <FileUp size={16} strokeWidth={1.8} /> Importar meu edital</button>
    </section>
    : <section className={card}>
      <h2 className="text-xl font-extrabold tracking-tight text-slate-900">Nenhum edital mapeado nesta conta</h2>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Importe seu edital para a IA separar blocos, matérias e tópicos, ou cadastre suas matérias manualmente.
        Sem cadastro, nenhum cronograma é gerado.</p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={irImportar}
          className="inline-flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-xl bg-violet-700 px-5 text-sm font-bold text-white hover:bg-violet-800 sm:flex-none">
          <FileUp size={16} strokeWidth={1.8} /> Importe aqui seu edital</button>
        <button type="button" onClick={onManual}
          className="min-h-[48px] flex-1 rounded-xl border border-slate-300 bg-white px-5 text-sm font-bold text-slate-700 sm:flex-none">
          Cadastrar matérias manualmente</button>
      </div>
    </section>}
  </div>;
}
