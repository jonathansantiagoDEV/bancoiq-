"use client";
import { useEffect, useMemo, useState } from "react";
import { Target, CalendarDays, Clock3, ListChecks, Plus, Search, BookOpen, Layers, RotateCcw, Check, Trash2, Flag, Flame, FileText, Upload } from "lucide-react";

export type TelaNova = "objetivos"|"planejamento"|"sessoes"|"mural"|"estante"|"flashcards"|"vespera"|"revisoes";
type Q = { id:number; subject:string; topic:string; statement:string; correct_option:string|null; explanation:string; legal_basis:string };
type Props = {
  tela: TelaNova; api:string; authToken:string; dono:string;
  urlComAluno:(u:string)=>string;
  stats:any; questions:Q[]; sources:any[]; history:{answered_ids:number[];error_ids:number[]}|null;
  disciplinas:string[];
  ir:(v:string)=>void; revisarQuestoes:(ids:number[],titulo:string)=>void;
  abrirLei:()=>void; abrirMapas:()=>void; importar:()=>void;
};
const PROVA = new Date("2027-02-28T08:00:00-03:00");
const card = "min-w-0 rounded-3xl bg-white p-5 shadow-sm";
const titulo = "text-[26px] font-extrabold tracking-tight text-slate-900 sm:text-[32px]";
const sub = "mt-1 text-sm leading-6 text-slate-500";
function useLocal<T>(chave:string, inicial:T){
  const [valor,setValor] = useState<T>(inicial);
  useEffect(()=>{ try{ const v=localStorage.getItem(chave); if(v) setValor(JSON.parse(v)); }catch{} },[chave]);
  const salvar = (v:T|((a:T)=>T)) => setValor(prev=>{ const n = typeof v==="function" ? (v as any)(prev) : v;
    try{ localStorage.setItem(chave, JSON.stringify(n)); }catch{} return n; });
  return [valor,salvar] as const;
}
const diasAteProva = () => Math.max(0, Math.ceil((PROVA.getTime()-Date.now())/86400000));

export default function TelasNovas(p:Props){
  const [revisao,setRevisao] = useState<any>(null);
  const [simulados,setSimulados] = useState<any[]|null>(null);
  useEffect(()=>{
    const h = p.authToken ? {Authorization:`Bearer ${p.authToken}`} : undefined;
    fetch(p.urlComAluno(`${p.api}/revisao/hoje`),{headers:h}).then(r=>r.ok?r.json():null).then(setRevisao).catch(()=>{});
    fetch(p.urlComAluno(`${p.api}/simulados/historico`),{headers:h}).then(r=>r.ok?r.json():null)
      .then(d=>setSimulados(d?.simulados??[])).catch(()=>setSimulados([]));
  },[p.api,p.authToken]); // eslint-disable-line
  const dias = diasAteProva();
  const tentativas = p.stats?.attempts ?? 0;
  const acerto = tentativas ? Math.round((p.stats.correct/tentativas)*100) : null;
  const topicos = useMemo(()=>new Set(p.questions.map(q=>`${q.subject}|${q.topic}`)).size,[p.questions]);
  const topicosPraticados = useMemo(()=>{
    const ids = new Set(p.history?.answered_ids??[]);
    return new Set(p.questions.filter(q=>ids.has(q.id)).map(q=>`${q.subject}|${q.topic}`)).size;
  },[p.questions,p.history]);
  const ultimoSimulado = simulados?.find((s:any)=>s.status!=="em_andamento") ?? simulados?.[0];

  if(p.tela==="objetivos") return <div className="space-y-5">
    <div><h1 className={titulo}>Objetivos</h1><p className={sub}>Seu alvo, com números reais do seu estudo. Sem dado, sem invenção.</p></div>
    <div className="overflow-hidden rounded-3xl bg-blue-600 p-6 text-white shadow-sm sm:p-8">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-widest text-blue-100"><Target size={16}/> Objetivo principal</div>
      <div className="mt-3 text-2xl font-extrabold sm:text-3xl">Técnico da Defensoria — DPE-PB</div>
      <p className="mt-2 max-w-xl text-sm leading-6 text-blue-100">Prova em 28/02/2027, banca FCC. Meta de trabalho: 32 a 34 acertos nas 40 de Conhecimentos Específicos.</p>
      <div className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[["Dias até a prova",String(dias)],["Semanas restantes",String(Math.ceil(dias/7))],
          ["Tópicos praticados", topicos?`${topicosPraticados}/${topicos}`:"sem dados"],
          ["Último simulado", ultimoSimulado?.nota!=null?`${ultimoSimulado.nota}/100`:ultimoSimulado?"em andamento":"sem dados"]
        ].map(([r,v])=><div key={r} className="rounded-2xl bg-white/15 p-4"><div className="text-[11px] font-semibold uppercase tracking-wider text-blue-100">{r}</div><div className="mt-1 text-2xl font-extrabold">{v}</div></div>)}
      </div>
    </div>
    <div className="grid gap-4 sm:grid-cols-3">
      <div className={card}><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Questões respondidas</div><div className="mt-2 text-3xl font-extrabold">{tentativas||"sem dados"}</div></div>
      <div className={card}><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Taxa de acerto</div><div className="mt-2 text-3xl font-extrabold">{acerto!==null?`${acerto}%`:"sem dados"}</div></div>
      <div className={card}><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Revisões vencidas</div><div className="mt-2 text-3xl font-extrabold">{revisao?.vencidas??"sem dados"}</div></div>
    </div>
    <div className={card}><div className="font-bold">Próximo passo</div>
      <p className="mt-2 text-sm leading-6 text-slate-600">{(revisao?.vencidas??0)>0
        ? `Você tem ${revisao.vencidas} revisão(ões) vencida(s). Revisão antes de matéria nova.`
        : "Sem revisão vencida. Siga a fila de hoje e feche com a lista de erros."}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <button onClick={()=>p.ir("painel")} className="rounded-full bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700">Ver a fila de hoje</button>
        <button onClick={()=>p.ir("simulado")} className="rounded-full border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Fazer simulado</button>
      </div></div>
  </div>;

  if(p.tela==="planejamento") return <Planejamento {...p} dias={dias}/>;
  if(p.tela==="sessoes") return <Sessoes {...p} acerto={acerto}/>;
  if(p.tela==="mural") return <Mural dono={p.dono}/>;
  if(p.tela==="estante") return <Estante {...p}/>;
  if(p.tela==="flashcards") return <Flashcards {...p}/>;
  if(p.tela==="vespera") return <Vespera {...p} dias={dias}/>;
  return <Revisoes {...p} revisao={revisao}/>;
}

function Planejamento(p:Props & {dias:number}){
  const [formato,setFormato] = useLocal<"ciclo"|"semana"|"dia">(`bancoiq_plano_formato_${p.dono}`,"ciclo");
  const [feitos,setFeitos] = useLocal<number[]>(`bancoiq_plano_feitos_${p.dono}`,[]);
  const [metas,setMetas] = useLocal(`bancoiq_plano_metas_${p.dono}`,{horas:15,questoes:200,reservarRevisoes:true,portuguesDiario:true});
  const blocos = p.disciplinas.filter(d=>d!=="A classificar");
  const atual = blocos.findIndex((_,i)=>!feitos.includes(i));
  const formatos = [
    ["ciclo","Ciclo de estudos","Fila de blocos que gira: terminou um, entra o próximo, sem depender do relógio.","Se um dia rende menos, a fila espera — nada atrasa no papel."],
    ["semana","Metas da semana","Você define horas e questões da semana e distribui como der.","Liberdade total, mas exige conferir o placar toda semana."],
    ["dia","Grade por dia","Matéria fixa por dia da semana, como o cronograma atual.","Previsível; um dia perdido vira buraco na grade."],
  ] as const;
  return <div className="space-y-5">
    <div><h1 className={titulo}>Planejamento</h1><p className={sub}>Escolha o formato. Faltam {p.dias} dias para a prova — o plano cabe nas suas 3h por dia.</p></div>
    <div className="grid gap-3 md:grid-cols-3">{formatos.map(([id,nome,pro,contra])=>
      <button key={id} onClick={()=>setFormato(id)} aria-pressed={formato===id}
        className={`rounded-3xl p-5 text-left shadow-sm transition ${formato===id?"bg-blue-600 text-white":"bg-white hover:bg-blue-50"}`}>
        <div className="flex items-center justify-between font-bold">{nome}{formato===id&&<Check size={18}/>}</div>
        <p className={`mt-2 text-sm leading-6 ${formato===id?"text-blue-100":"text-slate-600"}`}>{pro}</p>
        <p className={`mt-2 text-xs leading-5 ${formato===id?"text-blue-200":"text-slate-400"}`}>{contra}</p>
      </button>)}</div>
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex flex-wrap items-center justify-between gap-2"><div className="font-bold">Fila de blocos · 50 min cada</div>
        <button onClick={()=>setFeitos([])} className="text-xs font-semibold text-blue-600 underline">Reiniciar a volta</button></div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2">{blocos.map((d,i)=>{
          const feito = feitos.includes(i), ehAtual = i===atual;
          return <div key={d} className={`flex items-center gap-3 rounded-2xl border p-3 ${ehAtual?"border-blue-600 bg-blue-50":"border-slate-100"}`}>
            <button aria-label={feito?`Desmarcar ${d}`:`Concluir bloco de ${d}`}
              onClick={()=>setFeitos(f=>feito?f.filter(x=>x!==i):[...f,i])}
              className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${feito?"bg-emerald-500 text-white":ehAtual?"bg-blue-600 text-white":"bg-slate-100 text-slate-500"}`}>
              {feito?<Check size={18}/>:<span className="text-xs font-bold">{i+1}</span>}</button>
            <div className="min-w-0 flex-1"><div className="truncate text-sm font-semibold">{d}</div>
            <div className="text-xs text-slate-500">{feito?"Concluído":ehAtual?"Agora":"Pendente"} · 50 min</div></div>
            {ehAtual&&<button onClick={()=>p.ir("resolver")} className="shrink-0 rounded-full bg-blue-600 px-3 py-2 text-xs font-semibold text-white">Estudar</button>}
          </div>;})}</div>
        <p className="mt-4 text-xs text-slate-500">{feitos.length} de {blocos.length} blocos nesta volta · {(blocos.length*50/60).toFixed(1).replace(".",",")}h por volta completa.</p>
      </div>
      <div className="space-y-4">
        <div className={card}><div className="font-bold">Metas da semana</div>
          <label className="mt-4 block text-sm text-slate-600">Horas de estudo
            <input type="number" min={1} max={60} value={metas.horas} onChange={e=>setMetas(m=>({...m,horas:Number(e.target.value)||0}))}
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5"/></label>
          <label className="mt-3 block text-sm text-slate-600">Questões
            <input type="number" min={0} max={2000} step={10} value={metas.questoes} onChange={e=>setMetas(m=>({...m,questoes:Number(e.target.value)||0}))}
              className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5"/></label>
          <p className="mt-3 text-xs leading-5 text-slate-500">Respondidas até agora no total: {p.stats?.attempts??"sem dados"}.</p>
        </div>
        <div className={card}><div className="font-bold">Ajustes</div>
          {([["reservarRevisoes","Reservar tempo para revisões vencidas"],["portuguesDiario","Português todo dia (30 min)"]] as const).map(([k,rotulo])=>
            <label key={k} className="mt-3 flex cursor-pointer items-center justify-between gap-3 text-sm text-slate-700">{rotulo}
              <input type="checkbox" checked={!!metas[k]} onChange={e=>setMetas(m=>({...m,[k]:e.target.checked}))} className="h-5 w-5 accent-violet-600"/></label>)}
          <p className="mt-3 text-xs text-slate-500">Formato, blocos e metas ficam salvos neste aparelho/conta.</p>
        </div>
      </div>
    </div>
  </div>;
}

function Sessoes(p:Props & {acerto:number|null}){
  const [log] = useLocal<Record<string,number>>(`bancoiq_sessoes_log_${p.dono}`,{});
  const hoje = new Date().toISOString().slice(0,10);
  const soma = (dias:number)=>Object.entries(log).filter(([d])=>(Date.now()-new Date(d).getTime())<dias*86400000)
    .reduce((n,[,v])=>n+v,0);
  const fmt = (min:number)=>min?`${Math.floor(min/60)}h${String(min%60).padStart(2,"0")}`:"sem dados";
  let seguidos = 0; const d = new Date();
  while(log[d.toISOString().slice(0,10)]){ seguidos++; d.setDate(d.getDate()-1); }
  const tem = Object.keys(log).length>0 || (p.stats?.attempts??0)>0;
  return <div className="space-y-5">
    <div><h1 className={titulo}>Sessões de estudo</h1><p className={sub}>Tempo registrado pelo cronômetro e questões do seu progresso real.</p></div>
    {!tem ? <div className={`${card} py-14 text-center`}>
      <Clock3 className="mx-auto text-blue-600" size={40}/>
      <div className="mt-4 text-xl font-extrabold">Nenhuma sessão registrada ainda</div>
      <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">Inicie o cronômetro de estudos ou responda questões e esta tela passa a mostrar seu ritmo de verdade.</p>
      <button onClick={()=>p.ir("resolver")} className="mt-6 rounded-full bg-blue-600 px-6 py-3 text-sm font-semibold text-white">Resolver questões</button></div>
    : <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {[["Hoje",fmt(log[hoje]??0)],["Últimos 7 dias",fmt(soma(7))],["Últimos 30 dias",fmt(soma(30))],
        ["Dias seguidos",seguidos?String(seguidos):"sem dados"],
        ["Questões respondidas",String(p.stats?.attempts??"sem dados")],
        ["Taxa de acerto",p.acerto!==null?`${p.acerto}%`:"sem dados"],
        ["Tempo médio/questão",p.stats?.avg_seconds?`${p.stats.avg_seconds}s`:"sem dados"],
        ["Questões no acervo",String(p.questions.length)]].map(([r,v])=>
        <div key={r} className={card}><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{r}</div>
        <div className="mt-2 text-2xl font-extrabold">{v}</div></div>)}
    </div>}
  </div>;
}

type Tarefa = { id:number; texto:string; feita:boolean; data:string };
function Mural({dono}:{dono:string}){
  const [tarefas,setTarefas] = useLocal<Tarefa[]>(`bancoiq_mural_${dono}`,[]);
  const [nova,setNova] = useState(""); const [busca,setBusca] = useState("");
  const agora = new Date(); const ano=agora.getFullYear(), mes=agora.getMonth();
  const primeiro = new Date(ano,mes,1).getDay(), totalDias = new Date(ano,mes+1,0).getDate();
  const visiveis = tarefas.filter(t=>t.texto.toLowerCase().includes(busca.toLowerCase()));
  const adicionar = ()=>{ if(!nova.trim()) return;
    setTarefas(t=>[{id:Date.now(),texto:nova.trim(),feita:false,data:new Date().toISOString().slice(0,10)},...t]); setNova(""); };
  return <div className="space-y-5">
    <div><h1 className={titulo}>Mural</h1><p className={sub}>Tarefas simples do estudo, salvas neste aparelho/conta.</p></div>
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex flex-wrap gap-2">
          <input value={nova} onChange={e=>setNova(e.target.value)} onKeyDown={e=>e.key==="Enter"&&adicionar()}
            placeholder="Nova tarefa (ex.: revisar erros de Constitucional)" className="min-w-0 flex-1 rounded-full border border-slate-200 px-4 py-3 text-sm"/>
          <button onClick={adicionar} className="flex items-center gap-1 rounded-full bg-blue-600 px-5 py-3 text-sm font-semibold text-white"><Plus size={16}/> Adicionar</button>
        </div>
        <div className="relative mt-3"><Search size={16} className="absolute left-4 top-3.5 text-slate-400"/>
          <input value={busca} onChange={e=>setBusca(e.target.value)} placeholder="Buscar tarefa"
            className="w-full rounded-full border border-slate-200 py-3 pl-11 pr-4 text-sm"/></div>
        {visiveis.length===0 ? <p className="py-10 text-center text-sm text-slate-500">{tarefas.length?"Nenhuma tarefa com esse texto.":"Nenhuma tarefa ainda. Adicione a primeira acima."}</p>
        : <div className="mt-4 space-y-2">{visiveis.map(t=>
          <div key={t.id} className="flex items-center gap-3 rounded-2xl border border-slate-100 p-3">
            <button aria-label={t.feita?"Reabrir tarefa":"Concluir tarefa"}
              onClick={()=>setTarefas(ts=>ts.map(x=>x.id===t.id?{...x,feita:!x.feita}:x))}
              className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${t.feita?"bg-emerald-500 text-white":"border border-slate-300 text-transparent"}`}><Check size={16}/></button>
            <span className={`min-w-0 flex-1 break-words text-sm ${t.feita?"text-slate-400 line-through":"font-medium"}`}>{t.texto}</span>
            <button aria-label="Excluir tarefa" onClick={()=>setTarefas(ts=>ts.filter(x=>x.id!==t.id))}
              className="shrink-0 rounded-full p-2 text-slate-400 hover:bg-red-50 hover:text-red-600"><Trash2 size={16}/></button>
          </div>)}</div>}
      </div>
      <div className={card}>
        <div className="flex items-center gap-2 font-bold"><CalendarDays size={18} className="text-blue-600"/>
          {agora.toLocaleDateString("pt-BR",{month:"long",year:"numeric"})}</div>
        <div className="mt-4 grid grid-cols-7 gap-1 text-center text-xs">
          {["D","S","T","Q","Q","S","S"].map((d,i)=><div key={i} className="py-1 font-bold text-slate-400">{d}</div>)}
          {Array.from({length:primeiro}).map((_,i)=><div key={`v${i}`}/>)}
          {Array.from({length:totalDias}).map((_,i)=>{ const dia=i+1;
            const temTarefa = tarefas.some(t=>t.data===`${ano}-${String(mes+1).padStart(2,"0")}-${String(dia).padStart(2,"0")}`);
            return <div key={dia} className={`rounded-full py-1.5 ${dia===agora.getDate()?"bg-blue-600 font-bold text-white":temTarefa?"bg-blue-50 font-semibold text-blue-700":"text-slate-600"}`}>{dia}</div>; })}
        </div>
        <p className="mt-3 text-xs text-slate-500">Prova: 28/02/2027. Dias com tarefa aparecem destacados.</p>
      </div>
    </div>
  </div>;
}

function Estante(p:Props){
  return <div className="space-y-5">
    <div><h1 className={titulo}>Estante</h1><p className={sub}>Seus materiais num lugar só: lei seca, mapas e arquivos importados.</p></div>
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      <button onClick={p.abrirLei} className={`${card} text-left transition hover:bg-blue-50`}>
        <BookOpen className="text-blue-600" size={28}/><div className="mt-3 font-bold">Lei seca do edital</div>
        <p className="mt-1 text-sm text-slate-500">CF, LC 80/1994, CDC, ECA, LBI e as demais leis, com marcador e filtro por artigo.</p></button>
      <button onClick={p.abrirMapas} className={`${card} text-left transition hover:bg-blue-50`}>
        <Layers className="text-blue-600" size={28}/><div className="mt-3 font-bold">Mapas mentais</div>
        <p className="mt-1 text-sm text-slate-500">Seus mapas salvos, sincronizados com a conta.</p></button>
      <button onClick={p.importar} className={`${card} text-left transition hover:bg-blue-50`}>
        <Upload className="text-blue-600" size={28}/><div className="mt-3 font-bold">Adicionar PDF</div>
        <p className="mt-1 text-sm text-slate-500">Envie um PDF de questões e ele entra no acervo, com gabarito quando houver.</p></button>
    </div>
    <div className={card}><div className="font-bold">Arquivos importados ({p.sources.length})</div>
      {p.sources.length===0 ? <p className="mt-3 text-sm text-slate-500">Nenhum arquivo importado ainda.</p>
      : <div className="mt-3 divide-y divide-slate-100">{p.sources.map((s:any)=>
        <div key={s.id} className="flex items-center gap-3 py-3">
          <FileText size={18} className="shrink-0 text-blue-600"/>
          <div className="min-w-0 flex-1"><div className="break-words text-sm font-semibold">{s.original_name}</div>
          <div className="text-xs text-slate-500">{s.questions} questões{s.created_at?` · ${new Date(s.created_at).toLocaleDateString("pt-BR")}`:""}</div></div>
          <button onClick={()=>p.ir("acervo")} className="shrink-0 rounded-full border border-slate-200 px-3 py-2 text-xs font-semibold">Abrir</button>
        </div>)}</div>}
    </div>
  </div>;
}

function Flashcards(p:Props){
  const erros = useMemo(()=>{ const ids=new Set(p.history?.error_ids??[]);
    return p.questions.filter(q=>ids.has(q.id) && q.correct_option); },[p.questions,p.history]);
  const [idx,setIdx] = useState(0); const [virado,setVirado] = useState(false);
  const [sei,setSei] = useLocal<Record<number,string>>(`bancoiq_flash_${p.dono}`,{});
  const q = erros[idx % Math.max(1,erros.length)];
  const responder = (sabe:boolean)=>{ if(!q) return;
    setSei(s=>({...s,[q.id]:sabe?"sei":"nao"})); setVirado(false); setIdx(i=>i+1); };
  return <div className="space-y-5">
    <div><h1 className={titulo}>Flashcards</h1><p className={sub}>Cards nascidos dos seus erros reais. Vire, diga se sabe, e a revisão espaçada traz de volta.</p></div>
    {erros.length===0 ? <div className={`${card} py-14 text-center`}>
      <Layers className="mx-auto text-blue-600" size={40}/>
      <div className="mt-4 text-xl font-extrabold">Nenhum flashcard ainda</div>
      <p className="mx-auto mt-2 max-w-md text-sm leading-6 text-slate-500">Responda questões: cada erro vira um card aqui, com a regra certa no verso.</p>
      <button onClick={()=>p.ir("resolver")} className="mt-6 rounded-full bg-blue-600 px-6 py-3 text-sm font-semibold text-white">Resolver questões</button></div>
    : q && <div className="mx-auto max-w-2xl">
      <div className="mb-3 flex justify-between text-xs font-semibold text-slate-500">
        <span>Card {(idx%erros.length)+1} de {erros.length}</span>
        <span>{Object.values(sei).filter(v=>v==="sei").length} marcados como “sei”</span></div>
      <button onClick={()=>setVirado(v=>!v)} aria-label="Virar o card"
        className="block min-h-[280px] w-full rounded-3xl bg-white p-6 text-left shadow-sm transition hover:bg-blue-50 sm:p-8">
        <div className="text-xs font-bold uppercase tracking-wider text-blue-600">{q.subject} · {q.topic}</div>
        {!virado ? <>
          <p className="mt-4 break-words text-base font-semibold leading-7 sm:text-lg">{q.statement}</p>
          <p className="mt-6 text-sm text-slate-400">Toque para virar e ver a regra certa.</p></>
        : <>
          <div className="mt-4 text-2xl font-extrabold text-emerald-700">Alternativa {q.correct_option}</div>
          <p className="mt-3 break-words text-sm leading-6 text-slate-700">{q.explanation||"Comentário ainda não cadastrado."}</p>
          {q.legal_basis&&<p className="mt-3 text-xs font-semibold text-slate-500">Fundamentação: {q.legal_basis}</p>}</>}
      </button>
      {virado && <div className="mt-4 grid grid-cols-2 gap-3">
        <button onClick={()=>responder(false)} className="rounded-full border border-red-200 py-3.5 text-sm font-bold text-red-700 hover:bg-red-50">Não sei ainda</button>
        <button onClick={()=>responder(true)} className="rounded-full bg-emerald-600 py-3.5 text-sm font-bold text-white hover:bg-emerald-700">Sei</button>
      </div>}
    </div>}
  </div>;
}

function Vespera(p:Props & {dias:number}){
  const [semanas,setSemanas] = useLocal<number>(`bancoiq_vespera_semanas_${p.dono}`,2);
  const abreEm = semanas*7; const aberta = p.dias<=abreEm;
  const erros = p.history?.error_ids?.length ?? 0;
  return <div className="space-y-5">
    <div><h1 className={titulo}>Revisão de véspera</h1><p className={sub}>A lista final: seus erros, prazos secos e artigos que mais caem, reunidos perto da prova.</p></div>
    <div className={`${card} py-10 text-center`}>
      <Flag className="mx-auto text-blue-600" size={40}/>
      <div className="mt-4 text-2xl font-extrabold">{aberta?"Aberta — reta final!":`Abre em ${Math.max(0,p.dias-abreEm)} dias`}</div>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-500">
        {aberta ? "Chegou a hora de revisar só o que você erra e os números secos. Nada de matéria nova."
        : `Faltam ${p.dias} dias para a prova. A revisão de véspera abre ${semanas} semana(s) antes, alimentada pelos seus erros (${erros} até agora), grifos e revisões vencidas.`}</p>
      <label className="mx-auto mt-6 block max-w-xs text-sm text-slate-600">Abrir quantas semanas antes?
        <select value={semanas} onChange={e=>setSemanas(Number(e.target.value))}
          className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5">
          {[1,2,3,4].map(n=><option key={n} value={n}>{n} semana{n>1?"s":""} antes</option>)}</select></label>
      {aberta && erros>0 && <button onClick={()=>p.revisarQuestoes(p.history!.error_ids,"Revisão de véspera — seus erros")}
        className="mt-6 rounded-full bg-blue-600 px-6 py-3 text-sm font-semibold text-white">Revisar meus erros agora</button>}
    </div>
  </div>;
}

function Revisoes(p:Props & {revisao:any}){
  const r = p.revisao;
  const agora = new Date(); const ano=agora.getFullYear(), mes=agora.getMonth();
  const primeiro = new Date(ano,mes,1).getDay(), totalDias = new Date(ano,mes+1,0).getDate();
  return <div className="space-y-5">
    <div><h1 className={titulo}>Revisões</h1><p className={sub}>Repetição espaçada dos seus erros: 1, 3, 7 e 15 dias.</p></div>
    <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
      {[["Vencidas hoje",r?.vencidas??"sem dados"],["Na fila",r?.total??r?.na_fila??"sem dados"],
        ["Erros registrados",p.history?.error_ids?.length??"sem dados"],
        ["Próxima revisão",r?.proxima_data?new Date(r.proxima_data).toLocaleDateString("pt-BR"):"sem dados"]].map(([rot,v])=>
        <div key={rot as string} className={card}><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">{rot}</div>
        <div className="mt-2 text-2xl font-extrabold">{v}</div></div>)}
    </div>
    <div className="grid items-start gap-5 xl:grid-cols-[1fr_340px]">
      <div className={card}>
        <div className="flex items-center gap-2 font-bold"><Flame size={18} className="text-blue-600"/> Fila de hoje</div>
        {(r?.vencidas??0)>0
          ? <><p className="mt-3 text-sm leading-6 text-slate-600">{r.vencidas} questão(ões) vencida(s) esperando. Revisar hoje é o que fixa.</p>
            <button onClick={()=>p.ir("desempenho")} className="mt-4 flex items-center gap-2 rounded-full bg-blue-600 px-5 py-3 text-sm font-semibold text-white"><RotateCcw size={16}/> Revisar agora</button></>
          : <p className="mt-3 text-sm leading-6 text-slate-600">Nenhuma revisão vencida agora. Errou uma questão, ela entra na fila e volta em 1 dia.</p>}
        <button onClick={()=>p.ir("erros")} className="mt-4 flex items-center gap-2 rounded-full border border-slate-200 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ListChecks size={16}/> Quadro de erros</button>
      </div>
      <div className={card}>
        <div className="flex items-center gap-2 font-bold"><CalendarDays size={18} className="text-blue-600"/>
          {agora.toLocaleDateString("pt-BR",{month:"long",year:"numeric"})}</div>
        <div className="mt-4 grid grid-cols-7 gap-1 text-center text-xs">
          {["D","S","T","Q","Q","S","S"].map((d,i)=><div key={i} className="py-1 font-bold text-slate-400">{d}</div>)}
          {Array.from({length:primeiro}).map((_,i)=><div key={`v${i}`}/>)}
          {Array.from({length:totalDias}).map((_,i)=><div key={i}
            className={`rounded-full py-1.5 ${i+1===agora.getDate()?"bg-blue-600 font-bold text-white":"text-slate-600"}`}>{i+1}</div>)}
        </div>
        <p className="mt-3 text-xs text-slate-500">Hoje destacado. Prova em 28/02/2027.</p>
      </div>
    </div>
  </div>;
}
