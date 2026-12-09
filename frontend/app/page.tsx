"use client";
import { useEffect, useMemo, useState } from "react";
import { BookOpen, Clock3, FileUp, GraduationCap, LayoutDashboard, ListChecks, Target, ChevronRight, ChevronLeft, CheckCircle2, XCircle, RotateCcw } from "lucide-react";

type Question = { id:number; subject:string; topic:string; statement:string; option_a:string; option_b:string; option_c:string; option_d:string; option_e:string; correct_option:string|null; explanation:string; legal_basis:string };
const demo: Question[] = [
 {id:1,subject:"Direito Constitucional",topic:"Direitos e garantias fundamentais",statement:"A respeito dos direitos e garantias fundamentais previstos na Constituição Federal de 1988, assinale a alternativa correta.",option_a:"Os direitos fundamentais possuem aplicação restrita às relações entre particulares.",option_b:"As normas definidoras dos direitos e garantias fundamentais têm aplicação imediata.",option_c:"Os direitos fundamentais não admitem limitações constitucionais.",option_d:"Os direitos sociais não integram o conjunto dos direitos fundamentais.",option_e:"A Constituição impede a proteção judicial dos direitos fundamentais.",correct_option:"B",explanation:"O art. 5º, § 1º, da Constituição Federal determina que as normas definidoras dos direitos e garantias fundamentais têm aplicação imediata. Isso não significa que todas tenham eficácia plena e irrestrita, pois a aplicabilidade deve ser compreendida conforme a estrutura de cada norma.",legal_basis:"Constituição Federal, art. 5º, § 1º."},
 {id:2,subject:"Direito Administrativo",topic:"Princípios da Administração Pública",statement:"No que se refere aos princípios expressos da Administração Pública, previstos no caput do art. 37 da Constituição Federal, assinale a alternativa correta.",option_a:"A publicidade é princípio absoluto e não admite hipóteses constitucionais de restrição.",option_b:"A eficiência foi incluída expressamente no texto constitucional pela Constituição de 1988, em sua redação original.",option_c:"A Administração Pública direta e indireta de qualquer dos Poderes da União, dos Estados, do Distrito Federal e dos Municípios deve obedecer aos princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência.",option_d:"A moralidade administrativa se confunde integralmente com a moral comum.",option_e:"O princípio da legalidade autoriza o administrador a agir sempre que não houver proibição expressa.",correct_option:"C",explanation:"O caput do art. 37 da Constituição Federal enumera expressamente os princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência, aplicáveis à Administração Pública direta e indireta de todos os entes federativos e Poderes.",legal_basis:"Constituição Federal, art. 37, caput."}
];
const options = ["A","B","C","D","E"] as const;
const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Home() {
 const [questions,setQuestions] = useState<Question[]>(demo);
 const [index,setIndex] = useState(0);
 const [selected,setSelected] = useState<string|null>(null);
 const [phase,setPhase] = useState<"answering"|"feedback"|"comment">("answering");
 const [seconds,setSeconds] = useState(180);
 const [elapsed,setElapsed] = useState(0);
 const [attempts,setAttempts] = useState<{correct:boolean; subject:string}[]>([]);
 const [file,setFile] = useState<File|null>(null);
 const [uploadMessage,setUploadMessage] = useState("");
 const [uploading,setUploading] = useState(false);
 const [answersMap,setAnswersMap] = useState<Record<number,string|null>>({});
 const q = questions[index];
 const correct = !!q?.correct_option && selected === q.correct_option;
 const answered = phase !== "answering";

 useEffect(() => { fetch(`${API}/questions`).then(r=>r.ok?r.json():[]).then((data:Question[])=>{if(data.length) setQuestions(data)}).catch(()=>{}); }, []);
 useEffect(() => {
   if (phase !== "answering") return;
   const timer = window.setInterval(() => setSeconds(s => Math.max(0,s-1)),1000);
   return () => window.clearInterval(timer);
 }, [phase,index]);
 useEffect(() => {
   if (seconds !== 0 || phase !== "answering" || !q) return;
   setSelected(null); setPhase("comment"); setElapsed(180); setAnswersMap(m=>({...m,[q.id]:null}));
   fetch(`${API}/attempts`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question_id:q.id,timed_out:true,elapsed_seconds:180})}).catch(()=>{});
   setAttempts(a=>[...a,{correct:false,subject:q.subject}]);
 }, [seconds,phase,q]);

 const answer = (letter:string) => {
   if (phase !== "answering" || !q) return;
   setSelected(letter); setElapsed(180-seconds); setPhase("feedback"); setAnswersMap(m=>({...m,[q.id]:letter}));
   const isCorrect = !!q.correct_option && letter===q.correct_option;
   setAttempts(a=>[...a,{correct:isCorrect,subject:q.subject}]);
   fetch(`${API}/attempts`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({question_id:q.id,selected_option:letter,elapsed_seconds:180-seconds})}).catch(()=>{});
   window.setTimeout(()=>setPhase("comment"),2000);
 };
 const goTo = (i:number) => {
   const target = questions[i]; if(!target) return;
   setIndex(i);
   if (target.id in answersMap) { setSelected(answersMap[target.id]); setPhase("comment"); }
   else { setSelected(null); setPhase("answering"); setSeconds(180); }
 };
 const next = () => goTo(index < questions.length-1 ? index+1 : 0);
 const prev = () => { if(index>0) goTo(index-1); };
 const upload = async () => {
   if(!file) return;
   setUploading(true); setUploadMessage("");
   const data = new FormData(); data.append("file",file);
   try { const response = await fetch(`${API}/imports`,{method:"POST",body:data}); const result=await response.json(); if(!response.ok) throw new Error(result.detail || "Falha no envio"); setUploadMessage(`${result.message} Texto extraído: ${result.extracted_characters} caracteres.`); }
   catch(e) { setUploadMessage(e instanceof TypeError ? `Não foi possível conectar à API (${API}). Verifique NEXT_PUBLIC_API_URL e o CORS do backend.` : (e instanceof Error ? e.message : "Falha no envio.")); }
   finally { setUploading(false); }
 };
 const stats = useMemo(()=>({total:attempts.length,correct:attempts.filter(a=>a.correct).length}),[attempts]);
 const optionsText = [q.option_a,q.option_b,q.option_c,q.option_d,q.option_e];
 const mmss = `${String(Math.floor(seconds/60)).padStart(2,"0")}:${String(seconds%60).padStart(2,"0")}`;

 return <main className="min-h-screen">
  <header className="bg-[#101d35] text-white"><div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-4"><div className="flex items-center gap-3"><div className="rounded-xl bg-blue-500 p-2"><GraduationCap size={23}/></div><div><div className="font-bold tracking-wide">DPE-PB <span className="text-blue-300">QUESTÕES</span></div><div className="text-xs text-slate-300">Seu ambiente pessoal de preparação</div></div></div><div className="hidden items-center gap-2 text-sm text-slate-300 sm:flex"><span className="h-2 w-2 rounded-full bg-emerald-400"/> Banco pessoal de questões</div></div></header>
  <div className="mx-auto grid max-w-7xl gap-6 px-5 py-7 lg:grid-cols-[230px_1fr]">
   <aside className="space-y-2">
    <div className="mb-4 rounded-2xl bg-white p-4 shadow-sm"><div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Área de estudos</div><div className="mt-1 text-lg font-bold">DPE-PB</div><div className="text-sm text-slate-500">Preparação direcionada</div></div>
    {[["Painel",LayoutDashboard],["Resolver questões",ListChecks],["Meu acervo",BookOpen],["Importar materiais",FileUp],["Desempenho",Target]].map(([label,Icon]:any,i)=><div key={label} className={`flex items-center gap-3 rounded-xl px-4 py-3 text-sm ${i===1?"bg-blue-600 font-semibold text-white":"bg-white text-slate-600 shadow-sm"}`}><Icon size={17}/>{label}</div>)}
    <div className="rounded-xl border border-blue-100 bg-blue-50 p-4 text-xs leading-5 text-blue-900"><b>Regra de estudo</b><br/>3 minutos por questão. Correção após 2 segundos. Avanço manual.</div>
   </aside>
   <section className="space-y-5">
    <div className="grid gap-3 sm:grid-cols-3">
     <div className="rounded-2xl bg-white p-4 shadow-sm"><div className="flex items-center justify-between text-sm text-slate-500">Questões no treino <BookOpen size={18}/></div><div className="mt-2 text-2xl font-bold">{questions.length}</div></div>
     <div className="rounded-2xl bg-white p-4 shadow-sm"><div className="flex items-center justify-between text-sm text-slate-500">Respondidas <ListChecks size={18}/></div><div className="mt-2 text-2xl font-bold">{stats.total}</div></div>
     <div className="rounded-2xl bg-white p-4 shadow-sm"><div className="flex items-center justify-between text-sm text-slate-500">Taxa de acerto <Target size={18}/></div><div className="mt-2 text-2xl font-bold">{stats.total?Math.round(stats.correct/stats.total*100):0}%</div></div>
    </div>
    <div className="grid gap-5 xl:grid-cols-[1fr_300px]">
     <div className="rounded-2xl bg-white p-5 shadow-sm sm:p-7">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4"><div><div className="text-xs font-semibold uppercase tracking-wider text-blue-600">{q.subject}</div><div className="mt-1 text-sm text-slate-500">{q.topic}</div></div><div className={`flex items-center gap-2 rounded-xl px-3 py-2 font-mono text-lg font-bold ${seconds<=30?"bg-red-50 text-red-600":"bg-slate-100 text-slate-800"}`}><Clock3 size={18}/>{mmss}</div></div>
      <div className="mt-6 flex items-center justify-between text-sm text-slate-500"><span>Questão {index+1} de {questions.length}</span><span className="rounded-full bg-slate-100 px-3 py-1 text-xs">Perfil FCC</span></div>
      <h1 className="mt-5 text-lg font-semibold leading-8 text-slate-900">{q.statement}</h1>
      {phase!=="comment" ? <div className="mt-6 space-y-3">{options.map((letter,i)=>{const isSelected=selected===letter; const isRight=letter===q.correct_option; let style="border-slate-200 bg-white hover:border-blue-300 hover:bg-blue-50"; if(phase==="feedback"&&isSelected) style=correct?"border-green-600 bg-green-50 text-green-950 correct-pulse":"border-red-600 bg-red-50 text-red-950 wrong-pulse"; return <button key={letter} disabled={answered} onClick={()=>answer(letter)} className={`flex w-full items-start gap-3 rounded-xl border p-4 text-left transition ${style} disabled:cursor-default`}><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-current/20 text-sm font-bold">{letter}</span><span className="pt-1 text-sm leading-6">{optionsText[i]}</span>{phase==="feedback"&&isSelected&&(correct?<CheckCircle2 className="ml-auto mt-1 shrink-0 text-green-700"/>:<XCircle className="ml-auto mt-1 shrink-0 text-red-700"/>)}</button>})}</div> :
       <div className="flip-in mt-6 rounded-2xl border border-emerald-200 bg-emerald-50 p-5 [perspective:1000px]"><div className="flex items-center justify-between"><div className="text-xs font-bold uppercase tracking-wider text-emerald-800">Gabarito comentado</div><span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-emerald-800">{selected===q.correct_option?"Resposta correta":"Resposta incorreta"}</span></div><div className="mt-4 text-3xl font-extrabold text-emerald-800">Alternativa {q.correct_option || "pendente"}</div><p className="mt-3 text-sm font-semibold leading-6 text-slate-800">{q.correct_option?optionsText[options.indexOf(q.correct_option as any)]:"O gabarito desta questão ainda não foi confirmado."}</p><div className="mt-4 border-t border-emerald-200 pt-4"><div className="text-sm font-bold text-slate-900">Comentário</div><p className="mt-2 text-sm leading-6 text-slate-700">{q.explanation || "Comentário ainda não cadastrado."}</p>{q.legal_basis&&<p className="mt-3 text-xs font-semibold text-slate-600">Fundamentação: {q.legal_basis}</p>}</div></div>}
      {phase==="feedback"&&<div className={`mt-4 rounded-lg px-4 py-3 text-sm font-semibold ${correct?"bg-green-50 text-green-800":"bg-red-50 text-red-800"}`}>{correct?"Resposta correta!":"Resposta incorreta."} Exibindo o comentário em 2 segundos…</div>}
      <div className="mt-5 flex gap-3"><button onClick={prev} disabled={index===0} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-5 py-4 font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-40"><ChevronLeft size={18}/> Anterior</button>{phase==="comment"&&<button onClick={next} className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-4 font-semibold text-white shadow-sm transition hover:bg-blue-700">Próxima questão <ChevronRight size={18}/></button>}</div>
      <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-400"><span>As respostas são registradas no seu histórico.</span><span>Questão {q.id}</span></div>
     </div>
     <div className="space-y-4">
      <div className="rounded-2xl bg-white p-5 shadow-sm"><div className="flex items-center gap-2 font-bold"><FileUp size={18} className="text-blue-600"/> Adicionar ao acervo</div><p className="mt-2 text-sm leading-6 text-slate-500">Envie PDFs, DOCX ou imagens. O arquivo original é preservado para processamento.</p><label className="mt-4 block cursor-pointer rounded-xl border-2 border-dashed border-slate-200 p-5 text-center hover:border-blue-400"><FileUp className="mx-auto text-slate-400"/><span className="mt-2 block text-sm font-semibold text-slate-700">{file?file.name:"Selecionar arquivo"}</span><span className="mt-1 block text-xs text-slate-400">PDF, DOCX, JPG ou PNG</span><input type="file" accept=".pdf,.doc,.docx,.png,.jpg,.jpeg,.webp" className="hidden" onChange={e=>setFile(e.target.files?.[0]||null)}/></label><button disabled={!file||uploading} onClick={upload} className="mt-3 w-full rounded-xl bg-slate-900 px-4 py-3 text-sm font-semibold text-white disabled:opacity-40">{uploading?"Enviando…":"Enviar para o acervo"}</button>{uploadMessage&&<p className="mt-3 rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900">{uploadMessage}</p>}</div>
      <div className="rounded-2xl bg-[#142442] p-5 text-white"><div className="flex items-center gap-2 font-semibold"><Target size={18}/> Ritmo de resolução</div><div className="mt-4 text-3xl font-bold">03:00</div><p className="mt-1 text-xs text-slate-300">Tempo máximo por questão</p><div className="mt-4 border-t border-white/10 pt-4 text-sm text-slate-200">Após responder, o sistema aguarda 2 segundos e apresenta o gabarito comentado. Você avança manualmente.</div></div>
      <div className="rounded-2xl bg-white p-5 shadow-sm"><div className="font-semibold">Resumo da sessão</div><div className="mt-3 flex justify-between text-sm text-slate-500"><span>Acertos</span><b className="text-emerald-600">{stats.correct}</b></div><div className="mt-2 flex justify-between text-sm text-slate-500"><span>Erros / não respondidas</span><b className="text-red-600">{stats.total-stats.correct}</b></div><button onClick={()=>{setAttempts([]);setAnswersMap({});setIndex(0);setSelected(null);setPhase("answering");setSeconds(180)}} className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-600"><RotateCcw size={15}/> Reiniciar sessão</button></div>
     </div>
    </div>
   </section>
  </div>
 </main>;
}
