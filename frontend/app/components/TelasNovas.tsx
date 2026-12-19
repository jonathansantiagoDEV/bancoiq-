"use client";
import { useEffect, useMemo, useState } from "react";
import { rolarParaTopo } from "../lib/rolagem";
import { salvarFlashcardsIa, lerMetricasIa, converterHistoricoIa } from "../lib/flashcardsIa";
import Pie, { OK_COLOR, ERR_COLOR } from "./Pie";
import { CRONOGRAMA, diaVigente, concluidosCronograma, isoLocal, dataCompleta, numeroDiaCronograma } from "../lib/cronograma";
import { dataProvaBR, diasAteProva as diasDoConcurso, rotuloConcurso, type Concurso } from "../lib/concurso";
import { lerMetaDiariaMinutos, fmtMetaDiaria, parseHorasDiaMinutos, metaSemanalHoras, CHAVE_HORAS_VISITANTE } from "../lib/metaDiaria";
import { Target, CalendarDays, Clock3, ListChecks, Play, Plus, Search, BookOpen, Layers, RotateCcw, Check, Sparkles, Trash2, Flag, Flame, FileText, Upload, ChevronLeft, ChevronRight, X, ArrowUpDown } from "lucide-react";

export type TelaNova = "objetivos"|"planejamento"|"sessoes"|"mural"|"estante"|"flashcards"|"vespera"|"revisoes";
type Q = { id:number; subject:string; topic:string; statement:string; correct_option:string|null; explanation:string; legal_basis:string };
type Props = {
  tela: TelaNova; api:string; authToken:string; dono:string;
  urlComAluno:(u:string)=>string;
  stats:any; questions:Q[]; sources:any[]; history:{answered_ids:number[];error_ids:number[]}|null;
  disciplinas:string[];
  ir:(v:string)=>void; revisarQuestoes:(ids:number[],titulo:string)=>void;
  abrirLei:()=>void; abrirMapas:()=>void; importar:()=>void;
  estudarDisciplina?:(d:string)=>void;
  /** Fonte única do próximo bloco/matéria do dia. A page já calcula
      disciplinaDoDia (para o cronômetro) mas ainda não passa aqui:
      quando passar, Planejamento usa isto em vez da grade local. */
  proximoBloco?: { disciplina:string; minutos?:number; motivo?:string } | string;
  disciplinaDoDia?: string;
  concurso?: Concurso | null;
};
const card = "min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-[18px]";
const titulo = "titulo-conteudo text-[24px] font-extrabold tracking-tight text-slate-900 sm:text-[28px]";
const sub = "mt-1 text-sm leading-6 text-slate-500";
function useLocal<T>(chave:string, inicial:T){
  const [valor,setValor] = useState<T>(()=>{ try{ const v=typeof window!=="undefined"?localStorage.getItem(chave):null; return v?JSON.parse(v):inicial; }catch{ return inicial; } });
  useEffect(()=>{ const ler=()=>{ try{ const v=localStorage.getItem(chave); setValor(v?JSON.parse(v):inicial); }catch{ setValor(inicial); } };
    ler();
    const aoMudar=(e:Event)=>{ const d=(e as CustomEvent).detail;
      if(e.type==="storage" && (e as StorageEvent).key!==chave) return;
      if(e.type!=="storage" && d?.chave && d.chave!==chave) return; ler(); };
    window.addEventListener("storage",aoMudar);
    window.addEventListener("bancoiq:sessoes-log",aoMudar);
    window.addEventListener("bancoiq:estado-sincronizado",aoMudar);
    return ()=>{ window.removeEventListener("storage",aoMudar);
      window.removeEventListener("bancoiq:sessoes-log",aoMudar);
      window.removeEventListener("bancoiq:estado-sincronizado",aoMudar); }; },[chave]);
  const salvar = (v:T|((a:T)=>T)) => setValor(prev=>{ const n = typeof v==="function" ? (v as any)(prev) : v;
    try{ localStorage.setItem(chave, JSON.stringify(n)); }catch{} return n; });
  return [valor,salvar] as const;
}
const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;
/** Percentual único em todas as telas: abaixo de 1% é sempre "<1%"
 *  (nunca "0,5%" num lugar e "1%" em outro para o mesmo valor);
 *  de 1% para cima, inteiro arredondado. */
const fmtPct = (v: number) => !Number.isFinite(v) || v <= 0 ? "0%"
  : v < 1 ? "<1%" : `${Math.round(v)}%`;
/** Só a primeira letra maiúscula (pt-BR: "17 de dezembro de 2026",
 *  nunca "17 de Dezembro De 2026" do capitalize palavra a palavra). */
const maiusculaInicial = (v: string) => v ? v.charAt(0).toUpperCase() + v.slice(1) : v;
const isoDia = (d: Date) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const nomeArquivoLimpo = (nome: string) => {
  const semExt = (nome || "Arquivo importado").replace(/\.[a-z0-9]{2,5}$/i, "");
  const limpo = semExt
    .replace(/\b(gemini|chatgpt|generated|download|copy|copia|final|v\d+)\b/gi, " ")
    .replace(/\b[0-9a-f]{12,}\b/gi, " ")
    .replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "Arquivo importado";
};
const rotuloAssunto = (v: string) =>
  /não classificado|a classificar|sem classifica/i.test(v || "") ? "Assuntos a classificar" : v;
function Kpi({ rotulo, valor, dica }: { rotulo: string; valor: string | number | null; dica?: string }) {
  const vazio = valor === null || valor === undefined
    || (typeof valor === "string" && /^(sem dados|sem respostas|sem registro|carregando)$/i.test(valor.trim()));
  const longo = typeof valor === "string" && valor.length > 7;
  return <div className={card}>
    <div className="break-words text-xs font-semibold uppercase tracking-wider text-slate-500">{rotulo}</div>
    <div className={`mt-1.5 break-words font-extrabold tabular-nums ${longo && !vazio ? "text-xl leading-7 sm:text-2xl" : "text-2xl sm:text-3xl"} ${vazio ? "text-slate-300" : "text-slate-900"}`}>{vazio ? "—" : valor}</div>
    {(vazio || dica) && <div className="mt-1 text-xs leading-5 text-slate-500">{dica || "Sem dados ainda — aparece com a prática."}</div>}
  </div>;
}
function Calendario({ selecionado, onSelecionar, contagens = {}, destaque, legenda }:
  { selecionado: string; onSelecionar: (iso: string) => void;
    contagens?: Record<string, number>; destaque?: string; legenda?: string }) {
  const base = selecionado ? new Date(selecionado + "T12:00:00") : new Date();
  const [cursor, setCursor] = useState(() => new Date(base.getFullYear(), base.getMonth(), 1));
  const ano = cursor.getFullYear(), mes = cursor.getMonth();
  const primeiro = new Date(ano, mes, 1).getDay(), totalDias = new Date(ano, mes + 1, 0).getDate();
  const hoje = isoDia(new Date());
  const mover = (n: number) => setCursor(c => new Date(c.getFullYear(), c.getMonth() + n, 1));
  return <div>
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-2 font-bold text-slate-900">
        <CalendarDays size={18} className="shrink-0 text-violet-700" />
        <span>{maiusculaInicial(cursor.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }))}</span>
      </div>
      <div className="flex items-center gap-1">
        <button onClick={() => mover(-1)} aria-label="Mês anterior" className="grid h-8 w-8 place-items-center rounded-full border border-slate-300 text-slate-700 hover:bg-violet-50"><ChevronLeft size={16} /></button>
        <button onClick={() => { const h = new Date(); setCursor(new Date(h.getFullYear(), h.getMonth(), 1)); onSelecionar(hoje); }}
          className="rounded-full border border-slate-300 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">Hoje</button>
        <button onClick={() => mover(1)} aria-label="Próximo mês" className="grid h-8 w-8 place-items-center rounded-full border border-slate-300 text-slate-700 hover:bg-violet-50"><ChevronRight size={16} /></button>
      </div>
    </div>
    <div className="mt-3 grid grid-cols-7 gap-1 text-center text-xs">
      {["D","S","T","Q","Q","S","S"].map((d,i) => <div key={i} className="py-1 font-bold text-slate-400">{d}</div>)}
      {Array.from({ length: primeiro }).map((_,i) => <div key={`v${i}`} />)}
      {Array.from({ length: totalDias }).map((_,i) => {
        const iso = isoDia(new Date(ano, mes, i + 1));
        const n = contagens[iso] ?? 0;
        return <button key={iso} onClick={() => onSelecionar(iso)} aria-pressed={selecionado === iso}
          aria-label={`${i+1} de ${cursor.toLocaleDateString("pt-BR",{month:"long"})}${n ? `, ${n} ${plural(n,"item","itens")}` : ""}${iso === destaque ? ", dia da prova" : ""}`}
          className={`relative rounded-full py-1.5 font-medium transition ${selecionado === iso ? "bg-violet-700 font-bold text-white" : iso === hoje ? "bg-violet-100 font-bold text-violet-900" : iso === destaque ? "bg-red-100 font-bold text-red-800" : "text-slate-700 hover:bg-violet-50"}`}>
          {i + 1}
          {n > 0 && <span className={`absolute bottom-0.5 left-1/2 h-1 w-1 -translate-x-1/2 rounded-full ${selecionado === iso ? "bg-white" : "bg-violet-600"}`} />}
        </button>;
      })}
    </div>
    {legenda && <p className="mt-2.5 text-xs leading-5 text-slate-500">{legenda}</p>}
  </div>;
}
const diasAteProva = (c?: Concurso | null) => diasDoConcurso(c ?? null);

export default function TelasNovas(p:Props){
  const [revisao,setRevisao] = useState<any>(null);
  const [simulados,setSimulados] = useState<any[]|null>(null);
  const [topicosCockpit,setTopicosCockpit] = useState<any>(null);
  useEffect(()=>{
    const h = p.authToken ? {Authorization:`Bearer ${p.authToken}`} : undefined;
    fetch(p.urlComAluno(`${p.api}/revisao/hoje`),{headers:h}).then(r=>r.ok?r.json():null).then(setRevisao).catch(()=>{});
    fetch(p.urlComAluno(`${p.api}/simulados/historico`),{headers:h}).then(r=>r.ok?r.json():null)
      .then(d=>setSimulados(d?.simulados??[])).catch(()=>setSimulados([]));
    // Objetivos usa a MESMA fonte da tela Disciplinas (/cockpit/topicos):
    // total = tópicos classificados, sem o balde "a classificar". Contar
    // pares disciplina|tópico crus da lista de questões inflava o total
    // (259 x 232 na auditoria de 2026-12-19).
    if(p.tela==="objetivos")
      fetch(p.urlComAluno(`${p.api}/cockpit/topicos`),{headers:h}).then(r=>r.ok?r.json():null)
        .then(d=>setTopicosCockpit(d??false)).catch(()=>setTopicosCockpit(false));
  },[p.api,p.authToken,p.tela]); // eslint-disable-line
  const dias = diasAteProva(p.concurso);
  const tentativas = p.stats?.attempts ?? 0;
  const acerto = tentativas ? Math.round((p.stats.correct/tentativas)*100) : null;
  const ehClassificado = (q:Q)=>!/não classificado|a classificar|sem classifica/i.test(q.subject||"")
    && !/não classificado|a classificar|sem classifica/i.test(q.topic||"");
  const topicosLocal = useMemo(()=>new Set(p.questions.filter(ehClassificado)
    .map(q=>`${q.subject}|${q.topic}`)).size,[p.questions]); // eslint-disable-line
  const topicosPraticadosLocal = useMemo(()=>{
    const ids = new Set(p.history?.answered_ids??[]);
    return new Set(p.questions.filter(q=>ids.has(q.id)&&ehClassificado(q))
      .map(q=>`${q.subject}|${q.topic}`)).size;
  },[p.questions,p.history]); // eslint-disable-line
  // Enquanto a fonte oficial não responde, NÃO mostrar a contagem local
  // transitória com o rótulo de "mesmo total de Disciplinas" (auditoria
  // ao vivo v17.16g viu 3/204 por segundos antes de virar 3/190).
  // null = conferindo; a reserva local só entra se a chamada falhar.
  const topicos = typeof topicosCockpit?.resumo?.total_topicos==="number"
    ? topicosCockpit.resumo.total_topicos
    : topicosCockpit===false ? topicosLocal : null;
  const topicosPraticados = Array.isArray(topicosCockpit?.topicos)
    ? topicosCockpit.topicos.filter((t:any)=>!t.a_classificar&&(t.respondidas??0)>0).length
    : topicosCockpit===false ? topicosPraticadosLocal : null;
  const ultimoSimulado = simulados?.find((s:any)=>s.status!=="em_andamento") ?? simulados?.[0];

  if(p.tela==="objetivos") return <Objetivos {...p} dias={dias} tentativas={tentativas} acerto={acerto}
    topicos={topicos} topicosPraticados={topicosPraticados} ultimoSimulado={ultimoSimulado} revisao={revisao}/>;

  if(p.tela==="planejamento") return <Planejamento {...p} dias={dias}/>;
  if(p.tela==="sessoes") return <Sessoes {...p} acerto={acerto}/>;
  if(p.tela==="mural") return <Mural dono={p.dono} authToken={p.authToken} concurso={p.concurso}/>;
  if(p.tela==="estante") return <Estante {...p}/>;
  if(p.tela==="flashcards") return <Flashcards {...p}/>;
  if(p.tela==="vespera") return <Vespera {...p} dias={dias}/>;
  return <Revisoes {...p} revisao={revisao}/>;
}

function Objetivos(p:Props & {dias:number;tentativas:number;acerto:number|null;topicos:number|null;
  topicosPraticados:number|null;ultimoSimulado:any;revisao:any}){
  const [extras,setExtras] = useLocal<{id:number;texto:string;feito:boolean}[]>(
    `bancoiq_objetivos_${p.dono}`,[]);
  const [novoAberto,setNovoAberto] = useState(false);
  const [confirmandoExcluir,setConfirmandoExcluir] = useState<number|null>(null);
  const [objetivoExcluido,setObjetivoExcluido] = useState<{id:number;texto:string;feito:boolean}|null>(null);
  const semanasInteiras = Math.floor(p.dias/7), diasResto = p.dias%7;
  const porDisciplina = useMemo(()=>{
    const resp = new Set(p.history?.answered_ids??[]), errs = new Set(p.history?.error_ids??[]);
    const mapa = new Map<string,{disciplina:string;total:number;respondidas:number;erros:number}>();
    p.questions.forEach(q=>{ const d=rotuloAssunto(q.subject);
      const m=mapa.get(d)??{disciplina:d,total:0,respondidas:0,erros:0};
      m.total++; if(resp.has(q.id)) m.respondidas++; if(errs.has(q.id)) m.erros++; mapa.set(d,m); });
    return [...mapa.values()].sort((a,b)=>b.erros-a.erros||b.total-a.total);
  },[p.questions,p.history]);
  const revisarAgora = ()=>{ const ids=p.history?.error_ids??[];
    if(ids.length) p.revisarQuestoes(ids,"Revisão de hoje — seus erros"); else p.ir("revisoes"); };
  const [texto,setTexto] = useState("");
  const [coberturaToda,setCoberturaToda] = useState(false);
  const cobertura = p.topicos && p.topicosPraticados!==null ? p.topicosPraticados/p.topicos*100 : 0;
  const metaDiaMin = lerMetaDiariaMinutos(!!p.authToken);
  const coberturaTxt = fmtPct(cobertura);
  const R=54, C=2*Math.PI*R;
  const metricas:[string,string,string][] = [
    ["Tentativas respondidas", String(p.tentativas), p.tentativas?"contando repetições":"nenhuma ainda — comece pela fila de hoje"],
    ["Taxa de acerto", p.acerto!==null?`${p.acerto}%`:"sem respostas", p.acerto!==null?"sobre as tentativas":"nasce da primeira questão"],
    ["Tópicos praticados", p.topicos===null?"conferindo…":p.topicos?`${p.topicosPraticados}/${p.topicos}`:"0/0", p.topicos===null?"conferindo o total classificado na mesma fonte da tela Disciplinas":p.topicos?`${coberturaTxt} dos tópicos classificados do acervo — mesmo total da tela Disciplinas; os a classificar ficam fora`:"acervo ainda sem tópicos classificados"],
    ["Último simulado", p.ultimoSimulado?.nota!=null?`${p.ultimoSimulado.nota}/100`:p.ultimoSimulado?"em andamento":"nenhum",
      p.ultimoSimulado?"meta 80+/100":"faça o primeiro para ter termômetro"],
  ];
  const adicionar = ()=>{ const t=texto.trim(); if(!t) return;
    setExtras(x=>[...x,{id:Date.now(),texto:t,feito:false}]); setTexto(""); setNovoAberto(false); };
  return <div className="space-y-3.5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className={titulo}>Objetivos</h1>
      <p className={sub}>Seu alvo, com números reais do seu estudo. Sem dado, sem invenção.</p></div>
      <button onClick={()=>setNovoAberto(v=>!v)} aria-expanded={novoAberto}
        className="inline-flex items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-violet-800">
        <Plus size={17}/> Novo objetivo</button>
    </div>
    {novoAberto && <form className={`${card} flex flex-wrap items-center gap-2.5`}
      onSubmit={e=>{e.preventDefault();adicionar();}}>
      <input autoFocus value={texto} onChange={e=>setTexto(e.target.value)} maxLength={120}
        placeholder="Ex.: fechar Direito Administrativo até domingo"
        aria-label="Texto do novo objetivo"
        className="min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"/>
      <button type="submit" disabled={!texto.trim()}
        className="rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Adicionar</button>
      <button type="button" onClick={()=>setNovoAberto(false)}
        className="rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
    </form>}
    {/* card principal no padrão da referência: superfície escura/clara
        com acento lateral, número grande solto, anel separado e
        métricas alinhadas à direita — sem laje roxa saturada */}
    <div className="relative overflow-hidden rounded-2xl bg-white p-5 shadow-sm sm:p-6">
      <span aria-hidden className="absolute inset-y-0 left-0 w-1.5 bg-violet-600"/>
      <div className="flex flex-wrap items-center gap-x-8 gap-y-5 pl-2">
        <div className="min-w-0 flex-1 basis-60">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-violet-700">
            <Target size={16} className="shrink-0"/> Objetivo principal</div>
          <div className="mt-2 text-[24px] font-extrabold leading-tight text-slate-900 sm:text-[27px]">
            {p.concurso ? rotuloConcurso(p.concurso) : "Modo explorar · acervo DPE-PB"}</div>
          <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-600">
            {p.concurso?.dataProva ? (p.concurso.preset==="dpe-pb"
              ? `Prova prevista para ${dataProvaBR(p.concurso)} (cronograma do edital, sem confirmação oficial da banca)`
              : `Prova em ${dataProvaBR(p.concurso)}`) : p.concurso ? "Data da prova a definir" : "Sem concurso definido: o acervo e a grade são os da DPE-PB"}{p.concurso?.banca ? `, banca ${p.concurso.banca}` : ""}. Meta: constância diária até lá.</p>
          {p.disciplinaDoDia && <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-600">Matéria de hoje: <b>{p.disciplinaDoDia}</b> — a mesma de Hoje, do Planejamento e do cronômetro.</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <button onClick={()=>p.ir("painel")}
              className="rounded-full bg-violet-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-violet-800">
              Ver a fila de hoje</button>
            <button onClick={()=>p.ir("simulado")}
              className="rounded-full border border-slate-300 bg-white px-4 py-2 text-sm font-bold text-slate-800 transition hover:border-violet-300 hover:bg-violet-50">
              Fazer simulado</button>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-5">
          {p.concurso?.dataProva ? <div className="text-center">
            <div className="text-[56px] font-extrabold leading-none tabular-nums text-slate-900">{p.dias}</div>
            <div className="mt-1.5 text-xs font-semibold text-slate-500">
              {p.dias===1?"dia até a prova":"dias até a prova"}<br/>{semanasInteiras} {plural(semanasInteiras,"semana","semanas")}{diasResto?` e ${diasResto} ${plural(diasResto,"dia","dias")}`:""}</div>
          </div> : <div className="max-w-[180px] text-center">
            <div className="text-[22px] font-extrabold leading-tight text-slate-900">Sem data definida</div>
            <div className="mt-1.5 text-xs font-semibold leading-5 text-slate-500">configure a data da prova e a contagem aparece aqui</div>
          </div>}
          <div className="text-center">
            <div className="relative h-[104px] w-[104px]">
              <svg viewBox="0 0 132 132" className="h-full w-full -rotate-90" aria-hidden>
                <circle cx="66" cy="66" r={R} fill="none" stroke="rgba(139,92,246,.18)" strokeWidth="11"/>
                <circle cx="66" cy="66" r={R} fill="none" stroke="#7c3aed" strokeWidth="11"
                  strokeLinecap="round" strokeDasharray={C}
                  strokeDashoffset={C*(1-Math.min(100,cobertura)/100)}/>
              </svg>
              <div className="absolute inset-0 flex items-center justify-center">
                <span className="text-[22px] font-extrabold tabular-nums text-slate-900">{coberturaTxt}</span>
              </div>
            </div>
            <div className="mt-1.5 text-xs font-semibold text-slate-500">tópicos praticados</div>
          </div>
        </div>
        <dl className="grid min-w-0 flex-1 basis-64 grid-cols-2 gap-x-6 gap-y-4">
          {metricas.map(([r,v,d])=><div key={r} className="min-w-0">
            <dt className="break-words text-xs font-semibold uppercase tracking-wider text-slate-500">{r}</dt>
            <dd className={`mt-0.5 break-words font-extrabold tabular-nums text-slate-900 ${v.length > 7 ? "text-xl leading-6" : "text-[26px] leading-none"}`}>{v}</dd>
            <dd className="mt-1 text-xs text-slate-500">{d}</dd></div>)}
        </dl>
      </div>
    </div>
    <div className="grid items-start gap-3 lg:grid-cols-2">
      <div className={card}><div className="text-base font-bold text-slate-900">Próximo passo</div>
        <p className="mt-1.5 text-sm leading-6 text-slate-600">{!p.revisao
          ? "Carregando sua fila de revisão…"
          : (p.revisao.vencidas??0)>0
          ? `Você tem ${p.revisao.vencidas} ${plural(p.revisao.vencidas,"revisão vencida","revisões vencidas")}. Revisão antes de matéria nova.`
          : "Sem revisão vencida. Siga a fila de hoje e feche com a lista de erros."}</p>
        <button onClick={()=>(p.revisao?.vencidas??0)>0?revisarAgora():p.ir("painel")}
          className="mt-3 rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">
          {(p.revisao?.vencidas??0)>0?"Revisar agora":"Abrir a fila de hoje"}</button></div>
      <div className={card}><div className="text-base font-bold text-slate-900">Meus objetivos</div>
        {extras.length===0
          ? <><p className="mt-1.5 text-sm leading-6 text-slate-600">
              Nenhum objetivo extra ainda. Toque numa meta curta para
              começar, ou use <b>Novo objetivo</b>.</p>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {["Revisar os erros de hoje","30 min de Português","Fechar 1 bloco de 50 min","Lista de erros por lei e artigo"].map(t=>
                <button key={t} onClick={()=>setExtras(x=>[...x,{id:Date.now()+Math.random(),texto:t,feito:false}])}
                  className="rounded-full border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100">
                  + {t}</button>)}
            </div></>
          : <ul className="mt-2 space-y-1.5">{extras.map(o=><li key={o.id}
              className="flex items-center gap-2.5 rounded-xl bg-slate-50 px-3 py-2.5">
              <button onClick={()=>setExtras(xs=>xs.map(x=>x.id===o.id?{...x,feito:!x.feito}:x))}
                aria-label={o.feito?"Desmarcar objetivo":"Marcar objetivo como feito"}
                className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border ${o.feito?"border-emerald-600 bg-emerald-600 text-white":"border-slate-300 text-transparent"}`}>
                <Check size={14}/></button>
              <span className={`min-w-0 flex-1 text-sm font-medium ${o.feito?"text-slate-400 line-through":"text-slate-800"}`}>{o.texto}</span>
              {confirmandoExcluir===o.id
                ? <span className="flex shrink-0 items-center gap-1 text-xs font-bold">
                    <span className="text-red-700">Excluir?</span>
                    <button onClick={()=>{setObjetivoExcluido(o);setConfirmandoExcluir(null);
                        setExtras(xs=>xs.filter(x=>x.id!==o.id));}}
                      className="rounded-full bg-red-600 px-2.5 py-1.5 text-white">Sim</button>
                    <button onClick={()=>setConfirmandoExcluir(null)}
                      className="rounded-full border border-slate-300 bg-white px-2.5 py-1.5 text-slate-700">Não</button></span>
                : <button onClick={()=>setConfirmandoExcluir(o.id)}
                    aria-label="Excluir objetivo" className="shrink-0 rounded-full p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600">
                    <Trash2 size={16}/></button>}</li>)}</ul>}
        {objetivoExcluido && <p role="status" className="mt-2.5 flex flex-wrap items-center gap-2 text-sm text-slate-600">
          Objetivo excluído.
          <button onClick={()=>{setExtras(xs=>[...xs,objetivoExcluido]);setObjetivoExcluido(null);}}
            className="font-bold text-violet-700 underline">Desfazer</button></p>}
      </div>
    </div>
    <div className="grid items-start gap-3 lg:grid-cols-3">
      <div className={card}><div className="text-base font-bold text-slate-900">Onde atacar primeiro</div>
        {porDisciplina.some(d=>d.erros>0)
          ? <ul className="mt-2.5 space-y-2">{porDisciplina.filter(d=>d.erros>0).slice(0,5).map(d=>
              <li key={d.disciplina} className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0 break-words font-medium text-slate-800">{d.disciplina}</span>
                <span className="shrink-0 rounded-full bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700">{d.erros} {plural(d.erros,"erro","erros")}</span></li>)}</ul>
          : <p className="mt-1.5 text-sm leading-6 text-slate-600">Nenhum erro registrado por disciplina ainda. Responda questões e este ranking nasce dos seus erros reais.</p>}
        <button onClick={revisarAgora} className="mt-3 rounded-full border border-violet-200 px-4 py-2 text-sm font-bold text-violet-700 hover:bg-violet-50">
          {(p.history?.error_ids?.length??0)>0?"Refazer meus erros":"Ver revisões"}</button></div>
      <div className={card}><div className="text-base font-bold text-slate-900">Cobertura do acervo</div>
        {porDisciplina.length
          ? <><ul className="mt-2.5 space-y-2.5">{[...porDisciplina].sort((a,b)=>b.total-a.total).slice(0,coberturaToda?undefined:5).map(d=>{
              const clicavel = !!p.estudarDisciplina && d.disciplina!=="Assuntos a classificar";
              const conteudo = <><div className="flex justify-between gap-2 text-xs">
                <span className="min-w-0 break-words font-semibold text-slate-700">{d.disciplina}</span>
                <span className="shrink-0 tabular-nums text-slate-500">{d.respondidas}/{d.total}</span></div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full bg-violet-600" style={{width:`${d.total?d.respondidas/d.total*100:0}%`,minWidth:d.respondidas>0?5:0}}/></div></>;
              return <li key={d.disciplina}>{clicavel
                ? <button onClick={()=>p.estudarDisciplina!(d.disciplina)} title={`Estudar ${d.disciplina}`}
                    className="block w-full rounded-lg px-1 py-0.5 text-left transition hover:bg-violet-50">{conteudo}</button>
                : conteudo}</li>; })}</ul>
            {porDisciplina.length>5 && <button onClick={()=>setCoberturaToda(v=>!v)} aria-expanded={coberturaToda}
              className="mt-2.5 text-xs font-bold text-violet-700 underline">
              {coberturaToda?"Mostrar menos":`Ver todas as ${porDisciplina.length} disciplinas`}</button>}</>
          : <p className="mt-1.5 text-sm leading-6 text-slate-600">Acervo vazio por aqui: importe um PDF ou abra Resolver para carregar as questões do edital.</p>}
        <p className="mt-2.5 text-xs text-slate-500">{p.questions.length} {plural(p.questions.length,"questão","questões")} no acervo · contagem por questão distinta.</p></div>
      <div className={card}><div className="text-base font-bold text-slate-900">Tempo que resta</div>
        <ul className="mt-2.5 space-y-2 text-sm leading-6 text-slate-700">
          {p.concurso?.dataProva ? <>
          <li><b>{p.dias} {plural(p.dias,"dia","dias")}</b> até {dataProvaBR(p.concurso ?? null)} ({semanasInteiras} {plural(semanasInteiras,"semana","semanas")}{diasResto?` e ${diasResto} ${plural(diasResto,"dia","dias")}`:""}).</li>
          {metaDiaMin > 0
            ? <li>Nas suas {fmtMetaDiaria(metaDiaMin)} por dia: até <b>{(p.dias*metaDiaMin/60).toFixed(1).replace(".",",")}h</b> de estudo líquido.</li>
            : <li><b>Sem meta diária definida</b> — sem estimativa de horas inventada.</li>}</>
          : <li>Data da prova ainda não configurada — sem contagem inventada. Defina a data da prova para ver dias e horas restantes.</li>}
          <li>Planejamento em blocos de 50 min + 10 de descanso{metaDiaMin > 0 ? `, dentro da sua meta de ${fmtMetaDiaria(metaDiaMin)} por dia` : ", no seu ritmo"}.</li>
        </ul>
        <button onClick={()=>p.ir("planejamento")} className="mt-3 rounded-full border border-violet-200 px-4 py-2 text-sm font-bold text-violet-700 hover:bg-violet-50">Ajustar o planejamento</button></div>
    </div>
  </div>;
}


function Planejamento(p:Props & {dias:number}){
  const [formato,setFormato] = useLocal<"ciclo"|"semana"|"dia">(`bancoiq_plano_formato_${p.dono}`,"ciclo");
  const [feitos,setFeitos] = useLocal<number[]>(`bancoiq_plano_feitos_${p.dono}`,[]);
  const logado = !!p.authToken;
  // Conta logada mantém o padrão dela (3h x 6 dias); visitante novo
  // nasce SEM meta (0) — nada de 18h/6 dias inventados.
  const [metas,setMetas] = useLocal(`bancoiq_plano_metas_${p.dono}`,
    logado ? {horas:18,dias:6,questoes:200,reservarRevisoes:true,portuguesDiario:true}
           : {horas:0,dias:0,questoes:0,reservarRevisoes:true,portuguesDiario:true});
  const [metaDiaMin,setMetaDiaMin] = useState(()=>lerMetaDiariaMinutos(logado));
  const [horasDiaTexto,setHorasDiaTexto] = useState(()=>{ try{ return localStorage.getItem(CHAVE_HORAS_VISITANTE) || ""; }catch{ return ""; } });
  // Meta semanal = meta diária da própria pessoa x dias escolhidos.
  // Sem meta diária ou sem dias: sem meta semanal definida (0), mesmo
  // que um padrão antigo tenha ficado salvo neste aparelho.
  const diasSalvos = (metas as any).dias;
  const diasEstudo = Math.min(7,Math.max(0,Math.round(
    typeof diasSalvos === "number" ? diasSalvos
    : metaDiaMin > 0 && (metas as any).horas ? ((metas as any).horas*60)/metaDiaMin
    : logado ? 6 : 0)));
  const metaHoras = metaSemanalHoras(metaDiaMin, diasEstudo);
  const fmtHorasSemana = (h:number)=>Number.isInteger(h) ? `${h}h` : `${h.toFixed(1).replace(".",",")}h`;
  const comQuestoes = new Set(p.questions.map(q=>q.subject));
  const blocos = p.disciplinas.filter(d=>!/não classificado|a classificar/i.test(d)
    && (p.questions.length===0 || comQuestoes.has(d) || d===p.disciplinaDoDia));
  const estudar = (d:string)=>{ if(p.estudarDisciplina) p.estudarDisciplina(d); else p.ir("resolver"); };
  // semana atual (segunda a domingo) e progresso real
  const hojeD = new Date(); const seg = new Date(hojeD); seg.setDate(hojeD.getDate()-((hojeD.getDay()+6)%7));
  const chaveSemana = isoDia(seg);
  const [logSessoes] = useLocal<Record<string,number>>(`bancoiq_sessoes_log_${p.dono}`,{});
  const minutosSemana = Object.entries(logSessoes).filter(([d])=>d>=chaveSemana&&d<=isoDia(hojeD)).reduce((n,[,v])=>n+(Number(v)||0),0);
  const [baseSemana,setBaseSemana] = useLocal<{semana:string;tentativas:number}|null>(`bancoiq_plano_base_${p.dono}`,null);
  useEffect(()=>{ if(p.stats && (!baseSemana || baseSemana.semana!==chaveSemana))
    setBaseSemana({semana:chaveSemana,tentativas:p.stats.attempts??0}); },[p.stats,chaveSemana]); // eslint-disable-line
  const questoesSemana = baseSemana?.semana===chaveSemana && p.stats
    ? Math.max(0,(p.stats.attempts??0)-baseSemana.tentativas) : 0;
  // Mesma sequência seg→dom da disciplinaDoDia da page (fonte única
  // ideal é a prop proximoBloco/disciplinaDoDia, ainda não passada).
  // Grade = semana real do cronograma oficial (principal de cada dia).
  const _seg = new Date(hojeD); _seg.setDate(hojeD.getDate()-((hojeD.getDay()+6)%7));
  const ehDpe = p.concurso?.preset==="dpe-pb";
  const gradePadrao = Array.from({length:7},(_,i)=>{ const d=new Date(_seg); d.setDate(_seg.getDate()+i);
    if(ehDpe){ const r=CRONOGRAMA.find(x=>x.data===isoLocal(d));
      return r?.disciplinaPrincipal || r?.principal.split(" — ")[0] || "Revisão"; }
    const ms=(p.concurso?.materias||[]).filter(Boolean);
    return ms.length ? ms[i % ms.length] : (blocos[i % Math.max(1,blocos.length)] || "Revisão"); });
  const [grade,setGrade] = useLocal<string[]>(`bancoiq_plano_grade_${p.dono}`,gradePadrao);
  const diasSemana = ["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"];
  const hojeIdx = (hojeD.getDay()+6)%7;
  const formatos = [
    ["ciclo","Ciclo de estudos","Fila de blocos que gira: terminou um, entra o próximo, sem depender do relógio.","Se um dia rende menos, a fila espera — nada atrasa no papel."],
    ["semana","Metas da semana","Você define horas e questões da semana e distribui como der.","Liberdade total, mas exige conferir o placar toda semana."],
    ["dia","Grade por dia",ehDpe?"Cronograma oficial dia a dia (76 dias): principal, manutenção e Português de cada data.":"Uma matéria principal para cada dia da semana, girando as disciplinas do seu edital.",ehDpe?"Dia perdido empurra para hoje, sem dobrar a carga.":"Você troca a matéria de qualquer dia e fica salvo."],
  ] as const;
  const barra = (valor:number,meta:number)=>meta>0?Math.min(100,valor/meta*100):0;
  const barraTxt = (valor:number,meta:number)=>fmtPct(barra(valor,meta));
  const _vigente = ehDpe ? diaVigente(isoLocal(), concluidosCronograma(p.dono)) : null;
  // FONTE ÚNICA: a matéria de hoje vem da page (disciplinaDoDia), a
  // mesma de Hoje/Objetivos/cronômetro. Grade local é só reserva.
  const disciplinaHoje = p.disciplinaDoDia || _vigente?.disciplinaPrincipal || gradePadrao[hojeIdx];
  const ordemCiclo = [...new Set([disciplinaHoje,...grade.slice(hojeIdx),...grade.slice(0,hojeIdx),...blocos])]
    .filter(d=>d===disciplinaHoje||blocos.length===0||blocos.includes(d));
  const [feitosNomes,setFeitosNomes] = useLocal<string[]>(`bancoiq_plano_feitos_nomes_${p.dono}`,[]);
  useEffect(()=>{ // migra feitos antigos (por indice) para nomes, uma vez
    if(feitos.length&&!feitosNomes.length&&blocos.length){
      setFeitosNomes(feitos.map(i=>blocos[i]).filter(Boolean)); setFeitos([]); }
  },[feitos,feitosNomes.length,blocos.length]); // eslint-disable-line
  const atualNome = ordemCiclo.find(d=>!feitosNomes.includes(d)) ?? null;
  const feitosNaVolta = ordemCiclo.filter(d=>feitosNomes.includes(d)).length;
  const alternarFeito = (d:string)=>setFeitosNomes(f=>f.includes(d)?f.filter(x=>x!==d):[...f,d]);
  // Quem publica o próximo bloco é a page (fonte única); o Planejamento
  // só consome disciplinaDoDia — publicar daqui criava a divergência.
  // Peso real do bloco: questoes e erros da disciplina no seu banco.
  const pesoCache = new Map<string,{questoes:number;erros:number;pct:number;minutos:number}>();
  const pesoDe = (d:string)=>{
    const cache = pesoCache.get(d); if(cache) return cache;
    const qs = p.questions.filter(q=>q.subject===d);
    const errosIds = new Set(p.history?.error_ids??[]);
    const erros = qs.filter(q=>errosIds.has(q.id)).length;
    const pct = p.questions.length ? Math.round(qs.length/p.questions.length*100) : 0;
    const minutos = qs.length===0 ? 30 : pct>=18||erros>=8 ? 60 : pct>=8||erros>=3 ? 50 : 40;
    const peso = { questoes:qs.length, erros, pct, minutos };
    pesoCache.set(d,peso); return peso;
  };
  // Fonte única da duração do bloco principal: aviso, cartão, grade e
  // total da volta leem daqui (antes: aviso 75, cartão 50, total 50).
  const minutosPrincipal = metaDiaMin===180 ? 75 : pesoDe(disciplinaHoje).minutos;
  const minutosBloco = (d:string)=> d===disciplinaHoje ? minutosPrincipal : pesoDe(d).minutos;
  return <div className="space-y-4">
    <div><h1 className={titulo}>Planejamento</h1><p className={sub}>Hoje é <b>{dataCompleta(isoLocal())}</b>{_vigente?<> · dia do cronograma: <b>{dataCompleta(_vigente.data)}</b> (dia {numeroDiaCronograma(_vigente.data)} de 76{_vigente.data!==isoLocal()?", empurrado":""})</>:""}. Escolha o formato — cada um mostra sua tela própria.{p.concurso?.dataProva?<> {p.dias===1?"Falta 1 dia":`Faltam ${p.dias} dias`} para a prova{metaDiaMin>0?`, nas suas ${fmtMetaDiaria(metaDiaMin)} por dia`:" · sem meta diária definida"}.</>:" Configure a data da prova para ver a contagem."}</p></div>
    <div className="grid gap-3 md:grid-cols-3" role="tablist" aria-label="Formato do planejamento">{formatos.map(([id,nome,pro,contra])=>
      <button key={id} role="tab" aria-selected={formato===id} onClick={()=>setFormato(id)}
        className={`rounded-2xl border-2 p-4 text-left shadow-sm transition hover:-translate-y-0.5 ${formato===id?"border-violet-700 bg-violet-700 text-white":"border-slate-300 bg-white hover:border-violet-400 hover:bg-violet-50"}`}>
        <div className="flex items-center justify-between font-bold">{nome}{formato===id&&<Check size={18}/>}</div>
        <p className={`mt-2 text-sm leading-6 ${formato===id?"text-violet-100":"text-slate-600"}`}>{pro}</p>
        <p className={`mt-2 text-xs leading-5 ${formato===id?"text-violet-200":"text-slate-500"}`}>{contra}</p>
      </button>)}</div>

    {formato==="ciclo" && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><div className="font-bold">Fila de blocos · tempo pelo peso da disciplina</div>
        <p className="mt-0.5 text-xs text-slate-500">Concluir um bloco avança a fila para o próximo. Estudar abre questões da disciplina do bloco.</p></div>
        <button onClick={()=>{setFeitos([]);setFeitosNomes([]);}} className="text-xs font-semibold text-violet-600 underline">Reiniciar a volta</button></div>
      <p className="mt-3 rounded-xl bg-violet-50 px-3.5 py-2.5 text-sm leading-6 text-slate-700">
        Matéria de hoje (fonte única de Hoje, Planejamento, Objetivos e cronômetro): <b>{disciplinaHoje}</b>{_vigente&&_vigente.data!==isoLocal()?<>, do dia do cronograma <b>{dataCompleta(_vigente.data)}</b> (dia {numeroDiaCronograma(_vigente.data)} de 76, empurrado)</>:_vigente?<>, dia {numeroDiaCronograma(_vigente.data)} de 76 do cronograma</>:""} · próximo bloco principal de <b>{minutosPrincipal} min</b>,{" "}
        {metaDiaMin===180 ? "dentro das suas 3h (30 Português + 75 principal + 60 manutenção + 15 erros)"
          : metaDiaMin>0 ? `dentro da sua meta de ${fmtMetaDiaria(metaDiaMin)} por dia`
          : "sem meta diária definida, no seu ritmo"}.
        O ciclo começa nela; se você concluir o bloco, a fila avança e o próximo fica rotulado como próximo da fila, sem fingir que é a matéria de hoje.</p>
      {atualNome && <div className="mt-3 flex flex-wrap items-center gap-3 rounded-2xl bg-violet-700 p-4 text-white">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/20 text-sm font-extrabold">{ordemCiclo.indexOf(atualNome)+1}</span>
        <div className="min-w-0 flex-1 basis-48"><div className="text-[11px] font-bold uppercase tracking-wider text-violet-200">{atualNome===disciplinaHoje?"Próximo bloco · matéria de hoje":"Próximo bloco da fila"} · {minutosBloco(atualNome)} min</div>
          <div className="break-words font-extrabold leading-snug">{atualNome}</div>
          <div className="mt-0.5 text-xs text-violet-100">{pesoDe(atualNome).questoes} {plural(pesoDe(atualNome).questoes,"questão","questões")} no banco ({pesoDe(atualNome).pct}%){pesoDe(atualNome).erros?` · ${pesoDe(atualNome).erros} ${plural(pesoDe(atualNome).erros,"erro seu","erros seus")}`:""}</div></div>
        <button onClick={()=>estudar(atualNome)} className="rounded-full bg-white px-5 py-2.5 text-sm font-bold text-violet-800 hover:bg-violet-50">Estudar agora</button>
        <button onClick={()=>alternarFeito(atualNome)} className="rounded-full border border-white/50 px-5 py-2.5 text-sm font-bold text-white hover:bg-white/10">Concluir bloco</button>
      </div>}
      {!atualNome && ordemCiclo.length>0 && <div className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl bg-emerald-50 p-4">
        <Check className="text-emerald-600" size={22}/><p className="min-w-0 flex-1 basis-48 text-sm font-semibold text-emerald-900">Volta completa! Todas as disciplinas passaram pela fila.</p>
        <button onClick={()=>{setFeitos([]);setFeitosNomes([]);}} className="rounded-full bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white">Começar nova volta</button></div>}
      <div className="mt-4 text-xs font-bold uppercase tracking-wider text-slate-500">Demais blocos da volta</div>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">{ordemCiclo.map((d,i)=>{
        if(d===atualNome) return null; // atual ja esta no destaque acima (sem duplicar)
        const feito = feitosNomes.includes(d), ehAtual = d===atualNome;
        return <div key={d} className={`flex items-center gap-3 rounded-xl border p-3 transition hover:border-violet-300 ${ehAtual?"border-violet-500 bg-violet-50":"border-slate-200 bg-white"}`}>
          <button aria-label={feito?`Desmarcar ${d}`:`Concluir bloco de ${d}`}
            onClick={()=>alternarFeito(d)}
            className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${feito?"bg-emerald-500 text-white":ehAtual?"bg-violet-600 text-white":"bg-slate-100 text-slate-500"}`}>
            {feito?<Check size={18}/>:<span className="text-xs font-bold">{i+1}</span>}</button>
          <div className="min-w-0 flex-1"><div className="titulo-assunto titulo-assunto-2 text-sm font-semibold leading-snug" title={d}>{d}</div>
          <div className="text-xs text-slate-500">{feito?"Concluído":"Pendente"} · {minutosBloco(d)} min · {pesoDe(d).questoes} {plural(pesoDe(d).questoes,"questão","questões")} ({pesoDe(d).pct}%){pesoDe(d).erros?` · ${pesoDe(d).erros} ${plural(pesoDe(d).erros,"erro","erros")}`:""}</div></div>
          <button onClick={()=>estudar(d)} className="shrink-0 rounded-full border border-violet-200 px-3 py-2 text-xs font-bold text-violet-700 hover:bg-violet-50">Estudar</button>
        </div>;})}</div>
      <div className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${ordemCiclo.length?feitosNaVolta/ordemCiclo.length*100:0}%`,minWidth:feitosNaVolta>0?6:0}}/></div>
      <p className="mt-2 text-xs font-medium text-slate-600">{feitosNaVolta} de {ordemCiclo.length} {plural(ordemCiclo.length,"bloco","blocos")} nesta volta · {(ordemCiclo.reduce((n,d)=>n+minutosBloco(d),0)/60).toFixed(1).replace(".",",")}h por volta (bloco maior onde há mais questões/erros seus).</p>
    </div>}

    {formato==="semana" && <div className="grid items-start gap-4 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="font-bold">Progresso desta semana</div>
        <p className="mt-0.5 text-xs text-slate-500">Segunda a domingo, com dado real: horas do cronômetro e questões respondidas na semana.</p>
        <div className="mt-5 space-y-5">
          <div><div className="flex flex-wrap justify-between gap-2 text-sm"><span className="font-semibold">Horas de estudo</span>
            <b className="tabular-nums">{Math.floor(minutosSemana/60)}h{String(minutosSemana%60).padStart(2,"0")}{metaHoras>0?` de ${fmtHorasSemana(metaHoras)} · ${barraTxt(minutosSemana,metaHoras*60)}`:" · sem meta definida"}</b></div>
            <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${barra(minutosSemana,metaHoras*60)}%`,minWidth:minutosSemana>0?6:0}}/></div>
            {minutosSemana===0&&<p className="mt-1.5 text-xs text-slate-500">Sem tempo registrado nesta semana — inicie o cronômetro na bolinha para contar.</p>}</div>
          <div><div className="flex flex-wrap justify-between gap-2 text-sm"><span className="font-semibold">Questões respondidas</span>
            <b className="tabular-nums">{questoesSemana}{metas.questoes>0?` de ${metas.questoes} · ${barraTxt(questoesSemana,metas.questoes)}`:" · sem meta definida"}</b></div>
            <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${barra(questoesSemana,metas.questoes)}%`,minWidth:questoesSemana>0?6:0}}/></div>
            <p className="mt-1.5 text-xs text-slate-500">Contagem da semana a partir do seu total de respostas{baseSemana?.semana===chaveSemana?"":", calibrando agora"}.</p></div>
          <p className="rounded-xl bg-violet-50 px-3.5 py-2.5 text-sm leading-6 text-slate-700">
            {(()=>{ const diasRestantes = 7-hojeIdx;
              const faltaMin = Math.max(0,metaHoras*60-minutosSemana);
              const faltaQ = Math.max(0,metas.questoes-questoesSemana);
              if(metaHoras<=0&&metas.questoes<=0) return "Sem meta semanal definida — defina suas horas por dia e os dias de estudo ao lado, ou siga no seu ritmo.";
              return faltaMin===0&&faltaQ===0 ? "Metas da semana fechadas. O resto é revisão e erro."
                : <>Faltam {metaHoras>0?<><b>{Math.floor(faltaMin/60)}h{String(faltaMin%60).padStart(2,"0")}</b></>:""}{metaHoras>0&&metas.questoes>0?" e ":""}{metas.questoes>0?<><b>{faltaQ} {plural(faltaQ,"questão","questões")}</b></>:""} em {diasRestantes} {plural(diasRestantes,"dia","dias")} (contando hoje){metaHoras>0?`: cerca de ${Math.ceil(faltaMin/diasRestantes)} min por dia`:""}{metas.questoes>0?`${metaHoras>0?" e ":""}: cerca de ${Math.ceil(faltaQ/diasRestantes)} ${plural(Math.ceil(faltaQ/diasRestantes),"questão","questões")} por dia`:""}.</>; })()}
          </p>
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          <button onClick={()=>p.ir("resolver")} className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">Resolver questões</button>
          <button onClick={()=>p.ir("sessoes")} className="rounded-full border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Ver sessões</button>
        </div>
      </div>
      <div className="space-y-4">
        <div className={card}><div className="font-bold">Metas da semana</div>
          {!logado && <label className="mt-4 block text-sm text-slate-600">Suas horas por dia
            <input inputMode="decimal" value={horasDiaTexto} placeholder="Ex.: 2 — em branco = sem meta"
              onChange={e=>{ const v=e.target.value; setHorasDiaTexto(v);
                try{ localStorage.setItem(CHAVE_HORAS_VISITANTE, v.trim()); }catch{}
                setMetaDiaMin(parseHorasDiaMinutos(v)); }}
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5"/></label>}
          <label className="mt-4 block text-sm text-slate-600">Dias de estudo na semana
            <select value={diasEstudo} onChange={e=>{const d=Number(e.target.value);
                setMetas(m=>({...m,dias:d,horas:metaDiaMin>0?d*metaDiaMin/60:0}));}}
              className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5">
              <option value={0}>Sem meta definida</option>
              {[1,2,3,4,5,6,7].map(d=><option key={d} value={d}>{d} {plural(d,"dia","dias")}{metaDiaMin>0?` × ${fmtMetaDiaria(metaDiaMin)} = ${fmtHorasSemana(d*metaDiaMin/60)}`:""}</option>)}
            </select></label>
          <p className="mt-1.5 text-xs leading-5 text-slate-500">{metaHoras>0
            ? <>Meta semanal = {fmtMetaDiaria(metaDiaMin)} por dia × {diasEstudo} {plural(diasEstudo,"dia escolhido","dias escolhidos")} = <b>{fmtHorasSemana(metaHoras)}</b>. Nada de meta solta que não fecha com o dia.</>
            : "Sem meta semanal definida: informe suas horas por dia e escolha os dias — ou siga no seu ritmo, sem meta inventada."}</p>
          <label className="mt-3 block text-sm text-slate-600">Questões
            <input type="number" min={0} max={2000} step={10} value={metas.questoes} onChange={e=>setMetas(m=>({...m,questoes:Number(e.target.value)||0}))}
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5"/></label>
        </div>
        <div className={card}><div className="font-bold">Ajustes</div>
          {([["reservarRevisoes","Reservar tempo para revisões vencidas"],["portuguesDiario","Português todo dia (30 min)"]] as const).map(([k,rotulo])=>
            <label key={k} className="mt-3 flex cursor-pointer items-center justify-between gap-3 text-sm text-slate-700">{rotulo}
              <input type="checkbox" checked={!!metas[k]} onChange={e=>setMetas(m=>({...m,[k]:e.target.checked}))} className="h-5 w-5 accent-violet-600"/></label>)}
          <p className="mt-3 text-xs text-slate-500">Formato, metas e ajustes ficam salvos neste aparelho{p.authToken?" (na sua conta, neste navegador)":" — você está como visitante, então não sincronizam"}.</p>
        </div>
      </div>
    </div>}

    {formato==="dia" && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><div className="font-bold">Grade por dia da semana</div>
        <p className="mt-0.5 text-xs text-slate-500">Troque a matéria de qualquer dia — fica salvo. Hoje está destacado.</p></div>
        <button onClick={()=>setGrade(gradePadrao)} className="text-xs font-semibold text-violet-600 underline">Restaurar grade sugerida</button></div>
      <div className="mt-4 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">{diasSemana.map((dia,i)=>{
        const ehHoje = i===hojeIdx;
        const disc = grade[i] ?? gradePadrao[i];
        const dataDia = new Date(_seg); dataDia.setDate(_seg.getDate()+i);
        const isoDiaGrade = isoLocal(dataDia);
        const numCron = ehDpe ? numeroDiaCronograma(isoDiaGrade) : 0;
        return <div key={dia} className={`rounded-2xl border-2 p-4 transition hover:border-violet-300 ${ehHoje?"border-violet-600 bg-violet-50":"border-slate-200 bg-white"}`}>
          <div className="flex items-center justify-between gap-2"><span className="font-extrabold text-slate-900">{dia} · {dataCompleta(isoDiaGrade)}{numCron?` · dia ${numCron} de 76`:""}</span>
            {ehHoje&&<span className="rounded-full bg-violet-700 px-2.5 py-1 text-[11px] font-bold text-white">HOJE</span>}</div>
          <select value={disc} aria-label={`Matéria de ${dia}`}
            onChange={e=>setGrade(g=>{const n=[...gradePadrao.map((x,j)=>g[j]??x)]; n[i]=e.target.value; return n;})}
            className="mt-3 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm">
            {[...new Set([...blocos,...gradePadrao, disc])].map(d=><option key={d} value={d}>{d}</option>)}
          </select>
          <p className="mt-2 text-xs text-slate-500">{ehHoje?(disc===disciplinaHoje?`Próximo bloco: ${minutosBloco(disc)} min desta matéria. `:`Na grade de hoje: ${disc}. Bloco vigente (fonte única): ${disciplinaHoje}, ${minutosBloco(disciplinaHoje)} min. `):""}{metaDiaMin===180?"30 min Português + 75 principal + 60 manutenção + 15 erros = 3h.":metaDiaMin>0?`Blocos de 50 min + 10 de descanso, dentro da sua meta de ${fmtMetaDiaria(metaDiaMin)} por dia.`:"Sem meta diária definida — blocos de 50 min + 10 de descanso, no seu ritmo."}</p>
          <button onClick={()=>estudar(disc)} className={`mt-3 w-full rounded-full py-2.5 text-sm font-bold ${ehHoje?"bg-violet-700 text-white hover:bg-violet-800":"border border-violet-200 text-violet-700 hover:bg-violet-50"}`}>Estudar {disc.length>28?"esta matéria":disc}</button>
        </div>;})}
      </div>
    </div>}
  </div>;
}

function Sessoes(p:Props & {acerto:number|null}){
  const [log,setLog] = useLocal<Record<string,number>>(`bancoiq_sessoes_log_${p.dono}`,{});
  const [timer,setTimer] = useState<{temSessao:boolean;rodando:boolean}|null>(null);
  const [minManual,setMinManual] = useState("");
  const [msgSessao,setMsgSessao] = useState("");
  useEffect(()=>{
    const aoEstado=(e:Event)=>setTimer((e as CustomEvent).detail);
    window.addEventListener("bancoiq:timer-estado",aoEstado);
    window.dispatchEvent(new Event("bancoiq:consultar-timer"));
    return ()=>window.removeEventListener("bancoiq:timer-estado",aoEstado);
  },[]);
  const hoje = isoDia(new Date());
  const soma = (dias:number)=>{ const limite=new Date(); limite.setDate(limite.getDate()-(dias-1));
    const chave=isoDia(limite);
    return Object.entries(log).filter(([d])=>d>=chave&&d<=hoje).reduce((n,[,v])=>n+(Number(v)||0),0); };
  const fmt = (min:number)=>{ const m=Math.max(0,Math.round(min||0)); return `${Math.floor(m/60)}h${String(m%60).padStart(2,"0")}`; };
  const distintas = p.history?.answered_ids?.length ?? 0;
  const tentativas = p.stats?.attempts ?? 0;
  let seguidos = 0; const d = new Date();
  if(!log[isoDia(d)]) d.setDate(d.getDate()-1); // hoje ainda sem registro nao quebra a sequencia
  while(log[isoDia(d)]){ seguidos++; d.setDate(d.getDate()-1); }
  const registrarManual=(min:number)=>{
    if(!Number.isFinite(min)||min<=0||min>600){ setMsgSessao("Informe minutos entre 1 e 600."); return; }
    setLog(l=>({...l,[hoje]:(Number(l[hoje])||0)+Math.round(min)}));
    setMinManual(""); setMsgSessao(`${Math.round(min)} min registrados hoje. O cronômetro também registra sozinho, minuto a minuto.`);
  };
  const botaoTimer = timer?.rodando
    ? { rotulo:"Pausar timer", acao:()=>window.dispatchEvent(new Event("bancoiq:pausar-timer")) }
    : timer?.temSessao
    ? { rotulo:"Retomar timer", acao:()=>window.dispatchEvent(new Event("bancoiq:retomar-timer")) }
    : { rotulo:"Iniciar timer", acao:()=>window.dispatchEvent(new Event("bancoiq:iniciar-timer")) };
  const tem = Object.keys(log).length>0 || (p.stats?.attempts??0)>0;
  const cartoesSessao: [string,string,string][] = [["Hoje",fmt(log[hoje]??0),(log[hoje]??0)?"registrado pelo cronômetro ou manual":"nada registrado hoje ainda"],
        ["Últimos 7 dias",fmt(soma(7)),soma(7)?"tempo registrado":"sem tempo registrado na semana"],
        ["Últimos 30 dias",fmt(soma(30)),soma(30)?"tempo registrado":"sem tempo registrado no mês"],
        ["Dias seguidos",String(seguidos),seguidos?"com tempo registrado":"registre hoje para começar a sequência"],
        ["Tentativas",String(tentativas),"respostas contando repetições"],
        ["Questões distintas",`${distintas}/${p.questions.length}`,p.questions.length?`${fmtPct(distintas/p.questions.length*100)} do acervo já visto`:"acervo vazio"],
        ["Taxa de acerto",p.acerto!==null?`${p.acerto}%`:"sem respostas",tentativas?`${p.stats?.correct??0} ${plural(p.stats?.correct??0,"certa","certas")} em ${tentativas} ${plural(tentativas,"tentativa","tentativas")}`:"nasce da primeira questão"],
        ["Tempo médio/questão",p.stats?.avg_seconds?(p.stats.avg_seconds>=60?`${Math.floor(p.stats.avg_seconds/60)} min ${String(Math.round(p.stats.avg_seconds%60)).padStart(2,"0")}`:`${Math.round(p.stats.avg_seconds)}s`):"sem registro","média das tentativas cronometradas"]];
  return <div className="space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className={titulo}>Sessões de estudo</h1><p className={sub}>Tempo registrado pelo cronômetro e questões do seu progresso real. Tudo grátis, sem cadeado.</p></div>
      <button onClick={botaoTimer.acao}
        className="flex items-center gap-2 rounded-full bg-violet-700 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:-translate-y-0.5 hover:bg-violet-800"><Clock3 size={17} className="shrink-0"/> {botaoTimer.rotulo}</button>
    </div>
    <form className={`${card} flex flex-wrap items-center gap-2`}
      onSubmit={e=>{e.preventDefault();registrarManual(Number(minManual));}}>
      <span className="text-sm font-bold text-slate-900">Registrar sessão de hoje</span>
      {[25,50].map(m=><button key={m} type="button" onClick={()=>registrarManual(m)}
        className="rounded-full border border-violet-200 bg-violet-50 px-3.5 py-2 text-xs font-bold text-violet-800 hover:bg-violet-100">+{m} min</button>)}
      <input value={minManual} onChange={e=>setMinManual(e.target.value)} inputMode="numeric"
        placeholder="minutos" aria-label="Minutos estudados hoje para registrar"
        className="w-28 rounded-full border border-slate-300 px-3.5 py-2 text-sm"/>
      <button type="submit" disabled={!minManual.trim()}
        className="rounded-full bg-violet-700 px-4 py-2 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Registrar</button>
      <span className="min-w-0 flex-1 basis-56 text-xs leading-5 text-slate-500">
        Estudou fora do cronômetro? Registre aqui. Com o cronômetro, o tempo entra sozinho.</span>
      {msgSessao && <p role="status" className="w-full text-sm font-medium text-emerald-800">{msgSessao}</p>}
    </form>
    {!tem ? <div className={`${card} mx-auto flex max-w-xl flex-col items-center px-6 py-7 text-center`}>
      <span className="grid h-12 w-12 place-items-center rounded-full bg-violet-100 text-violet-700"><Clock3 size={24}/></span>
      <div className="mt-3 text-lg font-extrabold text-slate-900">Nenhuma sessão registrada ainda</div>
      <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-600">Inicie o timer ou responda questões: esta tela passa a mostrar hoje, últimos 7 e 30 dias, dias seguidos, ritmo por questão e o gráfico de acertos e erros — só com dado real. Seu acervo já tem {p.questions.length} {plural(p.questions.length,"questão","questões")} esperando.</p>
      <div className="mt-5 flex flex-wrap justify-center gap-2">
        <button onClick={botaoTimer.acao} className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">{botaoTimer.rotulo}</button>
        <button onClick={()=>p.ir("resolver")} className="rounded-full border border-slate-200 px-5 py-2.5 text-sm font-bold text-slate-700 hover:bg-slate-50">Resolver questões</button>
      </div></div>
    : <>
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {cartoesSessao.map(([r,v,d])=><Kpi key={r} rotulo={r} valor={v} dica={d}/>)}
    </div>
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Pie title="Tentativas certas e erradas" unidade="tentativas" empty="Responda questões para o gráfico nascer com dado real."
        data={tentativas?[{label:"Certas",value:p.stats.correct??0,color:OK_COLOR},{label:"Erradas",value:Math.max(0,tentativas-(p.stats.correct??0)),color:ERR_COLOR}]:[]}/>
      <Pie title="Questões distintas do acervo" unidade="questões" empty="Sem questões no acervo ainda."
        data={p.questions.length?[{label:"Já vistas",value:Math.min(p.questions.length,distintas),color:"#7c3aed"},{label:"Ainda não vistas",value:Math.max(0,p.questions.length-distintas),color:"#ddd6fe"}]:[]}/>
    </div>
    <div className={card}>
      <div className="font-bold text-slate-900">Minutos por dia · últimos 7 dias</div>
      {(() => { const dias7 = Array.from({length:7},(_,i)=>{ const d=new Date(); d.setDate(d.getDate()-(6-i)); return d; });
        const vals = dias7.map(d=>log[isoDia(d)]??0); const max = Math.max(...vals,180);
        return <>{vals.every(v=>!v) && <p className="mt-2 text-sm text-slate-600">Sem tempo registrado nesta semana — as barras estão em zero de verdade. Inicie o timer ou registre minutos acima; as tentativas já contam nos cartões.</p>}
          <div className="mt-4 flex h-28 items-end gap-2">{dias7.map((d,i)=>
              <div key={isoDia(d)} className="flex min-w-0 flex-1 flex-col items-center gap-1.5">
                <span className="text-[11px] font-bold tabular-nums text-slate-600">{vals[i]?fmt(vals[i]):"—"}</span>
                <div className={`w-full max-w-10 rounded-t-lg ${!vals[i]?"bg-slate-200":i===6?"bg-violet-700":"bg-violet-300"}`} style={{height:`${vals[i]?Math.max(6,Math.round(vals[i]/max*72)):3}px`}} title={`${d.toLocaleDateString("pt-BR")}: ${vals[i]} min`}/>
                <span className="text-[11px] text-slate-500">{d.toLocaleDateString("pt-BR",{weekday:"short"}).replace(".","")}</span>
              </div>)}</div></>; })()}
    </div></>}
  </div>;
}

type Tarefa = { id:number; texto:string; feita:boolean; data:string };
function Mural({dono,authToken,concurso}:{dono:string;authToken:string;concurso?:Concurso|null}){
  const [tarefasBrutas,setTarefas] = useLocal<Tarefa[]>(`bancoiq_mural_${dono}`,[]);
  const tarefas = tarefasBrutas.filter(t=>!/^TESTE AUDITORIA/i.test(t.texto));
  const [nova,setNova] = useState(""); const [busca,setBusca] = useState("");
  const [diaSel,setDiaSel] = useState(()=>isoDia(new Date()));
  const contagens = tarefas.reduce<Record<string,number>>((m,t)=>{ m[t.data]=(m[t.data]??0)+1; return m; },{});
  const buscando = busca.trim().length>0;
  const visiveis = tarefas.filter(t=>buscando
    ? t.texto.toLowerCase().includes(busca.trim().toLowerCase())
    : t.data===diaSel);
  const [excluida,setExcluida] = useState<Tarefa|null>(null);
  const hojeIso = isoDia(new Date());
  const atrasadas = tarefas.filter(t=>!t.feita&&t.data<hojeIso);
  const proximas = tarefas.filter(t=>!t.feita&&t.data>=hojeIso).length;
  const adicionar = ()=>{ if(!nova.trim()) return;
    setTarefas(t=>[{id:Date.now(),texto:nova.trim(),feita:false,data:diaSel},...t]); setNova(""); };
  return <div className="space-y-4">
    <div><h1 className={titulo}>Mural</h1><p className={sub}>Tarefas simples do estudo, salvas neste aparelho{authToken?"":" — você está como visitante, então elas não sincronizam com uma conta"}.</p></div>
    <div className="grid grid-cols-3 gap-2.5 text-center">
      {[[`${tarefas.filter(t=>t.data===hojeIso&&t.feita).length}/${tarefas.filter(t=>t.data===hojeIso).length}`,"feitas hoje"],
        [String(atrasadas.length),"atrasadas"],[String(proximas),"abertas de hoje em diante"]].map(([v,r])=>
        <div key={r} className="rounded-2xl bg-white p-3.5 shadow-sm">
          <div className="text-2xl font-extrabold tabular-nums text-slate-900">{v}</div>
          <div className="mt-0.5 break-words text-[11px] font-semibold uppercase tracking-wider text-slate-500">{r}</div></div>)}
    </div>
    {atrasadas.length>0 && <div className="flex flex-wrap items-center gap-2 rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <span className="min-w-0 flex-1 basis-56"><b>{atrasadas.length}</b> {plural(atrasadas.length,"tarefa atrasada","tarefas atrasadas")} de dias anteriores, ainda abertas.</span>
      <button onClick={()=>setDiaSel(atrasadas[0].data)} className="rounded-full bg-amber-600 px-4 py-2 text-xs font-bold text-white hover:bg-amber-700">Ver a mais antiga</button></div>}
    {excluida && <p role="status" className="flex flex-wrap items-center gap-2 rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-700">
      Tarefa excluída. <button onClick={()=>{setTarefas(ts=>[excluida,...ts]);setExcluida(null);}}
        className="font-bold text-violet-700 underline">Desfazer</button></p>}
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex flex-wrap gap-2">
          <input value={nova} onChange={e=>setNova(e.target.value)} onKeyDown={e=>e.key==="Enter"&&adicionar()}
            aria-label={`Nova tarefa para ${new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR")}`}
            placeholder="Nova tarefa (ex.: revisar erros)" className="min-w-0 flex-1 rounded-full border border-slate-200 px-4 py-3 text-sm"/>
          <button onClick={adicionar} disabled={!nova.trim()} className="flex items-center gap-1 rounded-full bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200"><Plus size={16} className="shrink-0"/> Adicionar</button>
        </div>
        <div className="relative mt-3"><Search size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"/>
          <input aria-label="Buscar tarefa" value={busca} onChange={e=>setBusca(e.target.value)} placeholder="Buscar tarefa"
            className="w-full rounded-full border border-slate-200 py-3 pl-11 pr-11 text-sm"/>
          {busca && <button onClick={()=>setBusca("")} aria-label="Limpar busca"
            className="absolute right-2 top-1/2 grid h-7 w-7 -translate-y-1/2 place-items-center rounded-full text-slate-500 hover:bg-violet-50 hover:text-violet-700"><X size={15}/></button>}</div>
        <p className="mt-3 text-xs font-semibold text-slate-500">{buscando?`Busca em todos os dias · ${visiveis.length} ${plural(visiveis.length,"tarefa","tarefas")}`:`${maiusculaInicial(new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR",{weekday:"long",day:"numeric",month:"long",year:"numeric"}))} · ${visiveis.length} ${plural(visiveis.length,"tarefa","tarefas")} · ${visiveis.filter(t=>t.feita).length} ${plural(visiveis.filter(t=>t.feita).length,"concluída","concluídas")}`}</p>
        {visiveis.length===0 ? <div className="py-5 text-center">
          <p className="text-sm leading-6 text-slate-600">{buscando?<span>Nenhuma tarefa com esse texto. <button onClick={()=>setBusca("")} className="font-bold text-violet-700 underline">Limpar a busca</button></span>:tarefas.length?"Nada neste dia. Toque em outro dia no calendário, adicione acima ou pegue uma pronta:":"Nenhuma tarefa ainda. Pegue uma pronta ou adicione a sua acima — fica no dia selecionado."}</p>
          {!buscando && <div className="mt-3 flex flex-wrap justify-center gap-1.5">
            {["Revisar erros vencidos","Português 30 min","Bloco de 50 min da matéria do dia","Fechar com lista de erros"].map(t=>
              <button key={t} onClick={()=>setTarefas(ts=>[{id:Date.now()+Math.random(),texto:t,feita:false,data:diaSel},...ts])}
                className="rounded-full border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100">+ {t}</button>)}
          </div>}</div>
        : <div className="mt-4 space-y-2">{visiveis.map(t=>
          <div key={t.id} className="flex items-center gap-3 rounded-2xl border border-slate-100 p-3">
            <button aria-label={t.feita?"Reabrir tarefa":"Concluir tarefa"}
              onClick={()=>setTarefas(ts=>ts.map(x=>x.id===t.id?{...x,feita:!x.feita}:x))}
              className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${t.feita?"bg-emerald-500 text-white":"border border-slate-300 text-transparent"}`}><Check size={16}/></button>
            <span className={`min-w-0 flex-1 break-words text-sm ${t.feita?"text-slate-400 line-through":"font-medium"}`}>{t.texto}</span>
            <button aria-label="Excluir tarefa" onClick={()=>{setExcluida(t);setTarefas(ts=>ts.filter(x=>x.id!==t.id));}}
              className="shrink-0 rounded-full p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 size={16}/></button>
          </div>)}</div>}
      </div>
      <div className={card}>
        <Calendario selecionado={diaSel} onSelecionar={setDiaSel} contagens={contagens}
          destaque={concurso?.dataProva || ""}
          legenda={`Toque num dia para ver e adicionar tarefas dele. Ponto = dia com tarefa${concurso?.dataProva ? `; vermelho = prova em ${dataProvaBR(concurso)}` : ""}.`}/>
        {tarefas.filter(t=>!t.feita).length>0 && <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="text-sm font-bold text-slate-900">Próximas abertas</div>
          <ul className="mt-2 space-y-1.5">{tarefas.filter(t=>!t.feita).sort((a,b)=>a.data.localeCompare(b.data)).slice(0,5).map(t=>
            <li key={t.id}><button onClick={()=>setDiaSel(t.data)} className="flex w-full items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-left text-sm hover:bg-violet-50">
              <span className="min-w-0 break-words font-medium text-slate-800">{t.texto}</span>
              <span className="shrink-0 text-xs font-bold text-violet-700">{new Date(t.data+"T12:00:00").toLocaleDateString("pt-BR")}</span>
            </button></li>)}</ul>
        </div>}
      </div>
    </div>
  </div>;
}

function Estante(p:Props){
  const [buscaDisc,setBuscaDisc] = useState("");
  const resp = new Set(p.history?.answered_ids??[]);
  const porDisciplina = [...p.questions.reduce((m,q)=>{ const d=rotuloAssunto(q.subject);
      const x=m.get(d)??{disciplina:d,total:0,vistas:0}; x.total++; if(resp.has(q.id)) x.vistas++;
      m.set(d,x); return m; },new Map<string,{disciplina:string;total:number;vistas:number}>()).values()]
    .sort((a,b)=>b.total-a.total);
  const estudar = (d:string)=>{ if(p.estudarDisciplina) p.estudarDisciplina(d); else p.ir("resolver"); };
  const disciplinasVisiveis = porDisciplina.filter(d=>
    !buscaDisc.trim() || d.disciplina.toLowerCase().includes(buscaDisc.trim().toLowerCase()));
  return <div className="space-y-4">
    <div><h1 className={titulo}>Estante</h1><p className={sub}>Seus materiais num lugar só: lei seca, mapas e arquivos importados{p.authToken?"":". Você está como visitante: o acervo abaixo é o deste aparelho"}.</p></div>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <button onClick={p.abrirLei} className={`${card} text-left transition hover:bg-violet-50`}>
        <BookOpen className="text-violet-600" size={28}/><div className="mt-3 font-bold">Lei seca do edital</div>
        <p className="mt-1 text-sm text-slate-500">CF, LC 80/1994, CDC, ECA, LBI e as demais leis, com marcador e filtro por artigo.</p></button>
      <button onClick={p.abrirMapas} className={`${card} text-left transition hover:bg-violet-50`}>
        <Layers className="text-violet-600" size={28}/><div className="mt-3 font-bold">Mapas mentais</div>
        <p className="mt-1 text-sm text-slate-500">Seus mapas salvos para revisar.</p></button>
      <button onClick={p.importar} className={`${card} text-left transition hover:bg-violet-50`}>
        <Upload className="text-violet-600" size={28}/><div className="mt-3 font-bold">Adicionar PDF</div>
        <p className="mt-1 text-sm text-slate-500">Envie um PDF de questões e ele entra no acervo, com gabarito quando houver.</p></button>
    </div>
    {porDisciplina.length>0 && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-bold">Questões por disciplina · {p.questions.length} {plural(p.questions.length,"questão","questões")} no acervo</div>
        <span className="relative">
          <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/>
          <input value={buscaDisc} onChange={e=>setBuscaDisc(e.target.value)} placeholder="Buscar disciplina"
            aria-label="Buscar disciplina no acervo"
            className="w-52 max-w-full rounded-full border border-slate-200 py-2 pl-9 pr-9 text-sm"/>
          {buscaDisc && <button onClick={()=>setBuscaDisc("")} aria-label="Limpar busca de disciplina"
            className="absolute right-1.5 top-1/2 grid h-6 w-6 -translate-y-1/2 place-items-center rounded-full text-slate-500 hover:bg-violet-50 hover:text-violet-700"><X size={14}/></button>}
        </span>
      </div>
      {disciplinasVisiveis.length===0
        ? <p className="mt-3 text-sm text-slate-600">Nenhuma disciplina com esse texto. <button onClick={()=>setBuscaDisc("")} className="font-bold text-violet-700 underline">Limpar a busca</button> para ver todas.</p>
        : <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{disciplinasVisiveis.map(d=>
        <li key={d.disciplina} className="rounded-xl border border-slate-200 p-3">
          <div className="break-words text-sm font-bold leading-snug text-slate-900">{d.disciplina}</div>
          <div className="mt-1 text-xs text-slate-500">{d.vistas} de {d.total} {plural(d.total,"questão vista","questões vistas")}</div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-violet-600" style={{width:`${d.total?d.vistas/d.total*100:0}%`,minWidth:d.vistas>0?5:0}}/></div>
          <button onClick={()=>estudar(d.disciplina)} className="mt-2.5 rounded-full border border-violet-200 px-3 py-1.5 text-xs font-bold text-violet-700 hover:bg-violet-50">Estudar esta disciplina</button>
        </li>)}</ul>}
    </div>}
    {porDisciplina.length===0 && <div className={card}>
      <div className="font-bold">Questões por disciplina</div>
      <p className="mt-1.5 text-sm leading-6 text-slate-600">Acervo sem questões por aqui ainda. Adicione um PDF acima ou abra Resolver para carregar as questões do edital.</p>
    </div>}
    <div className={card}><div className="font-bold">Arquivos importados · {p.sources.length} {plural(p.sources.length,"arquivo","arquivos")}</div>
      {p.sources.length===0 ? <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-violet-50 p-4">
        <p className="min-w-0 flex-1 basis-64 text-sm leading-6 text-slate-700">Nenhum arquivo importado ainda. Envie um PDF de questões e ele entra no acervo — arquivo já enviado é recusado como duplicado, sem sumir com o envio.</p>
        <button onClick={p.importar} className="flex shrink-0 items-center gap-2 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800"><Upload size={16}/> Adicionar PDF</button></div>
      : <div className="mt-3 divide-y divide-slate-100">{p.sources.map((s:any)=>
        <div key={s.id} className="flex items-center gap-3 py-3">
          <FileText size={18} className="shrink-0 text-violet-600"/>
          <div className="min-w-0 flex-1"><div className="break-words text-sm font-semibold" title={s.original_name}>{nomeArquivoLimpo(s.original_name)}</div>
          <div className="text-xs text-slate-500">{s.questions} {plural(s.questions,"questão","questões")}{s.created_at?` · ${new Date(s.created_at).toLocaleDateString("pt-BR")}`:""}</div></div>
          <button onClick={p.importar} className="shrink-0 rounded-full border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-violet-50">Ver em Importar</button>
        </div>)}</div>}
    </div>
  </div>;
}

function TextoFormatado({texto}:{texto:string}){
  // formatação básica e segura: **negrito** *itálico* __sublinhado__
  // ==marca-texto== e [cor:violeta]texto[/cor]; sem HTML do usuário.
  const partes = texto.split(/(\*\*[^*]+\*\*|\*[^*]+\*|__[^_]+__|==[^=]+==|\[cor:(?:violeta|vermelho|verde|azul)\][^[]+\[\/cor\])/g);
  return <>{partes.map((parte,i)=>{
    if(parte.startsWith("**")) return <strong key={i}>{parte.slice(2,-2)}</strong>;
    if(parte.startsWith("*")) return <em key={i}>{parte.slice(1,-1)}</em>;
    if(parte.startsWith("__")) return <u key={i}>{parte.slice(2,-2)}</u>;
    if(parte.startsWith("==")) return <mark key={i} className="rounded bg-amber-200 px-0.5 text-inherit">{parte.slice(2,-2)}</mark>;
    const m = parte.match(/^\[cor:(violeta|vermelho|verde|azul)\]([\s\S]+)\[\/cor\]$/);
    if(m) return <span key={i} style={{color:{violeta:"#a78bfa",vermelho:"#f87171",verde:"#34d399",azul:"#60a5fa"}[m[1]]}}>{m[2]}</span>;
    return <span key={i}>{parte}</span>; })}</>;
}
type CardManual = { id:string; frente:string; verso:string; disciplina:string; origem:string; tipo?:string; tags?:string };
function Flashcards(p:Props){
  const erros = useMemo(()=>{ const ids=new Set(p.history?.error_ids??[]);
    return p.questions.filter(q=>ids.has(q.id) && q.correct_option); },[p.questions,p.history]);
  const [manuaisBrutos,setManuais] = useLocal<CardManual[]>(`bancoiq_flash_manuais_${p.dono}`,[]);
  const manuais = manuaisBrutos.filter(c=>!/^TESTE AUDITORIA/i.test(c.frente));
  useEffect(()=>{ // retroativo: sessão de IA já respondida vira flashcards
    const n = converterHistoricoIa();
    if(n) try{ setManuais(JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${p.dono}`)||"[]")); }catch{}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);
  useEffect(()=>{ // cards criados do marcador da lei seca entram no baralho
    try{ const pend = JSON.parse(localStorage.getItem("bancoiq_flash_pendentes")||"[]");
      if(Array.isArray(pend)&&pend.length){
        setManuais(m=>[...m,...pend.filter((x:any)=>x&&x.frente&&x.verso)]);
        localStorage.removeItem("bancoiq_flash_pendentes");
        setMsg(`${pend.length} ${plural(pend.length,"card vindo","cards vindos")} da lei seca entrou no baralho.`);
      } }catch{}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);
  const [idx,setIdx] = useState(0); const [virado,setVirado] = useState(false);
  const [estudando,setEstudando] = useState(false);
  const [form,setForm] = useState<""|"manual"|"ia"|"importar">("");
  const [frente,setFrente] = useState(""); const [verso,setVerso] = useState("");
  const [disciplina,setDisciplina] = useState("");
  const [tipo,setTipo] = useState("prazo");
  const [editando,setEditando] = useState<string|null>(null);
  const [filtroBaralho,setFiltroBaralho] = useState("todos");
  const [tags,setTags] = useState("");
  const [criarOutro,setCriarOutro] = useState(false);
  const [abaEditor,setAbaEditor] = useState<"um"|"ia"|"omissao">("um");
  const [omissaoTexto,setOmissaoTexto] = useState("");
  const [leiIa,setLeiIa] = useState("cf88"); const [artigoIa,setArtigoIa] = useState("");
  const [qtdIa,setQtdIa] = useState(5); const [gerando,setGerando] = useState(false);
  const [msg,setMsg] = useState("");
  const [confirmandoExcluir,setConfirmandoExcluir] = useState<string|null>(null);
  const [cardExcluido,setCardExcluido] = useState<CardManual|null>(null);
  const [expandido,setExpandido] = useState<string|null>(null);
  const [colarCards,setColarCards] = useState("");
  const excluirCard = (c:CardManual)=>{
    setCardExcluido(c); setConfirmandoExcluir(null);
    if(c.id.startsWith("erro-")) setOcultos(o=>[...o,c.id]);
    else setManuais(ms=>ms.filter(m=>m.id!==c.id));
    setVirado(false); setIdx(0);
    setMsg("Card excluído do baralho."); };
  const desfazerExcluir = ()=>{ if(!cardExcluido) return;
    if(cardExcluido.id.startsWith("erro-"))
      setOcultos(o=>o.filter(id=>id!==cardExcluido.id));
    else setManuais(ms=>ms.some(m=>m.id===cardExcluido.id)?ms:[...ms,cardExcluido]);
    setCardExcluido(null); setMsg("Exclusão desfeita: o card voltou ao baralho."); };
  // repetição espaçada simples e real: sei avança 1→3→7→15 dias,
  // não sei volta para amanhã; vencidos entram primeiro no baralho.
  const [ocultos,setOcultos] = useLocal<string[]>(`bancoiq_flash_ocultos_${p.dono}`,[]);
  const [mostrarVersoPreview,setMostrarVersoPreview] = useState(false);
  useEffect(()=>{ setMostrarVersoPreview(false); },[form,editando]);
  const [agenda,setAgenda] = useLocal<Record<string,{etapa:number;vence:string}>>(
    `bancoiq_flash_agenda_${p.dono}`,{});
  const hoje = isoDia(new Date());
  const baralho = useMemo(()=>{
    const deErros = erros.map(q=>({ id:`erro-${q.id}`, frente:q.statement,
      verso:`Alternativa ${q.correct_option}${q.explanation?` — ${q.explanation}`:""}${q.legal_basis?`\nFundamentação: ${q.legal_basis}`:""}`,
      disciplina:`${rotuloAssunto(q.subject)} · ${rotuloAssunto(q.topic)}`, origem:"Dos meus erros" }));
    const todos = [...deErros.filter(c=>!ocultos.includes(c.id)), ...manuais];
    return todos.sort((a,b)=>{
      const va = agenda[a.id]?.vence ?? "0000", vb = agenda[b.id]?.vence ?? "0000";
      return va.localeCompare(vb); });
  },[erros,manuais,agenda,ocultos]);
  const vencidos = baralho.filter(c=>(agenda[c.id]?.vence ?? "0000")<=hoje).length;
  const cardAtual = baralho[idx % Math.max(1,baralho.length)];
  useEffect(()=>{ if(estudando&&baralho.length===0) setEstudando(false); },[estudando,baralho.length]);
  const responder = (sabe:boolean)=>{ if(!cardAtual) return;
    const etapaAtual = agenda[cardAtual.id]?.etapa ?? 0;
    const etapa = sabe ? Math.min(3,etapaAtual+1) : 0;
    const dias = sabe ? [1,3,7,15][etapa] : 1;
    const vence = new Date(); vence.setDate(vence.getDate()+dias);
    setAgenda(a=>({...a,[cardAtual.id]:{etapa,vence:isoDia(vence)}}));
    setMsg(sabe?`Boa. Esse card volta em ${dias} ${plural(dias,"dia","dias")}.`
      :"Sem problema: ele volta amanhã.");
    setVirado(false); setIdx(i=>i+1); };
  const criarManual = ()=>{ if(!frente.trim()||!verso.trim()) return;
    if(editando && !editando.startsWith("erro-")){
      setManuais(ms=>ms.map(m=>m.id===editando?{...m,frente:frente.trim(),verso:verso.trim(),
        disciplina:disciplina.trim()||"Meus cards",tipo,tags:tags.trim()}:m));
      setMsg("Card atualizado.");
    } else {
      if(editando) setOcultos(o=>[...o,editando]);
      setManuais(ms=>[...ms,{id:`manual-${Date.now()}`,frente:frente.trim(),
        verso:verso.trim(),disciplina:disciplina.trim()||"Meus cards",
        origem:editando?"Editado por mim":"Criado por mim",tipo,tags:tags.trim()}]);
      setMsg("Card criado e já no baralho.");
    }
    setFrente(""); setVerso(""); setEditando(null);
    if(!criarOutro || editando){ setDisciplina(""); setTags(""); setForm(""); } };
  const editarCard = (c:CardManual)=>{ setEditando(c.id); setFrente(c.frente);
    setVerso(c.verso); setDisciplina(c.disciplina); setTipo(c.tipo||"conceito"); setTags(c.tags||""); setAbaEditor("um");
    setForm("manual"); rolarParaTopo({top:0,behavior:"smooth"}); };
  const baixar = (nome:string, texto:string)=>{
    const url = URL.createObjectURL(new Blob([texto],{type:"text/plain;charset=utf-8"}));
    const a = document.createElement("a"); a.href=url; a.download=nome; a.click();
    URL.revokeObjectURL(url); };
  const exportar = ()=>{ baixar("meus-flashcards.txt",
      manuais.map(m=>`${m.frente.replace(/\n/g," ")}; ${m.verso.replace(/\n/g," ")}`).join("\n"));
    setMsg("Cards exportados em meus-flashcards.txt."); };
  const exportarAnki = ()=>{ baixar("meus-flashcards-anki.txt",
      "#separator:tab\n#html:false\n#tags column:3\n" +
      manuais.map(m=>[m.frente,m.verso,(m.tags||"").replace(/,/g," ")].join("\t").replace(/\n/g," ")).join("\n"));
    setMsg("Arquivo do Anki exportado: importe no Anki em Arquivo > Importar."); };
  const imprimir = ()=>{
    const w = window.open("","_blank"); if(!w){ setMsg("O navegador bloqueou a janela de impressão."); return; }
    const esc = (t:string)=>t.replace(/&/g,"&amp;").replace(/</g,"&lt;");
    w.document.write(`<html><head><title>Meus flashcards</title><style>
      body{font-family:Arial,sans-serif;padding:24px;color:#111}
      .card{border:1px solid #bbb;border-radius:12px;padding:14px;margin:0 0 12px;page-break-inside:avoid}
      .d{font-size:11px;text-transform:uppercase;color:#6d28d9;font-weight:bold}
      .f{font-weight:bold;margin:6px 0}.v{color:#333}</style></head><body>
      <h1>Meus flashcards</h1>${baralho.map(c=>`<div class="card"><div class="d">${esc(c.disciplina)}</div>
      <div class="f">${esc(c.frente)}</div><div class="v">${esc(c.verso)}</div></div>`).join("")}
      </body></html>`);
    w.document.close(); w.focus(); w.print(); };
  const importarTexto = (texto:string)=>{
    const novos:CardManual[] = texto.split("\n").map(l=>l.trim()).filter(Boolean)
       .filter(l=>!l.startsWith("#"))
      .map((l,i)=>{ const [f,v,tg] = l.split(/\t|;/).map(x=>x?.trim());
        return f&&v ? {id:`imp-${Date.now()}-${i}`,frente:f,verso:v,
          disciplina:"Importados",origem:"Importado",tags:tg||""} : null; })
      .filter(Boolean) as CardManual[];
    if(!novos.length){ setMsg("Não achei cards no arquivo. Use uma linha por card: frente; verso."); return; }
    setManuais(ms=>[...ms,...novos]); setForm("");
    setMsg(`${novos.length} ${plural(novos.length,"card importado","cards importados")}.`); };
  const criarComIa = async ()=>{
    setGerando(true); setMsg("");
    try{
      const r = await fetch(`${p.api}/lei-seca/${leiIa}/questoes/banco`,{method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({articles:artigoIa.trim(),quantidade:qtdIa})});
      const j = await r.json().catch(()=>({}));
      if(!r.ok) throw new Error(j.detail||"Não consegui gerar agora.");
      const qs = j.questions||j.questoes||[];
      if(!qs.length) throw new Error(j.aviso||"Nenhum card para esse artigo. Tente outro artigo.");
      const nomeLei = leisIa.find(([k])=>k===leiIa)?.[1]||"Lei seca";
      const { novos } = salvarFlashcardsIa(qs.map((q:any)=>({
        statement:q.statement||q.enunciado||"", options:q.options||{},
        answer:q.answer||q.correct_option||q.gabarito||"",
        explanation:q.explanation||q.comentario||"", artigo:q.artigo||`art. ${artigoIa.trim()}` })),
        { lei:nomeLei, labels:[`art. ${artigoIa.trim()}`], fonte:"banco" });
      try{ setManuais(JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${p.dono}`)||"[]")); }catch{}
      setForm("");
      setMsg(novos?`${novos} ${plural(novos,"card criado","cards criados")} do artigo ${artigoIa}, sem duplicar os que já existiam.`
        :"Essas questões já estavam nos seus flashcards — nada duplicado.");
    }catch(e:any){ setMsg(e.message||"Não consegui gerar agora. Tente de novo."); }
    finally{ setGerando(false); } };
  const leisIa:[string,string][] = [["cf88","Constituição Federal"],["lc80-1994","LC 80/1994 — Defensoria"],
    ["cdc","CDC — Consumidor"],["l14133","Lei 14.133 — Licitações"],["eca","ECA"],
    ["idoso","Estatuto da Pessoa Idosa"],["epd","Estatuto da PcD"],["mdp","Lei Maria da Penha"],
    ["lai","Lei de Acesso à Informação"],["lgpd","LGPD"]];
  return <div className="space-y-3.5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h1 className={titulo}>Flashcards</h1>
      <p className={sub}>Memória pura: texto de lei, prazo seco e conceito na frente, regra certa no verso. Questão errada pode virar card, mas o centro é o que você quer fixar.</p></div>
      <div className="flex shrink-0 flex-wrap gap-2">
        <button onClick={()=>{setAbaEditor("ia");setForm("ia");}} aria-expanded={form==="ia"}
          className="inline-flex items-center gap-1.5 rounded-full border border-violet-300 bg-white px-4 py-2.5 text-sm font-bold text-violet-800 transition hover:bg-violet-50">
          <Sparkles size={16}/> Criar do artigo</button>
        <button disabled={!baralho.length} onClick={()=>{setEstudando(true);setIdx(0);setVirado(false);}}
          className="inline-flex items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
          <Play size={16}/> Estudar{vencidos?` (${vencidos} ${plural(vencidos,"vencido","vencidos")})`:""}</button>
      </div>
    </div>
    {msg && <p role="status" className="flex flex-wrap items-center gap-2 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-900">
      <span className="min-w-0 flex-1 basis-48">{msg}</span>
      {cardExcluido && <button onClick={desfazerExcluir} className="font-bold text-violet-700 underline">Desfazer exclusão</button>}</p>}
    {(form==="manual"||form==="ia") && <div className="fixed inset-0 z-[70] grid items-start justify-items-center overflow-y-auto bg-slate-900/60 p-3 backdrop-blur-sm sm:place-items-center"
      onClick={()=>{setForm("");setEditando(null);}}>
      <div role="dialog" aria-modal="true" aria-label="Novo flashcard"
        className="entrada-cartao max-h-[calc(100dvh-24px)] w-full max-w-2xl overflow-y-auto overscroll-contain rounded-3xl p-5 shadow-2xl sm:p-6"
        onClick={e=>e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <div><div className="text-xl font-extrabold text-slate-900">
            {editando?"Editar flashcard":"Novo flashcard"}</div>
          <p className="mt-0.5 text-sm text-slate-500">Memória: lei, prazo seco, conceito ou pegadinha.</p></div>
          <button onClick={()=>{setForm("");setEditando(null);}} aria-label="Fechar editor"
            className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"><X size={17}/></button>
        </div>
        <div className="mt-4 grid gap-2.5 sm:grid-cols-[1fr_180px]">
          <label className="block text-sm font-semibold text-slate-700">Tópico
            <input autoFocus value={disciplina} onChange={e=>setDisciplina(e.target.value)} maxLength={80}
              list="flash-topicos" placeholder="Escolher ou escrever tópico"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/>
            <datalist id="flash-topicos">
              {[...new Set([...p.disciplinas,...manuais.map(m=>m.disciplina)])]
                .map(d=><option key={d} value={d}/>)}
            </datalist></label>
          <label className="block text-sm font-semibold text-slate-700">Tipo
            <select value={tipo} onChange={e=>setTipo(e.target.value)}
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm font-normal">
              <option value="prazo">Prazo / número seco</option>
              <option value="lei">Texto de lei / artigo</option>
              <option value="conceito">Conceito</option>
              <option value="excecao">Exceção / pegadinha</option>
            </select></label>
        </div>
        {!editando && <div className="mt-4 flex gap-1 rounded-full bg-slate-100 p-1" role="tablist" aria-label="Modo de criação">
          {([["um","Um card"],["ia","Criar do artigo"],["omissao","Omissão"]] as const).map(([id,rotulo])=>
            <button key={id} role="tab" aria-selected={abaEditor===id}
              onClick={()=>{setAbaEditor(id); setForm(id==="ia"?"ia":"manual");}}
              className={`flex-1 rounded-full px-3 py-2 text-sm font-bold transition ${abaEditor===id?"bg-violet-700 text-white shadow":"text-slate-600 hover:bg-white"}`}>
              {rotulo}</button>)}
        </div>}
        {abaEditor==="ia" && !editando ? <form className="mt-4 space-y-2.5" onSubmit={e=>{e.preventDefault();criarComIa();}}>
          <p className="text-sm leading-6 text-slate-600">Escolha a lei e o artigo: os cards nascem das questões etiquetadas daquele trecho, com gabarito comentado no verso. Grátis.</p>
          <div className="grid gap-2.5 sm:grid-cols-[1fr_140px_120px]">
            <select value={leiIa} onChange={e=>setLeiIa(e.target.value)} aria-label="Lei"
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm">
              {leisIa.map(([k,n])=><option key={k} value={k}>{n}</option>)}</select>
            <input value={artigoIa} onChange={e=>setArtigoIa(e.target.value)} maxLength={20}
              placeholder="Artigo (ex.: 5)" aria-label="Artigo"
              className="block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"/>
            <select value={qtdIa} onChange={e=>setQtdIa(Number(e.target.value))} aria-label="Quantidade"
              className="block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm">
              {[5,10,20].map(n=><option key={n} value={n}>{n} cards</option>)}</select>
          </div>
          <button type="submit" disabled={gerando||!artigoIa.trim()}
            className="inline-flex items-center gap-1.5 rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
            <Sparkles size={16}/> {gerando?"Gerando…":"Gerar cards"}</button>
        </form>
        : abaEditor==="omissao" && !editando ? <form className="mt-4 space-y-2.5" onSubmit={e=>{
            e.preventDefault();
            const m = omissaoTexto.match(/\{\{(.+?)\}\}/);
            if(!m){ setMsg("Marque a parte omitida com {{chaves}}."); return; }
            const frenteCloze = omissaoTexto.replace(/\{\{.+?\}\}/,"[ … ]");
            setManuais(ms=>[...ms,{id:`cloze-${Date.now()}`,frente:frenteCloze,
              verso:omissaoTexto.replace(/\{\{|\}\}/g,""),
              disciplina:disciplina.trim()||"Meus cards",origem:"Omissão",tipo,tags:tags.trim()}]);
            setOmissaoTexto(""); setMsg("Card de omissão criado.");
            if(!criarOutro) setForm(""); }}>
          <p className="text-sm leading-6 text-slate-600">Escreva a frase e marque com <b>{"{{chaves}}"}</b> a parte que some na frente e aparece no verso.</p>
          <textarea autoFocus value={omissaoTexto} onChange={e=>setOmissaoTexto(e.target.value)} rows={4} maxLength={700}
            placeholder="Ex.: O prazo da LAI é de {{20 dias}}, prorrogável por {{10 dias}}."
            aria-label="Frase com omissão entre chaves"
            className="block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"/>
          <label className="block text-sm font-semibold text-slate-700">Tags
            <input value={tags} onChange={e=>setTags(e.target.value)} maxLength={80}
              placeholder="prazos, LAI, pegadinha" className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/></label>
          <div className="flex flex-wrap items-center gap-2.5">
            <button type="submit" disabled={!omissaoTexto.includes("{{")}
              className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Criar card de omissão</button>
            <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input type="checkbox" checked={criarOutro} onChange={e=>setCriarOutro(e.target.checked)}
                className="h-5 w-5 accent-violet-600"/> Criar outro em seguida</label>
          </div></form>
        : <form className="mt-4 space-y-2.5" onSubmit={e=>{e.preventDefault();criarManual();}}>
          <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label="Formatação">
            {([["B","**","**","Negrito"],["I","*","*","Itálico"],["U","__","__","Sublinhado"],
               ["Marca","==","==","Marca-texto"]] as const).map(([rotulo,antes,depois,nome])=>
              <button key={nome} type="button" title={`${nome} no texto selecionado da frente ou do verso`}
                onClick={()=>{
                  const alvo = document.activeElement?.id==="flash-verso" ? "verso" : "frente";
                  const el = document.getElementById(`flash-${alvo}`) as HTMLTextAreaElement|null;
                  const valor = alvo==="verso" ? verso : frente;
                  const ini = el?.selectionStart ?? valor.length, fim = el?.selectionEnd ?? valor.length;
                  const sel = valor.slice(ini,fim) || "texto";
                  const novo = valor.slice(0,ini)+antes+sel+depois+valor.slice(fim);
                  if(alvo==="verso") setVerso(novo); else setFrente(novo); }}
                className="min-h-[36px] rounded-lg border border-slate-200 bg-white px-2.5 text-sm font-bold text-slate-700 hover:bg-violet-50">
                {rotulo}</button>)}
            {(["violeta","vermelho","verde","azul"] as const).map(cor=>
              <button key={cor} type="button" title={`Cor ${cor} no texto selecionado`}
                aria-label={`Aplicar cor ${cor}`}
                onClick={()=>{
                  const alvo = document.activeElement?.id==="flash-verso" ? "verso" : "frente";
                  const el = document.getElementById(`flash-${alvo}`) as HTMLTextAreaElement|null;
                  const valor = alvo==="verso" ? verso : frente;
                  const ini = el?.selectionStart ?? valor.length, fim = el?.selectionEnd ?? valor.length;
                  const sel = valor.slice(ini,fim) || "texto";
                  const novo = valor.slice(0,ini)+`[cor:${cor}]${sel}[/cor]`+valor.slice(fim);
                  if(alvo==="verso") setVerso(novo); else setFrente(novo); }}
                className="h-9 w-9 rounded-full border-2 border-black/10"
                style={{background:{violeta:"#8b5cf6",vermelho:"#ef4444",verde:"#10b981",azul:"#3b82f6"}[cor]}}/>)}
            <span className="ml-1 text-xs text-slate-500">selecione o texto e toque no formato</span>
          </div>
          <label className="block text-sm font-semibold text-slate-700">Frente
            <textarea id="flash-frente" value={frente} onChange={e=>setFrente(e.target.value)} rows={3} maxLength={600}
              placeholder="Ex.: Prazo da LAI para responder pedido de informação?"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/></label>
          <div className="flex justify-center">
            <button type="button" onClick={()=>{const f=frente;setFrente(verso);setVerso(f);}}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">
              <ArrowUpDown size={14} className="shrink-0"/> Trocar frente e verso</button></div>
          <label className="block text-sm font-semibold text-slate-700">Verso
            <textarea id="flash-verso" value={verso} onChange={e=>setVerso(e.target.value)} rows={3} maxLength={900}
              placeholder="Ex.: 20 dias, prorrogáveis por 10 com justificativa expressa — Lei 12.527/2011, art. 11, §2º"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/></label>
          <label className="block text-sm font-semibold text-slate-700">Tags
            <input value={tags} onChange={e=>setTags(e.target.value)} maxLength={80}
              placeholder="prazos, LAI, pegadinha"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/></label>
          {(frente||verso) && <div className="rounded-2xl bg-slate-50 p-3.5 text-sm leading-6">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">Pré-visualização</div>
            <div className="mt-1 font-semibold text-slate-900"><TextoFormatado texto={frente||"—"}/></div>
            {mostrarVersoPreview
              ? <div className="mt-1 text-slate-700"><TextoFormatado texto={verso||"—"}/></div>
              : <button type="button" onClick={()=>setMostrarVersoPreview(true)}
                  className="mt-1.5 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">
                  Mostrar o verso (sem spoiler até aqui)</button>}
            {mostrarVersoPreview && <button type="button" onClick={()=>setMostrarVersoPreview(false)}
              className="mt-1.5 text-xs font-bold text-violet-700 underline">Esconder o verso</button>}</div>}
          <div className="flex flex-wrap items-center gap-2.5">
            <button type="submit" disabled={!frente.trim()||!verso.trim()}
              className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
              {editando?"Salvar card":"Criar card"}</button>
            {!editando && <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
              <input type="checkbox" checked={criarOutro} onChange={e=>setCriarOutro(e.target.checked)}
                className="h-5 w-5 accent-violet-600"/> Criar outro em seguida</label>}
            <button type="button" onClick={()=>{setForm("");setEditando(null);}}
              className="rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
          </div></form>}
      </div>
    </div>}
    {form==="importar" && <div className={`${card} space-y-2.5`}>
      <div className="text-base font-bold text-slate-900">Importar cards</div>
      <p className="text-sm leading-6 text-slate-600">Arquivo de texto ou CSV, um card por linha: <b>frente; verso</b>. Também aceita colar abaixo.</p>
      <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-300 px-4 py-5 text-sm font-bold text-slate-700 transition hover:border-violet-400 hover:bg-violet-50">
        <Upload size={18}/> Escolher arquivo .txt ou .csv
        <input type="file" accept=".txt,.csv,.md,text/plain" className="hidden"
          onChange={async e=>{ const f=e.target.files?.[0]; if(f) importarTexto(await f.text()); }}/></label>
      <textarea rows={4} value={colarCards} onChange={e=>setColarCards(e.target.value)}
        placeholder={"Prazo da LAI; 20 dias, prorrogáveis por 10 com justificativa"}
        aria-label="Colar cards, um por linha"
        className="block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"/>
      <div className="flex flex-wrap gap-2">
        <button disabled={!colarCards.trim()} onClick={()=>importarTexto(colarCards)}
          className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Importar colados</button>
        <button onClick={()=>setForm("")}
          className="rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
      </div></div>}
    {baralho.length===0 && !estudando && p.history===null
      ? <div role="status" className="rounded-2xl bg-white px-5 py-8 text-center shadow-sm"><div className="text-lg font-extrabold text-slate-900">Carregando seus flashcards…</div><p className="mt-2 text-sm text-slate-600">Buscando os cards dos seus erros e os salvos neste aparelho/conta.</p></div>
      : baralho.length===0 && !estudando
      ? <div className="rounded-2xl bg-white px-5 py-8 text-center shadow-sm">
          <span className="mx-auto grid h-12 w-12 place-items-center rounded-3xl bg-violet-100 text-violet-700">
            <Layers size={24}/></span>
          <div className="mt-3 text-xl font-extrabold text-slate-900">Nenhum flashcard ainda</div>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">
            Coloque o que precisa entrar na cabeça: um prazo, um artigo,
            uma exceção. Frente pergunta, verso responde — e a repetição
            espaçada traz de volta antes de você esquecer.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            <button onClick={()=>{setAbaEditor("um");setForm("manual");}}
              className="inline-flex items-center gap-1.5 rounded-full bg-violet-700 px-5 py-3 text-sm font-bold text-white hover:bg-violet-800">
              <Plus size={16}/> Criar primeiro card</button>
            <button onClick={()=>setForm("importar")}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-5 py-3 text-sm font-bold text-slate-800 hover:bg-violet-50">
              <Upload size={16}/> Importar</button>
            <button onClick={()=>{setAbaEditor("ia");setForm("ia");}}
              className="inline-flex items-center gap-1.5 rounded-full border border-violet-300 bg-white px-5 py-3 text-sm font-bold text-violet-800 hover:bg-violet-50">
              <Sparkles size={16}/> Criar do artigo</button>
          </div></div>
      : estudando && cardAtual
      ? <div className="mx-auto w-full max-w-2xl">
          <div className="mb-2 flex flex-wrap justify-between gap-2 text-xs font-semibold text-slate-600">
            <span>Card {(idx%baralho.length)+1} de {baralho.length} · {vencidos} {plural(vencidos,"vencido","vencidos")} hoje</span>
            <button onClick={()=>setEstudando(false)} className="font-bold text-violet-700 underline">Voltar ao baralho</button></div>
          <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-slate-200">
            <div className="h-full rounded-full bg-violet-600 transition-all"
              style={{width:`${Math.round(((idx%baralho.length)+1)/baralho.length*100)}%`}}/></div>
          <div className="flash-3d">
          <button onClick={()=>setVirado(v=>!v)}
            aria-label={virado?"Voltar para a frente do card":"Virar o card e ver o verso"}
            className={`flash-3d-inner block w-full text-left ${virado?"virado":""}`}>
            <span className="flash-face block rounded-3xl border-2 border-violet-200 bg-white p-5 shadow-md sm:p-6">
              <span className="flex flex-wrap items-center justify-between gap-2">
                <span className="min-w-0 break-words text-xs font-bold uppercase tracking-wider text-violet-700">{cardAtual.disciplina}</span>
                <span className="shrink-0 rounded-full bg-violet-100 px-2.5 py-1 text-[11px] font-bold text-violet-800">FRENTE · {cardAtual.origem}</span>
              </span>
              <span className="mt-4 block whitespace-pre-line break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg">
                <TextoFormatado texto={cardAtual.frente}/></span>
              <span className="mt-5 flex items-center gap-2 text-sm font-semibold text-violet-700">
                <RotateCcw size={16}/> Toque para virar a carta e ver o gabarito comentado</span>
            </span>
            <span className="flash-face flash-face-verso block rounded-3xl border-2 border-emerald-300 bg-emerald-50 p-5 shadow-md sm:p-6">
              <span className="flex flex-wrap items-center justify-between gap-2">
                <span className="min-w-0 break-words text-xs font-bold uppercase tracking-wider text-emerald-800">{cardAtual.disciplina}</span>
                <span className="shrink-0 rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white">VERSO · GABARITO</span>
              </span>
              <span className="mt-4 block whitespace-pre-line break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg">
                <TextoFormatado texto={cardAtual.verso}/></span>
              <span className="mt-5 flex items-center gap-2 text-sm font-semibold text-emerald-800">
                <RotateCcw size={16}/> Toque para voltar à frente</span>
            </span>
          </button>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button onClick={()=>editarCard(cardAtual as CardManual)}
              className="rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-bold text-slate-700 hover:bg-violet-50">Editar card</button>
            {confirmandoExcluir===cardAtual.id
              ? <span className="flex flex-wrap items-center gap-1.5 text-xs font-bold">
                  <span className="text-red-700">Excluir este card?</span>
                  <button onClick={()=>excluirCard(cardAtual as CardManual)}
                    className="rounded-full bg-red-600 px-3 py-2 text-white">Sim, excluir</button>
                  <button onClick={()=>setConfirmandoExcluir(null)}
                    className="rounded-full border border-slate-300 bg-white px-3 py-2 text-slate-700">Não</button></span>
              : <button onClick={()=>setConfirmandoExcluir(cardAtual.id)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-white px-4 py-2 text-xs font-bold text-red-700 hover:bg-red-50">
                  <Trash2 size={14}/> Excluir card</button>}
          </div>
          {virado && <div className="mt-4 grid grid-cols-2 gap-3">
            <button onClick={()=>responder(false)}
              className="rounded-full border border-red-200 bg-white py-3.5 text-sm font-bold text-red-700 hover:bg-red-50">Não sei ainda</button>
            <button onClick={()=>responder(true)}
              className="rounded-full bg-emerald-600 py-3.5 text-sm font-bold text-white hover:bg-emerald-700">Sei</button>
          </div>}
        </div>
      : <div className="space-y-3">
          <div className="grid gap-2.5 sm:grid-cols-3">
            {[[`${baralho.length}`,plural(baralho.length,"card no baralho","cards no baralho")],[`${vencidos}`,plural(vencidos,"vencido para hoje","vencidos para hoje")],
              [`${erros.length}`,plural(erros.length,"nascido dos seus erros","nascidos dos seus erros")]].map(([v,r])=>
              <div key={r} className="kpi-card rounded-2xl bg-white shadow-sm">
                <div className="kpi-valor">{v}</div><div className="kpi-rotulo">{r}</div></div>)}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={()=>{setAbaEditor("um");setForm("manual");}}
              className="inline-flex items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800">
              <Plus size={16}/> Novo card</button>
            <button onClick={()=>setForm("importar")}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-violet-50">
              <Upload size={16}/> Importar</button>
            {manuais.length>0 && <>
              <button onClick={exportar}
                className="rounded-full border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-violet-50">
                Exportar</button>
              <button onClick={exportarAnki}
                className="rounded-full border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-violet-50">
                Exportar p/ Anki</button>
              <button onClick={imprimir}
                className="rounded-full border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-violet-50">
                Imprimir</button></>}
            <select value={filtroBaralho} onChange={e=>setFiltroBaralho(e.target.value)}
              aria-label="Baralho por disciplina"
              className="block w-full min-w-0 max-w-full rounded-full border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-semibold sm:ml-auto sm:w-auto">
              <option value="todos">Todos os baralhos</option>
              {[...new Set(baralho.map(c=>c.disciplina))].map(d=>
                <option key={d} value={d}>{d} ({baralho.filter(c=>c.disciplina===d).length})</option>)}
            </select>
          </div>
          {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).length===0
            ? <p className="rounded-2xl bg-white px-4 py-5 text-center text-sm text-slate-600 shadow-sm">
                Nenhum card neste baralho. <button onClick={()=>setFiltroBaralho("todos")} className="font-bold text-violet-700 underline">Ver todos os baralhos</button></p>
            : <>
          <ul className="grid items-start gap-2.5 md:grid-cols-2 xl:grid-cols-3">
            {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).slice(0,60).map(c=><li key={c.id}
              className="card-interativo flex min-h-[96px] flex-col rounded-2xl bg-white p-4 shadow-sm">
              <span className="flex items-center justify-between gap-2">
                <span className="titulo-assunto titulo-assunto-2 min-w-0 text-xs font-bold uppercase tracking-wider text-violet-700" title={c.disciplina}>{c.disciplina}</span>
                <span className="shrink-0 rounded-full bg-violet-100 px-2 py-0.5 text-[11px] font-bold text-violet-800">{(c as CardManual).tipo ? {prazo:"prazo seco",lei:"lei",conceito:"conceito",excecao:"pegadinha"}[(c as CardManual).tipo!] || c.origem : c.origem}</span></span>
              <span className={`mt-2 whitespace-pre-line break-words text-sm font-semibold leading-6 text-slate-900 ${expandido===c.id?"":"line-clamp-4"}`}><TextoFormatado texto={c.frente}/></span>
              {c.frente.length>220 && <button onClick={()=>setExpandido(expandido===c.id?null:c.id)}
                aria-expanded={expandido===c.id}
                className="mt-1 self-start text-xs font-bold text-violet-700 underline">
                {expandido===c.id?"Mostrar menos":"Ver enunciado completo"}</button>}
              <span className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-2.5 text-xs text-slate-500">
                <span>{agenda[c.id] ? `volta em ${agenda[c.id].vence.split("-").reverse().join("/")}` : "novo no baralho"}</span>
                <span className="flex flex-wrap items-center gap-1">
                  <button onClick={()=>editarCard(c as CardManual)}
                    className="rounded-full px-2.5 py-1.5 text-xs font-bold text-violet-700 hover:bg-violet-50">Editar</button>
                  {confirmandoExcluir===c.id
                    ? <><span className="font-bold text-red-700">Excluir?</span>
                      <button onClick={()=>excluirCard(c as CardManual)}
                        className="rounded-full bg-red-600 px-2.5 py-1.5 text-xs font-bold text-white">Sim</button>
                      <button onClick={()=>setConfirmandoExcluir(null)}
                        className="rounded-full border border-slate-300 px-2.5 py-1.5 text-xs font-bold text-slate-700">Não</button></>
                    : <button onClick={()=>setConfirmandoExcluir(c.id)}
                        aria-label="Excluir card" className="inline-flex items-center gap-1 rounded-full px-2.5 py-1.5 text-xs font-bold text-red-700 hover:bg-red-50">
                        <Trash2 size={15}/> Excluir</button>}</span>
              </span></li>)}
          </ul>
          {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).length>60 &&
            <p className="text-xs text-slate-500">Mostrando os primeiros 60 de {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).length} cards deste baralho — filtre por disciplina para ver o resto.</p>}
          </>}
        </div>}
  </div>;
}

function Vespera(p:Props & {dias:number}){
  const [semanas,setSemanas] = useLocal<number>(`bancoiq_vespera_semanas_${p.dono}`,2);
  const abreEm = semanas*7; const temData = !!p.concurso?.dataProva; const aberta = temData && p.dias<=abreEm;
  const erros = p.history?.error_ids?.length ?? 0;
  const errosPorDisciplina = (()=>{ const ids=new Set(p.history?.error_ids??[]);
    const m=new Map<string,number>();
    p.questions.forEach(q=>{ if(ids.has(q.id)){ const d=rotuloAssunto(q.subject);
      m.set(d,(m.get(d)??0)+1); } });
    return [...m.entries()].sort((a,b)=>b[1]-a[1]).slice(0,5); })();
  return <div className="space-y-4">
    <div><h1 className={titulo}>Revisão de véspera</h1><p className={sub}>A lista final: seus erros, prazos secos e artigos que mais caem, reunidos perto da prova.</p></div>
    <div className="grid items-start gap-4 lg:grid-cols-[1fr_320px]">
      <div className={card}>
        <div className="flex flex-wrap items-center gap-4">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-violet-100 text-violet-700"><Flag size={24}/></span>
          <div className="min-w-0 flex-1 basis-64">
            <div className="text-xl font-extrabold text-slate-900">{!temData?"Aguardando a data da prova":aberta?"Aberta — reta final!":`Abre em ${Math.max(0,p.dias-abreEm)} ${plural(Math.max(0,p.dias-abreEm),"dia","dias")}`}</div>
            <p className="mt-1 text-sm leading-6 text-slate-600">
              {!temData ? "A data da prova ainda não está definida no seu concurso: quando ela existir, a lista de véspera abre nas semanas finais; até lá, ela só acumula seus erros, grifos e revisões vencidas."
              : aberta ? "Chegou a hora de revisar só o que você erra e os números secos. Nada de matéria nova."
              : `${p.dias===1?"Falta 1 dia":`Faltam ${p.dias} dias`} para a prova prevista em ${dataProvaBR(p.concurso ?? null)}. A lista abre ${semanas} ${plural(semanas,"semana","semanas")} antes, montada dos seus erros, grifos e revisões vencidas — até lá, ela só acumula.`}</p>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-2.5 text-center">
          {[["Erros registrados",String(erros)],["Dias até a prova",temData?String(p.dias):"—"],["Abre faltando",`${abreEm} ${plural(abreEm,"dia","dias")}`]].map(([r,v])=>
            <div key={r} className="rounded-xl bg-violet-50 p-3"><div className="break-words text-[11px] font-semibold uppercase tracking-wider text-violet-700">{r}</div><div className="mt-1 text-xl font-extrabold text-slate-900">{v}</div></div>)}
        </div>
        {errosPorDisciplina.length>0 && <div className="mt-4">
          <div className="text-sm font-bold text-slate-900">O que já está acumulado para a véspera</div>
          <ul className="mt-2 space-y-1.5">{errosPorDisciplina.map(([d,n])=>
            <li key={d} className="flex items-center justify-between gap-2 text-sm">
              <span className="min-w-0 break-words font-medium text-slate-800">{d}</span>
              <span className="shrink-0 rounded-full bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700">{n} {plural(n,"erro","erros")}</span></li>)}</ul></div>}
        {p.concurso?.preset==="dpe-pb" && <div className="mt-4">
          <div className="text-sm font-bold text-slate-900">Números secos da véspera</div>
          <ul className="mt-2 grid gap-1.5 text-sm sm:grid-cols-2">
            {[["LAI","20 dias, +10 com justificativa"],["EC 80/2014","Defensoria em 8 anos"],["CDC","30 dias não durável · 90 durável"],["Maria da Penha","juiz decide em 48h"],["Idoso","80+ antes de 60+ · transporte 65+"],["Tratado DH","3/5 em 2 turnos = emenda"]].map(([a,b])=>
              <li key={a} className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2">
                <b className="shrink-0 text-slate-800">{a}</b><span className="text-right text-slate-600">{b}</span></li>)}
          </ul>
        </div>}
        {erros>0
          ? <button onClick={()=>p.revisarQuestoes(p.history!.error_ids,"Revisão de véspera — seus erros")}
              className="mt-4 rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">
              {aberta?(erros===1?"Revisar meu erro agora":"Revisar meus erros agora"):`Revisar ${erros===1?"meu":"meus"} ${erros} ${plural(erros,"erro","erros")} agora, antes da abertura`}</button>
          : <p className="mt-4 text-sm leading-6 text-slate-600">Nenhum erro registrado ainda — a lista de véspera nasce dos seus erros. <button onClick={()=>p.ir("resolver")} className="font-bold text-violet-700 underline">Resolver questões</button> para alimentá-la.</p>}
      </div>
      <div className={card}>
        <div className="font-bold text-slate-900">Quando abrir</div>
        <label className="mt-3 block text-sm text-slate-600">Semanas antes da prova
          <select value={semanas} onChange={e=>setSemanas(Number(e.target.value))}
            className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2.5">
            {[1,2,3,4].map(n=><option key={n} value={n}>{n} {plural(n,"semana","semanas")} antes</option>)}</select></label>
        <p className="mt-3 text-xs leading-5 text-slate-500">Na reta final: só erro, prazo seco e artigo que mais cai. Sono protegido vale mais que matéria nova.</p>
        <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="text-sm font-bold text-slate-900">Enquanto não abre</div>
          <div className="mt-2 grid gap-1.5">
            <button onClick={()=>p.ir("flashcards")} className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Fixar prazos nos flashcards</button>
            <button onClick={p.abrirLei} className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Grifar artigos na lei seca</button>
            <button onClick={()=>p.ir("erros")} className="rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Alimentar a lista no quadro de erros</button>
          </div>
        </div>
      </div>
    </div>
  </div>;
}

function Revisoes(p:Props & {revisao:any}){
  const r = p.revisao;
  const [diaSel,setDiaSel] = useState(()=>isoDia(new Date()));
  const vencidas = r?.vencidas ?? 0;
  const proximaBruta = (r?.proxima ?? r?.proxima_data) ? String(r.proxima ?? r.proxima_data).slice(0,10) : null;
  // Vencida manda: "próxima" nunca contradiz vencida com "nada agendado".
  const proximaIso = vencidas>0 ? isoDia(new Date())
    : proximaBruta && proximaBruta>isoDia(new Date()) ? proximaBruta : null;
  const idsVencidas: number[] = ((Array.isArray(r?.questoes) && r.questoes.length
      ? r.questoes.map((q:any)=>q?.id)
      : r?.ids ?? r?.question_ids ?? r?.vencidas_ids ?? []) as any[])
    .filter((x:any)=>Number.isFinite(Number(x))).map(Number);
  const revisarAgora = ()=>{ if(idsVencidas.length)
      p.revisarQuestoes(idsVencidas,"Revisões vencidas de hoje"); else p.ir("erros"); };
  const contagens: Record<string,number> = {};
  if (vencidas>0) contagens[isoDia(new Date())] = vencidas;
  else if (proximaIso) contagens[proximaIso] = 1;
  return <div className="space-y-4">
    <div><h1 className={titulo}>Revisões</h1><p className={sub}>Repetição espaçada dos seus erros: 1, 3, 7 e 15 dias.</p></div>
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      <Kpi rotulo="Vencidas hoje" valor={r?String(r.vencidas??0):"carregando"} dica={r?((r.vencidas??0)>0?"revisar hoje é o que fixa":"nada vencido agora"):"buscando sua fila…"}/>
      <Kpi rotulo="Na fila" valor={r?String(r.total_fila??r.total??r.na_fila??0):"carregando"} dica={r?`${plural(r.total_fila??r.total??r.na_fila??0,"questão","questões")} na repetição espaçada`:"questões na repetição espaçada"}/>
      <Kpi rotulo="Erros registrados" valor={String(p.history?.error_ids?.length??0)} dica={(p.history?.error_ids?.length??0)?"alimentam a fila e a véspera":"aparece quando você errar a primeira questão"}/>
      <Kpi rotulo="Próxima revisão" valor={vencidas>0?"Hoje":proximaIso?new Date(proximaIso+"T12:00:00").toLocaleDateString("pt-BR"):null}
        dica={vencidas>0?`${vencidas} ${plural(vencidas,"vencida esperando","vencidas esperando")}.`
          : proximaIso?"Revisão agendada para esse dia."
          : r?"Nada agendado: errou, entra na fila.":"Carregando a fila de revisão…"}/>
    </div>
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex items-center gap-2 font-bold"><Flame size={18} className="shrink-0 text-violet-600"/> Fila de hoje</div>
        {(r?.vencidas??0)>0
          ? <><p className="mt-3 text-sm leading-6 text-slate-600">{r.vencidas} {plural(r.vencidas,"questão vencida esperando","questões vencidas esperando")}. Revisar hoje é o que fixa.</p>
            <button onClick={revisarAgora} className="mt-4 flex items-center gap-2 rounded-full bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700"><RotateCcw size={16}/> Revisar agora</button></>
          : <p className="mt-3 text-sm leading-6 text-slate-600">{r?<>Nenhuma revisão vencida agora{(r.total_fila??0)>0?<> — {r.total_fila} {plural(r.total_fila,"questão","questões")} na fila{proximaIso?<>, próxima em <b>{new Date(proximaIso+"T12:00:00").toLocaleDateString("pt-BR")}</b></>:""}</>:""}. Responda questões da matéria do dia: o que você errar entra aqui sozinho.</>:"Carregando sua fila de revisão…"}</p>}
        {(r?.vencidas??0)===0 && <button onClick={()=>p.ir("erros")} className="mt-4 flex items-center gap-2 rounded-full border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ListChecks size={16}/> Quadro de erros</button>}
        <div className="mt-5 grid grid-cols-4 gap-1.5 text-center" aria-label="Intervalos da repetição espaçada">
          {[["1 dia","errou, volta"],["3 dias","acertou"],["7 dias","fixando"],["15 dias","quase lá"]].map(([d,t])=>
            <div key={d} className="rounded-xl bg-violet-50 px-1 py-2.5">
              <div className="text-sm font-extrabold text-violet-900">{d}</div>
              <div className="mt-0.5 text-[11px] leading-4 text-slate-600">{t}</div></div>)}
        </div>
      </div>
      <div className={card}>
        <Calendario selecionado={diaSel} onSelecionar={setDiaSel} contagens={contagens}
          destaque={p.concurso?.dataProva || ""}
          legenda={`Ponto = revisão vencida ou próxima agendada.${p.concurso?.dataProva ? ` Vermelho = prova em ${dataProvaBR(p.concurso)}.` : ""}`}/>
        <div className="mt-3 border-t border-slate-100 pt-3" aria-live="polite">
          <div className="text-sm font-bold text-slate-900">{diaSel===isoDia(new Date())?"Hoje":new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR",{day:"numeric",month:"long"})}</div>
          {diaSel===isoDia(new Date()) && vencidas>0
            ? <><p className="mt-1 text-sm leading-6 text-slate-600">{vencidas} {plural(vencidas,"revisão vencida esperando","revisões vencidas esperando")} neste dia.</p>
              <button onClick={revisarAgora} className="mt-2 rounded-full bg-violet-600 px-4 py-2 text-sm font-semibold text-white hover:bg-violet-700">Revisar agora</button></>
            : diaSel===proximaIso && vencidas===0
            ? <p className="mt-1 text-sm leading-6 text-slate-600">Próxima revisão agendada para este dia{(r?.total_fila??0)>0?` · ${r.total_fila} ${plural(r.total_fila,"questão","questões")} na fila`:""}.</p>
            : <p className="mt-1 text-sm leading-6 text-slate-600">Nenhuma revisão agendada para este dia{diaSel===p.concurso?.dataProva?" — é o dia da prova":""}. Errou uma questão, ela entra na fila de 1, 3, 7 e 15 dias.</p>}
        </div>
      </div>
    </div>
  </div>;
}

/* Dashboard só de questões geradas por IA (Estatísticas): métricas
   reais registradas na geração/resposta, sincronizadas pela conta.
   Nada de número inventado: sem geração, estado vazio honesto. */
export function DashboardIa({ dono, irFlashcards }: { dono: string; irFlashcards: () => void }) {
  const [tick, setTick] = useState(0);
  useEffect(()=>{ converterHistoricoIa(); setTick(t=>t+1); },[]);
  useEffect(() => {
    const ao = () => setTick(t => t + 1);
    window.addEventListener("bancoiq:estado-sincronizado", ao);
    window.addEventListener("focus", ao);
    const t = window.setInterval(() => { if (!document.hidden) ao(); }, 20000);
    return () => { window.removeEventListener("bancoiq:estado-sincronizado", ao);
      window.removeEventListener("focus", ao); window.clearInterval(t); };
  }, []);
  const dados = useMemo(() => {
    void tick;
    const m = lerMetricasIa(dono);
    let cards: CardManual[] = [], agenda: Record<string, { etapa: number; vence: string }> = {};
    try { cards = JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${dono}`) || "[]"); } catch {}
    try { agenda = JSON.parse(localStorage.getItem(`bancoiq_flash_agenda_${dono}`) || "{}"); } catch {}
    const cardsIa = cards.filter(c => c.id.startsWith("ia-"));
    const hoje = isoDia(new Date());
    const vencidos = cardsIa.filter(c => (agenda[c.id]?.vence ?? "0000") <= hoje).length;
    const respostas = Object.values(m.respostas);
    const acertos = respostas.filter(r => r.correta).length;
    const porLei = new Map<string, { lei: string; geradas: number; resp: number; acertos: number }>();
    Object.values(m.geradas).forEach(g => {
      const x = porLei.get(g.lei) || { lei: g.lei, geradas: 0, resp: 0, acertos: 0 };
      x.geradas++; porLei.set(g.lei, x); });
    respostas.forEach(r => {
      const x = porLei.get(r.lei) || { lei: r.lei, geradas: 0, resp: 0, acertos: 0 };
      x.resp++; if (r.correta) x.acertos++; porLei.set(r.lei, x); });
    const seteDias = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(); d.setDate(d.getDate() - (6 - i));
      const iso = isoDia(d);
      const doDia = respostas.filter(r => isoDia(new Date(r.em)) === iso);
      return { iso, rotulo: d.toLocaleDateString("pt-BR", { weekday: "short" }).replace(".", ""),
        resp: doDia.length, acertos: doDia.filter(r => r.correta).length }; });
    return { geradas: Math.max(Object.keys(m.geradas).length, cardsIa.length),
      respondidas: respostas.length, acertos, erros: respostas.length - acertos,
      sessoes: Object.keys(m.sessoes).length, cardsIa: cardsIa.length, vencidos,
      porLei: [...porLei.values()].sort((a, b) => b.geradas - a.geradas), seteDias };
  }, [dono, tick]);
  const taxa = dados.respondidas ? Math.round(dados.acertos / dados.respondidas * 100) : null;
  const maxDia = Math.max(1, ...dados.seteDias.map(d => d.resp));
  return <div className={card}>
    <div className="flex flex-wrap items-start justify-between gap-2">
      <div><h2 className="flex items-center gap-2 font-bold text-slate-900">
        <Sparkles size={18} className="shrink-0 text-violet-600"/> Questões geradas por IA</h2>
      <p className="mt-0.5 text-xs text-slate-500">Só o treino gerado na lei seca (IA e banco de inéditas), separado do progresso oficial. Toda questão gerada vira flashcard automaticamente.</p></div>
      <button onClick={irFlashcards}
        className="shrink-0 rounded-full bg-violet-700 px-4 py-2 text-xs font-bold text-white hover:bg-violet-800">
        Revisar flashcards{dados.vencidos ? ` (${dados.vencidos} ${plural(dados.vencidos,"vencido","vencidos")})` : ""}</button>
    </div>
    {dados.geradas === 0
      ? <p className="mt-3 text-sm leading-6 text-slate-600">Nenhuma questão gerada ainda. Abra uma lei no Acervo, selecione o artigo e toque em <b>Gerar IA</b> — as métricas e os flashcards nascem daí, com dados reais.</p>
      : <>
      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-6">
        {([[dados.geradas, plural(dados.geradas,"questão gerada","questões geradas")], [dados.respondidas, plural(dados.respondidas,"respondida","respondidas")],
           [taxa === null ? "—" : `${taxa}%`, "taxa de acerto"],
           [`${dados.acertos}/${dados.erros}`, "acertos / erros"],
           [dados.sessoes, plural(dados.sessoes,"sessão de geração","sessões de geração")],
           [dados.cardsIa, plural(dados.cardsIa,"flashcard de IA","flashcards de IA")]] as const).map(([v, r]) =>
          <div key={r} className="rounded-2xl bg-violet-50 px-3 py-3 text-center">
            <div className="text-xl font-extrabold tabular-nums text-violet-950">{v}</div>
            <div className="mt-0.5 text-[11px] font-semibold uppercase tracking-wide text-violet-700">{r}</div>
          </div>)}
      </div>
      {dados.respondidas > 0 && <div className="mt-4">
        <div className="flex flex-wrap justify-between gap-2 text-sm font-bold">
          <span className="text-emerald-700">Acertadas: {dados.acertos}</span>
          <span className="text-red-700">Erradas: {dados.erros}</span></div>
        <div className="mt-1.5 flex h-4 overflow-hidden rounded-full bg-slate-100" role="img"
          aria-label={`${dados.acertos} ${plural(dados.acertos,"questão acertada","questões acertadas")} e ${dados.erros} ${plural(dados.erros,"errada","erradas")} nas geradas por IA`}>
          <div className="bg-emerald-500 transition-all" style={{width:`${dados.acertos/dados.respondidas*100}%`}}/>
          <div className="bg-red-500 transition-all" style={{width:`${dados.erros/dados.respondidas*100}%`}}/>
        </div></div>}
      {dados.respondidas > 0 && dados.respondidas < 30 &&
        <p className="mt-2 text-xs text-slate-500">Amostra pequena ({dados.respondidas} {plural(dados.respondidas, "resposta", "respostas")}): a taxa firma a partir de umas 30.</p>}
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div>
          <div className="text-sm font-bold text-slate-900">Por lei</div>
          <div className="mt-2 space-y-2.5">{dados.porLei.map(l => {
            const p = l.resp ? Math.round(l.acertos / l.resp * 100) : null;
            return <div key={l.lei}>
              <div className="flex flex-wrap items-baseline justify-between gap-x-2 text-sm">
                <span className="min-w-0 break-words font-medium text-slate-700">{l.lei}</span>
                <b className="tabular-nums">{p === null ? "sem respostas" : `${p}%`}
                  <span className="text-xs font-normal text-slate-400"> · {l.acertos}/{l.resp} {plural(l.resp,"respondida","respondidas")} · {l.geradas} {plural(l.geradas,"gerada","geradas")}</span></b></div>
              <div className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full rounded-full ${p === null ? "bg-slate-200" : p < 50 ? "bg-red-500" : p < 70 ? "bg-amber-500" : "bg-emerald-500"}`}
                  style={{ width: `${p ?? 0}%` }}/></div>
            </div>; })}</div>
        </div>
        <div>
          <div className="text-sm font-bold text-slate-900">Respostas nos últimos 7 dias</div>
          <div className="mt-2 flex h-28 items-end gap-2" role="img"
            aria-label={dados.seteDias.map(d => `${d.rotulo}: ${d.resp} ${plural(d.resp,"resposta","respostas")}, ${d.acertos} ${plural(d.acertos,"acerto","acertos")}`).join("; ")}>
            {dados.seteDias.map(d => <div key={d.iso} className="flex min-w-0 flex-1 flex-col items-center gap-1">
              <span className="text-[11px] font-bold tabular-nums text-slate-600">{d.resp || ""}</span>
              <div className="flex w-full max-w-[44px] flex-col justify-end overflow-hidden rounded-t-lg bg-violet-100"
                style={{ height: `${Math.max(6, d.resp / maxDia * 72)}px` }}>
                <div className="bg-emerald-500" style={{ height: d.resp ? `${d.acertos / d.resp * 100}%` : 0 }}/>
              </div>
              <span className="text-[11px] font-semibold capitalize text-slate-500">{d.rotulo}</span>
            </div>)}
          </div>
          <p className="mt-1 text-[11px] text-slate-500">Verde = acertos dentro das respostas do dia.</p>
        </div>
      </div></>}
  </div>;
}
