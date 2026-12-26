"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { mensagemErro } from "../lib/erroApi";
import { rolarParaTopo } from "../lib/rolagem";
import { salvarFlashcardsIa, lerMetricasIa, converterHistoricoIa } from "../lib/flashcardsIa";
import Pie, { OK_COLOR, ERR_COLOR } from "./Pie";
import { CRONOGRAMA, diaVigente, concluidosCronograma, naoEstudouCronograma, registrosNaoEstudouCronograma, isoLocal, dataCompleta, numeroDiaCronograma } from "../lib/cronograma";
import { dataProvaBR, diasAteProva as diasDoConcurso, rotuloConcurso, materiasDoConcurso, gradeSemanaConta, concursoValido, disciplinaEditalDpe, type Concurso } from "../lib/concurso";
import { frenteCurtaErro, versoCurtoErro } from "../lib/cartaoErro";
import { Target, CalendarDays, Clock3, ListChecks, Play, Plus, Search, BookOpen, Layers, RotateCcw, Check, Sparkles, Trash2, Flag, Flame, FileText, Upload, ChevronLeft, ChevronRight, X, ArrowUpDown } from "lucide-react";

export type TelaNova = "objetivos"|"planejamento"|"sessoes"|"mural"|"estante"|"flashcards"|"vespera"|"revisoes";
type Q = { id:number; subject:string; topic:string; statement:string; correct_option:string|null; explanation:string; legal_basis:string; option_a?:string; option_b?:string; option_c?:string; option_d?:string; option_e?:string; contexto?:string; enunciado?:string };
type Props = {
  tela: TelaNova; api:string; authToken:string; dono:string;
  urlComAluno:(u:string)=>string;
  stats:any; questions:Q[]; sources:any[]; history:{answered_ids:number[];error_ids:number[];tentativas_total?:number;tentativas_hoje?:number;tentativas_semana?:number}|null;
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
const card = "tn-card min-w-0 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,.04)] sm:p-5";
const titulo = "titulo-conteudo text-[20px] font-bold leading-7 tracking-tight text-slate-900 sm:text-[24px] sm:leading-8";
const sub = "mt-1 max-w-2xl text-sm leading-5 text-slate-500";

/* Redesign premium grupo B (v17.18w-design-b): sistema unico e escopado
   nestas telas. Grid 4/8, cards raio 16 com borda fina, botoes 44-48
   raio 12, icones finos 16-18, KPI compacto, sem cartao dentro de
   cartao. Nenhuma funcao muda: so proporcao, alinhamento e respiro. */
const TN_CSS = `
.tn-premium{font-size:14px;line-height:20px;color:#0f172a}
.tn-premium>div{display:flex;flex-direction:column;gap:16px}
.tn-premium>div>*{margin-top:0!important;margin-bottom:0!important;min-width:0}
.tn-premium .tn-card,.tn-premium .rounded-2xl.bg-white,.tn-premium .rounded-3xl.bg-white{border-radius:16px;border:1px solid rgba(148,163,184,.32);box-shadow:0 1px 2px rgba(15,23,42,.04),0 12px 28px -24px rgba(15,23,42,.35)}
.tn-premium .bg-white .bg-white:not(input):not(select):not(textarea):not(button){box-shadow:none;border-color:rgba(148,163,184,.22);background:#f8fafc}
.tn-premium button{min-height:44px;border-radius:12px;font-size:14px;line-height:20px}
.tn-premium button.rounded-2xl,.tn-premium button.rounded-3xl{border-radius:16px}
.tn-premium button.rounded-full{border-radius:12px}
.tn-premium button.h-11{width:44px;height:44px;min-height:44px;padding:0}
.tn-premium button.text-xs{font-size:12px;line-height:16px}
.tn-premium .grid-cols-7 button{padding-left:2px;padding-right:2px}
.tn-premium svg.lucide{width:17px;height:17px;stroke-width:1.8;flex-shrink:0}
.tn-premium input,.tn-premium select{min-height:44px;border-radius:12px;font-size:16px}
.tn-premium textarea{border-radius:12px;font-size:16px;line-height:24px}
.tn-premium input[type=checkbox],.tn-premium input[type=radio]{min-height:0;width:18px;height:18px}
@media(min-width:640px){.tn-premium input,.tn-premium select,.tn-premium textarea{font-size:14px}}
.tn-premium :focus-visible{outline:2px solid #7c3aed;outline-offset:2px}
.tn-premium .grid:not(.grid-cols-7){gap:12px}
@media(min-width:1024px){.tn-premium .grid:not(.grid-cols-7){gap:16px}}
.tn-premium li>.rounded-xl.bg-slate-50,.tn-premium li.rounded-xl.bg-slate-50{border:1px solid rgba(148,163,184,.2)}
.tn-premium .text-base{font-size:15px;line-height:22px}
.tn-premium img,.tn-premium svg{max-width:100%}
@media(max-width:430px){
 .tn-premium>div{gap:12px}
 .tn-premium .tn-card{padding:16px}
 .tn-premium button{padding-left:14px;padding-right:14px}
 .tn-premium button.h-11{padding:0}
}
.tn-premium .flash-face{border:1px solid rgba(124,58,237,.35);border-radius:16px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
.tn-premium .flash-face-verso{border-color:rgba(16,185,129,.45)}
.dark .tn-premium{color:#e2e8f0}
.dark .tn-premium .tn-card,.dark .tn-premium .rounded-2xl.bg-white,.dark .tn-premium .rounded-3xl.bg-white{border-color:rgba(100,116,139,.35);box-shadow:none}
.dark .tn-premium .bg-white .bg-white:not(input):not(select):not(textarea):not(button){background:rgba(30,41,59,.55);border-color:rgba(100,116,139,.28)}
.dark .tn-premium input,.dark .tn-premium select,.dark .tn-premium textarea{background:#0f1b31;color:#e2e8f0;border-color:rgba(100,116,139,.45)}
`;
function Premium({children}:{children:React.ReactNode}){
  return <div className="tn-premium"><style>{TN_CSS}</style>{children}</div>;
}
function useLocal<T>(chave:string, inicial:T){
  const formaOk=(v:any):boolean=>{
    if(Array.isArray(inicial)) return Array.isArray(v);
    if(inicial===null) return v===null||(typeof v==="object"&&!Array.isArray(v));
    if(typeof inicial==="object") return !!v&&typeof v==="object"&&!Array.isArray(v);
    if(typeof inicial==="number") return typeof v==="number"&&Number.isFinite(v);
    return typeof v===typeof inicial; };
  const lerSalvo=():T=>{ try{ const v=typeof window!=="undefined"?localStorage.getItem(chave):null;
    if(!v) return inicial; const j=JSON.parse(v); return formaOk(j)?j:inicial; }catch{ return inicial; } };
  const [valor,setValor] = useState<T>(lerSalvo);
  useEffect(()=>{ const ler=()=>setValor(lerSalvo());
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
/** Contagem vinda de API/local: inteiro >= 0, nunca NaN/negativo/fração. */
const contagemOk = (v: unknown) => typeof v === "number" && Number.isFinite(v)
  ? Math.max(0, Math.floor(v)) : 0;
const fmtNum = (n: number) => contagemOk(n).toLocaleString("pt-BR");
/** Percentual único em todas as telas: abaixo de 1% é sempre "<1%"
 *  (nunca "0,5%" num lugar e "1%" em outro para o mesmo valor);
 *  de 1% para cima, inteiro arredondado. */
const fmtPct = (v: number) => !Number.isFinite(v) || v <= 0 ? "0%"
  : v < 1 ? "<1%" : `${Math.min(100, Math.round(v))}%`;
/** Só a primeira letra maiúscula (pt-BR: "17 de dezembro de 2026",
 *  nunca "17 de Dezembro De 2026" do capitalize palavra a palavra). */
const maiusculaInicial = (v: string) => v ? v.charAt(0).toUpperCase() + v.slice(1) : v;
const isoDia = (d: Date) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const nomeArquivoLimpo = (nome: unknown) => {
  const bruto = typeof nome === "string" || typeof nome === "number" ? String(nome).trim() : "";
  const semExt = (bruto || "Arquivo importado").replace(/\.[a-z0-9]{2,5}$/i, "");
  const limpo = semExt
    .replace(/\b(gemini|chatgpt|generated|download|copy|copia|final|v\d+)\b/gi, " ")
    .replace(/\b[0-9a-f]{12,}\b/gi, " ")
    .replace(/[_-]+/g, " ").replace(/\s+/g, " ").trim();
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "Arquivo importado";
};
const rotuloAssunto = (v: unknown) => {
  const limpo = typeof v === "string" ? v.replace(/\s+/g, " ").trim() : "";
  return !limpo || /não classificado|a classificar|sem classifica|sem assunto|sem disciplina/i.test(limpo)
    ? "Assuntos a classificar" : limpo;
};
function Kpi({ rotulo, valor, dica }: { rotulo: string; valor: string | number | null; dica?: string }) {
  const vazio = valor === null || valor === undefined
    || (typeof valor === "number" && !Number.isFinite(valor))
    || (typeof valor === "string" && /^(sem dados|sem respostas|sem registro|carregando)$/i.test(valor.trim()));
  const longo = typeof valor === "string" && valor.length > 7;
  return <div className={`${card} flex h-full flex-col justify-center gap-1 !p-4`}>
    <div className="break-words text-[11px] font-semibold uppercase leading-4 tracking-wider text-slate-500">{rotulo}</div>
    <div className={`break-words font-bold tabular-nums ${longo && !vazio ? "text-lg leading-6" : "text-[22px] leading-7"} ${vazio ? "text-slate-300" : "text-slate-900"}`}>{vazio ? "—" : valor}</div>
    {(vazio || dica) && <div className="text-xs leading-4 text-slate-500">{dica || "Sem dados ainda."}</div>}
  </div>;
}
function Calendario({ selecionado, onSelecionar, contagens = {}, destaque, legenda }:
  { selecionado: string; onSelecionar: (iso: string) => void;
    contagens?: Record<string, number>; destaque?: string; legenda?: string }) {
  const diaOk = (iso: string) => /^\d{4}-\d{2}-\d{2}$/.test(iso)
    && isoDia(new Date(iso + "T12:00:00")) === iso;
  const selOk = selecionado && diaOk(selecionado) ? selecionado : "";
  const base = selOk ? new Date(selOk + "T12:00:00") : new Date();
  const [cursor, setCursor] = useState(() => new Date(base.getFullYear(), base.getMonth(), 1));
  // Dia selecionado fora do calendario (ex.: "Ver a mais antiga",
  // tarefa de outro mes): o calendario acompanha, senao o dia some
  // da vista e parece que nada foi selecionado.
  useEffect(() => {
    if (!selOk) return;
    const d = new Date(selOk + "T12:00:00");
    setCursor(c => c.getFullYear() === d.getFullYear() && c.getMonth() === d.getMonth()
      ? c : new Date(d.getFullYear(), d.getMonth(), 1));
  }, [selOk]);
  const ano = cursor.getFullYear(), mes = cursor.getMonth();
  const primeiro = new Date(ano, mes, 1).getDay(), totalDias = new Date(ano, mes + 1, 0).getDate();
  const hoje = isoDia(new Date());
  const mover = (n: number) => setCursor(c => new Date(c.getFullYear(), c.getMonth() + n, 1));
  return <div>
    <div className="flex items-center justify-between gap-2">
      <div className="flex items-center gap-2 font-bold text-slate-900">
        <CalendarDays size={18} className="shrink-0 text-violet-700" />
        <span aria-live="polite">{maiusculaInicial(cursor.toLocaleDateString("pt-BR", { month: "long", year: "numeric" }))}</span>
      </div>
      <div className="flex items-center gap-1">
        <button type="button" onClick={() => mover(-1)} aria-label="Mês anterior" className="grid h-11 w-11 place-items-center rounded-full border border-slate-300 text-slate-700 hover:bg-violet-50"><ChevronLeft size={16} /></button>
        <button type="button" onClick={() => { const h = new Date(); setCursor(new Date(h.getFullYear(), h.getMonth(), 1)); onSelecionar(hoje); }}
          className="min-h-[44px] rounded-full border border-slate-300 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">Hoje</button>
        <button type="button" onClick={() => mover(1)} aria-label="Próximo mês" className="grid h-11 w-11 place-items-center rounded-full border border-slate-300 text-slate-700 hover:bg-violet-50"><ChevronRight size={16} /></button>
      </div>
    </div>
    <div className="mt-3 grid grid-cols-7 gap-1 text-center text-xs">
      {["D","S","T","Q","Q","S","S"].map((d,i) => <div key={i} aria-hidden="true" className="py-1 font-bold text-slate-600">{d}</div>)}
      {Array.from({ length: primeiro }).map((_,i) => <div key={`v${i}`} />)}
      {Array.from({ length: totalDias }).map((_,i) => {
        const iso = isoDia(new Date(ano, mes, i + 1));
        const n = contagemOk(contagens[iso]);
        return <button type="button" key={iso} onClick={() => onSelecionar(iso)} aria-pressed={selOk === iso}
          aria-label={`${i+1} de ${cursor.toLocaleDateString("pt-BR",{month:"long"})} de ${ano}${iso === hoje ? ", hoje" : ""}${n ? `, ${n} ${plural(n,"item","itens")}` : ""}${iso === destaque ? ", dia da prova" : ""}`}
          className={`relative min-h-[44px] rounded-full py-1.5 font-medium transition ${selOk === iso ? "bg-violet-700 font-bold text-white" : iso === hoje ? "bg-violet-100 font-bold text-violet-900" : iso === destaque ? "bg-red-100 font-bold text-red-800" : "text-slate-700 hover:bg-violet-50"}`}>
          {i + 1}
          {n > 0 && <span className={`absolute bottom-0.5 left-1/2 h-1 w-1 -translate-x-1/2 rounded-full ${selOk === iso ? "bg-white" : "bg-violet-600"}`} />}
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
  const [simuladosErro,setSimuladosErro] = useState(false);
  useEffect(()=>{
    let vivo = true;
    // Troca de conta/dono: nao mostra revisao/simulado da conta anterior
    // nem aceita resposta atrasada dela sobrescrevendo a atual.
    setRevisao(null); setSimulados(null); setSimuladosErro(false);
    const h = p.authToken ? {Authorization:`Bearer ${p.authToken}`} : undefined;
    fetch(p.urlComAluno(`${p.api}/revisao/hoje`),{headers:h}).then(r=>r.ok?r.json():null)
      .then(d=>{ if(vivo) setRevisao(d && typeof d==="object" && !Array.isArray(d) ? d : null); })
      .catch(()=>{});
    fetch(p.urlComAluno(`${p.api}/simulados/historico`),{headers:h})
      .then(r=>r.ok?r.json():Promise.reject(new Error(String(r.status))))
      .then(d=>{ if(vivo) setSimulados(Array.isArray(d?.simulados)
        ? d.simulados.filter((x:any)=>x && typeof x==="object") : []); })
      .catch(()=>{ if(vivo){ setSimulados([]); setSimuladosErro(true); } });
    return ()=>{ vivo=false; };
  },[p.api,p.authToken,p.dono]); // eslint-disable-line
  // Fonte única Objetivos = Disciplinas: /cockpit/topicos, denominador
  // resumo.total_topicos e praticados resumo.total_topicos_praticados
  // (fallback: filtrar !a_classificar). Personalizado local NÃO entra
  // no denominador do edital. Carregando/erro: null, nunca conta crua.
  const [topicosCockpit,setTopicosCockpit] = useState<
    {total:number;praticados:number;disciplinas:any[]}|null>(null);
  const [topicosErro,setTopicosErro] = useState(false);
  const preset = p.concurso?.preset || "";
  useEffect(()=>{
    if(p.tela!=="objetivos" && p.tela!=="planejamento") return;
    let vivo = true;
    setTopicosCockpit(null); setTopicosErro(false);
    const h = p.authToken ? {Authorization:`Bearer ${p.authToken}`} : undefined;
    const sep = preset ? `?preset=${encodeURIComponent(preset)}` : "";
    fetch(p.urlComAluno(`${p.api}/cockpit/topicos${sep}`),{headers:h})
      .then(r=>r.ok?r.json():Promise.reject(new Error(String(r.status))))
      .then(j=>{
        if(!vivo) return;
        const lista:any[] = Array.isArray(j?.topicos)?j.topicos:[];
        const classif = lista.filter(t=>!t?.a_classificar);
        const todasDisc:any[] = Array.isArray(j?.disciplinas)?j.disciplinas:[];
        // Concurso próprio (sem preset): Objetivos conta só as matérias
        // do edital da conta, igual aos chips do Hoje (v17.18k). Sem
        // concurso ou no preset, o backend já entrega o escopo certo.
        const materias = !preset ? (p.concurso?.materias ?? []).filter(Boolean) : [];
        const disc = materias.length
          ? todasDisc.filter((d:any)=>materias.includes(d.disciplina)) : todasDisc;
        const totalTop = materias.length
          ? disc.reduce((n:number,d:any)=>n+contagemOk(d?.topicos),0)
          : typeof j?.resumo?.total_topicos==="number"
            ? contagemOk(j.resumo.total_topicos) : classif.length;
        const praticTop = materias.length
          ? disc.reduce((n:number,d:any)=>n+contagemOk(d?.topicos_com_pratica),0)
          : typeof j?.resumo?.total_topicos_praticados==="number"
            ? contagemOk(j.resumo.total_topicos_praticados)
            : classif.filter(t=>contagemOk(t?.tentativas)>0).length;
        setTopicosCockpit({ total: totalTop,
          praticados: Math.min(totalTop, praticTop), disciplinas: disc });
        setTopicosErro(false);
      })
      .catch(()=>{ if(vivo) setTopicosErro(true); });
    return ()=>{ vivo=false; };
  },[p.tela,p.api,p.authToken,preset,(p.concurso?.materias??[]).join("|")]); // eslint-disable-line
  const dias = diasAteProva(p.concurso);
  const tentativas = contagemOk(p.stats?.attempts);
  const certas = Math.min(tentativas, contagemOk(p.stats?.correct));
  const acerto = tentativas ? Math.round((certas/tentativas)*100) : null;
  // Sem resposta do cockpit ainda: null (carregando/erro), nunca um
  // numero local divergente piscando na tela.
  const topicos = topicosCockpit?.total ?? null;
  const topicosPraticados = topicosCockpit?.praticados ?? null;
  const ultimoBruto = simulados?.find((s:any)=>s.status!=="em_andamento") ?? simulados?.[0];
  const ultimoSimulado = ultimoBruto ? { ...ultimoBruto,
    nota: typeof ultimoBruto.nota==="number" && Number.isFinite(ultimoBruto.nota)
      ? Math.min(100, Math.max(0, ultimoBruto.nota)) : null } : ultimoBruto;

  if(p.tela==="objetivos") return <Premium><Objetivos {...p} dias={dias} tentativas={tentativas} acerto={acerto}
    topicos={topicos} topicosPraticados={topicosPraticados} topicosErro={topicosErro}
    disciplinasCockpit={topicosCockpit?.disciplinas ?? null}
    ultimoSimulado={ultimoSimulado}
    ultimoSimuladoEstado={simulados===null?"carregando":simuladosErro?"erro":"ok"}
    revisao={revisao}/></Premium>;

  if(p.tela==="planejamento") return <Premium><Planejamento {...p} dias={dias}
    topicosErro={topicosErro}
    disciplinasCockpit={topicosCockpit?.disciplinas ?? null}/></Premium>;
  if(p.tela==="sessoes") return <Premium><Sessoes {...p} acerto={acerto}/></Premium>;
  if(p.tela==="mural") return <Premium><Mural dono={p.dono} authToken={p.authToken} concurso={p.concurso}/></Premium>;
  if(p.tela==="estante") return <Premium><Estante {...p}/></Premium>;
  if(p.tela==="flashcards") return <Premium><Flashcards {...p}/></Premium>;
  if(p.tela==="vespera") return <Premium><Vespera {...p} dias={dias}/></Premium>;
  return <Premium><Revisoes {...p} revisao={revisao}/></Premium>;
}

function Objetivos(p:Props & {dias:number;tentativas:number;acerto:number|null;topicos:number|null;
  topicosPraticados:number|null;topicosErro:boolean;disciplinasCockpit:any[]|null;
  ultimoSimulado:any;ultimoSimuladoEstado:string;revisao:any}){
  const [extras,setExtras] = useLocal<{id:number;texto:string;feito:boolean}[]>(
    `bancoiq_objetivos_${p.dono}`,[]);
  const [novoAberto,setNovoAberto] = useState(false);
  const [confirmandoExcluir,setConfirmandoExcluir] = useState<number|null>(null);
  const [objetivoExcluido,setObjetivoExcluido] = useState<{id:number;texto:string;feito:boolean}|null>(null);
  const semanasInteiras = Math.floor(p.dias/7), diasResto = p.dias%7;
  // porDisciplina vem de disciplinas[] da MESMA resposta do cockpit
  // (fonte única; fora-do-edital já filtrado no preset DPE-PB)
  const porDisciplina = useMemo(()=> (p.disciplinasCockpit ?? []).map((d:any)=>({
      disciplina: rotuloAssunto(d?.disciplina), total: contagemOk(d?.questoes),
      respondidas: contagemOk(d?.respondidas), erros: contagemOk(d?.erros) }))
    .sort((a,b)=>b.erros-a.erros||b.total-a.total),[p.disciplinasCockpit]);
  const revisarAgora = ()=>{ const ids=p.history?.error_ids??[];
    if(ids.length) p.revisarQuestoes(ids,"Revisão de hoje — seus erros"); else p.ir("revisoes"); };
  const [texto,setTexto] = useState("");
  const cobertura = p.topicos && p.topicosPraticados!==null ? Math.min(100,p.topicosPraticados/p.topicos*100) : 0;
  const coberturaTxt = fmtPct(cobertura);
  const R=54, C=2*Math.PI*R;
  const metricas:[string,string,string][] = [
    ["Tentativas respondidas", fmtNum(p.tentativas), p.tentativas?"contando repetições":"comece pela fila de hoje"],
    ["Taxa de acerto", p.acerto!==null?`${p.acerto}%`:"sem respostas", p.acerto!==null?"sobre as tentativas":"nasce da primeira questão"],
    ["Tópicos restantes",
      p.topicos===null || !p.topicos ? "—" : `${Math.max(0,p.topicos-(p.topicosPraticados??0))}`,
      p.topicos===null ? (p.topicosErro?"não consegui conferir agora":"conferindo tópicos…")
        : p.topicos?"para fechar o edital":"acervo ainda sem tópicos classificados"],
    ["Último simulado", p.ultimoSimuladoEstado!=="ok" ? "—"
        : p.ultimoSimulado?.nota!=null?`${p.ultimoSimulado.nota}/100`
        :p.ultimoSimulado?(p.ultimoSimulado.status==="em_andamento"?"em andamento":"sem nota"):"nenhum",
      p.ultimoSimuladoEstado==="carregando" ? "conferindo seu histórico…"
        : p.ultimoSimuladoEstado==="erro" ? "não consegui conferir agora"
        : p.ultimoSimulado?.nota!=null?"nota ponderada da prova"
        :p.ultimoSimulado?"termine para gerar a nota":"faça o primeiro para ter termômetro"],
  ];
  const adicionar = ()=>{ const t=texto.trim(); if(!t) return;
    setExtras(x=>[...x,{id:Date.now(),texto:t,feito:false}]); setTexto(""); setNovoAberto(false); };
  return <div className="space-y-3.5">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className={titulo}>Objetivos</h2>
      <p className={sub}>Números reais do seu estudo.</p></div>
      <button onClick={()=>setNovoAberto(v=>!v)} aria-expanded={novoAberto}
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-violet-800">
        <Plus size={17}/> Novo objetivo</button>
    </div>
    {novoAberto && <form className={`${card} flex flex-wrap items-center gap-2.5`}
      onSubmit={e=>{e.preventDefault();adicionar();}}>
      <input autoFocus value={texto} onChange={e=>setTexto(e.target.value)} maxLength={120}
        placeholder="Ex.: fechar uma matéria até domingo"
        aria-label="Texto do novo objetivo"
        className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-base sm:text-sm"/>
      <button type="submit" disabled={!texto.trim()}
        className="min-h-[44px] rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Adicionar</button>
      <button type="button" onClick={()=>setNovoAberto(false)}
        className="min-h-[44px] rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
    </form>}
    {/* card principal no padrão da referência: superfície escura/clara
        com acento lateral, número grande solto, anel separado e
        métricas alinhadas à direita — sem laje roxa saturada */}
    <div className="tn-card relative overflow-hidden rounded-2xl bg-white p-4 sm:p-5">
      <span aria-hidden className="absolute inset-y-0 left-0 w-1.5 bg-violet-600"/>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-4 pl-2">
        <div className="min-w-0 flex-1 basis-60">
          <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-violet-700">
            <Target size={16} className="shrink-0"/> Objetivo principal</div>
          <div className="mt-2 text-[20px] font-bold leading-7 text-slate-900 sm:text-[24px] sm:leading-8">
            {rotuloConcurso(p.concurso ?? null)}</div>
          <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-600">
            {p.concurso?.dataProva ? `Prova prevista em ${dataProvaBR(p.concurso)} (previsão, sem confirmação oficial da banca)` : "Data da prova a definir"}{p.concurso?.banca ? `, banca ${p.concurso.banca}` : ""}. </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button onClick={()=>p.ir("simulado")}
              className="min-h-[44px] rounded-full bg-violet-700 px-4 py-2 text-sm font-bold text-white transition hover:bg-violet-800">
              Fazer simulado</button>
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-5">
          {p.concurso?.dataProva ? <div className="text-center">
            <div className="text-[40px] font-bold leading-none tabular-nums text-slate-900">{Math.max(0,p.dias)}</div>
            <div className="mt-1.5 text-xs font-semibold text-slate-500">
              {p.dias<0?"a prova já passou":p.dias===0?"prova hoje":p.dias===1?"dia até a prova":"dias até a prova"}</div>
          </div> : <div className="max-w-[180px] text-center">
            <div className="text-[22px] font-extrabold leading-tight text-slate-900">Sem data definida</div>
            <div className="mt-1.5 text-xs font-semibold leading-5 text-slate-500">configure a data da prova no seu concurso e a contagem aparece aqui</div>
          </div>}
          <div className="text-center">
            <div className="relative h-[88px] w-[88px]">
              <svg viewBox="0 0 132 132" className="h-full w-full -rotate-90" aria-hidden>
                <circle cx="66" cy="66" r={R} fill="none" stroke="rgba(139,92,246,.18)" strokeWidth="11"/>
                <circle cx="66" cy="66" r={R} fill="none" stroke="#7c3aed" strokeWidth="11"
                  strokeLinecap="round" strokeDasharray={C}
                  strokeDashoffset={C*(1-Math.min(100,cobertura)/100)}/>
              </svg>
              <div className="absolute inset-0 flex items-center justify-center">
                <span className="text-[20px] font-bold tabular-nums text-slate-900">{p.topicos===null||!p.topicos?"—":coberturaTxt}</span>
              </div>
            </div>
            <div className="mt-1.5 text-xs font-semibold text-slate-500">{p.topicos?`${p.topicosPraticados??0}/${p.topicos} tópicos praticados`:"tópicos praticados"}</div>
          </div>
        </div>
        <dl className="grid min-w-0 flex-1 basis-64 grid-cols-2 gap-x-4 gap-y-3">
          {metricas.map(([r,v,d])=><div key={r} className="min-w-0">
            <dt className="break-words text-xs font-semibold uppercase tracking-wider text-slate-500">{r}</dt>
            <dd className={`mt-0.5 break-words font-extrabold tabular-nums text-slate-900 ${v.length > 7 ? "text-lg leading-6" : "text-[22px] leading-7"}`}>{v}</dd>
            <dd className="mt-1 text-xs text-slate-500">{d}</dd></div>)}
        </dl>
      </div>
    </div>
    <div className="grid gap-3 lg:grid-cols-2">
      <div className={`${card} flex h-full flex-col gap-2`}><div className="text-base font-bold text-slate-900">Próximo passo</div>
        <p className="mt-1.5 text-sm leading-6 text-slate-600">{!p.revisao
          ? "Carregando sua fila de revisão…"
          : (p.revisao.vencidas??0)>0
          ? `Você tem ${p.revisao.vencidas} ${plural(p.revisao.vencidas,"revisão vencida","revisões vencidas")}. Revisão antes de matéria nova.`
          : "Sem revisão vencida. Siga a fila de hoje e feche com a lista de erros."}</p>
        <button onClick={()=>(p.revisao?.vencidas??0)>0?revisarAgora():p.ir("painel")}
          className="mt-auto min-h-[44px] self-start rounded-full bg-violet-700 px-5 py-2.5 [margin-top:auto] text-sm font-bold text-white hover:bg-violet-800">
          {(p.revisao?.vencidas??0)>0?"Revisar agora":"Abrir a fila de hoje"}</button></div>
      <div className={`${card} flex h-full flex-col gap-2`}><div className="text-base font-bold text-slate-900">Meus objetivos</div>
        {extras.length===0
          ? <><p className="mt-1.5 text-sm leading-6 text-slate-600">
              Nenhum objetivo extra ainda. Toque numa meta curta para
              começar, ou use <b>Novo objetivo</b>.</p>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {["Revisar os erros de hoje",p.disciplinaDoDia?`Estudar ${p.disciplinaDoDia}`:"Estudar a matéria do dia","Fechar 1 bloco de estudo","Lista de erros por lei e artigo"].map(t=>
                <button key={t} onClick={()=>setExtras(x=>[...x,{id:Date.now()+Math.random(),texto:t,feito:false}])}
                  className="inline-flex min-h-[44px] items-center rounded-full border border-violet-200 bg-violet-50 px-3.5 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100">
                  + {t}</button>)}
            </div></>
          : <ul className="mt-1 divide-y divide-slate-100">{extras.map(o=><li key={o.id}
              className="flex items-center gap-2.5 py-1.5">
              <button onClick={()=>setExtras(xs=>xs.map(x=>x.id===o.id?{...x,feito:!x.feito}:x))}
                aria-label={o.feito?"Desmarcar objetivo":"Marcar objetivo como feito"} aria-pressed={o.feito}
                className="grid h-11 w-11 shrink-0 place-items-center rounded-full">
                <span className={`grid h-6 w-6 place-items-center rounded-full border ${o.feito?"border-emerald-600 bg-emerald-600 text-white":"border-slate-300 text-transparent"}`}><Check size={14}/></span></button>
              <span className={`min-w-0 flex-1 text-sm font-medium ${o.feito?"text-slate-500 line-through":"text-slate-800"}`}>{o.texto}</span>
              {confirmandoExcluir===o.id
                ? <span className="flex shrink-0 items-center gap-1 text-xs font-bold">
                    <span className="text-red-700">Excluir?</span>
                    <button onClick={()=>{setObjetivoExcluido(o);setConfirmandoExcluir(null);
                        setExtras(xs=>xs.filter(x=>x.id!==o.id));}}
                      className="min-h-[44px] rounded-full bg-red-600 px-3.5 py-1.5 text-white">Sim</button>
                    <button onClick={()=>setConfirmandoExcluir(null)}
                      className="min-h-[44px] rounded-full border border-slate-300 bg-white px-3.5 py-1.5 text-slate-700">Não</button></span>
                : <button onClick={()=>setConfirmandoExcluir(o.id)}
                    aria-label="Excluir objetivo" className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 hover:bg-red-50 hover:text-red-600">
                    <Trash2 size={16}/></button>}</li>)}</ul>}
        {objetivoExcluido && <p role="status" className="mt-2.5 flex flex-wrap items-center gap-2 text-sm text-slate-600">
          Objetivo excluído.
          <button onClick={()=>{setExtras(xs=>[...xs,objetivoExcluido]);setObjetivoExcluido(null);}}
            className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Desfazer</button></p>}
      </div>
    </div>
    <div className="grid gap-3 lg:grid-cols-3">
      <div className={`${card} flex h-full flex-col gap-2`}><div className="flex flex-wrap items-center gap-2"><div className="text-base font-bold text-slate-900">Onde atacar primeiro</div><span className="rounded-full bg-red-50 px-2.5 py-1 text-[11px] font-extrabold text-red-800">{porDisciplina.filter(d=>d.erros>0).length>1?`top ${Math.min(5,porDisciplina.filter(d=>d.erros>0).length)} por erros`:"por erros"}</span></div>
        {p.disciplinasCockpit===null
          ? <p className="mt-1.5 text-sm leading-6 text-slate-600">{p.topicosErro?"Não consegui conferir agora.":"Conferindo tópicos…"}</p>
          : porDisciplina.some(d=>d.erros>0)
          ? <ul className="mt-2.5 space-y-2">{porDisciplina.filter(d=>d.erros>0).slice(0,5).map(d=>
              <li key={d.disciplina} className="flex items-center justify-between gap-2 text-sm">
                <span className="min-w-0 break-words font-medium text-slate-800">{d.disciplina}</span>
                <span className="shrink-0 rounded-full bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700">{d.erros} {plural(d.erros,"erro","erros")}</span></li>)}</ul>
          : <p className="mt-1.5 text-sm leading-6 text-slate-600">Nenhum erro ainda.</p>}
        <button onClick={revisarAgora} className="min-h-[44px] mt-auto self-start rounded-full border border-violet-200 [margin-top:auto] px-4 py-2 text-sm font-bold text-violet-700 hover:bg-violet-50">
          {(p.history?.error_ids?.length??0)>0?"Refazer meus erros":"Ver revisões"}</button></div>
      <div className={`${card} flex h-full flex-col gap-2`}><div className="flex flex-wrap items-center gap-2"><div className="text-base font-bold text-slate-900">Cobertura do acervo</div><span className="rounded-full bg-violet-100 px-2.5 py-1 text-[11px] font-extrabold text-violet-900">{porDisciplina.length>1?`${Math.min(5,porDisciplina.length)} maiores disciplinas`:"disciplina do acervo"}</span></div>
        {p.disciplinasCockpit===null
          ? <p className="mt-1.5 text-sm leading-6 text-slate-600">{p.topicosErro?"Não consegui conferir agora.":"Conferindo tópicos…"}</p>
          : porDisciplina.length
          ? <ul className="mt-2.5 space-y-2.5">{[...porDisciplina].sort((a,b)=>b.total-a.total).slice(0,5).map(d=>
              <li key={d.disciplina}><div className="flex justify-between gap-2 text-xs">
                <span className="min-w-0 break-words font-semibold text-slate-700">{d.disciplina}</span>
                <span className="shrink-0 tabular-nums text-slate-500">{d.respondidas}/{d.total}</span></div>
                <div aria-hidden className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-100">
                  <div className="h-full rounded-full bg-violet-600" style={{width:`${d.total?d.respondidas/d.total*100:0}%`,minWidth:d.respondidas>0?5:0}}/></div></li>)}</ul>
          : <p className="mt-1.5 text-sm leading-6 text-slate-600">{(p.concurso?.materias?.length && !p.concurso?.preset) ? "Nenhuma matéria do seu edital tem questões no acervo ainda. Importe um PDF ou abra Questões." : "Acervo vazio. Importe um PDF ou abra Questões."}</p>}
        <p className="mt-2.5 text-xs font-medium text-slate-600">{p.disciplinasCockpit===null ? "Conferindo o total do acervo…" : `${fmtNum(porDisciplina.reduce((n,d)=>n+d.total,0))} ${plural(porDisciplina.reduce((n,d)=>n+d.total,0),"questão","questões")} ${(p.concurso?.materias?.length && !p.concurso?.preset) ? "nas matérias do seu edital" : "no acervo"} · mesma fonte de Disciplinas.`}</p></div>
      <div className={`${card} flex h-full flex-col gap-2`}><div className="text-base font-bold text-slate-900">Tempo que resta</div>
        <ul className="mt-2.5 space-y-2 text-sm leading-6 text-slate-700">
          {p.concurso?.dataProva ? <>
          {p.dias<0 ? <li><b>A prova já passou.</b> Atualize a data no seu concurso para a contagem voltar.</li> : p.dias===0 ? <li><b>Prova hoje.</b> Revisão leve e descanso.</li> : <li><b>{semanasInteiras} {plural(semanasInteiras,"semana","semanas")}{diasResto?` e ${diasResto} ${plural(diasResto,"dia","dias")}`:""}</b> até a prova.</li>}
          </>
          : <li>Data da prova não definida.</li>}
          <li>Blocos curtos com descanso ajudam a manter a constância até lá.</li>
        </ul>
        <button onClick={()=>p.ir("planejamento")} className="min-h-[44px] mt-auto self-start rounded-full border border-violet-200 [margin-top:auto] px-4 py-2 text-sm font-bold text-violet-700 hover:bg-violet-50">Ajustar o planejamento</button></div>
    </div>
  </div>;
}


function Planejamento(p:Props & {dias:number;disciplinasCockpit:any[]|null;topicosErro:boolean}){
  const [formatoSalvo,setFormato] = useLocal<string>(`bancoiq_plano_formato_${p.dono}`,"ciclo");
  const formato = formatoSalvo==="semana"||formatoSalvo==="dia" ? formatoSalvo : "ciclo";
  const [feitos,setFeitos] = useLocal<number[]>(`bancoiq_plano_feitos_${p.dono}`,[]);
  const [metas,setMetas] = useLocal(`bancoiq_plano_metas_${p.dono}`,{horas:0,dias:0,horasDia:0,questoes:0,reservarRevisoes:false,portuguesDiario:false});
  // Meta so existe se a pessoa definiu: nada de 18h/6 dias/200 questoes
  // presumidos p/ conta nova. Metas ja salvas (ex.: 18h em 6 dias) seguem
  // valendo, com horas/dia derivadas do que foi salvo.
  const numMeta = (v:unknown)=>{ const n=Number(v); return Number.isFinite(n)&&n>0?n:0; };
  const diasEstudo = Math.min(7,Math.round(numMeta((metas as any).dias)));
  const horasDia = Math.min(24, numMeta((metas as any).horasDia) || (diasEstudo>0 ? numMeta((metas as any).horas)/diasEstudo : 0));
  const metaHoras = diasEstudo*horasDia;
  const fmtHoras = (h:number)=>String(Number(h.toFixed(2))).replace(".",",");
  const metaQuestoes = Math.min(2000,Math.max(0,Math.round(Number(metas.questoes)||0)));
  // Cronograma só das matérias cadastradas nesta conta. Sem cadastro,
  // nada de cair nas disciplinas do acervo (era o cronograma igual
  // entre contas). Preset antigo salvo segue com as matérias dele.
  const materiasConta = materiasDoConcurso(p.concurso ?? null);
  const blocos = materiasConta;
  const estudar = (d:string)=>{ if(p.estudarDisciplina) p.estudarDisciplina(d); else p.ir("resolver"); };
  // semana atual (segunda a domingo) e progresso real
  const hojeD = new Date(); const seg = new Date(hojeD); seg.setDate(hojeD.getDate()-((hojeD.getDay()+6)%7));
  const chaveSemana = isoDia(seg);
  const [logSessoes] = useLocal<Record<string,number>>(`bancoiq_sessoes_log_${p.dono}`,{});
  const minutosSemana = Object.entries(logSessoes).filter(([d])=>d>=chaveSemana&&d<=isoDia(hojeD)).reduce((n,[,v])=>n+contagemOk(v),0);
  const [baseSemana,setBaseSemana] = useLocal<{semana:string;tentativas:number}|null>(`bancoiq_plano_base_${p.dono}`,null);
  useEffect(()=>{ if(p.stats && (!baseSemana || baseSemana.semana!==chaveSemana))
    setBaseSemana({semana:chaveSemana,tentativas:p.stats.attempts??0}); },[p.stats,chaveSemana]); // eslint-disable-line
  // Fonte única: servidor conta pela data real (seg-dom Fortaleza),
  // igual Estatísticas. Base local só como reserva p/ servidor antigo.
  const questoesSemana = typeof p.history?.tentativas_semana==="number" && Number.isFinite(p.history.tentativas_semana)
    ? contagemOk(p.history.tentativas_semana)
    : baseSemana?.semana===chaveSemana && p.stats
    ? Math.max(0,contagemOk(p.stats.attempts)-contagemOk(baseSemana.tentativas)) : 0;
  // Mesma sequência seg→dom da disciplinaDoDia da page (fonte única
  // ideal é a prop proximoBloco/disciplinaDoDia, ainda não passada).
  // Grade = semana real do cronograma oficial (principal de cada dia).
  const _seg = new Date(hojeD); _seg.setDate(hojeD.getDate()-((hojeD.getDay()+6)%7));
  const ehDpe = p.concurso?.preset==="dpe-pb";
  const gradePadrao = ehDpe
    ? Array.from({length:7},(_,i)=>{ const d=new Date(_seg); d.setDate(_seg.getDate()+i);
        const r=CRONOGRAMA.find(x=>x.data===isoLocal(d));
        return r?.disciplinaPrincipal || r?.principal.split(" — ")[0] || ""; })
    : gradeSemanaConta(p.concurso ?? null);
  const [gradeSalva,setGrade] = useLocal<string[]>(`bancoiq_plano_grade_${p.dono}`,gradePadrao);
  // Trocar de concurso não herda grade do edital anterior: se nenhuma
  // matéria salva pertence ao edital atual, usa a grade dele.
  const gradeOk = Array.isArray(gradeSalva) && gradeSalva.length===7
    && gradeSalva.every(d=>typeof d==="string" && d.trim());
  const grade = ehDpe ? (gradeOk ? gradeSalva : gradePadrao)
    : (gradeOk && materiasConta.length
       && gradeSalva.every(d=>materiasConta.includes(d))) ? gradeSalva : gradePadrao;
  const diasSemana = ["Segunda","Terça","Quarta","Quinta","Sexta","Sábado","Domingo"];
  const hojeIdx = (hojeD.getDay()+6)%7;
  const formatos = [
    ["ciclo","Ciclo de estudos","Fila de blocos que gira: terminou um, entra o próximo, sem depender do relógio.","Se um dia rende menos, a fila espera — nada atrasa no papel."],
    ["semana","Metas da semana","Você define horas e questões da semana e distribui como der.","Liberdade total, mas exige conferir o placar toda semana."],
    ["dia","Grade por dia",ehDpe?"Cronograma de 76 dias iniciado em 14/12: principal, manutenção e Português de cada data.":"Uma matéria principal para cada dia da semana, girando as disciplinas do seu edital.",ehDpe?"Dia perdido empurra para hoje, sem dobrar a carga.":"Você troca a matéria de qualquer dia e fica salvo."],
  ] as const;
  const barra = (valor:number,meta:number)=>meta>0?Math.min(100,valor/meta*100):0;
  const barraTxt = (valor:number,meta:number)=>fmtPct(barra(valor,meta));
  const _vigente = ehDpe ? diaVigente(isoLocal(), concluidosCronograma(p.dono), naoEstudouCronograma(p.dono), registrosNaoEstudouCronograma(p.dono)) : null;
  const disciplinaHoje = _vigente?.disciplinaPrincipal || grade[hojeIdx] || "";
  // S-095 (M-006): no preset DPE-PB a grade do cronograma traz o
  // subtema vulneravel do dia (ex.: Direito da Crianca) e blocos
  // traz o bloco unico de nome longo; sem normalizar, a fila tinha
  // os dois como blocos distintos contando as mesmas questoes.
  const nomeBloco = (d:string)=> ehDpe ? disciplinaEditalDpe(d) : d;
  const ordemCiclo = [...new Set([...grade.slice(hojeIdx),...grade.slice(0,hojeIdx),...blocos].map(nomeBloco))]
    .filter(d=>blocos.length===0||blocos.map(nomeBloco).includes(d));
  const [feitosNomes,setFeitosNomes] = useLocal<string[]>(`bancoiq_plano_feitos_nomes_${p.dono}`,[]);
  useEffect(()=>{ // migra feitos antigos (por indice) para nomes, uma vez
    if(feitos.length&&!feitosNomes.length&&blocos.length){
      setFeitosNomes(feitos.map(i=>blocos[i]).filter(Boolean)); setFeitos([]); }
  },[feitos,feitosNomes.length,blocos.length]); // eslint-disable-line
  const feitosBlocos = new Set(feitosNomes.map(nomeBloco));
  const atualNome = ordemCiclo.find(d=>!feitosBlocos.has(d)) ?? null;
  const feitosNaVolta = ordemCiclo.filter(d=>feitosBlocos.has(d)).length;
  const alternarFeito = (d:string)=>setFeitosNomes(f=>f.map(nomeBloco).includes(nomeBloco(d))
    ? f.filter(x=>nomeBloco(x)!==nomeBloco(d)) : [...f,nomeBloco(d)]);
  // Publica o proximo bloco (grade de hoje) para a tela Hoje/cockpit lerem o mesmo.
  useEffect(()=>{ if(!disciplinaHoje) return; try{ const payload=JSON.stringify({disciplina:disciplinaHoje,
      data:isoDia(new Date()),minutos:75,motivo:"Matéria principal de hoje na grade"});
    localStorage.setItem(`bancoiq_proximo_bloco_${p.dono}`,payload); }catch{} },
    [disciplinaHoje,p.dono]);
  // Peso real do bloco: questoes e erros da disciplina no seu banco.
  // No preset DPE-PB o bloco de vulneraveis tem nome longo e as
  // questoes estao classificadas nos subtemas: casar pelo bloco do
  // edital (disciplinaEditalDpe), senao o Planejamento contava 0.
  // Demais contas: nome exato, como antes.
  const pesoCache = new Map<string,{questoes:number;erros:number;pct:number;minutos:number|null}>();
  const pesoDe = (d:string)=>{
    const cache = pesoCache.get(d); if(cache) return cache;
    // S-096/S-154 (M-006): fonte unica /cockpit/topicos, igual
    // Disciplinas/Objetivos. Sem resposta (carregando/erro) nada
    // de numero do acervo local: minutos pelo peso desconhecido
    // (null), so o principal mantem os 75 do cronograma. Com
    // resposta, disciplina ausente da lista = 0 na mesma fonte.
    const doCockpit = (p.disciplinasCockpit ?? []).find(
      (x:any)=>nomeBloco(String(x?.disciplina ?? ""))===nomeBloco(d));
    const questoes = doCockpit ? contagemOk(doCockpit.questoes) : 0;
    const erros = doCockpit ? contagemOk(doCockpit.erros) : 0;
    const total = (p.disciplinasCockpit ?? []).reduce(
      (n:number,x:any)=>n+contagemOk(x?.questoes),0);
    const pct = total ? Math.round(questoes/total*100) : 0;
    const minutos = p.disciplinasCockpit===null
      ? (nomeBloco(d)===nomeBloco(disciplinaHoje) ? 75 : null)
      : nomeBloco(d)===nomeBloco(disciplinaHoje) ? 75
      : questoes===0 ? 30 : pct>=18||erros>=8 ? 60 : pct>=8||erros>=3 ? 50 : 40;
    const peso = { questoes, erros, pct, minutos };
    pesoCache.set(d,peso); return peso;
  };
  const textoPeso = p.topicosErro
    ? "Não consegui conferir as questões do banco agora"
    : "Conferindo as questões do banco…";
  if(!concursoValido(p.concurso)){
    return <div className="space-y-4">
      <div><h2 className={titulo}>Planejamento</h2>
      <p className={sub}>Cadastre seu concurso e as matérias do edital.</p></div>
      <div className={card}><div className="font-bold">Nenhuma matéria cadastrada nesta conta</div>
      <p className="mt-1 text-sm leading-6 text-slate-600">Volte ao Hoje e toque em “Cadastrar meu concurso e matérias”. O cronograma nasce só das matérias que você informar.</p>
      <button onClick={()=>p.ir("painel")} className="mt-3 inline-flex min-h-[44px] items-center rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">Ir para o Hoje</button></div>
    </div>;
  }
  return <div className="space-y-4">
    <div><h2 className={titulo}>Planejamento</h2><p className={sub}>{p.concurso?.dataProva?<><b>{p.dias<0?"A data prevista da prova já passou":p.dias===0?"Prova prevista para hoje":p.dias===1?"Falta 1 dia para a prova prevista":`Faltam ${p.dias} dias para a prova prevista`}.</b> (previsão, sem confirmação oficial da banca) </>:"Configure a data da prova para ver a contagem. "}Hoje é <b>{dataCompleta(isoLocal())}</b>{_vigente?<> · cronograma de 76 dias iniciado em 14/12: dia {numeroDiaCronograma(_vigente.data)}, <b>{dataCompleta(_vigente.data)}</b>{_vigente.data!==isoLocal()?" (próximo bloco)":""}</>:""}.</p></div>
    <div className="grid gap-3 min-[900px]:grid-cols-3" role="group" aria-label="Formato do planejamento">{formatos.map(([id,nome,pro,contra])=>
      <button key={id} type="button" aria-pressed={formato===id} onClick={()=>setFormato(id)}
        className={`!flex !flex-col !items-stretch !justify-start rounded-2xl border-2 p-4 text-left shadow-sm transition hover:-translate-y-0.5 ${formato===id?"border-violet-700 bg-violet-700 text-white":"border-slate-300 bg-white hover:border-violet-400 hover:bg-violet-50"}`}>
        <div className="flex items-center justify-between font-bold">{nome}{formato===id&&<Check size={18}/>}</div>
        <p className={`mt-2 text-sm leading-6 ${formato===id?"text-violet-100":"text-slate-600"}`}>{pro}</p>
        <p className={`mt-2 text-xs leading-5 ${formato===id?"text-violet-200":"text-slate-500"}`}>{contra}</p>
      </button>)}</div>

    {formato==="ciclo" && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><div className="font-bold">Fila de blocos · tempo pelo peso da disciplina</div>
        <p className="mt-0.5 text-xs text-slate-500">Concluir avança a fila.</p></div>
        <button onClick={()=>{setFeitos([]);setFeitosNomes([]);}} className="inline-flex min-h-[44px] items-center text-xs font-semibold text-violet-600 underline">Reiniciar a volta</button></div>
      <p className="mt-3 rounded-xl bg-violet-50 px-3.5 py-2.5 text-sm leading-6 text-slate-700">
        Hoje, <b>{dataCompleta(isoLocal())}</b>, na grade: <b>{disciplinaHoje}</b>{_vigente&&_vigente.data!==isoLocal()?<>, do cronograma de 76 dias iniciado em 14/12: dia {numeroDiaCronograma(_vigente.data)}, <b>{dataCompleta(_vigente.data)}</b> (próximo bloco)</>:_vigente?<>, dia {numeroDiaCronograma(_vigente.data)} do cronograma de 76 dias iniciado em 14/12</>:""}.
        {ehDpe ? <> Próximo bloco principal de <b>75 min</b>, dentro das suas 3h (30 Português + 75 principal + 60 manutenção + 15 erros).</>
          : <> Grade montada só das matérias cadastradas nesta conta{p.concurso?.horasDia?<> · meta de <b>{String(p.concurso.horasDia).replace(".",",")}h por dia</b></>:" · sem meta de horas definida"}.</>}
        O ciclo gira a partir dela — grade, ciclo e tela Hoje apontam para a mesma matéria.</p>
      {atualNome && <div className="mt-3 flex flex-wrap items-center gap-3 rounded-2xl bg-violet-700 p-4 text-white">
        <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/20 text-sm font-extrabold">{ordemCiclo.indexOf(atualNome)+1}</span>
        <div className="min-w-0 flex-1 basis-48"><div className="text-[11px] font-bold uppercase tracking-wider text-violet-200">{atualNome===nomeBloco(disciplinaHoje)?"Próximo bloco · matéria de hoje":"Próximo bloco da fila"}{pesoDe(atualNome).minutos!==null ? ` · ${pesoDe(atualNome).minutos} min` : ""}</div>
          <div className="break-words font-extrabold leading-snug">{atualNome}</div>
          <div className="mt-0.5 text-xs text-violet-100">{p.disciplinasCockpit===null ? textoPeso : <>{pesoDe(atualNome).questoes} {plural(pesoDe(atualNome).questoes,"questão","questões")} no banco ({pesoDe(atualNome).pct}%){pesoDe(atualNome).erros?` · ${pesoDe(atualNome).erros} ${plural(pesoDe(atualNome).erros,"erro seu","erros seus")}`:""}</>}</div></div>
        <button onClick={()=>estudar(atualNome)} className="min-h-[44px] rounded-full bg-white px-5 py-2.5 text-sm font-bold text-violet-800 hover:bg-violet-50">Estudar agora</button>
        <button onClick={()=>alternarFeito(atualNome)} className="min-h-[44px] rounded-full border border-white/50 px-5 py-2.5 text-sm font-bold text-white hover:bg-white/10">Concluir bloco</button>
      </div>}
      {!atualNome && ordemCiclo.length>0 && <div className="mt-4 flex flex-wrap items-center gap-3 rounded-2xl bg-emerald-50 p-4">
        <Check className="text-emerald-600" size={18}/><p className="min-w-0 flex-1 basis-48 text-sm font-semibold text-emerald-900">Volta completa! Todas as disciplinas passaram pela fila.</p>
        <button onClick={()=>{setFeitos([]);setFeitosNomes([]);}} className="min-h-[44px] rounded-full bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white">Começar nova volta</button></div>}
      <div className="mt-4 text-xs font-bold uppercase tracking-wider text-slate-500">Demais blocos da volta</div>
      <div className="mt-2 grid gap-2 sm:grid-cols-2">{ordemCiclo.map((d,i)=>{
        if(d===atualNome) return null; // atual ja esta no destaque acima (sem duplicar)
        const feito = feitosBlocos.has(d), ehAtual = d===atualNome;
        return <div key={d} className={`flex items-center gap-3 rounded-xl border p-3 transition hover:border-violet-300 ${ehAtual?"border-violet-500 bg-violet-50":"border-slate-200 bg-white"}`}>
          <button type="button" aria-label={feito?`Desmarcar ${d}`:`Concluir bloco de ${d}`} aria-pressed={feito}
            onClick={()=>alternarFeito(d)}
            className={`grid h-11 w-11 shrink-0 place-items-center rounded-full ${feito?"bg-emerald-500 text-white":ehAtual?"bg-violet-600 text-white":"bg-slate-100 text-slate-500"}`}>
            {feito?<Check size={18}/>:<span className="text-xs font-bold">{i+1}</span>}</button>
          <div className="min-w-0 flex-1"><div className="titulo-assunto titulo-assunto-2 text-sm font-semibold leading-snug" title={d}>{d}</div>
          <div className="text-xs text-slate-500">{feito?"Concluído":"Pendente"}{pesoDe(d).minutos!==null ? ` · ${pesoDe(d).minutos} min` : ""}{p.disciplinasCockpit===null ? (p.topicosErro ? " · questões não conferidas" : " · conferindo questões…") : <> · {pesoDe(d).questoes} {plural(pesoDe(d).questoes,"questão","questões")} ({pesoDe(d).pct}%){pesoDe(d).erros?` · ${pesoDe(d).erros} ${plural(pesoDe(d).erros,"erro","erros")}`:""}</>}</div></div>
          <button onClick={()=>estudar(d)} className="inline-flex min-h-[44px] shrink-0 items-center rounded-full border border-violet-200 px-3.5 py-2 text-xs font-bold text-violet-700 hover:bg-violet-50">Estudar</button>
        </div>;})}</div>
      <div aria-hidden className="mt-4 h-2 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${ordemCiclo.length?feitosNaVolta/ordemCiclo.length*100:0}%`,minWidth:feitosNaVolta>0?6:0}}/></div>
      <p className="mt-2 text-xs font-medium text-slate-600">{feitosNaVolta} de {ordemCiclo.length} {plural(ordemCiclo.length,"bloco","blocos")} nesta volta · {p.disciplinasCockpit===null ? (p.topicosErro ? "tempo da volta indisponível sem conferir o banco" : "tempo da volta conferindo…") : `${(ordemCiclo.reduce((n,d)=>n+(pesoDe(d).minutos ?? 0),0)/60).toFixed(1).replace(".",",")}h por volta (bloco maior onde há mais questões/erros seus)`}.</p>
    </div>}

    {formato==="semana" && <div className="grid items-start gap-4 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="font-bold">Progresso desta semana</div>
        <p className="mt-0.5 text-xs text-slate-500">Segunda a domingo, com dado real: horas do cronômetro e questões respondidas na semana.</p>
        <div className="mt-5 space-y-5">
          <div><div className="flex flex-wrap justify-between gap-2 text-sm"><span className="font-semibold">Horas de estudo</span>
            <b className="tabular-nums">{Math.floor(minutosSemana/60)}h{String(minutosSemana%60).padStart(2,"0")}{metaHoras>0?` de ${fmtHoras(metaHoras)}h · ${barraTxt(minutosSemana,metaHoras*60)}`:" registradas · sem meta definida"}</b></div>
            <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${barra(minutosSemana,metaHoras*60)}%`,minWidth:metaHoras>0&&minutosSemana>0?6:0}}/></div>
            {minutosSemana===0&&<p className="mt-1.5 text-xs text-slate-500">Sem tempo registrado nesta semana — inicie o cronômetro na bolinha para contar.</p>}</div>
          <div><div className="flex flex-wrap justify-between gap-2 text-sm"><span className="font-semibold">Questões respondidas</span>
            <b className="tabular-nums">{questoesSemana}{metaQuestoes>0?` de ${metaQuestoes} · ${barraTxt(questoesSemana,metaQuestoes)}`:" respondidas · sem meta definida"}</b></div>
            <div className="mt-2 h-3 overflow-hidden rounded-full bg-slate-100"><div className="h-full rounded-full bg-violet-600 transition-all" style={{width:`${barra(questoesSemana,metaQuestoes)}%`,minWidth:metaQuestoes>0&&questoesSemana>0?6:0}}/></div>
            <p className="mt-1.5 text-xs text-slate-500">Contagem real de segunda a domingo, a mesma das Estatísticas.</p></div>
          <p className="rounded-xl bg-violet-50 px-3.5 py-2.5 text-sm leading-6 text-slate-700">
            {(()=>{ const diasRestantes = 7-hojeIdx;
              const faltaMin = metaHoras>0 ? Math.max(0,Math.round(metaHoras*60)-minutosSemana) : 0;
              const faltaQ = metaQuestoes>0 ? Math.max(0,metaQuestoes-questoesSemana) : 0;
              if(metaHoras===0&&metaQuestoes===0) return "Sem meta definida ainda — escolha dias, horas por dia e questões ao lado, do seu tamanho.";
              return faltaMin===0&&faltaQ===0 ? "Metas da semana fechadas. O resto é revisão e erro."
                : <>Faltam {metaHoras>0&&<><b>{Math.floor(faltaMin/60)}h{String(faltaMin%60).padStart(2,"0")}</b>{metaQuestoes>0?" e ":""}</>}{metaQuestoes>0&&<b>{faltaQ} {plural(faltaQ,"questão","questões")}</b>} em {diasRestantes} {plural(diasRestantes,"dia","dias")} (contando hoje): cerca de {metaHoras>0&&<>{Math.ceil(faltaMin/diasRestantes)} min{metaQuestoes>0?" e ":""}</>}{metaQuestoes>0&&<>{Math.ceil(faltaQ/diasRestantes)} {plural(Math.ceil(faltaQ/diasRestantes),"questão","questões")}</>} por dia.</>; })()}
          </p>
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          <button onClick={()=>p.ir("resolver")} className="min-h-[44px] rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">Questões</button>
          <button onClick={()=>p.ir("sessoes")} className="min-h-[44px] rounded-full border border-slate-200 px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Ver sessões</button>
        </div>
      </div>
      <div className="space-y-4">
        <div className={card}><div className="font-bold">Metas da semana</div>
          <label className="mt-4 block text-sm text-slate-600">Dias de estudo na semana
            <select value={diasEstudo} onChange={e=>{const d=Number(e.target.value);
                setMetas(m=>({...m,dias:d,horas:d*horasDia}));}}
              className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5">
              <option value={0}>Sem meta definida</option>
              {[1,2,3,4,5,6,7].map(d=><option key={d} value={d}>{d} {plural(d,"dia","dias")}</option>)}
            </select></label>
          <label className="mt-3 block text-sm text-slate-600">Horas por dia
            <select value={horasDia} onChange={e=>{const h=Number(e.target.value)||0;
                setMetas(m=>({...m,horasDia:h,horas:diasEstudo*h}));}}
              className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5">
              <option value={0}>Sem meta definida</option>
              {[...new Set([0.5,1,1.5,2,2.5,3,3.5,4,5,6,7,8,horasDia].filter(h=>h>0))].sort((a,b)=>a-b).map(h=><option key={h} value={h}>{fmtHoras(h)}h por dia</option>)}
            </select></label>
          <p className="mt-1.5 text-xs leading-5 text-slate-500">{metaHoras>0?<>Meta semanal = {fmtHoras(horasDia)}h por dia × {diasEstudo} {plural(diasEstudo,"dia escolhido","dias escolhidos")} = <b>{fmtHoras(metaHoras)}h</b>.</>:"Defina dias e horas por dia para ter meta semanal — nada vem presumido."}</p>
          <label className="mt-3 block text-sm text-slate-600">Questões
            <input type="number" inputMode="numeric" enterKeyHint="done" min={0} max={2000} step={10} value={metaQuestoes||""} placeholder="Sem meta" onChange={e=>setMetas(m=>({...m,questoes:Math.min(2000,Math.max(0,Math.round(Number(e.target.value)||0)))}))}
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5"/></label>
        </div>
        <div className={card}><div className="font-bold">Ajustes</div>
          {([["reservarRevisoes","Reservar tempo para revisões vencidas"],["portuguesDiario","Português todo dia (30 min)"]] as const).map(([k,rotulo])=>
            <label key={k} className="mt-3 flex min-h-[44px] cursor-pointer items-center justify-between gap-3 text-sm text-slate-700">{rotulo}
              <input type="checkbox" checked={!!metas[k]} onChange={e=>setMetas(m=>({...m,[k]:e.target.checked}))} className="h-5 w-5 accent-violet-600"/></label>)}
          <p className="mt-3 text-xs text-slate-500">Formato, metas e ajustes ficam salvos neste aparelho{p.authToken?" (na sua conta, neste navegador)":" — você está como visitante, então não sincronizam"}.</p>
        </div>
      </div>
    </div>}

    {formato==="dia" && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><div className="font-bold">Grade por dia da semana</div>
        <p className="mt-0.5 text-xs text-slate-500">Troque a matéria de qualquer dia — fica salvo. Hoje está destacado.</p></div>
        <button onClick={()=>setGrade(gradePadrao)} className="inline-flex min-h-[44px] items-center text-xs font-semibold text-violet-600 underline">Restaurar grade sugerida</button></div>
      <div className="mt-4 grid gap-2.5 sm:grid-cols-2 xl:grid-cols-3">{diasSemana.map((dia,i)=>{
        const ehHoje = i===hojeIdx;
        const disc = grade[i] ?? gradePadrao[i];
        const dataDia = new Date(_seg); dataDia.setDate(_seg.getDate()+i);
        const isoDiaGrade = isoLocal(dataDia);
        const numCron = ehDpe ? numeroDiaCronograma(isoDiaGrade) : 0;
        return <div key={dia} className={`rounded-2xl border-2 p-4 transition hover:border-violet-300 ${ehHoje?"border-violet-600 bg-violet-50":"border-slate-200 bg-white"}`}>
          <div className="flex items-center justify-between gap-2"><span className="font-extrabold text-slate-900">{dia} · {dataCompleta(isoDiaGrade)}{numCron?` · dia ${numCron} do cronograma`:""}</span>
            {ehHoje&&<span className="shrink-0 whitespace-nowrap rounded-full bg-violet-700 px-2.5 py-1 text-[11px] font-bold text-white">HOJE</span>}</div>
          <select value={disc} aria-label={`Matéria de ${dia}`}
            onChange={e=>setGrade(()=>{const n=diasSemana.map((_,j)=>grade[j]??gradePadrao[j]??""); n[i]=e.target.value; return n;})}
            className="mt-3 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm">
            {[...new Set(ehDpe?[...blocos,...gradePadrao,disc]:[...materiasConta,disc].filter(Boolean))].map(d=><option key={d} value={d}>{d}</option>)}
          </select>
          <p className="mt-2 text-xs text-slate-500">{ehDpe?<>{ehHoje?"Próximo bloco: 75 min desta matéria. ":""}30 min Português + 75 principal + 60 manutenção + 15 erros = 3h.</>:ehHoje?"Matéria principal de hoje na sua grade.":"Matéria principal deste dia na sua grade."}</p>
          <button onClick={()=>estudar(disc)} className={`min-h-[44px] mt-3 w-full rounded-full py-2.5 text-sm font-bold ${ehHoje?"bg-violet-700 text-white hover:bg-violet-800":"border border-violet-200 text-violet-700 hover:bg-violet-50"}`}>Estudar {disc.length>28?"esta matéria":disc}</button>
        </div>;})}
      </div>
    </div>}
  </div>;
}

function Sessoes(p:Props & {acerto:number|null}){
  const [log,setLog] = useLocal<Record<string,number>>(`bancoiq_sessoes_log_${p.dono}`,{});
  const [timer,setTimer] = useState<{temSessao:boolean;rodando:boolean}|null>(null);
  const [minManual,setMinManual] = useState("");
  const [msgSessao,setMsgSessao] = useState<{texto:string;erro:boolean}|null>(null);
  useEffect(()=>{
    const aoEstado=(e:Event)=>setTimer((e as CustomEvent).detail);
    window.addEventListener("bancoiq:timer-estado",aoEstado);
    window.dispatchEvent(new Event("bancoiq:consultar-timer"));
    return ()=>window.removeEventListener("bancoiq:timer-estado",aoEstado);
  },[]);
  const hoje = isoDia(new Date());
  const diaLogOk = (iso:string)=>/^\d{4}-\d{2}-\d{2}$/.test(iso)
    && isoDia(new Date(iso+"T12:00:00"))===iso;
  const soma = (dias:number)=>{ const limite=new Date(); limite.setDate(limite.getDate()-(dias-1));
    const chave=isoDia(limite);
    return Object.entries(log).filter(([d])=>diaLogOk(d)&&d>=chave&&d<=hoje)
      .reduce((n,[,v])=>n+(typeof v==="number"&&Number.isFinite(v)?Math.max(0,v):0),0); };
  const fmt = (min:number)=>{ const m=Math.max(0,Math.round(min||0)); return `${Math.floor(m/60)}h${String(m%60).padStart(2,"0")}`; };
  // Arredonda o total em segundos antes de separar min/seg:
  // 119,6s vira 2min00, nunca "1min60".
  const fmtSeg = (seg:number)=>{ const s=Math.max(0,Math.round(seg||0));
    return s>=3600?`${Math.floor(s/3600)}h${String(Math.floor(s%3600/60)).padStart(2,"0")}`
      : s>=60?`${Math.floor(s/60)}min${String(s%60).padStart(2,"0")}`:`${s}s`; };
  const distintas = new Set((Array.isArray(p.history?.answered_ids)?p.history.answered_ids:[])
    .filter((id:any)=>Number.isInteger(id)&&id>0)).size;
  const tentativas = contagemOk(p.stats?.attempts);
  const certas = Math.min(tentativas, contagemOk(p.stats?.correct));
  const minutosDia = (iso:string)=>{ const v=log[iso];
    return typeof v==="number"&&Number.isFinite(v)?Math.max(0,v):0; };
  let seguidos = 0; const d = new Date();
  if(!minutosDia(isoDia(d))) d.setDate(d.getDate()-1); // hoje ainda sem registro nao quebra a sequencia
  while(minutosDia(isoDia(d))){ seguidos++; d.setDate(d.getDate()-1); }
  const registrarManual=(min:number)=>{
    // Arredonda antes de validar: 0,4 min nao pode virar "0 min
    // registrados" nem criar dia vazio no log.
    const minutos = Math.round(min);
    if(!Number.isFinite(minutos)||minutos<1||minutos>600){ setMsgSessao({texto:"Informe minutos entre 1 e 600.",erro:true}); return; }
    setLog(l=>({...l,[hoje]:(typeof l[hoje]==="number"&&Number.isFinite(l[hoje])?Math.max(0,l[hoje]):0)+minutos}));
    setMinManual(""); setMsgSessao({texto:`${minutos} min registrados hoje. O cronômetro também registra sozinho, minuto a minuto.`,erro:false});
  };
  const botaoTimer = timer?.rodando
    ? { rotulo:"Pausar cronômetro", acao:()=>window.dispatchEvent(new Event("bancoiq:pausar-timer")) }
    : timer?.temSessao
    ? { rotulo:"Retomar cronômetro", acao:()=>window.dispatchEvent(new Event("bancoiq:retomar-timer")) }
    : { rotulo:"Iniciar cronômetro", acao:()=>window.dispatchEvent(new Event("bancoiq:iniciar-timer")) };
  const tem = Object.keys(log).some(d=>diaLogOk(d)&&minutosDia(d)>0) || tentativas>0;
  const cartoesSessao: [string,string,string][] = [["Hoje",fmt(minutosDia(hoje)),minutosDia(hoje)?"registrado pelo cronômetro ou manual":"nada registrado hoje ainda"],
        ["Últimos 7 dias",fmt(soma(7)),soma(7)?"tempo registrado":"sem tempo registrado na semana"],
        ["Últimos 30 dias",fmt(soma(30)),soma(30)?"tempo registrado":"sem tempo registrado no mês"],
        ["Dias seguidos",String(seguidos),seguidos?"com tempo registrado":"registre hoje para começar a sequência"],
        ["Tentativas",fmtNum(tentativas),"respostas contando repetições"],
        ["Questões distintas",`${fmtNum(Math.min(distintas,p.questions.length))}/${fmtNum(p.questions.length)}`,p.questions.length?`${fmtPct(distintas/p.questions.length*100)} do acervo já visto`:"acervo vazio"],
        ["Taxa de acerto",p.acerto!==null?`${p.acerto}%`:"sem respostas",tentativas?"certas sobre as tentativas":"nasce da primeira questão"],
        ["Tempo médio/questão",typeof p.stats?.avg_seconds==="number"&&Number.isFinite(p.stats.avg_seconds)&&p.stats.avg_seconds>0?fmtSeg(p.stats.avg_seconds):"sem registro","média das tentativas cronometradas"]];
  return <div className="space-y-4">
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className={titulo}>Sessões de estudo</h2><p className={sub}>Seu tempo e suas questões.</p></div>
      <button onClick={botaoTimer.acao}
        className="flex items-center gap-2 rounded-full bg-violet-700 px-5 py-3 text-sm font-bold text-white shadow-sm transition hover:-translate-y-0.5 hover:bg-violet-800"><Clock3 size={17} className="shrink-0"/> {botaoTimer.rotulo}</button>
    </div>
    <form className={`${card} flex flex-wrap items-center gap-2`}
      onSubmit={e=>{e.preventDefault();registrarManual(Number(minManual));}}>
      <span className="text-sm font-bold text-slate-900">Registrar sessão de hoje</span>
      {[25,50].map(m=><button key={m} type="button" onClick={()=>registrarManual(m)}
        className="rounded-full border border-violet-200 bg-violet-50 px-3.5 py-2 text-xs font-bold text-violet-800 hover:bg-violet-100">+{m} min</button>)}
      <input value={minManual} onChange={e=>setMinManual(e.target.value)} inputMode="numeric" enterKeyHint="done" pattern="[0-9]*"
        placeholder="minutos" aria-label="Minutos estudados hoje para registrar"
        className="w-28 rounded-full border border-slate-300 px-3.5 py-2 text-sm"/>
      <button type="submit" disabled={!minManual.trim()}
        className="min-h-[44px] rounded-full bg-violet-700 px-4 py-2 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Registrar</button>
      <span className="min-w-0 flex-1 basis-56 text-xs leading-5 text-slate-500">
        Estudou fora do cronômetro? Registre aqui. Com o cronômetro, o tempo entra sozinho.</span>
      {msgSessao && <p role={msgSessao.erro?"alert":"status"} className={`w-full text-sm font-medium ${msgSessao.erro?"text-red-700":"text-emerald-800"}`}>{msgSessao.texto}</p>}
    </form>
    {!tem ? <div className={`${card} mx-auto flex max-w-xl flex-col items-center px-6 py-7 text-center`}>
      <span className="grid h-10 w-10 place-items-center rounded-full bg-violet-100 text-violet-700"><Clock3 size={18}/></span>
      <div className="mt-3 text-lg font-extrabold text-slate-900">Nenhuma sessão registrada ainda</div>
      <p className="mt-1.5 max-w-md text-sm leading-6 text-slate-600">Inicie o cronômetro ou responda questões: esta tela passa a mostrar hoje, últimos 7 e 30 dias, dias seguidos, ritmo por questão e o gráfico de acertos e erros — só com dado real. Seu acervo já tem {p.questions.length} {plural(p.questions.length,"questão","questões")} esperando.</p>
      <div className="mt-5 flex flex-wrap justify-center gap-2">
        <button onClick={botaoTimer.acao} className="min-h-[44px] rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">{botaoTimer.rotulo}</button>
        <button onClick={()=>p.ir("resolver")} className="min-h-[44px] rounded-full border border-slate-200 px-5 py-2.5 text-sm font-bold text-slate-700 hover:bg-slate-50">Questões</button>
      </div></div>
    : <>
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {cartoesSessao.map(([r,v,d])=><Kpi key={r} rotulo={r} valor={v} dica={d}/>)}
    </div>
    <div className="grid items-start gap-4 lg:grid-cols-2">
      <Pie title="Tentativas certas e erradas" unidade="tentativas" empty="Responda questões para o gráfico nascer com dado real."
        data={tentativas?[{label:"Certas",value:certas,color:OK_COLOR},{label:"Erradas",value:tentativas-certas,color:ERR_COLOR}]:[]}/>
      <Pie title="Questões distintas do acervo" unidade="questões" empty="Sem questões no acervo ainda."
        data={p.questions.length?[{label:"Já vistas",value:Math.min(p.questions.length,distintas),color:"#7c3aed"},{label:"Ainda não vistas",value:Math.max(0,p.questions.length-distintas),color:"#ddd6fe"}]:[]}/>
    </div>
    <div className={card}>
      <div className="font-bold text-slate-900">Minutos por dia · últimos 7 dias</div>
      {(() => { const dias7 = Array.from({length:7},(_,i)=>{ const d=new Date(); d.setDate(d.getDate()-(6-i)); return d; });
        const vals = dias7.map(d=>Math.round(minutosDia(isoDia(d)))); const max = Math.max(...vals,180);
        return <>{vals.every(v=>!v) && <p className="mt-2 text-sm text-slate-600">Sem tempo nesta semana.</p>}
          <p className="sr-only">{dias7.map((d,i)=>`${d.toLocaleDateString("pt-BR")}: ${vals[i]} minutos`).join("; ")}</p>
          <div aria-hidden="true" className="mt-4 flex h-28 items-end gap-2">{dias7.map((d,i)=>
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
  // Data so vale como dia real do calendario: tarefa legada/corrompida
  // com "2027-13-40" exibia "Invalid Date" nas proximas abertas e
  // nunca aparecia em dia nenhum. Filtro so de exibicao: nada e
  // apagado do aparelho. Texto vazio tambem nao vira linha em branco.
  const diaTarefaOk = (iso:unknown)=>typeof iso==="string"
    && /^\d{4}-\d{2}-\d{2}$/.test(iso)
    && isoDia(new Date(iso+"T12:00:00"))===iso;
  const tarefas = tarefasBrutas.filter(t=>!!t&&typeof t.texto==="string"&&!!t.texto.trim()&&diaTarefaOk(t.data)&&!/^TESTE AUDITORIA/i.test(t.texto));
  const [nova,setNova] = useState(""); const [busca,setBusca] = useState("");
  const [diaSel,setDiaSel] = useState(()=>isoDia(new Date()));
  const contagens = tarefas.reduce<Record<string,number>>((m,t)=>{ m[t.data]=(m[t.data]??0)+1; return m; },{});
  const buscando = busca.trim().length>0;
  // Busca sem acento dos dois lados, igual a Estante: "revisao" acha
  // "revisão". Resultado em ordem de data, com a data na linha.
  const semAcentoMural = (v:string)=>v.normalize("NFD")
    .replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/\s+/g," ").trim();
  const visiveis = tarefas.filter(t=>buscando
    ? semAcentoMural(t.texto).includes(semAcentoMural(busca))
    : t.data===diaSel)
    .sort((a,b)=>buscando ? a.data.localeCompare(b.data) : 0);
  const [excluida,setExcluida] = useState<Tarefa|null>(null);
  const hojeIso = isoDia(new Date());
  // Ordena por data: "Ver a mais antiga" precisa da menor data,
  // nao da primeira da lista (que e a adicionada por ultimo).
  const atrasadas = tarefas.filter(t=>!t.feita&&t.data<hojeIso).sort((a,b)=>a.data.localeCompare(b.data));
  const proximas = tarefas.filter(t=>!t.feita&&t.data>=hojeIso).length;
  const adicionar = ()=>{ if(!nova.trim()) return;
    setTarefas(t=>[{id:Date.now(),texto:nova.trim(),feita:false,data:diaSel},...t]); setNova(""); };
  return <div className="space-y-4">
    <div><h2 className={titulo}>Mural</h2><p className={sub}>Suas tarefas de estudo{authToken?"":", salvas neste aparelho (visitante)"}.</p></div>
    <div className="grid grid-cols-3 gap-2.5 text-center">
      {[[`${tarefas.filter(t=>t.data===hojeIso&&t.feita).length}/${tarefas.filter(t=>t.data===hojeIso).length}`,"feitas hoje"],
        [String(atrasadas.length),"atrasadas"],[String(proximas),"abertas de hoje em diante"]].map(([v,r])=>
        <div key={r} className="rounded-2xl bg-white p-3.5 shadow-sm">
          <div className="text-2xl font-extrabold tabular-nums text-slate-900">{v}</div>
          <div className="mt-0.5 break-words text-[11px] font-semibold uppercase tracking-wider text-slate-500">{r}</div></div>)}
    </div>
    {atrasadas.length>0 && <div className="flex flex-wrap items-center gap-2 rounded-2xl bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <span className="min-w-0 flex-1 basis-56"><b>{atrasadas.length}</b> {plural(atrasadas.length,"tarefa atrasada","tarefas atrasadas")} de dias anteriores, ainda abertas.</span>
      <button onClick={()=>setDiaSel(atrasadas[0].data)} className="min-h-[44px] rounded-full bg-amber-600 px-4 py-2 text-xs font-bold text-white hover:bg-amber-700">Ver a mais antiga</button></div>}
    {excluida && <p role="status" className="flex flex-wrap items-center gap-2 rounded-2xl bg-slate-100 px-4 py-3 text-sm text-slate-700">
      Tarefa excluída. <button onClick={()=>{setTarefas(ts=>[excluida,...ts]);setExcluida(null);}}
        className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Desfazer</button></p>}
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex flex-wrap gap-2">
          <input value={nova} onChange={e=>setNova(e.target.value)} onKeyDown={e=>e.key==="Enter"&&adicionar()}
            aria-label={`Nova tarefa para ${new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR")}`}
            placeholder="Nova tarefa (ex.: revisar erros)" className="min-w-0 flex-1 rounded-full border border-slate-200 px-4 py-3 text-sm"/>
          <button onClick={adicionar} disabled={!nova.trim()} className="flex items-center gap-1 rounded-full bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200"><Plus size={16} className="shrink-0"/> Adicionar</button>
        </div>
        <div className="relative mt-3"><Search size={16} className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-slate-500"/>
          <input type="search" enterKeyHint="search" autoComplete="off" aria-label="Buscar tarefa" value={busca} onChange={e=>setBusca(e.target.value)} placeholder="Buscar tarefa"
            style={{paddingLeft:48}} className="w-full rounded-full border border-slate-200 py-3 pl-12 pr-12 text-sm"/>
          {busca && <button onClick={()=>setBusca("")} aria-label="Limpar busca"
            className="absolute right-0.5 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full text-slate-500 hover:bg-violet-50 hover:text-violet-700"><X size={15}/></button>}</div>
        <p className="mt-3 text-xs font-semibold text-slate-500">{buscando?`Busca em todos os dias · ${visiveis.length} ${plural(visiveis.length,"tarefa","tarefas")}`:`${maiusculaInicial(new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR",{weekday:"long",day:"numeric",month:"long",year:"numeric"}))} · ${visiveis.length} ${plural(visiveis.length,"tarefa","tarefas")} · ${visiveis.filter(t=>t.feita).length} ${plural(visiveis.filter(t=>t.feita).length,"concluída","concluídas")}`}</p>
        {visiveis.length===0 ? <div className="py-5 text-center">
          <p className="text-sm leading-6 text-slate-600">{buscando?<span>Nenhuma tarefa com esse texto. <button onClick={()=>setBusca("")} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Limpar a busca</button></span>:tarefas.length?"Nada neste dia. Toque em outro dia no calendário, adicione acima ou pegue uma pronta:":"Nenhuma tarefa ainda. Pegue uma pronta ou adicione a sua acima — fica no dia selecionado."}</p>
          {!buscando && <div className="mt-3 flex flex-wrap justify-center gap-1.5">
            {["Revisar erros vencidos","Português 30 min","Bloco de 50 min da matéria do dia","Fechar com lista de erros"].map(t=>
              <button key={t} onClick={()=>setTarefas(ts=>[{id:Date.now()+Math.random(),texto:t,feita:false,data:diaSel},...ts])}
                className="inline-flex min-h-[44px] items-center rounded-full border border-violet-200 bg-violet-50 px-3.5 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100">+ {t}</button>)}
          </div>}</div>
        : <div className="mt-4 space-y-2">{visiveis.map(t=>
          <div key={t.id} className="flex items-center gap-3 rounded-2xl border border-slate-100 p-3">
            <button aria-label={`${t.feita?"Reabrir":"Concluir"} tarefa: ${t.texto}`} aria-pressed={!!t.feita}
              onClick={()=>setTarefas(ts=>ts.map(x=>x.id===t.id?{...x,feita:!x.feita}:x))}
              className={`grid h-11 w-11 shrink-0 place-items-center rounded-full ${t.feita?"bg-emerald-500 text-white":"border border-slate-300 text-transparent"}`}><Check size={16}/></button>
            <span className={`min-w-0 flex-1 break-words text-sm ${t.feita?"text-slate-500 line-through":"font-medium"}`}>{t.texto}
              {buscando && <span className="mt-0.5 block text-xs font-semibold text-violet-700">{new Date(t.data+"T12:00:00").toLocaleDateString("pt-BR")}</span>}</span>
            <button aria-label={`Excluir tarefa: ${t.texto}`} onClick={()=>{setExcluida(t);setTarefas(ts=>ts.filter(x=>x.id!==t.id));}}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 hover:bg-red-50 hover:text-red-600"><Trash2 size={16}/></button>
          </div>)}</div>}
      </div>
      <div className={card}>
        <Calendario selecionado={diaSel} onSelecionar={setDiaSel} contagens={contagens}
          destaque={concurso?.dataProva || ""}
          legenda={`Toque num dia para ver e adicionar tarefas dele. Ponto = dia com tarefa${concurso?.dataProva ? `; vermelho = prova prevista em ${dataProvaBR(concurso)} (previsão, sem confirmação oficial da banca)` : ""}.`}/>
        {tarefas.filter(t=>!t.feita).length>0 && <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="text-sm font-bold text-slate-900">Próximas abertas</div>
          <ul className="mt-2 space-y-1.5">{tarefas.filter(t=>!t.feita).sort((a,b)=>a.data.localeCompare(b.data)).slice(0,5).map(t=>
            <li key={t.id}><button onClick={()=>setDiaSel(t.data)} className="min-h-[44px] flex w-full items-center justify-between gap-2 rounded-xl bg-slate-50 px-3 py-2 text-left text-sm hover:bg-violet-50">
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
    .sort((a,b)=>b.total-a.total || a.disciplina.localeCompare(b.disciplina,"pt-BR"));
  const estudar = (d:string)=>{ if(p.estudarDisciplina) p.estudarDisciplina(d); else p.ir("resolver"); };
  const semAcento = (v:string)=>v.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim();
  const disciplinasVisiveis = porDisciplina.filter(d=>
    !buscaDisc.trim() || semAcento(d.disciplina).includes(semAcento(buscaDisc)));
  return <div className="space-y-4">
    <div><h2 className={titulo}>Estante</h2><p className={sub}>Lei seca, mapas e arquivos importados{p.authToken?"":" (visitante: acervo deste aparelho)"}.</p></div>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <button onClick={p.abrirLei} className={`${card} text-left transition hover:bg-violet-50`}>
        <BookOpen className="text-violet-600" size={18}/><div className="mt-3 font-bold">Lei seca do edital</div>
        <p className="mt-1 text-sm text-slate-500">As leis do seu edital, com marcador e filtro por artigo.</p></button>
      <button onClick={p.abrirMapas} className={`${card} text-left transition hover:bg-violet-50`}>
        <Layers className="text-violet-600" size={18}/><div className="mt-3 font-bold">Mapas mentais</div>
        <p className="mt-1 text-sm text-slate-500">Seus mapas salvos para revisar.</p></button>
      <button onClick={p.importar} className={`${card} text-left transition hover:bg-violet-50`}>
        <Upload className="text-violet-600" size={18}/><div className="mt-3 font-bold">Adicionar PDF</div>
        <p className="mt-1 text-sm text-slate-500">Envie um PDF de questões e ele entra no acervo, com gabarito quando houver.</p></button>
    </div>
    {porDisciplina.length>0 && <div className={card}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="font-bold">Questões por disciplina · {fmtNum(p.questions.length)} {plural(p.questions.length,"questão","questões")} no acervo</div>
        <label className="flex h-11 w-60 max-w-full items-center gap-2 rounded-full border border-slate-200 bg-white pl-3.5 pr-1 transition focus-within:border-violet-400 focus-within:ring-2 focus-within:ring-violet-500/40">
          <Search size={15} className="shrink-0 text-slate-500"/>
          <input type="search" enterKeyHint="search" autoComplete="off" value={buscaDisc} onChange={e=>setBuscaDisc(e.target.value)} placeholder="Buscar disciplina"
            aria-label="Buscar disciplina no acervo"
            className="min-w-0 flex-1 bg-transparent text-sm outline-none"/>
          {buscaDisc && <button onClick={()=>setBuscaDisc("")} aria-label="Limpar busca de disciplina"
            className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 hover:bg-violet-50 hover:text-violet-700"><X size={14}/></button>}
        </label>
      </div>
      {disciplinasVisiveis.length===0
        ? <p className="mt-3 text-sm text-slate-600">Nenhuma disciplina com esse texto. <button onClick={()=>setBuscaDisc("")} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Limpar a busca</button> para ver todas.</p>
        : <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">{disciplinasVisiveis.map(d=>
        <li key={d.disciplina} className="rounded-xl border border-slate-200 p-3">
          <div className="break-words text-sm font-bold leading-snug text-slate-900">{d.disciplina}</div>
          <div className="mt-1 text-xs text-slate-500">{fmtNum(d.vistas)} de {fmtNum(d.total)} {plural(d.total,"questão","questões")} {d.vistas===1?"vista":"vistas"}</div>
          <div aria-hidden className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-100">
            <div className="h-full rounded-full bg-violet-600" style={{width:`${d.total?Math.min(100,d.vistas/d.total*100):0}%`,minWidth:d.vistas>0?5:0}}/></div>
          <button onClick={()=>estudar(d.disciplina)} aria-label={`Estudar ${d.disciplina}`} className="mt-2.5 inline-flex min-h-[44px] items-center rounded-full border border-violet-200 px-3.5 py-1.5 text-xs font-bold text-violet-700 hover:bg-violet-50">Estudar esta disciplina</button>
        </li>)}</ul>}
    </div>}
    {porDisciplina.length===0 && <div className={card}>
      <div className="font-bold">Questões por disciplina</div>
      <p className="mt-1.5 text-sm leading-6 text-slate-600">Sem questões aqui ainda.</p>
    </div>}
    <div className={card}><div className="font-bold">Arquivos importados · {p.sources.length} {plural(p.sources.length,"arquivo","arquivos")}</div>
      {p.sources.length===0 ? <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-violet-50 p-4">
        <p className="min-w-0 flex-1 basis-64 text-sm leading-6 text-slate-700">Nenhum arquivo importado ainda.</p>
        <button onClick={p.importar} className="min-h-[44px] flex shrink-0 items-center gap-2 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800"><Upload size={16}/> Adicionar PDF</button></div>
      : <div className="mt-3 divide-y divide-slate-100">{p.sources.map((s:any,i:number)=>{
        const qtd = Number.isFinite(Number(s.questions)) ? Math.max(0,Math.round(Number(s.questions))) : 0;
        const criada = s.created_at ? new Date(s.created_at) : null;
        const dataOk = criada && !Number.isNaN(criada.getTime()) ? criada.toLocaleDateString("pt-BR") : "";
        return <div key={s.id ?? i} className="flex items-center gap-3 py-3">
          <FileText size={18} className="shrink-0 text-violet-600"/>
          <div className="min-w-0 flex-1"><div className="break-words text-sm font-semibold" title={typeof s.original_name==="string"||typeof s.original_name==="number"?String(s.original_name):undefined}>{nomeArquivoLimpo(s.original_name)}</div>
          <div className="text-xs text-slate-500">{fmtNum(qtd)} {plural(qtd,"questão","questões")}{dataOk?` · ${dataOk}`:""}</div></div>
          <button onClick={p.importar} aria-label={`Ver ${nomeArquivoLimpo(s.original_name)} em Importar`} className="min-h-[44px] shrink-0 rounded-full border border-slate-200 px-3 py-2 text-xs font-semibold hover:bg-violet-50">Ver em Importar</button>
        </div>; })}</div>}
    </div>
  </div>;
}

function TextoFormatado({texto}:{texto:string}){
  // formatação básica e segura: **negrito** *itálico* __sublinhado__
  // ==marca-texto== e [cor:violeta]texto[/cor]; sem HTML do usuário.
  // Aninhado funciona (**a *b* c**); conteúdo começando/terminando com
  // espaço não é formatação — "2 * 3 * 4" e "a == b == c" ficam literais.
  const partes = texto.split(/(\*\*[\s\S]+?\*\*|\*[^*]+?\*|__[\s\S]+?__|==[\s\S]+?==|\[cor:(?:violeta|vermelho|verde|azul)\][\s\S]+?\[\/cor\])/g);
  const dentro = (parte:string,n:number) => {
    const conteudo = parte.slice(n,-n);
    return conteudo && conteudo === conteudo.trim() ? conteudo : null;
  };
  return <>{partes.map((parte,i)=>{
    let conteudo: string | null;
    if(parte.startsWith("**") && (conteudo = dentro(parte,2)))
      return <strong key={i}><TextoFormatado texto={conteudo}/></strong>;
    if(parte.startsWith("*") && (conteudo = dentro(parte,1)))
      return <em key={i}><TextoFormatado texto={conteudo}/></em>;
    if(parte.startsWith("__") && (conteudo = dentro(parte,2)))
      return <u key={i}><TextoFormatado texto={conteudo}/></u>;
    if(parte.startsWith("==") && (conteudo = dentro(parte,2)))
      return <mark key={i} className="rounded bg-amber-200 px-0.5 text-slate-900"><TextoFormatado texto={conteudo}/></mark>;
    const m = parte.match(/^\[cor:(violeta|vermelho|verde|azul)\]([\s\S]+)\[\/cor\]$/);
    // Tons 700: o cartão é claro (branco/verde-claro); os tons 400
    // anteriores ficavam abaixo de 3:1 de contraste.
    if(m) return <span key={i} style={{color:{violeta:"#7c3aed",vermelho:"#dc2626",verde:"#047857",azul:"#2563eb"}[m[1]]}}><TextoFormatado texto={m[2]}/></span>;
    return <span key={i}>{parte}</span>; })}</>;
}
type CardManual = { id:string; frente:string; verso:string; disciplina:string; origem:string; tipo?:string; tags?:string; questaoId?:number };
function Flashcards(p:Props){
  const erros = useMemo(()=>{ const ids=new Set(p.history?.error_ids??[]);
    return p.questions.filter(q=>ids.has(q.id) && q.correct_option); },[p.questions,p.history]);
  const [manuaisBrutos,setManuais] = useLocal<CardManual[]>(`bancoiq_flash_manuais_${p.dono}`,[]);
  const manuais = manuaisBrutos.filter(c=>!!c&&typeof c.id==="string"&&typeof c.frente==="string"&&typeof c.verso==="string"&&!/^TESTE AUDITORIA/i.test(c.frente));
  useEffect(()=>{ // retroativo: sessão de IA já respondida vira flashcards
    const n = converterHistoricoIa();
    if(n) try{ const j=JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${p.dono}`)||"[]"); if(Array.isArray(j)) setManuais(j); }catch{}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);
  useEffect(()=>{ // cards criados do marcador da lei seca entram no baralho
    // A chave antiga não tem dono: só o visitante do aparelho (aluno:)
    // consome ela. Conta logada só consome pendente com o dono dela —
    // senão cartão de uma conta entrava no baralho de outra no mesmo
    // aparelho. A chave antiga fica intacta para a conta (nada apagado).
    const chavePendentes = p.dono.startsWith("aluno:")
      ? "bancoiq_flash_pendentes" : `bancoiq_flash_pendentes_${p.dono}`;
    try{ const pend = JSON.parse(localStorage.getItem(chavePendentes)||"[]");
      if(Array.isArray(pend)&&pend.length){
        // Pendente sem id/texto sumia do baralho (filtro de manuais exige
        // id/frente/verso texto) mas a mensagem dizia que entrou, e a
        // chave era apagada: normaliza, deduplica e conta só o que entrou.
        const chavePend=(f:string,v:string)=>`${f} ${v}`.normalize("NFD")
          .replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
        const jaTem=new Set(manuaisBrutos.filter(c=>!!c&&typeof c.frente==="string"&&typeof c.verso==="string")
          .map(c=>chavePend(c.frente,c.verso)));
        const novosPend:CardManual[]=[];
        pend.forEach((x:any,i:number)=>{
          if(!x||typeof x.frente!=="string"||typeof x.verso!=="string") return;
          const frente=x.frente.trim(), verso=x.verso.trim();
          if(!frente||!verso) return;
          const k=chavePend(frente,verso);
          if(jaTem.has(k)) return; jaTem.add(k);
          novosPend.push({id:typeof x.id==="string"&&x.id?x.id:`lei-${Date.now()}-${i}`,
            frente,verso,
            disciplina:typeof x.disciplina==="string"&&x.disciplina.trim()?x.disciplina.trim():"Lei seca",
            origem:typeof x.origem==="string"&&x.origem.trim()?x.origem.trim():"Da lei seca",
            tipo:typeof x.tipo==="string"?x.tipo:undefined,
            tags:typeof x.tags==="string"?x.tags:undefined}); });
        if(novosPend.length) setManuais(m=>[...m,...novosPend]);
        localStorage.removeItem(chavePendentes);
        if(novosPend.length)
          setMsg(`${novosPend.length} ${plural(novosPend.length,"cartão vindo","cartões vindos")} da lei seca ${novosPend.length===1?"entrou":"entraram"} no baralho.`);
      } }catch{}
    // eslint-disable-next-line react-hooks/exhaustive-deps
  },[]);
  const [idx,setIdx] = useState(0); const [virado,setVirado] = useState(false);
  const [estudando,setEstudando] = useState(false);
  const [form,setForm] = useState<""|"manual"|"ia"|"importar">("");
  const [frente,setFrente] = useState(""); const [verso,setVerso] = useState("");
  // Ultimo campo focado: clicar na barra de formatacao tira o foco do
  // textarea no computador, entao activeElement nao diz onde aplicar.
  const campoFlashRef = useRef<"frente"|"verso">("frente");
  const aplicarNoFlash = (antes:string,depois:string)=>{
    const alvo = campoFlashRef.current;
    const el = document.getElementById(`flash-${alvo}`) as HTMLTextAreaElement|null;
    const valor = alvo==="verso" ? verso : frente;
    const ini = el?.selectionStart ?? valor.length, fim = el?.selectionEnd ?? valor.length;
    const sel = valor.slice(ini,fim) || "texto";
    const novo = valor.slice(0,ini)+antes+sel+depois+valor.slice(fim);
    if(alvo==="verso") setVerso(novo); else setFrente(novo);
    requestAnimationFrame(()=>{ el?.focus();
      el?.setSelectionRange(ini+antes.length, ini+antes.length+sel.length); }); };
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
  const [msgEditor,setMsgEditor] = useState("");
  const [confirmandoExcluir,setConfirmandoExcluir] = useState<string|null>(null);
  const [cardExcluido,setCardExcluido] = useState<CardManual|null>(null);
  const [expandido,setExpandido] = useState<string|null>(null);
  const [colarCards,setColarCards] = useState("");
  const excluirCard = (c:CardManual)=>{
    setCardExcluido(c); setConfirmandoExcluir(null);
    if(c.id.startsWith("erro-")) setOcultos(o=>[...o,c.id]);
    else setManuais(ms=>ms.filter(m=>m.id!==c.id));
    setVirado(false); setIdx(0); setFila(f=>f.filter(id=>id!==c.id));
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
  const [agendaBruta,setAgenda] = useLocal<Record<string,{etapa:number;vence:string;intervalo?:number;facilidade?:number}>>(
    `bancoiq_flash_agenda_${p.dono}`,{});
  // Agenda legada/corrompida: vence ausente/inválido derrubava a lista
  // (vence.split) e o cartão nunca entrava na fila (nem vencido nem
  // novo); intervalo/facilidade NaN viravam botão "NaN dias". Só vale
  // entrada com dia real; o resto conta como novo e a próxima resposta
  // regrava a entrada. Nada é apagado do aparelho.
  const agenda = useMemo(()=>{
    const limpa:Record<string,{etapa:number;vence:string;intervalo?:number;facilidade?:number}>={};
    for(const [id,ag] of Object.entries(agendaBruta||{})){
      if(!ag||typeof ag.vence!=="string") continue;
      const m=/^(\d{4})-(\d{2})-(\d{2})$/.exec(ag.vence);
      if(!m) continue;
      const d=new Date(Number(m[1]),Number(m[2])-1,Number(m[3]));
      if(d.getFullYear()!==Number(m[1])||d.getMonth()!==Number(m[2])-1||d.getDate()!==Number(m[3])) continue;
      limpa[id]={vence:ag.vence,
        etapa:typeof ag.etapa==="number"&&Number.isFinite(ag.etapa)
          ?Math.min(3,Math.max(0,Math.floor(ag.etapa))):0,
        intervalo:typeof ag.intervalo==="number"&&Number.isFinite(ag.intervalo)&&ag.intervalo>0
          ?Math.min(180,Math.round(ag.intervalo)):undefined,
        facilidade:typeof ag.facilidade==="number"&&Number.isFinite(ag.facilidade)
          ?Math.min(2.8,Math.max(1.3,ag.facilidade)):undefined};
    }
    return limpa;
  },[agendaBruta]);
  const [fila,setFila] = useState<string[]>([]);
  const [totalSessao,setTotalSessao] = useState(0);
  const [revisoesSessao,setRevisoesSessao] = useState(0);
  const hoje = isoDia(new Date());
  const baralho = useMemo(()=>{
    const deErros = erros.map(q=>{
      const opcoes:Record<string,string|undefined>={A:q.option_a,B:q.option_b,C:q.option_c,D:q.option_d,E:q.option_e};
      const limpa=(s:string)=>(s||"").replace(/[^.!?\n]*(?:Tipo\s*\d+\)\s*:\s*alternativa\s*[A-E]|Gabarito\s*:\s*[A-E]|Comentário\s*:)[^.!?\n]*[.!?]?/gi," ").replace(/\s{2,}/g," ").trim();
      const enunciado=limpa(q.enunciado||q.statement);
      // Cartão curto: frente só comando+trecho mínimo, verso resposta+
      // fundamento em 2 linhas; completo só no "Ver questão"
      const frente=frenteCurtaErro(q.contexto||"", enunciado);
      const textoAlt=q.correct_option?opcoes[q.correct_option]:"";
      return { id:`erro-${q.id}`, frente, questaoId:q.id,
      verso:versoCurtoErro(q.correct_option||"", textoAlt||"",
        q.explanation||"", q.legal_basis||""),
      disciplina:`${rotuloAssunto(q.subject)} · ${rotuloAssunto(q.topic)}`, origem:"Dos meus erros" }; });
    const todos = [...deErros.filter(c=>!ocultos.includes(c.id)), ...manuais];
    // Duplicidade só de exibição: mesma frente+verso normalizados
    // aparece uma vez; nenhum cartão do usuário é apagado.
    const vistos = new Set<string>();
    const unicos = todos.filter(c=>{
      const chave = `${c.frente} ${c.verso}`.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
      if(!chave || vistos.has(chave)) return false;
      vistos.add(chave); return true;
    });
    return unicos.sort((a,b)=>{
      const va = agenda[a.id]?.vence ?? "0000", vb = agenda[b.id]?.vence ?? "0000";
      return va.localeCompare(vb); });
  },[erros,manuais,agenda,ocultos]);
  const vencidos = baralho.filter(c=>agenda[c.id] && agenda[c.id].vence<=hoje).length;
  const novos = baralho.filter(c=>!agenda[c.id]).length;
  // Estudando, o cartão atual é só o da fila: sem fallback arbitrário,
  // senão editar/excluir o cartão da vez faz a nota cair em outro cartão.
  const cardAtual = estudando
    ? (fila.length ? baralho.find(c=>c.id===fila[0]) : undefined)
    : baralho[idx % Math.max(1,baralho.length)];
  useEffect(()=>{ if(estudando&&(baralho.length===0||fila.length===0)) setEstudando(false); },[estudando,baralho.length,fila.length]);
  // Procedimento igual ao Anki: fila do dia (vencidos + novos),
  // mostrar resposta, 4 notas com o intervalo em cada botão.
  // Errei volta em 10 min (reaparece nesta sessão); Difícil/Bom/Fácil
  // multiplicam o intervalo pela facilidade (SM-2), como no Anki.
  const intervalos = (id:string)=>{
    const ag = agenda[id];
    const base = ag?.intervalo ?? (ag ? [1,3,7,15][Math.min(3,ag.etapa)] : 0);
    const ef = ag?.facilidade ?? 2.5;
    if(!base) return { errei:0, dificil:1, bom:3, facil:7, ef };
    const dificil = Math.max(base+1, Math.round(base*1.2));
    const bom = Math.max(dificil+1, Math.round(base*ef));
    const facil = Math.max(bom+1, Math.round(base*ef*1.3));
    return { errei:0, dificil:Math.min(180,dificil), bom:Math.min(180,bom),
      facil:Math.min(180,facil), ef };
  };
  const rotuloIntervalo = (dias:number)=> dias===0 ? "<10 min"
    : dias===1 ? "1 dia" : dias<30 ? `${dias} dias`
    : dias<365 ? `${Math.max(1,Math.round(dias/30))} ${Math.round(dias/30)===1?"mês":"meses"}`
    : `${Math.max(1,Math.round(dias/365))} ${Math.round(dias/365)===1?"ano":"anos"}`;
  const iniciarEstudo = ()=>{
    const devidos = baralho.filter(c=>agenda[c.id] && agenda[c.id].vence<=hoje);
    const novosFila = baralho.filter(c=>!agenda[c.id]);
    const ids = [...devidos,...novosFila].map(c=>c.id);
    if(!ids.length){
      const prox = baralho.map(c=>agenda[c.id]?.vence).filter(Boolean).sort()[0];
      setMsg(prox ? `Nada vencido hoje. O próximo cartão volta em ${prox.split("-").reverse().join("/")}.`
        : "Nenhum cartão para estudar agora.");
      return;
    }
    setFila(ids); setTotalSessao(ids.length); setRevisoesSessao(0);
    setEstudando(true); setIdx(0); setVirado(false); setMsg("");
  };
  const responder = (nota:1|2|3|4)=>{ if(!cardAtual) return;
    setRevisoesSessao(r=>r+1);
    const iv = intervalos(cardAtual.id);
    const dias = [iv.errei,iv.dificil,iv.bom,iv.facil][nota-1];
    const facilidade = Math.min(2.8, Math.max(1.3,
      iv.ef + (nota===1?-0.2:nota===2?-0.15:nota===4?0.15:0)));
    const vence = new Date(); vence.setDate(vence.getDate()+Math.max(1,dias));
    const etapa = dias<=1?0:dias<=3?1:dias<=7?2:3;
    setAgenda(a=>({...a,[cardAtual.id]:{etapa,vence:isoDia(vence),
      intervalo:Math.max(1,dias),facilidade}}));
    setVirado(false);
    const resto = fila.slice(1);
    if(nota===1){
      // Errei: volta em 10 min, reaparece nesta mesma sessão.
      const pos = Math.min(3,resto.length);
      setFila([...resto.slice(0,pos),cardAtual.id,...resto.slice(pos)]);
      setMsg(resto.length
        ? "Errei: esse cartão volta ainda nesta sessão, depois dos próximos cartões."
        : "Errei: só restou esse cartão, ele aparece de novo agora para fixar.");
      return;
    }
    setFila(resto);
    if(!resto.length){
      setEstudando(false);
      const total = revisoesSessao+1;
      setMsg(`Sessão concluída: ${total} ${plural(total,"revisão feita","revisões feitas")}.`);
    } else {
      setMsg(`Volta em ${rotuloIntervalo(dias)}. Restam ${resto.length} na fila.`);
    } };
  useEffect(()=>{ // Esc: cancela exclusão > fecha editor/importar > sai da sessão
    if(!confirmandoExcluir && !form && !estudando) return;
    const aoEsc=(e:KeyboardEvent)=>{
      if(e.key!=="Escape") return;
      // Outro diálogo por cima (conta, busca, cronômetro) trata o Esc dele.
      const alvo=e.target as HTMLElement|null;
      if(alvo?.closest("[aria-modal='true']") && !form) return;
      e.preventDefault();
      if(confirmandoExcluir) setConfirmandoExcluir(null);
      else if(form){ setForm(""); setEditando(null); }
      else if(estudando){ setEstudando(false); setVirado(false);
        setMsg("Sessão pausada: as avaliações já feitas ficaram salvas e os cartões restantes voltam na próxima sessão."); }
    };
    window.addEventListener("keydown",aoEsc);
    return ()=>window.removeEventListener("keydown",aoEsc);
  },[confirmandoExcluir,form,estudando]);
  useEffect(()=>{ // teclado igual ao Anki: espaço mostra, 1-4 avalia
    if(!estudando) return;
    const aoTeclar=(e:KeyboardEvent)=>{
      // Ctrl/Alt/Meta + tecla é do navegador/sistema, não nota do cartão.
      if(e.ctrlKey||e.altKey||e.metaKey) return;
      // Segurar a tecla (auto-repeat) não avalia vários cartões seguidos.
      if(e.repeat) return;
      const alvo = e.target as HTMLElement|null;
      if(alvo && (/INPUT|TEXTAREA|SELECT/.test(alvo.tagName)||alvo.isContentEditable)) return;
      // Editor aberto (modal) ou confirmando exclusao: tecla nao avalia
      // o cartao atras — 1-4 com foco num botao do editor avancava a fila.
      if(form || confirmandoExcluir) return;
      if(alvo && alvo.closest("[role='dialog'],dialog")) return;
      // Enter/espaço num botão/link focado é dele (Voltar, Editar, menu):
      // o atalho só vale fora de controle, senão sequestra o clique.
      if(!virado && (e.key===" "||e.key==="Enter")){
        if(alvo && alvo.closest("button,a,[role='button']")) return;
        e.preventDefault(); setVirado(true); }
      else if(virado && ["1","2","3","4"].includes(e.key)) responder(Number(e.key) as 1|2|3|4);
    };
    window.addEventListener("keydown",aoTeclar);
    return ()=>window.removeEventListener("keydown",aoTeclar);
  });
  const criarManual = ()=>{ if(!frente.trim()||!verso.trim()) return;
    const chave=(f:string,v:string)=>`${f} ${v}`.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
    if(baralho.some(c=>c.id!==editando && chave(c.frente,c.verso)===chave(frente,verso))){
      setMsgEditor("Esse card já está no baralho — nada duplicado. Mude a frente ou o verso para salvar outro.");
      return; }
    setMsgEditor("");
    if(editando && !editando.startsWith("erro-")){
      setManuais(ms=>ms.map(m=>m.id===editando?{...m,frente:frente.trim(),verso:verso.trim(),
        disciplina:disciplina.trim()||"Meus cards",tipo,tags:tags.trim()}:m));
      setMsg("Card atualizado.");
    } else {
      if(editando){ setOcultos(o=>[...o,editando]);
        // O id antigo sai do baralho: sai também da fila da sessão.
        setFila(f=>f.filter(id=>id!==editando)); setVirado(false); }
      setManuais(ms=>[...ms,{id:`manual-${Date.now()}`,frente:frente.trim(),
        verso:verso.trim(),disciplina:disciplina.trim()||"Meus cards",
        origem:editando?"Editado por mim":"Criado por mim",tipo,tags:tags.trim()}]);
      setMsg("Card criado e já no baralho."); setMsgEditor("Card criado e já no baralho.");
    }
    setFrente(""); setVerso(""); setEditando(null);
    if(!criarOutro || editando){ setDisciplina(""); setTags(""); setForm(""); } };
  const editarCard = (c:CardManual)=>{ setEditando(c.id); setFrente(c.frente);
    setVerso(c.verso); setDisciplina(c.disciplina); setTipo(c.tipo||"conceito"); setTags(c.tags||""); setAbaEditor("um");
    campoFlashRef.current="frente"; setMsgEditor(""); setForm("manual"); rolarParaTopo({top:0,behavior:"smooth"}); };
  const baixar = (nome:string, texto:string)=>{
    const url = URL.createObjectURL(new Blob([texto],{type:"text/plain;charset=utf-8"}));
    const a = document.createElement("a"); a.href=url; a.download=nome; a.click();
    window.setTimeout(()=>URL.revokeObjectURL(url), 4000); };
  const exportar = ()=>{ baixar("meus-flashcards.txt",
      // ";" na frente quebraria a reimportacao (so o primeiro separa) e
      // tab em qualquer campo faria a linha cair no ramo Anki ao reimportar.
      baralho.map(m=>`${m.frente.replace(/[\t\r\n]+/g," ").replace(/;/g,",")}; ${m.verso.replace(/[\t\r\n]+/g," ")}`).join("\n"));
    setMsg("Cards exportados em meus-flashcards.txt."); };
  const exportarAnki = ()=>{ baixar("meus-flashcards-anki.txt",
      "#separator:tab\n#html:false\n#tags column:3\n" +
      // Tab/quebra dentro do campo quebraria as colunas no Anki.
      baralho.map(m=>[m.frente,m.verso,((m as CardManual).tags||"").replace(/,/g," ")]
        .map(c=>c.replace(/[\t\r\n]+/g," ")).join("\t")).join("\n"));
    setMsg("Arquivo do Anki exportado: importe no Anki em Arquivo > Importar."); };
  const imprimir = ()=>{
    const w = window.open("","_blank"); if(!w){ setMsg("O navegador bloqueou a janela de impressão."); return; }
    const esc = (t:string)=>t.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
    w.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Meus flashcards</title><style>
      body{font-family:Arial,sans-serif;padding:24px;color:#111}
      .card{border:1px solid #bbb;border-radius:12px;padding:14px;margin:0 0 12px;page-break-inside:avoid}
      .d{font-size:11px;text-transform:uppercase;color:#6d28d9;font-weight:bold}
      .f{font-weight:bold;margin:6px 0}.f,.v{white-space:pre-wrap;overflow-wrap:anywhere;text-align:justify}</style></head><body>
      <h1>Meus flashcards</h1>${baralho.map(c=>`<div class="card"><div class="d">${esc(c.disciplina)}</div>
      <div class="f">${esc(c.frente)}</div><div class="v">${esc(c.verso)}</div></div>`).join("")}
      </body></html>`);
    w.document.close(); w.focus(); w.print(); };
  const importarTexto = (texto:string)=>{
    const novos:CardManual[] = texto.split("\n").map(l=>l.trim()).filter(Boolean)
       .filter(l=>!/^#(separator|html|tags column|columns|notetype|deck|guid column)\b/i.test(l))
      .map((l,i)=>{ // Verso de lei tem ";" no meio: só o primeiro separa.
        // Com tab (formato Anki) são 3 colunas: frente, verso, tags.
        let f="",v="",tg="";
        if(l.includes("\t")){ const partes=l.split("\t").map(x=>x.trim());
          f=partes[0]||""; v=partes[1]||""; tg=partes.slice(2).join(" "); }
        else { const corte=l.indexOf(";");
          if(corte>=0){ f=l.slice(0,corte).trim(); v=l.slice(corte+1).trim(); } }
        return f&&v ? {id:`imp-${Date.now()}-${i}`,frente:f,verso:v,
          disciplina:"Importados",origem:"Importado",tags:tg} : null; })
      .filter(Boolean) as CardManual[];
    if(!novos.length){ setMsg("Não achei cards no arquivo. Use uma linha por card: frente; verso."); return; }
    // Importar o mesmo arquivo de novo nao duplica: frente+verso iguais
    // aos que ja existem (ou repetidos no arquivo) ficam de fora.
    // Mesma normalização do criar manual (sem acento/pontuação): o export
    // troca ";" da frente por "," e reimportar não pode duplicar por isso.
    const chaveCard=(c:CardManual)=>`${c.frente} ${c.verso}`.normalize("NFD")
      .replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
    const jaTem=new Set(baralho.map(chaveCard));
    const unicos=novos.filter(c=>{ const k=chaveCard(c);
      if(jaTem.has(k)) return false; jaTem.add(k); return true; });
    if(!unicos.length){ setMsg("Esses cards já estavam nos seus flashcards — nada duplicado."); return; }
    setManuais(ms=>[...ms,...unicos]); setForm("");
    setMsg(`${unicos.length} ${plural(unicos.length,"card importado","cards importados")}.`); };
  const criarComIa = async ()=>{
    setGerando(true); setMsg("");
    try{
      const r = await fetch(`${p.api}/lei-seca/${leiIa}/questoes/banco`,{method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({articles:artigoIa.trim(),quantidade:qtdIa})});
      const j = await r.json().catch(()=>({}));
      if(!r.ok) throw new Error(mensagemErro(j.detail, "Não consegui gerar agora."));
      const qs = j.questions||j.questoes||[];
      if(!qs.length) throw new Error(j.aviso||"Nenhum card para esse artigo. Tente outro artigo.");
      const nomeLei = leisIa.find(([k])=>k===leiIa)?.[1]||"Lei seca";
      const { novos } = salvarFlashcardsIa(qs.map((q:any)=>({
        statement:q.statement||q.enunciado||"", options:q.options||{},
        answer:q.answer||q.correct_option||q.gabarito||"",
        explanation:q.explanation||q.comentario||"", artigo:q.artigo||`art. ${artigoIa.trim()}` })),
        { lei:nomeLei, labels:[`art. ${artigoIa.trim()}`], fonte:"banco" });
      try{ const j=JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${p.dono}`)||"[]"); if(Array.isArray(j)) setManuais(j); }catch{}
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
      <div><h2 className={titulo}>Flashcards</h2>
      <p className={sub}>Frente pergunta. Verso responde.</p></div>
      <div className="flex shrink-0 flex-wrap gap-2">
        <button onClick={()=>{setAbaEditor("ia");setForm("ia");}} aria-expanded={form==="ia"}
          className="inline-flex items-center gap-1.5 rounded-full border border-violet-300 bg-white px-4 py-2.5 text-sm font-bold text-violet-800 transition hover:bg-violet-50">
          <Sparkles size={16}/> Criar do artigo</button>
        <button disabled={!baralho.length} onClick={iniciarEstudo}
          className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
          <Play size={16}/> Estudar{vencidos+novos?` (${[vencidos?`${vencidos} ${plural(vencidos,"vencido","vencidos")}`:"",novos?`${novos} ${plural(novos,"novo","novos")}`:""].filter(Boolean).join(" + ")})`:""}</button>
      </div>
    </div>
    {msg && <p role="status" className="flex flex-wrap items-center gap-2 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-900">
      <span className="min-w-0 flex-1 basis-48">{msg}</span>
      {cardExcluido && <button onClick={desfazerExcluir} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Desfazer exclusão</button>}</p>}
    {(form==="manual"||form==="ia") && <div className="fixed inset-0 z-[70] grid items-start justify-items-center overflow-y-auto bg-slate-900/60 p-3 backdrop-blur-sm sm:place-items-center"
      onClick={()=>{setForm("");setEditando(null);}}>
      <div role="dialog" aria-modal="true" aria-label={editando?"Editar flashcard":"Novo flashcard"}
        className="entrada-cartao max-h-[calc(100dvh-24px)] w-full max-w-2xl overflow-y-auto overscroll-contain rounded-3xl p-5 shadow-2xl sm:p-6"
        onClick={e=>e.stopPropagation()}>
        <div className="flex items-start justify-between gap-3">
          <div><div className="text-xl font-extrabold text-slate-900">
            {editando?"Editar flashcard":"Novo flashcard"}</div>
          <p className="mt-0.5 text-sm text-slate-500">Memória: lei, prazo seco, conceito ou pegadinha.</p></div>
          <button onClick={()=>{setForm("");setEditando(null);}} aria-label="Fechar editor"
            className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"><X size={17}/></button>
        </div>
        {msgEditor && <p role="status" className="mt-3 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-900">{msgEditor}</p>}
        <div className="mt-4 grid gap-2.5 sm:grid-cols-[minmax(0,1fr)_180px]">
          <label className="block min-w-0 text-sm font-semibold text-slate-700">Tópico
            <input autoFocus value={disciplina} onChange={e=>setDisciplina(e.target.value)} maxLength={80}
              list="flash-topicos" placeholder="Escolher ou escrever tópico"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/>
            <datalist id="flash-topicos">
              {[...new Set([...p.disciplinas,...manuais.map(m=>m.disciplina)])]
                .map(d=><option key={d} value={d}/>)}
            </datalist></label>
          <label className="block min-w-0 text-sm font-semibold text-slate-700">Tipo
            <select value={tipo} onChange={e=>setTipo(e.target.value)}
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm font-normal">
              <option value="prazo">Prazo / número seco</option>
              <option value="lei">Texto de lei / artigo</option>
              <option value="conceito">Conceito</option>
              <option value="excecao">Exceção / pegadinha</option>
            </select></label>
        </div>
        {!editando && <div className="mt-4 flex gap-1 rounded-full bg-slate-100 p-1" role="group" aria-label="Modo de criação">
          {([["um","Um card"],["ia","Criar do artigo"],["omissao","Omissão"]] as const).map(([id,rotulo])=>
            <button key={id} type="button" aria-pressed={abaEditor===id}
              onClick={()=>{setAbaEditor(id); setForm(id==="ia"?"ia":"manual");}}
              className={`flex-1 rounded-full px-3 py-2 text-sm font-bold transition ${abaEditor===id?"bg-violet-700 text-white shadow":"text-slate-600 hover:bg-white"}`}>
              {rotulo}</button>)}
        </div>}
        {abaEditor==="ia" && !editando ? <form className="mt-4 space-y-2.5" onSubmit={e=>{e.preventDefault();criarComIa();}}>
          <p className="text-sm leading-6 text-slate-600">Escolha lei e artigo.</p>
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
            // Todas as omissões somem da frente (o exemplo tem duas:
            // só a primeira sumir vazava a segunda resposta entre chaves).
            const omissoes = [...omissaoTexto.matchAll(/\{\{(.+?)\}\}/g)]
              .filter(m=>m[1].trim());
            if(!omissoes.length){
              setMsgEditor("Marque a parte omitida com {{chaves}} e texto dentro."); return; }
            const frenteCloze = omissaoTexto.replace(/\{\{.+?\}\}/g,"[ … ]").trim();
            const versoCloze = omissaoTexto.replace(/\{\{|\}\}/g,"").trim();
            const chaveCloze=(f:string,v:string)=>`${f} ${v}`.normalize("NFD")
              .replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim();
            if(baralho.some(c=>chaveCloze(c.frente,c.verso)===chaveCloze(frenteCloze,versoCloze))){
              setMsgEditor("Esse card já está no baralho — nada duplicado."); return; }
            setManuais(ms=>[...ms,{id:`cloze-${Date.now()}`,frente:frenteCloze,
              verso:versoCloze,
              disciplina:disciplina.trim()||"Meus cards",origem:"Omissão",tipo,tags:tags.trim()}]);
            setOmissaoTexto(""); setMsg("Card de omissão criado.");
            setMsgEditor("Card de omissão criado e já no baralho.");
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
            <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
              <input type="checkbox" checked={criarOutro} onChange={e=>setCriarOutro(e.target.checked)}
                className="h-5 w-5 accent-violet-600"/> Criar outro em seguida</label>
          </div></form>
        : <form className="mt-4 space-y-2.5" onSubmit={e=>{e.preventDefault();criarManual();}}>
          <div className="flex flex-wrap items-center gap-1" role="toolbar" aria-label="Formatação">
            {([["B","**","**","Negrito"],["I","*","*","Itálico"],["U","__","__","Sublinhado"],
               ["Marca","==","==","Marca-texto"]] as const).map(([rotulo,antes,depois,nome])=>
              <button key={nome} type="button" aria-label={nome} title={`${nome} no texto selecionado da frente ou do verso`}
                onMouseDown={e=>e.preventDefault()}
                onClick={()=>aplicarNoFlash(antes,depois)}
                className="min-h-[44px] rounded-lg border border-slate-200 bg-white px-2.5 text-sm font-bold text-slate-700 hover:bg-violet-50">
                {rotulo}</button>)}
            {(["violeta","vermelho","verde","azul"] as const).map(cor=>
              <button key={cor} type="button" title={`Cor ${cor} no texto selecionado`}
                aria-label={`Aplicar cor ${cor}`}
                onMouseDown={e=>e.preventDefault()}
                onClick={()=>aplicarNoFlash(`[cor:${cor}]`,"[/cor]")}
                className="h-11 w-11 rounded-full border-2 border-black/10"
                style={{background:{violeta:"#8b5cf6",vermelho:"#ef4444",verde:"#10b981",azul:"#3b82f6"}[cor]}}/>)}
            <span className="ml-1 text-xs text-slate-500">selecione o texto e toque no formato</span>
          </div>
          <label className="block text-sm font-semibold text-slate-700">Frente
            <textarea id="flash-frente" value={frente} onFocus={()=>{campoFlashRef.current="frente";}} onChange={e=>setFrente(e.target.value)} rows={3} maxLength={600}
              placeholder="Ex.: Prazo da LAI para responder pedido de informação?"
              className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-normal"/></label>
          <div className="flex justify-center">
            <button type="button" onClick={()=>{const f=frente;setFrente(verso);setVerso(f);
                campoFlashRef.current=campoFlashRef.current==="verso"?"frente":"verso";}}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">
              <ArrowUpDown size={14} className="shrink-0"/> Trocar frente e verso</button></div>
          <label className="block text-sm font-semibold text-slate-700">Verso
            <textarea id="flash-verso" value={verso} onFocus={()=>{campoFlashRef.current="verso";}} onChange={e=>setVerso(e.target.value)} rows={3} maxLength={900}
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
                  className="mt-1.5 inline-flex min-h-[44px] items-center rounded-full border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-violet-50">
                  Mostrar o verso (sem spoiler até aqui)</button>}
            {mostrarVersoPreview && <button type="button" onClick={()=>setMostrarVersoPreview(false)}
              className="mt-1.5 inline-flex min-h-[44px] items-center text-xs font-bold text-violet-700 underline">Esconder o verso</button>}</div>}
          <div className="flex flex-wrap items-center gap-2.5">
            <button type="submit" disabled={!frente.trim()||!verso.trim()}
              className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">
              {editando?"Salvar card":"Criar card"}</button>
            {!editando && <label className="flex min-h-[44px] cursor-pointer items-center gap-2 text-sm font-medium text-slate-700">
              <input type="checkbox" checked={criarOutro} onChange={e=>setCriarOutro(e.target.checked)}
                className="h-5 w-5 accent-violet-600"/> Criar outro em seguida</label>}
            <button type="button" onClick={()=>{setForm("");setEditando(null);}}
              className="min-h-[44px] rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
          </div></form>}
      </div>
    </div>}
    {form==="importar" && <div className={`${card} space-y-2.5`}>
      <div className="text-base font-bold text-slate-900">Importar cards</div>
      <p className="text-sm leading-6 text-slate-600">Arquivo de texto ou CSV, um card por linha: <b>frente; verso</b>. Também aceita colar abaixo.</p>
      <label role="button" tabIndex={0} aria-label="Escolher arquivo de cartões de revisão" onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();e.currentTarget.querySelector("input")?.click();}}} className="flex min-h-[44px] cursor-pointer items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-slate-300 px-4 py-5 text-sm font-bold text-slate-700 transition hover:border-violet-400 hover:bg-violet-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">
        <Upload size={18}/> Escolher arquivo .txt ou .csv
        <input type="file" accept=".txt,.csv,.md,text/plain" className="hidden"
          onChange={async e=>{ const f=e.target.files?.[0]; e.target.value=""; if(f) importarTexto(await f.text()); }}/></label>
      <textarea rows={4} value={colarCards} onChange={e=>setColarCards(e.target.value)}
        placeholder={"Prazo da LAI; 20 dias, prorrogáveis por 10 com justificativa"}
        aria-label="Colar cards, um por linha"
        className="block w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm"/>
      <div className="flex flex-wrap gap-2">
        <button disabled={!colarCards.trim()} onClick={()=>importarTexto(colarCards)}
          className="rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500 disabled:hover:bg-slate-200">Importar colados</button>
        <button onClick={()=>setForm("")}
          className="min-h-[44px] rounded-full border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
      </div></div>}
    {baralho.length===0 && !estudando && p.history===null
      ? <div role="status" aria-label="carregando flashcards" className="rounded-2xl bg-white px-5 py-8 text-center shadow-sm"><div className="text-lg font-extrabold text-slate-900">Carregando seus flashcards…</div><p className="mt-2 text-sm text-slate-600">Buscando os cards dos seus erros e os salvos neste aparelho/conta.</p><div className="mx-auto mt-4 max-w-sm space-y-2" aria-hidden="true">{[0,1].map(i=><div key={i} className="h-3.5 animate-pulse rounded bg-slate-200"/>)}</div></div>
      : baralho.length===0 && !estudando
      ? <div className="rounded-2xl bg-white px-5 py-8 text-center shadow-sm">
          <span className="mx-auto grid h-10 w-10 place-items-center rounded-2xl bg-violet-100 text-violet-700">
            <Layers size={18}/></span>
          <div className="mt-3 text-xl font-extrabold text-slate-900">Nenhum flashcard ainda</div>
          <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-600">
            Prazo, artigo ou exceção. Frente e verso.</p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            <button onClick={()=>{setAbaEditor("um");campoFlashRef.current="frente"; setMsgEditor(""); setForm("manual");}}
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
            <span>Restam {fila.length} na fila · {fila.filter(id=>!agenda[id]).length} novos · {fila.filter(id=>agenda[id] && agenda[id].vence<=hoje).length} vencidos</span>
            <button onClick={()=>setEstudando(false)} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Voltar ao baralho</button></div>
          <div className="mb-3 h-1.5 overflow-hidden rounded-full bg-slate-200" role="progressbar"
            aria-label="Progresso da sessão de flashcards"
            aria-valuemin={0} aria-valuemax={totalSessao||fila.length}
            aria-valuenow={Math.max(0,(totalSessao||fila.length)-fila.length+1)}>
            <div className="h-full rounded-full bg-violet-600 transition-all"
              style={{width:`${totalSessao?Math.round(Math.min(100,(totalSessao-fila.length+1)/totalSessao*100)):0}%`}}/></div>
          <div className="flash-3d">
          <button onClick={()=>{ if(!virado) setVirado(true); }}
            aria-pressed={virado}
            className={`flash-3d-inner block w-full text-left ${virado?"virado":""}`}>
            <span className="sr-only">{virado?"Resposta do card: ":"Frente do card, toque para mostrar a resposta: "}</span>
            <span aria-hidden={virado} className="flash-face block max-h-[70dvh] overflow-y-auto rounded-3xl border-2 border-violet-200 bg-white p-5 shadow-md sm:p-6">
              <span className="flex flex-wrap items-center justify-between gap-2">
                <span className="min-w-0 break-words text-xs font-bold uppercase tracking-wider text-violet-700">{cardAtual.disciplina}</span>
                <span className="shrink-0 rounded-full bg-violet-100 px-2.5 py-1 text-[11px] font-bold text-violet-800">FRENTE · {cardAtual.origem}</span>
              </span>
              <span className="mt-4 block whitespace-pre-line break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg">
                <TextoFormatado texto={cardAtual.frente}/></span>
              <span className="mt-5 flex items-center gap-2 text-sm font-semibold text-violet-700">
                <RotateCcw size={16}/> Pense na resposta, depois toque em Mostrar resposta</span>
            </span>
            <span aria-hidden={!virado} className="flash-face flash-face-verso block max-h-[70dvh] overflow-y-auto rounded-3xl border-2 border-emerald-300 bg-emerald-50 p-5 shadow-md sm:p-6">
              <span className="flex flex-wrap items-center justify-between gap-2">
                <span className="min-w-0 break-words text-xs font-bold uppercase tracking-wider text-emerald-800">{cardAtual.disciplina}</span>
                <span className="shrink-0 rounded-full bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white">VERSO · GABARITO</span>
              </span>
              <span className="mt-4 block whitespace-pre-line break-words text-base font-semibold leading-7 text-slate-900 sm:text-lg">
                <TextoFormatado texto={cardAtual.verso}/></span>
              <span className="mt-5 flex items-center gap-2 text-sm font-semibold text-emerald-800">
                <RotateCcw size={16}/> Como foi? Avalie abaixo: Errei, Difícil, Bom ou Fácil</span>
            </span>
          </button>
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {(cardAtual as CardManual).questaoId && <button
              onClick={()=>p.revisarQuestoes([(cardAtual as CardManual).questaoId!],"Revisão do erro — questão completa")}
              className="min-h-[44px] rounded-full bg-violet-700 px-4 py-2 text-xs font-bold text-white hover:bg-violet-800">Ver questão</button>}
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
          {!virado
            ? <button onClick={()=>setVirado(true)}
                className="mt-4 min-h-[48px] w-full rounded-full bg-violet-700 py-2.5 text-[15px] font-bold text-white hover:bg-violet-800">
                Mostrar resposta</button>
            : <div className="mt-4 grid grid-cols-4 gap-2" role="group" aria-label="Avaliar o cartão">
                {([["Errei",1,"border-red-300 bg-red-50 text-red-700 hover:bg-red-100"],
                   ["Difícil",2,"border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100"],
                   ["Bom",3,"border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100"],
                   ["Fácil",4,"border-sky-300 bg-sky-50 text-sky-800 hover:bg-sky-100"]] as const)
                  .map(([rotulo,nota,cor])=>{ const iv = intervalos(cardAtual.id);
                    const dias = [iv.errei,iv.dificil,iv.bom,iv.facil][nota-1];
                    return <button key={rotulo} onClick={()=>responder(nota)}
                      aria-label={`${rotulo}, volta em ${rotuloIntervalo(dias)}`}
                      className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-2xl border px-1 py-2 text-sm font-bold ${cor}`}>
                      <span className="text-[11px] font-semibold opacity-80">{rotuloIntervalo(dias)}</span>
                      <span>{rotulo}</span></button>; })}
              </div>}
        </div>
      : <div className="space-y-3">
          <div className="grid gap-2.5 sm:grid-cols-3">
            {[[`${baralho.length}`,"cartões no baralho"],[`${vencidos}`,plural(vencidos,"vencido para hoje","vencidos para hoje")],
              [`${erros.length}`,"nascidos dos seus erros"]].map(([v,r])=>
              <div key={r} className="kpi-card rounded-2xl bg-white shadow-sm">
                <div className="kpi-valor">{v}</div><div className="kpi-rotulo">{r}</div></div>)}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button onClick={()=>{setAbaEditor("um");campoFlashRef.current="frente"; setMsgEditor(""); setForm("manual");}}
              className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800">
              <Plus size={16}/> Novo card</button>
            <button onClick={()=>setForm("importar")}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-violet-50">
              <Upload size={16}/> Importar</button>
            {baralho.length>0 && <>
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
                Nenhum card neste baralho. <button onClick={()=>setFiltroBaralho("todos")} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Ver todos os baralhos</button></p>
            : <>
          <ul className="grid items-start gap-2.5 md:grid-cols-2 xl:grid-cols-3">
            {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).slice(0,60).map(c=><li key={c.id}
              className="card-interativo flex min-h-[96px] flex-col rounded-2xl bg-white p-4 shadow-sm">
              <span className="flex items-center justify-between gap-2">
                <span className="titulo-assunto titulo-assunto-2 min-w-0 text-xs font-bold uppercase tracking-wider text-violet-700" title={c.disciplina}>{c.disciplina}</span>
                <span className="shrink-0 rounded-full bg-violet-100 px-2 py-0.5 text-[11px] font-bold text-violet-800">{(c as CardManual).tipo ? {prazo:"prazo seco",lei:"lei",conceito:"conceito",excecao:"pegadinha"}[(c as CardManual).tipo!] || c.origem : c.origem}</span></span>
              <span className={`mt-2 whitespace-pre-line break-words text-sm font-semibold leading-6 text-slate-900 ${expandido===c.id?"":"line-clamp-4"}`}><TextoFormatado texto={c.frente}/></span>
              {c.frente.length>160 && <button onClick={()=>setExpandido(expandido===c.id?null:c.id)}
                aria-expanded={expandido===c.id}
                className="mt-1 inline-flex min-h-[44px] items-center self-start text-xs font-bold text-violet-700 underline">
                {expandido===c.id?"Mostrar menos":"Ver enunciado completo"}</button>}
              <span className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-2.5 text-xs text-slate-500">
                <span>{!agenda[c.id] ? "novo no baralho" : agenda[c.id].vence < hoje ? `vencido desde ${agenda[c.id].vence.split("-").reverse().join("/")}` : agenda[c.id].vence === hoje ? "vence hoje" : `volta em ${agenda[c.id].vence.split("-").reverse().join("/")}`}</span>
                <span className="flex flex-wrap items-center gap-1">
                  <button onClick={()=>editarCard(c as CardManual)}
                    className="inline-flex min-h-[44px] items-center justify-center rounded-full px-3.5 py-1.5 text-xs font-bold text-violet-700 hover:bg-violet-50">Editar</button>
                  {confirmandoExcluir===c.id
                    ? <><span className="font-bold text-red-700">Excluir?</span>
                      <button onClick={()=>excluirCard(c as CardManual)}
                        className="inline-flex min-h-[44px] items-center justify-center rounded-full bg-red-600 px-3.5 py-1.5 text-xs font-bold text-white">Sim</button>
                      <button onClick={()=>setConfirmandoExcluir(null)}
                        className="inline-flex min-h-[44px] items-center justify-center rounded-full border border-slate-300 px-3.5 py-1.5 text-xs font-bold text-slate-700">Não</button></>
                    : <button onClick={()=>setConfirmandoExcluir(c.id)}
                        aria-label="Excluir card" className="inline-flex min-h-[44px] items-center justify-center gap-1 rounded-full px-3.5 py-1.5 text-xs font-bold text-red-700 hover:bg-red-50">
                        <Trash2 size={15}/> Excluir</button>}</span>
              </span></li>)}
          </ul>
          {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).length>60 &&
            <p className="text-xs text-slate-500">Mostrando os primeiros 60 de {baralho.filter(c=>filtroBaralho==="todos"||c.disciplina===filtroBaralho).length} cartões deste baralho — filtre por disciplina para ver o resto.</p>}
          </>}
        </div>}
  </div>;
}

function Vespera(p:Props & {dias:number}){
  const [semanas,setSemanas] = useLocal<number>(`bancoiq_vespera_semanas_${p.dono}`,2);
  const semanasOk = [1,2,3,4].includes(semanas) ? semanas : 2;
  const abreEm = semanasOk*7; const temData = !!p.concurso?.dataProva;
  // Prova ja passada nao e reta final: dias negativos nao abrem a lista.
  const passou = temData && p.dias<0;
  const aberta = temData && !passou && p.dias<=abreEm;
  const erros = p.history?.error_ids?.length ?? 0;
  const errosPorDisciplina = (()=>{ const ids=new Set(p.history?.error_ids??[]);
    const m=new Map<string,number>();
    p.questions.forEach(q=>{ if(ids.has(q.id)){ const d=rotuloAssunto(q.subject);
      m.set(d,(m.get(d)??0)+1); } });
    return [...m.entries()].sort((a,b)=>b[1]-a[1]).slice(0,5); })();
  return <div className="space-y-4">
    <div><h2 className={titulo}>Revisão de véspera</h2><p className={sub}>Erros, prazos e artigos para a reta final.</p></div>
    <div className="grid items-start gap-4 lg:grid-cols-[1fr_320px]">
      <div className={card}>
        <div className="flex flex-wrap items-center gap-4">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-violet-100 text-violet-700"><Flag size={18}/></span>
          <div className="min-w-0 flex-1 basis-64">
            <div className="text-xl font-extrabold text-slate-900">{!temData?"Aguardando a data da prova":passou?"A prova já passou":aberta?"Aberta — reta final!":`Abre em ${Math.max(0,p.dias-abreEm)} ${plural(Math.max(0,p.dias-abreEm),"dia","dias")}`}</div>
            <p className="mt-1 text-sm leading-6 text-slate-600">
              {!temData ? "Configure a data da prova no seu concurso: a lista de véspera abre nas semanas finais e, até lá, só acumula seus erros, grifos e revisões vencidas."
              : passou ? `A data prevista (${dataProvaBR(p.concurso ?? null)}) ficou para trás. Atualize a data no seu concurso para a próxima prova; seus erros seguem aqui para revisar.`
              : aberta ? "Chegou a hora de revisar só o que você erra e os números secos. Nada de matéria nova."
              : `${p.dias===1?"Falta 1 dia":`Faltam ${p.dias} dias`} para a prova prevista em ${dataProvaBR(p.concurso ?? null)} (previsão, sem confirmação oficial da banca). A lista abre ${semanasOk} ${plural(semanasOk,"semana","semanas")} antes, montada dos seus erros, grifos e revisões vencidas — até lá, ela só acumula.`}</p>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-2.5 text-center">
          {[["Erros registrados",String(erros)],["Dias até a prova",temData&&!passou?String(Math.max(0,p.dias)):"—"],["Abre faltando",passou?"—":`${abreEm} ${plural(abreEm,"dia","dias")}`]].map(([r,v])=>
            <div key={r} className="min-w-0 rounded-xl bg-violet-50 p-2.5 sm:p-3"><div className="break-normal text-[10px] font-semibold uppercase leading-4 tracking-normal text-violet-700 sm:text-[11px] sm:tracking-wider">{r}</div><div className="mt-1 text-xl font-extrabold text-slate-900">{v}</div></div>)}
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
              {aberta||passou?"Revisar meus erros agora":`Pré-visualizar meus ${erros} ${plural(erros,"erro","erros")}`}</button>
          : <p className="mt-4 text-sm leading-6 text-slate-600">Nenhum erro registrado ainda — a lista de véspera nasce dos seus erros. <button onClick={()=>p.ir("resolver")} className="inline-flex min-h-[44px] items-center font-bold text-violet-700 underline">Questões</button> para alimentá-la.</p>}
      </div>
      <div className={card}>
        <div className="font-bold text-slate-900">Quando abrir</div>
        <label className="mt-3 block text-sm text-slate-600">Semanas antes da prova
          <select value={semanasOk} onChange={e=>setSemanas(Number(e.target.value))}
            className="mt-1 block min-h-[44px] w-full rounded-lg border border-slate-300 px-3 py-2.5">
            {[1,2,3,4].map(n=><option key={n} value={n}>{n} {plural(n,"semana","semanas")} antes</option>)}</select></label>
        <p className="mt-3 text-xs leading-5 text-slate-500">Reta final: erro e prazo seco.</p>
        <div className="mt-4 border-t border-slate-100 pt-3">
          <div className="text-sm font-bold text-slate-900">{aberta||passou?"Continue fixando":"Enquanto não abre"}</div>
          <div className="mt-2 grid gap-1.5">
            <button onClick={()=>p.ir("flashcards")} className="min-h-[44px] rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Fixar prazos nos flashcards</button>
            <button onClick={p.abrirLei} className="min-h-[44px] rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Grifar artigos na lei seca</button>
            <button onClick={()=>p.ir("erros")} className="min-h-[44px] rounded-xl border border-slate-200 px-3.5 py-2.5 text-left text-sm font-semibold text-slate-800 hover:bg-violet-50">Alimentar a lista no quadro de erros</button>
          </div>
        </div>
      </div>
    </div>
  </div>;
}

function Revisoes(p:Props & {revisao:any}){
  const r = p.revisao;
  const [diaSel,setDiaSel] = useState(()=>isoDia(new Date()));
  const hojeIso = isoDia(new Date());
  // Contagem da API normalizada: negativa/fracionaria/texto nao vira
  // "-2 vencidas" nem "1.5 na fila" na tela.
  const contagem = (v:any)=>{ const n=Number(v);
    return Number.isFinite(n) ? Math.max(0,Math.trunc(n)) : 0; };
  const vencidas = contagem(r?.vencidas);
  const totalFila = contagem(r?.total_fila ?? r?.total ?? r?.na_fila);
  const proximaBruta = (r?.proxima ?? r?.proxima_data) ? String(r.proxima ?? r.proxima_data).slice(0,10) : null;
  // Data so vale se for dia real do calendario (2027-13-40 exibiria
  // "Invalid Date"); hoje ou passada e revisao devida, nao "nada
  // agendado" — vencida manda e proxima de hoje tambem.
  const proximaValida = !!proximaBruta && /^\d{4}-\d{2}-\d{2}$/.test(proximaBruta)
    && isoDia(new Date(proximaBruta+"T12:00:00"))===proximaBruta;
  const proximaHoje = proximaValida && proximaBruta! <= hojeIso;
  const proximaIso = vencidas>0 || proximaHoje ? hojeIso
    : proximaValida ? proximaBruta : null;
  const idsVencidas: number[] = [...new Set(((Array.isArray(r?.questoes) && r.questoes.length
      ? r.questoes.map((q:any)=>q?.id)
      : r?.ids ?? r?.question_ids ?? r?.vencidas_ids ?? []) as any[])
    .map((x:any)=>typeof x==="number"||(typeof x==="string"&&x.trim()!=="")?Number(x):NaN)
    .filter((x:number)=>Number.isInteger(x) && x>0))];
  const revisarAgora = ()=>{ if(idsVencidas.length)
      p.revisarQuestoes(idsVencidas,"Revisões vencidas de hoje"); else p.ir("erros"); };
  const contagens: Record<string,number> = {};
  if (vencidas>0) contagens[hojeIso] = vencidas;
  else if (proximaIso) contagens[proximaIso] = 1;
  return <div className="space-y-4">
    <div><h2 className={titulo}>Revisões</h2><p className={sub}>Questões erradas voltam em 1, 3, 7 e 15 dias.</p></div>
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      <Kpi rotulo="Vencidas hoje" valor={r?String(vencidas):"carregando"} dica={r?(vencidas>0||proximaHoje?"revisar hoje é o que fixa":"nada vencido agora"):"buscando sua fila…"}/>
      <Kpi rotulo="Na fila" valor={r?String(totalFila):"carregando"} dica="questões na repetição espaçada"/>
      <Kpi rotulo="Erros registrados" valor={String(p.history?.error_ids?.length??0)} dica={(p.history?.error_ids?.length??0)?"alimentam a fila e a véspera":"aparece quando você errar a primeira questão"}/>
      <Kpi rotulo="Próxima revisão" valor={proximaIso===hojeIso?"Hoje":proximaIso?new Date(proximaIso+"T12:00:00").toLocaleDateString("pt-BR"):null}
        dica={proximaIso===hojeIso?"comece pela fila de hoje abaixo"
          : proximaIso?`${totalFila} ${plural(totalFila,"questão","questões")} na fila, a próxima vence nesse dia`
          : !r?"Carregando a fila de revisão…"
          : totalFila>0?`${totalFila} ${plural(totalFila,"questão","questões")} na fila, sem data marcada ainda`
          :"Nada agendado: errou, entra na fila."}/>
    </div>
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex items-center gap-2 font-bold"><Flame size={18} className="shrink-0 text-violet-600"/> Fila de hoje</div>
        {vencidas>0 || proximaHoje
          ? <><p className="mt-3 text-sm leading-6 text-slate-600">{vencidas>1?"Suas vencidas estão prontas: comece por elas, antes de matéria nova.":"Sua revisão de hoje está pronta: comece por ela, antes de matéria nova."}</p>
            <button onClick={revisarAgora} className="mt-4 flex items-center gap-2 rounded-full bg-violet-600 px-5 py-3 text-sm font-semibold text-white hover:bg-violet-700"><RotateCcw size={16}/> Revisar agora</button></>
          : <p className="mt-3 text-sm leading-6 text-slate-600">{r?<>Nenhuma revisão vencida agora{totalFila>0?<> — {totalFila} {plural(totalFila,"questão","questões")} na fila{proximaIso && proximaIso!==hojeIso?<>, próxima em <b>{new Date(proximaIso+"T12:00:00").toLocaleDateString("pt-BR")}</b></>:""}</>:""}. Responda questões da matéria do dia: o que você errar entra aqui sozinho.</>:"Carregando sua fila de revisão…"}</p>}
        {vencidas===0 && !proximaHoje && <button onClick={()=>p.ir("erros")} className="mt-4 flex items-center gap-2 rounded-full border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ListChecks size={16}/> Quadro de erros</button>}
        <div className="mt-5 grid grid-cols-4 divide-x divide-slate-100 border-t border-slate-100 pt-3 text-center" role="group" aria-label="Intervalos da repetição espaçada">
          {[["1 dia","errou, volta"],["3 dias","acertou"],["7 dias","fixando"],["15 dias","quase lá"]].map(([d,t])=>
            <div key={d} className="px-1 py-1">
              <div className="text-sm font-extrabold text-violet-900">{d}</div>
              <div className="mt-0.5 text-[11px] leading-4 text-slate-600">{t}</div></div>)}
        </div>
      </div>
      <div className={card}>
        <Calendario selecionado={diaSel} onSelecionar={setDiaSel} contagens={contagens}
          destaque={p.concurso?.dataProva || ""}
          legenda={`Ponto = revisão vencida ou próxima agendada.${p.concurso?.dataProva ? ` Vermelho = prova prevista em ${dataProvaBR(p.concurso)} (previsão, sem confirmação oficial da banca).` : ""}${diaSel===isoDia(new Date())?" Você está vendo hoje.":` Dia selecionado: ${new Date(diaSel+"T12:00:00").toLocaleDateString("pt-BR")}.`}`}/>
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
    try { const j = JSON.parse(localStorage.getItem(`bancoiq_flash_manuais_${dono}`) || "[]");
      if (Array.isArray(j)) cards = j; } catch {}
    try { const j = JSON.parse(localStorage.getItem(`bancoiq_flash_agenda_${dono}`) || "{}");
      if (j && typeof j === "object" && !Array.isArray(j)) agenda = j; } catch {}
    // Id repetido no aparelho nao conta duas vezes; vencimento so vale
    // se for dia real (vazio/invalido contava como vencido na comparacao).
    const cardsIa = [...new Map(cards.filter(c => !!c && typeof c.id === "string" && c.id.startsWith("ia-"))
      .map(c => [c.id, c] as const)).values()];
    const hoje = isoDia(new Date());
    const vencidos = cardsIa.filter(c => { const v = agenda[c.id]?.vence;
      return typeof v === "string" && /^\d{4}-\d{2}-\d{2}$/.test(v)
        && isoDia(new Date(v+"T12:00:00")) === v && v <= hoje; }).length;
    const respostas = Object.values(m.respostas);
    const acertos = respostas.filter(r => r.correta).length;
    const porLei = new Map<string, { lei: string; geradas: number; resp: number; acertos: number }>();
    const nomeLei = (v:any) => typeof v === "string" && v.trim() ? v.trim() : "Lei sem nome";
    Object.values(m.geradas).forEach(g => { const lei = nomeLei(g?.lei);
      const x = porLei.get(lei) || { lei, geradas: 0, resp: 0, acertos: 0 };
      x.geradas++; porLei.set(lei, x); });
    respostas.forEach(r => { const lei = nomeLei(r?.lei);
      const x = porLei.get(lei) || { lei, geradas: 0, resp: 0, acertos: 0 };
      x.resp++; if (r.correta) x.acertos++; porLei.set(lei, x); });
    const seteDias = Array.from({ length: 7 }, (_, i) => {
      const d = new Date(); d.setDate(d.getDate() - (6 - i));
      const iso = isoDia(d);
      const doDia = respostas.filter(r => isoDia(new Date(r.em)) === iso);
      return { iso, rotulo: d.toLocaleDateString("pt-BR", { weekday: "short" }).replace(".", ""), data: d.toLocaleDateString("pt-BR"),
        resp: doDia.length, acertos: doDia.filter(r => r.correta).length }; });
    return { geradas: Math.max(Object.keys(m.geradas).length, cardsIa.length),
      respondidas: respostas.length, acertos, erros: respostas.length - acertos,
      sessoes: Object.keys(m.sessoes).length, cardsIa: cardsIa.length, vencidos,
      porLei: [...porLei.values()].sort((a, b) => b.geradas - a.geradas), seteDias };
  }, [dono, tick]);
  const taxa = dados.respondidas ? Math.round(dados.acertos / dados.respondidas * 100) : null;
  const maxDia = Math.max(1, ...dados.seteDias.map(d => d.resp));
  return <Premium><div className={card}>
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div><h2 className="flex items-center gap-2 text-[15px] font-bold leading-[22px] text-slate-900">
        <Sparkles size={18} className="shrink-0 text-violet-600"/> Questões geradas por IA</h2>
      <p className="mt-0.5 text-xs font-medium leading-5 text-slate-600">Treino da lei seca, separado do progresso oficial.</p></div>
      <button onClick={irFlashcards}
        className="shrink-0 rounded-full bg-violet-700 px-4 py-2 text-xs font-bold text-white hover:bg-violet-800">
        Revisar cartões de revisão{dados.vencidos ? ` (${dados.vencidos} ${plural(dados.vencidos,"vencido","vencidos")})` : ""}</button>
    </div>
    {dados.geradas === 0
      ? <p className="mt-3 text-sm leading-6 text-slate-600">Nenhuma questão gerada ainda. Abra uma lei no Acervo, selecione o artigo e toque em <b>Gerar IA</b> — as métricas e os cartões de revisão nascem daí, com dados reais.</p>
      : <>
      <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 xl:grid-cols-6">
        {([[dados.geradas, "questões geradas"], [dados.respondidas, "respondidas"],
           [taxa === null ? "—" : `${taxa}%`, "taxa de acerto"],
           [`${dados.acertos}/${dados.erros}`, "acertos / erros"],
           [dados.sessoes, "sessões de geração"],
           [dados.cardsIa, "cartões de revisão de IA"]] as const).map(([v, r]) =>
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
          aria-label={`${dados.acertos} questões acertadas e ${dados.erros} erradas nas geradas por IA`}>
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
                  <span className="text-xs font-normal text-slate-600"> · {l.acertos}/{l.resp} respondidas · {l.geradas} geradas</span></b></div>
              <div aria-hidden className="mt-1 h-2 overflow-hidden rounded-full bg-slate-100">
                <div className={`h-full rounded-full ${p === null ? "bg-slate-200" : p < 50 ? "bg-red-500" : p < 70 ? "bg-amber-500" : "bg-emerald-500"}`}
                  style={{ width: `${p ?? 0}%` }}/></div>
            </div>; })}</div>
        </div>
        <div>
          <div className="text-sm font-bold text-slate-900">Respostas nos últimos 7 dias</div>
          <div className="mt-2 flex h-28 items-end gap-2" role="img"
            aria-label={`Respostas de questões geradas por IA nos últimos 7 dias: ${dados.seteDias.map(d => `${d.data} (${d.rotulo}): ${d.resp} ${plural(d.resp,"resposta","respostas")}, ${d.acertos} ${plural(d.acertos,"acerto","acertos")}`).join("; ")}`}>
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
  </div></Premium>;
}
