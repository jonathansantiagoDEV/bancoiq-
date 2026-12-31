"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { mensagemErro } from "./lib/erroApi";
import { ArrowLeft, BookOpen, Clock3, FileUp, LayoutDashboard, ListChecks, Target, ChevronRight, ChevronLeft, CheckCircle2, XCircle, RotateCcw, Play, RefreshCw, NotebookPen, Eye, EyeOff, Trash2, X, Pause, Sun, Moon, Monitor, CircleUserRound, LogOut, Landmark, Timer, Search, Sunrise, Layers, MoreHorizontal, BarChart3, CalendarRange, KanbanSquare, Library, Flag, Repeat, NotebookTabs, PanelLeftClose, PanelLeft, Camera, Database, ListTree, UserRound, BadgeCheck, HardDrive, Palette, PanelBottomClose, LayoutGrid, CircleHelp, Settings, Bot, CloudOff } from "lucide-react";
import Pie, { toSlices, OK_COLOR, ERR_COLOR } from "./components/Pie";
import { Colunas3D } from "./components/Grafico3D";
import ErrorBoard from "./components/ErrorBoard";
import LeiSeca from "./components/LeiSeca";
import TextoDestaque, { FerramentaDestaque, PainelDestaques, BarraComentarios, CamadaAnotacoes } from "./components/Destaque";
import Curadoria from "./components/Curadoria";
import MapasMentais from "./components/MapasMentais";
import ProvasAnteriores from "./components/ProvasAnteriores";
import { EstatisticasAssuntos } from "./components/Revisao";
import Simulado from "./components/Simulado";
import LeituraQuestao from "./components/LeituraQuestao";
import { AlternativasQuestao, BotaoConfirmar } from "./components/Alternativas";
import { useAtalhosQuestao, DicaAtalhos, BorraoGabarito, CapturaQuestao } from "./components/BussolaQuestao";
import SeloOrigem from "./components/SeloOrigem";
import OfflineCard from "./components/Offline";
import CronometroEstudos from "./components/CronometroEstudos";
import { TelaHoje, TelaTopicos, BuscaGlobal, type AcoesCockpit } from "./components/Cockpit";
import TelasNovas, { type TelaNova, DashboardIa } from "./components/TelasNovas";
import Landing from "./components/Landing";
import { ImportarEdital, TelaEditalVerticalizado } from "./components/EditalVerticalizado";
import PainelLgpd, { LinksLegais } from "./components/Lgpd";
import TourGuiado from "./components/TourGuiado";
import { CRONOGRAMA, diaVigente, pendenciaCronograma, concluidosCronograma, concluidosEfetivosCronograma, respondidosCronograma, registrosRespostaCronograma, reagendamentoCronograma, voltaAposNaoEstudou, marcarDiaCronograma, diasAnterioresPendentes, salvarConcluidosCronograma, temCronogramaProprio, sessaoDeDiaEncerrado, isoLocal, dataCompleta, numeroDiaCronograma } from "./lib/cronograma";
import { rolarParaTopo } from "./lib/rolagem";
import { sincronizarEstadoConta, lerPrefDono, gravarPrefDono } from "./lib/estadoConta";
import { CONCURSO_DPE, concursoValido, materiasEditalDpe, materiasDoConcurso, gradeSemanaConta, diasAteProva, rotuloConcurso, materiaDoDiaGenerica, type Concurso } from "./lib/concurso";
import { lerPacote, salvarPacote, apagarPacote, enfileirarResposta, listarFila, removerDaFila, marcarRecusadas, novoClientId, salvarCacheDados, lerCacheDados, type PacoteOffline, type RespostaFila } from "./lib/offline";

// Disciplinas vêm do concurso configurado na conta (preset DPE-PB do
// John ou o edital que outro usuário montar); "A classificar" fecha a lista.

type Question = { id:number; subject:string; topic:string; statement:string; option_a:string; option_b:string; option_c:string; option_d:string; option_e:string; correct_option:string|null; explanation:string; legal_basis:string; source_question_number?:string|null; source_file_id?:number|null; review_reasons?:string|null; exam_board?:string; year?:number|null; orgao?:string; cargo?:string; nivel?:string; fonte?:string };
type Source = { id:number; original_name:string; status:string; extracted_characters:number; questions:number; without_answer?:number; with_problems?:number; created_at:string; banca?:string; ano?:number|null; orgao?:string; cargo?:string; nivel?:string; fonte?:string; prova_oficial?:boolean };
type Stats = { total_questions:number; attempts:number; correct:number; wrong:number; avg_seconds:number; by_subject:{subject:string; total:number; correct:number; wrong:number}[] };
type View = "painel"|"topicos"|"resolver"|"offline"|"provas"|"simulado"|"erros"|"acervo"|"importar"|"edital"|"desempenho"|TelaNova;
type SessionQ = Question & { displayLetters: string[] };
type SessionAttempt = { id:number; correct:boolean; subject:string; statement:string; selected:string|null; correctOption:string|null; elapsed:number; fonte?:string; exam_board?:string; year?:number|null; orgao?:string; nivel?:string };
const shuffled = <T,>(arr:T[]):T[] => { const a=[...arr]; for(let i=a.length-1;i>0;i--){ const j=Math.floor(Math.random()*(i+1)); [a[i],a[j]]=[a[j],a[i]]; } return a; };

const demo: Question[] = [
 {id:-1,subject:"Direito Constitucional",topic:"Direitos e garantias fundamentais",statement:"A respeito dos direitos e garantias fundamentais previstos na Constituição Federal de 1988, assinale a alternativa correta.",option_a:"Os direitos fundamentais possuem aplicação restrita às relações entre particulares.",option_b:"As normas definidoras dos direitos e garantias fundamentais têm aplicação imediata.",option_c:"Os direitos fundamentais não admitem limitações constitucionais.",option_d:"Os direitos sociais não integram o conjunto dos direitos fundamentais.",option_e:"A Constituição impede a proteção judicial dos direitos fundamentais.",correct_option:"B",explanation:"O art. 5º, § 1º, da Constituição Federal determina que as normas definidoras dos direitos e garantias fundamentais têm aplicação imediata.",legal_basis:"Constituição Federal, art. 5º, § 1º."},
 {id:-2,subject:"Direito Administrativo",topic:"Princípios da Administração Pública",statement:"No que se refere aos princípios expressos da Administração Pública, previstos no caput do art. 37 da Constituição Federal, assinale a alternativa correta.",option_a:"A publicidade é princípio absoluto e não admite hipóteses constitucionais de restrição.",option_b:"A eficiência foi incluída expressamente no texto constitucional em sua redação original.",option_c:"A Administração Pública direta e indireta de qualquer dos Poderes deve obedecer aos princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência.",option_d:"A moralidade administrativa se confunde integralmente com a moral comum.",option_e:"O princípio da legalidade autoriza o administrador a agir sempre que não houver proibição expressa.",correct_option:"C",explanation:"O caput do art. 37 da Constituição Federal enumera expressamente os princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência.",legal_basis:"Constituição Federal, art. 37, caput."}
];

// Classificação errada no acervo: o enunciado de parte das questões já traz
// a disciplina explícita no prefixo ("Direito Constitucional - ..."), mas o
// subject gravado era outro (ex.: Direito Administrativo) e o filtro por
// disciplina misturava Constitucional/Defensoria no Administrativo. O
// prefixo explícito manda: corrige na leitura, sem apagar nem reescrever dado.
const DISCIPLINAS_PREFIXO = ["Administração Pública Aplicada às Defensorias","Conhecimentos Jurídicos e Institucionais","Direito da Pessoa em Situação de Rua","Direito da Criança e do Adolescente","Direito da Pessoa com Deficiência","Legislação da Defensoria","Direito Administrativo","Direito Constitucional","Direito do Consumidor","Direitos Humanos","Língua Portuguesa","Direito do Idoso","Direito da Mulher"];
const descontaminar = (q:Question):Question => {
  let st=(q.statement||"").trim();
  // vazamento TRT17: ", Tipo 001): alternativa X... QUESTÃO N - Disc - Tópico <enunciado>"
  if(/Tipo 001\): alternativa [A-E]\./.test(st)){
    const marca=st.indexOf("QUESTÃO ");
    const top=q.topic ? st.indexOf(q.topic,marca) : -1;
    if(marca>=0 && top>marca) st=st.slice(top+q.topic.length).trim();
    else if(marca>=0) st=st.slice(marca).replace(/^QUESTÃO \d+ - [^-]+ - [^-]+ /, "").trim();
  }
  const limpaOpt=(v:string)=> (v||"").replace(/\s+\d*\s*TRT\d+-.*$/,"").trim();
  return {...q,statement:st,option_a:limpaOpt(q.option_a),option_b:limpaOpt(q.option_b),option_c:limpaOpt(q.option_c),option_d:limpaOpt(q.option_d),option_e:limpaOpt(q.option_e)};
};
const corrigirDisciplina = (q0:Question):Question => {
  const q=descontaminar(q0);
  const st=(q.statement||"").trim();
  for(const d of DISCIPLINAS_PREFIXO){
    if(st.startsWith(d+" - ") || st.startsWith(d+" – ") || st.startsWith(d+" — ")){
      if(q.subject===d) return q;
      const resto=st.slice(d.length+3);
      const topico=resto.split(" - ")[0]?.trim();
      return {...q,subject:d,topic:topico && topico.length<=90 ? topico : q.topic};
    }
  }
  return q;
};
const ehOficial = (q:Question) => (q.fonte==="oficial"||q.fonte==="oficial_fcc") || !!(q.exam_board||"").trim();
const letters = ["A","B","C","D","E"] as const;
const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
// Supabase Auth (login com Google): só aparece quando configurado na Vercel.
// S-162: env real veio "ttps://..." (perdeu o h ao colar no painel)
// e o login Google quebrava na chamada externa. Repara scheme que
// nao e http/https e apara aspas/espaco, sem tocar no host.
const SUPABASE_URL = (() => {
  let u = (process.env.NEXT_PUBLIC_SUPABASE_URL || "").replace(/\s+/g, "").replace(/^["']|["']$/g, "").replace(/\/+$/, "");
  if (u.includes("supabase.com/dashboard/project/")) { const ref = u.split("supabase.com/dashboard/project/")[1].split("/")[0].split("?")[0]; if (ref) u = `https://${ref}.supabase.co`; }
  if (u.endsWith("/auth/v1")) u = u.slice(0, -"/auth/v1".length).replace(/\/+$/, "");
  if (u && !u.includes("://")) u = "https://" + u;
  else if (u && !/^https?:\/\//i.test(u)) u = "https://" + u.split("://").slice(1).join("://");
  return u;
})();
const SUPABASE_ANON = (process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "").replace(/\s+/g, "");
const GOOGLE_ATIVO = !!(SUPABASE_URL && SUPABASE_ANON);
const LIMIT = 180;
// Progresso é deste aparelho: um id aleatório guardado no navegador identifica o aluno.
function alunoId(){
  try{
    let id = localStorage.getItem("bancoiq_aluno");
    if(!id || !/^[A-Za-z0-9_-]{8,64}$/.test(id)){ id = (crypto as any).randomUUID ? crypto.randomUUID().replace(/-/g,"") : Math.random().toString(36).slice(2)+Date.now().toString(36); localStorage.setItem("bancoiq_aluno", id!); }
    return id!;
  }catch{ return "semarmazenamento"; }
}
const comAluno = (url:string) => `${url}${url.includes("?")?"&":"?"}aluno=${alunoId()}`;
// Conta: com login, o progresso é da conta (qualquer dispositivo); sem login,
// continua o id local deste aparelho. O token fica guardado no aparelho.
type Usuario = { id:number; email:string; nome:string; tema:string; criado_em?:string|null; foto?:string; concurso?:Concurso|null; cronograma_pessoal?:boolean; acesso_liberado?:boolean; acesso_ate?:string|null; checkout_url?:string };
type Tema = "claro"|"escuro"|"automatico";
const tokenGuardado = () => { try{ return localStorage.getItem("bancoiq_token")||""; }catch{ return ""; } };
function aplicarTema(pref:Tema){
  try{
    gravarPrefDono("bancoiq_tema", pref);
    const escuro = pref==="escuro" || (pref==="automatico" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    const h = document.documentElement;
    h.classList.toggle("dark", escuro); h.dataset.tema = pref;
    h.style.colorScheme = escuro ? "dark" : "light";
    h.style.background = escuro ? "#0d0a18" : "#f6f7f9";
  }catch{}
}
const temaGuardado = ():Tema => { try{ const t=lerPrefDono("bancoiq_tema"); return t==="claro"||t==="escuro"?t:"automatico"; }catch{ return "automatico"; } };
/* Preferências de aparência (Minha conta > Aparência), salvas no aparelho */
type CorTema = "violeta"|"azul"|"verde"|"rosa"|"ambar";
type PrefsAparencia = { cor:CorTema; luzAzul:boolean; luzIntensidade:number;
  modulosOcultos:string[]; recolherBarraAuto:boolean; recolherSidebarAuto:boolean };
const PREFS_APARENCIA_PADRAO: PrefsAparencia = { cor:"violeta", luzAzul:false, luzIntensidade:35,
  modulosOcultos:[], recolherBarraAuto:false, recolherSidebarAuto:false };
const CORES_TEMA: Record<CorTema,{nome:string;primario:string;forte:string;suave:string;texto:string}> = {
  violeta:{nome:"Violeta",primario:"#7c3aed",forte:"#6d28d9",suave:"#f3efff",texto:"#a78bfa"},
  azul:{nome:"Azul",primario:"#2563eb",forte:"#1d4ed8",suave:"#eff6ff",texto:"#60a5fa"},
  verde:{nome:"Verde",primario:"#059669",forte:"#047857",suave:"#ecfdf5",texto:"#34d399"},
  rosa:{nome:"Rosa",primario:"#db2777",forte:"#be185d",suave:"#fdf2f8",texto:"#f472b6"},
  ambar:{nome:"Âmbar",primario:"#d97706",forte:"#b45309",suave:"#fffbeb",texto:"#fbbf24"},
};
function aplicarPrefsAparencia(p:PrefsAparencia){
  try{
    const c=CORES_TEMA[p.cor]||CORES_TEMA.violeta, h=document.documentElement;
    h.style.setProperty("--primario",c.primario); h.style.setProperty("--primario-forte",c.forte);
    h.style.setProperty("--primario-suave",c.suave); h.style.setProperty("--primario-texto",c.texto);
    h.dataset.luzAzul = p.luzAzul ? "1" : "";
    h.style.setProperty("--luz-azul-opacidade", String(Math.min(60,Math.max(0,p.luzIntensidade))/100));
    gravarPrefDono("bancoiq_aparencia", JSON.stringify(p));
  }catch{}
}
const prefsAparenciaGuardadas = ():PrefsAparencia => {
  try{ const p=JSON.parse(lerPrefDono("bancoiq_aparencia")||"null");
    return p && typeof p==="object" ? { ...PREFS_APARENCIA_PADRAO, ...p } : PREFS_APARENCIA_PADRAO;
  }catch{ return PREFS_APARENCIA_PADRAO; }
};
const fmtBytes = (n:number|null|undefined) => n==null||!isFinite(n) ? "sem dados"
  : n<1024 ? `${n} B` : n<1024*1024 ? `${(n/1024).toFixed(1).replace(".",",")} KB`
  : n<1024*1024*1024 ? `${(n/1024/1024).toFixed(1).replace(".",",")} MB`
  : `${(n/1024/1024/1024).toFixed(2).replace(".",",")} GB`;

// Alerta curto gerado pelo próprio navegador (3 bipes)
function beep(){
  try{
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext; if(!Ctx) return;
    const ctx = new Ctx();
    [0,0.35,0.7].forEach(t=>{ const o=ctx.createOscillator(), g=ctx.createGain(); o.type="square"; o.frequency.value=880;
      g.gain.setValueAtTime(0.15,ctx.currentTime+t); g.gain.exponentialRampToValueAtTime(0.001,ctx.currentTime+t+0.25);
      o.connect(g); g.connect(ctx.destination); o.start(ctx.currentTime+t); o.stop(ctx.currentTime+t+0.26); });
    window.setTimeout(()=>ctx.close(),1500);
  }catch{}
}
// Nome proprio p/ exibicao: "JONATHAN DE JESUS" e "jonathan de jesus"
// viram "Jonathan de Jesus" (particulas minusculas); so exibicao, o
// valor salvo na conta nao muda.
const nomeProprio = (v?:string|null) => (v||"").trim().split(/\s+/).filter(Boolean)
 .map((p,i)=>{ const m=p.toLowerCase();
   return i>0 && ["de","da","do","das","dos","e"].includes(m) ? m
     : m.charAt(0).toUpperCase()+m.slice(1); }).join(" ");
const shortLabel: Partial<Record<View,string>> = { painel:"Hoje", topicos:"Disciplinas", resolver:"Questões", offline:"Offline", provas:"Provas anteriores", simulado:"Simulados", erros:"Quadro de erros", acervo:"Lei seca e acervo", importar:"Importar", edital:"Edital verticalizado", desempenho:"Estatísticas", objetivos:"Objetivos", planejamento:"Planejamento", sessoes:"Sessões", mural:"Mural", estante:"Estante", flashcards:"Flashcards", vespera:"Véspera", revisoes:"Revisões" };
const navItems: [View,string,any][] = [["painel","Hoje",Sunrise],["desempenho","Estatísticas",BarChart3],["objetivos","Objetivos",Target],["topicos","Disciplinas",Layers],["revisoes","Revisões",Repeat],["vespera","Véspera",Flag],["planejamento","Planejamento",CalendarRange],["sessoes","Sessões",Clock3],["mural","Mural",KanbanSquare],["estante","Estante",Library],["acervo","Lei seca e acervo",BookOpen],["flashcards","Flashcards",NotebookTabs],["resolver","Questões",ListChecks],["offline","Estudar offline",CloudOff],["provas","Provas anteriores",Landmark],["simulado","Simulados",Timer],["erros","Quadro de erros",NotebookPen],["importar","Importar",FileUp],["edital","Edital verticalizado",ListTree]];
const pct = (c:number,t:number) => t ? Math.round(c/t*100) : 0;
const nivelLabel = (n?:string) => n==="medio" ? "nível médio" : n==="superior" ? "nível superior" : "";
const fmtNum = (n:number) => n.toLocaleString("pt-BR");
const plural = (n:number, sing:string, plur:string) => `${fmtNum(n)} ${n===1?sing:plur}`;
/** Nome de arquivo legível: sem extensão, sem "_" nem "-" crus. O nome
 *  original continua no title= para conferência. */
const nomeAmigavel = (nome?:string|null) => {
  if(!nome) return "Arquivo sem nome";
  const gabarito = /(^|[\s_\-])gabaritos?(?=[\s_\-.]|$)/i.test(nome);
  const acentos: Record<string,string> = {
    questao:"questão", questoes:"questões", portugues:"português",
    legislacao:"legislação", defensoria:"defensoria", administrativo:"administrativo",
    constitucional:"constitucional", simulado:"simulado", prova:"prova",
    crianca:"criança", adolescente:"adolescente", deficiencia:"deficiência",
    situacao:"situação", administracao:"administração", publica:"pública",
    conhecimentos:"conhecimentos", juridicos:"jurídicos", instituicoes:"instituições",
  };
  const siglas = new Set(["fcc","dpe","pb","inss","eca","lbi","cdc","lgpd","lai","cf","lc"]);
  const limpo = nome.replace(/\.[a-z0-9]{2,5}$/i,"")
    .replace(/(^|[\s_\-])gabaritos?(?=[\s_\-]|$)/gi," ")
    .replace(/\b(gemini|chatgpt|generated|download|copy|copia|final)\b/gi," ")
    .replace(/[_\-]+/g," ").replace(/\s+/g," ").trim();
  const base = limpo ? limpo.split(" ").map((palavra,i)=>{
    const chave = palavra.normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
    if(siglas.has(chave)) return chave.toUpperCase();
    const corrigida = acentos[chave] || palavra.toLowerCase();
    return i===0 || !/^(de|da|do|das|dos|e|a|o)$/.test(corrigida)
      ? corrigida.charAt(0).toUpperCase()+corrigida.slice(1) : corrigida;
  }).join(" ") : "Arquivo";
  return gabarito ? `${base} (gabarito)` : base;
};
const statusAmigavel = (st?:string) => ({done:"importado",completed:"importado",ready:"importado",processing:"processando",pending:"aguardando",error:"com erro",failed:"com erro"} as Record<string,string>)[(st||"").toLowerCase()] || "importado";
/* ===== Fonte ÚNICA do próximo bloco (Hoje × barra do cronômetro × Planejamento)
   A grade por dia da semana é a mesma chave que o Planejamento
   (TelasNovas) lê/escreve: bancoiq_plano_grade_<dono>, seg..dom.
   page.tsx é o dono do estado `proximoBloco`, publica em
   localStorage bancoiq_proximo_bloco_<dono> e dispara o evento
   "bancoiq:proximo-bloco" para Cockpit/TelasNovas consumirem
   (integração sinalizada: hoje o Cockpit usa disciplina_do_dia do
   backend e o ciclo do Planejamento usa a fila de feitos). */
// Sem grade padrão: conta sem matérias cadastradas não herda matéria
// de outro concurso (era a GRADE_PADRAO DPE vazando p/ todo mundo).
const DIAS_SEMANA = ["segunda-feira","terça-feira","quarta-feira","quinta-feira","sexta-feira","sábado","domingo"];
type ProximoBloco = { disciplina:string; dia:string; indice:number; cronograma?: import("./lib/cronograma").DiaCronograma;
  atrasados:number; hojeCronograma?: import("./lib/cronograma").DiaCronograma;
  reagendado?: ReturnType<typeof reagendamentoCronograma>;
  pendencia?: import("./lib/cronograma").DiaCronograma|null };
function lerProximoBloco(dono:string, concurso?:Concurso|null):ProximoBloco{
  const hoje = isoLocal();
  const indice = (new Date().getDay()+6)%7;
  // Cronograma dia a dia de 76 dias é pessoal (Jon 28/12: conta
  // criada 19/12, estatísticas zeradas, via pendência de 14/12 de
  // outra conta). Preset dpe-pb sozinho NÃO libera: só dono com
  // registro próprio (feitos/parciais dele; a principal recupera
  // pelo sync do servidor). Sem registro: grade das matérias do
  // edital, sem pendência nem blocos pessoais emprestados.
  if(concurso?.preset==="dpe-pb" && temCronogramaProprio(dono)){
    const concluidos = concluidosEfetivosCronograma(dono);
    const respondidos = respondidosCronograma(dono);
    const dia = diaVigente(hoje, concluidos, respondidos);
    const pendencia = pendenciaCronograma(hoje, concluidos, respondidos);
    const reagendado = reagendamentoCronograma(hoje, concluidos, registrosRespostaCronograma(dono));
    const hojeCronograma = CRONOGRAMA.find(r=>r.data===hoje);
    if(dia) return { disciplina: dia.disciplinaPrincipal || dia.principal.split(" — ")[0],
      dia: dia.data===hoje ? DIAS_SEMANA[indice] : `${dia.dia} ${dia.data.slice(8)}/${dia.data.slice(5,7)} (próximo)`,
      indice, cronograma: dia, atrasados: diasAnterioresPendentes(hoje, concluidos, respondidos).length,
      hojeCronograma, pendencia, reagendado } as ProximoBloco;
    return { disciplina:"", dia:DIAS_SEMANA[indice], indice, atrasados:0, hojeCronograma };
  }
  const grade = gradeSemanaConta(concurso ?? null);
  // Grade editada no Planejamento desta conta manda, se só tiver
  // matérias do edital dela (grade de outro concurso não vaza).
  try{
    const salva = JSON.parse(localStorage.getItem(`bancoiq_plano_grade_${dono}`)||"null");
    const ms = materiasDoConcurso(concurso ?? null);
    if(Array.isArray(salva) && salva.length===7 && ms.length
      && salva.every((d:any)=>typeof d==="string" && ms.includes(d)))
      return { disciplina: salva[indice]||"", dia:DIAS_SEMANA[indice], indice, atrasados:0 };
  }catch{}
  return { disciplina: grade[indice]||"", dia:DIAS_SEMANA[indice], indice, atrasados:0 };
}
/* ===== Rotas compartilháveis por hash: #/hoje, #/questoes, #/inicio…
   Voltar/avançar do navegador funciona via hashchange. */
const ROTA_POR_TELA: Record<View,string> = { painel:"hoje", topicos:"disciplinas", resolver:"questoes", offline:"offline",
  provas:"provas", simulado:"simulados", erros:"erros", acervo:"acervo", importar:"importar", edital:"edital-verticalizado",
  desempenho:"estatisticas", objetivos:"objetivos", planejamento:"planejamento", sessoes:"sessoes",
  mural:"mural", estante:"estante", flashcards:"flashcards", vespera:"vespera", revisoes:"revisoes" };
const TELA_POR_ROTA: Record<string,View> = Object.fromEntries(
  Object.entries(ROTA_POR_TELA).map(([tela,rota])=>[rota,tela as View]));
const rotaDoHash = () => { try{ return window.location.hash.replace(/^#\/?/,"").split(/[/?]/)[0].toLowerCase(); }catch{ return ""; } };
/* Persistência de onde ele estava (F5 não volta ao início):
   hash manda; sem hash, a última tela guardada neste aparelho.
   Última tela e aba do Acervo são POR DONO: conta nova neste
   aparelho não abre na tela/aba de quem usou antes, nem sobe
   isso para a conta dela na sincronização. A chave antiga sem
   dono não é mais lida nem apagada. */
const donoGuardado = (): string => { try{
  const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
  return localStorage.getItem("bancoiq_token") && u?.id ? `user:${u.id}` : `aluno:${alunoId()}`;
}catch{ return `aluno:${alunoId()}`; } };
const chaveUltimaTela = (dono: string) => `bancoiq_ultima_tela_${dono}`;
const chaveAcervoAba = (dono: string) => `bancoiq_acervo_aba_${dono}`;
const telaGuardada = (): View | null => { try{
  const t = localStorage.getItem(chaveUltimaTela(donoGuardado())) || "";
  return (Object.keys(ROTA_POR_TELA) as View[]).includes(t as View) ? t as View : null;
}catch{ return null; } };
const telaInicial = (): View => TELA_POR_ROTA[rotaDoHash()] || telaGuardada() || "painel";
/* ===== Timer de sessões: page observa o estado do cronômetro (bolinha)
   e grava o tempo líquido no log que Sessões/Planejamento leem
   (bancoiq_sessoes_log_<dono>, minutos por dia). Ao encerrar/concluir,
   tenta POST /sessoes uma vez; sem endpoint, fica só neste aparelho
   (sinalizado na UI, sem fingir sincronização). */
const FASES_MIN = [50,10,50,10,50,30];
const FASE_ESTUDO = [true,false,true,false,true,true];
type EstadoTimer = { faseIdx:number; rodando:boolean; terminaEm:number|null;
  restanteMs:number; estudadoBaseMs:number; iniciadoEm:number };
function estudadoTimerMs(e:EstadoTimer, agora:number){
  let total = e.estudadoBaseMs || 0;
  if(e.faseIdx < FASES_MIN.length && FASE_ESTUDO[e.faseIdx]){
    const dur = FASES_MIN[e.faseIdx]*60000;
    const restante = e.rodando && e.terminaEm!=null ? Math.max(0,e.terminaEm-agora) : Math.max(0,e.restanteMs||0);
    total += Math.max(0, Math.min(dur, dur-restante));
  }
  return Math.min(180*60000, total);
}
const diaISO = (d=new Date()) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,"0")}-${String(d.getDate()).padStart(2,"0")}`;
const fmtMinutos = (min:number) => min<1 ? "0 min" : min<60 ? `${Math.floor(min)} min`
  : `${Math.floor(min/60)}h${String(Math.floor(min%60)).padStart(2,"0")}`;

export default function Home() {
 const [view,setView] = useState<View>(()=>{ try{ return telaInicial(); }catch{ return "painel"; } });
 const [menuMais,setMenuMais] = useState(false);
 const [expandidoMais,setExpandidoMais] = useState(false);
 // Fluidez (Jon 22/12 23:07, engasgo ao abaixar): o gesto NAO usa setState
 // por movimento (isso redesenhava a pagina inteira a cada pointermove).
 // Transform aplicado direto no DOM via rAF; React so muda aberto/expandido.
 const folhaMaisRef = useRef<HTMLDivElement|null>(null);
 const fundoMaisRef = useRef<HTMLDivElement|null>(null);
 const rafMais = useRef(0);
 const deslocMais = useRef(0);
 const aplicarDeslocMais = (px:number, animar=false) => {
  deslocMais.current = px;
  const aplicar = () => { rafMais.current=0; const el=folhaMaisRef.current; if(!el) return;
   el.style.transition = animar ? "transform 240ms cubic-bezier(.32,.72,0,1)" : "none";
   el.style.transform = `translate3d(0,${px}px,0)`;
   const fundo=fundoMaisRef.current; if(fundo){ const h=el.offsetHeight||480; fundo.style.transition=animar?"opacity 240ms ease":"none"; fundo.style.opacity=String(Math.max(0,Math.min(1,1-px/Math.max(1,h)))); } };
  if(animar){ if(rafMais.current) cancelAnimationFrame(rafMais.current); aplicar(); }
  else if(!rafMais.current) rafMais.current=requestAnimationFrame(aplicar);
 };
 const fecharMenuMais = (instantaneo=false) => { const el=folhaMaisRef.current;
  if(!instantaneo && el && deslocMais.current < (el.offsetHeight||480)){ aplicarDeslocMais((el.offsetHeight||480)+24,true); window.setTimeout(()=>{ setMenuMais(false); setExpandidoMais(false); deslocMais.current=0; },245); }
  else { setMenuMais(false); setExpandidoMais(false); deslocMais.current=0; }
  inicioArrastoMais.current=null; };
 const inicioArrastoMais = useRef<{y:number;dy:number;tempo:number;base:number}|null>(null);
 const arrastouMais = useRef(false);
 const iniciarArrastoMais = (e:any) => { if(e.button!==undefined && e.button!==0) return; if(folhaMaisRef.current) folhaMaisRef.current.style.transition="none"; if(fundoMaisRef.current) fundoMaisRef.current.style.transition="none"; inicioArrastoMais.current={y:e.clientY,dy:0,tempo:Date.now(),base:deslocMais.current}; try{e.currentTarget.setPointerCapture(e.pointerId);}catch{} };
 const moverArrastoMais = (e:any) => { const ini=inicioArrastoMais.current; if(!ini) return; const bruto=e.clientY-ini.y; ini.dy=bruto;
  aplicarDeslocMais(bruto<0 ? Math.max(0,ini.base+bruto/4) : Math.min(720,ini.base+bruto)); };
 const soltarArrastoMais = () => { const ini=inicioArrastoMais.current; if(!ini) return; arrastouMais.current=Math.abs(ini.dy)>8; const velocidade=ini.dy/Math.max(1,Date.now()-ini.tempo); inicioArrastoMais.current=null;
  // Jon 23/12 07:51: UM arrasto pra baixo fecha de uma vez. Sem parada
  // intermediaria "recolhida" (era isso que exigia arrastar duas vezes:
  // expandido nao muda tamanho nenhum, so fazia a folha voltar a 0).
  if(ini.dy>56 || (ini.dy>24 && velocidade>0.35)) fecharMenuMais();
  else if(ini.dy<-56){ setExpandidoMais(true); aplicarDeslocMais(0,true); }
  else aplicarDeslocMais(0,true); };
 // Gesto do Jon (22/12 18:30): arrastar a BARRA INFERIOR pra cima sobe/abre
 // as opcoes do Mais ja acompanhando o dedo. Tamanho moderado (18:52).
 const inicioArrastoBarra = useRef<{y:number;dy:number;tempo:number;abriu:boolean}|null>(null);
 const suprimirCliqueBarra = useRef(false);
 const iniciarArrastoBarra = (e:any) => { if(menuMais) return; if(e.button!==undefined && e.button!==0) return; suprimirCliqueBarra.current=false; inicioArrastoBarra.current={y:e.clientY,dy:0,tempo:Date.now(),abriu:false}; try{e.currentTarget.setPointerCapture(e.pointerId);}catch{} };
 const moverArrastoBarra = (e:any) => { const ini=inicioArrastoBarra.current; if(!ini) return; const dy=e.clientY-ini.y; ini.dy=dy;
  if(!ini.abriu && dy<-10){ ini.abriu=true; setExpandidoMais(false); deslocMais.current=240; setMenuMais(true); }
  if(ini.abriu) aplicarDeslocMais(Math.max(0,Math.min(720,240+dy))); };
 const soltarArrastoBarra = () => { const ini=inicioArrastoBarra.current; if(!ini) return; inicioArrastoBarra.current=null; if(!ini.abriu) return;
  suprimirCliqueBarra.current=true;
  const velocidade=ini.dy/Math.max(1,Date.now()-ini.tempo);
  if(ini.dy<-40 || (ini.dy<-20 && velocidade<-0.3)){ setExpandidoMais(false); aplicarDeslocMais(0,true); }
  else if(ini.dy>60) fecharMenuMais();
  else aplicarDeslocMais(0,true); };
 const [apiQuestions,setApiQuestions] = useState<Question[]>([]);
 const [loaded,setLoaded] = useState(false);
 const [sources,setSources] = useState<Source[]>([]);
 const [apiStats,setApiStats] = useState<Stats|null>(null);
 const [subjectFilter,setSubjectFilter] = useState("all");
 const [nivelFilter,setNivelFilter] = useState<"all"|"medio"|"superior">("all"); // filtro de nível antes de iniciar a sessão
 const [origemFilter,setOrigemFilter] = useState<"all"|"oficial"|"inedita"|"material">("all"); // origem: só oficiais / inéditas / meu material
 const [fileFilter,setFileFilter] = useState<string>("all"); // "all" ou id do arquivo importado
 const [started,setStarted] = useState(false);
 const [finished,setFinished] = useState(false);
 const [index,setIndex] = useState(0);
 const [selected,setSelected] = useState<string|null>(null); // resposta CONFIRMADA
 const [marcada,setMarcada] = useState<string|null>(null); // só marcada, ainda não confirmada
 const [cortadas,setCortadas] = useState<Record<number,string[]>>({}); // tesourinha por questão
 const [phase,setPhase] = useState<"answering"|"feedback"|"comment">("answering");
 const [seconds,setSeconds] = useState(LIMIT); // fica negativo quando passa dos 3 min (tempo extra)
 const [paused,setPaused] = useState(false);
 const [attempts,setAttempts] = useState<SessionAttempt[]>([]);
 const [sessionSize,setSessionSize] = useState<"10"|"20"|"50"|"all">("20");
 const [shuffleQuestions,setShuffleQuestions] = useState(true);
 const [shuffleAlternatives,setShuffleAlternatives] = useState(false);
 const [sessionMode,setSessionMode] = useState<"all"|"erros"|"nao">("all");
 const [sessionQuestions,setSessionQuestions] = useState<SessionQ[]>([]);
 const [history,setHistory] = useState<{answered_ids:number[]; error_ids:number[]}|null>(null);
 const [sessionStartedAt,setSessionStartedAt] = useState<number|null>(null);
 const [sessionElapsed,setSessionElapsed] = useState(0);
 const [confirmEnd,setConfirmEnd] = useState(false);
 const [confirmVoltar,setConfirmVoltar] = useState(false); // sair da sessão e voltar à escolha de matérias
 const [partial,setPartial] = useState(false);
 const [revealedGab,setRevealedGab] = useState<Set<number>>(new Set());
 const [mostrarSenha,setMostrarSenha] = useState(false);
 const [acervoBusca,setAcervoBusca] = useState("");
 const [atualizandoAcervo,setAtualizandoAcervo] = useState(false);
 const [msgAtualizarAcervo,setMsgAtualizarAcervo] = useState("");
 const [acervoPagina,setAcervoPagina] = useState(1);
 const [confirmClear,setConfirmClear] = useState(false);
 const [answersMap,setAnswersMap] = useState<Record<number,string|null>>({});
 const [files,setFiles] = useState<File[]>([]); // pode mandar o arquivo e o "_gabarito" juntos
 const file = files[0]||null;
 const [uploadMessage,setUploadMessage] = useState("");
 const [importStatus,setImportStatus] = useState<{ai_available:boolean;ai_provider:string;message:string}|null>(null);
 const [lastImport,setLastImport] = useState<any>(null);
 const [uploadResults,setUploadResults] = useState<any[]>([]); // confirmação do último envio (sucesso ou duplicado)
 const [uploading,setUploading] = useState(false);
 const [busyId,setBusyId] = useState<number|null>(null);
 const [confirmDel,setConfirmDel] = useState<{id:number; kind:"file"|"noanswer"}|null>(null);
 const [poolIds,setPoolIds] = useState<number[]|null>(null);
 const [poolTitle,setPoolTitle] = useState("");
 const [poolAplicaModo,setPoolAplicaModo] = useState(false); // seleção vinda de Provas anteriores respeita só-erros/só-não-respondidas
 const [reviewMode,setReviewMode] = useState(false);
 const [showComment,setShowComment] = useState(true);
 const [acervoTab,setAcervoTab] = useState<"arquivos"|"mapas"|"lei">(()=>{ try{
  const t=localStorage.getItem(chaveAcervoAba(donoGuardado())); return t==="mapas"||t==="lei" ? t : "arquivos"; }catch{ return "arquivos"; } });
 const [leiAbertaTitulo,setLeiAbertaTitulo] = useState<string|null>(null);
 const [statsAt,setStatsAt] = useState<Date|null>(null);
 // Login sem piscar: a conta guardada neste aparelho já nasce no
 // primeiro render (nada de visitante -> logado piscando e trocando
 // o dono no meio da restauração de tela/sessão/cronômetro).
 const [usuario,setUsuario] = useState<Usuario|null>(()=>{ try{
   if(!localStorage.getItem("bancoiq_token")) return null;
   const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
   return u && u.id ? u : null; }catch{ return null; } });
 const [authToken,setAuthToken] = useState(()=>{ try{
   const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
   return u && u.id ? (localStorage.getItem("bancoiq_token")||"") : ""; }catch{ return ""; } });
 const [authChecked,setAuthChecked] = useState(()=>{ try{
   return !localStorage.getItem("bancoiq_token")
     || !!JSON.parse(localStorage.getItem("bancoiq_usuario")||"null")?.id; }catch{ return true; } });
 // Concurso salvo nasce no primeiro render (conta guardada/local):
 // sem isso o onboarding abria no refresh antes da restauração e
 // nunca fechava, mesmo com concurso já cadastrado.
 const [concurso,setConcurso] = useState<Concurso|null>(()=>{ try{
   const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
   if(u && u.id && localStorage.getItem("bancoiq_token")){
     if(concursoValido(u.concurso)) return u.concurso;
     const c=JSON.parse(localStorage.getItem(`bancoiq_concurso_user:${u.id}`)||"null");
     return concursoValido(c) ? c : null;
   }
   const v=JSON.parse(localStorage.getItem("bancoiq_concurso_visitante")||"null");
   return concursoValido(v) ? v : null;
 }catch{ return null; } });
 const [concursoResolvidoPara,setConcursoResolvidoPara] = useState<number|null>(null);
 const onboardingAbertoRef = useRef(false);
 const [concursoAberto,setConcursoAberto] = useState(false);
 // "Cadastrar depois": dono que fechou o onboarding sem preencher.
 // Não reabre sozinho (nem no refresh); volta só pelo botão do Hoje/
 // Perfil/Importar. Guardado por conta e sincronizado (estadoConta).
 const [onboardingDepois,setOnboardingDepois] = useState<string|null>(()=>{ try{
   const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
   const dono=u && u.id && localStorage.getItem("bancoiq_token") ? `user:${u.id}` : null;
   return dono && localStorage.getItem(`bancoiq_onboarding_depois_${dono}`)==="1" ? dono : null;
 }catch{ return null; } });
 const [concursoForm,setConcursoForm] = useState({nome:"",cargo:"",banca:"",dataProva:"",materias:"",horasDia:""});
 const EDITAL = useMemo(()=>[...(concurso?.preset==="dpe-pb"?materiasEditalDpe(materiasDoConcurso(concurso)):materiasDoConcurso(concurso)),"A classificar"],[concurso]);
 const presetAtual = concurso?.preset || "";
 const ehForaEditalDpe = (s:string)=>presetAtual==="dpe-pb"
   && (s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim()==="direito previdenciario";
 const [authModal,setAuthModal] = useState(false);
 // Redefinir senha (link ?redefinir=): modal proprio com campo
 // mascarado — antes window.prompt mostrava a senha em texto puro.
 // So UI: mesmo endpoint/payload de sempre, logica/auth intocados.
 const [tokenRedefinir,setTokenRedefinir] = useState("");
 const [novaSenha,setNovaSenha] = useState("");
 const [redefinirMsg,setRedefinirMsg] = useState("");
 const [redefinindo,setRedefinindo] = useState(false);
 const [authMode,setAuthMode] = useState<"entrar"|"criar">("entrar");
 const [authNome,setAuthNome] = useState("");
 const [authEmail,setAuthEmail] = useState("");
 const [authSenha,setAuthSenha] = useState("");
 const [googleVinculo,setGoogleVinculo] = useState(""); // access_token aguardando a senha atual p/ vincular (P0.1)
 const [authErro,setAuthErro] = useState("");
 const [authBusy,setAuthBusy] = useState(false);
 const [servidorAquecendo,setServidorAquecendo] = useState(false); // cold start do plano gratuito
 const [,setServidorPronto] = useState(false);
 const [authSegundos,setAuthSegundos] = useState(0);
 const [nomeConta,setNomeConta] = useState("");
 const [contaMsg,setContaMsg] = useState("");
 const [salvandoNome,setSalvandoNome] = useState(false); // tempo esperando o login responder
 const aquecimentoRef = useRef<Promise<boolean>|null>(null);
 const [claimCount,setClaimCount] = useState<number|null>(null); // respostas locais a oferecer para a conta
 const [claimMapas,setClaimMapas] = useState(0); // mapas mentais locais a oferecer para a conta
 const [claimMsg,setClaimMsg] = useState("");
 const [tema,setTemaState] = useState<Tema>("automatico");
 const [prefsAparencia,setPrefsAparencia] = useState<PrefsAparencia>(PREFS_APARENCIA_PADRAO);
 const [contaSecao,setContaSecao] = useState<"perfil"|"acesso"|"armazenamento"|"aparencia"|"configuracoes">("perfil");
 // Retorno de foco: fechar Perfil/Configurações devolve o foco a quem
 // abriu (avatar/engrenagem), em vez de cair no corpo da página.
 const retornoFocoContaRef = useRef<HTMLElement|null>(null);
 const fecharConta = () => { setAuthModal(false);
   const alvo=retornoFocoContaRef.current; retornoFocoContaRef.current=null;
   if(alvo && document.contains(alvo)) window.setTimeout(()=>alvo.focus({preventScroll:true}),0); };
 // Conector MCP (v17.21p): chaves da conta p/ outras IAs. A chave completa
 // só aparece na resposta da geração; aqui guardamos só p/ copiar na hora.
 const [mcpChaves,setMcpChaves] = useState<any[]>([]);
 const [mcpNovaChave,setMcpNovaChave] = useState("");
 const [mcpNome,setMcpNome] = useState("Minha IA");
 const [mcpMsg,setMcpMsg] = useState("");
 const [mcpGerando,setMcpGerando] = useState(false);
 const [usoArmazenamento,setUsoArmazenamento] = useState<{uso:number|null;quota:number|null;local:number}|null>(null);
 const mudarPrefsAparencia = (p:Partial<PrefsAparencia>) => setPrefsAparencia(atual=>{
   const novo={...atual,...p}; aplicarPrefsAparencia(novo); return novo; });
 const [revisaoMsg,setRevisaoMsg] = useState("");
 const [buscaAberta,setBuscaAberta] = useState(false); // busca global Ctrl+K
 const [tourAberto,setTourAberto] = useState(false); // tour guiado (botão ?)
 const [mostrarLanding,setMostrarLanding] = useState(()=>{ try{
  // S-737: sem login nao ha app (visitante fechado); com token, entra.
  return !localStorage.getItem("bancoiq_token");
}catch{ return true; } });
 const [visitanteEscolha,setVisitanteEscolha] = useState<null|{respostas:number}>(null); // resíduo neste aparelho: oferecer zerado x continuar
 const [sidebarRecolhida,setSidebarRecolhida] = useState(()=>{ try{ return lerPrefDono("bancoiq_sidebar_recolhida")==="1"; }catch{ return false; } });
 // Recolhida MANUALMENTE: passar o mouse expande EMPURRANDO o conteudo
 // (Jon 23/12 09:48, nada sobreposto); mouse no conteudo por 3s recolhe.
 // Expandida manualmente fica aberta. Jon 23/12 09:29. Clique no icone
 // age no pointerdown: o botao muda de lugar na transicao do hover e o
 // click (mousedown+mouseup no mesmo elemento) se perdia = 2 cliques (09:57).
 const [sidebarHover,setSidebarHover] = useState(false);
 const sidebarTimer = useRef<number|null>(null);
 const cancelarRecolherSidebar = ()=>{ if(sidebarTimer.current){ window.clearTimeout(sidebarTimer.current); sidebarTimer.current=null; } };
 const alternarSidebar = () => { cancelarRecolherSidebar();
   // Recolhida manual + hover expandiu visual: 1 clique ENCOLHE visual
   // mantendo recolhida manual (Jon 21:03: antes alternava p/ expandida
   // manual, nada mudava na tela e so o 2o clique encolhia).
   if(sidebarRecolhida && sidebarHover){ setSidebarHover(false); return; }
   setSidebarHover(false);
   setSidebarRecolhida(v=>{ gravarPrefDono("bancoiq_sidebar_recolhida", v?"0":"1"); return !v; }); };
 const sidebarVisualRecolhida = sidebarRecolhida && !sidebarHover;
 // M-030: apos hidratar, o estado React assume a largura do menu;
 // a marca pre-pintura do layout sai sem animar a troca.
 useEffect(()=>{ document.documentElement.dataset.sidebarPronto="1"; },[]);
 const [bancoStatus,setBancoStatus] = useState<{base_ativada:boolean;questoes_pessoais:number;questoes_base:number;total:number}|null>(null);
 const [ativandoBase,setAtivandoBase] = useState(false);
 const [abrirTopico,setAbrirTopico] = useState<{disciplina:string;topico:string;nonce:number}|null>(null);
 const [abrirDisciplina,setAbrirDisciplina] = useState<{nome:string;nonce:number}|null>(null);
 const [revisoesVencidas,setRevisoesVencidas] = useState<number|null>(null);
 const [flashcardsVencidos,setFlashcardsVencidos] = useState(0);
 const [proximoBloco,setProximoBloco] = useState<ProximoBloco|null>(null);
 const [emProvaSimulado,setEmProvaSimulado] = useState(false);
 const [timerSessao,setTimerSessao] = useState<EstadoTimer|null>(null);
 const [logSessoes,setLogSessoes] = useState<Record<string,number>>({});
 const [sessaoMsg,setSessaoMsg] = useState("");
 const [desfazerNao,setDesfazerNao] = useState<string|null>(null); // ultimo "Nao estudei" (data), p/ desfazer clique acidental
 const [aceitouTermos,setAceitouTermos] = useState(false);
 const [mostrarLegal,setMostrarLegal] = useState<""|"termos"|"privacidade">("");
 const [recuperando,setRecuperando] = useState(false);
 const [recuperacaoMsg,setRecuperacaoMsg] = useState("");
 const rotaInicialRef = useRef(true);
 const [abrirLei,setAbrirLei] = useState<{key:string;linha?:number|null;nonce:number}|null>(null);
 // Modo offline: pacote baixado + fila de respostas deste dono neste aparelho
 const [online,setOnline] = useState(true);
 const [pacote,setPacote] = useState<PacoteOffline|null>(null);
 const [usandoOffline,setUsandoOffline] = useState(false);
 const [filaOffline,setFilaOffline] = useState<RespostaFila[]>([]);
 const [baixandoPacote,setBaixandoPacote] = useState(false);
 const [sincronizando,setSincronizando] = useState(false);
 const [offlineMsg,setOfflineMsg] = useState("");
 const sincronizandoRef = useRef(false);
 const donoOffline = usuario ? `user:${usuario.id}` : `aluno:${alunoId()}`;
 // Rascunho da etiqueta de Importar é POR DONO: órgão/cargo/banca de
 // uma conta não pré-preenchem a importação de outra no mesmo aparelho
 // (a chave antiga sem dono não é mais lida nem apagada).
 const [impTipo,setImpTipo] = useState<""|"oficial"|"inedita"|"material">("");
 const [impNivel,setImpNivel] = useState<""|"medio"|"superior">("");
 const [impBanca,setImpBanca] = useState("");
 const [impAno,setImpAno] = useState("");
 const [impOrgao,setImpOrgao] = useState("");
 const [impCargo,setImpCargo] = useState("");
 const [rascunhoImportar,setRascunhoImportar] = useState(false);
 const etiquetaTrocaRef = useRef("");
 useEffect(()=>{ etiquetaTrocaRef.current = donoOffline; try{
   const bruto = localStorage.getItem(`bancoiq_importar_etiqueta_rascunho_${donoOffline}`);
   const r = bruto ? JSON.parse(bruto) : null;
   const tem = !!(r && (r.tipo||r.nivel||r.banca||r.ano||r.orgao||r.cargo));
   setImpTipo(tem && ["oficial","inedita","material"].includes(r.tipo) ? r.tipo : "");
   setImpNivel(tem && ["medio","superior"].includes(r.nivel) ? r.nivel : "");
   setImpBanca(tem && typeof r.banca==="string" ? r.banca : "");
   setImpAno(tem && typeof r.ano==="string" ? r.ano : "");
   setImpOrgao(tem && typeof r.orgao==="string" ? r.orgao : "");
   setImpCargo(tem && typeof r.cargo==="string" ? r.cargo : "");
   setRascunhoImportar(tem);
 }catch{ setImpTipo(""); setImpNivel(""); setImpBanca(""); setImpAno(""); setImpOrgao(""); setImpCargo(""); setRascunhoImportar(false); } },[donoOffline]);
 useEffect(()=>{ try{
   // Na troca de dono, os campos ainda são do dono anterior neste
   // commit: não gravar por cima do rascunho do dono novo.
   if(etiquetaTrocaRef.current===donoOffline){ etiquetaTrocaRef.current=""; return; }
   if(impTipo||impNivel||impBanca||impAno||impOrgao||impCargo)
     localStorage.setItem(`bancoiq_importar_etiqueta_rascunho_${donoOffline}`, JSON.stringify({tipo:impTipo,nivel:impNivel,banca:impBanca,ano:impAno,orgao:impOrgao,cargo:impCargo}));
   else localStorage.removeItem(`bancoiq_importar_etiqueta_rascunho_${donoOffline}`);
 }catch{} },[impTipo,impNivel,impBanca,impAno,impOrgao,impCargo,donoOffline]);
 const limparEtiquetaImportar = () => { setImpTipo(""); setImpNivel(""); setImpBanca(""); setImpAno(""); setImpOrgao(""); setImpCargo(""); try{ localStorage.removeItem(`bancoiq_importar_etiqueta_rascunho_${donoOffline}`); }catch{} setRascunhoImportar(false); };
 // Cronograma persistente: conta sincroniza com o backend (qualquer
 // aparelho, login nunca reseta); visitante fica local e migra ao logar.
 const sincronizarCronograma = useCallback(async(datas?:string[])=>{
   if(concurso?.preset!=="dpe-pb") return [];
   const dono = donoOffline;
   const locais = salvarConcluidosCronograma(dono, datas||[]);
   if(!usuario || !authToken) return locais;
   try{
     const r = await fetch(`${API}/cronograma`,{method:"PUT",headers:{"Content-Type":"application/json",Authorization:`Bearer ${authToken}`},body:JSON.stringify({datas:locais})});
     if(r.ok){ const d = await r.json().catch(()=>null);
       if(d?.datas) { const todas = salvarConcluidosCronograma(dono, d.datas);
         setProximoBloco(lerProximoBloco(dono, concurso)); return todas; } }
   }catch{}
   return locais;
 },[donoOffline,usuario,authToken,concurso?.preset]);
 useEffect(()=>{ if(usuario && authToken && concurso?.preset==="dpe-pb") sincronizarCronograma(); },[usuario?.id,authToken,concurso?.preset]); // eslint-disable-line
 // Concluir/pular o dia encerra a sessão anterior do cronômetro
 // (creditando o tempo já estudado no histórico) e zera os blocos
 // feitos, para o dia novo nascer limpo em qualquer aparelho.
 // Sinceridade: dia não completado registra PARCIAL com blocos e
 // tempo reais feitos, sem fingir completo; depois zera p/ novo dia.
 const registrarParcial = useCallback((dataDia:string)=>{
   try{
     const blocos = JSON.parse(localStorage.getItem(`bancoiq_plano_feitos_nomes_${donoOffline}`)||"[]");
     const log = JSON.parse(localStorage.getItem(`bancoiq_sessoes_log_${donoOffline}`)||"{}");
     const timer = JSON.parse(localStorage.getItem(`bancoiq_cronometro_estudos_${donoOffline}`)||"null");
     const chave = `bancoiq_cronograma_parciais_${donoOffline}`;
     const lista = JSON.parse(localStorage.getItem(chave)||"[]");
     const registro = { data:dataDia, parcial:true, registradoEm:Date.now(),
       voltaApos: voltaAposNaoEstudou(dataDia, concluidosEfetivosCronograma(donoOffline), respondidosCronograma(donoOffline)),
       blocosFeitos:Array.isArray(blocos)?blocos:[],
       minutosRegistrados:Math.round(Number(log[dataDia])||0),
       minutosHoje:Math.round(Number(log[isoLocal()])||0),
       faseTimer:timer&&typeof timer.faseIdx==="number"?timer.faseIdx:null };
     const nova = [...(Array.isArray(lista)?lista:[]).filter((x:any)=>x?.data!==dataDia), registro];
     localStorage.setItem(chave, JSON.stringify(nova));
     if(usuario && authToken) void sincronizarEstadoConta(API, authToken, donoOffline);
     return registro;
   }catch{ return null; }
 },[donoOffline,usuario,authToken]);
 // Sim/Estudei: registra a resposta (pergunta daquele dia conclui
 // e nunca volta) e soma no progresso via concluidos.
 const registrarSim = useCallback((dataDia:string)=>{
   try{
     const chave = `bancoiq_cronograma_parciais_${donoOffline}`;
     const lista = JSON.parse(localStorage.getItem(chave)||"[]");
     const nova = [...(Array.isArray(lista)?lista:[]).filter((x:any)=>x?.data!==dataDia),
       { data:dataDia, estudou:true, registradoEm:Date.now() }];
     localStorage.setItem(chave, JSON.stringify(nova));
     if(usuario && authToken) void sincronizarEstadoConta(API, authToken, donoOffline);
   }catch{}
 },[donoOffline,usuario,authToken]);
 // Nao estudou: registra sem culpa e SEM marcar concluido (nao
 // entra na evolucao), mas PASSA pro proximo bloco (ordem do Jon
 // 2026-12-23) — antes o mesmo dia voltava vigente por dias e
 // escondia os botoes Sim/Nao.
 const registrarNaoEstudou = useCallback((dataDia:string)=>{
   try{
     const chave = `bancoiq_cronograma_parciais_${donoOffline}`;
     const lista = JSON.parse(localStorage.getItem(chave)||"[]");
     const registro = { data:dataDia, naoEstudou:true, registradoEm:Date.now(),
      voltaApos: voltaAposNaoEstudou(dataDia, concluidosEfetivosCronograma(donoOffline), respondidosCronograma(donoOffline)) };
     const nova = [...(Array.isArray(lista)?lista:[]).filter((x:any)=>x?.data!==dataDia), registro];
     localStorage.setItem(chave, JSON.stringify(nova));
     if(usuario && authToken) void sincronizarEstadoConta(API, authToken, donoOffline);
     return registro;
   }catch{ return null; }
 },[donoOffline,usuario,authToken]);
 // Corrigir o "nao estudou": apaga o registro do dia (so ele) e
 // sincroniza a remocao; sem isso o Corrigir era so visual e o
 // registro ficava salvo/sincronizado entre aparelhos.
 const removerNaoEstudou = useCallback((dataDia:string)=>{
   try{
     const chave = `bancoiq_cronograma_parciais_${donoOffline}`;
     const lista = JSON.parse(localStorage.getItem(chave)||"[]");
     const nova = [...(Array.isArray(lista)?lista:[]).filter((x:any)=>x?.data!==dataDia),
       { data:dataDia, removido:true, registradoEm:Date.now() }];
     localStorage.setItem(chave, JSON.stringify(nova));
     if(usuario && authToken) void sincronizarEstadoConta(API, authToken, donoOffline);
   }catch{}
 },[donoOffline,usuario,authToken]);
 // Dia vigente e sempre o primeiro SEM RESPOSTA: a pergunta
 // Sim/Nao aparece todo dia nao respondido, sem estado preso.
 const zerarParaDiaNovo = useCallback(()=>{
   try{ window.dispatchEvent(new Event("bancoiq:encerrar-timer")); }catch{}
   setTimerSessao(null);
   try{
     localStorage.setItem(`bancoiq_plano_feitos_${donoOffline}`,"[]");
     localStorage.setItem(`bancoiq_plano_feitos_nomes_${donoOffline}`,"[]");
     window.dispatchEvent(new CustomEvent("bancoiq:estado-sincronizado",
       {detail:{chaves:["bancoiq_plano_feitos","bancoiq_plano_feitos_nomes"]}}));
   }catch{}
   if(usuario && authToken) void sincronizarEstadoConta(API, authToken, donoOffline);
 },[donoOffline,usuario,authToken]);
 // Migração do caso já pulado ANTES da v17.14e: o dia avançou, mas a
 // pausa de ontem e os blocos feitos ficaram (não há botão p/ pular de
 // novo). Ao abrir/focar, sessão de dia já encerrado zera sozinha —
 // histórico creditado não é apagado. Uma vez por sessão antiga.
 const migracaoTimerRef = useRef(0);
 useEffect(()=>{
   const conferir = ()=>{
     try{
       const timer = JSON.parse(localStorage.getItem(
         `bancoiq_cronometro_estudos_${donoOffline}`)||"null");
       if(!timer?.iniciadoEm || migracaoTimerRef.current===timer.iniciadoEm) return;
       if(concurso?.preset==="dpe-pb" && sessaoDeDiaEncerrado(timer.iniciadoEm, undefined,
           concluidosEfetivosCronograma(donoOffline), respondidosCronograma(donoOffline))){
         migracaoTimerRef.current = timer.iniciadoEm;
         zerarParaDiaNovo();
         setSessaoMsg("Sessão do dia anterior encerrada: cronômetro e blocos zerados para o dia de hoje.");
       }
     }catch{}
   };
   conferir();
   const t = window.setInterval(()=>{ if(!document.hidden) conferir(); },5000);
   window.addEventListener("focus",conferir);
   return ()=>{ window.clearInterval(t); window.removeEventListener("focus",conferir); };
 },[donoOffline,zerarParaDiaNovo]);
 // Mesma conta, mesmo estado em qualquer aparelho: mural, planejamento,
 // flashcards, objetivos, tela/lei/questão, aparência e preferências
 // sincronizam pelo servidor (mais recente vence). Visitante: local.
 const estadoInicialRef = useRef(false);
 useEffect(()=>{
   if(!usuario || !authToken) return;
   const dono = `user:${usuario.id}`;
   const rodada = async()=>{
     const aplicadas = await sincronizarEstadoConta(API, authToken, dono);
     if(!aplicadas.length) return;
     if(aplicadas.includes("bancoiq_tema")){
       const t = temaGuardado(); setTemaState(t); aplicarTema(t);
     }
     if(aplicadas.includes("bancoiq_aparencia")){
       const pa = prefsAparenciaGuardadas(); setPrefsAparencia(pa); aplicarPrefsAparencia(pa);
     }
     if(aplicadas.includes("bancoiq_sidebar_recolhida")){
       try{ setSidebarRecolhida(lerPrefDono("bancoiq_sidebar_recolhida")==="1"); }catch{}
     }
     if(aplicadas.includes("bancoiq_concurso")){
       try{ const c = JSON.parse(localStorage.getItem(`bancoiq_concurso_${dono}`)||"null");
         if(concursoValido(c)) setConcurso(c); }catch{}
     }
     /* Primeira rodada após abrir/logar: se o outro aparelho deixou
        tela, lei ou sessão de questões, recarrega uma vez para tudo
        nascer no estado da conta (guardado p/ não repetir). */
     if(!estadoInicialRef.current){
       estadoInicialRef.current = true;
       const continuidade = aplicadas.some(c=>["bancoiq_ultima_tela","bancoiq_acervo_aba",
         "bancoiq_lei_estado_v1","bancoiq_sessao_questoes"].includes(c));
       if(continuidade){
         try{
           const marca = `bancoiq_estado_reload_${dono}`;
           const carimbo = aplicadas.slice().sort().join(",");
           if(sessionStorage.getItem(marca)!==carimbo){
             sessionStorage.setItem(marca,carimbo); window.location.reload(); return;
           }
         }catch{}
       }
     }
   };
   void rodada();
   const t = window.setInterval(()=>{ if(!document.hidden) void rodada(); },20000);
   const aoVoltar = ()=>{ if(!document.hidden) void rodada(); };
   document.addEventListener("visibilitychange",aoVoltar);
   window.addEventListener("focus",aoVoltar);
   return ()=>{ window.clearInterval(t);
     document.removeEventListener("visibilitychange",aoVoltar);
     window.removeEventListener("focus",aoVoltar); };
 },[usuario?.id,authToken]); // eslint-disable-line

 const pendentesOffline = filaOffline.filter(f=>f.estado==="pendente").length;
 const recusadasOffline = filaOffline.filter(f=>f.estado==="recusada").length;

 const isDemo = false; // conta nova: banco zerado de verdade, sem questões de demonstração
 const baseBruta: Question[] = usandoOffline && pacote ? pacote.questoes
   : apiQuestions.length ? apiQuestions
   : pacote?.questoes.length ? pacote.questoes : [];
 // Fora do edital DPE-PB (Previdenciário): fora da experiência no preset
 // dpe-pb — dado intacto no banco, só não aparece/conta aqui
 const base: Question[] = useMemo(()=>baseBruta.map(corrigirDisciplina).filter(x=>!ehForaEditalDpe(x.subject)),
   [baseBruta,presetAtual]); // eslint-disable-line
 // questões do arquivo escolhido (ou de todos), mantendo a ordem do PDF
 const byFile = useMemo(()=>fileFilter==="all" ? base : base.filter(x=>String(x.source_file_id??"")===fileFilter),[base,fileFilter]);
 const subjects = useMemo(()=>{ const extra=Array.from(new Set(byFile.map(x=>x.subject))).filter(s=>!EDITAL.includes(s)).sort(); return [...EDITAL, ...extra]; },[byFile,EDITAL]);
 const semAssunto = (x:Question) => {
   const norm = (v:string) => (v||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().trim();
   const sem = ["","a classificar","nao classificado","nao classificada","sem classificacao","sem assunto","sem topico","geral","outros","outras","diversos"];
   return sem.includes(norm(x.subject)) || sem.includes(norm(x.topic)) || norm(x.topic)===norm(x.subject);
 };
 const contaDisciplina = (s:string) => s==="A classificar" ? byFile.filter(semAssunto).length : byFile.filter(x=>x.subject===s).length;
 const poolSemNivel = useMemo(()=>poolIds ? base.filter(x=>poolIds.includes(x.id)) : subjectFilter==="all" ? byFile : subjectFilter==="A classificar" ? byFile.filter(semAssunto) : byFile.filter(x=>x.subject===subjectFilter),[base,byFile,subjectFilter,poolIds]); // eslint-disable-line
 const poolOrigem = useMemo(()=>origemFilter==="all" ? poolSemNivel : poolSemNivel.filter(x=>origemFilter==="oficial" ? ehOficial(x) : origemFilter==="inedita" ? x.fonte==="inedita" : (x.fonte==="material"||x.fonte==="material_john")),[poolSemNivel,origemFilter,poolIds]);
 const origemCounts = useMemo(()=>({all:poolSemNivel.length,oficial:poolSemNivel.filter(ehOficial).length,inedita:poolSemNivel.filter(x=>x.fonte==="inedita").length,material:poolSemNivel.filter(x=>(x.fonte==="material"||x.fonte==="material_john")).length}),[poolSemNivel]);
 const pool = useMemo(()=>nivelFilter==="all" ? poolOrigem : poolOrigem.filter(x=>x.nivel===nivelFilter),[poolOrigem,nivelFilter]);
 const nivelCounts = useMemo(()=>({all:poolOrigem.length,medio:poolOrigem.filter(x=>x.nivel==="medio").length,superior:poolOrigem.filter(x=>x.nivel==="superior").length}),[poolOrigem]);
 const filesWithQuestions = useMemo(()=>sources.map(s=>({...s, n: base.filter(x=>x.source_file_id===s.id).length})).filter(s=>s.n>0),[sources,base]);
 const activePool: SessionQ[] = started ? sessionQuestions : pool.map(x=>({...x,displayLetters:[...letters]}));
 const q = activePool[index];
 const correct = !!q?.correct_option && selected === q.correct_option;
 const answered = phase !== "answering";

 // Histórico que a sessão enxerga: servidor + respostas ainda na fila
 // offline (senão "só não respondidas" repetiria o que ele já fez sem sinal)
 const historyEfetivo = useMemo(()=>{
   if(!filaOffline.length) return history;
   const answered = new Set(history?.answered_ids ?? []);
   const errors = new Set(history?.error_ids ?? []);
   const porId = new Map(base.map(x=>[x.id,x]));
   for(const f of filaOffline){
     answered.add(f.question_id);
     const gab = porId.get(f.question_id)?.correct_option;
     if(gab && f.selected_option !== gab) errors.add(f.question_id);
     else if(gab) errors.delete(f.question_id);
   }
   return { answered_ids:[...answered], error_ids:[...errors] };
 },[history,filaOffline,base]);
 const cacheRef = useRef<Record<string,{em:number;promessa:Promise<any>}>>({});
 // Erro de rede nunca vira tela vazia/silêncio: cada carga que falha
 // registra aqui e o banner (erro + Tentar de novo) aparece na tela.
 const [errosRede,setErrosRede] = useState<Record<string,string>>({});
 const marcarErroRede = useCallback((chave:string,msg:string)=>setErrosRede(e=>e[chave]===msg?e:{...e,[chave]:msg}),[]);
 const limparErroRede = useCallback((chave:string)=>setErrosRede(e=>{ if(!(chave in e)) return e; const n={...e}; delete n[chave]; return n; }),[]);
 const buscarCache = useCallback((chave:string, url:string, headers:Record<string,string>, ttl=30000, forcar=false)=>{
   const agora=Date.now(); const c=cacheRef.current[chave];
   if(!forcar && c && agora-c.em<ttl) return c.promessa;
   const promessa=fetch(url,{headers,signal:AbortSignal.timeout(12000)}).then(async r=>r.ok?r.json():null).catch(()=>null);
   cacheRef.current[chave]={em:agora,promessa}; return promessa;
 },[]);
 const chaveDados = (nome:string)=>`${donoOffline}:${nome}:${presetAtual||""}`;
 const loadQuestions = useCallback(async(forcar=false)=>{ const d=await buscarCache(`q:${authToken||"v"}:${presetAtual}`,comAluno(`${API}/questions${presetAtual?`?preset=${encodeURIComponent(presetAtual)}`:""}`),authToken?{Authorization:`Bearer ${authToken}`}:{},60000,forcar);
   if(d){ setApiQuestions(d); salvarCacheDados(chaveDados("questoes"),d); limparErroRede("questoes"); }
   else { const copia=await lerCacheDados<any[]>(chaveDados("questoes"));
     if(copia?.length){ setApiQuestions(copia); marcarErroRede("questoes","Servidor não respondeu agora: mostrando as questões guardadas neste aparelho."); }
     else marcarErroRede("questoes","Não consegui carregar as questões do servidor — a lista pode estar incompleta ou vazia por falha de conexão, não porque seu banco esteja vazio."); }
   setLoaded(true); },[authToken,buscarCache,limparErroRede,marcarErroRede,presetAtual,donoOffline]);
 const loadSources = useCallback(async(forcar=false)=>{ const d=await buscarCache(`s:${authToken||"v"}`,comAluno(`${API}/imports`),authToken?{Authorization:`Bearer ${authToken}`}:{},30000,forcar);
   if(d){ setSources(d); salvarCacheDados(chaveDados("fontes"),d); limparErroRede("acervo"); }
   else { const copia=await lerCacheDados<any[]>(chaveDados("fontes"));
     if(copia){ setSources(copia); marcarErroRede("acervo","Servidor não respondeu agora: mostrando o acervo guardado neste aparelho."); }
     else marcarErroRede("acervo","Não consegui carregar os arquivos do acervo — se a lista aparecer vazia, é falha de conexão, não arquivo apagado."); }
   return d; },[authToken,buscarCache,limparErroRede,marcarErroRede,donoOffline,presetAtual]);
 const loadBanco = useCallback(async()=>{ try{ const r=await fetch(comAluno(`${API}/banco/status`),{headers:authToken?{Authorization:`Bearer ${authToken}`}:{}});
   if(r.ok){ setBancoStatus(await r.json()); limparErroRede("banco"); } else marcarErroRede("banco","Não consegui conferir o estado do acervo base no servidor."); }
   catch{ marcarErroRede("banco","Servidor não respondeu para conferir o estado do acervo base."); } },[authToken,limparErroRede,marcarErroRede]);
 const ativarBase = async () => { if(ativandoBase) return; setAtivandoBase(true); limparErroRede("ativarBase");
   try{ const r=await fetch(comAluno(`${API}/banco/ativar-base`),{method:"POST",headers:authToken?{Authorization:`Bearer ${authToken}`}:{}});
     if(r.ok){ setBancoStatus(await r.json()); await Promise.all([loadQuestions(true),loadSources(true),loadStats(true)]); }
     else { const d=await r.json().catch(()=>null);
       marcarErroRede("ativarBase", d?.detail || `Não foi possível adicionar o acervo base agora (servidor respondeu ${r.status}). Nada foi apagado — toque em Tentar de novo.`); }
   }catch{ marcarErroRede("ativarBase","Sem conexão para adicionar o acervo base. Confira a internet e toque em Tentar de novo — nada foi apagado."); }
   finally{ setAtivandoBase(false); } };
 const authHeaders = useCallback((token=authToken):Record<string,string> => token ? {Authorization:`Bearer ${token}`} : {},[authToken]);
 const carregarMcpChaves = useCallback(async()=>{ if(!authToken) return;
   try{ const r=await fetch(`${API}/mcp/chaves`,{headers:{Authorization:`Bearer ${authToken}`}});
     if(r.ok){ const d=await r.json(); setMcpChaves(Array.isArray(d?.chaves)?d.chaves:[]); } }catch{} },[authToken]);
 useEffect(()=>{ if(authModal && contaSecao==="configuracoes") carregarMcpChaves(); },[authModal,contaSecao,carregarMcpChaves]);
 const gerarMcpChave = async()=>{ if(mcpGerando || !authToken) return; setMcpGerando(true); setMcpMsg("");
   try{ const r=await fetch(`${API}/mcp/chaves`,{method:"POST",headers:{"Content-Type":"application/json",Authorization:`Bearer ${authToken}`},body:JSON.stringify({nome:mcpNome.trim()||"Minha IA"})});
     const d=await r.json().catch(()=>null);
     if(r.ok && d?.chave){ setMcpNovaChave(d.chave); setMcpMsg("Chave gerada. Copie agora: ela não aparece de novo."); carregarMcpChaves(); }
     else setMcpMsg(d?.detail || "Não consegui gerar a chave agora. Tente de novo.");
   }catch{ setMcpMsg("Sem conexão para gerar a chave. Confira a internet e tente de novo."); }
   finally{ setMcpGerando(false); } };
 const revogarMcpChave = async(id:number)=>{ if(!authToken) return;
   try{ const r=await fetch(`${API}/mcp/chaves/${id}`,{method:"DELETE",headers:{Authorization:`Bearer ${authToken}`}});
     if(r.ok){ setMcpMsg("Chave revogada. A IA que usava ela perdeu o acesso na hora."); carregarMcpChaves(); }
     else setMcpMsg("Não consegui revogar agora. Tente de novo.");
   }catch{ setMcpMsg("Sem conexão para revogar. Tente de novo."); } };
 const copiarTexto = async(texto:string,rotulo:string)=>{ try{ await navigator.clipboard.writeText(texto); setMcpMsg(`${rotulo} copiado.`); }
   catch{ setMcpMsg("Não consegui copiar automaticamente. Selecione o texto e copie."); } };
 const loadStats = useCallback(async(forcar=false)=>{ const d=await buscarCache(`st:${authToken||"v"}:${presetAtual}`,comAluno(`${API}/stats${presetAtual?`?preset=${encodeURIComponent(presetAtual)}`:""}`),authHeaders(),15000,forcar);
   if(d){ setApiStats(d); setStatsAt(new Date()); salvarCacheDados(chaveDados("stats"),d); limparErroRede("estatisticas"); }
   else { const copia=await lerCacheDados<any>(chaveDados("stats"));
     if(copia){ setApiStats(copia); marcarErroRede("estatisticas","Servidor não respondeu agora: mostrando suas estatísticas guardadas neste aparelho."); }
     else marcarErroRede("estatisticas","Não consegui carregar suas estatísticas — números zerados ou parados aqui são falha de conexão, não perda de progresso."); } },[authHeaders,authToken,buscarCache,limparErroRede,marcarErroRede,presetAtual,donoOffline]);
 const loadHistory = useCallback(async(forcar=false)=>{ const d=await buscarCache(`h:${authToken||"v"}`,comAluno(`${API}/attempts/resumo`),authHeaders(),15000,forcar);
   if(d){ setHistory(d); salvarCacheDados(chaveDados("historico"),d); limparErroRede("historico"); }
   else { const copia=await lerCacheDados<any>(chaveDados("historico"));
     if(copia){ setHistory(copia); marcarErroRede("historico","Servidor não respondeu agora: mostrando seu histórico guardado neste aparelho."); }
     else marcarErroRede("historico","Não consegui carregar seu histórico de respostas — erros e acertos podem não refletir tudo agora."); } },[authHeaders,authToken,buscarCache,limparErroRede,marcarErroRede,donoOffline,presetAtual]);
 const tentarDeNovoRede = useCallback(()=>{ loadQuestions(true); loadSources(true); loadStats(true); loadHistory(true); loadBanco(); },
   [loadQuestions,loadSources,loadStats,loadHistory,loadBanco]);
 // Backend no plano gratuito dorme sem uso e demora a acordar (cold start).
 // Aquecemos ao abrir o site e ao abrir a tela de login, para o clique em
 // "Entrar" nao pagar esse tempo escondido atras de um "Aguarde...".
 const aquecerBackend = useCallback((forcar=false)=>{
   if(aquecimentoRef.current && !forcar) return aquecimentoRef.current;
   setServidorAquecendo(true); setServidorPronto(false);
   const promessa = (async()=>{
     try{
       const ctrl = new AbortController();
       const limite = window.setTimeout(()=>ctrl.abort(), 90000);
       const r = await fetch(`${API}/health`,{signal:ctrl.signal,cache:"no-store"});
       window.clearTimeout(limite);
       return r.ok;
     }catch{ return false; }
     finally{ setServidorAquecendo(false); }

   })();
   aquecimentoRef.current = promessa;
   promessa.then(ok=>{ setServidorPronto(ok);
     if(!ok && aquecimentoRef.current===promessa) aquecimentoRef.current=null; });
   return promessa;
 },[]);
 useEffect(()=>{ // acorda o servidor ja na abertura; o acervo espera o
   // aquecimento (ou 2,5s, o que vier antes) para nao competir com o login
   let cancelado = false;
   Promise.race([aquecerBackend(), new Promise(r=>window.setTimeout(r,2500))])
     .then(()=>{ if(!cancelado) loadQuestions(); });
   return ()=>{ cancelado = true; };
 },[aquecerBackend,loadQuestions]);
 useEffect(()=>{ // tema deste aparelho + conta já logada neste aparelho
   const pref = temaGuardado(); setTemaState(pref); aplicarTema(pref);
   const pa = prefsAparenciaGuardadas(); setPrefsAparencia(pa); aplicarPrefsAparencia(pa);
   const mq = window.matchMedia("(prefers-color-scheme: dark)");
   const onChange = () => { if(temaGuardado()==="automatico") aplicarTema("automatico"); };
   mq.addEventListener?.("change", onChange);
   const token = tokenGuardado();
   if(!token){ setAuthChecked(true); }
   else {
     // Abertura instantânea: conta guardada neste aparelho entra na hora,
     // sem esperar o servidor acordar; a validação roda atrás e só
     // desloga se o servidor disser que a sessão acabou (401/403).
     try{ const u0=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
       if(u0 && u0.id){ setAuthToken(token); setUsuario(u0); setAuthChecked(true); } }catch{}
     fetch(`${API}/auth/eu`,{headers:{Authorization:`Bearer ${token}`}})
       .then(async r=>{
         /* Login/logout mais novo manda: resposta desta validação
            antiga não restaura conta anterior nem desloga a atual
            (F-G16). */
         if(tokenGuardado()!==token) return;
         if(r.status===401 || r.status===403){ try{ localStorage.removeItem("bancoiq_token"); localStorage.removeItem("bancoiq_usuario"); }catch{}
           setAuthToken(""); setUsuario(null); return; }
         if(!r.ok) throw new TypeError("servidor indisponível");
         const u=await r.json();
         if(tokenGuardado()!==token) return;
         setAuthToken(token); setUsuario(u);
         try{ localStorage.setItem("bancoiq_usuario", JSON.stringify(u)); }catch{}
         if(u.tema==="claro"||u.tema==="escuro"||u.tema==="automatico"){ setTemaState(u.tema); aplicarTema(u.tema); } })
       .catch(()=>{ // sem internet: mantém a conta guardada neste aparelho
         if(tokenGuardado()!==token) return;
         try{ const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
           if(u && u.id){ setAuthToken(token); setUsuario(u); } }catch{} })
       .finally(()=>setAuthChecked(true));
   }
   return ()=>mq.removeEventListener?.("change", onChange);
 },[]);
 // Troca de dono (entrar/sair/trocar de conta): tema, aparência e
 // sidebar passam a ser os do dono atual — conta nova não fica com
 // os módulos ocultos/cor de quem usou o aparelho antes.
 const donoPrefsRef = useRef(donoOffline);
 useEffect(()=>{
   if(donoPrefsRef.current===donoOffline) return;
   donoPrefsRef.current = donoOffline;
   const pref = temaGuardado(); setTemaState(pref); aplicarTema(pref);
   const pa = prefsAparenciaGuardadas(); setPrefsAparencia(pa); aplicarPrefsAparencia(pa);
   try{ setSidebarRecolhida(lerPrefDono("bancoiq_sidebar_recolhida")==="1"); }catch{}
 },[donoOffline]); // eslint-disable-line
 // sidebar recolhe sozinha após 20s sem o mouse nela (preferência da conta)
 useEffect(()=>{
   if(!prefsAparencia.recolherSidebarAuto) return;
   const t=window.setTimeout(()=>{ setSidebarRecolhida(true);
     gravarPrefDono("bancoiq_sidebar_recolhida","1"); },20000);
   return ()=>window.clearTimeout(t);
 },[prefsAparencia.recolherSidebarAuto,view,authModal]);
 // módulo desligado não pode continuar aberto
 useEffect(()=>{ if(prefsAparencia.modulosOcultos.includes(view)) setView("painel"); },
   [prefsAparencia.modulosOcultos,view]);
 // armazenamento real deste aparelho (Storage API + localStorage)
 useEffect(()=>{
   if(!authModal || contaSecao!=="armazenamento") return;
   let local=0;
   try{ for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i)||"";
     local += (k.length+(localStorage.getItem(k)||"").length)*2; } }catch{}
   const est=(navigator as any).storage?.estimate?.();
   if(est) est.then((e:any)=>setUsoArmazenamento({uso:e.usage??null,quota:e.quota??null,local}))
     .catch(()=>setUsoArmazenamento({uso:null,quota:null,local}));
   else setUsoArmazenamento({uso:null,quota:null,local});
 },[authModal,contaSecao]);
 // trocou de conta (entrou/saiu): recarrega progresso da fonte certa
 useEffect(()=>{ if(authChecked){ loadStats(); loadHistory(); loadQuestions(); loadSources(); loadBanco(); } },[authToken,authChecked,loadStats,loadHistory,loadQuestions,loadSources,loadBanco]);
 // S-360: abre ja com a copia guardada (offline nao espera a rede falhar)
 useEffect(()=>{ if(!authChecked) return; let vivo=true;
   (async()=>{ const [st,h,q,f]=await Promise.all([
     lerCacheDados<any>(chaveDados("stats")), lerCacheDados<any>(chaveDados("historico")),
     lerCacheDados<any[]>(chaveDados("questoes")), lerCacheDados<any[]>(chaveDados("fontes"))]);
     if(!vivo) return;
     if(st) setApiStats(prev=>prev??st);
     if(h) setHistory(prev=>prev??h);
     if(q?.length) setApiQuestions(prev=>prev.length?prev:q);
     if(f?.length) setSources(prev=>prev.length?prev:f);
   })(); return ()=>{ vivo=false; }; },[authChecked,donoOffline,presetAtual]); // eslint-disable-line
 const recarregarOffline = useCallback(async()=>{
   const [p,f] = await Promise.all([lerPacote(donoOffline), listarFila(donoOffline)]);
   setPacote(p); setFilaOffline(f);
   if(p && typeof navigator!=="undefined" && !navigator.onLine) setUsandoOffline(true);
   return { pacote:p, fila:f };
 },[donoOffline]);
 useEffect(()=>{ if(authChecked) recarregarOffline(); },[authChecked,recarregarOffline]);
 const sincronizarOffline = useCallback(async()=>{
   if(sincronizandoRef.current || (typeof navigator!=="undefined" && !navigator.onLine)) return;
   const fila = await listarFila(donoOffline);
   setFilaOffline(fila);
   if(!fila.length) return;
   sincronizandoRef.current = true; setSincronizando(true);
   try{
     let enviadas = 0, recusadas = 0;
     for(let i=0;i<fila.length;i+=200){
       const lote = fila.slice(i,i+200);
       const r = await fetch(comAluno(`${API}/attempts/sincronizar`),{method:"POST",
         headers:{"Content-Type":"application/json",...authHeaders()},
         body:JSON.stringify({respostas:lote.map(f=>({question_id:f.question_id,selected_option:f.selected_option,elapsed_seconds:f.elapsed_seconds,timed_out:f.timed_out,client_id:f.client_id,respondido_em:f.respondido_em}))})});
       if(!r.ok) throw new Error(`HTTP ${r.status}`);
       const dados = await r.json();
       const okIds = (dados.resultados||[]).filter((x:any)=>x.status==="sincronizada"||x.status==="duplicada").map((x:any)=>x.client_id);
       const rec = (dados.resultados||[]).filter((x:any)=>x.status==="recusada");
       await removerDaFila(okIds);
       if(rec.length) await marcarRecusadas(rec);
       enviadas += okIds.length; recusadas += rec.length;
     }
     setOfflineMsg(recusadas
       ? `${enviadas} respostas sincronizadas. ${recusadas} não foram aceitas pelo servidor e continuam guardadas neste aparelho.`
       : `${enviadas} respostas offline sincronizadas. Progresso, estatísticas e revisão espaçada atualizados.`);
     loadStats(); loadHistory();
   }catch{
     setOfflineMsg("Não consegui sincronizar agora. Suas respostas continuam guardadas neste aparelho e sobem na próxima conexão.");
   }finally{
     sincronizandoRef.current = false; setSincronizando(false);
     setFilaOffline(await listarFila(donoOffline));
   }
 },[donoOffline,authHeaders,loadStats,loadHistory]);
 useEffect(()=>{ // rede caiu/voltou: indicador + sincronização automática
   const atualizar = () => setOnline(navigator.onLine);
   atualizar();
   const voltou = () => { atualizar(); sincronizarOffline(); tentarDeNovoRede(); };
   window.addEventListener("online", voltou);
   window.addEventListener("offline", atualizar);
   return ()=>{ window.removeEventListener("online", voltou); window.removeEventListener("offline", atualizar); };
 },[sincronizarOffline,tentarDeNovoRede]);
 useEffect(()=>{ if(authChecked && online) sincronizarOffline(); },[authChecked,online,sincronizarOffline]);
 // Fonte única do próximo bloco: relê a grade ao trocar de tela (editar
 // no Planejamento reflete aqui), ao focar a aba e quando outra aba muda.
 useEffect(()=>{
   const atualizar = () => { const pb = lerProximoBloco(donoOffline, concurso); setProximoBloco(pb);
     try{ localStorage.setItem(`bancoiq_proximo_bloco_${donoOffline}`, JSON.stringify(pb)); }catch{}
     try{ window.dispatchEvent(new CustomEvent("bancoiq:proximo-bloco",{detail:pb})); }catch{} };
   atualizar();
   const aoStorage = (e:StorageEvent) => { if(!e.key || e.key.startsWith("bancoiq_plano_grade_")) atualizar(); };
   window.addEventListener("storage",aoStorage); window.addEventListener("focus",atualizar);
   return ()=>{ window.removeEventListener("storage",aoStorage); window.removeEventListener("focus",atualizar); };
 },[donoOffline,view,concurso]); // eslint-disable-line
 // Rota inicial pelo hash (link compartilhado) + voltar/avançar
 useEffect(()=>{
   const aplicar = () => { const rota = rotaDoHash();
     if(rota==="inicio"){ setMostrarLanding(true); return; }
     const tela = TELA_POR_ROTA[rota];
     if(tela){ setMostrarLanding(false); setView(tela); } };
   aplicar();
   window.addEventListener("hashchange",aplicar);
   return ()=>window.removeEventListener("hashchange",aplicar);
 },[]);
 const viewRef = useRef(view); viewRef.current = view;
 const primeiraTelaRef = useRef(true);
 const usuarioRolouRef = useRef(false);
 // Trocar de tela pelo menu volta ao topo; recarregar (F5) fica onde estava.
 useEffect(()=>{
   if(primeiraTelaRef.current){ primeiraTelaRef.current=false; return; }
   rolarParaTopo({top:0,behavior:"instant" as ScrollBehavior});
 },[view]);
 // Guarda a posição de rolagem de cada tela e restaura no F5.
 useEffect(()=>{
   if(mostrarLanding) return;
   const area = document.getElementById("conteudo-app");
   if(!area) return;
   let pendente = 0;
   const salvar = () => { try{ sessionStorage.setItem(`bancoiq_scroll_${viewRef.current}`, String(area.scrollTop)); }catch{} };
   const aoRolar = () => { if(pendente) return;
     pendente = window.setTimeout(()=>{ pendente=0; salvar(); },150); };
   const aoInteragir = () => { usuarioRolouRef.current = true; };
   area.addEventListener("scroll",aoRolar,{passive:true});
   area.addEventListener("wheel",aoInteragir,{passive:true});
   area.addEventListener("touchmove",aoInteragir,{passive:true});
   window.addEventListener("pagehide",salvar);
   return ()=>{ area.removeEventListener("scroll",aoRolar);
     area.removeEventListener("wheel",aoInteragir);
     area.removeEventListener("touchmove",aoInteragir);
     window.removeEventListener("pagehide",salvar);
     if(pendente) window.clearTimeout(pendente); };
 },[mostrarLanding,view]);
 useEffect(()=>{ // restaura a rolagem da tela inicial (conteúdo chega async)
   if(mostrarLanding) return;
   let alvo = 0;
   try{ alvo = Number(sessionStorage.getItem(`bancoiq_scroll_${view}`)||0); }catch{}
   if(!alvo || alvo<40) return;
   const tentativas = [0,250,700,1500,2600].map(ms=>window.setTimeout(()=>{
     if(usuarioRolouRef.current) return;
     const area = document.getElementById("conteudo-app");
     if(area && area.scrollTop < alvo-4) area.scrollTo({top:alvo,behavior:"instant" as ScrollBehavior});
   },ms));
   return ()=>tentativas.forEach(t=>window.clearTimeout(t));
   // eslint-disable-next-line react-hooks/exhaustive-deps
 },[]);
 // Troca de dono no mesmo aparelho: a aba do Acervo volta a ser a
 // do dono atual, não a de quem estava usando antes.
 useEffect(()=>{ try{
   const t=localStorage.getItem(chaveAcervoAba(donoOffline));
   setAcervoTab(t==="mapas"||t==="lei" ? t : "arquivos");
 }catch{} },[donoOffline]);
 // Última tela/aba guardadas por dono: F5 sem hash (PWA, link
 // limpo) volta nela, sem vazar para a próxima conta do aparelho.
 useEffect(()=>{ if(!mostrarLanding){ try{
   localStorage.setItem(chaveUltimaTela(donoOffline),view);
   localStorage.setItem(chaveAcervoAba(donoOffline),acervoTab);
 }catch{} } },[view,acervoTab,mostrarLanding,donoOffline]);
 // Concurso da conta: o salvo no servidor manda. Conta nova nasce
 // ZERADA (Jon 28/12): nenhuma matéria, nenhum preset automático —
 // matérias só vêm do edital que a pessoa escolher/importar. O
 // preset DPE-PB legado (auto pré-21/12 ou salvo sem escolha) só
 // vale na conta principal (flag cronograma_pessoal do servidor,
 // S-415) ou em dono com registro próprio; nas outras é tratado
 // como sem edital (nada apagado no servidor: escolher/importar
 // salva por cima).
 useEffect(()=>{
   if(usuario && concursoValido(usuario.concurso) && usuario.concurso!.preset==="dpe-pb"
     && usuario.cronograma_pessoal===false && !temCronogramaProprio(`user:${usuario.id}`)){
     setConcurso(null); setConcursoResolvidoPara(usuario.id); return; }
   if(concursoValido(usuario?.concurso)){ setConcurso(usuario!.concurso!); setConcursoResolvidoPara(usuario!.id); return; }
   if(usuario){
     const criado = usuario.criado_em ? new Date(usuario.criado_em).getTime() : NaN;
     if(usuario.cronograma_pessoal===true && Number.isFinite(criado) && criado < new Date("2026-12-21T00:00:00-03:00").getTime()){
       setConcurso(CONCURSO_DPE); setConcursoResolvidoPara(usuario.id);
       try{ localStorage.setItem(`bancoiq_concurso_user:${usuario.id}`, JSON.stringify(CONCURSO_DPE));
         localStorage.setItem("bancoiq_usuario", JSON.stringify({...usuario,concurso:CONCURSO_DPE})); }catch{}
       if(authToken) fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({concurso:CONCURSO_DPE})}).catch(()=>{});
       return;
     }
     setConcurso(null); setConcursoResolvidoPara(usuario.id); return;
   }
   setConcursoResolvidoPara(null);
   try{
     const salvo = JSON.parse(localStorage.getItem("bancoiq_concurso_visitante")||"null");
     if(concursoValido(salvo)){ setConcurso(salvo); return; }
   }catch{}
   setConcurso(null);
 },[usuario?.id, usuario?.concurso, usuario?.criado_em, usuario?.cronograma_pessoal, authToken]); // eslint-disable-line
 const salvarConcurso = async (c:Concurso, irParaEdital=false) => {
   // Sem matérias não salva: cronograma só nasce do edital da pessoa.
   const limpo:Concurso = {...c, materias:materiasDoConcurso(c)};
   if(!concursoValido(limpo)) return;
   // Logado: servidor confirma primeiro; se recusar, nada muda na
   // tela/conta (principal preservada, sem fingir que salvou).
   if(authToken){
     const r=await fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({concurso:limpo})});
     if(!r.ok){ const j=await r.json().catch(()=>({})); throw new Error(mensagemErro(j.detail, "Não consegui salvar seu concurso agora.")); }
   }
   onboardingAbertoRef.current = false;
   try{ localStorage.removeItem(`bancoiq_onboarding_depois_${donoOffline}`);
        localStorage.removeItem(`bancoiq_concurso_rascunho_${donoOffline}`); }catch{}
   setOnboardingDepois(null);
   setConcurso(limpo); setConcursoAberto(false);
   if(irParaEdital) setView("edital");
   if(usuario){ setUsuario(u=>u?{...u,concurso:limpo}:u); setConcursoResolvidoPara(usuario.id);
     try{ localStorage.setItem("bancoiq_usuario", JSON.stringify({...usuario,concurso:limpo})); }catch{} }
   try{ localStorage.setItem(`bancoiq_concurso_${usuario?`user:${usuario.id}`:"visitante"}`, JSON.stringify(limpo)); }catch{}
 };
 // Formulário inicial: concurso salvo ou rascunho do que a pessoa já
 // digitou e fechou para cadastrar depois (nada do digitado se perde).
 const formConcursoInicial = () => { const base = concurso || usuario?.concurso || null;
   if(base) return {nome:base.nome||"",cargo:base.cargo||"",banca:base.banca||"",dataProva:base.dataProva||"",materias:(base.materias||[]).join("\n"),horasDia:base.horasDia?String(base.horasDia):""};
   try{ const r=JSON.parse(localStorage.getItem(`bancoiq_concurso_rascunho_${donoOffline}`)||"null");
     if(r && typeof r==="object") return {nome:String(r.nome||""),cargo:String(r.cargo||""),banca:String(r.banca||""),dataProva:String(r.dataProva||""),materias:String(r.materias||""),horasDia:String(r.horasDia||"")};
   }catch{}
   return {nome:"",cargo:"",banca:"",dataProva:"",materias:"",horasDia:""}; };
 const abrirConcurso = () => { onboardingAbertoRef.current = false;
   setConcursoForm(formConcursoInicial()); setConcursoAberto(true); };
 // Fechar (X, fora, Escape ou "Cadastrar depois"): guarda o rascunho e,
 // sem concurso cadastrado, marca "depois" para não reabrir toda hora.
 const fecharConcurso = () => {
   try{ if(!concursoValido(concurso)){
     localStorage.setItem(`bancoiq_concurso_rascunho_${donoOffline}`, JSON.stringify(concursoForm));
     localStorage.setItem(`bancoiq_onboarding_depois_${donoOffline}`, "1");
     setOnboardingDepois(donoOffline);
   } }catch{}
   onboardingAbertoRef.current = false; setConcursoAberto(false); };
 // Restaura o "depois" desta conta ao entrar/trocar de dono.
 useEffect(()=>{ try{ setOnboardingDepois(localStorage.getItem(`bancoiq_onboarding_depois_${donoOffline}`)==="1" ? donoOffline : null); }catch{ setOnboardingDepois(null); } },[donoOffline]);
 // Onboarding obrigatório da conta: logado sem concurso/matérias
 // cadastrados abre o cadastro (do zero, sem preset) e não gera
 // cronograma emprestado enquanto não preencher.
 // Só depois de resolver o concurso DESTA conta: no refresh a conta
 // guardada nasce antes do concurso restaurado, e abrir aqui fazia o
 // modal reaparecer preenchido a cada atualização da página.
 const precisaOnboarding = !!usuario && concursoResolvidoPara===usuario.id && !concursoValido(concurso);
 useEffect(()=>{
   if(!precisaOnboarding || onboardingDepois===donoOffline || authModal || view==="importar" || view==="edital") return;
   setConcursoForm(formConcursoInicial());
   onboardingAbertoRef.current = true;
   setConcursoAberto(true);
 },[precisaOnboarding,onboardingDepois,donoOffline,authModal,usuario?.id,view]); // eslint-disable-line
 // Concurso válido chegou (servidor/sync) com o onboarding aberto:
 // fecha sozinho. Abertura manual (Trocar) não é afetada.
 useEffect(()=>{
   if(concursoValido(concurso) && onboardingAbertoRef.current){
     onboardingAbertoRef.current = false; setConcursoAberto(false);
   }
 },[concurso]);
 // Tela -> hash (primeira vez replace, depois push p/ voltar funcionar)
 useEffect(()=>{
   const desejado = mostrarLanding ? "#/inicio" : `#/${ROTA_POR_TELA[view]}`;
   // S-294: este efeito roda na montagem ANTES do retorno do Google;
   // sem esta guarda o replaceState(#/inicio) apagava o hash
   // #access_token=... e a pessoa voltava pra home sem logar e sem
   // erro. Hash de retorno de autenticacao (token ou erro do
   // Supabase) quem consome e limpa e o efeito do Google.
   const ehRetornoAuth = /[#&](access_token|error)=/.test(window.location.hash);
   try{ if(!ehRetornoAuth && window.location.hash!==desejado){
     if(rotaInicialRef.current) window.history.replaceState(null,"",desejado);
     else window.history.pushState(null,"",desejado); } }catch{}
   rotaInicialRef.current = false;
   if(mostrarLanding){ try{ delete document.documentElement.dataset.entradaApp; }catch{} }
   document.title = mostrarLanding ? (concurso ? `Editalize — ${rotuloConcurso(concurso)}` : "Editalize — qualquer concurso, um dia de cada vez")
     : `${shortLabel[view] || navItems.find(n=>n[0]===view)?.[1] || "Editalize"} · Editalize`;
 },[view,mostrarLanding,concurso]);
 // Simulado em prova: estado real via /simulados/atual (mesmo endpoint da
 // tela) para esconder sidebar/barra/bolinha durante a prova.
 useEffect(()=>{
   if(view!=="simulado"){ setEmProvaSimulado(false); return; }
   let vivo = true;
   const checar = async () => { try{
     const r = await fetch(comAluno(`${API}/simulados/atual`),{headers:authHeaders()});
     if(!r.ok || !vivo) return;
     const d = await r.json().catch(()=>null);
     if(vivo) setEmProvaSimulado(d?.simulado?.status==="em_andamento");
   }catch{} };
   checar(); const t = window.setInterval(checar,5000);
   const aoEvento = (e:Event) => setEmProvaSimulado(!!(e as CustomEvent).detail?.emProva);
   window.addEventListener("bancoiq:simulado",aoEvento);
   return ()=>{ vivo=false; window.clearInterval(t); window.removeEventListener("bancoiq:simulado",aoEvento); };
 },[view,authToken,authHeaders]);
 // Timer de sessões: observa a bolinha, grava minutos líquidos no log
 // do dono e atualiza os KPIs; encerrar/concluir tenta o backend 1x.
 useEffect(()=>{
   const chaveLog = `bancoiq_sessoes_log_${donoOffline}`;
   const chaveReg = `bancoiq_sessoes_registro_${donoOffline}`;
   const lerLog = ():Record<string,number> => { try{ const l=JSON.parse(localStorage.getItem(chaveLog)||"{}");
     return l && typeof l==="object" ? l : {}; }catch{ return {}; } };
   setLogSessoes(lerLog());
   const tick = () => {
     let estado:EstadoTimer|null = null;
     try{ const bruto = JSON.parse(localStorage.getItem(`bancoiq_cronometro_estudos_${donoOffline}`)||"null");
       if(bruto && typeof bruto.faseIdx==="number") estado = bruto; }catch{}
     setTimerSessao(estado);
     let reg:{iniciadoEm:number;gravadoMs:number}|null = null;
     try{ reg = JSON.parse(localStorage.getItem(chaveReg)||"null"); }catch{}
     if(estado){
       const estudado = estudadoTimerMs(estado,Date.now());
       if(!reg || reg.iniciadoEm!==estado.iniciadoEm) reg = { iniciadoEm:estado.iniciadoEm, gravadoMs:0 };
       const delta = estudado - reg.gravadoMs;
       // Rodando grava em blocos de 30s; pausado/concluído credita a
       // cauda inteira, senão o resto (<30s) some do log e do servidor.
       if(delta >= 30000 || (delta > 0 && (!estado.rodando || estado.faseIdx>=FASES_MIN.length))){
         /* Quem credita minutos no log é SÓ o cronômetro
            (creditarEstudo, com resto): aqui somar de novo creditava
            o mesmo tempo 2x (F-G13). Aqui fica o registro p/ backend
            e o KPI relê o log quando o cronômetro credita. */
         reg = { iniciadoEm:estado.iniciadoEm, gravadoMs:estudado };
         setLogSessoes(lerLog());
       }
       try{ localStorage.setItem(chaveReg,JSON.stringify(reg)); }catch{}
       if(estado.faseIdx>=FASES_MIN.length && reg.gravadoMs>0 && !(reg as any).enviado){
         (reg as any).enviado = true;
         try{ localStorage.setItem(chaveReg,JSON.stringify(reg)); }catch{}
         void enviarSessaoBackend(reg.iniciadoEm, reg.gravadoMs);
       }
     } else if(reg && reg.gravadoMs>0){
       // encerrou na bolinha: fecha a sessão e tenta o backend
       const { iniciadoEm, gravadoMs } = reg;
       try{ localStorage.removeItem(chaveReg); }catch{}
       void enviarSessaoBackend(iniciadoEm, gravadoMs);
       setLogSessoes(lerLog());
     }
   };
   const enviarSessaoBackend = async (iniciadoEm:number, ms:number) => {
     try{
       // O servidor calcula duracao = relogio de parede - pausas. Sem
       // mandar as pausas, descanso (50min no ciclo cheio) e tempo
       // pausado entravam como estudo. Inicio alem da janela sana do
       // servidor (12h) e limitado a 11h atras, com as pausas medidas
       // a partir do inicio enviado: a duracao segue sendo o estudado.
       const agoraMs = Date.now();
       const inicioEnviado = Math.max(iniciadoEm, agoraMs - 11*3600000);
       const pausasSeg = Math.max(0, Math.round(((agoraMs - inicioEnviado) - ms)/1000));
       const ini = await fetch(comAluno(`${API}/sessoes-estudo/iniciar`),{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({client_id:`web-${iniciadoEm}`,iniciado_em:new Date(inicioEnviado).toISOString(),disciplina:proximoBloco?.disciplina||null})});
       const sessao = ini.ok ? await ini.json().catch(()=>null) : null;
       const r = sessao?.id ? await fetch(comAluno(`${API}/sessoes-estudo/${sessao.id}/encerrar`),{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({encerrado_em:new Date(agoraMs).toISOString(),pausas_segundos:pausasSeg})}) : ini;
       setSessaoMsg(r.ok ? "Sessão registrada na sua conta."
         : "Sessão salva neste aparelho. A sincronização de sessões ainda não está ativa no servidor.");
     }catch{ setSessaoMsg("Sessão salva neste aparelho (sem conexão para sincronizar)."); }
   };
   const aoCreditar = () => setLogSessoes(lerLog());
   window.addEventListener("bancoiq:sessoes-log",aoCreditar);
   tick(); const t = window.setInterval(tick,1000);
   return ()=>{ window.clearInterval(t);
     window.removeEventListener("bancoiq:sessoes-log",aoCreditar); };
 },[donoOffline,authToken,authHeaders,proximoBloco?.disciplina]);
 useEffect(()=>{ const k=(e:KeyboardEvent)=>{ if((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==="k"){ e.preventDefault(); setBuscaAberta(true); } };
   window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[]);
 useEffect(()=>{ const t=new URLSearchParams(window.location.search).get("redefinir"); if(t) setTokenRedefinir(t); },[]);
 const fecharRedefinir = () => { setTokenRedefinir(""); setNovaSenha(""); setRedefinirMsg("");
   try{ const u=new URL(window.location.href); u.searchParams.delete("redefinir"); window.history.replaceState(null,"",u.toString()); }catch{} };
 const enviarNovaSenha = async () => { if(redefinindo || novaSenha.length<8) return; setRedefinindo(true); setRedefinirMsg("");
   try{ const r=await fetch(`${API}/auth/redefinir-senha`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({token:tokenRedefinir,nova_senha:novaSenha})});
     const d=await r.json().catch(()=>({}));
     if(r.ok){ setRedefinirMsg("Senha redefinida. Entre com a nova senha."); setNovaSenha(""); }
     else setRedefinirMsg(mensagemErro(d.detail,"Link inválido ou expirado. Peça a recuperação de novo."));
   }catch{ setRedefinirMsg("Sem conexão. Tente abrir o link de novo."); }
   finally{ setRedefinindo(false); } };
 useEffect(()=>{ if(!authModal) return; const k=(e:KeyboardEvent)=>{ if(e.key==="Escape") fecharConta(); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[authModal]);
 useEffect(()=>{ if(!confirmDel) return; const k=(e:KeyboardEvent)=>{ if(e.key==="Escape") setConfirmDel(null); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[confirmDel]);
 useEffect(()=>{ if(!menuMais && !concursoAberto) return; const k=(e:KeyboardEvent)=>{ if(e.key!=="Escape") return; if(menuMais) setMenuMais(false); else if(concursoAberto) fecharConcurso(); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[menuMais,concursoAberto,concursoForm,donoOffline,concurso]); // eslint-disable-line
 useEffect(()=>{ if(!visitanteEscolha && claimCount===null && !confirmEnd && !confirmVoltar && !confirmClear) return; const k=(e:KeyboardEvent)=>{ if(e.key!=="Escape") return; if(visitanteEscolha) setVisitanteEscolha(null); else if(confirmClear) setConfirmClear(false); else if(confirmVoltar){ setConfirmVoltar(false); if(phase==="answering") setPaused(false); } else if(confirmEnd) setConfirmEnd(false); else if(claimCount!==null) setClaimCount(null); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[visitanteEscolha,claimCount,confirmEnd,confirmVoltar,confirmClear,phase]);
 useEffect(()=>{ buscarCache(`rev:${authToken||"v"}`,comAluno(`${API}/revisao/hoje`),authHeaders(),30000).then(d=>{ if(d) setRevisoesVencidas(d.vencidas??null); }); },[view,authToken,authHeaders,buscarCache]);
 // S-126 (Jon 21:43): badge de Flashcards = vencidos da agenda real
 // dos cards deste dono (manuais/IA + dos erros, sem ocultos), a mesma
 // conta da tela Flashcards. Nao reusa o contador de Revisoes.
 useEffect(()=>{
   const contar=()=>{ try{
     const ler=(k:string,padrao:any)=>{ try{ return JSON.parse(localStorage.getItem(k)||"null") ?? padrao; }catch{ return padrao; } };
     const manuais=ler(`bancoiq_flash_manuais_${donoOffline}`,[]);
     const agenda=ler(`bancoiq_flash_agenda_${donoOffline}`,{});
     const ocultos=new Set(ler(`bancoiq_flash_ocultos_${donoOffline}`,[]));
     const ids=new Set<string>((Array.isArray(manuais)?manuais:[])
       .filter((c:any)=>c?.id && !/^TESTE AUDITORIA/i.test(c.frente||"")).map((c:any)=>String(c.id)));
     const erros=new Set(historyEfetivo?.error_ids??[]);
     base.forEach(q=>{ if(erros.has(q.id) && q.correct_option && !ocultos.has(`erro-${q.id}`)) ids.add(`erro-${q.id}`); });
     const hoje=isoLocal();
     setFlashcardsVencidos([...ids].filter(id=>(agenda?.[id]?.vence ?? "0000")<=hoje).length);
   }catch{ setFlashcardsVencidos(0); } };
   contar();
   window.addEventListener("bancoiq:estado-sincronizado",contar);
   return ()=>window.removeEventListener("bancoiq:estado-sincronizado",contar);
 },[view,donoOffline,base,historyEfetivo]);
 useEffect(()=>{ if(view==="resolver"||view==="provas"||view==="desempenho") loadHistory(); if(view==="acervo"||view==="resolver"||view==="importar") loadSources(); if(view==="painel"||view==="desempenho") loadStats();
   if(view==="importar"&&!importStatus){ fetch(`${API}/imports/status`).then(r=>r.ok?r.json():null).then(setImportStatus).catch(()=>{}); } },[view,loadSources,loadStats,loadHistory,importStatus]);

 // Painel e Desempenho atualizam sozinhos (tempo real): a cada 3 s enquanto a aba está aberta.
 useEffect(()=>{
   if(view!=="painel" && view!=="desempenho") return;
   const t = window.setInterval(()=>{ if(!document.hidden) loadStats(); },20000);
   return ()=>window.clearInterval(t);
 },[view,loadStats]);
 useEffect(()=>{ setShowComment(true); },[q?.id,phase]);

 // Sessão de questões sobrevive ao F5: guarda a sessão em andamento
 // neste aparelho (mesmo dono) e restaura na mesma questão.
 const sessaoRestauradaRef = useRef("");
 useEffect(()=>{
   if(!authChecked || sessaoRestauradaRef.current===donoOffline) return;
   const donoAnterior = sessaoRestauradaRef.current;
   sessaoRestauradaRef.current = donoOffline;
   /* Logout (conta -> visitante) não restaura sessão do visitante
      por cima: só a primeira carga e a entrada em conta restauram.
      A sessão salva de cada dono continua guardada na chave dele. */
   if(donoAnterior && !donoOffline.startsWith("user:")) return;
   try{
     const bruto = JSON.parse(localStorage.getItem(`bancoiq_sessao_questoes_${donoOffline}`)||"null");
     const donoCompativel = bruto?.dono===donoOffline; // sessão é só do dono: conta nova não herda a do aparelho
     if(!bruto || !donoCompativel || !Array.isArray(bruto.sessionQuestions)
        || !bruto.sessionQuestions.length || Date.now()-(bruto.savedAt||0) > 12*3600*1000) return;
     setSessionQuestions(bruto.sessionQuestions);
     setIndex(Math.min(Math.max(0,bruto.index||0), bruto.sessionQuestions.length-1));
     setAnswersMap(bruto.answersMap||{}); setAttempts(bruto.attempts||[]);
     if(bruto.subjectFilter) setSubjectFilter(bruto.subjectFilter);
     setSelected(bruto.selected ?? null); setMarcada(bruto.marcada ?? null); setCortadas(bruto.cortadas || {});
     setPhase(bruto.phase==="feedback"||bruto.phase==="comment" ? bruto.phase : "answering");
     setSeconds(typeof bruto.seconds==="number" ? bruto.seconds : LIMIT);
     setReviewMode(!!bruto.reviewMode); setPoolTitle(bruto.poolTitle||"");
     // tempo decorrido sem contar o tempo do F5/login
     setSessionStartedAt(typeof bruto.elapsedSegundos==="number"
       ? Date.now()-bruto.elapsedSegundos*1000 : (bruto.sessionStartedAt||Date.now()));
     setPaused(bruto.paused!==false); // como estava: pausado volta pausado, contando volta contando do mesmo segundo
     setStarted(true); setFinished(false);
   }catch{}
   // eslint-disable-next-line react-hooks/exhaustive-deps
 },[authChecked,donoOffline]);
 useEffect(()=>{
   try{
     if(started && !finished && sessionQuestions.length
        && sessaoRestauradaRef.current===donoOffline){
       localStorage.setItem(`bancoiq_sessao_questoes_${donoOffline}`, JSON.stringify({
         dono:donoOffline, savedAt:Date.now(), sessionQuestions, index,
         answersMap, attempts, subjectFilter, selected, marcada, cortadas, phase, seconds, paused,
         elapsedSegundos: sessionStartedAt ? Math.max(0,Math.round((Date.now()-sessionStartedAt)/1000)) : 0,
         reviewMode, poolTitle, sessionStartedAt }));
     } else if(sessaoRestauradaRef.current===donoOffline && finished){
       // só apaga ao concluir/encerrar de verdade; nunca por ainda
       // não ter restaurado (era isso que comia a sessão no login)
       localStorage.removeItem(`bancoiq_sessao_questoes_${donoOffline}`);
     }
   }catch{}
 },[started,finished,sessionQuestions,index,answersMap,attempts,subjectFilter,
    selected,marcada,cortadas,phase,seconds,paused,reviewMode,poolTitle,sessionStartedAt,donoOffline]);

 // O cronômetro só corre depois de "Iniciar" e enquanto a questão está aberta.
 // Pausado: o relógio para. Ao chegar em 00:00 a questão NÃO é encerrada:
 // toca um alerta, o quadro do tempo pisca em vermelho e passa a contar o tempo extra.
 const running = view==="resolver" && started && !finished && phase==="answering" && !!q && !paused;
 useEffect(()=>{
   if(!running) return;
   const t = window.setInterval(()=>setSeconds(s=>s-1),1000);
   return ()=>window.clearInterval(t);
 },[running,index]);
 useEffect(()=>{ if(running && seconds===0) beep(); },[running,seconds]);

 const enter = (i:number, list:Question[]) => {
   const t = list[i]; if(!t) return;
   setIndex(i); setReviewMode(false); setPaused(false);
   // Trocar de questão (próxima/anterior/pular) já abre no cabeçalho
   // da questão: sem isso a tela fica embaixo, no fim do comentário
   // anterior, e a pessoa precisa subir para ler o enunciado novo.
   usuarioRolouRef.current = true;
   const subir = () => {
     const cab = document.getElementById("cabecalho-questao");
     const area = document.getElementById("conteudo-app");
     if(cab && area){
       const alvo = area.scrollTop + cab.getBoundingClientRect().top - area.getBoundingClientRect().top - 8;
       area.scrollTo({top:Math.max(0,alvo),behavior:"auto"});
     } else cab?.scrollIntoView({block:"start",behavior:"auto"});
   };
   requestAnimationFrame(()=>requestAnimationFrame(subir));
   window.setTimeout(subir,80);
   if(t.id in answersMap){ setSelected(answersMap[t.id]); setMarcada(null); setPhase("comment"); }
   else { setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false); }
 };
 const goTo = (i:number) => enter(i,activePool);
 const next = () => { if(reviewMode){ endSession(); setView("erros"); return; } if(index < activePool.length-1) goTo(index+1); else { setPartial(false); setSessionElapsed(sessionStartedAt?Math.round((Date.now()-sessionStartedAt)/1000):attempts.reduce((n,a)=>n+a.elapsed,0)); setFinished(true); } };
 const prev = () => { if(index>0) goTo(index-1); };
 // Refazer: reabre a questão atual para responder de novo (a resposta anterior continua no histórico)
 const redo = () => { if(!q) return; setAnswersMap(m=>{ const n={...m}; delete n[q.id]; return n; }); setSelected(null); setMarcada(null); setCortadas(m=>{ const n={...m}; delete n[q.id]; return n; }); setPhase("answering"); setSeconds(LIMIT); setPaused(false); setShowComment(true); };
 useEffect(()=>{ if(fileFilter!=="all" && loaded && !base.some(x=>String(x.source_file_id??"")===fileFilter)) setFileFilter("all"); },[base,fileFilter,loaded]);
 // Acervo -> "Responder este arquivo": prepara a sessão só com as questões dele
 const answerFile = (id:number) => {
   setPoolIds(null); setPoolTitle(""); setPoolAplicaModo(false); setFileFilter(String(id)); setSubjectFilter("all"); setNivelFilter("all");
   setAttempts([]); setAnswersMap({}); setFinished(false); setReviewMode(false);
   setStarted(false); setIndex(0); setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false); setView("resolver");
 };
 const buildSession = (list:Question[]):SessionQ[] => {
   let items = [...list];
   const aplicarModo = !poolIds || poolAplicaModo;
   if(aplicarModo && sessionMode==="erros") items = items.filter(x=>(historyEfetivo?.error_ids??[]).includes(x.id));
   if(aplicarModo && sessionMode==="nao") items = items.filter(x=>!(historyEfetivo?.answered_ids??[]).includes(x.id));
   if(shuffleQuestions) items = shuffled(items);
   if(sessionSize!=="all") items = items.slice(0,Number(sessionSize));
   return items.map(x=>({...x,displayLetters: shuffleAlternatives?shuffled([...letters]):[...letters]}));
 };
 const availableCount = (poolIds && !poolAplicaModo) ? pool.length : sessionMode==="erros" ? pool.filter(x=>(historyEfetivo?.error_ids??[]).includes(x.id)).length : sessionMode==="nao" ? pool.filter(x=>!(historyEfetivo?.answered_ids??[]).includes(x.id)).length : pool.length;
 const startSession = () => { const list = finished && sessionQuestions.length ? sessionQuestions : buildSession(pool); setSessionQuestions(list); setReviewMode(false); setAttempts([]); setAnswersMap({}); setFinished(false); setPartial(false); setIndex(0); setSelected(null); setMarcada(null); setCortadas({}); setPhase("answering"); setSeconds(LIMIT); setPaused(false); setSessionStartedAt(Date.now()); setSessionElapsed(0); setStarted(true); };
 const endSession = () => { setPoolIds(null); setPoolTitle(""); setPoolAplicaModo(false); setReviewMode(false); setStarted(false); setFinished(false); setPartial(false); setConfirmEnd(false); setConfirmVoltar(false); setSessionQuestions([]); setAttempts([]); setAnswersMap({}); setIndex(0); setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false); loadHistory(); };
 const requestEndSession = () => { if(reviewMode){ endSession(); return; }
   if(attempts.length===0){ setConfirmEnd(false); setPartial(true);
     setSessionElapsed(sessionStartedAt?Math.round((Date.now()-sessionStartedAt)/1000):0); setFinished(true); return; }
   setConfirmEnd(true); };
 // Voltar às matérias: sai da sessão e retorna à tela de escolha de
 // disciplina. As respostas já dadas foram registradas ao assinalar, então
 // progresso, estatísticas e revisão espaçada ficam salvos. Os filtros
 // (disciplina, nível, tamanho, modo) não são tocados: a tela de
 // configuração reabre do jeito que estava.
 const naoRespondidas = sessionQuestions.filter(x=>!(x.id in answersMap)).length;
 const voltarMaterias = () => { setConfirmVoltar(false); setConfirmEnd(false); endSession(); setView("resolver"); rolarParaTopo({top:0}); };
 const requestVoltarMaterias = () => { if(reviewMode || naoRespondidas===0){ voltarMaterias(); return; } if(phase==="answering") setPaused(true); setConfirmVoltar(true); };
 const cancelarVoltarMaterias = () => { setConfirmVoltar(false); if(phase==="answering") setPaused(false); };
 const finishPartial = () => { setConfirmEnd(false); setPartial(true); setSessionElapsed(sessionStartedAt?Math.round((Date.now()-sessionStartedAt)/1000):attempts.reduce((n,a)=>n+a.elapsed,0)); setFinished(true); };
 const openQuestion = (id:number) => {
   const i = base.findIndex(x=>x.id===id); if(i<0) return;
   setPoolIds(null); setPoolTitle(""); setPoolAplicaModo(false); setReviewMode(false);
   setSubjectFilter("all"); setFileFilter("all"); setAttempts([]); setAnswersMap({}); setFinished(false); setSessionQuestions(base.map(x=>({...x,displayLetters:[...letters]}))); setSessionStartedAt(Date.now()); setStarted(true); setView("resolver");
   setIndex(i); setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false);
 };
 // Abre direto no gabarito comentado (sem cronômetro, sem registrar tentativa).
 const reviewQuestion = (id:number) => {
   if(!base.some(x=>x.id===id)) return;
   setPoolIds([id]); setPoolTitle("Revisão"); setPoolAplicaModo(false); setSubjectFilter("all"); setAttempts([]); setAnswersMap({[id]:null}); setFinished(false);
   setSessionQuestions(base.filter(x=>x.id===id).map(x=>({...x,displayLetters:[...letters]}))); setReviewMode(true); setStarted(true); setIndex(0); setSelected(null); setMarcada(null); setPhase("comment"); setView("resolver");
 };
 // Prepara uma sessão só com essas questões; o cronômetro só começa no "Iniciar".
 const redoQuestions = (ids:number[], title:string) => {
   setPoolIds(ids); setPoolTitle(title); setPoolAplicaModo(false); setNivelFilter("all"); setOrigemFilter("all"); setSessionSize("all"); setShuffleQuestions(true); setAttempts([]); setAnswersMap({}); setFinished(false); setReviewMode(false);
   setStarted(false); setIndex(0); setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false); setView("resolver");
 };
 const acoesCockpit: AcoesCockpit = {
   onDisciplina: (disciplina)=>{ setAbrirDisciplina({nome:disciplina,nonce:Date.now()}); setView("topicos"); rolarParaTopo({top:0}); },
   onQuestoes: (ids,titulo)=>redoQuestions(ids,titulo),
   onLei: (key,linha)=>{ setAcervoTab("lei"); setAbrirLei({key,linha:linha??null,nonce:Date.now()}); setView("acervo"); rolarParaTopo({top:0}); },
   onQuestao: (id)=>reviewQuestion(id),
   onMapas: ()=>{ setAcervoTab("mapas"); setView("acervo"); rolarParaTopo({top:0}); },
   onTopico: (disciplina,topico)=>{ setAbrirTopico({disciplina,topico,nonce:Date.now()}); setView("topicos"); rolarParaTopo({top:0}); },
 };
 // Provas anteriores -> Resolver: a sessão só traz os ids do filtro, e os
 // controles existentes (tamanho/embaralhar/modo) valem sobre essa seleção.
 const montarSessaoProvas = (ids:number[], title:string) => {
   setPoolIds(ids); setPoolTitle(title); setPoolAplicaModo(true); setNivelFilter("all"); setOrigemFilter("all");
   setAttempts([]); setAnswersMap({}); setFinished(false); setReviewMode(false);
   setStarted(false); setIndex(0); setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false);
   loadHistory(); setView("resolver"); rolarParaTopo({top:0});
 };
 // Clicar na alternativa só marca (dá para grifar palavra sem responder);
 // a resposta só vale no "Confirmar resposta". Tesourinha corta/restaura.
 const marcarAlternativa = (letter:string) => {
   if(phase!=="answering" || !q) return;
   setMarcada(m=>m===letter?null:letter);
 };
 const cortarAlternativa = (letter:string) => {
   if(phase!=="answering" || !q) return;
   setCortadas(m=>{ const atuais=m[q.id]||[];
     return {...m,[q.id]: atuais.includes(letter)?atuais.filter(l=>l!==letter):[...atuais,letter]}; });
   setMarcada(m=>m===letter?null:m);
 };
 const answer = () => {
   const letter = marcada;
   if(phase!=="answering" || !q || !letter) return;
   if((cortadas[q.id]||[]).includes(letter)) return;
   setPaused(false);
   const used = LIMIT-seconds;
   setSelected(letter); setPhase("comment"); setShowComment(true); setAnswersMap(m=>({...m,[q.id]:letter}));
   const ok = !!q.correct_option && letter===(q.correct_option||"").trim().toUpperCase();
   setAttempts(a=>[...a.filter(x=>x.id!==q.id),{id:q.id,correct:ok,subject:q.subject,statement:q.statement,selected:letter,correctOption:q.correct_option,elapsed:Math.max(0,used),fonte:q.fonte,exam_board:q.exam_board,year:q.year,orgao:q.orgao,nivel:q.nivel}]);
   // Dashboard na hora: acerto/erro entra no Confirmar, sem esperar cache/servidor.
   const jaContava = attempts.some(x=>x.id===q.id);
   if(!jaContava){
     setApiStats(st=>st?{...st,attempts:st.attempts+1,correct:st.correct+(ok?1:0),wrong:st.wrong+(ok?0:1),
       by_subject:(()=>{const bs=st.by_subject.map(b=>({...b}));const b=bs.find(b=>b.subject===q.subject);
         if(b){b.total++;if(ok)b.correct++;else b.wrong++;}else bs.push({subject:q.subject,total:1,correct:ok?1:0,wrong:ok?0:1});return bs;})()}:st);
     setHistory(h=>h?{answered_ids:h.answered_ids.includes(q.id)?h.answered_ids:[...h.answered_ids,q.id],
       error_ids:ok?h.error_ids.filter(id=>id!==q.id):(h.error_ids.includes(q.id)?h.error_ids:[...h.error_ids,q.id])}:h);
   }
   setRevisaoMsg("");
   if(!isDemo){
     const itemFila: RespostaFila = { client_id:novoClientId(), dono:donoOffline, question_id:q.id,
       selected_option:letter, elapsed_seconds:Math.max(0,used), timed_out:false,
       respondido_em:new Date().toISOString(), estado:"pendente" };
     const guardarNaFila = async () => {
       await enfileirarResposta(itemFila);
       setFilaOffline(await listarFila(donoOffline));
       setRevisaoMsg("Offline — resposta guardada neste aparelho e será sincronizada quando a internet voltar.");
     };
     if(usandoOffline || !navigator.onLine){ guardarNaFila().catch(()=>{}); }
     else fetch(comAluno(`${API}/attempts`),{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},
       body:JSON.stringify({question_id:q.id,selected_option:letter,elapsed_seconds:used,client_id:itemFila.client_id,respondido_em:itemFila.respondido_em})})
       .then(async r=>{ if(!r.ok) throw new Error(`HTTP ${r.status}`);
         const d=await r.json().catch(()=>null); if(d?.revisao?.mensagem) setRevisaoMsg(d.revisao.mensagem); loadStats(true);loadHistory(true); })
       .catch(()=>{ guardarNaFila().catch(()=>{}); }); // caiu a rede: fila, sem perder a resposta
   }
   // Sem troca automática: comentário nasce embaixo das alternativas,
   // que continuam visíveis; quem rola/fecha é o usuário (item 10)
 };


 // ------------------------------------------------------------ conta e tema
 const mudarTema = (pref:Tema) => {
   setTemaState(pref); aplicarTema(pref);
   if(authToken) fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({tema:pref})}).catch(()=>{});
 };
 /* Sessão de questões/histórico em memória são do dono anterior:
    não atravessam login/logout (F-G18). A salva de cada dono fica
    na chave dele e a restauração por dono traz a certa. */
 const limparSessaoQuestoesMemoria = () => {
   setSessionQuestions([]); setAttempts([]); setAnswersMap({}); setHistory(null);
   setStarted(false); setFinished(false); setIndex(0); setSelected(null);
   setMarcada(null); setCortadas({}); setPhase("answering"); setClaimCount(null);
 };
 const depoisDeEntrar = (token:string, u:Usuario, contaNova=false) => {
   try{ localStorage.setItem("bancoiq_token", token); localStorage.setItem("bancoiq_usuario", JSON.stringify(u)); }catch{}
   limparSessaoQuestoesMemoria();
   setAuthToken(token); setUsuario(u); setAuthModal(false); setAuthSenha(""); setAuthErro(""); setMostrarLanding(false);
   if(contaNova){ setConcurso(null); setConcursoResolvidoPara(null); setConcursoForm({nome:"",cargo:"",banca:"",dataProva:"",materias:"",horasDia:""}); }
   const voltaTela = telaGuardada(); if(voltaTela) setView(voltaTela);
   try{ localStorage.removeItem("bancoiq_visitante"); }catch{}
   if(u.tema==="claro"||u.tema==="escuro"||u.tema==="automatico"){ setTemaState(u.tema); aplicarTema(u.tema); }
   // Login liberado na hora: a checagem de progresso/mapas de visitante
   // roda depois, em segundo plano, sem segurar a tela.
   if(contaNova) return; // conta nova começa zerada: nada do aparelho entra sem ele pedir depois
   void (async()=>{ try{
     const [r, rm] = await Promise.all([
       fetch(comAluno(`${API}/stats`)), // sem token: progresso local
       fetch(comAluno(`${API}/mapas`)), // sem token: mapas locais
     ]);
     let respostas = 0, mapasLocais = 0;
     if(r.ok){ const st = await r.json(); respostas = st.attempts||0; }
     if(rm.ok){ const lista = await rm.json(); mapasLocais = Array.isArray(lista) ? lista.length : 0; }
     if(tokenGuardado()!==token) return; // trocou de conta no caminho
     if(respostas>0 || mapasLocais>0){ setClaimCount(respostas); setClaimMapas(mapasLocais); }
   }catch{} })();
 };
 const entrarComGoogle = () => {
   if(!GOOGLE_ATIVO){ setAuthErro("Login com Google ainda não ativado. Use e-mail e senha por enquanto."); return; }
   // S-293: o Supabase ignora redirect_to fora da allowlist e cai no
   // Site URL (padrao localhost:3000 — foi o erro no celular do Jon).
   // Volta canonica unica de producao: uma entrada so na allowlist
   // (https://bancoiq.vercel.app/**) e preview/custom nao gera redirect
   // fora da lista. Dev local mantem a propria origem.
   const ehLocal = /^(localhost|127\.0\.0\.1)$/.test(window.location.hostname);
   const volta = ehLocal ? window.location.origin + window.location.pathname : "https://bancoiq.vercel.app/";
   window.location.href = `${SUPABASE_URL}/auth/v1/authorize?provider=google&redirect_to=${encodeURIComponent(volta)}`;
 };
 // Retorno do Google (Supabase): access_token vem no hash da URL.
 useEffect(()=>{
   const hash = window.location.hash || "";
   if(!/[#&](access_token|error)=/.test(hash)) return;
   const params = new URLSearchParams(hash.replace(/^#/, ""));
   const sbToken = params.get("access_token") || "";
   window.history.replaceState(null, "", window.location.pathname + window.location.search);
   if(!sbToken){
     // S-294: retorno com erro do Supabase nao volta mudo pra home.
     // S-295: descricao vem duplamente codificada (%3A/%2F) e pode trazer
     // pedaco do codigo; decodifica com seguranca e traduz o erro conhecido.
     let desc = (params.get("error_description") || "").replace(/\+/g, " ").trim();
     for(let i=0;i<2;i++){ try{ const n = decodeURIComponent(desc); if(n===desc) break; desc = n; }catch{ break; } }
     setAuthMode("entrar"); setAuthModal(true);
     if(desc.includes("Unable to exchange external code"))
       setAuthErro("Não foi possível entrar com o Google: o servidor não conseguiu confirmar com o Google. Confira se o Client ID e o Client Secret do provedor Google no Supabase são os mesmos do Google Cloud, ou entre com e-mail e senha.");
     else setAuthErro(desc ? `Não foi possível entrar com o Google: ${desc}` : "Não foi possível entrar com o Google. Tente de novo ou entre com e-mail e senha.");
     return;
   }
   (async()=>{
     try{
       const r = await fetch(`${API}/auth/supabase-google`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({access_token:sbToken})});
       const data = await r.json().catch(()=>({}));
       if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível entrar com o Google."));
       depoisDeEntrar(data.token, data.usuario, false);
     }catch(e){ setAuthMode("entrar"); setAuthModal(true);
       const msg = e instanceof Error ? e.message : "Não foi possível entrar com o Google. Tente e-mail e senha.";
       // P0.1: conta com senha e e-mail não verificado pede a senha atual 1x.
       if(msg.startsWith("VINCULAR:")){ setGoogleVinculo(sbToken); setAuthErro(msg.replace(/^VINCULAR:\s*/,"")); }
       else setAuthErro(msg); }
   })();
   // eslint-disable-next-line react-hooks/exhaustive-deps
 },[]);
 const vincularGoogle = async () => {
   if(authBusy || !googleVinculo) return;
   setAuthBusy(true); setAuthErro("");
   try{
     const r = await fetch(`${API}/auth/supabase-google`,{method:"POST",headers:{"Content-Type":"application/json"},
       body:JSON.stringify({access_token:googleVinculo,senha_atual:authSenha})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível vincular. Confira a senha atual.").replace(/^VINCULAR:\s*/,""));
     setGoogleVinculo("");
     depoisDeEntrar(data.token, data.usuario, false);
   }catch(e){ setAuthErro(e instanceof Error ? e.message : "Não foi possível vincular. Confira a senha atual."); }
   finally{ setAuthBusy(false); }
 };
 const enviarAuth = async () => {
   if(authBusy) return;
   setAuthErro("");
   if(authMode==="criar" && authSenha.length<8){ setAuthErro("A senha precisa ter pelo menos 8 caracteres."); return; }
   if(authMode==="criar" && !aceitouTermos){ setAuthErro("Para criar a conta, aceite os Termos de uso e a Privacidade."); return; }
   setAuthBusy(true); setAuthSegundos(0);
   const inicio = Date.now();
   const relogio = window.setInterval(()=>setAuthSegundos(Math.floor((Date.now()-inicio)/1000)),500);
   const tentar = async () => {
     const ctrl = new AbortController();
     const limite = window.setTimeout(()=>ctrl.abort(), 90000); // cobre o cold start
     try{
       const r = await fetch(`${API}/auth/${authMode==="criar"?"registrar":"entrar"}`,{method:"POST",headers:{"Content-Type":"application/json"},signal:ctrl.signal,
         body:JSON.stringify(authMode==="criar"?{email:authEmail,senha:authSenha,nome:authNome}:{email:authEmail,senha:authSenha})});
       const data = await r.json().catch(()=>({}));
       if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível continuar. Tente de novo."));
       return data;
     }finally{ window.clearTimeout(limite); }
   };
   try{
     let data;
     try{ data = await tentar(); }
     catch(e){
       // Rede caiu ou servidor ainda acordando: no "entrar" (idempotente)
       // tenta mais uma vez depois de aquecer. No "criar conta" nao repete,
       // para nao duplicar cadastro se a 1a resposta se perdeu.
       const rede = e instanceof TypeError || (e instanceof Error && e.name==="AbortError");
       if(!rede || authMode!=="entrar") throw e;
       await aquecerBackend(true);
       data = await tentar();
     }
     depoisDeEntrar(data.token, data.usuario, authMode==="criar");
   }catch(e){
     const rede = e instanceof TypeError || (e instanceof Error && e.name==="AbortError");
     setAuthErro(rede ? "O servidor não respondeu (o plano gratuito demora a acordar). Espere alguns segundos e toque em Entrar de novo — sua senha não foi alterada." : (e instanceof Error ? e.message : "Falha ao entrar."));
   }
   finally{ window.clearInterval(relogio); setAuthBusy(false); setAuthSegundos(0); }
 };

 const pedirRecuperacao = async () => {
   if(recuperando) return;
   if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(authEmail.trim())){ setRecuperacaoMsg("Informe o e-mail da conta para pedir a recuperação."); return; }
   setRecuperando(true); setRecuperacaoMsg("");
   try{
     const r = await fetch(`${API}/auth/recuperar-senha`,{method:"POST",headers:{"Content-Type":"application/json"},
       body:JSON.stringify({email:authEmail.trim()})});
     const data = await r.json().catch(()=>({}));
     if(r.ok) setRecuperacaoMsg(data.message || "Se este e-mail tiver conta, você receberá as instruções de recuperação.");
     else if(r.status===404 || r.status===405 || r.status===501)
       setRecuperacaoMsg("A recuperação de senha por e-mail ainda não está ativa nesta versão. Guarde bem a senha; se já entrou neste aparelho, a sessão continua salva aqui.");
     else setRecuperacaoMsg(data.detail || "Não foi possível pedir a recuperação agora. Tente de novo em instantes.");
   }catch{ setRecuperacaoMsg("Sem conexão com o servidor agora. Tente de novo em instantes."); }
   finally{ setRecuperando(false); }
 };
 const sair = async () => {
   try{ await fetch(`${API}/auth/sair`,{method:"POST",headers:authHeaders()}); }catch{}
   try{ localStorage.removeItem("bancoiq_token"); localStorage.removeItem("bancoiq_usuario"); localStorage.removeItem("bancoiq_visitante");
     if(usuario?.id) localStorage.removeItem(chaveUltimaTela(`user:${usuario.id}`)); }catch{} // sessão/aba ficam guardadas por dono, sem vazar p/ próxima conta
   limparSessaoQuestoesMemoria();
   setAuthToken(""); setUsuario(null); setAuthModal(false); setClaimCount(null); setConcurso(null); setConcursoResolvidoPara(null); onboardingAbertoRef.current=false; setConcursoAberto(false);
   setApiQuestions([]); setSources([]); setApiStats(null); setBancoStatus(null); setView("painel");
   setMostrarLanding(true); rolarParaTopo({top:0});
 };
 const residuoVisitante = () => {
   // Dado antigo de visitante NESTE aparelho (teste ou uso anterior):
   // respostas no servidor sob o id local + chaves locais do visitante.
   let respostas = Math.max(apiStats?.attempts ?? 0, history?.answered_ids?.length ?? 0);
   let local = false;
   try{ for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i)||"";
     if(/_aluno:|_visitante($|_)|bancoiq_topicos_custom_visitante/.test(k)
        && !/bancoiq_(token|usuario|visitante)$/.test(k)
        && !/^bancoiq_(tema|aparencia|sidebar_recolhida|lei_zoom)_/.test(k)){
       const v=localStorage.getItem(k)||"";
       if(v && v!=="[]" && v!=="{}" && v!=="0") local=true; } } }catch{}
   return { tem: respostas>0 || local, respostas };
 };
 const entrarComoVisitante = () => {
   // Visitante novo não herda resíduo em silêncio: se este aparelho já
   // tem dados de visitante, a pessoa escolhe começar zerada ou
   // continuar com os dados deste aparelho (rotulados como tais).
   try{ if(!usuario && !authToken && localStorage.getItem("bancoiq_visitante")!=="1"){
     const r = residuoVisitante();
     if(r.tem){ setVisitanteEscolha({respostas:r.respostas}); return; } } }catch{}
   try{ localStorage.setItem("bancoiq_visitante","1"); }catch{}
   setVisitanteEscolha(null); setAuthModal(false); setMostrarLanding(false);
 };
 const continuarComDadosDoAparelho = () => {
   try{ localStorage.setItem("bancoiq_visitante","1"); }catch{}
   setVisitanteEscolha(null); setAuthModal(false); setMostrarLanding(false);
 };
 const comecarVisitanteZerado = () => {
   // Novo id de visitante = progresso zerado de verdade. NADA é
   // apagado: o dado antigo fica no servidor sob o id anterior e as
   // chaves locais são guardadas com outro prefixo (recuperáveis),
   // só deixam de ser carregadas. Conta (user:) não é tocada.
   try{
     const carimbo = Date.now();
     const chaves:string[] = [];
     for(let i=0;i<localStorage.length;i++){ const k=localStorage.key(i)||"";
       if(/_aluno:|_visitante($|_)|bancoiq_topicos_custom_visitante/.test(k)
          && k!=="bancoiq_visitante") chaves.push(k); }
     chaves.forEach(k=>{ const v=localStorage.getItem(k);
       if(v!==null){ localStorage.setItem(`bancoiq_residuo_guardado_${carimbo}_${k}`, v);
         localStorage.removeItem(k); } });
     const novo = (crypto as any).randomUUID ? crypto.randomUUID().replace(/-/g,"")
       : Math.random().toString(36).slice(2)+Date.now().toString(36);
     localStorage.setItem("bancoiq_aluno", novo);
     localStorage.setItem("bancoiq_visitante","1");
   }catch{}
   // Sem trocar o hash, o reload caia em #/inicio e a landing
   // voltava (parecia que o clique nao fez nada) — ciclo 27.
   try{ window.history.replaceState(null,"","#/hoje"); }catch{}
   window.location.reload();
 };
 const trazerProgresso = async () => {
   try{
     const r = await fetch(`${API}/auth/reivindicar`,{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({aluno:alunoId()})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível trazer o progresso."));
     setClaimMsg(data.message || "Progresso trazido para a sua conta.");
   }catch(e){ setClaimMsg(e instanceof Error ? e.message : "Não foi possível trazer o progresso."); }
   setClaimCount(null); loadStats(); loadHistory();
 };
 const abrirConta = (mode:"entrar"|"criar") => { const ativo=document.activeElement; retornoFocoContaRef.current=ativo instanceof HTMLElement && ativo!==document.body ? ativo : null; setAuthMode(mode); setAuthErro(""); setContaMsg(""); setContaSecao("perfil"); setNomeConta(usuario?.nome||""); setAuthModal(true); aquecerBackend(); loadStats(); };
 const abrirConfiguracoes = () => { abrirConta("entrar"); setContaSecao("configuracoes"); };
 const salvarNomeConta = async () => {
   if(!authToken || salvandoNome) return;
   setSalvandoNome(true); setContaMsg("");
   try{
     const r = await fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({nome:nomeConta.trim()})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível salvar o nome."));
     setUsuario(data);
     try{ localStorage.setItem("bancoiq_usuario", JSON.stringify(data)); }catch{}
     setContaMsg("Nome atualizado.");
   }catch(e){ setContaMsg(e instanceof TypeError ? "Sem conexão com o servidor. Tente novamente." : (e instanceof Error ? e.message : "Não foi possível salvar o nome.")); }
   finally{ setSalvandoNome(false); }
 };
 const inicialConta = (usuario?.nome || usuario?.email || "B").trim().charAt(0).toUpperCase();
 const [enviandoFoto,setEnviandoFoto] = useState(false);
 const salvarFotoConta = async (foto:string) => {
   if(!authToken || enviandoFoto) return;
   setEnviandoFoto(true); setContaMsg("");
   try{
     const r = await fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({foto})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(mensagemErro(data.detail, "Não foi possível salvar a foto."));
     setUsuario(data);
     try{ localStorage.setItem("bancoiq_usuario", JSON.stringify(data)); }catch{}
     setContaMsg(foto ? "Foto de perfil atualizada." : "Foto removida.");
   }catch(e){ setContaMsg(e instanceof TypeError ? "Sem conexão com o servidor. A foto não foi salva." : (e instanceof Error ? e.message : "Não foi possível salvar a foto.")); }
   finally{ setEnviandoFoto(false); }
 };
 // Recorte quadrado central + redimensiona para 256x256 JPEG no navegador:
 // a foto salva na conta fica leve (dezenas de KB) e aparece em qualquer aparelho.
 const escolherFoto = (arquivo:File|undefined) => {
   if(!arquivo) return;
   if(!arquivo.type.startsWith("image/")){ setContaMsg("Escolha um arquivo de imagem."); return; }
   if(arquivo.size > 15*1024*1024){ setContaMsg("Imagem muito grande (limite de 15 MB). Escolha outra foto."); return; }
   const url = URL.createObjectURL(arquivo);
   const img = new Image();
   img.onload = () => {
     try{
       const lado = Math.min(img.naturalWidth, img.naturalHeight);
       const canvas = document.createElement("canvas");
       canvas.width = 256; canvas.height = 256;
       const ctx = canvas.getContext("2d");
       if(!ctx) throw new Error("canvas");
       ctx.drawImage(img, (img.naturalWidth-lado)/2, (img.naturalHeight-lado)/2, lado, lado, 0, 0, 256, 256);
       void salvarFotoConta(canvas.toDataURL("image/jpeg", 0.85));
     }catch{ setContaMsg("Não foi possível ler esta imagem. Tente outra foto."); }
     finally{ URL.revokeObjectURL(url); }
   };
   img.onerror = () => { URL.revokeObjectURL(url); setContaMsg("Não foi possível ler esta imagem. Tente outra foto."); };
   img.src = url;
 };
 const contaSemEdital = !!usuario && concursoResolvidoPara===usuario.id && !concursoValido(concurso);
 const disciplinaDoDia = contaSemEdital ? "" : ((concurso?.preset==="dpe-pb" ? proximoBloco?.disciplina : "") || materiaDoDiaGenerica(concurso) || "");
 const temaLabel = tema==="claro" ? "Claro" : tema==="escuro" ? "Escuro" : "Automático";
 const temaIcon = tema==="claro" ? <Sun size={18}/> : tema==="escuro" ? <Moon size={18}/> : <Monitor size={18}/>;
 const proximoTema:Tema = tema==="claro" ? "escuro" : tema==="escuro" ? "automatico" : "claro";
 const temaSelector = <div className="grid grid-cols-3 gap-2" role="group" aria-label="Tema">
   {([["claro","Claro",Sun],["escuro","Escuro",Moon],["automatico","Automático",Monitor]] as const).map(([id,label,Icon])=>
     <button key={id} onClick={()=>mudarTema(id)} aria-pressed={tema===id} className={`flex min-h-[44px] min-w-0 flex-wrap items-center justify-center gap-x-1.5 gap-y-0.5 rounded-xl border px-1.5 py-2 text-xs font-semibold leading-tight sm:text-xs ${tema===id?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}><Icon size={15} className="shrink-0"/><span className="min-w-0 break-words text-center">{label}</span></button>)}
 </div>;

 const baixarPacoteOffline = async (disciplina:string, nivel:string) => {
   if(baixandoPacote) return;
   setBaixandoPacote(true); setOfflineMsg("");
   try{
     const params = new URLSearchParams();
     if(disciplina) params.set("disciplina", disciplina);
     if(nivel) params.set("nivel", nivel);
     params.set("aluno", alunoId()); if(presetAtual) params.set("preset",presetAtual); const r = await fetch(`${API}/offline/pacote?${params.toString()}`,{headers:authHeaders()});
     const dados = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(mensagemErro(dados.detail, "Não consegui baixar o pacote agora."));
     if(!dados.questoes?.length) throw new Error("Nenhuma questão com gabarito neste filtro para baixar.");
     await salvarPacote({ dono:donoOffline, disciplina:dados.disciplina||"", nivel:dados.nivel||"",
       total:dados.total, tamanhoBytes:dados.tamanho_bytes, baixadoEm:dados.baixado_em, questoes:dados.questoes });
     await recarregarOffline();
     setOfflineMsg(`Pacote baixado: ${plural(dados.total,"questão","questões")} neste aparelho, com gabarito comentado. Você pode estudar sem internet; as respostas serão sincronizadas quando a conexão voltar.`);
   }catch(e){
     setOfflineMsg(e instanceof TypeError
       ? "Sem conexão com o servidor para baixar o pacote. Conecte e tente de novo."
       : (e instanceof Error ? e.message : "Falha ao baixar o pacote."));
   }finally{ setBaixandoPacote(false); }
 };
 const apagarPacoteOffline = async () => {
   await apagarPacote(donoOffline);
   setPacote(null); setUsandoOffline(false);
   setOfflineMsg("Pacote apagado deste aparelho. Respostas pendentes continuam guardadas e sincronizam quando houver internet.");
 };
 const limparProgresso = async () => {
   setConfirmClear(false);
   try{ const r=await fetch(comAluno(`${API}/attempts`),{method:"DELETE",headers:authHeaders()}); if(!r.ok) throw new Error(); }catch{ setSessaoMsg("Não foi possível limpar agora. Tente de novo em 1 minuto."); return; }
   await removerDaFila(filaOffline.map(f=>f.client_id)); setFilaOffline([]);
   endSession(); setHistory({answered_ids:[],error_ids:[]}); await loadStats();
 };
 const errMsg = (e:unknown) => e instanceof TypeError ? "Não consegui falar com o servidor agora. Ele pode estar acordando: espere 1 minuto e tente de novo — nada foi perdido." : (e instanceof Error ? e.message : "Falha na operação.");
 const upload = async () => {
   if(!files.length || uploading) return;
   const extensoesOk = /\.(pdf|doc|docx|odt|rtf|txt|md|csv|html|htm|png|jpg|jpeg|webp|heic|heif|tif|tiff|bmp|gif)$/i;
   const invalido = files.find(f=>!extensoesOk.test(f.name) && !f.type.startsWith("image/"));
   if(invalido){ setUploadMessage(`Formato não aceito: ${nomeAmigavel(invalido.name)}. Envie PDF, Word, ODT, RTF, TXT, planilha CSV, HTML ou foto da questão.`); return; }
   const grande = files.find(f=>f.size>40*1024*1024);
   if(grande){ setUploadMessage(`Arquivo grande demais: ${nomeAmigavel(grande.name)} tem ${(grande.size/1024/1024).toFixed(1).replace(".",",")} MB. O limite é 40 MB por arquivo.`); return; }
   if(impAno.trim() && !/^(19|20)\d{2}$/.test(impAno.trim())){ setUploadMessage("Confira o ano da prova: use 4 dígitos, por exemplo 2023, ou deixe em branco."); return; }
   setUploading(true); setUploadMessage(""); setUploadResults([]); setLastImport(null);
   // questões primeiro, "_gabarito" depois (o servidor aceita qualquer ordem, mas assim a mensagem fica mais clara)
   const isKey = (n:string) => /(^|[\s_\-])(gabaritos?|respostas?)([\s_\-.]|$)/i.test(n);
   const ordered = [...files].sort((a,b)=>Number(isKey(a.name))-Number(isKey(b.name)));
   const results:any[] = [];
   try {
     setUploadMessage("Acordando o servidor… pode levar cerca de 1 minuto.");
     await fetch(`${API}/health`);
     for (const f of ordered) {
       setUploadMessage(`Enviando e lendo questões de ${nomeAmigavel(f.name)}…`);
       const data = new FormData(); data.append("file",f);
       if(!isKey(f.name)){ // metadados de prova (opcionais) etiquetam as questões do arquivo
         if(impBanca.trim()) data.append("banca",impBanca.trim());
         if(impAno.trim()) data.append("ano",impAno.trim());
         if(impOrgao.trim()) data.append("orgao",impOrgao.trim());
         if(impCargo.trim()) data.append("cargo",impCargo.trim());
         if(impNivel) data.append("nivel",impNivel);
         if(impTipo){ data.append("fonte",impTipo); data.append("prova_oficial",impTipo==="oficial"?"true":"false"); }
       }
       const r = await fetch(comAluno(`${API}/imports`),{method:"POST",body:data,headers:authHeaders()});
       const result = await r.json();
       if(!r.ok) throw new Error(`${f.name}: ${mensagemErro(result.detail, "Falha no envio")}`);
       results.push({...result, sent_name:f.name});
       setLastImport(result);
     }
     // Enviou (ou já constava): limpa a seleção para não parecer que ainda falta enviar.
     setFiles([]); setUploadResults(results); setUploadMessage("");
     setImpTipo(""); setImpNivel(""); setImpBanca(""); setImpAno(""); setImpOrgao(""); setImpCargo("");
     await loadQuestions(); await loadSources();
   } catch(e) {
     // O que já entrou sai da seleção; o que falhou continua selecionado para tentar de novo.
     const done = new Set(results.map(r=>r.sent_name));
     setFiles(prev=>prev.filter(f=>!done.has(f.name)));
     setUploadResults(results);
     setUploadMessage(errMsg(e));
     loadSources();
   }
   finally { setUploading(false); }
 };
 const reparse = async (id:number) => {
   setBusyId(id); setUploadMessage("");
   try {
     const r = await fetch(comAluno(`${API}/imports/${id}/parse`),{method:"POST",headers:authHeaders()});
     const result = await r.json();
     if(!r.ok) throw new Error(mensagemErro(result.detail, "Falha ao reprocessar"));
     setUploadMessage(result.message);
     await loadQuestions(); await loadSources();
   } catch(e) { setUploadMessage(errMsg(e)); }
   finally { setBusyId(null); }
 };

 const removeSource = async (id:number, kind:"file"|"noanswer") => {
   setBusyId(id); setUploadMessage(""); setConfirmDel(null);
   try {
     const r = await fetch(comAluno(`${API}/imports/${id}${kind==="noanswer"?"/sem-gabarito":""}`),{method:"DELETE",headers:authHeaders()});
     const result = await r.json();
     if(!r.ok) throw new Error(mensagemErro(result.detail, "Falha ao excluir"));
     setUploadMessage(result.message);
     await loadQuestions(); await loadSources();
   } catch(e) { setUploadMessage(errMsg(e)); }
   finally { setBusyId(null); }
 };

 const session = useMemo(()=>({total:attempts.length,correct:attempts.filter(a=>a.correct).length}),[attempts]);
 const optionsByLetter: Record<string,string> = q ? {A:q.option_a,B:q.option_b,C:q.option_c,D:q.option_d,E:q.option_e} : {};
 const displayLetters = q?.displayLetters ?? [...letters];
 /* Bussola S-109: atalhos A-E/certo-errado/Enter/proxima na questao.
    Letra so marca; responder segue no Confirmar. */
 useAtalhosQuestao({
   ativo: view==="resolver" && started && !finished && !!q,
   letras: displayLetters.filter(l=>optionsByLetter[l]), textos: optionsByLetter,
   onMarcar: marcarAlternativa, podeMarcar: phase==="answering" && !reviewMode,
   podeConfirmar: phase==="answering" && !reviewMode && !!marcada, onConfirmar: answer,
   podeProxima: phase==="comment", onProxima: next, onAnterior: prev });
 const abs = Math.abs(seconds);
 const mmss = `${seconds<0?"+":""}${String(Math.floor(abs/60)).padStart(2,"0")}:${String(abs%60).padStart(2,"0")}`;
 const overtime = seconds<=0 && phase==="answering";
 const card = "min-w-0 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:p-5";
 const bySubject = useMemo(()=>{ const m:Record<string,number>={}; base.forEach(x=>{m[x.subject]=(m[x.subject]||0)+1}); return Object.entries(m).sort((a,b)=>b[1]-a[1]); },[base]);

 const offlineCard = <OfflineCard online={online} usandoOffline={usandoOffline} pacote={pacote}
   pendentes={pendentesOffline} recusadas={recusadasOffline} sincronizando={sincronizando}
   baixando={baixandoPacote} mensagem={offlineMsg} disciplinas={EDITAL.filter(d=>d!=="A classificar")}
   questoesOnline={apiQuestions} onBaixar={baixarPacoteOffline} onApagar={apagarPacoteOffline}
   onSincronizar={sincronizarOffline}
   onUsarOffline={(usar)=>{ setUsandoOffline(usar); setPoolIds(null); setPoolTitle(""); setSubjectFilter("all"); setFileFilter("all"); endSession(); setView("resolver"); }} />;
 const bancoZerado = bancoStatus ? !bancoStatus.base_ativada : loaded && apiQuestions.length===0;
 const demoBanner = bancoZerado && <div className="flex min-w-0 flex-col gap-3 rounded-2xl border border-violet-200 bg-blue-50 p-4 sm:flex-row sm:flex-wrap sm:items-center sm:justify-between">
   <div className="min-w-0 w-full max-w-xl"><div className="flex items-center gap-2 font-bold text-blue-900"><Database size={18}/> Seu banco de questões está zerado</div>
   <p className="mt-1 text-sm leading-6 text-blue-900/80">Como deve ser numa conta nova: nada de outra pessoa aqui dentro. Cadastre suas próprias questões importando o seu material.</p></div>
   <div className="grid w-full min-w-0 grid-cols-1 gap-2 min-[430px]:grid-cols-2 sm:w-auto sm:min-w-[22rem]">
      <button onClick={()=>setView("importar")} className="min-h-[44px] w-full min-w-0 whitespace-normal break-words rounded-xl border border-blue-300 bg-white px-3 py-2.5 text-center text-sm font-semibold leading-5 text-blue-900 hover:bg-blue-50">Importar meu material</button>
   </div></div>;

 const demoBannerCompacto = bancoZerado && <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-violet-200 bg-blue-50 px-3 py-2 text-sm text-blue-900">
   <span className="flex min-w-0 flex-1 basis-56 items-center gap-2"><Database size={16} className="shrink-0"/><span className="min-w-0"><b>Banco zerado.</b> Importe seu material para cadastrar suas questões.</span></span>
   <button onClick={()=>setView("importar")} className="min-h-[44px] shrink-0 rounded-lg bg-blue-600 px-3 py-2 text-sm font-bold text-white hover:bg-blue-700">Importar</button>
 </div>;
 const propsEdital = { api:API, logado:!!usuario, concurso, carregando:!authChecked || (!!usuario && concursoResolvidoPara!==usuario.id), authHeaders:()=>authHeaders(),
   onSalvar:(c:Concurso)=>salvarConcurso(c,true), onManual:abrirConcurso,
   irImportar:()=>{setView("importar"); rolarParaTopo({top:0});} };
 const uploadCard = <div className={card}>
  <div className="flex items-center gap-2 font-bold"><FileUp size={18} className="text-blue-600"/> Adicionar ao meu banco</div>
  <p className="mt-2 text-sm leading-6 text-slate-500">PDF, Word ou foto, até 40 MB. Sem gabarito, fica na Curadoria.</p>
  <p className="mt-1.5 text-xs leading-5 text-slate-500">Privacidade: o arquivo e as questões extraídas ficam só no seu banco pessoal{usuario?".":" de visitante, vinculado a este navegador."} Trechos do arquivo podem ser lidos por IA só para extrair as questões — não envie documento pessoal ou sigiloso.</p>
  {importStatus && <p className={`mt-3 rounded-lg p-3 text-xs leading-5 ${importStatus.ai_available?"bg-emerald-50 text-emerald-900":"bg-amber-50 text-amber-900"}`}>{importStatus.message}</p>}
  {rascunhoImportar && <div role="status" className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-blue-200 bg-blue-50 p-3 text-sm leading-6 text-blue-900"><span><b>Rascunho restaurado:</b> a etiqueta abaixo veio de uma importação anterior neste aparelho. Confira antes de enviar.</span><button type="button" onClick={limparEtiquetaImportar} className="min-h-[44px] shrink-0 rounded-full border border-blue-300 bg-white px-4 py-2 text-sm font-bold text-blue-900">Limpar rascunho</button></div>}
  <label role="button" tabIndex={uploading?-1:0} aria-label="Selecionar arquivos para importar" aria-disabled={uploading||undefined} onKeyDown={e=>{if(!uploading&&(e.key==="Enter"||e.key===" ")){e.preventDefault();document.getElementById("import-file-input")?.click();}}} className={`mt-4 block rounded-xl border-2 border-dashed border-slate-300 p-4 text-center focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 ${uploading?"pointer-events-none opacity-50":"cursor-pointer hover:border-blue-400"}`}><FileUp className="mx-auto text-slate-400"/><span className="mt-2 block text-sm font-semibold text-slate-700">{files.length>1?plural(files.length,"arquivo selecionado","arquivos selecionados"):(file?nomeAmigavel(file.name):"Selecionar arquivos")}</span><span className="mt-1 block text-xs leading-5 text-slate-500">PDF, Word ou foto · até 40 MB. Gabarito separado: envie junto.</span>{files.length>0&&<span className="mt-2 block break-words text-xs text-slate-500" title={files.map(f=>f.name).join(", ")}>{files.map(f=>nomeAmigavel(f.name)).join(" · ")}</span>}<input id="import-file-input" type="file" accept=".pdf,.doc,.docx,.odt,.rtf,.txt,.md,.csv,.html,.htm,.png,.jpg,.jpeg,.webp,.heic,.heif,.tif,.tiff,.bmp,.gif,image/*" className="hidden" multiple disabled={uploading} onChange={e=>{setFiles(Array.from(e.target.files||[])); e.target.value=""; setUploadResults([]); setLastImport(null); setUploadMessage("");}}/></label>
  <details open={rascunhoImportar||undefined} className="mt-4 border-t border-slate-200 pt-2">
   <summary className="flex min-h-[44px] cursor-pointer items-center text-sm font-bold text-slate-800">Etiqueta do material <span className="ml-1 font-normal text-slate-500">(opcional)</span></summary>
   <div className="mt-3 grid grid-cols-2 gap-2" role="group" aria-label="Tipo de material">
    {([["","Não informar"],["oficial","Prova oficial"],["inedita","Questões inéditas"],["material","Meu material"]] as const).map(([v,label])=>
     <button key={v||"nao"} type="button" onClick={()=>setImpTipo(v)} aria-pressed={impTipo===v} className={`min-h-[44px] rounded-xl border px-2 py-2 text-sm font-semibold ${impTipo===v?"border-blue-600 bg-blue-600 text-white":"border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>{label}</button>)}
   </div>
   <div className="mt-3 text-sm font-medium text-slate-700">Nível das questões</div>
   <div className="mt-1 grid grid-cols-3 gap-2" role="group" aria-label="Nível das questões">
    {([["","Não informar"],["medio","Médio"],["superior","Superior"]] as const).map(([v,label])=>
     <button key={v||"nao"} type="button" onClick={()=>setImpNivel(v)} aria-pressed={impNivel===v} className={`min-h-[44px] rounded-xl border px-2 py-2 text-sm font-semibold ${impNivel===v?"border-blue-600 bg-blue-600 text-white":"border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>{label}</button>)}
   </div>
   <div className="mt-3 grid grid-cols-2 gap-3">
    <label className="block text-sm font-medium text-slate-700">Banca<input type="text" value={impBanca} onChange={e=>setImpBanca(e.target.value)} placeholder="Banca do edital" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Ano da prova<input type="number" inputMode="numeric" min={1900} max={2100} value={impAno} onChange={e=>setImpAno(e.target.value)} placeholder="Ano" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Órgão<input type="text" value={impOrgao} onChange={e=>setImpOrgao(e.target.value)} placeholder="Órgão" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Cargo<input type="text" value={impCargo} onChange={e=>setImpCargo(e.target.value)} placeholder="Cargo" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
   </div>
   <p className="mt-2 text-xs leading-5 text-slate-500">Duplicado não entra de novo.</p>
  </details>
  <div>
  <button disabled={!file||uploading} onClick={upload} className="mt-3 min-h-[44px] w-full rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">{uploading?"Enviando e lendo questões… (pode levar alguns minutos)":"Enviar para meu banco"}</button>
  </div>
  {lastImport && <div className="mt-3 grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.questions_read??0}</div><div className="text-[11px] text-slate-500">questões lidas</div></div>
    <div className="kpi-card rounded-xl bg-emerald-50 p-3"><div className="text-lg font-bold tabular-nums text-emerald-800">{lastImport.questions_created??0}</div><div className="text-[11px] text-emerald-700">novas no meu banco</div></div>
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.duplicates_ignored??0}</div><div className="text-[11px] text-slate-500">repetidas ignoradas</div></div>
    <div className="kpi-card rounded-xl bg-amber-50 p-3"><div className="text-lg font-bold tabular-nums text-amber-800">{lastImport.pending_answer??0}</div><div className="text-[11px] text-amber-700">aguardando gabarito</div></div>
  </div>}
  {uploadResults.length>0 && (()=>{ const allDup = uploadResults.every(r=>r.duplicado); const someDup = uploadResults.some(r=>r.duplicado);
    return <div className={`mt-4 rounded-2xl border p-4 ${allDup?"border-amber-200 bg-amber-50":"border-emerald-200 bg-emerald-50"}`} role="status">
     <div className="flex items-start gap-3">
      {allDup ? <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-amber-700 text-white"><CheckCircle2 size={18}/></span>
              : <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-600 text-white"><CheckCircle2 size={18}/></span>}
      <div className="min-w-0 flex-1">
       <div className={`font-bold ${allDup?"text-amber-900":"text-emerald-900"}`}>{allDup ? "Este arquivo já consta no seu banco." : uploadResults.length>1 ? "Arquivos enviados e incorporados ao seu banco" : "Arquivo enviado e incorporado ao seu banco"}</div>
       <div className="mt-1 space-y-2">
        {uploadResults.map((r,i)=><div key={i} className="text-sm leading-6 text-slate-700">
         <span className="break-words font-semibold" title={r.sent_name||r.original_name}>{nomeAmigavel(r.sent_name||r.original_name)}</span>
         {r.duplicado
           ? <span className="block text-amber-900">{r.message}</span>
           : <span className="block">{plural(r.questions_read??0,"questão lida","questões lidas")} · {plural(r.questions_created??0,"nova no seu banco","novas no seu banco")} · {plural(r.duplicates_ignored??0,"repetida ignorada","repetidas ignoradas")} · {plural(r.pending_answer??0,"aguardando gabarito","aguardando gabarito")}{(r.fonte||r.nivel)&&<span className="block font-semibold text-blue-900">Etiqueta: {[(r.fonte==="oficial"||r.fonte==="oficial_fcc")?"Prova oficial":r.fonte==="inedita"?"Inéditas":(r.fonte==="material"||r.fonte==="material_john")?"Meu material":"", nivelLabel(r.nivel), r.orgao||"", r.ano?String(r.ano):""].filter(Boolean).join(" · ")}</span>}</span>}
        </div>)}
       </div>
       {someDup && !allDup && <p className="mt-1 text-xs text-amber-800">Arquivo igual ao que já estava no seu banco foi recusado, sem duplicar questões.</p>}
      </div>
     </div>
     <button onClick={()=>{setUploadResults([]); setLastImport(null); setUploadMessage(""); document.getElementById("import-file-input")?.click();}} className="mt-4 w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Enviar outro arquivo</button>
    </div>; })()}
  {uploadMessage&&<p className="mt-3 whitespace-pre-line rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900">{uploadMessage}</p>}
 </div>;

 const modalConcurso = concursoAberto && (
  <div className="fixed inset-0 z-[90] grid place-items-center overflow-y-auto bg-slate-950/60 p-4" role="dialog" aria-modal="true" aria-label="Configurar meu concurso" onClick={fecharConcurso}>
   <div className="relative max-h-[calc(100dvh-2rem)] w-full max-w-lg overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-2xl" onClick={e=>e.stopPropagation()}>
    <button autoFocus onClick={fecharConcurso} aria-label="Fechar e cadastrar depois" className="absolute right-3 top-3 grid h-11 w-11 place-items-center rounded-full bg-slate-100 text-slate-600 hover:bg-slate-200"><X size={18}/></button>
    <h2 className="pr-12 text-xl font-extrabold text-slate-900">Qual é o seu concurso?</h2>
    <p className="mt-1 text-sm leading-6 text-slate-500">Importe seu edital para a IA mapear blocos, matérias e tópicos, ou cadastre manualmente. Sem matérias cadastradas, nenhum cronograma é gerado. Pode fechar no X e cadastrar depois.</p>
    <button type="button" onClick={()=>{fecharConcurso(); setView("importar"); rolarParaTopo({top:0});}}
     className="mt-4 flex min-h-[44px] w-full items-center justify-center gap-2 rounded-xl bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800">
     <FileUp size={17}/> Importe aqui seu edital</button>
    <div className="my-4 flex items-center gap-3 text-xs font-semibold uppercase tracking-wide text-slate-500"><span className="h-px flex-1 bg-slate-200"/>ou cadastre manualmente<span className="h-px flex-1 bg-slate-200"/></div>
    <form className="mt-4 space-y-3" onSubmit={e=>{e.preventDefault();
      const materias=[...new Set(concursoForm.materias.split("\n").map(m=>m.trim()).filter(Boolean))];
      if(!concursoForm.nome.trim() || !materias.length) return;
      const horas=Number(String(concursoForm.horasDia).replace(",","."));
      salvarConcurso({nome:concursoForm.nome.trim(),cargo:concursoForm.cargo.trim(),banca:concursoForm.banca.trim(),dataProva:concursoForm.dataProva,materias,
        ...(horas>0?{horasDia:Math.min(24,horas)}:{}),
        // Preset só continua em conta antiga que já o tinha salvo;
        // conta nova nunca ganha preset/matéria padrão.
        ...(concurso?.preset?{preset:concurso.preset}:{}),
        // S-001: salvar manual nao apaga o edital verticalizado ja mapeado.
        ...(concurso?.blocos?.length?{blocos:concurso.blocos}:{})}).catch(e=>setSessaoMsg(e instanceof Error?e.message:"Não consegui salvar seu concurso agora."));}}>
     <label className="block text-sm font-semibold text-slate-700">Nome/órgão do seu concurso
      <input required value={concursoForm.nome} onChange={e=>setConcursoForm(f=>({...f,nome:e.target.value}))} placeholder="Ex.: TJPB, INSS, Prefeitura de João Pessoa" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <div className="grid grid-cols-2 gap-3">
      <label className="block text-sm font-semibold text-slate-700">Cargo
       <input value={concursoForm.cargo} onChange={e=>setConcursoForm(f=>({...f,cargo:e.target.value}))} placeholder="Ex.: Analista de TI" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
      <label className="block text-sm font-semibold text-slate-700">Banca
       <input value={concursoForm.banca} onChange={e=>setConcursoForm(f=>({...f,banca:e.target.value}))} placeholder="Ex.: FGV" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     </div>
     <label className="block text-sm font-semibold text-slate-700">Data da prova
      <input type="date" value={concursoForm.dataProva} onChange={e=>setConcursoForm(f=>({...f,dataProva:e.target.value}))} className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <label className="block text-sm font-semibold text-slate-700">Matérias do edital (uma por linha)
      <span className="mt-0.5 block text-xs font-normal text-slate-500">{concursoForm.materias.split("\n").map(m=>m.trim()).filter(Boolean).length} {concursoForm.materias.split("\n").map(m=>m.trim()).filter(Boolean).length===1?"matéria informada":"matérias informadas"}.</span>
      <textarea required rows={5} value={concursoForm.materias} onChange={e=>setConcursoForm(f=>({...f,materias:e.target.value}))} placeholder={"Uma matéria por linha, do seu edital"} aria-label="Matérias do edital, uma por linha" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <label className="block text-sm font-semibold text-slate-700">Horas de estudo por dia (opcional)
      <input type="number" inputMode="decimal" min={0} max={24} step={0.5} value={concursoForm.horasDia} onChange={e=>setConcursoForm(f=>({...f,horasDia:e.target.value}))} placeholder="Sem meta definida" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <div className="flex gap-2 pt-1">
      <button type="submit" className="flex-1 rounded-full bg-violet-700 px-4 py-3 text-sm font-bold text-white hover:bg-violet-800">Salvar meu concurso</button>
      {concurso
        ? <button type="button" onClick={fecharConcurso} className="rounded-full border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700">Cancelar</button>
        : <button type="button" onClick={fecharConcurso} className="rounded-full border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700">Cadastrar depois</button>}
     </div>
    </form>
   </div>
  </div>);
 const modalConta = (
  <div className={`${usuario?"bg-black/60 backdrop-blur-sm":"entrada-fundo"} fixed inset-0 z-50 grid place-items-center overflow-y-auto p-3 sm:p-4`} onClick={fecharConta}>
   <div role="dialog" aria-modal="true" aria-label={!usuario&&contaSecao==="configuracoes"?"Configurações: entre ou crie sua conta":"Minha conta"} className={`entrada-cartao relative max-h-[94dvh] w-full overflow-hidden rounded-2xl shadow-2xl ${usuario?"sem-barra-rolagem max-w-4xl":"max-w-md overflow-y-auto overscroll-contain p-4 sm:p-5"}`} onClick={e=>e.stopPropagation()}>
    {!usuario && <>
     <button onClick={fecharConta} aria-label="Fechar" className="sticky top-1 z-20 float-right -mb-11 grid h-11 w-11 place-items-center rounded-full bg-slate-100 text-slate-600 shadow-sm ring-1 ring-slate-200 transition hover:bg-slate-200"><X size={18}/></button>
     <div className="relative mb-2 text-center">
     <img src="/icon.svg" alt="" aria-hidden width={40} height={40} className="mx-auto h-10 w-10 rounded-xl" />
     <div className="mt-2.5 text-xl font-extrabold tracking-tight text-slate-900">Editalize</div>
     <div className="text-xs text-slate-500">{concurso ? rotuloConcurso(concurso) : "Qualquer concurso"} · grátis, sem plano</div>
     <p className="mx-auto mt-2 max-w-sm text-xs leading-5 text-slate-500">Visitante: progresso só neste navegador. Com conta, acompanha você em qualquer aparelho.</p>
     </div></>}
    {usuario ? <div className="flex max-h-[94dvh] min-h-0 flex-col text-left sm:grid sm:grid-cols-[216px_minmax(0,1fr)]">
     <button onClick={fecharConta} aria-label="Fechar" className="absolute right-3 top-3 z-20 grid h-11 w-11 place-items-center rounded-full bg-slate-100 text-slate-600 shadow-sm transition hover:bg-slate-200"><X size={18}/></button>
     {/* menu interno da conta */}
     <aside aria-label="Sua conta" className="shrink-0 border-b border-slate-200 p-4 pb-3 pr-16 sm:border-b-0 sm:border-r sm:p-5 sm:pr-5">
      <div className="flex items-center gap-3">
       <div className="relative shrink-0">
        <div className="grid h-12 w-12 place-items-center overflow-hidden rounded-full bg-blue-600 text-lg font-extrabold text-white ring-2 ring-violet-300/50" aria-hidden>{usuario.foto ? <img src={usuario.foto} alt="Foto de perfil" className="h-full w-full object-cover"/> : inicialConta}</div>
        <label role="button" tabIndex={enviandoFoto?-1:0} aria-disabled={enviandoFoto||undefined}
         aria-label={usuario.foto?"Trocar foto de perfil":"Adicionar foto de perfil"} title={usuario.foto?"Trocar foto":"Adicionar foto"}
         onKeyDown={e=>{ if(!enviandoFoto&&(e.key==="Enter"||e.key===" ")){ e.preventDefault(); e.currentTarget.click(); } }}
         className={`absolute -bottom-3 -right-3 grid h-11 w-11 cursor-pointer place-items-center rounded-full focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500 ${enviandoFoto?"pointer-events-none opacity-50":""}`}>
         <span aria-hidden="true" className="grid h-5 w-5 place-items-center rounded-full bg-white text-violet-700 shadow ring-1 ring-slate-200"><Camera size={11}/></span>
         <input type="file" accept="image/*" className="hidden" disabled={enviandoFoto} onChange={e=>{escolherFoto(e.target.files?.[0]); e.target.value="";}}/>
        </label>
       </div>
       <div className="min-w-0">
        <div className="line-clamp-2 break-words text-sm font-extrabold leading-snug text-slate-900" title={nomeProprio(usuario.nome) || "Minha conta"}>{nomeProprio(usuario.nome) || "Minha conta"}</div>
        <div className="break-words text-xs leading-snug text-slate-600" title={usuario.email}>{usuario.email.replace("@","@\u200b")}</div>
        <span className="perfil-selo"><span aria-hidden className="perfil-selo-ponto"/>Grátis no acesso atual</span>
       </div>
      </div>
      <nav aria-label="Seções da conta" className="perfil-abas mt-3 grid grid-cols-5 gap-1 sm:mt-4 sm:flex sm:flex-col">
       {([["perfil","Perfil",UserRound],["acesso","Acesso",BadgeCheck],["armazenamento","Dados",HardDrive],["aparencia","Aparência",Palette],["configuracoes","Config",Settings]] as const).map(([id,label,Icon])=>
        <button key={id} onClick={()=>setContaSecao(id)} aria-current={contaSecao===id?"page":undefined}
         className={`menu-item flex min-w-0 items-center justify-center gap-1 rounded-xl px-0.5 py-2 text-center sm:min-h-0 sm:w-full sm:flex-row sm:justify-start sm:gap-2.5 sm:px-3 sm:py-2.5 sm:text-left min-h-[44px] flex-col ${contaSecao===id?"ativo":""}`}>
         <Icon size={16} strokeWidth={1.8} className="shrink-0"/><span className="menu-nome perfil-aba-rotulo max-w-full text-[11.5px] font-semibold leading-[1.1] tracking-tight sm:text-[13.5px] sm:leading-normal">{label}</span>
        </button>)}
      </nav>
     </aside>

     {/* conteúdo da seção */}
     <div className="sem-barra-rolagem min-h-0 flex-1 overflow-y-auto p-4 pb-[max(2.5rem,env(safe-area-inset-bottom))] sm:max-h-[86dvh] sm:p-6">
      {contaSecao!=="perfil" && <div>
        <h3 className="text-lg font-extrabold tracking-tight text-slate-900">
         {contaSecao==="acesso"?"Acesso":contaSecao==="armazenamento"?"Armazenamento":contaSecao==="configuracoes"?"Configurações":"Aparência"}</h3>
        <p className="mt-0.5 text-[13px] text-slate-500">
         {contaSecao==="acesso"?"Tudo liberado, sem plano e sem compra."
          :contaSecao==="armazenamento"?"Uso real dos seus dados, medido neste aparelho e na conta."
          :contaSecao==="configuracoes"?"Configurações do site e conector para IA."
          :"Tema, cor, luz azul, módulos e recolhimento automático."}</p>
      </div>}

      {contaMsg && <p role="status" className="mt-3 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-800">{contaMsg}</p>}
      {contaSecao==="perfil" && <div className="mt-5 space-y-4">
       <div className="perfil-kpis" aria-label="Seus números de estudo">
        {([[apiStats?fmtNum(apiStats.attempts):"—","Respostas"],[apiStats&&apiStats.attempts?`${pct(apiStats.correct,apiStats.attempts)}%`:"—","Acerto"],[apiStats&&apiStats.attempts?`${apiStats.avg_seconds}s`:"—","Tempo médio"],[revisoesVencidas??"—","Revisões"]] as const).map(([v,r])=>
         <div key={r} className="perfil-kpi">
          <div className="perfil-kpi-valor">{v}</div>
          <div className="perfil-kpi-rotulo">{r}</div>
         </div>)}
       </div>
       <section className="perfil-concurso">
        <div className="perfil-concurso-topo"><span className="perfil-concurso-icone"><Target size={15} strokeWidth={1.8}/></span><span className="perfil-concurso-rotulo">Meu concurso</span></div>
        <p className="perfil-concurso-nome">{concurso ? `${rotuloConcurso(concurso)}${concurso.banca?` · banca ${concurso.banca}`:""}${concurso.dataProva?` · prova prevista em ${concurso.dataProva.split("-").reverse().join("/")}`:""}` : "Nenhum concurso configurado ainda."}</p>
        {concurso?.dataProva && <p className="perfil-concurso-nota">Confirme a data no edital oficial.</p>}
        <button onClick={abrirConcurso} className="perfil-concurso-botao">{concurso?"Trocar":"Configurar"}<ChevronRight size={14} strokeWidth={2}/></button>
       </section>
       <section className="perfil-dados">
        <label className="perfil-campo-rotulo">Nome
         <span className="perfil-nome-linha">
          <input type="text" autoComplete="name" maxLength={80} value={nomeConta} onChange={e=>setNomeConta(e.target.value)} placeholder="Como quer ser chamado" className="perfil-input"/>
          <button onClick={salvarNomeConta} disabled={salvandoNome || nomeConta.trim()===(usuario.nome||"")} className="perfil-salvar">{salvandoNome?"Salvando…":nomeConta.trim()===(usuario.nome||"")?<><CheckCircle2 size={14}/> Salvo</>:"Salvar"}</button>
         </span>
        </label>
        <dl className="perfil-linhas">
         <div className="grid gap-0.5 sm:flex sm:flex-wrap sm:justify-between sm:gap-2"><dt className="text-slate-500">E-mail</dt><dd className="min-w-0 break-words font-semibold text-slate-800" title={usuario.email}>{usuario.email.replace("@","@\u200b")}</dd></div>
         {usuario.criado_em && <div className="grid gap-0.5 sm:flex sm:flex-wrap sm:justify-between sm:gap-2"><dt className="text-slate-500">Conta criada em</dt><dd className="font-semibold text-slate-800">{new Date(usuario.criado_em).toLocaleDateString("pt-BR")}</dd></div>}
        </dl>
        <div className="perfil-foto-acoes">
         <label role="button" tabIndex={enviandoFoto?-1:0} aria-disabled={enviandoFoto||undefined} aria-label={usuario.foto?"Trocar foto":"Adicionar foto de perfil"}
          onKeyDown={e=>{ if(!enviandoFoto&&(e.key==="Enter"||e.key===" ")){ e.preventDefault(); e.currentTarget.click(); } }}
          className={`perfil-foto-botao ${enviandoFoto?"pointer-events-none opacity-50":""}`}>
          <Camera size={14} strokeWidth={1.8}/>{enviandoFoto ? "Enviando…" : usuario.foto ? "Trocar foto" : "Adicionar foto"}
          <input type="file" accept="image/*" className="hidden" disabled={enviandoFoto} onChange={e=>{escolherFoto(e.target.files?.[0]); e.target.value="";}}/>
         </label>
         {usuario.foto && <button onClick={()=>salvarFotoConta("")} disabled={enviandoFoto} className="perfil-acao-caixa perfil-acao-remover"><Trash2 size={14} strokeWidth={1.8}/>Remover</button>}
         <button onClick={sair} className="perfil-acao-caixa perfil-acao-sair"><LogOut size={14} strokeWidth={1.8}/>Sair da conta</button>
        </div>
       </section>
      </div>}

      {contaSecao==="acesso" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <div className="flex items-center gap-3">
         <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-600 text-white"><BadgeCheck size={18}/></span>
         <div>
          <div className="text-base font-extrabold text-slate-900">Acesso completo · gratuito</div>
          <p className="text-sm text-slate-500">Sem plano, sem assinatura, sem compra dentro do Editalize.</p>
         </div>
        </div>
        <ul className="mt-4 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
         {["Questões oficiais e inéditas","Lei seca com marcador e comentários","Planejamento, sessões e mural","Flashcards e revisão espaçada","Simulados no formato do edital","Estante, mapas mentais e pacote sem internet","Objetivos e revisão de véspera","Leitura das questões por IA"].map(item=>
          <li key={item} className="flex items-start gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600"/>{item}</li>)}
        </ul>
       </section>
       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <h4 className="text-sm font-extrabold text-slate-900">Seus dados são só seus</h4>
        <p className="mt-1 text-sm leading-6 text-slate-600">Seus dados ficam só na sua conta.</p>
        <button onClick={()=>{setAuthModal(false); setConfirmClear(true);}} className="mt-3 inline-flex min-h-[44px] items-center gap-1.5 px-1 text-sm font-semibold text-red-700 underline-offset-4 hover:underline"><Trash2 size={14}/> Excluir meu progresso</button>
       </section>
       <PainelLgpd api={API} token={authToken} email={usuario.email} usuarioId={usuario.id} onContaExcluida={()=>{ limparSessaoQuestoesMemoria(); setAuthToken(""); setUsuario(null); setAuthModal(false); setClaimCount(null); setApiQuestions([]); setSources([]); setApiStats(null); setBancoStatus(null); setView("painel"); setMostrarLanding(true); rolarParaTopo({top:0}); }}/>
      </div>}

      {contaSecao==="armazenamento" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <div className="flex flex-wrap items-end justify-between gap-2">
         <div>
          <div className="text-2xl font-extrabold text-slate-900">{fmtBytes(usoArmazenamento?.uso)}</div>
          <p className="mt-1 text-sm text-slate-500">usados neste aparelho pelo Editalize{usoArmazenamento?.quota?` · espaço disponível no navegador: ${fmtBytes(usoArmazenamento.quota)}`:""}</p>
         </div>
         <HardDrive size={18} className="text-blue-600"/>
        </div>
        {usoArmazenamento?.uso!=null && usoArmazenamento?.quota ?
         <div className="mt-4 h-2.5 overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-label="Uso do armazenamento deste aparelho" aria-valuenow={Math.min(100,Math.round(usoArmazenamento.uso/usoArmazenamento.quota*100))} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full rounded-full bg-blue-600 transition-all" style={{width:`${Math.max(1,Math.min(100,usoArmazenamento.uso/usoArmazenamento.quota*100))}%`}}/>
         </div> : <p className="mt-3 text-sm text-slate-500">Este navegador não informa o uso total; abaixo está o que dá para medir de verdade.</p>}
       </section>
       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <dl className="space-y-3 text-sm">
         {([["Questões no seu banco", bancoStatus?bancoStatus.total.toLocaleString("pt-BR"):"sem dados"],
            ["Questões pessoais importadas", bancoStatus?bancoStatus.questoes_pessoais.toLocaleString("pt-BR"):"sem dados"],
            ["Arquivos importados", sources.length.toLocaleString("pt-BR")],
            ["Respostas registradas", apiStats?apiStats.attempts.toLocaleString("pt-BR"):"sem dados"],
            ["Pacote offline neste aparelho", pacote?plural(pacote.questoes.length,"questão","questões"):"nenhum baixado"],
            ["Preferências e sessão salvas", fmtBytes(usoArmazenamento?.local)]] as const).map(([rotulo,valor])=>
          <div key={rotulo} className="flex flex-wrap justify-between gap-2 border-b border-slate-200/60 pb-2 last:border-0 last:pb-0">
           <dt className="text-slate-500">{rotulo}</dt><dd className="font-semibold text-slate-800">{valor}</dd>
          </div>)}
        </dl>
        <p className="mt-3 text-xs leading-5 text-slate-500">Uso medido pelo navegador.</p>
       </section>
      </div>}

      {contaSecao==="aparencia" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><Palette size={16}/> Tema</h4>
        <div className="mt-3">{temaSelector}</div>
        <p className="mt-2 text-xs leading-5 text-slate-500">Salvo na conta, acompanha você nos outros aparelhos.</p>
        <h4 className="mt-5 text-sm font-extrabold text-slate-900">Cor do tema</h4>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Cor do tema">
         {(Object.keys(CORES_TEMA) as CorTema[]).map(cor=>
          <button key={cor} onClick={()=>mudarPrefsAparencia({cor})} aria-pressed={prefsAparencia.cor===cor}
           className={`flex min-h-[44px] items-center gap-2 rounded-full border px-3 py-2 text-sm font-semibold transition ${prefsAparencia.cor===cor?"border-blue-600 bg-blue-50 text-slate-900":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>
           <span className="h-4 w-4 rounded-full ring-2 ring-white" style={{background:CORES_TEMA[cor].primario}} aria-hidden/>
           {CORES_TEMA[cor].nome}
          </button>)}
        </div>
       </section>

       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <div className="flex items-center justify-between gap-3">
         <div>
          <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><Eye size={16}/> Filtro de luz azul</h4>
          <p className="mt-1 text-sm text-slate-500">Camada quente sobre a tela para estudar à noite.</p>
         </div>
         <button type="button" role="switch" aria-checked={prefsAparencia.luzAzul} aria-label="Filtro de luz azul"
          onClick={()=>mudarPrefsAparencia({luzAzul:!prefsAparencia.luzAzul})}
          className="relative h-11 w-14 shrink-0 rounded-full">
          <span aria-hidden className={`absolute inset-x-0 top-1/2 h-8 -translate-y-1/2 rounded-full transition ${prefsAparencia.luzAzul?"bg-blue-600":"bg-slate-300"}`}/>
          <span className={`absolute top-1/2 h-6 w-6 -translate-y-1/2 rounded-full bg-white shadow transition-all ${prefsAparencia.luzAzul?"left-7":"left-1"}`}/>
         </button>
        </div>
        {prefsAparencia.luzAzul && <label className="mt-4 block text-sm font-semibold text-slate-700">
         Intensidade: {prefsAparencia.luzIntensidade}%
         <input type="range" min={10} max={60} step={5} value={prefsAparencia.luzIntensidade}
          onChange={e=>mudarPrefsAparencia({luzIntensidade:Number(e.target.value)})}
          className="mt-1 h-11 w-full accent-violet-600" aria-label="Intensidade do filtro de luz azul"/>
        </label>}
       </section>

       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><LayoutGrid size={16}/> Módulos no menu</h4>
        <p className="mt-1 text-sm text-slate-500">Desligue o que não usa. Hoje e Questões ficam sempre.</p>
        <div className="mt-3 grid gap-1 sm:grid-cols-2">
         {navItems.filter(([id])=>id!=="painel"&&id!=="resolver").map(([id,label,Icon])=>{
          const ligado=!prefsAparencia.modulosOcultos.includes(id);
          return <div key={id} className="flex items-center justify-between gap-2 rounded-xl px-2 py-2 hover:bg-slate-50">
           <span className="flex min-w-0 items-center gap-2.5 text-sm font-medium text-slate-700"><Icon size={18}/><span className="truncate">{label}</span></span>
           <button type="button" role="switch" aria-checked={ligado} aria-label={`Módulo ${label}`}
            onClick={()=>mudarPrefsAparencia({modulosOcultos:ligado?[...prefsAparencia.modulosOcultos,id]:prefsAparencia.modulosOcultos.filter(m=>m!==id)})}
            className={`relative h-11 w-12 shrink-0 rounded-full transition ${ligado?"bg-blue-600":"bg-slate-300"}`}>
            <span className={`absolute top-1/2 h-6 w-6 -translate-y-1/2 rounded-full bg-white shadow transition-all ${ligado?"left-[22px]":"left-0.5"}`}/>
           </button>
          </div>;})}
        </div>
       </section>

       <section className="conta-secao rounded-2xl p-4 sm:p-5">
        <h4 className="text-sm font-extrabold text-slate-900">Recolhimento automático</h4>
        {([["recolherBarraAuto","Barra do cronômetro","Recolhe sozinha após 6 segundos; passar o mouse traz de volta.",PanelBottomClose],
           ["recolherSidebarAuto","Menu lateral","Recolhe para só ícones após 20 segundos; passar o mouse expande e sair recolhe em 3 segundos.",PanelLeftClose]] as const).map(([chave,titulo,desc,Icon])=>
         <div key={chave} className="mt-3 flex items-center justify-between gap-3">
          <div className="min-w-0">
           <div className="flex items-center gap-2 text-sm font-semibold text-slate-800"><Icon size={16}/> {titulo}</div>
           <p className="mt-0.5 text-sm text-slate-500">{desc}</p>
          </div>
          <button type="button" role="switch" aria-checked={prefsAparencia[chave]} aria-label={titulo}
           onClick={()=>mudarPrefsAparencia({[chave]:!prefsAparencia[chave]} as Partial<PrefsAparencia>)}
           className="relative h-11 w-14 shrink-0 rounded-full">
           <span aria-hidden className={`absolute inset-x-0 top-1/2 h-8 -translate-y-1/2 rounded-full transition ${prefsAparencia[chave]?"bg-blue-600":"bg-slate-300"}`}/>
           <span className={`absolute top-1/2 h-6 w-6 -translate-y-1/2 rounded-full bg-white shadow transition-all ${prefsAparencia[chave]?"left-7":"left-1"}`}/>
          </button>
         </div>)}
        <p className="mt-3 text-xs leading-5 text-slate-500">Cor, luz azul, módulos e recolhimento ficam salvos neste aparelho.</p>
       </section>
      </div>}

      {contaSecao==="configuracoes" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-4 sm:p-5" aria-label="Integração com IAs">
        <div className="flex items-start gap-3">
         <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-600 text-white"><Bot size={18}/></span>
         <div className="min-w-0 flex-1">
          <h4 className="text-base font-extrabold text-slate-900">Integração com IAs</h4>
          <p className="mt-1 text-sm leading-6 text-slate-600">Suas IAs ligadas à sua conta do Editalize: edital, questões e progresso, sem copiar e colar.</p>
         </div>
        </div>
        <ul className="mt-4 space-y-2">
         <li className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2.5">
          <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-emerald-600 text-white"><Bot size={16}/></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-bold text-slate-900">Sua IA conectada</span><span className="block text-xs leading-5 text-slate-600">Use sua IA com a chave da sua conta.</span></span>
          <span className="shrink-0 rounded-full bg-emerald-600 px-2 py-0.5 text-[11px] font-bold text-white">{mcpChaves.length?"Atuando":"Sem chave"}</span>
         </li>
         <li className="flex items-center gap-3 rounded-xl border border-slate-200 px-3 py-2.5">
          <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-violet-100 text-violet-700"><Bot size={16}/></span>
          <span className="min-w-0 flex-1"><span className="block text-sm font-bold text-slate-900">Outras IAs · conector MCP</span><span className="block text-xs leading-5 text-slate-600">Qualquer IA compatível, com a chave da sua conta.</span></span>
          <span className="shrink-0 rounded-full bg-violet-600 px-2 py-0.5 text-[11px] font-bold text-white">{mcpChaves.length?"Ativo":"Sem chave"}</span>
         </li>
        </ul>
        <ol className="mt-4 space-y-2 text-sm leading-6 text-slate-700">
         <li><strong>1.</strong> Gere a chave da sua conta aqui.</li>
         <li><strong>2.</strong> Cole o endereço do conector e a chave na sua IA.</li>
         <li><strong>3.</strong> Peça para ela montar treino, revisar erros e ler sua lei seca.</li>
        </ol>
        <div className="mt-4 rounded-xl border border-slate-200 p-3">
         <label className="block text-xs font-bold text-slate-600" htmlFor="mcp-endereco">Endereço do conector (cole na sua IA)</label>
         <div className="mt-1 flex items-center gap-2">
          <input id="mcp-endereco" readOnly value={`${API}/mcp`} onFocus={e=>e.target.select()} className="min-h-[44px] min-w-0 flex-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs text-slate-700"/>
          <button type="button" onClick={()=>copiarTexto(`${API}/mcp`,"Endereço")} className="min-h-[44px] shrink-0 rounded-full border border-violet-300 px-3 text-xs font-bold text-violet-700">Copiar</button>
         </div>
         <label className="mt-3 block text-xs font-bold text-slate-600" htmlFor="mcp-nome">Nome da IA</label>
         <div className="mt-1 flex items-center gap-2">
          <input id="mcp-nome" value={mcpNome} onChange={e=>setMcpNome(e.target.value)} maxLength={80} className="min-h-[44px] min-w-0 flex-1 rounded-lg border border-slate-200 px-2.5 text-sm text-slate-800"/>
          <button type="button" onClick={gerarMcpChave} disabled={mcpGerando} className="min-h-[44px] shrink-0 rounded-full bg-violet-600 px-4 text-sm font-bold text-white disabled:opacity-50">{mcpGerando?"Gerando…":"Gerar chave"}</button>
         </div>
         {mcpNovaChave && <div className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-2.5">
          <p className="text-xs font-bold text-amber-800">Sua chave — copie agora, ela não aparece de novo:</p>
          <div className="mt-1 flex items-center gap-2">
           <input readOnly value={mcpNovaChave} onFocus={e=>e.target.select()} aria-label="Chave do conector MCP" className="min-h-[44px] min-w-0 flex-1 rounded-lg border border-amber-200 bg-white px-2.5 text-xs text-slate-800"/>
           <button type="button" onClick={()=>copiarTexto(mcpNovaChave,"Chave")} className="min-h-[44px] shrink-0 rounded-full bg-amber-600 px-3 text-xs font-bold text-white">Copiar</button>
          </div>
          <p className="mt-1 text-[11px] leading-4 text-amber-700">Na sua IA, use o cabeçalho Authorization: Bearer com essa chave. Não compartilhe: quem tem a chave lê seu edital, progresso e questões.</p>
         </div>}
         {mcpMsg && <p role="status" className="mt-2 text-xs leading-5 text-slate-600">{mcpMsg}</p>}
         {mcpChaves.length>0 && <ul className="mt-3 space-y-2">
          {mcpChaves.map((k:any)=><li key={k.id} className="flex items-center gap-2 rounded-lg bg-slate-50 px-2.5 py-2">
           <span className="min-w-0 flex-1"><span className="block truncate text-xs font-bold text-slate-800">{k.nome} <span className="font-normal text-slate-500">edt_{k.prefixo}.…</span></span>
           <span className="block text-[11px] text-slate-500">{k.revogada?"Revogada":k.ultimo_uso_em?`Último uso ${new Date(k.ultimo_uso_em).toLocaleString("pt-BR")}`:"Ainda não usada"}</span></span>
           {!k.revogada && <button type="button" onClick={()=>revogarMcpChave(k.id)} className="min-h-[44px] shrink-0 rounded-full border border-rose-300 px-3 text-xs font-bold text-rose-700">Revogar</button>}
          </li>)}
         </ul>}
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">A chave é só sua, revogável a qualquer momento, e a IA só lê — não responde questão nem altera nada na sua conta. Nada é ligado sem você gerar.</p>
       </section>

       <section className="conta-secao rounded-2xl p-4 sm:p-5" aria-label="Configurações do site">
        <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><Settings size={16}/> Configurações do site</h4>
        <div className="mt-3 grid gap-2 sm:grid-cols-2">
         {([["acesso","Acesso","Conta e liberação",BadgeCheck],["armazenamento","Armazenamento","Uso dos seus dados",HardDrive],["perfil","Perfil","Nome, foto e concurso",UserRound]] as const).map(([id,label,desc,Icon])=>(
          <button key={id} onClick={()=>setContaSecao(id)} className="flex min-h-[44px] items-center gap-3 rounded-xl border border-slate-200 px-3 py-2.5 text-left transition hover:border-violet-300 hover:bg-violet-50">
           <Icon size={17} strokeWidth={1.8} className="shrink-0 text-violet-700"/>
           <span className="min-w-0 flex-1"><span className="block text-sm font-bold text-slate-800">{label}</span><span className="block truncate text-xs text-slate-500">{desc}</span></span>
           <ChevronRight size={15} className="shrink-0 text-slate-400"/>
          </button>))}
        </div>
       </section>
      </div>}
     </div>
    </div> : <>
{servidorAquecendo && <p role="status" className="flex items-center justify-center gap-2 rounded-xl bg-amber-50 px-3 py-2.5 text-center text-xs font-semibold leading-5 text-amber-800"><span className="h-2 w-2 shrink-0 animate-ping rounded-full bg-amber-500"/>Preparando o acesso… pode levar até 1 minuto na primeira vez.</p>}
     <h2 className="sr-only">{authMode==="criar" ? "Criar conta" : "Entrar"}</h2>
     {contaSecao==="configuracoes" && <div className="mt-3 space-y-3 text-left"><div><div className="mb-2 text-sm font-bold text-slate-900">Tema</div>{temaSelector}</div><p role="status" className="rounded-xl bg-violet-50 px-3.5 py-2.5 text-[13px] font-medium leading-5 text-violet-900 ring-1 ring-violet-200">Conector para IA pede conta. Entre abaixo para liberar.</p></div>}
     
     <div className="mt-4 grid grid-cols-2 gap-2" role="group" aria-label="Entrar ou criar conta">
      <button onClick={()=>{setAuthMode("entrar");setAuthErro("");setGoogleVinculo("");}} aria-pressed={authMode==="entrar"} className={`entrada-aba min-h-[44px] border px-3 py-2.5 text-sm font-semibold ${authMode==="entrar"?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>Entrar</button>
      <button onClick={()=>{setAuthMode("criar");setAuthErro("");setGoogleVinculo("");}} aria-pressed={authMode==="criar"} className={`entrada-aba min-h-[44px] border px-3 py-2.5 text-sm font-semibold ${authMode==="criar"?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>Criar conta</button>
     </div>
     {GOOGLE_ATIVO && <button type="button" onClick={entrarComGoogle} className="mt-4 flex w-full items-center justify-center gap-2.5 rounded-full border border-slate-300 bg-white px-4 py-3 text-sm font-bold text-slate-800 shadow-sm transition hover:bg-slate-50">
       <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 13 4 4 13 4 24s9 20 20 20 20-9 20-20c0-1.3-.1-2.6-.4-3.9z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.8-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16 44 24 44z"/><path fill="#1976D2" d="M43.6 20.1H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C36.9 39.2 44 34 44 24c0-1.3-.1-2.6-.4-3.9z"/></svg>
       Continuar com o Google</button>}
     <form className="mt-4 space-y-3" onSubmit={e=>{e.preventDefault(); googleVinculo ? vincularGoogle() : enviarAuth();}}>
      {authMode==="criar" && <label className="block text-sm font-medium text-slate-700">Nome (opcional)
        <input type="text" autoComplete="name" value={authNome} onChange={e=>setAuthNome(e.target.value)} placeholder="Como quer ser chamado" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>}
      {!googleVinculo && <label className="block text-sm font-medium text-slate-700">E-mail
        <input type="email" required autoComplete="email" inputMode="email" aria-describedby={authErro?"auth-erro":undefined} value={authEmail} onChange={e=>setAuthEmail(e.target.value)} placeholder="voce@exemplo.com" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>}
      <label className="block text-sm font-medium text-slate-700">{googleVinculo ? "Senha atual da conta" : "Senha"}
        <span className="relative mt-1 block">
         <input type={mostrarSenha?"text":"password"} required minLength={authMode==="criar"?8:undefined} autoComplete={authMode==="criar"?"new-password":"current-password"} aria-describedby={authErro?"auth-erro":undefined} value={authSenha} onChange={e=>setAuthSenha(e.target.value)} placeholder={authMode==="criar"?"Pelo menos 8 caracteres":"Sua senha"} className="block w-full rounded-xl border border-slate-200 px-3 py-2.5 pr-12 text-sm"/>
         <button type="button" onClick={()=>setMostrarSenha(v=>!v)} aria-label={mostrarSenha?"Ocultar senha":"Mostrar senha"} aria-pressed={mostrarSenha} className="absolute right-0.5 top-1/2 grid h-11 w-11 -translate-y-1/2 place-items-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-slate-700">{mostrarSenha?<EyeOff size={18}/>:<Eye size={18}/>}</button>
        </span></label>
      {authMode==="criar" && <p className="text-xs leading-5 text-slate-500">Conta nova começa zerada. Depois você escolhe seu concurso e monta seu edital; nada vem da conta de outra pessoa.</p>}
      {authMode==="entrar" && <div className="text-right">
        <button type="button" onClick={pedirRecuperacao} disabled={recuperando}
          className="inline-flex min-h-[44px] items-center px-2 text-xs font-semibold text-blue-600 underline-offset-4 hover:underline disabled:opacity-50">
          {recuperando ? "Pedindo…" : "Esqueci minha senha"}</button>
        <p className="mt-1 text-left text-[11px] leading-4 text-slate-600">Você recebe um link para criar uma nova senha.</p>
        {recuperacaoMsg && <p role="status" className="mt-2 rounded-lg bg-slate-50 p-3 text-left text-xs leading-5 text-slate-600">{recuperacaoMsg}</p>}
      </div>}
      {authMode==="criar" && <div className="rounded-xl bg-slate-50 p-3">
        <div className="flex min-h-[44px] items-center gap-2.5 text-xs leading-5 text-slate-600">
          <input id="aceite-termos" type="checkbox" checked={aceitouTermos} onChange={e=>setAceitouTermos(e.target.checked)} aria-describedby={authErro?"auth-erro":undefined}
            className="h-5 w-5 shrink-0 cursor-pointer accent-violet-600"/>
          <span><label htmlFor="aceite-termos" className="cursor-pointer">Li e aceito os</label> <button type="button" onClick={()=>setMostrarLegal(mostrarLegal==="termos"?"":"termos")} aria-expanded={mostrarLegal==="termos"} className="font-semibold text-blue-600 underline-offset-4 hover:underline">Termos de uso</button> e a <button type="button" onClick={()=>setMostrarLegal(mostrarLegal==="privacidade"?"":"privacidade")} aria-expanded={mostrarLegal==="privacidade"} className="font-semibold text-blue-600 underline-offset-4 hover:underline">Privacidade</button>. O acesso ao estudo é liberado para quem adquire o Editalize; entre com o e-mail da compra.</span>
        </div>
        {mostrarLegal==="termos" && <div className="mt-2 space-y-1.5 text-xs leading-5 text-slate-600">
          <p><b>Termos de uso (resumo simples).</b> O Editalize é uma ferramenta gratuita de estudo para concursos. Não promete aprovação nem substitui o edital oficial.</p>
          <p>Você é responsável pelo material que importa e pela sua senha. Questões oficiais são identificadas com selo; gabarito que não consta na fonte não é inventado.</p>
          <p>Podemos corrigir erros e melhorar o serviço sem aviso. Se algo sair do ar, seu estudo offline neste aparelho continua.</p>
        </div>}
        {mostrarLegal==="privacidade" && <div className="mt-2 space-y-1.5 text-xs leading-5 text-slate-600">
          <p><b>Privacidade (resumo simples).</b> Guardamos seu e-mail, nome (se informar), progresso, banco pessoal, mapas e marcações — só para o seu estudo. Não vendemos seus dados.</p>
          <p>Com conta, seu progresso fica guardado e aparece no aparelho em que você entrar (um aparelho por vez).</p>
          <p>Você pode excluir seu progresso na tela de Estatísticas. A senha é guardada de forma protegida no servidor, nunca em texto puro.</p>
        </div>}
      </div>}
      {authErro && <p id="auth-erro" role="alert" className="rounded-lg bg-red-50 p-3 text-sm font-medium text-red-800">{authErro}</p>}
      <button type="submit" disabled={authBusy} className="min-h-[44px] w-full rounded-full bg-blue-600 px-4 py-2.5 text-sm font-bold text-white shadow-sm shadow-violet-900/40 hover:bg-blue-700 disabled:opacity-40">{authBusy ? (authSegundos>=4 ? `Preparando o acesso… ${authSegundos}s` : authMode==="criar"?"Criando conta…":"Entrando…") : googleVinculo ? "Vincular Google e entrar" : authMode==="criar" ? "Criar conta" : "Entrar"}</button>
     </form>
     
     <p className="mt-4 text-center text-xs leading-5 text-slate-500">O acesso ao estudo é liberado para quem adquire o Editalize; entre com o e-mail da compra.</p>
     <p className="mt-2 text-center text-xs text-slate-500"><LinksLegais/></p>
     <button onClick={()=>{setAuthModal(false); setConfirmClear(true);}} className="mx-auto mt-1 flex min-h-[44px] items-center gap-1.5 px-3 py-2 text-xs font-medium text-slate-500 underline-offset-4 transition hover:text-red-700 hover:underline"><Trash2 size={13}/> Excluir progresso deste aparelho</button>
    </>}
   </div>
  </div>);
 const modalRedefinir = tokenRedefinir ? (
  <div className="fixed inset-0 z-[90] grid place-items-center overflow-y-auto bg-slate-950/60 p-4" role="dialog" aria-modal="true" aria-label="Criar nova senha">
   <form className="w-full max-w-sm rounded-2xl bg-white p-5 shadow-xl" onSubmit={e=>{e.preventDefault(); enviarNovaSenha();}}>
    <h2 className="text-lg font-bold text-slate-900">Criar nova senha</h2>
    <label className="mt-4 block text-sm font-semibold text-slate-700">Nova senha (mínimo 8 caracteres)
     <input type="password" autoComplete="new-password" autoFocus value={novaSenha} onChange={e=>setNovaSenha(e.target.value)}
      className="mt-1 block min-h-[44px] w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-base font-normal"/></label>
    {redefinirMsg && <p role="status" className="mt-3 rounded-lg bg-slate-50 p-3 text-sm leading-5 text-slate-700">{redefinirMsg}</p>}
    <div className="mt-4 flex gap-2">
     <button type="submit" disabled={redefinindo || novaSenha.length<8} className="min-h-[44px] flex-1 rounded-xl bg-violet-700 px-4 text-sm font-bold text-white hover:bg-violet-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500">{redefinindo?"Salvando…":"Salvar nova senha"}</button>
     <button type="button" onClick={fecharRedefinir} className="min-h-[44px] rounded-xl border border-slate-200 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50">Fechar</button>
    </div>
   </form>
  </div>
 ) : null;
 const visitanteDialog = visitanteEscolha && (
  <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-900/50 p-4" onClick={()=>setVisitanteEscolha(null)}>
   <div role="dialog" aria-modal="true" aria-label="Dados de visitante neste aparelho" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl" onClick={e=>e.stopPropagation()}>
    <h2 className="text-center text-lg font-bold text-slate-900">Este aparelho já tem dados de visitante</h2>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">
      {visitanteEscolha.respostas>0
        ? <>Encontramos <b>{plural(visitanteEscolha.respostas,"resposta registrada","respostas registradas")}</b> como visitante neste aparelho. </>
        : <>Encontramos progresso guardado como visitante neste aparelho. </>}
      Você pode continuar com esses dados — eles ficam rotulados como <b>dados deste aparelho</b> — ou começar como visitante novo, zerado. Nada é apagado: o dado antigo fica guardado e só deixa de ser carregado.</p>
    <div className="mt-6 grid gap-2.5">
     <button onClick={comecarVisitanteZerado} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Começar zerado (visitante novo)</button>
     <button autoFocus onClick={continuarComDadosDoAparelho} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar com os dados deste aparelho</button>
     <button onClick={()=>setVisitanteEscolha(null)} className="min-h-[44px] px-4 py-2 text-xs font-semibold text-slate-600 underline-offset-4 hover:underline">Voltar</button>
    </div>
   </div>
  </div>);
 // S-737: conta sem compra aprovada nao entra no estudo.
 if(usuario && usuario.acesso_liberado===false) return <main className="grid min-h-dvh place-items-center bg-[#0d0a18] px-4 py-10 text-white">
  <section className="w-full max-w-md rounded-3xl border border-violet-400/30 bg-white/[.04] p-6 text-center shadow-2xl sm:p-8" aria-label="Acesso não liberado">
   <img src="/icon.svg" alt="Logo do Editalize" width={56} height={56} className="mx-auto h-14 w-14 rounded-2xl" />
   <h1 className="mt-4 text-2xl font-extrabold tracking-tight">Acesso não liberado</h1>
   <p className="mt-3 text-[15px] leading-6 text-violet-100/85">Esta conta (<b className="break-all text-white">{usuario.email}</b>) ainda não tem o acesso ao Editalize liberado. Se você já comprou, entre com o <b className="text-white">mesmo e-mail usado na compra</b>.</p>
   {usuario.checkout_url ? <a href={usuario.checkout_url} target="_blank" rel="noreferrer" className="mt-6 flex min-h-[48px] items-center justify-center rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-5 text-[15px] font-bold text-white transition hover:brightness-110">Adquirir o acesso</a>
    : <p className="mt-6 rounded-2xl border border-violet-400/30 bg-violet-500/10 px-4 py-3 text-sm leading-6 text-violet-100">A venda ainda está sendo preparada. Assim que o link de compra estiver no ar, ele aparece aqui.</p>}
   <button onClick={()=>abrirConta("entrar")} className="mt-3 min-h-[44px] w-full rounded-2xl border border-white/25 px-4 text-[15px] font-semibold text-white transition hover:bg-white/10">Entrar com outro e-mail</button>
   <button onClick={sair} className="mt-1 min-h-[44px] w-full px-4 text-sm font-semibold text-violet-200 underline-offset-4 hover:underline">Sair desta conta</button>
  </section>
  {authModal && modalConta}{modalRedefinir}
 </main>;
 if(mostrarLanding) return <><Landing concurso={concurso} logado={!!usuario} nomeUsuario={usuario?.nome||""}
   onVoltarApp={()=>setMostrarLanding(false)}
   onCriar={()=>abrirConta("criar")} onEntrar={()=>abrirConta("entrar")} onVisitante={()=>abrirConta("criar")}/>
  {authModal && modalConta}{modalConcurso}{visitanteDialog}{modalRedefinir}</>;
 return <main className={`app-shell ${emProvaSimulado?"em-prova":""}`}><a href="#conteudo-tela" className="pular-conteudo" onClick={e=>{e.preventDefault(); document.getElementById("conteudo-tela")?.focus();}}>Pular para o conteúdo</a><FerramentaDestaque/>{!emProvaSimulado && <CronometroEstudos key={donoOffline} dono={donoOffline} api={API} authToken={authToken || ""} larguraSidebar={sidebarVisualRecolhida?72:272} silencioso={view==="simulado"} recolherBarraAuto={prefsAparencia.recolherBarraAuto} disciplinaAtual={disciplinaDoDia} disciplinas={EDITAL.filter(d=>d!=="A classificar")} onQuestao={(d)=>{setSubjectFilter(d); setIndex(0); setView("resolver");}} onRevisao={()=>setView("flashcards")}/>}<BuscaGlobal api={API} authToken={authToken} preset={presetAtual} aberta={buscaAberta} fechar={()=>setBuscaAberta(false)} acoes={acoesCockpit}/><TourGuiado aberto={tourAberto} fechar={()=>setTourAberto(false)} irPara={(t)=>setView(t as View)}/>
  {/* barra lateral encostada na borda esquerda, altura total (desktop) */}
  {emProvaSimulado && <div className="z-40 flex shrink-0 items-center justify-center gap-2 border-b border-slate-200 bg-white/95 px-4 py-2.5 text-sm font-bold text-slate-800 backdrop-blur" role="status"><Timer size={16} className="text-blue-600"/> Simulado em andamento — menu oculto durante a prova</div>}
  <aside aria-label="Barra lateral" onMouseEnter={()=>{ cancelarRecolherSidebar(); if(sidebarRecolhida) setSidebarHover(true); }}
   onMouseLeave={()=>{ if(sidebarRecolhida && sidebarHover){ cancelarRecolherSidebar();
     sidebarTimer.current = window.setTimeout(()=>setSidebarHover(false),3000); } }}
   className={`sidebar-app fixed inset-y-0 left-0 z-40 flex-col bg-transparent ${emProvaSimulado?"hidden":"hidden lg:flex"} ${sidebarVisualRecolhida?"sidebar-recolhida w-[72px]":"w-[272px]"}`}>
   <div className={`flex shrink-0 items-center gap-2 pb-4 pt-5 ${sidebarVisualRecolhida?"flex-col px-2":"px-4"}`}>
    <button onClick={()=>setMostrarLanding(true)} title="Página inicial do Editalize" aria-label="Página inicial do Editalize"
     className="flex min-w-0 flex-1 items-center gap-3 rounded-xl text-left">
     <img src="/icon.svg" alt="" aria-hidden width={36} height={36} className="h-9 w-9 shrink-0 rounded-xl" />
     <span className="sidebar-texto min-w-0 flex-1 overflow-visible">
      <span className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[17px] font-extrabold leading-tight tracking-tight text-slate-900">Editalize</span>
      <span title={rotuloConcurso(concurso)} className="sidebar-subtitulo block truncate text-[12px] leading-snug text-slate-500">{rotuloConcurso(concurso)}</span>
     </span>
    </button>
    <button onPointerDown={e=>{ if(e.pointerType==="mouse" && e.button===0) alternarSidebar(); }}
     onClick={e=>{ if(e.detail===0) alternarSidebar(); }}
     aria-label={sidebarRecolhida?"Expandir menu lateral":"Encurtar menu lateral, só ícones"}
     title={sidebarRecolhida?"Expandir menu":"Encurtar menu (só ícones)"}
     className="grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 transition hover:bg-blue-50 hover:text-blue-600">
     <PanelLeft size={18}/>
    </button>
   </div>
   <nav aria-label="Menu principal" className="sidebar-rolagem min-h-0 flex-1 overflow-y-auto px-3 pb-3">
    {([["", ["painel","desempenho","objetivos","topicos","revisoes","vespera"]],
       ["Ferramentas",["planejamento","sessoes","mural","estante"]],
       ["Estudo ativo",["acervo","flashcards","resolver","offline","provas","simulado","erros","importar","edital"]]] as [string,View[]][]).map(([grupo,ids])=>(
     <div key={grupo} className="mt-4 first:mt-1">
      {grupo&&<div className="menu-grupo px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-600">{grupo}</div>}
      <div className="space-y-0.5">
       {ids.filter(id=>!prefsAparencia.modulosOcultos.includes(id)).map(id=>{ const item = navItems.find(n=>n[0]===id)!; const Icon = item[2]; return (
        <button key={id} data-tour={`nav-${id}`} onClick={()=>setView(id)} data-rotulo={item[1]} title={sidebarVisualRecolhida?item[1]:undefined} aria-label={item[1]} aria-current={view===id?"page":undefined}
         className={`menu-item flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left ${view===id?"ativo":""}`}>
         <span className="grid w-6 shrink-0 place-items-center"><Icon size={18}/></span><span className="menu-nome min-w-0 flex-1 leading-tight">{item[1]}</span>
         {id==="revisoes" && revisoesVencidas!==null && revisoesVencidas>0 &&
          <span className={`menu-badge shrink-0 rounded-full px-2 py-0.5 text-[11px] font-extrabold ${view===id?"bg-white text-violet-700":"bg-violet-600 text-white"}`}>{revisoesVencidas}</span>}
         {id==="flashcards" && flashcardsVencidos>0 &&
          <span aria-label={`${flashcardsVencidos} flashcards vencidos`} className={`menu-badge shrink-0 rounded-full px-2 py-0.5 text-[11px] font-extrabold ${view===id?"bg-white text-violet-700":"bg-violet-600 text-white"}`}>{flashcardsVencidos}</span>}
         {id==="offline" && pendentesOffline+recusadasOffline>0 &&
          <span aria-label={`${pendentesOffline+recusadasOffline} respostas offline aguardando`} className={`menu-badge shrink-0 rounded-full px-2 py-0.5 text-[11px] font-extrabold ${view===id?"bg-white text-violet-700":"bg-violet-600 text-white"}`}>{pendentesOffline+recusadasOffline}</span>}
        </button>); })}
      </div>
     </div>))}
   </nav>
   <div className={`sidebar-rodape border-t border-slate-100 p-3 ${sidebarVisualRecolhida?"space-y-0":"space-y-2"}`}>
    <button onClick={()=>mudarTema(proximoTema)} data-rotulo={`Tema: ${temaLabel}`} title={`Tema atual: ${temaLabel}. Toque para ${proximoTema==="claro"?"Claro":proximoTema==="escuro"?"Escuro":"Automático (segue o aparelho)"}.`} aria-label={`Tema atual ${temaLabel}. Toque para trocar.`} className={`sidebar-tema flex min-w-0 items-center gap-2 overflow-hidden rounded-xl text-sm font-medium text-slate-600 hover:bg-blue-50 ${sidebarVisualRecolhida?"mx-auto h-11 w-11 justify-center px-0 py-0":"w-full px-3 py-2"}`}>{temaIcon} <span className="sidebar-texto min-w-0 whitespace-nowrap">Tema: {temaLabel}</span></button>
    <div className={`flex ${sidebarVisualRecolhida?"flex-col items-center gap-1.5":"gap-2"}`}>
    <button aria-haspopup="dialog" onClick={()=>abrirConta("entrar")} aria-label={usuario?"Minha conta":"Entrar ou criar conta"} title={sidebarVisualRecolhida?(usuario?"Minha conta":"Entrar"):undefined} className={`flex min-w-0 items-center gap-2 overflow-hidden rounded-2xl bg-blue-600 text-left text-white transition hover:bg-blue-700 ${sidebarVisualRecolhida?"h-11 w-11 flex-none justify-center px-0 py-0":"flex-1 px-2.5 py-2.5"}`}>
     <span aria-hidden className="grid h-8 w-8 shrink-0 place-items-center overflow-hidden rounded-full bg-white/20 text-sm font-extrabold">{usuario?.foto ? <img src={usuario.foto} alt="" className="h-full w-full object-cover"/> : usuario ? inicialConta : <CircleUserRound size={18}/>}</span>
     <span className="sidebar-texto min-w-0 flex-1">
      <span className="block text-[14px] font-semibold leading-tight [display:-webkit-box] [-webkit-box-orient:vertical] [-webkit-line-clamp:2] [overflow-wrap:anywhere]">{usuario ? (nomeProprio(usuario.nome) || usuario.email) : "Entrar ou criar conta"}</span>
      <span className="sidebar-subtitulo block text-[12px] leading-snug text-white/85">{usuario ? "Minha conta" : "Visitante · dados deste aparelho"}</span>
     </span>
    </button>
    <button aria-haspopup="dialog" onClick={abrirConfiguracoes} aria-label="Configurações do site e conector para IA" title="Configurações" className="sidebar-engrenagem group grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-blue-600 text-white transition hover:bg-blue-700"><Settings size={18} strokeWidth={1.9} className="drop-shadow transition-transform duration-500 ease-out group-hover:rotate-[60deg] group-active:rotate-90"/></button>
    </div>
   </div>
  </aside>
  {/* topo enxuto no celular (a lateral vira menu inferior) */}
  <header className={`cabecalho-mobile-app sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur lg:hidden ${emProvaSimulado?"hidden":""}`}>
   <div className="flex min-h-[57px] items-center justify-between gap-1.5 px-3 py-1.5 sm:px-4">
    <button onClick={()=>setMostrarLanding(true)} title="Página inicial do Editalize" aria-label="Página inicial do Editalize"
     className="flex min-h-11 min-w-0 shrink items-center gap-2 rounded-xl text-left">
     <img src="/icon.svg" alt="" aria-hidden width={36} height={36} className="h-9 w-9 shrink-0 rounded-xl" />
     <span className="truncate whitespace-nowrap text-[15px] font-extrabold tracking-tight text-slate-900 sm:text-[16px]">Editalize</span>
    </button>
    <div className="flex shrink-0 items-center gap-2">
     <button onClick={()=>mudarTema(proximoTema)} aria-label={`Tema ${temaLabel}. Toque para trocar.`} className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-700">{temaIcon}</button>
     <div className="flex min-h-[44px] shrink-0 items-center overflow-hidden rounded-full bg-blue-600 text-white">
      <button aria-haspopup="dialog" onClick={()=>abrirConta("entrar")} aria-label={usuario?"Minha conta":"Entrar"} className="flex min-h-[44px] items-center gap-1.5 py-2.5 pl-2.5 pr-1 text-[13px] font-semibold transition hover:bg-blue-700 sm:pl-3.5"><CircleUserRound size={16} className="shrink-0"/><span className="max-w-[24vw] truncate sm:max-w-[38vw]">{usuario ? (nomeProprio(usuario.nome).split(" ")[0] || "Minha conta") : "Entrar"}</span></button>
      <button aria-haspopup="dialog" onClick={abrirConfiguracoes} aria-label="Configurações do site e conector para IA" title="Configurações" className="group grid h-11 w-11 shrink-0 place-items-center border-l border-white/25 bg-white/10 shadow-[inset_0_1px_0_rgba(255,255,255,0.35)] transition hover:bg-white/20"><Settings size={17} strokeWidth={1.9} className="drop-shadow transition-transform duration-500 ease-out group-hover:rotate-[60deg] group-active:rotate-90"/></button>
     </div>
    </div>
   </div>
  </header>
  <div id="conteudo-app" className={`conteudo-app ${emProvaSimulado?"":sidebarVisualRecolhida?"lg:pl-[72px]":"lg:pl-[272px]"}`}>
   <div className={`conteudo-interno w-full px-3 pb-32 sm:px-5 lg:px-5 lg:pb-36 2xl:px-6 ${view==="acervo"?"pt-2 sm:pt-2.5 lg:pt-3":"pt-2 sm:pt-5 lg:pt-6"}`}>
   {!emProvaSimulado && <div className={`barra-topo sticky top-0 z-30 flex items-center gap-3 px-1 sm:gap-4 ${view==="painel"&&concurso?"barra-hoje ":""}${view==="acervo"?"mb-1 py-0.5":"mb-1.5 py-0.5 sm:mb-2.5 sm:py-1.5"}`}>
    {view==="painel"
      ? <span aria-hidden className="titulo-topo shrink-0">{shortLabel[view] || "Hoje"}</span>
      : <h1 className="titulo-topo shrink-0">{shortLabel[view] || navItems.find(n=>n[0]===view)?.[1] || "Editalize"}</h1>}
    <button aria-haspopup="dialog" data-tour="busca-topo" onClick={()=>setBuscaAberta(true)} aria-label="Buscar em lei, questões, grifos, mapas e tópicos"
     className="ml-auto grid h-11 w-11 shrink-0 place-items-center rounded-full border border-slate-200 bg-white/95 text-slate-500 shadow-sm transition hover:border-violet-300 hover:text-slate-700 sm:mx-auto sm:flex sm:min-h-[44px] sm:w-full sm:max-w-[560px] sm:min-w-0 sm:flex-1 sm:items-center sm:gap-2 sm:px-3.5 sm:text-left sm:text-[13.5px]">
     <Search size={17} className="shrink-0 text-slate-400"/>
     <span className="hidden min-w-0 flex-1 truncate sm:block">Buscar lei, questão, tópico, mapa…</span>
     <span className="hidden shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 lg:block">Ctrl+K</span>
    </button>
    <button aria-haspopup="dialog" data-tour="tutorial" onClick={()=>setTourAberto(true)} aria-label="Tutorial: tour guiado pelo site" title="Tutorial — tour guiado"
     className="grid h-[44px] w-[44px] shrink-0 place-items-center rounded-full border border-slate-200 bg-white/95 text-violet-600 shadow-sm transition hover:border-violet-300 hover:bg-violet-50">
     <CircleHelp size={18}/>
    </button>
   </div>}
   <section id="conteudo-tela" tabIndex={-1} className="min-w-0 space-y-2.5 outline-none sm:space-y-3.5">
   {Object.keys(errosRede).length>0 && <div role="status" className="banner-rede flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1 text-[13px] leading-5 text-amber-900">
         <CloudOff size={15} className="shrink-0"/>
         <span className="min-w-0 flex-1">{Object.values(errosRede)[0]}</span>
         <button onClick={tentarDeNovoRede} className="inline-flex min-h-[44px] shrink-0 items-center gap-1 px-1.5 text-[13px] font-bold underline-offset-4 hover:underline"><RefreshCw size={14}/> Tentar de novo</button>
       </div>}

   {view==="painel" && <>
    {claimMsg && <div role="status" className="flex items-start justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900"><span>{claimMsg}</span><button aria-label="Fechar aviso" onClick={()=>setClaimMsg("")} className="grid h-11 w-11 shrink-0 place-items-center"><X size={16}/></button></div>}
    {(()=>{ const h=new Date().getHours(); const saud=h<12?"Bom dia":h<18?"Boa tarde":"Boa noite";
      const nomeBruto=(usuario?.nome||"").trim().split(/\s+/)[0]; const nome=nomeBruto?nomeBruto.charAt(0).toUpperCase()+nomeBruto.slice(1):"";
      const atalho="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-2 text-[13px] font-semibold text-slate-700 shadow-sm transition hover:border-violet-300 hover:text-violet-800";
      const selo="rounded-full bg-violet-600 px-1.5 py-px text-[11px] font-extrabold leading-tight text-white";
      return <div className="cabecalho-hoje rounded-2xl border border-slate-200/80 bg-white p-3.5 shadow-sm sm:p-4">
       <div className="flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
        <h1 className="min-w-0 break-words text-[20px] font-extrabold leading-tight tracking-tight text-slate-900 sm:text-[22px]">{saud}{nome?`, ${nome}`:""}</h1>
        <span className="text-xs font-medium leading-5 text-slate-500">{dataCompleta(isoLocal())}</span>
       </div>
       {concurso?.dataProva && <p className="mt-0.5 text-[13px] leading-5 text-slate-600"><b className="text-violet-700">{diasAteProva(concurso)<0?"Data prevista já passou — confira o edital oficial":diasAteProva(concurso)===0?"Prova prevista para hoje":diasAteProva(concurso)===1?"Falta 1 dia para a prova prevista":`Faltam ${diasAteProva(concurso)} dias para a prova prevista`}</b> <span className="text-slate-500">(previsão)</span>{concurso?.horasDia && concurso.horasDia>0 ? <span> · meta de {String(concurso.horasDia).replace(".",",")}h por dia</span> : null}</p>}
       {!contaSemEdital && <nav aria-label="Atalhos do dia" className="mt-2.5 flex flex-wrap gap-1.5 border-t border-slate-100 pt-2.5">
        <button onClick={()=>setView("revisoes")} className={atalho}><Repeat size={15}/> Revisões{revisoesVencidas!==null && revisoesVencidas>0 && <span className={selo}>{revisoesVencidas}</span>}</button>
        <button onClick={()=>setView("flashcards")} className={atalho}><NotebookTabs size={15}/> Flashcards{flashcardsVencidos>0 && <span className={selo}>{flashcardsVencidos}</span>}</button>
        <button onClick={()=>setView("resolver")} className={atalho}><ListChecks size={15}/> Questões</button>
        <button onClick={()=>setView("offline")} className={atalho}><CloudOff size={15}/> Offline{pendentesOffline+recusadasOffline>0 && <span className={selo}>{pendentesOffline+recusadasOffline}</span>}</button>
        <button onClick={()=>setView("planejamento")} className={atalho}><CalendarRange size={15}/> Planejamento</button>
       </nav>}
      </div>; })()}
    {contaSemEdital || (!concurso && bancoZerado)
      ? <div className="rounded-2xl border-2 border-violet-300 bg-violet-50 p-4 shadow-sm sm:p-5">
          <div className="text-lg font-extrabold text-slate-900">{contaSemEdital ? "Sua conta está zerada" : "Comece por aqui"}</div>
          <p className="mt-1 text-sm leading-6 text-slate-600">{contaSemEdital ? "Nenhuma matéria vem pronta: as matérias só aparecem do edital que você escolher ou importar. Sem edital escolhido, não há bloco, matéria do dia nem fila." : <>1. Cadastre seu concurso e as matérias do edital. 2. Cadastre suas questões importando seu material. Aí o Hoje monta sua fila do dia.</>}</p>
          <div className="mt-3 grid grid-cols-1 gap-2 min-[430px]:grid-cols-2">
            <button onClick={abrirConcurso} className="inline-flex min-h-[44px] items-center justify-center rounded-xl bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800">{contaSemEdital ? "Escolher meu edital" : "Cadastrar meu concurso"}</button>
            <button onClick={()=>setView("importar")} className="inline-flex min-h-[44px] items-center justify-center rounded-xl border border-violet-300 bg-white px-4 py-2.5 text-sm font-bold text-violet-800 hover:bg-violet-100">Importar meu material</button>
          </div>
          <button onClick={()=>setView("importar")} className="mt-2 inline-flex min-h-[44px] items-center text-sm font-semibold text-violet-700 underline-offset-4 hover:underline">ou importar meu material</button>
        </div>
      : <>
          {!concurso && <div className="rounded-2xl border-2 border-violet-300 bg-violet-50 p-4 shadow-sm">
            <div className="font-extrabold text-slate-900">Qual é o seu concurso?</div>
            <p className="mt-1 text-sm leading-6 text-slate-600">Cadastre seu concurso e as matérias do seu edital. Sem isso, nenhum cronograma é gerado.</p>
            <button onClick={abrirConcurso} className="mt-3 inline-flex min-h-[44px] items-center rounded-full bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800">Cadastrar meu concurso e matérias</button>
          </div>}
          {demoBanner}
        </>}
    {!contaSemEdital && proximoBloco && (disciplinaDoDia || proximoBloco.disciplina) && (()=>{ const hojeMin = logSessoes[diaISO()]||0;
      const semanaMin = Object.entries(logSessoes).filter(([d,v])=>{ const t=new Date(d+"T12:00:00").getTime();
        // Ultimos 7 dias corridos ate hoje: dia futuro e valor invalido
        // nao entram (antes amanha somava e um NaN zerava a leitura).
        return Number.isFinite(t) && Number.isFinite(v) && v>0 && d<=diaISO() && Date.now()-t < 7*86400000; }).reduce((n,[,v])=>n+v,0);
      const rodando = !!timerSessao && timerSessao.rodando && timerSessao.faseIdx<FASES_MIN.length;
      const pausado = !!timerSessao && !timerSessao.rodando && timerSessao.faseIdx<FASES_MIN.length;
      const pedir = (evento:string, rotulo:string) => { const antes = timerSessao?.rodando;
        window.dispatchEvent(new Event(evento));
        window.setTimeout(()=>{ try{ const e=JSON.parse(localStorage.getItem(`bancoiq_cronometro_estudos_${donoOffline}`)||"null");
          if(evento!=="bancoiq:iniciar-timer" && !!e?.rodando===!!antes && !!e===!!timerSessao)
            setSessaoMsg(`Para ${rotulo}, toque na bolinha do cronômetro — ela comanda a sessão.`); }catch{} },700); };
      return <div className="card-interativo rounded-2xl bg-white p-4 shadow-sm sm:p-[18px]">
       <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <div className="min-w-0 flex-1 basis-56">
         <div className="text-[11px] font-bold uppercase tracking-wider text-blue-600">Próximo bloco · cronograma do dia</div>
         <div className="mt-0.5 break-words text-lg font-extrabold leading-snug text-slate-900">{disciplinaDoDia || proximoBloco.disciplina}</div>
         <p className="mt-0.5 text-xs leading-5 text-slate-500">{concurso?.preset==="dpe-pb" && proximoBloco.cronograma
           ? proximoBloco.cronograma.data===isoLocal()
             ? `${proximoBloco.cronograma.fase} · bloco de hoje do cronograma${proximoBloco.pendencia?` · pendência de ${proximoBloco.pendencia.data.slice(8)}/${proximoBloco.pendencia.data.slice(5,7)} abaixo`:""}`
             : `${proximoBloco.cronograma.fase} · próximo bloco do cronograma (hoje já respondido)${proximoBloco.pendencia?` · pendência de ${proximoBloco.pendencia.data.slice(8)}/${proximoBloco.pendencia.data.slice(5,7)} abaixo`:""}`
           : concurso ? `Matéria de hoje do seu concurso (${rotuloConcurso(concurso)}), girando as disciplinas do edital.` : "Configure seu concurso para a matéria do dia sair do seu edital."}</p>
        </div>
        <div className="flex gap-4 text-center sm:gap-5" role="group" aria-label="Tempo de estudo registrado">
         <div><div className="text-lg font-extrabold tabular-nums text-slate-900 sm:text-xl">{hojeMin?fmtMinutos(hojeMin):"—"}</div>
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">cronômetro hoje</div></div>
         <div><div className="text-lg font-extrabold tabular-nums text-slate-900 sm:text-xl">{semanaMin?fmtMinutos(semanaMin):"—"}</div>
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">cronômetro · 7 dias</div></div>
        </div>
        <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:flex-wrap sm:items-center">
         {!timerSessao || timerSessao.faseIdx>=FASES_MIN.length
           ? <button onClick={()=>pedir("bancoiq:iniciar-timer","iniciar")} className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-full bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-700"><Play size={16}/> Iniciar sessão</button>
           : rodando
           ? <button onClick={()=>pedir("bancoiq:pausar-timer","pausar")} className="inline-flex min-h-[44px] items-center gap-2 rounded-full border-2 border-amber-700 bg-white px-5 py-2.5 text-sm font-bold text-amber-800 hover:bg-amber-50"><Pause size={16}/> Pausar · rodando</button>
           : <button onClick={()=>pedir("bancoiq:retomar-timer","continuar")} className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-blue-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-blue-700"><Play size={16}/> Continuar · pausado</button>}
         <button onClick={()=>{setSubjectFilter(disciplinaDoDia || proximoBloco.disciplina); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}} className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border border-blue-300 px-4 py-2.5 text-sm font-semibold text-blue-600 hover:bg-blue-50">Questões do bloco</button>
         {(rodando||pausado) && <button onClick={()=>pedir("bancoiq:encerrar-timer","encerrar")} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full px-3 py-2.5 text-sm font-semibold text-slate-500 underline-offset-4 hover:bg-slate-50 hover:underline">Encerrar e gravar</button>}
        </div>
       </div>
       <details className="mt-3 border-t border-slate-200/80 py-1">
         <summary className="flex min-h-[44px] cursor-pointer items-center text-xs font-bold text-slate-800">Como ler os números</summary>
         <p className="max-w-3xl pb-1.5 text-[13px] leading-6 text-slate-600"><b>Cronômetro</b> é só a sessão encerrada neste aparelho. <b>Tempo em questões</b> (cartão abaixo) vem das questões/sessões registradas — são fontes diferentes, <b>não somam</b>. <b>Blocos do dia</b> é o cronograma; <b>Fila do dia</b> é o plano de revisões e pontos fracos dentro da sua meta. Sessão em ciclos de 50 min + 10 de descanso.</p>
        </details>
       {concurso?.preset==="dpe-pb" && proximoBloco.reagendado && <p className="mt-3 rounded-xl bg-slate-50 px-3.5 py-2.5 text-[13px] font-medium leading-6 text-slate-600">Bloco reagendado para {proximoBloco.reagendado.para.slice(8)}/{proximoBloco.reagendado.para.slice(5,7)}: <b>{proximoBloco.reagendado.bloco.principal.split(" — ")[0]}</b> (de {proximoBloco.reagendado.dataOrigem.slice(8)}/{proximoBloco.reagendado.dataOrigem.slice(5,7)}, {proximoBloco.reagendado.tipo==="parcial"?"parcial":"não estudado"}) — sem perguntar de novo daquele dia.</p>}
       {concurso?.preset==="dpe-pb" && proximoBloco.cronograma && [proximoBloco.pendencia, proximoBloco.cronograma.data===isoLocal()?proximoBloco.cronograma:null].filter(Boolean).map((cron:any)=>{ const atrasado = cron.data < isoLocal();
         const disciplinaHoje = proximoBloco.hojeCronograma
           ? (proximoBloco.hojeCronograma.disciplinaPrincipal || proximoBloco.hojeCronograma.principal.split(" — ")[0]) : "";
         return <div key={cron.data} className={`mt-3 rounded-xl border p-3 ${atrasado?"border-amber-300 bg-amber-50":"border-slate-200 bg-slate-50"}`}>
          <p className="max-w-3xl text-sm leading-6 text-slate-700">{atrasado
            ? <><b>Pendência do cronograma — {cron.dia} {cron.data.slice(8)}/{cron.data.slice(5,7)} · {cron.principal.split(" — ")[0]}.</b> Este dia ficou para trás sem resposta e não é o bloco de hoje. {proximoBloco.atrasados>1?`(${proximoBloco.atrasados} dias sem resposta, um por vez.) `:""}Você estudou este dia?</>
            : <>Você estudou hoje? <b>{cron.principal.split(" — ")[0]}</b></>}</p>
          <div className="mt-2 grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
           <button onClick={()=>{registrarSim(cron.data); zerarParaDiaNovo(); sincronizarCronograma(marcarDiaCronograma(donoOffline,cron.data,true)); setDesfazerNao(null); setProximoBloco(lerProximoBloco(donoOffline, concurso)); setSessaoMsg(`Registrado na sua evolução: dia ${numeroDiaCronograma(cron.data)} concluído${atrasado?", sem mexer no bloco de hoje":" e já passei para o próximo bloco"}, sem dobrar a carga. Essa pergunta não volta.`);}}
             className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border-2 border-emerald-700 bg-white px-4 py-2.5 text-sm font-bold text-emerald-800 hover:bg-emerald-50"><CheckCircle2 size={16}/> Sim</button>
           <button onClick={()=>{registrarNaoEstudou(cron.data); setDesfazerNao(cron.data); setProximoBloco(lerProximoBloco(donoOffline, concurso)); setSessaoMsg(`Registrado: não estudou. Não entrou na sua evolução${atrasado?" e o bloco de hoje segue o do cronograma":"; já passei para o próximo bloco"}. A matéria foi reagendada para outro dia e esta pergunta não volta. Se foi clique acidental, use Desfazer.`);}}
             className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border-2 border-slate-400 bg-white px-4 py-2.5 text-sm font-bold text-slate-800 hover:bg-slate-50">Não</button>
           <button onClick={()=>{const reg=registrarParcial(cron.data); zerarParaDiaNovo(); setDesfazerNao(null); setProximoBloco(lerProximoBloco(donoOffline, concurso)); setSessaoMsg(`Dia ${numeroDiaCronograma(cron.data)} registrado como PARCIAL (${reg?`${reg.blocosFeitos.length} bloco(s) feito(s), ${reg.minutosRegistrados} min registrados`:"sem blocos/tempo registrados"}), sem fingir completo${atrasado?", sem mexer no bloco de hoje":". Já passei para o próximo bloco"}. A matéria foi reagendada para outro dia e esta pergunta não volta.`);}}
             className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border border-slate-300 bg-white px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50">Estudei parcialmente</button>
           {proximoBloco.atrasados>1 && <button onClick={()=>{diasAnterioresPendentes(isoLocal(),concluidosEfetivosCronograma(donoOffline),respondidosCronograma(donoOffline)).forEach(d=>registrarNaoEstudou(d.data)); setDesfazerNao(null); setProximoBloco(lerProximoBloco(donoOffline, concurso)); setSessaoMsg(`Dias atrasados registrados como não estudados, sem entrar na evolução. As matérias foram reagendadas e essas perguntas não voltam. Você está no bloco de hoje${disciplinaHoje?` · ${disciplinaHoje}`:""}.`);}}
             className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border border-slate-300 bg-white px-3 py-2.5 text-sm font-semibold text-slate-600 hover:bg-slate-50">Pular atrasados sem contar evolução</button>}
           {desfazerNao && <button onClick={()=>{removerNaoEstudou(desfazerNao); setDesfazerNao(null); setProximoBloco(lerProximoBloco(donoOffline, concurso)); setSessaoMsg("Registro desfeito. O bloco voltou, do jeito que estava.");}}
             className="inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full border-2 border-blue-700 bg-white px-4 py-2.5 text-sm font-bold text-blue-800 hover:bg-blue-50"><RotateCcw size={16}/> Desfazer — foi clique acidental</button>}
          </div>
         </div>; })}
       {concurso?.preset==="dpe-pb" && proximoBloco.cronograma && <><h3 className="mt-4 text-sm font-extrabold text-slate-900">Blocos do dia</h3>
       <div className="mt-2 grid auto-rows-fr grid-cols-2 gap-2 text-[13px] leading-5 sm:grid-cols-4 sm:text-sm sm:leading-6">
        <div className="col-span-2 h-full rounded-xl border border-slate-200/80 bg-slate-50/60 p-3 sm:col-span-1"><b>75 min · Principal</b><span className="block text-slate-600">{proximoBloco.cronograma.principal}</span></div>
        <div className="h-full rounded-xl border border-slate-200/80 bg-slate-50/60 p-3"><b>60 min · Manutenção</b><span className="block text-slate-600">{proximoBloco.cronograma.manutencao}</span></div>
        <div className="h-full rounded-xl border border-slate-200/80 bg-slate-50/60 p-3"><b>30 min · Português</b><span className="block text-slate-600">{proximoBloco.cronograma.portugues}</span></div>
        <div className="h-full rounded-xl border border-slate-200/80 bg-slate-50/60 p-3"><b>15 min · Fechamento</b><span className="block text-slate-600">Lista de erros com lei e artigo. Execução: {proximoBloco.cronograma.execucao}</span>
        </div>
       </div></>}
       {sessaoMsg && <p role="status" className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs font-medium leading-5 text-slate-600">{sessaoMsg}</p>}
      </div>; })()}
    {!contaSemEdital && <TelaHoje key={authToken||"visitante"} api={API} authToken={authToken} acoes={acoesCockpit} presetDpe={concurso?.preset==="dpe-pb"} disciplinaGenerica={disciplinaDoDia} materiasEdital={EDITAL.filter(d=>d!=="A classificar")} metaLocalMin={concurso?.horasDia && concurso.horasDia > 0 ? concurso.horasDia * 60 : 0}/>}
    {!contaSemEdital && !bancoZerado && <div>
     <div className={card}><h2 className="font-bold">Distribuição do acervo por disciplina</h2>
      <p className="mt-0.5 text-xs text-slate-500">Barra proporcional à disciplina com mais questões; toque para resolver.</p>
      {!loaded?<div className="mt-4 space-y-3" role="status" aria-label="Carregando distribuição do acervo">{[0,1,2,3].map(i=><div key={i} className="h-4 animate-pulse rounded bg-slate-200"/>)}</div>
      :bySubject.length&&!isDemo?<div className="mt-3 grid gap-x-5 gap-y-1 xl:grid-cols-2">{bySubject.map(([s,n])=>{ const maior=Math.max(1,...bySubject.map(([,x])=>x));
        const share=base.length?Math.round(n/base.length*100):0;
        return <button key={s} onClick={()=>{setSubjectFilter(s); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}}
         title={`${s}: ${plural(n,"questão","questões")} (${share}% do acervo). Toque para resolver.`}
         className="grafico-disciplina group block w-full min-w-0 rounded-xl px-2 py-1.5 text-left transition">
         <span className="flex items-baseline justify-between gap-2 text-sm">
          <span className="min-w-0 break-words font-medium text-slate-700 transition group-hover:font-bold group-hover:text-slate-900">{s}</span>
          <b className="shrink-0 tabular-nums text-slate-900">{fmtNum(n)} <span className="text-xs font-semibold text-slate-600">· {share}%</span></b></span>
         <span className="mt-1 block h-2 overflow-hidden rounded-full bg-slate-100">
          <span className="block h-full rounded-full bg-blue-500 transition-all group-hover:bg-blue-600" style={{width:`${Math.max(2,Math.round(n/maior*100))}%`}}/></span>
        </button>; })}</div>
      :<p className="mt-3 text-sm text-slate-500">Importe seu material para ver a distribuição.</p>}</div>
    </div>}
   </>}

   {view==="offline" && <div className="mx-auto w-full max-w-4xl">{offlineCard}</div>}

   {view==="topicos" && <>{demoBannerCompacto}<TelaTopicos key={`${authToken||"visitante"}|${bancoStatus?.base_ativada?"base":"sem-base"}`} api={API} authToken={authToken} preset={presetAtual} acoes={acoesCockpit} abrir={abrirTopico} disciplinaInicial={abrirDisciplina}/></>}

   {view==="resolver" && <>
    {demoBannerCompacto}
    {!loaded && <div className={card} role="status" aria-label="carregando questões"><p className="text-sm font-medium text-slate-600">Carregando questões…</p><div className="mt-3 space-y-2" aria-hidden="true">{[0,1,2].map(i=><div key={i} className="h-3.5 animate-pulse rounded bg-slate-200"/>)}</div></div>}
    {loaded && !started && <div className={`${card} w-full border-violet-300 shadow-md ring-1 ring-violet-100`}>
     {poolIds && <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900"><span><b>{poolTitle || "Seleção personalizada"}</b> · {plural(pool.length,"questão","questões")}</span><button className="text-xs font-semibold underline" onClick={()=>{setPoolIds(null);setPoolTitle("");setPoolAplicaModo(false);}}>Limpar seleção</button></div>}
     <div className="flex flex-wrap items-center gap-3">
      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-violet-700 text-white"><ListChecks size={20}/></span>
      <div className="min-w-0 flex-1">
       <h2 className="text-lg font-extrabold leading-tight text-slate-900">Monte sua sessão</h2>
       <p className="mt-0.5 text-sm leading-5 text-slate-600">{plural(availableCount,"questão disponível","questões disponíveis")} {sessionSize!=="all"&&availableCount>Number(sessionSize)?` — sessão de ${plural(Number(sessionSize),"questão","questões")}`:""} · 3 min cada.</p>
      </div>
      {(usandoOffline || pendentesOffline+recusadasOffline>0) && <button onClick={()=>setView("offline")} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-bold text-amber-900"><CloudOff size={15}/> {usandoOffline?"Pacote offline em uso":"Respostas offline aguardando"}</button>}
     </div>
     <div className={`mt-3 grid grid-cols-2 gap-2 sm:mt-4 sm:gap-3 ${poolIds?"hidden":""}`}>
      <label className="block text-sm font-medium text-slate-700">Arquivo
       <select value={fileFilter} onChange={e=>{setFileFilter(e.target.value);setSubjectFilter("all");setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">Todos os arquivos ({fmtNum(base.length)})</option>{filesWithQuestions.map(f=><option key={f.id} value={String(f.id)}>{nomeAmigavel(f.original_name)} ({fmtNum(f.n)})</option>)}</select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Disciplina
       <select value={subjectFilter} onChange={e=>{setSubjectFilter(e.target.value);setPoolIds(null);setPoolTitle("");setPoolAplicaModo(false);setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">Todas ({fmtNum(byFile.length)})</option>{subjects.map(s=>{ const n=contaDisciplina(s); return <option key={s} value={s} disabled={n===0}>{s==="A classificar"?"Sem assunto (já contadas nas disciplinas)":s} ({n===0?"sem questões":fmtNum(n)})</option>; })}</select>
      </label>
     </div>
     {!poolIds && fileFilter!=="all" && <p className="mt-3 text-xs text-slate-500">Você vai responder só as questões deste arquivo, na ordem em que aparecem nele.</p>}
     <div className="mt-2 grid grid-cols-2 gap-2 sm:mt-3 sm:grid-cols-3 sm:gap-3">
      <label className="block text-sm font-medium text-slate-700">Tamanho
       <select value={sessionSize} onChange={e=>setSessionSize(e.target.value as any)} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"><option value="10">10 questões</option><option value="20">20 questões</option><option value="50">50 questões</option><option value="all">Todas ({fmtNum(availableCount)})</option></select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Modo
       <select value={sessionMode} onChange={e=>setSessionMode(e.target.value as any)} disabled={!!poolIds && !poolAplicaModo} aria-describedby={poolIds && !poolAplicaModo ? "modo-bloqueado-motivo" : undefined} className="mt-1 block min-h-[44px] w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400 disabled:opacity-70"><option value="all">Todas as questões</option><option value="erros">Só meus erros ({historyEfetivo?fmtNum(pool.filter(x=>historyEfetivo.error_ids.includes(x.id)).length):"…"})</option><option value="nao">Só não respondidas ({historyEfetivo?fmtNum(pool.filter(x=>!historyEfetivo.answered_ids.includes(x.id)).length):"…"})</option></select>{poolIds && !poolAplicaModo && <span id="modo-bloqueado-motivo" className="mt-1.5 block text-xs font-normal leading-5 text-slate-500">Nesta seleção o modo não se aplica: a sessão usa só as questões selecionadas. Limpe a seleção para escolher o modo.</span>}
      </label>
      <label className="block text-sm font-medium text-slate-700">Nível
       <select value={nivelFilter} onChange={e=>{setNivelFilter(e.target.value as any);setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">Todos ({fmtNum(nivelCounts.all)})</option><option value="medio">Médio ({fmtNum(nivelCounts.medio)})</option><option value="superior">Superior ({fmtNum(nivelCounts.superior)})</option></select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Origem
       <select value={origemFilter} onChange={e=>{setOrigemFilter(e.target.value as any);setIndex(0)}} aria-label="Filtrar por origem das questões" className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"><option value="all">Todas ({fmtNum(origemCounts.all)})</option><option value="oficial" disabled={origemCounts.oficial===0}>Só oficiais ({fmtNum(origemCounts.oficial)})</option><option value="inedita" disabled={origemCounts.inedita===0}>Só inéditas ({fmtNum(origemCounts.inedita)})</option><option value="material" disabled={origemCounts.material===0}>Meu material ({fmtNum(origemCounts.material)})</option></select>
      </label>
      <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 self-end rounded-xl border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700"><input type="checkbox" className="h-5 w-5 shrink-0 accent-violet-600" checked={shuffleQuestions} onChange={e=>setShuffleQuestions(e.target.checked)} /> Embaralhar questões</label>
      <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 self-end rounded-xl border border-slate-300 px-3 py-2 text-sm font-medium text-slate-700"><input type="checkbox" className="h-5 w-5 shrink-0 accent-violet-600" checked={shuffleAlternatives} onChange={e=>setShuffleAlternatives(e.target.checked)} /> Embaralhar alternativas</label>
     </div>
     
     {availableCount===0 && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{poolIds && !poolAplicaModo ? "Nenhuma questão desta seleção neste filtro. Troque o nível ou a origem, ou limpe a seleção." : sessionMode==="erros"?"Você ainda não tem erros registrados neste filtro. Responda questões primeiro ou troque o modo.":sessionMode==="nao"?"Você já respondeu todas as questões deste filtro. Troque o modo ou a disciplina.":(nivelFilter!=="all"?`Nenhuma questão de nível ${nivelFilter==="medio"?"médio":"superior"} neste filtro. Troque o nível ou a disciplina.`:"Nenhuma questão neste filtro.")}</p>}
     <div className="mt-3 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-2.5 sm:mt-4 sm:pt-3">
      <button onClick={startSession} disabled={!availableCount} className="flex h-12 min-h-[48px] flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-violet-700 px-5 py-0 font-bold text-white shadow-sm hover:bg-violet-800 disabled:opacity-40 sm:flex-none sm:min-w-[200px]"><Play size={18}/> Iniciar sessão</button>
      <span className="min-w-0 truncate text-sm text-slate-500">{availableCount?`${plural(sessionSize==="all"?availableCount:Math.min(availableCount,Number(sessionSize)),"questão","questões")} · 3 min cada`:"Ajuste os filtros para liberar o início."}</span>
     </div>
    </div>}
    {loaded && started && finished && <div className={`${card} w-full`}>
     <div className="text-xs font-semibold uppercase tracking-wider text-emerald-600">{session.total===0?"Sessão encerrada":partial?"Sessão encerrada (resultado parcial)":"Sessão concluída"}</div>
     <h2 className="titulo-tela mt-1.5">{session.total===0?"Nenhuma questão respondida":<>Você acertou {fmtNum(session.correct)} de {plural(session.total,"questão","questões")} ({pct(session.correct,session.total)}%)</>}</h2>{session.total===0&&<p className="mt-2 text-sm leading-6 text-slate-600">A sessão foi encerrada antes da primeira resposta, então não há resultado para mostrar. Nada foi registrado no seu histórico.</p>}
     {(usandoOffline || pendentesOffline>0) && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm font-semibold text-amber-900" role="status">Offline — {plural(pendentesOffline,"resposta guardada","respostas guardadas")} neste aparelho, sincronizam quando a internet voltar.</p>}
     <p className="mt-2 text-sm text-slate-600">Tempo da sessão: {Math.floor(sessionElapsed/60)}min {String(sessionElapsed%60).padStart(2,"0")}s{partial&&sessionQuestions.length>session.total?` · ${plural(sessionQuestions.length-session.total,"questão não respondida","questões não respondidas")}`:""}</p>
     {attempts.length>0 && <div className="mt-5"><div className="font-bold">Por disciplina</div><div className="mt-3 space-y-3">{Object.entries(attempts.reduce((m:Record<string,{t:number;c:number}>,a)=>{ m[a.subject]=m[a.subject]||{t:0,c:0}; m[a.subject].t++; if(a.correct)m[a.subject].c++; return m; },{})).map(([subj,v])=><div key={subj}><div className="flex justify-between text-sm"><span className="text-slate-700">{subj}</span><b>{v.c}/{v.t} ({pct(v.c,v.t)}%)</b></div><div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-emerald-500" style={{width:`${pct(v.c,v.t)}%`}}/></div></div>)}</div></div>}
     {attempts.some(a=>!a.correct) && <div className="mt-6"><div className="font-bold">Questões que você errou</div><div className="mt-3 divide-y divide-slate-100">{attempts.filter(a=>!a.correct).map(a=><div key={a.id} className="py-3"><div className="flex flex-wrap items-center gap-2"><span className="text-xs font-semibold uppercase tracking-wide text-blue-600">{a.subject}</span><SeloOrigem questao={a}/></div><div className="mt-1 line-clamp-2 text-sm text-slate-800">{a.statement}</div><div className="mt-1 text-xs text-slate-600">Sua resposta: <b className="text-red-700">{a.selected??"—"}</b> · Gabarito: <b className="text-emerald-700">{a.correctOption??"—"}</b></div></div>)}</div></div>}
     <div className="mt-6 flex flex-wrap gap-3">{attempts.some(a=>!a.correct)&&<button onClick={()=>redoQuestions(attempts.filter(a=>!a.correct).map(a=>a.id),"Revisar erros da sessão")} className="rounded-xl bg-red-600 px-5 py-3 text-sm font-semibold text-white hover:bg-red-700">Revisar erros</button>}<button onClick={startSession} className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white">Refazer sessão</button><button onClick={voltarMaterias} className="flex items-center gap-2 rounded-xl border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ArrowLeft size={16}/> Voltar às matérias</button></div>
    </div>}
    {loaded && started && !finished && q && <>
    <div id="cabecalho-questao" className="questao-topo-ref relative z-10 mx-auto flex w-full max-w-[1168px] scroll-mt-2 items-center gap-2 py-1 sm:gap-3 sm:py-2">
     <button onClick={requestVoltarMaterias} className="flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[13px] font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 active:bg-slate-100 sm:px-3"><ArrowLeft size={14}/> <span className="hidden sm:inline">Voltar às matérias</span><span className="sm:hidden">Voltar</span></button>
     <div className="min-w-0 flex-1"><div className="flex items-baseline justify-between gap-2 text-xs font-semibold text-slate-500"><h2 className="truncate text-[13px] font-bold text-slate-700">{reviewMode?"Revisão da questão":`Questão ${index+1} de ${activePool.length}`}</h2><span className="shrink-0 tabular-nums">{session.total?`${plural(session.total,"respondida","respondidas")} · ${pct(session.correct,session.total)}% de acerto`:"0 respondidas"}</span></div><div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-label={`Progresso na sessão: questão ${index+1} de ${activePool.length}`} aria-valuenow={activePool.length?Math.round((index+1)/activePool.length*100):0} aria-valuemin={0} aria-valuemax={100}><div className="h-full rounded-full bg-blue-600 transition-all" style={{width:`${activePool.length?(index+1)/activePool.length*100:0}%`}}/></div></div>
     {(usandoOffline || !online) && <span className="rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-bold text-amber-900" role="status">Offline — respostas serão sincronizadas{pendentesOffline?` (${plural(pendentesOffline,"pendente","pendentes")})`:""}</span>}
    </div>
    <div className="grid items-start gap-2.5 xl:grid-cols-[minmax(0,880px)_272px] xl:justify-center xl:gap-4">
     <div className="questao-cartao-ref min-w-0 rounded-2xl bg-white p-3.5 shadow-sm sm:p-6">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-2 sm:pb-3"><div className="min-w-0 flex-1"><div className="text-xs font-semibold uppercase tracking-wider text-blue-600 break-words">{q.subject}</div>{q.topic && q.topic.trim().toLowerCase()!==q.subject.trim().toLowerCase() && <h2 className="mt-0.5 break-words text-[15px] font-bold leading-snug text-slate-900 sm:mt-1 sm:text-base">{q.topic.replace(new RegExp(`^${q.subject.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}\s*[-–—:]\s*`,"i"),"")}</h2>}</div><div className="flex shrink-0 items-center gap-2">{phase==="answering"&&!reviewMode&&<button onClick={()=>setPaused(p=>!p)} title={paused?"Continuar":"Pausar"} aria-label={paused?"Continuar o tempo":"Pausar o tempo"} className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-slate-200 text-slate-700 hover:bg-slate-50">{paused?<Play size={18}/>:<Pause size={18}/>}</button>}<div title={overtime?"Tempo de 3 min ultrapassado":undefined} className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl px-2.5 py-2 font-mono text-base font-bold sm:gap-2 sm:px-3 sm:text-lg ${overtime?"timer-blink bg-red-600 text-white":paused?"bg-amber-50 text-amber-700":seconds<=30&&phase==="answering"?"bg-red-50 text-red-600":"bg-slate-100 text-slate-800"}`}><Clock3 size={18} className="hidden sm:block"/>{paused&&<span className="hidden font-sans text-xs sm:inline">Pausado</span>}{mmss}</div></div></div>
      {/* ciclo 35 (pedido Jon: questao pra baixo no celular): enunciado
          logo apos o cabecalho; leitura/selo/comentarios continuam na
          tela, entre enunciado e alternativas, sem esconder funcao. */}
      <div className="relative">
      <p data-anotacao-ancora={`q:${q.id}:enunciado`} className="enunciado-questao mt-2.5 w-full break-words text-slate-900 sm:mt-4"><TextoDestaque scope={`q:${q.id}:enunciado`} text={q.statement} rotulo={q.subject} /></p>
      <div data-marcador-ui className="questao-selos-ref leitura-compacta relative z-30 mt-2.5 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
       <LeituraQuestao api={API} questaoId={q.id} enunciado={q.statement}
        alternativas={displayLetters.map(letra=>({letra, texto:optionsByLetter[letra]||""}))}/>
       <div className="flex items-center gap-2"><SeloOrigem questao={q}/><BarraComentarios superficie={`q:${q.id}:superficie`} rotulo={q.subject} prefixoBusca={`q:${q.id}:`}/></div>
      </div>
      <AlternativasQuestao
        letras={displayLetters.filter(l=>optionsByLetter[l])}
        ancora={(l)=>`q:${q.id}:alt:${l}`}
        renderTexto={(l)=><TextoDestaque scope={`q:${q.id}:alt:${l}`} text={optionsByLetter[l]} rotulo={q.subject} />}
        marcada={phase==="answering"?marcada:selected}
        onMarcar={marcarAlternativa}
        cortadas={cortadas[q.id]||[]}
        onCortar={cortarAlternativa}
        bloqueado={answered}
        resultado={answered?{gabarito:q.correct_option,resposta:selected}:null} />
      {phase==="answering"&&!reviewMode&&<BotaoConfirmar marcada={marcada} onConfirmar={answer} />}
      {answered&&selected===null&&<div className="mt-3 rounded-lg bg-slate-100 px-4 py-2 text-xs text-slate-600">{reviewMode?"Modo revisão: nenhuma resposta sua nesta visualização.":"O tempo acabou e nenhuma alternativa foi marcada."}</div>}
      {answered&&showComment&&<BorraoGabarito questaoId={q.id}><div role="status" aria-live="polite" className="questao-feedback-ref mt-3 w-fit min-w-[min(100%,280px)] max-w-full rounded-2xl border border-emerald-200 bg-emerald-50 px-3.5 py-3 sm:mt-4 sm:px-5 sm:py-4"><div className="flex items-center justify-between gap-2"><div className="text-xs font-bold uppercase tracking-wider text-emerald-800">Gabarito comentado</div><span className="flex items-center gap-2"><span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-emerald-800">{reviewMode?"Revisão":selected===null?"Tempo esgotado":selected===q.correct_option?"Resposta correta":"Resposta incorreta"}</span><button onClick={()=>setShowComment(false)} aria-label="Fechar comentário" className="grid h-11 w-11 place-items-center rounded-full bg-white text-slate-600 hover:bg-slate-100"><X size={18}/></button></span></div><div className="mt-1.5 text-lg font-extrabold leading-tight text-emerald-800 sm:text-xl">Alternativa {q.correct_option || "pendente"}</div><p className="mt-1.5 max-w-prose text-sm font-semibold leading-6 text-slate-800">{q.correct_option?optionsByLetter[q.correct_option as string]:"O gabarito desta questão não foi encontrado no arquivo importado."}</p><div className="mt-3 border-t border-emerald-200 pt-3"><div className="flex flex-wrap items-center gap-2 text-sm font-bold text-slate-900">Comentário{q.review_reasons&&/coment/i.test(q.review_reasons)&&<span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800" title={q.review_reasons}>comentário a revisar</span>}</div><p className="mt-1.5 max-w-prose text-sm leading-6 text-slate-700">{q.explanation || "Comentário ainda não cadastrado."}</p>{q.legal_basis&&<p className="mt-3 text-xs font-semibold text-slate-600">Fundamentação: {q.legal_basis}</p>}{revisaoMsg&&<p className="mt-3 rounded-lg bg-violet-100 px-3 py-2 text-xs font-semibold text-violet-900">{revisaoMsg}</p>}</div></div></BorraoGabarito>}
      <CapturaQuestao questaoId={q.id} disciplina={q.subject} topico={q.topic}
        enunciado={q.statement}
        alternativas={displayLetters.filter(l=>optionsByLetter[l]).map(l=>({letra:l,texto:optionsByLetter[l]}))}
        gabarito={q.correct_option}
        gabaritoTexto={q.correct_option?optionsByLetter[q.correct_option as string]||"":""}
        comentario={q.explanation||""}
        superficie={`q:${q.id}:superficie`} prefixo={`q:${q.id}:`} />
      <DicaAtalhos/>
      <CamadaAnotacoes superficie={`q:${q.id}:superficie`} rotulo={q.subject}/>
      </div>
      <PainelDestaques prefixo={`q:${q.id}:`} titulo="Anotações desta questão"/><div className="questao-nav-ref mt-5 grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:gap-3"><button onClick={prev} disabled={index===0} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-4 sm:py-2.5 sm:text-sm whitespace-nowrap disabled:opacity-40"><ChevronLeft size={18}/> Anterior</button>{phase==="comment"&&!reviewMode&&<button onClick={redo} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-4 sm:py-2.5 sm:text-sm whitespace-nowrap"><RotateCcw size={18}/> Refazer questão</button>}{phase==="comment"&&<button onClick={()=>setShowComment(v=>!v)} aria-expanded={showComment} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-4 sm:py-2.5 sm:text-sm col-span-2 whitespace-nowrap sm:col-span-1">{showComment?<><EyeOff size={18}/> Ocultar comentário</>:<><Eye size={18}/> Ver comentário</>}</button>}{phase!=="comment"&&!reviewMode&&<button onClick={next} className="flex flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-xl border border-blue-300 px-5 py-3 text-sm font-bold text-blue-700 transition hover:bg-blue-50 sm:min-w-[180px] sm:py-2.5 sm:text-sm">{index<activePool.length-1?"Pular questão":"Pular e finalizar"} <ChevronRight size={18}/></button>}{phase==="comment"&&<button onClick={next} className="questao-proxima-ref col-span-2 flex flex-1 items-center justify-center gap-2 whitespace-nowrap min-h-[44px] rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white sm:min-w-[200px] shadow-sm transition hover:bg-blue-700">{reviewMode?"Voltar ao quadro de erros":index<activePool.length-1?"Próxima questão":"Finalizar sessão"} <ChevronRight size={18}/></button>}</div>
      <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-600"><span>Registrado no histórico.</span><span>{isDemo?"Demonstração":q.source_question_number?`Questão ${q.source_question_number} do arquivo`:"Questão do seu acervo"}</span></div>
     </div>
     <aside aria-label="Resumo da sessão" className="hidden min-w-0 xl:sticky xl:top-16 xl:block">
      <div className={card}><div className="font-semibold">Resumo da sessão</div><div className="mt-3 flex justify-between text-sm text-slate-500"><span>Acertos</span><b className="text-emerald-600">{session.correct}</b></div><div className="mt-2 flex justify-between text-sm text-slate-500"><span>Erros</span><b className="text-red-600">{session.total-session.correct}</b></div><button onClick={requestEndSession} className="mt-4 flex w-full items-center justify-center gap-2 min-h-[44px] rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-600"><RotateCcw size={16}/> Encerrar sessão</button></div>
     </aside>
    </div></>}
   </>}

   {view==="simulado" && <Simulado concurso={concurso} key={authToken||"visitante"} api={API} authToken={authToken} onRevisarErros={redoQuestions} onEntregue={()=>{setEmProvaSimulado(false);loadStats();loadHistory();}} onAbandonar={()=>setEmProvaSimulado(false)}/>}

   {view==="provas" && <ProvasAnteriores api={API} authToken={authToken} history={history} onMontar={montarSessaoProvas}/>}

   {view==="erros" && <ErrorBoard key={authToken||"visitante"} api={API} authToken={authToken} logado={!!usuario} disciplinas={EDITAL} onEntrar={()=>abrirConta("criar")} onIrParaMapas={()=>{setAcervoTab("mapas"); setView("acervo");}} onReview={reviewQuestion} onRedo={redoQuestions}/>}

   {view==="acervo" && <>
    {!leiAbertaTitulo && <>
    {!usuario && <p className="text-sm leading-6 text-slate-600">Como visitante, você pode estudar e consultar — excluir e reprocessar pedem conta.</p>}
    <div className="acervo-abas flex flex-wrap gap-2">{([["lei","Lei seca"],["arquivos","Arquivos e questões"],["mapas","Mapas mentais"]] as const).map(([id,label])=><button key={id} onClick={()=>setAcervoTab(id)} aria-pressed={acervoTab===id} className={`min-h-[44px] acervo-controle rounded-xl px-4 py-2 text-sm font-semibold ${acervoTab===id?"bg-blue-600 text-white":"bg-white text-slate-600 hover:bg-slate-50"}`}>{label}</button>)}</div></>}
    {acervoTab==="mapas" && <MapasMentais key={authToken||"visitante"} api={API} authToken={authToken} logado={!!usuario} disciplinas={EDITAL} onEntrar={()=>abrirConta("criar")}/>}
    {acervoTab==="lei" && <LeiSeca api={API} abrirLei={abrirLei} onLeiAberta={setLeiAbertaTitulo}/>}
    {acervoTab==="arquivos" && <>
    <Curadoria api={API} authToken={authToken} onChange={()=>{loadQuestions();loadSources();loadStats();}}/>
    <div className={card}><div className="flex flex-wrap items-center justify-between gap-2"><div className="font-bold">Arquivos importados</div><button disabled={atualizandoAcervo} aria-busy={atualizandoAcervo} onClick={async()=>{ if(atualizandoAcervo) return; setAtualizandoAcervo(true); setMsgAtualizarAcervo("Atualizando o acervo…"); const d=await loadSources(true); setAtualizandoAcervo(false); setMsgAtualizarAcervo(Array.isArray(d)?`Acervo atualizado às ${new Date().toLocaleTimeString("pt-BR",{hour:"2-digit",minute:"2-digit"})}: ${plural(d.length,"arquivo","arquivos")}.`:"Não consegui atualizar agora — a lista abaixo continua como estava."); }} className="flex min-h-[44px] items-center gap-1.5 rounded-xl px-3 text-sm font-semibold text-slate-600 hover:bg-blue-50 hover:text-blue-700 disabled:cursor-wait disabled:opacity-60"><RefreshCw size={15} className={atualizandoAcervo?"animate-spin":""}/> {atualizandoAcervo?"Atualizando…":"Atualizar"}</button></div>
     {msgAtualizarAcervo && <p role="status" aria-live="polite" className="mt-1 text-xs font-medium text-slate-500">{msgAtualizarAcervo}</p>}
     {sources.length===0?<p className="mt-3 text-sm text-slate-500">{!loaded?"Conferindo o acervo…":apiQuestions.length?`Acervo com ${plural(apiQuestions.length,"questão","questões")} carregado.`:"Nenhum arquivo ainda. Vá em Importar."}</p>:<div className="mt-4 divide-y divide-slate-100">{sources.map(s=><div key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div className="min-w-0 flex-1 basis-56"><div className="break-words text-sm font-semibold text-slate-800" title={s.original_name}>{nomeAmigavel(s.original_name)}</div><div className="text-xs leading-5 text-slate-500">{plural(s.questions,"questão","questões")}{(s.without_answer??0)>0&&<span className="font-semibold text-amber-700"> · {plural(s.without_answer??0,"sem gabarito","sem gabarito")}</span>}{(s.with_problems??0)>0&&<span className="font-semibold text-amber-700"> · {plural(s.with_problems??0,"com problema","com problema")}</span>} · {statusAmigavel(s.status)}</div><div className="mt-1 flex flex-wrap items-center gap-2"><SeloOrigem questao={s}/>{s.cargo&&<span className="text-xs text-slate-500">{s.cargo}</span>}</div></div>
       <div className="flex flex-wrap items-center gap-2">{s.questions>0&&<button onClick={()=>answerFile(s.id)} className="inline-flex min-h-[44px] items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"><Play size={14}/>Responder este arquivo</button>}{usuario&&<button disabled={busyId===s.id} onClick={()=>reparse(s.id)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40">{busyId===s.id?"Processando…":"Reprocessar questões"}</button>}
          {usuario&&(s.without_answer??0)>0&&<button disabled={busyId===s.id} onClick={()=>setConfirmDel({id:s.id,kind:"noanswer"})} className="min-h-[44px] rounded-lg border border-amber-300 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-50 disabled:opacity-40">Excluir sem gabarito</button>}
          {usuario&&<button disabled={busyId===s.id} onClick={()=>setConfirmDel({id:s.id,kind:"file"})} title="Excluir arquivo" aria-label={`Excluir ${nomeAmigavel(s.original_name)}`} className="inline-flex min-h-[44px] items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-700 disabled:opacity-40"><Trash2 size={14}/> Excluir</button>}</div>
      </div>)}</div>}
  {uploadMessage&&<p className="mt-3 whitespace-pre-line rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900">{uploadMessage}</p>}
    </div>
    <div className={card}>
     <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-bold">Questões <span className="font-semibold text-slate-500" role="status">{loaded?`(${fmtNum(apiQuestions.length)})`:"(conferindo…)"}</span></h2>
      <label className="relative min-w-[220px] flex-1 sm:max-w-xs">
       <span className="sr-only">Filtrar questões por texto ou disciplina</span>
       <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/>
       <input type="search" enterKeyHint="search" autoComplete="off" aria-label="Filtrar questões do acervo por texto ou disciplina" value={acervoBusca} onChange={e=>{setAcervoBusca(e.target.value); setAcervoPagina(1);}} placeholder="Filtrar por texto ou disciplina…" className="min-h-[44px] w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm"/>
      </label>
     </div>
     {(()=>{ const termo=acervoBusca.trim().toLowerCase();
       const filtradas=termo?apiQuestions.filter(x=>x.statement.toLowerCase().includes(termo)||x.subject.toLowerCase().includes(termo)||(x.topic||"").toLowerCase().includes(termo)):apiQuestions;
       const porPagina=25, totalPaginas=Math.max(1,Math.ceil(filtradas.length/porPagina));
       const pagina=Math.min(acervoPagina,totalPaginas);
       const visiveis=filtradas.slice((pagina-1)*porPagina,pagina*porPagina);
       if(!loaded) return <p className="mt-3 text-sm text-slate-500" role="status">Conferindo o acervo…</p>;
       if(apiQuestions.length===0) return <p className="mt-3 text-sm text-slate-500">Nenhuma questão no seu banco. Importe seu material para cadastrar.</p>;
       if(filtradas.length===0) return <p className="mt-3 text-sm text-slate-500">Nenhuma questão encontrada para “{acervoBusca.trim()}”. <button className="inline-flex min-h-[44px] items-center px-1 font-semibold text-blue-600 underline" onClick={()=>{setAcervoBusca(""); setAcervoPagina(1);}}>Limpar busca</button></p>;
       return <>
        <p className="mt-2 text-xs text-slate-500" role="status">{plural(filtradas.length,"questão","questões")}{termo?" na busca":""} · página {pagina} de {totalPaginas}</p>
        <div className="mt-1 divide-y divide-slate-100">{visiveis.map(x=><div key={x.id} className="flex w-full items-start gap-3 py-3 hover:bg-slate-50"><button onClick={()=>openQuestion(x.id)} className="flex min-w-0 flex-1 items-start gap-3 text-left"><span className="w-14 shrink-0 text-xs font-bold text-slate-600" title={x.source_question_number?`Questão ${x.source_question_number} do arquivo`:undefined}>{x.source_question_number?`Nº ${x.source_question_number}`:"Questão"}</span><span className="min-w-0 flex-1"><span className="block text-xs font-semibold uppercase tracking-wide text-blue-600">{x.subject}</span><span className="mt-0.5 block"><SeloOrigem questao={x}/></span><span className="block truncate text-sm text-slate-700" title={x.statement}>{x.statement}</span></span></button>{x.correct_option?<button onClick={()=>setRevealedGab(prev=>{const n=new Set(prev); if(n.has(x.id))n.delete(x.id); else n.add(x.id); return n;})} aria-expanded={revealedGab.has(x.id)} className={`inline-flex min-h-[44px] shrink-0 items-center rounded-full px-3 py-1 text-xs font-semibold ${revealedGab.has(x.id)?"bg-emerald-50 text-emerald-700":"bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>{revealedGab.has(x.id)?`Gab. ${x.correct_option} · ocultar`:"ver gabarito"}</button>:<span className="inline-flex min-h-[44px] shrink-0 items-center rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-700">Sem gabarito</span>}</div>)}</div>
        {totalPaginas>1&&<div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
         <button disabled={pagina<=1} onClick={()=>setAcervoPagina(pagina-1)} className="inline-flex min-h-[44px] items-center gap-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"><ChevronLeft size={16}/> Anterior</button>
         <span className="text-sm tabular-nums text-slate-500">{fmtNum((pagina-1)*porPagina+1)}–{fmtNum(Math.min(filtradas.length,pagina*porPagina))} de {fmtNum(filtradas.length)}</span>
         <button disabled={pagina>=totalPaginas} onClick={()=>setAcervoPagina(pagina+1)} className="inline-flex min-h-[44px] items-center gap-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40">Próxima <ChevronRight size={16}/></button>
        </div>}
       </>; })()}
    </div>
    </>}
   </>}

   {view==="importar" && <>
    {demoBannerCompacto}
    <p className="text-sm leading-6 text-slate-600">Importe seu edital e adicione provas e cadernos.</p>
    <ImportarEdital {...propsEdital}/>
    <div className="grid items-start gap-4 xl:grid-cols-2">{uploadCard}
    <div className={card}>
     <h2 className="font-bold">Arquivos já importados <span className="font-semibold text-slate-500">({fmtNum(sources.length)})</span></h2>
      <p className="mt-2 text-sm text-slate-500">{sources.length?`${plural(sources.length,"arquivo no seu banco","arquivos no seu banco")}. A lista com ações fica no Acervo.`:"Nenhum arquivo ainda."}</p>
      <button onClick={()=>setView("acervo")} className="mt-2 inline-flex min-h-[44px] items-center text-sm font-semibold text-blue-700 underline-offset-4 hover:underline">Ver no Acervo</button>
      <p className="mt-3 text-xs leading-5 text-slate-500">Reenviar arquivo igual é recusado: ele já consta no seu banco.</p>
    </div>
    </div></>}

   {view==="edital" && <TelaEditalVerticalizado {...propsEdital}/>}
   {(["objetivos","planejamento","sessoes","mural","estante","flashcards","vespera","revisoes"] as View[]).includes(view) &&
    <TelasNovas key={`${donoOffline}:${concurso?.nome||""}:${materiasDoConcurso(concurso).join("|")}`} concurso={concurso} tela={view as TelaNova} api={API} authToken={authToken} dono={donoOffline} proximoBloco={proximoBloco||undefined} disciplinaDoDia={disciplinaDoDia||undefined}
      urlComAluno={comAluno} stats={apiStats} questions={base} sources={sources} history={historyEfetivo}
      disciplinas={EDITAL} ir={(v)=>{setView(v as View); rolarParaTopo({top:0});}}
      revisarQuestoes={redoQuestions}
      abrirLei={()=>{setAcervoTab("lei"); setView("acervo");}}
      abrirMapas={()=>{setAcervoTab("mapas"); setView("acervo");}}
      importar={()=>setView("importar")} estudarDisciplina={(d)=>{setSubjectFilter(d); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}}/>}
   {view==="desempenho" && <>
    <div className="flex flex-wrap items-start justify-between gap-3">
     <div>
     <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-600">{usuario?<>Progresso da sua conta, em qualquer aparelho.</>:<>Visitante: progresso só neste navegador. <button className="inline-flex min-h-[44px] items-center px-1 font-semibold text-blue-600 underline" onClick={()=>abrirConta("criar")}>Crie uma conta grátis</button> para ele acompanhar você.</>}</p></div>
    </div>
    {apiStats && apiStats.attempts>0 && apiStats.attempts<30 && <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900"><b>Amostra pequena:</b> {plural(apiStats.attempts,"resposta","respostas")} até agora. Percentuais como 100% ainda não são termômetro — eles firmam a partir de umas 30 respostas por recorte.</p>}
    {apiStats && apiStats.attempts===0 && <p role="note" className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm leading-6 text-blue-900">Ainda sem respostas oficiais registradas. Responda uma sessão em <button className="font-semibold underline" onClick={()=>setView("resolver")}>Questões</button> e os indicadores aparecem aqui.</p>}
    <div className="grid grid-cols-3 gap-2 sm:gap-3">
     {([[apiStats?fmtNum(apiStats.attempts):null,"Respostas registradas"],[apiStats&&apiStats.attempts?`${pct(apiStats.correct,apiStats.attempts)}%`:apiStats?"—":null,"Taxa de acerto"],[apiStats&&apiStats.attempts?`${apiStats.avg_seconds}s`:apiStats?"—":null,"Tempo médio por questão"]] as const).map(([v,r])=>
      <div key={r} className="kpi-card min-w-0 rounded-2xl bg-white p-4 shadow-sm">
       <div className="kpi-valor">{v??(online?<span className="inline-block h-5 w-10 animate-pulse rounded bg-slate-200" role="status" aria-label="carregando"/>:"—")}</div>
       <div className="kpi-rotulo">{r}</div>
      </div>)}
    </div>
    <div className="grid items-start gap-4 lg:grid-cols-3">
     <Pie title="Acertos e erros" data={apiStats?[{label:"Acertos",value:apiStats.correct,color:OK_COLOR},{label:"Erros",value:apiStats.wrong,color:ERR_COLOR}]:[]} empty={apiStats?"Sem respostas ainda. Responda em Questões e o gráfico nasce aqui.":online?"Carregando suas estatísticas…":"Sem cópia guardada ainda. Abra o site uma vez com internet para baixar suas estatísticas."}/>
     <Pie title="Progresso no acervo" data={apiStats?(()=>{ const total=apiStats.total_questions||apiQuestions.length; const feitas=Math.min(total,historyEfetivo?.answered_ids.length??0); return [{label:"Questões já respondidas",value:feitas,color:"#8B5CF6"},{label:"Ainda não respondidas",value:Math.max(0,total-feitas),color:"#c4b5fd"}]; })():[]} empty={apiStats?"Sem questões no acervo ainda.":online?"Carregando…":"Sem cópia guardada ainda. Abra uma vez com internet para baixar."}/>
     <Pie title="Erros por disciplina" data={apiStats?toSlices(apiStats.by_subject.map(b=>({label:b.subject,value:b.wrong}))):[]} empty={apiStats?"Nenhum erro registrado. Quando errar, a disciplina aparece aqui.":online?"Carregando…":"Sem cópia guardada ainda. Abra uma vez com internet para baixar."}/>
    </div>
    {apiStats?.attempts!==0 && <DashboardIa dono={donoOffline} irFlashcards={()=>{setView("flashcards"); rolarParaTopo({top:0});}}/>}
    {apiStats?.attempts!==0 && <EstatisticasAssuntos key={authToken||"visitante"} api={API} authToken={authToken} onAssunto={redoQuestions}/>}
    {apiStats?.attempts!==0 && <div className={card}><h2 className="font-bold">Acerto por disciplina</h2>
     <p className="mt-0.5 text-xs text-slate-500">Abaixo de 50%: reforçar. 70%+: firme.</p>
     {!apiStats||apiStats.by_subject.length===0?<p className="mt-2 text-sm leading-6 text-slate-500">Ainda sem respostas por disciplina. <button className="inline-flex min-h-[44px] items-center px-1 font-semibold text-blue-600 underline" onClick={()=>setView("resolver")}>Responder questões</button> e as barras aparecem aqui.</p>
     :<div className="mt-2 text-slate-700">
       <Colunas3D rotuloAria={"Acerto por disciplina em colunas 3D: " + [...apiStats.by_subject].sort((a,b)=>pct(a.correct,a.total)-pct(b.correct,b.total)).map(s=>`${s.subject} ${pct(s.correct,s.total)}%`).join(", ")}
        dados={[...apiStats.by_subject].sort((a,b)=>pct(a.correct,a.total)-pct(b.correct,b.total)).map(s=>{ const p=pct(s.correct,s.total);
         return { rotulo: s.subject, valor: p, cor: p<50?"#ef4444":p<70?"#f59e0b":"#10b981",
          detalhe: `${fmtNum(s.correct)}/${fmtNum(s.total)}${s.total<10?" · amostra pequena":""}` }; })}/>
       <ul className="mt-1 divide-y divide-slate-100">
        {[...apiStats.by_subject].sort((a,b)=>pct(a.correct,a.total)-pct(b.correct,b.total)).map(s=>{ const p=pct(s.correct,s.total);
         const rotulo=p<50?"reforçar":p<70?"em construção":"firme";
         return <li key={s.subject} className="flex flex-wrap items-baseline justify-between gap-x-2 px-1 py-2 text-sm">
          <span className="min-w-0 break-words font-medium text-slate-700">{s.subject}</span>
          <b className="tabular-nums">{p}% <span className="text-xs font-semibold text-slate-500">· {rotulo}</span> <span className="font-normal text-slate-600">({fmtNum(s.correct)}/{fmtNum(s.total)}{s.total<10?" · amostra pequena":""})</span></b>
         </li>; })}
       </ul>
     </div>}</div>}
    {apiStats && apiStats.attempts>0 && <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white/70 px-4 py-3">
     <p className="min-w-0 text-xs leading-5 text-slate-500"><b className="text-slate-700">Gerenciar progresso.</b> Limpar apaga respostas e desempenho {usuario?"da conta, em todos os aparelhos":"neste aparelho"} — pede confirmação antes e não apaga as questões do acervo.</p>
     <button onClick={()=>setConfirmClear(true)} className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold text-red-700 hover:bg-red-50"><Trash2 size={13}/> Limpar meu progresso</button>
    </div>}
   </>}

   </section>
   </div>
  </div>

 {authModal && modalConta}{modalConcurso}{modalRedefinir}
 {visitanteDialog}
 {claimCount!==null && usuario && (
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4">
   <div role="dialog" aria-modal="true" aria-label="Trazer o que está neste aparelho?" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl">
    <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-emerald-100 text-emerald-700"><CheckCircle2 size={18}/></div>
    <h2 className="mt-4 text-center text-lg font-bold text-slate-900">Trazer o que está neste aparelho?</h2>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">Encontramos{claimCount>0&&<> <b>{plural(claimCount,"resposta","respostas")}</b></>}{claimCount>0&&claimMapas>0&&" e"}{claimMapas>0&&<> <b>{claimMapas} {claimMapas===1?'mapa mental':'mapas mentais'}</b></>} neste aparelho como visitante. Quer trazer para a sua conta (<b>{usuario.email}</b>) para aparecer em qualquer dispositivo?</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setClaimCount(null)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Agora não</button>
     <button onClick={trazerProgresso} className="rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-700">Trazer para a conta</button>
    </div>
   </div>
  </div>)}
 {confirmEnd&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmEnd(false)}>
   <div role="dialog" aria-modal="true" aria-label="Encerrar a sessão agora?" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl" onClick={e=>e.stopPropagation()}>
    <h2 className="text-center text-lg font-bold text-slate-900">Encerrar a sessão agora?</h2>
    <p className="mt-2 text-center text-sm text-slate-600">Resultado parcial: <b>{session.correct} {session.correct===1?'acerto':'acertos'}</b> em {session.total} respondidas de {sessionQuestions.length}. Você verá o resumo com os erros.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmEnd(false)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar</button>
     <button onClick={finishPartial} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Encerrar e ver resultado</button>
    </div>
   </div>
  </div>)}
 {confirmVoltar&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={cancelarVoltarMaterias}>
   <div role="dialog" aria-modal="true" aria-label="Sair da sessão?" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-blue-100 text-blue-700"><ArrowLeft size={18}/></div>
    <h2 className="mt-4 text-center text-lg font-bold text-slate-900">Sair da sessão?</h2>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">Suas respostas ficam salvas. Você volta para a escolha de matérias{naoRespondidas>0&&<> com <b>{plural(naoRespondidas,"questão","questões")}</b> ainda sem responder nesta sessão</>}.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={cancelarVoltarMaterias} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar</button>
     <button onClick={voltarMaterias} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Voltar às matérias</button>
    </div>
   </div>
  </div>)}
 {confirmClear&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmClear(false)}>
   <div role="dialog" aria-modal="true" aria-label="Limpar seu progresso?" className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={18}/></div>
    <h2 className="mt-4 text-center text-lg font-bold text-slate-900">Limpar seu progresso?</h2>
    <p className="mt-2 text-center text-sm text-slate-600">Apaga suas respostas, o quadro de erros e o desempenho {usuario ? <b>da sua conta, em todos os dispositivos</b> : <b>neste aparelho</b>}. As questões do banco não são apagadas. Isso não pode ser desfeito.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmClear(false)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
     <button onClick={limparProgresso} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700">Sim, limpar</button>
    </div>
   </div>
  </div>)}
 {confirmDel&&(()=>{const src=sources.find(x=>x.id===confirmDel.id); const file=confirmDel.kind==="file"; return (
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmDel(null)}>
   <div role="dialog" aria-modal="true" aria-label={file?"Deseja realmente deletar o arquivo?":"Deseja realmente deletar as questões sem gabarito?"} className="max-h-[92dvh] w-full max-w-sm overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-10 w-10 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={18}/></div>
    <h2 className="mt-4 text-center text-lg font-bold text-slate-900">{file?"Deseja realmente deletar o arquivo?":"Deseja realmente deletar as questões sem gabarito?"}</h2>
    <p className="mt-2 break-words text-center text-sm text-slate-600"><span className="font-semibold" title={src?.original_name}>{nomeAmigavel(src?.original_name)}</span><br/>{file?`${plural(src?.questions??0,"questão será apagada","questões serão apagadas")}, junto com suas respostas nelas.`:`${plural(src?.without_answer??0,"questão sem gabarito será apagada","questões sem gabarito serão apagadas")}.`}</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmDel(null)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Não</button>
     <button onClick={()=>removeSource(confirmDel.id,confirmDel.kind)} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700">Sim</button>
    </div>
   </div>
  </div>);})()}
  {menuMais && <div ref={fundoMaisRef} className="fixed inset-0 z-50 bg-slate-900/50 lg:hidden" onClick={()=>fecharMenuMais()}>
   <div role="dialog" aria-modal="true" aria-label="Mais opções do menu" onPointerDown={iniciarArrastoMais} onPointerMove={moverArrastoMais} onPointerUp={soltarArrastoMais} onPointerCancel={soltarArrastoMais} ref={folhaMaisRef} style={{transform:`translate3d(0,${deslocMais.current}px,0)`,willChange:"transform",backfaceVisibility:"hidden",maxHeight:expandidoMais?"92dvh":"68dvh",transition:"max-height .24s ease",maxWidth:"none",width:"100%"}} className="absolute inset-x-0 bottom-0 flex w-full touch-none select-none flex-col overflow-hidden rounded-t-2xl bg-white px-4 pb-[max(1.5rem,env(safe-area-inset-bottom))] pt-2" onClickCapture={e=>{if(arrastouMais.current){arrastouMais.current=false;e.preventDefault();e.stopPropagation();}}} onClick={e=>e.stopPropagation()}>
    <div role="button" tabIndex={0} aria-expanded={expandidoMais} aria-label="Arrastar para baixo para fechar o menu Mais" title="Arraste para baixo para fechar" onPointerDown={iniciarArrastoMais} onPointerMove={moverArrastoMais} onPointerUp={soltarArrastoMais} onPointerCancel={soltarArrastoMais} onKeyDown={e=>{if(e.key==="ArrowUp"){e.preventDefault();setExpandidoMais(true);}else if(e.key==="ArrowDown"){e.preventDefault();fecharMenuMais();}else if(e.key==="Enter"||e.key===" "){e.preventDefault();setExpandidoMais(v=>!v);}}} className="relative mb-2 flex h-11 shrink-0 cursor-grab touch-none select-none items-center justify-center active:cursor-grabbing">
     <div className="h-1.5 w-12 rounded-full bg-slate-200"/>
     <button autoFocus onPointerDown={e=>e.stopPropagation()} onClick={()=>fecharMenuMais()} aria-label="Fechar menu Mais" style={{minHeight:44,minWidth:44}} className="absolute right-0 top-0 grid h-11 w-11 place-items-center rounded-full bg-slate-100 text-slate-700"><X size={16}/></button>
    </div>
    <div onPointerDown={e=>e.stopPropagation()} className="grid min-h-0 flex-1 touch-pan-y auto-rows-[60px] content-start grid-cols-3 gap-2 overflow-y-auto overscroll-contain pb-6">
     {navItems.filter(([id])=>!["painel","topicos","resolver","acervo"].includes(id) && !prefsAparencia.modulosOcultos.includes(id)).map(([id,label,Icon])=>
      <button key={id} onClick={()=>{setView(id); fecharMenuMais(true); rolarParaTopo({top:0});}} aria-current={view===id?"page":undefined}
       className={`flex h-full min-h-[44px] w-full min-w-0 flex-col items-center justify-center gap-1 overflow-hidden rounded-xl px-2 py-2 text-xs font-semibold ${view===id?"bg-blue-600 text-white":"bg-slate-50 text-slate-700"}`}>
       <span className="relative shrink-0"><Icon size={18}/>{id==="flashcards" && flashcardsVencidos>0 &&
        <span aria-label={`${flashcardsVencidos} flashcards vencidos`} className="absolute -right-3 -top-2 rounded-full bg-violet-600 px-1.5 py-px text-[10px] font-extrabold leading-tight text-white">{flashcardsVencidos}</span>}{id==="offline" && pendentesOffline+recusadasOffline>0 &&
        <span aria-label={`${pendentesOffline+recusadasOffline} respostas offline aguardando`} className="absolute -right-3 -top-2 rounded-full bg-violet-600 px-1.5 py-px text-[10px] font-extrabold leading-tight text-white">{pendentesOffline+recusadasOffline}</span>}</span><span className="line-clamp-2 w-full break-words text-center leading-tight">{shortLabel[id]??label}</span></button>)}
    </div>
   </div>
  </div>}
  <nav aria-label="Menu" onPointerDown={iniciarArrastoBarra} onPointerMove={moverArrastoBarra} onPointerUp={soltarArrastoBarra} onPointerCancel={soltarArrastoBarra} onClickCapture={e=>{if(suprimirCliqueBarra.current){suprimirCliqueBarra.current=false;e.preventDefault();e.stopPropagation();}}} className={`menu-inferior fixed inset-x-0 bottom-0 z-40 touch-none select-none border border-slate-200 bg-white/95 backdrop-blur lg:hidden ${emProvaSimulado?"hidden":""}`} style={{paddingBottom:"env(safe-area-inset-bottom)"}}>
   <div className="mx-auto grid max-w-xl grid-flow-col auto-cols-fr">
    {(["painel","topicos","acervo","resolver"] as View[]).filter(id=>!prefsAparencia.modulosOcultos.includes(id)).map(id=>{ const [,label,Icon]=navItems.find(n=>n[0]===id)!; return (<button key={id} data-tour={`nav-${id}`} onClick={()=>{setView(id); rolarParaTopo({top:0});}} aria-label={label} aria-current={view===id?"page":undefined} className={`flex min-h-[48px] min-w-0 flex-col items-center justify-center gap-0.5 px-1 pb-1 pt-1.5 text-[11px] leading-tight ${view===id?"font-semibold text-blue-600":"text-slate-500"}`}><span className={`grid h-6 w-11 place-items-center rounded-full ${view===id?"bg-blue-50":""}`}><Icon size={18}/></span><span className="w-full truncate text-center">{id==="acervo"?"Acervo":shortLabel[id]??label}</span></button>); })}
    <button data-tour="menu-mais" onClick={()=>{deslocMais.current=0; setMenuMais(true);}} aria-label="Mais opções" aria-haspopup="dialog" aria-expanded={menuMais} aria-current={(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"page":undefined} className={`flex min-h-[48px] min-w-0 flex-col items-center justify-center gap-0.5 px-1 pb-1 pt-1.5 text-[11px] leading-tight ${(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"font-semibold text-blue-600":"text-slate-500"}`}><span className={`grid h-6 w-11 place-items-center rounded-full ${(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"bg-blue-50":""}`}><MoreHorizontal size={18}/></span><span className="w-full truncate text-center">Mais</span></button>
   </div>
  </nav>
 </main>;
}
