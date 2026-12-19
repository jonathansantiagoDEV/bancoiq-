"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, BookOpen, Clock3, FileUp, GraduationCap, LayoutDashboard, ListChecks, Target, ChevronRight, ChevronLeft, CheckCircle2, XCircle, RotateCcw, Play, RefreshCw, NotebookPen, Eye, EyeOff, Trash2, X, Pause, Sun, Moon, Monitor, CircleUserRound, LogOut, Landmark, Timer, Search, Sunrise, Layers, MoreHorizontal, BarChart3, CalendarRange, KanbanSquare, Library, Flag, Repeat, NotebookTabs, PanelLeftClose, PanelLeftOpen, Camera, Database, UserRound, BadgeCheck, HardDrive, Palette, PanelBottomClose, LayoutGrid, CircleHelp } from "lucide-react";
import Pie, { toSlices, OK_COLOR, ERR_COLOR } from "./components/Pie";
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
import SeloOrigem from "./components/SeloOrigem";
import OfflineCard from "./components/Offline";
import CronometroEstudos from "./components/CronometroEstudos";
import { TelaHoje, TelaTopicos, BuscaGlobal, type AcoesCockpit } from "./components/Cockpit";
import TelasNovas, { type TelaNova, DashboardIa } from "./components/TelasNovas";
import Landing from "./components/Landing";
import TourGuiado from "./components/TourGuiado";
import { CRONOGRAMA, diaVigente, concluidosCronograma, marcarDiaCronograma, diasAnterioresPendentes, pularParaHojeCronograma, salvarConcluidosCronograma, sessaoDeDiaEncerrado, isoLocal, dataCompleta, numeroDiaCronograma } from "./lib/cronograma";
import { rolarParaTopo } from "./lib/rolagem";
import { sincronizarEstadoConta } from "./lib/estadoConta";
import { CONCURSO_DPE, MATERIAS_GENERICAS, concursoValido, rotuloConcurso, materiaDoDiaGenerica, type Concurso } from "./lib/concurso";
import { lerPacote, salvarPacote, apagarPacote, enfileirarResposta, listarFila, removerDaFila, marcarRecusadas, novoClientId, type PacoteOffline, type RespostaFila } from "./lib/offline";
import { lerMetaDiariaMinutos } from "./lib/metaDiaria";

// Disciplinas vêm do concurso configurado na conta (preset DPE-PB do
// John ou o edital que outro usuário montar); "A classificar" fecha a lista.

type Question = { id:number; subject:string; topic:string; statement:string; option_a:string; option_b:string; option_c:string; option_d:string; option_e:string; correct_option:string|null; explanation:string; legal_basis:string; source_question_number?:string|null; source_file_id?:number|null; review_reasons?:string|null; exam_board?:string; year?:number|null; orgao?:string; cargo?:string; nivel?:string; fonte?:string };
type Source = { id:number; original_name:string; status:string; extracted_characters:number; questions:number; without_answer?:number; with_problems?:number; created_at:string; banca?:string; ano?:number|null; orgao?:string; cargo?:string; nivel?:string; fonte?:string; prova_oficial?:boolean };
type Stats = { total_questions:number; attempts:number; correct:number; wrong:number; avg_seconds:number; by_subject:{subject:string; total:number; correct:number; wrong:number}[] };
type View = "painel"|"topicos"|"resolver"|"provas"|"simulado"|"erros"|"acervo"|"importar"|"desempenho"|TelaNova;
type SessionQ = Question & { displayLetters: string[] };
type SessionAttempt = { id:number; correct:boolean; subject:string; statement:string; selected:string|null; correctOption:string|null; elapsed:number; fonte?:string; exam_board?:string; year?:number|null; orgao?:string; nivel?:string };
const shuffled = <T,>(arr:T[]):T[] => { const a=[...arr]; for(let i=a.length-1;i>0;i--){ const j=Math.floor(Math.random()*(i+1)); [a[i],a[j]]=[a[j],a[i]]; } return a; };

const demo: Question[] = [
 {id:-1,subject:"Direito Constitucional",topic:"Direitos e garantias fundamentais",statement:"A respeito dos direitos e garantias fundamentais previstos na Constituição Federal de 1988, assinale a alternativa correta.",option_a:"Os direitos fundamentais possuem aplicação restrita às relações entre particulares.",option_b:"As normas definidoras dos direitos e garantias fundamentais têm aplicação imediata.",option_c:"Os direitos fundamentais não admitem limitações constitucionais.",option_d:"Os direitos sociais não integram o conjunto dos direitos fundamentais.",option_e:"A Constituição impede a proteção judicial dos direitos fundamentais.",correct_option:"B",explanation:"O art. 5º, § 1º, da Constituição Federal determina que as normas definidoras dos direitos e garantias fundamentais têm aplicação imediata.",legal_basis:"Constituição Federal, art. 5º, § 1º."},
 {id:-2,subject:"Direito Administrativo",topic:"Princípios da Administração Pública",statement:"No que se refere aos princípios expressos da Administração Pública, previstos no caput do art. 37 da Constituição Federal, assinale a alternativa correta.",option_a:"A publicidade é princípio absoluto e não admite hipóteses constitucionais de restrição.",option_b:"A eficiência foi incluída expressamente no texto constitucional em sua redação original.",option_c:"A Administração Pública direta e indireta de qualquer dos Poderes deve obedecer aos princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência.",option_d:"A moralidade administrativa se confunde integralmente com a moral comum.",option_e:"O princípio da legalidade autoriza o administrador a agir sempre que não houver proibição expressa.",correct_option:"C",explanation:"O caput do art. 37 da Constituição Federal enumera expressamente os princípios da legalidade, impessoalidade, moralidade, publicidade e eficiência.",legal_basis:"Constituição Federal, art. 37, caput."}
];
const letters = ["A","B","C","D","E"] as const;
const API = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
// Supabase Auth (login com Google): só aparece quando configurado na Vercel.
const SUPABASE_URL = (process.env.NEXT_PUBLIC_SUPABASE_URL || "").replace(/\/$/, "");
const SUPABASE_ANON = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "";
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
type Usuario = { id:number; email:string; nome:string; tema:string; criado_em?:string|null; foto?:string; concurso?:Concurso|null };
type Tema = "claro"|"escuro"|"automatico";
const tokenGuardado = () => { try{ return localStorage.getItem("bancoiq_token")||""; }catch{ return ""; } };
function aplicarTema(pref:Tema){
  try{
    localStorage.setItem("bancoiq_tema", pref);
    const escuro = pref==="escuro" || (pref==="automatico" && window.matchMedia("(prefers-color-scheme: dark)").matches);
    const h = document.documentElement;
    h.classList.toggle("dark", escuro); h.dataset.tema = pref;
    h.style.colorScheme = escuro ? "dark" : "light";
    h.style.background = escuro ? "#0d0a18" : "#f6f7f9";
  }catch{}
}
const temaGuardado = ():Tema => { try{ const t=localStorage.getItem("bancoiq_tema"); return t==="claro"||t==="escuro"?t:"automatico"; }catch{ return "automatico"; } };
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
    localStorage.setItem("bancoiq_aparencia", JSON.stringify(p));
  }catch{}
}
const prefsAparenciaGuardadas = ():PrefsAparencia => {
  try{ const p=JSON.parse(localStorage.getItem("bancoiq_aparencia")||"null");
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
const shortLabel: Partial<Record<View,string>> = { painel:"Hoje", topicos:"Disciplinas", resolver:"Questões", provas:"Provas anteriores", simulado:"Simulados", erros:"Quadro de erros", acervo:"Acervo", importar:"Importar", desempenho:"Estatísticas", objetivos:"Objetivos", planejamento:"Planejamento", sessoes:"Sessões", mural:"Mural", estante:"Estante", flashcards:"Flashcards", vespera:"Véspera", revisoes:"Revisões" };
const navItems: [View,string,any][] = [["painel","Hoje",Sunrise],["desempenho","Estatísticas",BarChart3],["objetivos","Objetivos",Target],["topicos","Disciplinas",Layers],["revisoes","Revisões",Repeat],["vespera","Véspera",Flag],["planejamento","Planejamento",CalendarRange],["sessoes","Sessões",Clock3],["mural","Mural",KanbanSquare],["estante","Estante",Library],["acervo","Acervo",BookOpen],["flashcards","Flashcards",NotebookTabs],["resolver","Questões",ListChecks],["provas","Provas anteriores",Landmark],["simulado","Simulados",Timer],["erros","Quadro de erros",NotebookPen],["importar","Importar",FileUp]];
const pct = (c:number,t:number) => t ? Math.round(c/t*100) : 0;
const nivelLabel = (n?:string) => n==="medio" ? "nível médio" : n==="superior" ? "nível superior" : "";
const fmtNum = (n:number) => n.toLocaleString("pt-BR");
const plural = (n:number, sing:string, plur:string) => `${fmtNum(n)} ${n===1?sing:plur}`;
/** Nome de arquivo legível: sem extensão, sem "_" nem "-" crus. O nome
 *  original continua no title= para conferência. */
const nomeAmigavel = (nome?:string|null) => {
  if(!nome) return "Arquivo sem nome";
  const gabarito = /(^|[\s_\-])gabaritos?(?=[\s_\-.]|$)/i.test(nome);
  const limpo = nome.replace(/\.[a-z0-9]{2,5}$/i,"")
    .replace(/(^|[\s_\-])gabaritos?(?=[\s_\-]|$)/gi," ")
    .replace(/\b(gemini|chatgpt|generated|download|copy|copia|final)\b/gi," ").replace(/[_\-]+/g," ").replace(/\s+/g," ").trim();
  const base = limpo ? limpo.charAt(0).toUpperCase()+limpo.slice(1) : "Arquivo";
  return gabarito ? `${base} (gabarito)` : base;
};
/* Questão sem disciplina de verdade (vazio ou rótulo de pendência)
   conta e filtra como "A classificar" — o seletor não pode dizer
   "sem questões" havendo milhares esperando classificação. */
const ehSemClassificacao = (s?:string|null) =>
  ["","a classificar","sem classificação","sem classificacao",
   "não classificado","nao classificado","sem disciplina"]
  .includes((s||"").trim().toLowerCase());
/* Nome canonico da disciplina (edital DPE-PB): rotulos variantes do
   acervo viram o nome do edital na tela, na contagem e no filtro —
   vitrine (landing) e produto com nomes identicos. Dado salvo intocado. */
const canonSubject = (s?:string|null) => {
  const t=(s||"").trim();
  const baixo=t.toLowerCase();
  if(baixo.startsWith("legislação institucional")) return "Legislação da Defensoria";
  if(baixo.startsWith("administração pública aplicada")) return "Administração Pública Aplicada às Defensorias";
  if(baixo.startsWith("conhecimentos jurídicos e institucionais")) return "Conhecimentos Jurídicos e Institucionais";
  return t;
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
const GRADE_PADRAO = ["Direito Constitucional","Direitos Humanos","Direito do Consumidor","Direito Administrativo","Direito da Criança e do Adolescente","Legislação da Defensoria","Língua Portuguesa"];
const DIAS_SEMANA = ["segunda-feira","terça-feira","quarta-feira","quinta-feira","sexta-feira","sábado","domingo"];
type ProximoBloco = { disciplina:string; dia:string; indice:number; cronograma?: import("./lib/cronograma").DiaCronograma;
  atrasados:number; hojeCronograma?: import("./lib/cronograma").DiaCronograma };
function lerProximoBloco(dono:string):ProximoBloco{
  // Fonte única: cronograma oficial dia a dia (PDF do John). Dia perdido
  // empurra para hoje, sem dobrar — mas nunca prende o usuário: a Hoje
  // mostra Concluir este dia e Pular para hoje bem visíveis.
  const hoje = isoLocal();
  const concluidos = concluidosCronograma(dono);
  const dia = diaVigente(hoje, concluidos);
  const indice = (new Date().getDay()+6)%7;
  const hojeCronograma = CRONOGRAMA.find(r=>r.data===hoje);
  if(dia) return { disciplina: dia.disciplinaPrincipal || dia.principal.split(" — ")[0],
    dia: dia.data===hoje ? DIAS_SEMANA[indice] : `${dia.dia} ${dia.data.slice(8)}/${dia.data.slice(5,7)} (empurrado)`,
    indice, cronograma: dia, atrasados: diasAnterioresPendentes(hoje, concluidos).length,
    hojeCronograma } as ProximoBloco;
  return { disciplina: GRADE_PADRAO[indice], dia: DIAS_SEMANA[indice], indice, atrasados:0, hojeCronograma };
}
/* ===== Rotas compartilháveis por hash: #/hoje, #/questoes, #/inicio…
   Voltar/avançar do navegador funciona via hashchange. */
const ROTA_POR_TELA: Record<View,string> = { painel:"hoje", topicos:"disciplinas", resolver:"questoes",
  provas:"provas", simulado:"simulados", erros:"erros", acervo:"acervo", importar:"importar",
  desempenho:"estatisticas", objetivos:"objetivos", planejamento:"planejamento", sessoes:"sessoes",
  mural:"mural", estante:"estante", flashcards:"flashcards", vespera:"vespera", revisoes:"revisoes" };
const TELA_POR_ROTA: Record<string,View> = Object.fromEntries(
  Object.entries(ROTA_POR_TELA).map(([tela,rota])=>[rota,tela as View]));
const rotaDoHash = () => { try{ return window.location.hash.replace(/^#\/?/,"").split(/[/?]/)[0].toLowerCase(); }catch{ return ""; } };
/* Persistência de onde ele estava (F5 não volta ao início):
   hash manda; sem hash, a última tela guardada neste aparelho. */
const telaGuardada = (): View | null => { try{
  const t = localStorage.getItem("bancoiq_ultima_tela") || "";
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
 const [apiQuestions,setApiQuestions] = useState<Question[]>([]);
 const [loaded,setLoaded] = useState(false);
 const [sources,setSources] = useState<Source[]>([]);
 const [apiStats,setApiStats] = useState<Stats|null>(null);
 const [subjectFilter,setSubjectFilter] = useState("all");
 const [nivelFilter,setNivelFilter] = useState<"all"|"medio"|"superior">("all"); // filtro de nível antes de iniciar a sessão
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
 const [impTipo,setImpTipo] = useState<""|"oficial_fcc"|"inedita"|"material_john">("");
 const [impNivel,setImpNivel] = useState<""|"medio"|"superior">("");
 const [impBanca,setImpBanca] = useState("");
 const [impAno,setImpAno] = useState("");
 const [impOrgao,setImpOrgao] = useState("");
 const [impCargo,setImpCargo] = useState("");
 const [busyId,setBusyId] = useState<number|null>(null);
 const [confirmDel,setConfirmDel] = useState<{id:number; kind:"file"|"noanswer"}|null>(null);
 const [poolIds,setPoolIds] = useState<number[]|null>(null);
 const [poolTitle,setPoolTitle] = useState("");
 const [poolAplicaModo,setPoolAplicaModo] = useState(false); // seleção vinda de Provas anteriores respeita só-erros/só-não-respondidas
 const [reviewMode,setReviewMode] = useState(false);
 const [showOptions,setShowOptions] = useState(false);
 const [acervoTab,setAcervoTab] = useState<"arquivos"|"mapas"|"lei">(()=>{ try{
  const t=localStorage.getItem("bancoiq_acervo_aba"); return t==="mapas"||t==="lei" ? t : "arquivos"; }catch{ return "arquivos"; } });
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
 const [concurso,setConcurso] = useState<Concurso|null>(()=>{ try{
   const c=JSON.parse(localStorage.getItem("bancoiq_concurso_visitante")||"null");
   return concursoValido(c)?c:null; }catch{ return null; } });
 const [concursoAberto,setConcursoAberto] = useState(false);
 const [concursoForm,setConcursoForm] = useState({nome:"",cargo:"",banca:"",dataProva:"",materias:""});
 const EDITAL = useMemo(()=>[...((concurso?.materias?.length?concurso.materias:MATERIAS_GENERICAS)),"A classificar"],[concurso]);
 const [authModal,setAuthModal] = useState(false);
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
 const [contaSecao,setContaSecao] = useState<"perfil"|"acesso"|"armazenamento"|"aparencia">("perfil");
 const [usoArmazenamento,setUsoArmazenamento] = useState<{uso:number|null;quota:number|null;local:number}|null>(null);
 const mudarPrefsAparencia = (p:Partial<PrefsAparencia>) => setPrefsAparencia(atual=>{
   const novo={...atual,...p}; aplicarPrefsAparencia(novo); return novo; });
 const [revisaoMsg,setRevisaoMsg] = useState("");
 const [buscaAberta,setBuscaAberta] = useState(false); // busca global Ctrl+K
 const [tourAberto,setTourAberto] = useState(false); // tour guiado (botão ?)
 const [avisoRota,setAvisoRota] = useState(""); // link/rota que não existe
 const [mostrarLanding,setMostrarLanding] = useState(()=>{ try{
  if(rotaDoHash()==="inicio") return true;
  if(TELA_POR_ROTA[rotaDoHash()]) return false;
  return !localStorage.getItem("bancoiq_token") && localStorage.getItem("bancoiq_visitante")!=="1";
}catch{ return true; } });
 const [montou,setMontou] = useState(false);
 useEffect(()=>{ setMontou(true); },[]);
 const [visitanteEscolha,setVisitanteEscolha] = useState<null|{respostas:number}>(null); // resíduo neste aparelho: oferecer zerado x continuar
 const [onboarding,setOnboarding] = useState<null|{passo:1|2;modo:"dpe"|"explorar"}>(null); // primeira entrada do visitante novo
 const [onbHoras,setOnbHoras] = useState("");
 const [onbData,setOnbData] = useState("");
 useEffect(()=>{ try{ if(!localStorage.getItem("bancoiq_token") && localStorage.getItem("bancoiq_onboarding_pendente")==="1") setOnboarding({passo:1,modo:"dpe"}); }catch{} },[]);
 const [sidebarRecolhida,setSidebarRecolhida] = useState(()=>{ try{ return localStorage.getItem("bancoiq_sidebar_recolhida")==="1"; }catch{ return false; } });
 const alternarSidebar = () => setSidebarRecolhida(v=>{ try{ localStorage.setItem("bancoiq_sidebar_recolhida", v?"0":"1"); }catch{} return !v; });
 const [bancoStatus,setBancoStatus] = useState<{base_ativada:boolean;questoes_pessoais:number;questoes_base:number;total:number}|null>(null);
 const [ativandoBase,setAtivandoBase] = useState(false);
 const [abrirTopico,setAbrirTopico] = useState<{disciplina:string;topico:string;nonce:number}|null>(null);
 const [abrirDisciplina,setAbrirDisciplina] = useState<{nome:string;nonce:number}|null>(null);
 const [revisoesVencidas,setRevisoesVencidas] = useState<number|null>(null);
 const [proximoBloco,setProximoBloco] = useState<ProximoBloco|null>(null);
 const [emProvaSimulado,setEmProvaSimulado] = useState(false);
 const [timerSessao,setTimerSessao] = useState<EstadoTimer|null>(null);
 const [logSessoes,setLogSessoes] = useState<Record<string,number>>({});
 const [sessaoMsg,setSessaoMsg] = useState("");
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
 // Cronograma persistente: conta sincroniza com o backend (qualquer
 // aparelho, login nunca reseta); visitante fica local e migra ao logar.
 const sincronizarCronograma = useCallback(async(datas?:string[])=>{
   const dono = donoOffline;
   const locais = salvarConcluidosCronograma(dono, datas||[]);
   if(!usuario || !authToken) return locais;
   try{
     const r = await fetch(`${API}/cronograma`,{method:"PUT",headers:{"Content-Type":"application/json",Authorization:`Bearer ${authToken}`},body:JSON.stringify({datas:locais})});
     if(r.ok){ const d = await r.json().catch(()=>null);
       if(d?.datas) { const todas = salvarConcluidosCronograma(dono, d.datas);
         setProximoBloco(lerProximoBloco(dono)); return todas; } }
   }catch{}
   return locais;
 },[donoOffline,usuario,authToken]);
 useEffect(()=>{ if(usuario && authToken) sincronizarCronograma(); },[usuario?.id,authToken]);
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
       blocosFeitos:Array.isArray(blocos)?blocos:[],
       minutosRegistrados:Math.round(Number(log[dataDia])||0),
       minutosHoje:Math.round(Number(log[isoLocal()])||0),
       faseTimer:timer&&typeof timer.faseIdx==="number"?timer.faseIdx:null };
     const nova = [...(Array.isArray(lista)?lista:[]).filter((x:any)=>x?.data!==dataDia), registro];
     localStorage.setItem(chave, JSON.stringify(nova));
     return registro;
   }catch{ return null; }
 },[donoOffline]);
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
       if(sessaoDeDiaEncerrado(timer.iniciadoEm, undefined,
           concluidosCronograma(donoOffline))){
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
       try{ setSidebarRecolhida(localStorage.getItem("bancoiq_sidebar_recolhida")==="1"); }catch{}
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
 /* DPE-PB (ordem do Jon 15:19): disciplina fora do edital (ex.: Direito
    Previdenciario) sai das telas, filas e contagens do aluno — oculta,
    nunca apagada; a contagem oculta e registrada no escopo da tela. */
 const foraDoEdital = concurso?.preset==="dpe-pb"
   ? baseBruta.filter(x=>!EDITAL.includes(canonSubject(x.subject)) && !ehSemClassificacao(x.subject))
   : [];
 const base: Question[] = foraDoEdital.length
   ? baseBruta.filter(x=>EDITAL.includes(canonSubject(x.subject)) || ehSemClassificacao(x.subject))
   : baseBruta;
 // questões do arquivo escolhido (ou de todos), mantendo a ordem do PDF
 const byFile = useMemo(()=>fileFilter==="all" ? base : base.filter(x=>String(x.source_file_id??"")===fileFilter),[base,fileFilter]);
 const subjects = useMemo(()=>{ const extra=Array.from(new Set(byFile.map(x=>canonSubject(x.subject)))).filter(s=>!EDITAL.includes(s)&&!ehSemClassificacao(s)).sort(); return [...EDITAL, ...extra]; },[byFile,EDITAL]);
 const poolSemNivel = useMemo(()=>poolIds ? base.filter(x=>poolIds.includes(x.id)) : subjectFilter==="all" ? byFile : subjectFilter==="A classificar" ? byFile.filter(x=>ehSemClassificacao(x.subject)) : byFile.filter(x=>canonSubject(x.subject)===subjectFilter),[base,byFile,subjectFilter,poolIds]);
 const pool = useMemo(()=>nivelFilter==="all" ? poolSemNivel : poolSemNivel.filter(x=>x.nivel===nivelFilter),[poolSemNivel,nivelFilter]);
 const nivelCounts = useMemo(()=>({all:poolSemNivel.length,medio:poolSemNivel.filter(x=>x.nivel==="medio").length,superior:poolSemNivel.filter(x=>x.nivel==="superior").length}),[poolSemNivel]);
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
   // Servidor gratuito acordando/manutenção de boot: tenta de novo com
   // espera crescente antes de mostrar falha; falha nunca fica no cache.
   const promessa=(async()=>{ for(let i=0;i<3;i++){ try{ const r=await fetch(url,{headers}); if(r.ok) return await r.json(); if(r.status<500) return null; }catch{} if(i<2) await new Promise(res=>setTimeout(res,2000*(i+1)+2000)); } return null; })()
     .then(d=>{ if(!d && cacheRef.current[chave]?.promessa===promessa) delete cacheRef.current[chave]; return d; });
   cacheRef.current[chave]={em:agora,promessa}; return promessa;
 },[]);
 const loadQuestions = useCallback(async(forcar=false)=>{ const d=await buscarCache(`q:${authToken||"v"}`,comAluno(`${API}/questions`),authToken?{Authorization:`Bearer ${authToken}`}:{},60000,forcar);
   if(d){ setApiQuestions(d); limparErroRede("questoes"); } else marcarErroRede("questoes","Não consegui carregar as questões do servidor — a lista pode estar incompleta ou vazia por falha de conexão, não porque seu banco esteja vazio.");
   setLoaded(true); },[authToken,buscarCache,limparErroRede,marcarErroRede]);
 const loadSources = useCallback(async(forcar=false)=>{ const d=await buscarCache(`s:${authToken||"v"}`,comAluno(`${API}/imports`),authToken?{Authorization:`Bearer ${authToken}`}:{},30000,forcar);
   if(d){ setSources(d); limparErroRede("acervo"); } else marcarErroRede("acervo","Não consegui carregar os arquivos do acervo — se a lista aparecer vazia, é falha de conexão, não arquivo apagado."); },[authToken,buscarCache,limparErroRede,marcarErroRede]);
 const loadBanco = useCallback(async()=>{ try{ const r=await fetch(comAluno(`${API}/banco/status`),{headers:authToken?{Authorization:`Bearer ${authToken}`}:{}});
   if(r.ok){ setBancoStatus(await r.json()); limparErroRede("banco"); } else marcarErroRede("banco","Não consegui conferir o estado do acervo base no servidor."); }
   catch{ marcarErroRede("banco","Sem conexão para conferir o estado do acervo base."); } },[authToken,limparErroRede,marcarErroRede]);
 const ativarBase = async () => { if(ativandoBase) return; setAtivandoBase(true); limparErroRede("ativarBase");
   try{ const r=await fetch(comAluno(`${API}/banco/ativar-base`),{method:"POST",headers:authToken?{Authorization:`Bearer ${authToken}`}:{}});
     if(r.ok){ setBancoStatus(await r.json()); await Promise.all([loadQuestions(true),loadSources(true),loadStats(true)]); }
     else { const d=await r.json().catch(()=>null);
       marcarErroRede("ativarBase", d?.detail || `Não foi possível adicionar o acervo base agora (servidor respondeu ${r.status}). Nada foi apagado — toque em Tentar de novo.`); }
   }catch{ marcarErroRede("ativarBase","Sem conexão para adicionar o acervo base. Confira a internet e toque em Tentar de novo — nada foi apagado."); }
   finally{ setAtivandoBase(false); } };
 const authHeaders = useCallback((token=authToken):Record<string,string> => token ? {Authorization:`Bearer ${token}`} : {},[authToken]);
 const loadStats = useCallback(async(forcar=false)=>{ const d=await buscarCache(`st:${authToken||"v"}`,comAluno(`${API}/stats`),authHeaders(),15000,forcar);
   if(d){ setApiStats(d); setStatsAt(new Date()); limparErroRede("estatisticas"); }
   else marcarErroRede("estatisticas","Não consegui carregar suas estatísticas — números zerados ou parados aqui são falha de conexão, não perda de progresso."); },[authHeaders,authToken,buscarCache,limparErroRede,marcarErroRede]);
 const loadHistory = useCallback(async(forcar=false)=>{ const d=await buscarCache(`h:${authToken||"v"}`,comAluno(`${API}/attempts/resumo`),authHeaders(),15000,forcar);
   if(d){ setHistory(d); limparErroRede("historico"); }
   else marcarErroRede("historico","Não consegui carregar seu histórico de respostas — erros e acertos podem não refletir tudo agora."); },[authHeaders,authToken,buscarCache,limparErroRede,marcarErroRede]);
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
         if(r.status===401 || r.status===403){ try{ localStorage.removeItem("bancoiq_token"); localStorage.removeItem("bancoiq_usuario"); }catch{} return; }
         if(!r.ok) throw new TypeError("servidor indisponível");
         const u=await r.json(); setAuthToken(token); setUsuario(u);
         try{ localStorage.setItem("bancoiq_usuario", JSON.stringify(u)); }catch{}
         if(u.tema==="claro"||u.tema==="escuro"||u.tema==="automatico"){ setTemaState(u.tema); aplicarTema(u.tema); } })
       .catch(()=>{ // sem internet: mantém a conta guardada neste aparelho
         try{ const u=JSON.parse(localStorage.getItem("bancoiq_usuario")||"null");
           if(u && u.id){ setAuthToken(token); setUsuario(u); } }catch{} })
       .finally(()=>setAuthChecked(true));
   }
   return ()=>mq.removeEventListener?.("change", onChange);
 },[]);
 // sidebar recolhe sozinha após 20s sem o mouse nela (preferência da conta)
 useEffect(()=>{
   if(!prefsAparencia.recolherSidebarAuto) return;
   const t=window.setTimeout(()=>{ setSidebarRecolhida(true);
     try{ localStorage.setItem("bancoiq_sidebar_recolhida","1"); }catch{} },20000);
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
   const voltou = () => { atualizar(); sincronizarOffline(); loadQuestions(); };
   window.addEventListener("online", voltou);
   window.addEventListener("offline", atualizar);
   return ()=>{ window.removeEventListener("online", voltou); window.removeEventListener("offline", atualizar); };
 },[sincronizarOffline,loadQuestions]);
 useEffect(()=>{ if(authChecked && online) sincronizarOffline(); },[authChecked,online,sincronizarOffline]);
 // Fonte única do próximo bloco: relê a grade ao trocar de tela (editar
 // no Planejamento reflete aqui), ao focar a aba e quando outra aba muda.
 useEffect(()=>{
   const atualizar = () => { const pb = lerProximoBloco(donoOffline); setProximoBloco(pb);
     try{ localStorage.setItem(`bancoiq_proximo_bloco_${donoOffline}`, JSON.stringify(pb)); }catch{}
     try{ window.dispatchEvent(new CustomEvent("bancoiq:proximo-bloco",{detail:pb})); }catch{} };
   atualizar();
   const aoStorage = (e:StorageEvent) => { if(!e.key || e.key.startsWith("bancoiq_plano_grade_")) atualizar(); };
   window.addEventListener("storage",aoStorage); window.addEventListener("focus",atualizar);
   return ()=>{ window.removeEventListener("storage",aoStorage); window.removeEventListener("focus",atualizar); };
 },[donoOffline,view]);
 // Rota inicial pelo hash (link compartilhado) + voltar/avançar
 useEffect(()=>{
   const aplicar = () => { const rota = rotaDoHash();
     if(rota==="inicio"){ setMostrarLanding(true); return; }
     const tela = TELA_POR_ROTA[rota];
     if(tela){ setMostrarLanding(false); setView(tela); return; }
     if(rota){ // rota que não existe: Hoje, com aviso — nunca silêncio
       setMostrarLanding(false); setView("painel");
       setAvisoRota(`O endereço "#/${rota}" não é uma tela do Editalize. Você caiu em Hoje — use o menu para ir aonde queria.`);
       try{ window.history.replaceState(null,"","#/hoje"); }catch{} } };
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
 // Última tela/aba guardadas: F5 sem hash (PWA, link limpo) volta nela.
 useEffect(()=>{ if(!mostrarLanding){ try{
   localStorage.setItem("bancoiq_ultima_tela",view);
   localStorage.setItem("bancoiq_acervo_aba",acervoTab);
 }catch{} } },[view,acervoTab,mostrarLanding]);
 // Concurso da conta: salvo no servidor (logado) ou neste aparelho
 // (visitante). Conta existente sem configuração mantém o preset DPE-PB
 // (concurso do John); conta nova escolhe/configura o próprio edital.
 useEffect(()=>{
   if(concursoValido(usuario?.concurso)){ setConcurso(usuario!.concurso!); return; }
   try{
     const dono = usuario ? `user:${usuario.id}` : "visitante";
     const salvo = JSON.parse(localStorage.getItem(`bancoiq_concurso_${dono}`)||"null");
     if(concursoValido(salvo)){ setConcurso(salvo); return; }
   }catch{}
   if(usuario && (!usuario.criado_em || usuario.criado_em < "2026-12-18")) setConcurso(CONCURSO_DPE);
   else if(usuario) setConcursoAberto(true);
   else setConcurso(null);
 },[usuario?.id, usuario?.concurso]); // eslint-disable-line
 const salvarConcurso = async (c:Concurso) => {
   setConcurso(c); setConcursoAberto(false);
   try{ localStorage.setItem(`bancoiq_concurso_${usuario?`user:${usuario.id}`:"visitante"}`, JSON.stringify(c)); }catch{}
   if(authToken) fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({concurso:c})}).catch(()=>{});
 };
 const abrirConcurso = () => { setConcursoForm({nome:concurso?.nome||"",cargo:concurso?.cargo||"",banca:concurso?.banca||"",dataProva:concurso?.dataProva||"",materias:(concurso?.materias||[]).join("\n")}); setConcursoAberto(true); };
 // Tela -> hash (primeira vez replace, depois push p/ voltar funcionar)
 useEffect(()=>{
   const desejado = mostrarLanding ? "#/inicio" : `#/${ROTA_POR_TELA[view]}`;
   try{ if(window.location.hash!==desejado){
     if(rotaInicialRef.current) window.history.replaceState(null,"",desejado);
     else window.history.pushState(null,"",desejado); } }catch{}
   rotaInicialRef.current = false;
   document.title = mostrarLanding ? (concurso ? `Editalize — ${rotuloConcurso(concurso)}` : "Editalize — DPE-PB · Técnico da Defensoria")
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
       if(delta >= 30000){ // grava em blocos de 30s p/ KPI andar sem spam
         const log = lerLog(); const hoje = diaISO();
         log[hoje] = Math.round(((log[hoje]||0) + delta/60000)*10)/10;
         try{ localStorage.setItem(chaveLog,JSON.stringify(log)); }catch{}
         reg = { iniciadoEm:estado.iniciadoEm, gravadoMs:estudado };
         setLogSessoes(log);
         try{ window.dispatchEvent(new Event("bancoiq:sessoes-atualizadas")); }catch{}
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
       const ini = await fetch(comAluno(`${API}/sessoes-estudo/iniciar`),{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({client_id:`web-${iniciadoEm}`,iniciado_em:new Date(iniciadoEm).toISOString(),disciplina:proximoBloco?.disciplina||null})});
       const sessao = ini.ok ? await ini.json().catch(()=>null) : null;
       const r = sessao?.id ? await fetch(comAluno(`${API}/sessoes-estudo/${sessao.id}/encerrar`),{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({encerrado_em:new Date().toISOString()})}) : ini;
       setSessaoMsg(r.ok ? "Sessão registrada na sua conta."
         : "Sessão salva neste aparelho. A sincronização de sessões ainda não está ativa no servidor.");
     }catch{ setSessaoMsg("Sessão salva neste aparelho (sem conexão para sincronizar)."); }
   };
   tick(); const t = window.setInterval(tick,1000);
   return ()=>window.clearInterval(t);
 },[donoOffline,authToken,authHeaders,proximoBloco?.disciplina]);
 useEffect(()=>{ const k=(e:KeyboardEvent)=>{ if((e.ctrlKey||e.metaKey) && e.key.toLowerCase()==="k"){ e.preventDefault(); setBuscaAberta(true); } };
   window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[]);
 useEffect(()=>{ const t=new URLSearchParams(window.location.search).get("redefinir"); if(!t) return;
   const nova=window.prompt("Digite a nova senha (mínimo 8 caracteres):"); if(!nova) return;
   fetch(`${API}/auth/redefinir-senha`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({token:t,nova_senha:nova})})
     .then(async r=>{ const d=await r.json().catch(()=>({})); window.alert(r.ok?"Senha redefinida. Entre com a nova senha.":(d.detail||"Link inválido ou expirado. Peça a recuperação de novo.")); })
     .catch(()=>window.alert("Sem conexão. Tente abrir o link de novo."))
     .finally(()=>{ try{ const u=new URL(window.location.href); u.searchParams.delete("redefinir"); window.history.replaceState(null,"",u.toString()); }catch{} });
 },[]);
 useEffect(()=>{ if(!authModal) return; const k=(e:KeyboardEvent)=>{ if(e.key==="Escape") setAuthModal(false); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[authModal]);
 useEffect(()=>{ if(!confirmDel) return; const k=(e:KeyboardEvent)=>{ if(e.key==="Escape") setConfirmDel(null); }; window.addEventListener("keydown",k); return ()=>window.removeEventListener("keydown",k); },[confirmDel]);
 useEffect(()=>{ buscarCache(`rev:${authToken||"v"}`,comAluno(`${API}/revisao/hoje`),authHeaders(),30000).then(d=>{ if(d) setRevisoesVencidas(d.vencidas??null); }); },[view,authToken,authHeaders,buscarCache]);
 useEffect(()=>{ if(view==="resolver"||view==="provas"||view==="desempenho") loadHistory(); if(view==="acervo"||view==="resolver"||view==="importar") loadSources(); if(view==="painel"||view==="desempenho") loadStats();
   if(view==="importar"&&!importStatus){ fetch(`${API}/imports/status`).then(r=>r.ok?r.json():null).then(setImportStatus).catch(()=>{}); } },[view,loadSources,loadStats,loadHistory,importStatus]);

 // Painel e Desempenho atualizam sozinhos (tempo real): a cada 3 s enquanto a aba está aberta.
 useEffect(()=>{
   if(view!=="painel" && view!=="desempenho") return;
   const t = window.setInterval(()=>{ if(!document.hidden) loadStats(); },20000);
   return ()=>window.clearInterval(t);
 },[view,loadStats]);
 useEffect(()=>{ setShowOptions(false); },[q?.id,phase]);

 // Sessão de questões sobrevive ao F5: guarda a sessão em andamento
 // neste aparelho (mesmo dono) e restaura na mesma questão.
 const sessaoRestauradaRef = useRef(false);
 useEffect(()=>{
   if(!authChecked || sessaoRestauradaRef.current) return;
   sessaoRestauradaRef.current = true;
   try{
     const bruto = JSON.parse(localStorage.getItem("bancoiq_sessao_questoes")||"null");
     const donoCompativel = bruto?.dono===donoOffline
       || (String(bruto?.dono||"").startsWith("aluno:") && donoOffline.startsWith("user:"));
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
 },[authChecked]);
 useEffect(()=>{
   try{
     if(started && !finished && sessionQuestions.length){
       localStorage.setItem("bancoiq_sessao_questoes", JSON.stringify({
         dono:donoOffline, savedAt:Date.now(), sessionQuestions, index,
         answersMap, attempts, subjectFilter, selected, marcada, cortadas, phase, seconds, paused,
         elapsedSegundos: sessionStartedAt ? Math.max(0,Math.round((Date.now()-sessionStartedAt)/1000)) : 0,
         reviewMode, poolTitle, sessionStartedAt }));
     } else if(sessaoRestauradaRef.current && finished){
       // só apaga ao concluir/encerrar de verdade; nunca por ainda
       // não ter restaurado (era isso que comia a sessão no login)
       localStorage.removeItem("bancoiq_sessao_questoes");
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
   if(t.id in answersMap){ setSelected(answersMap[t.id]); setMarcada(null); setPhase("comment"); }
   else { setSelected(null); setMarcada(null); setPhase("answering"); setSeconds(LIMIT); setPaused(false); }
 };
 const goTo = (i:number) => enter(i,activePool);
 const next = () => { if(reviewMode){ endSession(); setView("erros"); return; } if(index < activePool.length-1) goTo(index+1); else { setPartial(false); setSessionElapsed(sessionStartedAt?Math.round((Date.now()-sessionStartedAt)/1000):attempts.reduce((n,a)=>n+a.elapsed,0)); setFinished(true); } };
 const prev = () => { if(index>0) goTo(index-1); };
 // Refazer: reabre a questão atual para responder de novo (a resposta anterior continua no histórico)
 const redo = () => { if(!q) return; setAnswersMap(m=>{ const n={...m}; delete n[q.id]; return n; }); setSelected(null); setMarcada(null); setCortadas(m=>{ const n={...m}; delete n[q.id]; return n; }); setPhase("answering"); setSeconds(LIMIT); setPaused(false); setShowOptions(false); };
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
   setPoolIds(ids); setPoolTitle(title); setPoolAplicaModo(false); setSessionSize("all"); setShuffleQuestions(true); setAttempts([]); setAnswersMap({}); setFinished(false); setReviewMode(false);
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
   setPoolIds(ids); setPoolTitle(title); setPoolAplicaModo(true); setNivelFilter("all");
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
   setSelected(letter); setPhase("feedback"); setAnswersMap(m=>({...m,[q.id]:letter}));
   const ok = !!q.correct_option && letter===q.correct_option;
   setAttempts(a=>[...a.filter(x=>x.id!==q.id),{id:q.id,correct:ok,subject:q.subject,statement:q.statement,selected:letter,correctOption:q.correct_option,elapsed:Math.max(0,used),fonte:q.fonte,exam_board:q.exam_board,year:q.year,orgao:q.orgao,nivel:q.nivel}]);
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
         const d=await r.json().catch(()=>null); if(d?.revisao?.mensagem) setRevisaoMsg(d.revisao.mensagem); loadStats();loadHistory(); })
       .catch(()=>{ guardarNaFila().catch(()=>{}); }); // caiu a rede: fila, sem perder a resposta
   }
   window.setTimeout(()=>setPhase("comment"),2000);
 };


 // ------------------------------------------------------------ conta e tema
 const mudarTema = (pref:Tema) => {
   setTemaState(pref); aplicarTema(pref);
   if(authToken) fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({tema:pref})}).catch(()=>{});
 };
 const depoisDeEntrar = (token:string, u:Usuario, contaNova=false) => {
   try{ localStorage.setItem("bancoiq_token", token); localStorage.setItem("bancoiq_usuario", JSON.stringify(u)); }catch{}
   setAuthToken(token); setUsuario(u); setAuthModal(false); setAuthSenha(""); setAuthErro(""); setMostrarLanding(false);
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
     if(respostas>0 || mapasLocais>0){ setClaimCount(respostas); setClaimMapas(mapasLocais); }
   }catch{} })();
 };
 const entrarComGoogle = () => {
   if(!GOOGLE_ATIVO){ setAuthErro("Login com Google ainda não ativado. Use e-mail e senha por enquanto."); return; }
   const volta = window.location.origin + window.location.pathname;
   window.location.href = `${SUPABASE_URL}/auth/v1/authorize?provider=google&redirect_to=${encodeURIComponent(volta)}`;
 };
 // Retorno do Google (Supabase): access_token vem no hash da URL.
 useEffect(()=>{
   const hash = window.location.hash || "";
   if(!hash.includes("access_token=")) return;
   const params = new URLSearchParams(hash.replace(/^#/, ""));
   const sbToken = params.get("access_token") || "";
   window.history.replaceState(null, "", window.location.pathname + window.location.search);
   if(!sbToken) return;
   (async()=>{
     try{
       const r = await fetch(`${API}/auth/supabase-google`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({access_token:sbToken})});
       const data = await r.json().catch(()=>({}));
       if(!r.ok) throw new Error(data.detail || "Não foi possível entrar com o Google.");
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
     if(!r.ok) throw new Error(String(data.detail || "Não foi possível vincular. Confira a senha atual.").replace(/^VINCULAR:\s*/,""));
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
       if(!r.ok) throw new Error(data.detail || "Não foi possível continuar. Tente de novo.");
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
     localStorage.removeItem("bancoiq_ultima_tela"); localStorage.removeItem("bancoiq_sessao_questoes"); }catch{}
   setAuthToken(""); setUsuario(null); setAuthModal(false); setClaimCount(null);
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
        && !/bancoiq_(token|usuario|visitante)$/.test(k)){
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
   // Primeira entrada: escolha DPE-PB x explorar + 2 perguntas (sem inventar nada).
   try{ if(localStorage.getItem("bancoiq_onboarding_visitante")!=="1"){ setVisitanteEscolha(null); setAuthModal(false); setOnboarding({passo:1,modo:"dpe"}); return; } }catch{}
   try{ localStorage.setItem("bancoiq_visitante","1"); }catch{}
   setVisitanteEscolha(null); setAuthModal(false); setMostrarLanding(false);
 };
 const concluirOnboarding = () => {
   if(!onboarding) return;
   try{
     localStorage.setItem("bancoiq_onboarding_visitante","1"); localStorage.removeItem("bancoiq_onboarding_pendente");
     localStorage.setItem("bancoiq_visitante","1");
     // Respostas só do visitante neste aparelho; em branco = ainda não sei.
     localStorage.setItem("bancoiq_horas_dia_visitante", onbHoras.trim());
     localStorage.setItem("bancoiq_data_prova_visitante", onbData.trim());
     if(onboarding.modo==="dpe"){
       const c={...CONCURSO_DPE, dataProva: onbData.trim() || CONCURSO_DPE.dataProva};
       localStorage.setItem("bancoiq_concurso_visitante", JSON.stringify(c)); setConcurso(c);
     } else {
       localStorage.removeItem("bancoiq_concurso_visitante"); setConcurso(null);
     }
   }catch{}
   setOnboarding(null); setMostrarLanding(false);
 };
 const continuarComDadosDoAparelho = () => {
   try{ localStorage.setItem("bancoiq_visitante","1"); }catch{}
   setVisitanteEscolha(null); setAuthModal(false);
   // Visitante legado (dados antigos, nunca escolheu objetivo): pergunta
   // agora em vez de ficar para sempre em "Configure seu concurso".
   try{ if(!concurso && localStorage.getItem("bancoiq_onboarding_visitante")!=="1"){
     setOnboarding({passo:1,modo:"dpe"}); return; } }catch{}
   setMostrarLanding(false);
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
     localStorage.removeItem("bancoiq_onboarding_visitante"); localStorage.setItem("bancoiq_onboarding_pendente","1"); localStorage.setItem("bancoiq_visitante","1");
   }catch{}
   window.location.reload();
 };
 const trazerProgresso = async () => {
   try{
     const r = await fetch(`${API}/auth/reivindicar`,{method:"POST",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({aluno:alunoId()})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(data.detail || "Não foi possível trazer o progresso.");
     setClaimMsg(data.message || "Progresso trazido para a sua conta.");
   }catch(e){ setClaimMsg(e instanceof Error ? e.message : "Não foi possível trazer o progresso."); }
   setClaimCount(null); loadStats(); loadHistory();
 };
 const abrirConta = (mode:"entrar"|"criar") => { setAuthMode(mode); setAuthErro(""); setContaMsg(""); setNomeConta(nomeExibicaoConta(usuario?.nome)); setAuthModal(true); aquecerBackend(); loadStats(); };
 const salvarNomeConta = async () => {
   if(!authToken || salvandoNome) return;
   setSalvandoNome(true); setContaMsg("");
   try{
     const r = await fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({nome:nomeExibicaoConta(nomeConta)})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(data.detail || "Não foi possível salvar o nome.");
     setUsuario(data);
     try{ localStorage.setItem("bancoiq_usuario", JSON.stringify(data)); }catch{}
     setContaMsg("Nome atualizado.");
   }catch(e){ setContaMsg(e instanceof TypeError ? "Sem conexão com o servidor. Tente novamente." : (e instanceof Error ? e.message : "Não foi possível salvar o nome.")); }
   finally{ setSalvandoNome(false); }
 };
 const nomeExibicaoConta = (n?: string | null) => (n || "").trim().replace(/\S+/g, w => /^(de|da|do|das|dos|e)$/i.test(w) ? w.toLowerCase() : w.charAt(0).toUpperCase() + (w === w.toLowerCase() || w === w.toUpperCase() ? w.slice(1).toLowerCase() : w.slice(1)));
 const inicialConta = (usuario?.nome || usuario?.email || "B").trim().charAt(0).toUpperCase();
 const [enviandoFoto,setEnviandoFoto] = useState(false);
 const salvarFotoConta = async (foto:string) => {
   if(!authToken || enviandoFoto) return;
   setEnviandoFoto(true); setContaMsg("");
   try{
     const r = await fetch(`${API}/auth/preferencias`,{method:"PUT",headers:{"Content-Type":"application/json",...authHeaders()},body:JSON.stringify({foto})});
     const data = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(data.detail || "Não foi possível salvar a foto.");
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
 // FONTE ÚNICA da matéria de hoje (Hoje, fila, Planejamento, Objetivos
 // e seletor do cronômetro leem daqui): DPE = dia vigente do cronograma;
 // outro concurso = gira as matérias dele; explorar/sem concurso = gira
 // as 13 do acervo DPE-PB (rotulado como explorar, sem inventar objetivo).
 const disciplinaDoDia = (concurso?.preset==="dpe-pb" ? proximoBloco?.disciplina : "")
   || materiaDoDiaGenerica(concurso) || materiaDoDiaGenerica(CONCURSO_DPE) || "";
 const rotuloObjetivo = concurso ? rotuloConcurso(concurso) : "Modo explorar · acervo DPE-PB";
 const temaLabel = tema==="claro" ? "Claro" : tema==="escuro" ? "Escuro" : "Automático";
 const temaIcon = tema==="claro" ? <Sun size={18}/> : tema==="escuro" ? <Moon size={18}/> : <Monitor size={18}/>;
 const proximoTema:Tema = tema==="claro" ? "escuro" : tema==="escuro" ? "automatico" : "claro";
 const temaSelector = <div className="grid grid-cols-3 gap-2" role="group" aria-label="Tema">
   {([["claro","Claro",Sun],["escuro","Escuro",Moon],["automatico","Automático",Monitor]] as const).map(([id,label,Icon])=>
     <button key={id} onClick={()=>mudarTema(id)} aria-pressed={tema===id} className={`flex min-w-0 flex-wrap items-center justify-center gap-x-1.5 gap-y-0.5 rounded-xl border px-1.5 py-2.5 text-[11px] font-semibold leading-tight sm:text-xs ${tema===id?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}><Icon size={15} className="shrink-0"/><span className="min-w-0 break-words text-center">{label}</span></button>)}
 </div>;

 const baixarPacoteOffline = async (disciplina:string, nivel:string) => {
   if(baixandoPacote) return;
   setBaixandoPacote(true); setOfflineMsg("");
   try{
     const params = new URLSearchParams();
     if(disciplina) params.set("disciplina", disciplina);
     if(nivel) params.set("nivel", nivel);
     params.set("aluno", alunoId()); const r = await fetch(`${API}/offline/pacote?${params.toString()}`,{headers:authHeaders()});
     const dados = await r.json().catch(()=>({}));
     if(!r.ok) throw new Error(dados.detail || "Não consegui baixar o pacote agora.");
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
   try{ const r=await fetch(comAluno(`${API}/attempts`),{method:"DELETE",headers:authHeaders()}); if(!r.ok) throw new Error(); }catch{ window.alert("Não foi possível limpar agora. Tente de novo em 1 minuto."); return; }
   await removerDaFila(filaOffline.map(f=>f.client_id)); setFilaOffline([]);
   endSession(); setHistory({answered_ids:[],error_ids:[]}); await loadStats();
 };
 const errMsg = (e:unknown) => e instanceof TypeError ? "Não consegui falar com o servidor agora. Ele pode estar acordando: espere 1 minuto e tente de novo — nada foi perdido." : (e instanceof Error ? e.message : "Falha na operação.");
 const upload = async () => {
   if(!files.length || uploading) return;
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
         if(impTipo){ data.append("fonte",impTipo); data.append("prova_oficial",impTipo==="oficial_fcc"?"true":"false"); }
       }
       const r = await fetch(comAluno(`${API}/imports`),{method:"POST",body:data,headers:authHeaders()});
       const result = await r.json();
       if(!r.ok) throw new Error(`${f.name}: ${result.detail || "Falha no envio"}`);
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
     if(!r.ok) throw new Error(result.detail || "Falha ao reprocessar");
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
     if(!r.ok) throw new Error(result.detail || "Falha ao excluir");
     setUploadMessage(result.message);
     await loadQuestions(); await loadSources();
   } catch(e) { setUploadMessage(errMsg(e)); }
   finally { setBusyId(null); }
 };

 const session = useMemo(()=>({total:attempts.length,correct:attempts.filter(a=>a.correct).length}),[attempts]);
 const optionsByLetter: Record<string,string> = q ? {A:q.option_a,B:q.option_b,C:q.option_c,D:q.option_d,E:q.option_e} : {};
 const displayLetters = q?.displayLetters ?? [...letters];
 const abs = Math.abs(seconds);
 const mmss = `${seconds<0?"+":""}${String(Math.floor(abs/60)).padStart(2,"0")}:${String(abs%60).padStart(2,"0")}`;
 const overtime = seconds<=0 && phase==="answering";
 const card = "min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-[18px]";
 const bySubject = useMemo(()=>{ const m:Record<string,number>={}; base.forEach(x=>{const k=canonSubject(x.subject); m[k]=(m[k]||0)+1}); return Object.entries(m).sort((a,b)=>b[1]-a[1]); },[base]);

 const offlineCard = <OfflineCard online={online} usandoOffline={usandoOffline} pacote={pacote}
   pendentes={pendentesOffline} recusadas={recusadasOffline} sincronizando={sincronizando}
   baixando={baixandoPacote} mensagem={offlineMsg} disciplinas={EDITAL.filter(d=>d!=="A classificar")}
   questoesOnline={apiQuestions} onBaixar={baixarPacoteOffline} onApagar={apagarPacoteOffline}
   onSincronizar={sincronizarOffline}
   onUsarOffline={(usar)=>{ setUsandoOffline(usar); setPoolIds(null); setPoolTitle(""); setSubjectFilter("all"); setFileFilter("all"); endSession(); setView("resolver"); }} />;
 const demoBanner = (bancoStatus ? !bancoStatus.base_ativada : loaded && apiQuestions.length===0) && <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-violet-200 bg-blue-50 p-4">
   <div className="min-w-0 max-w-xl"><div className="flex items-center gap-2 font-bold text-blue-900"><Database size={18}/> Seu banco de questões está zerado</div>
   <p className="mt-1 text-sm leading-6 text-blue-900/80">O acervo base{bancoStatus?` (${plural(bancoStatus.questoes_base,"questão","questões")})`:""} existe e está intacto no servidor — ele só ainda não foi adicionado a esta conta{bancoStatus&&bancoStatus.questoes_pessoais>0?` (suas ${plural(bancoStatus.questoes_pessoais,"questão pessoal","questões pessoais")} continuam aqui)`:""}. Conta nova nasce assim, separada das outras; zerar o progresso não apaga questões nem desativa o acervo. Toque para adicionar grátis, ou importe o seu material.</p></div>
   <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:flex-wrap">
     <button onClick={ativarBase} disabled={ativandoBase} className="min-h-[44px] w-full whitespace-normal rounded-xl bg-blue-600 px-4 py-2.5 text-center text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50 sm:w-auto">{ativandoBase?"Adicionando…":"Adicionar acervo base grátis"}</button>
     <button onClick={()=>setView("importar")} className="min-h-[44px] w-full whitespace-normal rounded-xl border border-blue-300 bg-white px-4 py-2.5 text-center text-sm font-semibold text-blue-900 hover:bg-blue-50 sm:w-auto">Importar meu material</button>
   </div></div>;

 const uploadCard = <div className={card}>
  <div className="flex items-center gap-2 font-bold"><FileUp size={18} className="text-blue-600"/> Adicionar ao acervo</div>
  <p className="mt-2 text-sm leading-6 text-slate-500">Envie PDF, Word, TXT ou foto com questões. O Editalize separa enunciado e alternativas e incorpora ao acervo sem duplicar. Gabarito no arquivo é vinculado sozinho; sem gabarito, a questão aguarda na Curadoria — nunca inventamos a resposta.</p>
  <p className="mt-1.5 text-xs leading-5 text-slate-500">Privacidade: o arquivo fica no seu banco pessoal{usuario?"":" de visitante, vinculado a este navegador"}. Trechos do arquivo podem ser lidos por IA só para extrair as questões — não envie documento pessoal ou sigiloso.</p>
  {importStatus && <p className={`mt-3 rounded-lg p-3 text-xs leading-5 ${importStatus.ai_available?"bg-emerald-50 text-emerald-900":"bg-amber-50 text-amber-900"}`}>{importStatus.message}</p>}
  <label className={`mt-4 block rounded-xl border-2 border-dashed border-slate-300 p-4 text-center ${uploading?"pointer-events-none opacity-50":"cursor-pointer hover:border-blue-400"}`}><FileUp className="mx-auto text-slate-400"/><span className="mt-2 block text-sm font-semibold text-slate-700">{files.length>1?plural(files.length,"arquivo selecionado","arquivos selecionados"):(file?nomeAmigavel(file.name):"Selecionar arquivos")}</span><span className="mt-1 block text-xs leading-5 text-slate-500">PDF, Word, TXT ou foto. Gabarito em arquivo separado? Envie junto, com “gabarito” no nome.</span>{files.length>0&&<span className="mt-2 block break-words text-xs text-slate-500" title={files.map(f=>f.name).join(", ")}>{files.map(f=>nomeAmigavel(f.name)).join(" · ")}</span>}<input id="import-file-input" type="file" accept=".pdf,.doc,.docx,.odt,.rtf,.txt,.md,.csv,.html,.htm,.png,.jpg,.jpeg,.webp,.heic,.heif,.tif,.tiff,.bmp,.gif,image/*" className="hidden" multiple disabled={uploading} onChange={e=>{setFiles(Array.from(e.target.files||[])); setUploadResults([]); setLastImport(null); setUploadMessage("");}}/></label>
  <div className="mt-4 rounded-xl border border-slate-200 p-3">
   <div className="text-sm font-bold text-slate-800">Etiqueta do material <span className="font-normal text-slate-500">(opcional)</span></div>
   <div className="mt-3 grid grid-cols-2 gap-2" role="group" aria-label="Tipo de material">
    {([["","Não informar"],["oficial_fcc","Prova oficial"],["inedita","Questões inéditas"],["material_john","Meu material"]] as const).map(([v,label])=>
     <button key={v||"nao"} type="button" onClick={()=>setImpTipo(v)} aria-pressed={impTipo===v} className={`rounded-xl border px-2 py-2.5 text-sm font-semibold ${impTipo===v?"border-blue-600 bg-blue-600 text-white":"border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>{label}</button>)}
   </div>
   <div className="mt-3 text-sm font-medium text-slate-700">Nível das questões</div>
   <div className="mt-1 grid grid-cols-3 gap-2" role="group" aria-label="Nível das questões">
    {([["","Não informar"],["medio","Médio"],["superior","Superior"]] as const).map(([v,label])=>
     <button key={v||"nao"} type="button" onClick={()=>setImpNivel(v)} aria-pressed={impNivel===v} className={`rounded-xl border px-2 py-2.5 text-sm font-semibold ${impNivel===v?"border-blue-600 bg-blue-600 text-white":"border-slate-200 bg-white text-slate-700 hover:bg-slate-50"}`}>{label}</button>)}
   </div>
   <div className="mt-3 grid grid-cols-2 gap-3">
    <label className="block text-sm font-medium text-slate-700">Banca<input type="text" value={impBanca} onChange={e=>setImpBanca(e.target.value)} placeholder="FCC" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Ano da prova<input type="number" inputMode="numeric" min={1900} max={2100} value={impAno} onChange={e=>setImpAno(e.target.value)} placeholder="2023" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Órgão<input type="text" value={impOrgao} onChange={e=>setImpOrgao(e.target.value)} placeholder="Ex.: TRT-13, DPE-PB" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
    <label className="block text-sm font-medium text-slate-700">Cargo<input type="text" value={impCargo} onChange={e=>setImpCargo(e.target.value)} placeholder="Ex.: Técnico, Analista" className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm"/></label>
   </div>
   <p className="mt-2 text-xs leading-5 text-slate-500">Sem etiqueta, a importação funciona igual. Reenviar arquivo já importado só atualiza a etiqueta, sem duplicar.</p>
  </div>
  <button disabled={!file||uploading} onClick={upload} className="mt-3 w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">{uploading?"Enviando e lendo questões… (pode levar alguns minutos)":"Enviar para o acervo"}</button>
  {lastImport && <div className="mt-3 grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.questions_read??0}</div><div className="text-[11px] text-slate-500">questões lidas</div></div>
    <div className="kpi-card rounded-xl bg-emerald-50 p-3"><div className="text-lg font-bold tabular-nums text-emerald-800">{lastImport.questions_created??0}</div><div className="text-[11px] text-emerald-700">novas no acervo</div></div>
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.duplicates_ignored??0}</div><div className="text-[11px] text-slate-500">repetidas ignoradas</div></div>
    <div className="kpi-card rounded-xl bg-amber-50 p-3"><div className="text-lg font-bold tabular-nums text-amber-800">{lastImport.pending_answer??0}</div><div className="text-[11px] text-amber-700">aguardando gabarito</div></div>
  </div>}
  {uploadResults.length>0 && (()=>{ const allDup = uploadResults.every(r=>r.duplicado); const someDup = uploadResults.some(r=>r.duplicado);
    return <div className={`mt-4 rounded-2xl border p-4 ${allDup?"border-amber-200 bg-amber-50":"border-emerald-200 bg-emerald-50"}`} role="status">
     <div className="flex items-start gap-3">
      {allDup ? <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-amber-500 text-white"><CheckCircle2 size={22}/></span>
              : <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-emerald-600 text-white"><CheckCircle2 size={22}/></span>}
      <div className="min-w-0 flex-1">
       <div className={`font-bold ${allDup?"text-amber-900":"text-emerald-900"}`}>{allDup ? "Este PDF já consta na base de questões." : uploadResults.length>1 ? "Arquivos enviados e incorporados ao acervo" : "PDF enviado e incorporado ao acervo"}</div>
       <div className="mt-1 space-y-2">
        {uploadResults.map((r,i)=><div key={i} className="text-sm leading-6 text-slate-700">
         <span className="break-words font-semibold" title={r.sent_name||r.original_name}>{nomeAmigavel(r.sent_name||r.original_name)}</span>
         {r.duplicado
           ? <span className="block text-amber-900">{r.message}</span>
           : <span className="block">{plural(r.questions_read??0,"questão lida","questões lidas")} · {plural(r.questions_created??0,"nova no acervo","novas no acervo")} · {plural(r.duplicates_ignored??0,"repetida ignorada","repetidas ignoradas")} · {plural(r.pending_answer??0,"aguardando gabarito","aguardando gabarito")}{(r.fonte||r.nivel)&&<span className="block font-semibold text-blue-900">Etiqueta: {[r.fonte==="oficial_fcc"?"Prova oficial FCC":r.fonte==="inedita"?"Inéditas":r.fonte==="material_john"?"Meu material":"", nivelLabel(r.nivel), r.orgao||"", r.ano?String(r.ano):""].filter(Boolean).join(" · ")}</span>}</span>}
        </div>)}
       </div>
       {someDup && !allDup && <p className="mt-1 text-xs text-amber-800">Arquivo igual ao que já estava na base foi recusado, sem duplicar questões.</p>}
      </div>
     </div>
     <button onClick={()=>{setUploadResults([]); setLastImport(null); setUploadMessage(""); document.getElementById("import-file-input")?.click();}} className="mt-4 w-full rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Enviar outro arquivo</button>
    </div>; })()}
  {uploadMessage&&<p className="mt-3 whitespace-pre-line rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900">{uploadMessage}</p>}
 </div>;

 const modalConcurso = concursoAberto && (
  <div className="fixed inset-0 z-[90] grid place-items-center overflow-y-auto bg-slate-950/60 p-4" role="dialog" aria-modal="true" aria-label="Configurar meu concurso">
   <div className="w-full max-w-lg rounded-3xl bg-white p-6 shadow-2xl">
    <h2 className="text-xl font-extrabold text-slate-900">Qual é o seu concurso?</h2>
    <p className="mt-1 text-sm leading-6 text-slate-500">A plataforma se organiza pelo seu edital: matérias, objetivos, contagem até a prova e simulado. Dá para trocar depois em Minha conta.</p>
    <button onClick={()=>salvarConcurso(CONCURSO_DPE)} className="mt-4 w-full rounded-2xl border-2 border-violet-200 bg-violet-50 px-4 py-3 text-left hover:border-violet-400">
      <span className="block font-extrabold text-slate-900">DPE-PB · Técnico da Defensoria</span>
      <span className="text-sm text-slate-500">Banca FCC · prova prevista para 28/02/2027 (cronograma do edital) · edital já mapeado</span>
    </button>
    <form className="mt-4 space-y-3" onSubmit={e=>{e.preventDefault(); if(!concursoForm.nome.trim()) return;
      salvarConcurso({nome:concursoForm.nome.trim(),cargo:concursoForm.cargo.trim(),banca:concursoForm.banca.trim(),dataProva:concursoForm.dataProva,materias:concursoForm.materias.split("\n").map(m=>m.trim()).filter(Boolean)});}}>
     <label className="block text-sm font-semibold text-slate-700">Outro concurso — nome/órgão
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
      <textarea rows={5} value={concursoForm.materias} onChange={e=>setConcursoForm(f=>({...f,materias:e.target.value}))} placeholder={"Língua Portuguesa\nRaciocínio Lógico\nInformática"} className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <div className="flex gap-2 pt-1">
      <button type="submit" className="flex-1 rounded-full bg-violet-700 px-4 py-3 text-sm font-bold text-white hover:bg-violet-800">Salvar meu concurso</button>
      {concurso && <button type="button" onClick={()=>setConcursoAberto(false)} className="rounded-full border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700">Cancelar</button>}
     </div>
    </form>
   </div>
  </div>);
 const modalConta = (
  <div className={`${usuario?"bg-black/60 backdrop-blur-sm":"entrada-fundo"} fixed inset-0 z-50 grid place-items-center p-3 sm:p-4`} style={{height:"100dvh",paddingBottom:"max(0.75rem, env(safe-area-inset-bottom))"}} onClick={()=>setAuthModal(false)}>
   <div role="dialog" aria-modal="true" aria-label="Minha conta" className={`entrada-cartao sem-barra-rolagem flex max-h-full w-full flex-col overflow-hidden rounded-3xl shadow-2xl ${usuario?"max-w-4xl":"max-w-md overflow-y-auto p-4 sm:p-5"}`} onClick={e=>e.stopPropagation()}>
    {!usuario && <div className="relative mb-2 text-center">
     <button onClick={()=>setAuthModal(false)} aria-label="Fechar" className="absolute -right-1 -top-1 grid h-9 w-9 place-items-center rounded-full bg-slate-100 text-slate-600 transition hover:bg-slate-200"><X size={18}/></button>
     <div className="mx-auto grid h-11 w-11 place-items-center rounded-2xl bg-blue-600 text-white"><GraduationCap size={22}/></div>
     <div className="mt-2.5 text-xl font-extrabold tracking-tight text-slate-900">Editalize</div>
     <div className="text-xs text-slate-500">{concurso ? rotuloConcurso(concurso) : "Seu concurso"} · grátis, sem plano</div>
     <p className="mx-auto mt-2 max-w-sm text-xs leading-5 text-slate-500">Visitante: progresso só neste navegador. Com conta, acompanha você em qualquer aparelho.</p>
    </div>}
    {usuario ? <div className="flex min-h-0 flex-1 flex-col text-left sm:grid sm:grid-cols-[216px_minmax(0,1fr)]">
     {/* menu interno da conta */}
     <aside className="shrink-0 border-b border-slate-200 p-4 sm:border-b-0 sm:border-r sm:p-5">
      <div className="flex items-center gap-3">
       <div className="relative shrink-0">
        <div className="grid h-12 w-12 place-items-center overflow-hidden rounded-full bg-blue-600 text-lg font-extrabold text-white ring-2 ring-violet-300/50" aria-hidden>{usuario.foto ? <img src={usuario.foto} alt="Foto de perfil" className="h-full w-full object-cover"/> : inicialConta}</div>
        <label title={usuario.foto?"Trocar foto":"Adicionar foto de perfil"} aria-label={usuario.foto?"Trocar foto":"Adicionar foto de perfil"}
         className={`absolute -bottom-1 -right-1 grid h-7 w-7 cursor-pointer place-items-center rounded-full bg-white text-violet-700 shadow transition hover:scale-105 ${enviandoFoto?"pointer-events-none opacity-50":""}`}>
         <Camera size={14}/>
         <input type="file" accept="image/*" className="hidden" disabled={enviandoFoto} onChange={e=>{escolherFoto(e.target.files?.[0]); e.target.value="";}}/>
        </label>
       </div>
       <div className="min-w-0">
        <div className="break-words text-sm font-extrabold leading-snug text-slate-900">{nomeExibicaoConta(usuario.nome) || "Minha conta"}</div>
        <div className="break-all text-xs leading-snug text-slate-500">{usuario.email}</div>
        <span className="mt-1 inline-block rounded-full bg-emerald-500/20 px-2 py-0.5 text-[11px] font-bold text-emerald-700">Tudo grátis</span>
       </div>
      </div>
      <nav aria-label="Seções da conta" className="sem-barra-rolagem -mx-1 mt-4 flex gap-1 overflow-x-auto px-1 pb-1 sm:mx-0 sm:flex-col sm:overflow-visible sm:px-0 sm:pb-0">
       {([["perfil","Perfil",UserRound],["acesso","Acesso",BadgeCheck],["armazenamento","Armazenamento",HardDrive],["aparencia","Aparência",Palette]] as const).map(([id,label,Icon])=>
        <button key={id} onClick={()=>setContaSecao(id)} aria-current={contaSecao===id?"page":undefined}
         className={`menu-item flex shrink-0 items-center gap-2.5 rounded-xl px-3 py-2.5 text-left sm:w-full ${contaSecao===id?"ativo":""}`}>
         <Icon size={18}/><span className="menu-nome">{label}</span>
        </button>)}
      </nav>
      <div className="mt-3 sm:mt-4">
       <button onClick={sair} className="flex w-full items-center justify-center gap-2.5 rounded-xl bg-red-500/10 px-3 py-2.5 text-sm font-bold text-red-600 transition hover:bg-red-500/20 sm:justify-start"><LogOut size={18}/> Sair da conta</button>
      </div>
     </aside>

     {/* conteúdo da seção */}
     <div className="sem-barra-rolagem min-h-0 flex-1 overflow-y-auto overscroll-contain p-5 pb-8 sm:p-7" style={{WebkitOverflowScrolling:"touch",paddingBottom:"max(2rem, env(safe-area-inset-bottom))"}}>
      <div className="flex items-start justify-between gap-3">
       <div>
        <h3 className="text-xl font-extrabold tracking-tight text-slate-900">
         {contaSecao==="perfil"?"Perfil":contaSecao==="acesso"?"Acesso":contaSecao==="armazenamento"?"Armazenamento":"Aparência"}</h3>
        <p className="mt-1 text-sm text-slate-500">
         {contaSecao==="perfil"?"Foto, nome e seus números de estudo."
          :contaSecao==="acesso"?"Tudo liberado, sem plano e sem compra."
          :contaSecao==="armazenamento"?"Uso real dos seus dados, medido neste aparelho e na conta."
          :"Tema, cor, luz azul, módulos e recolhimento automático."}</p>
       </div>
       <button onClick={()=>setAuthModal(false)} aria-label="Fechar" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-600 transition hover:bg-slate-200"><X size={18}/></button>
      </div>

      {contaSecao==="perfil" && <div className="mt-5 space-y-4">
       <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {([[apiStats?fmtNum(apiStats.attempts):"—","respostas registradas"],[apiStats&&apiStats.attempts?`${pct(apiStats.correct,apiStats.attempts)}%`:"—","taxa de acerto"],[apiStats&&apiStats.attempts?`${apiStats.avg_seconds}s`:"—","tempo médio por questão"],[revisoesVencidas??"—","revisões vencidas"]] as const).map(([v,r])=>
         <div key={r} className="conta-secao kpi-card rounded-2xl p-4">
          <div className="text-xl font-extrabold tabular-nums text-slate-900">{v}</div>
          <div className="mt-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">{r}</div>
         </div>)}
       </div>
       <section className="conta-secao rounded-2xl p-5">
        <label className="block text-sm font-semibold text-slate-700">Nome
         <span className="mt-1.5 flex gap-2">
          <input type="text" autoComplete="name" maxLength={80} value={nomeConta} onChange={e=>setNomeConta(e.target.value)} onBlur={e=>setNomeConta(nomeExibicaoConta(e.target.value))} placeholder="Como quer ser chamado" className="min-w-0 flex-1 rounded-full border border-slate-200 px-4 py-3 text-sm"/>
          <button onClick={salvarNomeConta} disabled={salvandoNome || nomeConta.trim()===(usuario.nome||"")} className="shrink-0 rounded-full bg-blue-600 px-5 py-3 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-40">{salvandoNome?"Salvando…":"Salvar"}</button>
         </span>
        </label>
        <dl className="mt-4 space-y-2 text-sm">
         <div className="flex flex-wrap justify-between gap-2"><dt className="text-slate-500">E-mail</dt><dd className="break-all font-semibold text-slate-800">{usuario.email}</dd></div>
         {usuario.criado_em && <div className="flex flex-wrap justify-between gap-2"><dt className="text-slate-500">Conta criada em</dt><dd className="font-semibold text-slate-800">{new Date(usuario.criado_em).toLocaleDateString("pt-BR")}</dd></div>}
        </dl>
        <div className="mt-4 flex flex-wrap gap-2">
         <label className={`cursor-pointer rounded-full bg-blue-600 px-4 py-2.5 text-sm font-bold text-white transition hover:bg-blue-700 ${enviandoFoto?"pointer-events-none opacity-50":""}`}>
          {enviandoFoto ? "Enviando foto…" : usuario.foto ? "Trocar foto" : "Adicionar foto de perfil"}
          <input type="file" accept="image/*" className="hidden" disabled={enviandoFoto} onChange={e=>{escolherFoto(e.target.files?.[0]); e.target.value="";}}/>
         </label>
         {usuario.foto && <button onClick={()=>salvarFotoConta("")} disabled={enviandoFoto} className="rounded-full border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 disabled:opacity-50">Remover foto</button>}
        </div>
        <p className="mt-2 text-xs leading-5 text-slate-500">A foto é recortada em quadrado e reduzida no aparelho antes de salvar na conta (limite de 15 MB por imagem).</p>
        {contaMsg && <p role="status" className="mt-2 text-sm font-medium text-emerald-700">{contaMsg}</p>}
       </section>
       <section className="conta-secao rounded-2xl p-5">
        <div className="text-sm font-semibold text-slate-700">Meu concurso</div>
        <p className="mt-1 text-sm text-slate-500">{concurso ? `${rotuloConcurso(concurso)}${concurso.banca?` · banca ${concurso.banca}`:""}${concurso.dataProva?` · prova em ${concurso.dataProva.split("-").reverse().join("/")}`:""}` : "Nenhum concurso configurado ainda."}</p>
        <button onClick={abrirConcurso} className="mt-3 rounded-full bg-violet-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-violet-800">{concurso?"Trocar de concurso":"Configurar meu concurso"}</button>
       </section>
      </div>}

      {contaSecao==="acesso" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-5">
        <div className="flex items-center gap-3">
         <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-blue-600 text-white"><BadgeCheck size={22}/></span>
         <div>
          <div className="text-base font-extrabold text-slate-900">Acesso completo · gratuito</div>
          <p className="text-sm text-slate-500">Sem plano, sem assinatura, sem compra dentro do Editalize.</p>
         </div>
        </div>
        <ul className="mt-4 grid gap-2 text-sm text-slate-700 sm:grid-cols-2">
         {["Questões oficiais FCC e inéditas","Lei seca com marcador e comentários","Planejamento, sessões e mural","Flashcards e revisão espaçada","Simulados no formato do edital","Estante, mapas mentais e offline","Objetivos e revisão de véspera","Leitura das questões por IA"].map(item=>
          <li key={item} className="flex items-start gap-2"><CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600"/>{item}</li>)}
        </ul>
       </section>
       <section className="conta-secao rounded-2xl p-5">
        <h4 className="text-sm font-extrabold text-slate-900">Seus dados são só seus</h4>
        <p className="mt-1 text-sm leading-6 text-slate-600">Progresso, banco pessoal, mapas e marcações ficam na sua conta. Conta nova de outra pessoa começa zerada, sem ver nada seu.</p>
        <button onClick={()=>{setAuthModal(false); setConfirmClear(true);}} className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-red-700 underline-offset-4 hover:underline"><Trash2 size={14}/> Excluir meu progresso</button>
       </section>
      </div>}

      {contaSecao==="armazenamento" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-5">
        <div className="flex flex-wrap items-end justify-between gap-2">
         <div>
          <div className="text-3xl font-extrabold text-slate-900">{fmtBytes(usoArmazenamento?.uso)}</div>
          <p className="mt-1 text-sm text-slate-500">usados neste aparelho pelo Editalize{usoArmazenamento?.quota?` · espaço disponível no navegador: ${fmtBytes(usoArmazenamento.quota)}`:""}</p>
         </div>
         <HardDrive size={28} className="text-blue-600"/>
        </div>
        {usoArmazenamento?.uso!=null && usoArmazenamento?.quota ?
         <div className="mt-4 h-2.5 overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-valuenow={Math.min(100,Math.round(usoArmazenamento.uso/usoArmazenamento.quota*100))} aria-valuemin={0} aria-valuemax={100}>
          <div className="h-full rounded-full bg-blue-600 transition-all" style={{width:`${Math.max(1,Math.min(100,usoArmazenamento.uso/usoArmazenamento.quota*100))}%`}}/>
         </div> : <p className="mt-3 text-sm text-slate-500">Este navegador não informa o uso total; abaixo está o que dá para medir de verdade.</p>}
       </section>
       <section className="conta-secao rounded-2xl p-5">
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
        <p className="mt-3 text-xs leading-5 text-slate-500">O uso total é medido pelo navegador (pacote offline, caches e dados locais). O tamanho dos dados da conta não entra nessa conta do aparelho.</p>
       </section>
      </div>}

      {contaSecao==="aparencia" && <div className="mt-5 space-y-4">
       <section className="conta-secao rounded-2xl p-5">
        <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><Palette size={16}/> Tema</h4>
        <div className="mt-3">{temaSelector}</div>
        <p className="mt-2 text-xs leading-5 text-slate-500">Salvo na conta, acompanha você nos outros aparelhos.</p>
        <h4 className="mt-5 text-sm font-extrabold text-slate-900">Cor do tema</h4>
        <div className="mt-3 flex flex-wrap gap-2" role="group" aria-label="Cor do tema">
         {(Object.keys(CORES_TEMA) as CorTema[]).map(cor=>
          <button key={cor} onClick={()=>mudarPrefsAparencia({cor})} aria-pressed={prefsAparencia.cor===cor}
           className={`flex items-center gap-2 rounded-full border px-3 py-2 text-sm font-semibold transition ${prefsAparencia.cor===cor?"border-blue-600 bg-blue-50 text-slate-900":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>
           <span className="h-4 w-4 rounded-full ring-2 ring-white" style={{background:CORES_TEMA[cor].primario}} aria-hidden/>
           {CORES_TEMA[cor].nome}
          </button>)}
        </div>
       </section>

       <section className="conta-secao rounded-2xl p-5">
        <div className="flex items-center justify-between gap-3">
         <div>
          <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><Eye size={16}/> Filtro de luz azul</h4>
          <p className="mt-1 text-sm text-slate-500">Camada quente sobre a tela para estudar à noite.</p>
         </div>
         <button role="switch" aria-checked={prefsAparencia.luzAzul} aria-label="Filtro de luz azul"
          onClick={()=>mudarPrefsAparencia({luzAzul:!prefsAparencia.luzAzul})}
          className={`relative h-8 w-14 shrink-0 rounded-full transition ${prefsAparencia.luzAzul?"bg-blue-600":"bg-slate-300"}`}>
          <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${prefsAparencia.luzAzul?"left-7":"left-1"}`}/>
         </button>
        </div>
        {prefsAparencia.luzAzul && <label className="mt-4 block text-sm font-semibold text-slate-700">
         Intensidade: {prefsAparencia.luzIntensidade}%
         <input type="range" min={10} max={60} step={5} value={prefsAparencia.luzIntensidade}
          onChange={e=>mudarPrefsAparencia({luzIntensidade:Number(e.target.value)})}
          className="mt-2 w-full accent-violet-600" aria-label="Intensidade do filtro de luz azul"/>
        </label>}
       </section>

       <section className="conta-secao rounded-2xl p-5">
        <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900"><LayoutGrid size={16}/> Módulos no menu</h4>
        <p className="mt-1 text-sm text-slate-500">Desligue o que não usa. Hoje e Questões ficam sempre.</p>
        <div className="mt-3 grid gap-1 sm:grid-cols-2">
         {navItems.filter(([id])=>id!=="painel"&&id!=="resolver").map(([id,label,Icon])=>{
          const ligado=!prefsAparencia.modulosOcultos.includes(id);
          return <div key={id} className="flex items-center justify-between gap-2 rounded-xl px-2 py-2 hover:bg-slate-50">
           <span className="flex min-w-0 items-center gap-2.5 text-sm font-medium text-slate-700"><Icon size={18}/><span className="truncate">{label}</span></span>
           <button role="switch" aria-checked={ligado} aria-label={`Módulo ${label}`}
            onClick={()=>mudarPrefsAparencia({modulosOcultos:ligado?[...prefsAparencia.modulosOcultos,id]:prefsAparencia.modulosOcultos.filter(m=>m!==id)})}
            className={`relative h-7 w-12 shrink-0 rounded-full transition ${ligado?"bg-blue-600":"bg-slate-300"}`}>
            <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${ligado?"left-[22px]":"left-0.5"}`}/>
           </button>
          </div>;})}
        </div>
       </section>

       <section className="conta-secao rounded-2xl p-5">
        <h4 className="text-sm font-extrabold text-slate-900">Recolhimento automático</h4>
        {([["recolherBarraAuto","Barra do cronômetro","Recolhe sozinha após 6 segundos; passar o mouse traz de volta.",PanelBottomClose],
           ["recolherSidebarAuto","Menu lateral","Recolhe para só ícones após 20 segundos; passar o mouse expande.",PanelLeftClose]] as const).map(([chave,titulo,desc,Icon])=>
         <div key={chave} className="mt-3 flex items-center justify-between gap-3">
          <div className="min-w-0">
           <div className="flex items-center gap-2 text-sm font-semibold text-slate-800"><Icon size={16}/> {titulo}</div>
           <p className="mt-0.5 text-sm text-slate-500">{desc}</p>
          </div>
          <button role="switch" aria-checked={prefsAparencia[chave]} aria-label={titulo}
           onClick={()=>mudarPrefsAparencia({[chave]:!prefsAparencia[chave]} as Partial<PrefsAparencia>)}
           className={`relative h-8 w-14 shrink-0 rounded-full transition ${prefsAparencia[chave]?"bg-blue-600":"bg-slate-300"}`}>
           <span className={`absolute top-1 h-6 w-6 rounded-full bg-white shadow transition-all ${prefsAparencia[chave]?"left-7":"left-1"}`}/>
          </button>
         </div>)}
        <p className="mt-3 text-xs leading-5 text-slate-500">Cor, luz azul, módulos e recolhimento ficam salvos neste aparelho.</p>
       </section>
      </div>}
     </div>
    </div> : <>
{servidorAquecendo && <p role="status" className="flex items-center justify-center gap-2 rounded-xl bg-amber-50 px-3 py-2.5 text-center text-xs font-semibold leading-5 text-amber-800"><span className="h-2 w-2 shrink-0 animate-ping rounded-full bg-amber-500"/>Preparando o acesso… pode levar até 1 minuto na primeira vez.</p>}
     <h3 className="sr-only">{authMode==="criar" ? "Criar conta" : "Entrar"}</h3>
     
     <div className="mt-2 grid grid-cols-2 gap-2" role="group" aria-label="Entrar ou criar conta">
      <button onClick={()=>{setAuthMode("entrar");setAuthErro("");setGoogleVinculo("");}} aria-pressed={authMode==="entrar"} className={`entrada-aba border px-3 py-2.5 text-sm font-semibold ${authMode==="entrar"?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>Entrar</button>
      <button onClick={()=>{setAuthMode("criar");setAuthErro("");setGoogleVinculo("");}} aria-pressed={authMode==="criar"} className={`entrada-aba border px-3 py-2.5 text-sm font-semibold ${authMode==="criar"?"border-blue-600 bg-blue-600 text-white":"border-slate-200 text-slate-700 hover:bg-slate-50"}`}>Criar conta</button>
     </div>
     {GOOGLE_ATIVO && <button type="button" onClick={entrarComGoogle} className="mt-2 flex w-full items-center justify-center gap-2.5 rounded-full border border-slate-300 bg-white px-4 py-3 text-sm font-bold text-slate-800 shadow-sm transition hover:bg-slate-50">
       <svg width="18" height="18" viewBox="0 0 48 48" aria-hidden="true"><path fill="#FFC107" d="M43.6 20.1H42V20H24v8h11.3C33.7 32.7 29.2 36 24 36c-6.6 0-12-5.4-12-12s5.4-12 12-12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 13 4 4 13 4 24s9 20 20 20 20-9 20-20c0-1.3-.1-2.6-.4-3.9z"/><path fill="#FF3D00" d="M6.3 14.7l6.6 4.8C14.7 15.1 19 12 24 12c3.1 0 5.8 1.2 8 3l5.7-5.7C34.3 6.1 29.3 4 24 4 16.3 4 9.7 8.3 6.3 14.7z"/><path fill="#4CAF50" d="M24 44c5.2 0 9.8-2 13.4-5.2l-6.2-5.2C29.2 35.1 26.7 36 24 36c-5.2 0-9.6-3.3-11.3-8l-6.5 5C9.5 39.6 16 44 24 44z"/><path fill="#1976D2" d="M43.6 20.1H42V20H24v8h11.3c-.8 2.2-2.2 4.2-4.1 5.6l6.2 5.2C36.9 39.2 44 34 44 24c0-1.3-.1-2.6-.4-3.9z"/></svg>
       Continuar com o Google</button>}
     <form className="mt-4 space-y-3" onSubmit={e=>{e.preventDefault(); googleVinculo ? vincularGoogle() : enviarAuth();}}>
      {authMode==="criar" && <label className="block text-sm font-medium text-slate-700">Nome (opcional)
        <input type="text" autoComplete="name" value={authNome} onChange={e=>setAuthNome(e.target.value)} placeholder="Como quer ser chamado" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>}
      {!googleVinculo && <label className="block text-sm font-medium text-slate-700">E-mail
        <input type="email" required autoComplete="email" inputMode="email" value={authEmail} onChange={e=>setAuthEmail(e.target.value)} placeholder="voce@exemplo.com" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>}
      <label className="block text-sm font-medium text-slate-700">{googleVinculo ? "Senha atual da conta" : "Senha"}
        <span className="relative mt-1 block">
         <input type={mostrarSenha?"text":"password"} required autoComplete={authMode==="criar"?"new-password":"current-password"} value={authSenha} onChange={e=>setAuthSenha(e.target.value)} placeholder={authMode==="criar"?"Pelo menos 8 caracteres":"Sua senha"} className="block w-full rounded-xl border border-slate-200 px-3 py-2.5 pr-12 text-sm"/>
         <button type="button" onClick={()=>setMostrarSenha(v=>!v)} aria-label={mostrarSenha?"Ocultar senha":"Mostrar senha"} aria-pressed={mostrarSenha} className="absolute right-1.5 top-1/2 grid h-9 w-9 -translate-y-1/2 place-items-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-slate-700">{mostrarSenha?<EyeOff size={18}/>:<Eye size={18}/>}</button>
        </span></label>
      {authMode==="criar" && <p className="text-xs leading-5 text-slate-500">Conta nova começa zerada. Se você já estudou como visitante neste navegador, ao entrar depois oferecemos trazer esse progresso para a conta.</p>}
      {authMode==="entrar" && <div className="text-right">
        <button type="button" onClick={pedirRecuperacao} disabled={recuperando}
          className="text-xs font-semibold text-blue-600 underline-offset-4 hover:underline disabled:opacity-50">
          {recuperando ? "Pedindo…" : "Esqueci minha senha"}</button>
        <p className="mt-1 text-left text-[11px] leading-4 text-slate-400">Você recebe um link para criar uma nova senha.</p>
        {recuperacaoMsg && <p role="status" className="mt-2 rounded-lg bg-slate-50 p-3 text-left text-xs leading-5 text-slate-600">{recuperacaoMsg}</p>}
      </div>}
      {authMode==="criar" && <div className="rounded-xl bg-slate-50 p-3">
        <label className="flex cursor-pointer items-start gap-2.5 text-xs leading-5 text-slate-600">
          <input type="checkbox" checked={aceitouTermos} onChange={e=>setAceitouTermos(e.target.checked)}
            className="mt-0.5 h-4 w-4 shrink-0 accent-violet-600"/>
          <span>Li e aceito os <button type="button" onClick={()=>setMostrarLegal(mostrarLegal==="termos"?"":"termos")} className="font-semibold text-blue-600 underline-offset-4 hover:underline">Termos de uso</button> e a <button type="button" onClick={()=>setMostrarLegal(mostrarLegal==="privacidade"?"":"privacidade")} className="font-semibold text-blue-600 underline-offset-4 hover:underline">Privacidade</button>. Tudo grátis, sem plano e sem cadeado.</span>
        </label>
        {mostrarLegal==="termos" && <div className="mt-2 space-y-1.5 text-xs leading-5 text-slate-600">
          <p><b>Termos de uso (resumo simples).</b> O Editalize é uma ferramenta gratuita de estudo para concursos. Não promete aprovação nem substitui o edital oficial.</p>
          <p>Você é responsável pelo material que importa e pela sua senha. Questões oficiais são identificadas com selo; gabarito que não consta na fonte não é inventado.</p>
          <p>Podemos corrigir erros e melhorar o serviço sem aviso. Se algo sair do ar, seu estudo offline neste aparelho continua.</p>
        </div>}
        {mostrarLegal==="privacidade" && <div className="mt-2 space-y-1.5 text-xs leading-5 text-slate-600">
          <p><b>Privacidade (resumo simples).</b> Guardamos seu e-mail, nome (se informar), progresso, banco pessoal, mapas e marcações — só para o seu estudo. Não vendemos seus dados.</p>
          <p>Como visitante, o progresso fica vinculado a este navegador, sem conta. Com conta, ele fica na conta e aparece em qualquer aparelho em que você entrar.</p>
          <p>Você pode excluir seu progresso na tela de Estatísticas. A senha é guardada de forma protegida no servidor, nunca em texto puro.</p>
        </div>}
      </div>}
      {authErro && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm font-medium text-red-800">{authErro}</p>}
      <button type="submit" disabled={authBusy} className="w-full rounded-full bg-blue-600 px-4 py-3.5 text-sm font-bold text-white shadow-lg shadow-violet-900/40 hover:bg-blue-700 disabled:opacity-40">{authBusy ? (authSegundos>=4 ? `Preparando o acesso… ${authSegundos}s` : "Entrando…") : googleVinculo ? "Vincular Google e entrar" : authMode==="criar" ? "Criar conta grátis" : "Entrar"}</button>
     </form>
     
     <p className="mt-4 text-center text-xs leading-5 text-slate-500">Tudo grátis, sem plano e sem cadeado.</p>
     <button onClick={()=>{setAuthModal(false); setConfirmClear(true);}} className="mx-auto mt-3 flex items-center gap-1.5 px-2 py-1 text-xs font-medium text-slate-500 underline-offset-4 transition hover:text-red-700 hover:underline"><Trash2 size={13}/> Excluir progresso deste aparelho</button>
     <button onClick={()=>{setAuthModal(false); entrarComoVisitante();}} className="sticky bottom-0 z-10 mt-2 w-full rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-[0_-10px_18px_rgba(255,255,255,0.95)] hover:bg-slate-50">Continuar como visitante</button>
    </>}
   </div>
  </div>);
 const visitanteDialog = visitanteEscolha && (
  <div className="fixed inset-0 z-[80] grid place-items-center bg-slate-900/50 p-4" onClick={()=>setVisitanteEscolha(null)}>
   <div role="dialog" aria-modal="true" aria-label="Dados de visitante neste aparelho" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e=>e.stopPropagation()}>
    <h3 className="text-center text-lg font-bold text-slate-900">Este aparelho já tem dados de visitante</h3>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">
      {visitanteEscolha.respostas>0
        ? <>Encontramos <b>{plural(visitanteEscolha.respostas,"resposta registrada","respostas registradas")}</b> como visitante neste aparelho. </>
        : <>Encontramos progresso guardado como visitante neste aparelho. </>}
      Você pode continuar com esses dados — eles ficam rotulados como <b>dados deste aparelho</b> — ou começar como visitante novo, zerado. Nada é apagado: o dado antigo fica guardado e só deixa de ser carregado.</p>
    <div className="mt-6 grid gap-2.5">
     <button autoFocus onClick={comecarVisitanteZerado} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Começar zerado (visitante novo)</button>
     <button onClick={continuarComDadosDoAparelho} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar com os dados deste aparelho</button>
     <button onClick={()=>setVisitanteEscolha(null)} className="px-4 py-1.5 text-xs font-semibold text-slate-500 underline-offset-4 hover:underline">Voltar</button>
    </div>
   </div>
  </div>);
 const onboardingDialog = onboarding && (
  <div className="fixed inset-0 z-[85] grid place-items-center overflow-y-auto bg-slate-950/60 p-4">
   <div role="dialog" aria-modal="true" aria-label="Primeira entrada" className="w-full max-w-md rounded-3xl bg-white p-6 shadow-2xl">
    {onboarding.passo===1 ? <>
     <h3 className="text-xl font-extrabold text-slate-900">Como você quer começar?</h3>
     <p className="mt-1 text-sm leading-6 text-slate-500">Escolha o objetivo para Hoje, Planejamento e cronômetro apontarem para a mesma matéria. Nada é apagado.</p>
     <div className="mt-5 grid gap-3">
      <button autoFocus onClick={()=>setOnboarding({passo:2,modo:"dpe"})} className="rounded-2xl border-2 border-violet-200 bg-violet-50 px-4 py-4 text-left hover:border-violet-400">
       <span className="block font-extrabold text-slate-900">Estudar para a DPE-PB</span>
       <span className="text-sm text-slate-500">Edital e acervo já montados: Técnico da Defensoria, banca FCC.</span></button>
      <button onClick={()=>setOnboarding({passo:2,modo:"explorar"})} className="rounded-2xl border border-slate-200 px-4 py-4 text-left hover:bg-slate-50">
       <span className="block font-extrabold text-slate-900">Só quero explorar</span>
       <span className="text-sm text-slate-500">Sem compromisso, sem apagar nada. Você configura depois se quiser.</span></button>
      <button onClick={()=>setOnboarding(null)} className="px-4 py-1 text-xs font-semibold text-slate-500 underline-offset-4 hover:underline">Voltar</button>
     </div>
    </> : <>
     <h3 className="text-xl font-extrabold text-slate-900">Só duas coisas</h3>
     <p className="mt-1 text-sm leading-6 text-slate-500">Se ainda não souber, deixe em branco — a gente não inventa por você.</p>
     <label className="mt-5 block text-sm font-semibold text-slate-700">Quantas horas por dia você consegue estudar?
      <input inputMode="decimal" value={onbHoras} onChange={e=>setOnbHoras(e.target.value)} placeholder="Ex.: 2 — ou deixe em branco" className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <label className="mt-4 block text-sm font-semibold text-slate-700">Qual é a data da prova, se já souber?
      <input type="date" value={onbData} onChange={e=>setOnbData(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"/></label>
     <button onClick={concluirOnboarding} className="mt-6 w-full rounded-full bg-violet-700 px-4 py-3 text-sm font-bold text-white hover:bg-violet-800">Começar</button>
     <button onClick={()=>setOnboarding({passo:1,modo:onboarding.modo})} className="mt-2 w-full px-4 py-1 text-xs font-semibold text-slate-500 underline-offset-4 hover:underline">Voltar</button>
    </>}
   </div>
  </div>);
 // Sem flash de landing: o servidor não lê o aparelho e entregava a
 // landing; o cliente corrigia para a última tela em ~2s (14:18 item 4).
 // Comportamento assumido: visitante novo fica na landing legível;
 // quem já entrou vai direto para a última tela, sem landing piscando.
 if(!montou) return <main className="grid min-h-[100dvh] place-items-center bg-[#120b2e] text-white"><div className="text-center"><div className="text-2xl font-extrabold tracking-tight">Editalize</div><p className="mt-1 text-sm text-violet-200">Carregando…</p></div></main>;
 if(mostrarLanding) return <><Landing concurso={concurso} logado={!!usuario} nomeUsuario={usuario?.nome||""}
   onVoltarApp={()=>setMostrarLanding(false)}
   onCriar={()=>abrirConta("criar")} onEntrar={()=>abrirConta("entrar")} onVisitante={entrarComoVisitante}/>
  {authModal && modalConta}{modalConcurso}{visitanteDialog}{onboardingDialog}</>;
 return <main className={`app-shell ${emProvaSimulado?"em-prova":""}`}><FerramentaDestaque/>{!emProvaSimulado && <CronometroEstudos key={donoOffline} dono={donoOffline} api={API} authToken={authToken || ""} larguraSidebar={sidebarRecolhida?72:272} silencioso={view==="simulado"} recolherBarraAuto={prefsAparencia.recolherBarraAuto} disciplinaAtual={disciplinaDoDia} disciplinas={EDITAL.filter(d=>d!=="A classificar")} onQuestao={(d)=>{setSubjectFilter(d); setIndex(0); setView("resolver");}} onRevisao={()=>setView("flashcards")}/>}<BuscaGlobal api={API} authToken={authToken} aberta={buscaAberta} fechar={()=>setBuscaAberta(false)} acoes={acoesCockpit}/><TourGuiado aberto={tourAberto} fechar={()=>setTourAberto(false)} irPara={(t)=>setView(t as View)}/>
  {/* barra lateral encostada na borda esquerda, altura total (desktop) */}
  {emProvaSimulado && <div className="z-40 flex shrink-0 items-center justify-center gap-2 border-b border-slate-200 bg-white/95 px-4 py-2.5 text-sm font-bold text-slate-800 backdrop-blur" role="status"><Timer size={16} className="text-blue-600"/> Simulado em andamento — menu oculto durante a prova</div>}
  <aside onMouseEnter={()=>{ if(prefsAparencia.recolherSidebarAuto && sidebarRecolhida){ setSidebarRecolhida(false); try{ localStorage.setItem("bancoiq_sidebar_recolhida","0"); }catch{} } }} className={`sidebar-app fixed inset-y-0 left-0 z-40 flex-col bg-transparent ${emProvaSimulado?"hidden":"hidden lg:flex"} ${sidebarRecolhida?"sidebar-recolhida w-[72px]":"w-[272px]"}`}>
   <div className={`flex shrink-0 items-center gap-2 pb-4 pt-5 ${sidebarRecolhida?"flex-col px-2":"px-4"}`}>
    <button onClick={()=>setMostrarLanding(true)} title="Página inicial do Editalize" aria-label="Página inicial do Editalize"
     className="flex min-w-0 flex-1 items-center gap-3 rounded-xl text-left">
     <span className="shrink-0 rounded-xl bg-blue-600 p-2 text-white"><GraduationCap size={22}/></span>
     <span className="sidebar-texto min-w-0 flex-1 overflow-visible">
      <span className="flex flex-wrap items-center gap-x-1.5 gap-y-1 text-[18px] font-extrabold leading-tight tracking-tight text-slate-900">Editalize
        <span className="shrink-0 whitespace-nowrap rounded-full bg-violet-600 px-1.5 py-0.5 text-[10px] font-extrabold leading-none text-white">v17.16c</span></span>
      <span title={rotuloObjetivo} className="sidebar-subtitulo block truncate text-[12px] leading-snug text-slate-500">{rotuloObjetivo}</span>
     </span>
    </button>
    <button onClick={alternarSidebar} aria-label={sidebarRecolhida?"Expandir menu lateral":"Encurtar menu lateral, só ícones"}
     title={sidebarRecolhida?"Expandir menu":"Encurtar menu (só ícones)"}
     className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-slate-500 transition hover:bg-blue-50 hover:text-blue-600">
     {sidebarRecolhida?<PanelLeftOpen size={18}/>:<PanelLeftClose size={18}/>}
    </button>
   </div>
   <nav aria-label="Menu principal" className="sidebar-rolagem min-h-0 flex-1 overflow-y-auto px-3 pb-3">
    {([["", ["painel","desempenho","objetivos","topicos","revisoes","vespera"]],
       ["Ferramentas",["planejamento","sessoes","mural","estante"]],
       ["Estudo ativo",["acervo","flashcards","resolver","provas","simulado","erros","importar"]]] as [string,View[]][]).map(([grupo,ids])=>(
     <div key={grupo} className="mt-4 first:mt-1">
      {grupo&&<div className="menu-grupo px-3 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-slate-400">{grupo}</div>}
      <div className="space-y-0.5">
       {ids.filter(id=>!prefsAparencia.modulosOcultos.includes(id)).map(id=>{ const item = navItems.find(n=>n[0]===id)!; const Icon = item[2]; return (
        <button key={id} data-tour={`nav-${id}`} onClick={e=>{setView(id); e.currentTarget.blur();}} data-rotulo={item[1]} title={sidebarRecolhida?item[1]:undefined} aria-label={item[1]} aria-current={view===id?"page":undefined}
         className={`menu-item flex w-full items-center gap-3 rounded-xl px-3 py-1.5 text-left ${view===id?"ativo":""}`}>
         <span className="grid w-6 shrink-0 place-items-center"><Icon size={22}/></span><span className="menu-nome min-w-0 flex-1 leading-tight">{item[1]}</span>
         {id==="revisoes" && revisoesVencidas!==null && revisoesVencidas>0 &&
          <span className={`menu-badge shrink-0 rounded-full px-2 py-0.5 text-[11px] font-extrabold ${view===id?"bg-white text-violet-700":"bg-violet-600 text-white"}`}>{revisoesVencidas}</span>}
        </button>); })}
      </div>
     </div>))}
   </nav>
   <div className="space-y-2 border-t border-slate-100 p-3">
    <button onClick={()=>mudarTema(proximoTema)} data-rotulo={`Tema: ${temaLabel}`} title={`Tema atual: ${temaLabel}. Toque para ${proximoTema==="claro"?"Claro":proximoTema==="escuro"?"Escuro":"Automático (segue o aparelho)"}.`} aria-label={`Tema atual ${temaLabel}. Toque para trocar.`} className={`flex w-full min-w-0 items-center gap-2 overflow-hidden rounded-full py-2.5 text-sm font-medium text-slate-600 hover:bg-blue-50 ${sidebarRecolhida?"justify-center px-0":"px-3.5"}`}>{temaIcon} <span className="sidebar-texto min-w-0 whitespace-nowrap">Tema: {temaLabel}</span></button>
    <button onClick={()=>abrirConta("entrar")} aria-label={usuario?"Minha conta":"Entrar ou criar conta"} title={sidebarRecolhida?(usuario?"Minha conta":"Entrar"):undefined} className={`flex w-full min-w-0 items-center gap-2 overflow-hidden rounded-2xl bg-blue-600 py-2.5 text-left text-white transition hover:bg-blue-700 ${sidebarRecolhida?"justify-center px-0":"px-2.5"}`}>
     <span aria-hidden className="grid h-8 w-8 shrink-0 place-items-center overflow-hidden rounded-full bg-white/20 text-sm font-extrabold">{usuario?.foto ? <img src={usuario.foto} alt="" className="h-full w-full object-cover"/> : usuario ? inicialConta : <CircleUserRound size={18}/>}</span>
     <span className="sidebar-texto min-w-0 flex-1">
      <span className="block break-words text-[14px] font-semibold leading-tight">{usuario ? (nomeExibicaoConta(usuario.nome) || usuario.email) : "Entrar ou criar conta"}</span>
      <span className="sidebar-subtitulo block text-[12px] leading-snug text-white/85">{usuario ? "Minha conta" : "Visitante · dados deste aparelho"}</span>
     </span>
    </button>
   </div>
  </aside>
  {/* topo enxuto no celular (a lateral vira menu inferior) */}
  <header className={`sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur lg:hidden ${emProvaSimulado?"hidden":""}`}>
   <div className="flex items-center justify-between gap-1.5 px-3 py-3 min-[430px]:gap-2 min-[430px]:px-4">
    <button onClick={()=>setMostrarLanding(true)} title="Página inicial do Editalize" aria-label="Página inicial do Editalize"
     className="flex shrink-0 items-center gap-2 rounded-xl text-left">
     <span className="shrink-0 rounded-xl bg-blue-600 p-1.5 text-white"><GraduationCap size={20}/></span>
     <span className="whitespace-nowrap text-[16px] font-extrabold tracking-tight text-slate-900 min-[430px]:text-[17px]">Editalize</span>
    </button>
    <div className="flex min-w-0 items-center gap-1 min-[430px]:gap-2">
     <button data-tour="tutorial" onClick={()=>setTourAberto(true)} aria-label="Tutorial: tour guiado pelo site" title="Tutorial" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-700 min-[430px]:h-10 min-[430px]:w-10"><CircleHelp size={18}/></button>
     <button onClick={()=>setBuscaAberta(true)} aria-label="Busca global" className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-700 min-[430px]:h-10 min-[430px]:w-10"><Search size={18}/></button>
     <button onClick={()=>mudarTema(proximoTema)} aria-label={`Tema ${temaLabel}. Toque para trocar.`} className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-slate-100 text-slate-700 min-[430px]:h-10 min-[430px]:w-10">{temaIcon}</button>
     <button onClick={()=>abrirConta("entrar")} title={usuario ? (usuario.nome || usuario.email) : "Entrar"} aria-label={usuario ? `Minha conta: ${usuario.nome || usuario.email}` : "Entrar"} className="flex min-w-0 max-w-[96px] items-center gap-1 rounded-full bg-blue-600 px-2.5 py-2.5 text-xs font-semibold text-white min-[430px]:max-w-[130px] min-[430px]:gap-1.5 min-[430px]:px-3"><CircleUserRound size={16} className="shrink-0"/><span className="min-w-0 truncate">{usuario ? (nomeExibicaoConta(usuario.nome).split(" ")[0] || usuario.email) : "Entrar"}</span></button>
    </div>
   </div>
  </header>
  <div id="conteudo-app" className={`conteudo-app ${emProvaSimulado?"":sidebarRecolhida?"lg:pl-[72px]":"lg:pl-[272px]"}`}>
   <div className={`conteudo-interno w-full px-3 pb-32 sm:px-5 lg:px-5 lg:pb-36 2xl:px-6 ${view==="acervo"?"pt-2 sm:pt-2.5 lg:pt-3":"pt-4 sm:pt-5 lg:pt-6"}`}>
   {!emProvaSimulado && <div className={`barra-topo sticky top-0 z-30 flex items-center gap-3 px-1 sm:gap-4 ${view==="acervo"?"mb-1.5 py-0.5":"mb-2.5 py-1.5"}`}>
    {view==="acervo"
      ? <h1 className="titulo-topo shrink-0">{shortLabel[view] || "Editalize"}</h1>
      : <p className="titulo-topo shrink-0">{shortLabel[view] || navItems.find(n=>n[0]===view)?.[1] || "Editalize"}</p>}
    <button data-tour="busca-topo" onClick={()=>setBuscaAberta(true)} aria-label="Buscar em lei, questões, grifos, mapas e tópicos"
     className="mx-auto flex min-h-[42px] w-full max-w-[560px] min-w-0 flex-1 items-center gap-2 rounded-full border border-slate-200 bg-white/95 px-3.5 text-left text-[13.5px] text-slate-500 shadow-sm transition hover:border-violet-300 hover:text-slate-700 sm:min-h-[44px]">
     <Search size={17} className="shrink-0 text-slate-400"/>
     <span className="min-w-0 flex-1 truncate">Buscar lei, questão, tópico, mapa…</span>
     <span className="hidden shrink-0 rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-semibold text-slate-500 lg:block">Ctrl+K</span>
    </button>
    <button data-tour="tutorial" onClick={()=>setTourAberto(true)} aria-label="Tutorial: tour guiado pelo site" title="Tutorial — tour guiado"
     className="hidden h-[44px] w-[44px] shrink-0 place-items-center rounded-full border border-slate-200 bg-white/95 text-violet-600 shadow-sm transition hover:border-violet-300 hover:bg-violet-50 lg:grid">
     <CircleHelp size={20}/>
    </button>
   </div>}
   <section className="min-w-0 space-y-3.5">
   {avisoRota && <div role="status" className="flex flex-wrap items-center gap-3 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900">
     <span className="min-w-0 flex-1 basis-64">{avisoRota}</span>
     <button onClick={()=>setAvisoRota("")} className="inline-flex min-h-[40px] shrink-0 items-center rounded-full bg-amber-600 px-4 py-2 text-sm font-bold text-white hover:bg-amber-700">Entendi</button>
   </div>}
   {Object.keys(errosRede).length>0 && <div role="alert" className="flex flex-wrap items-center gap-3 rounded-2xl border border-red-200 bg-red-50 px-4 py-3 text-sm leading-6 text-red-900">
     <span className="min-w-0 flex-1 basis-64"><b>Falha de conexão.</b> {Object.values(errosRede)[0]}{Object.keys(errosRede).length>1?` (+${Object.keys(errosRede).length-1} outra${Object.keys(errosRede).length>2?"s":""} carga${Object.keys(errosRede).length>2?"s":""} com problema)`:""}</span>
     <button onClick={tentarDeNovoRede} className="inline-flex min-h-[40px] shrink-0 items-center gap-1.5 rounded-full bg-red-600 px-4 py-2 text-sm font-bold text-white hover:bg-red-700"><RefreshCw size={15}/> Tentar de novo</button>
   </div>}

   {view==="painel" && <>
    {demoBanner}
    {claimMsg && <div className="flex items-start justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900"><span>{claimMsg}</span><button aria-label="Fechar aviso" onClick={()=>setClaimMsg("")} className="shrink-0"><X size={16}/></button></div>}
    {proximoBloco && (()=>{ const hojeMin = logSessoes[diaISO()]||0;
      const metaMin = lerMetaDiariaMinutos(!!usuario); // logado 3h; visitante em branco = sem meta
      const semanaMin = Object.entries(logSessoes).filter(([d])=>{ const t=new Date(d+"T12:00:00").getTime();
        return Date.now()-t < 7*86400000 && t <= Date.now()+86400000; }).reduce((n,[,v])=>n+v,0);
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
         <div className="text-[11px] font-bold uppercase tracking-wider text-blue-600">Próximo bloco</div>
         <div className="mt-0.5 break-words text-lg font-extrabold leading-snug text-slate-900">{disciplinaDoDia || proximoBloco.disciplina}</div>
         <p className="mt-0.5 text-xs leading-5 text-slate-500">{concurso?.preset==="dpe-pb" && proximoBloco.cronograma
           ? proximoBloco.cronograma.data===isoLocal()
             ? `Hoje, ${dataCompleta(isoLocal())} · dia ${numeroDiaCronograma(proximoBloco.cronograma.data)} de 76 · ${proximoBloco.cronograma.fase}`
             : `Dia ${numeroDiaCronograma(proximoBloco.cronograma.data)} de 76 do cronograma (${dataCompleta(proximoBloco.cronograma.data)}) ainda pendente — mostrado hoje, ${dataCompleta(isoLocal())}, sem dobrar a carga · ${proximoBloco.cronograma.fase}`
           : concurso ? `Matéria de hoje do seu concurso (${rotuloConcurso(concurso)}), girando as disciplinas do edital.` : "Matéria de hoje do acervo DPE-PB, no modo explorar (sem concurso definido). A mesma matéria aparece em Hoje, Planejamento, Objetivos e no cronômetro."}</p>
        </div>
        <div className="flex gap-5 text-center" role="status" aria-label="Tempo de estudo registrado">
         <div><div className="text-xl font-extrabold tabular-nums text-slate-900">{fmtMinutos(hojeMin)}</div>
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">hoje{metaMin?` · meta ${fmtMinutos(metaMin)}`:""}</div></div>
         <div><div className="text-xl font-extrabold tabular-nums text-slate-900">{fmtMinutos(semanaMin)}</div>
          <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">últimos 7 dias</div></div>
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
         {!timerSessao || timerSessao.faseIdx>=FASES_MIN.length
           ? <button onClick={()=>pedir("bancoiq:iniciar-timer","iniciar")} className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-blue-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-blue-700"><Play size={16}/> Iniciar sessão</button>
           : rodando
           ? <button onClick={()=>pedir("bancoiq:pausar-timer","pausar")} aria-pressed={true} className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-amber-500 px-5 py-2.5 text-sm font-bold text-white hover:bg-amber-600"><Pause size={16}/> Pausar · rodando</button>
           : <button onClick={()=>pedir("bancoiq:retomar-timer","continuar")} aria-pressed={false} className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-blue-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-blue-700"><Play size={16}/> Continuar · pausado</button>}
         {(rodando||pausado) && <button onClick={()=>pedir("bancoiq:encerrar-timer","encerrar")} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">Encerrar e gravar</button>}
         <button onClick={()=>{setSubjectFilter(disciplinaDoDia || proximoBloco.disciplina); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}} className="inline-flex min-h-[44px] w-full items-center justify-center gap-1.5 rounded-full border border-blue-300 px-4 py-2.5 text-sm font-semibold text-blue-600 hover:bg-blue-50 sm:w-auto">Questões do bloco</button>
        </div>
       </div>
       <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100" role="progressbar" aria-valuenow={metaMin?Math.min(100,Math.round(hojeMin/metaMin*100)):0} aria-valuemin={0} aria-valuemax={100} aria-label="Progresso da meta de estudo de hoje">
        <div className="h-full rounded-full bg-emerald-500 transition-all" style={{width:`${metaMin?Math.min(100,hojeMin/metaMin*100):0}%`}}/></div>
       <p className="mt-1.5 pr-20 text-xs leading-5 text-slate-500 sm:pr-0">{!metaMin?"Sem meta diária definida ainda.":hojeMin>=metaMin?"Meta de hoje batida.":`Faltam ${fmtMinutos(metaMin-hojeMin)} para a meta de hoje.`} O tempo líquido do cronômetro grava sozinho{usuario?" na sua conta e continua em qualquer aparelho":" neste aparelho (visitante: sem sincronizar entre aparelhos)"}.</p>
       {concurso?.preset==="dpe-pb" && proximoBloco.cronograma && (()=>{ const cron=proximoBloco.cronograma!;
         const atrasado = cron.data < isoLocal();
         const fmtData = dataCompleta;
         const disciplinaHoje = proximoBloco.hojeCronograma
           ? (proximoBloco.hojeCronograma.disciplinaPrincipal || proximoBloco.hojeCronograma.principal.split(" — ")[0]) : "";
         return <div className={`mt-3 rounded-xl border p-3 ${atrasado?"border-amber-300 bg-amber-50":"border-slate-200 bg-slate-50"}`}>
          <p className="text-sm leading-6 text-slate-700">{atrasado
            ? <>Este é o dia <b>{fmtData(cron.data)}</b> do cronograma (dia {numeroDiaCronograma(cron.data)} de 76), que ficou para trás{proximoBloco.atrasados>1?` (${proximoBloco.atrasados} dias anteriores pendentes)`:""}. Hoje é <b>{dataCompleta(isoLocal())}</b>. Já fez este dia? Toque em <b>Concluir este dia</b>. Quer ir direto para hoje{disciplinaHoje?<> (<b>{disciplinaHoje}</b>)</>:""} sem dobrar a carga? Toque em <b>Pular para hoje</b>.</>
            : <>Hoje é <b>{dataCompleta(isoLocal())}</b>, dia {numeroDiaCronograma(cron.data)} de 76 do cronograma. Terminou o estudo de hoje? Toque em <b>Concluir este dia</b> para o cronograma avançar para o próximo dia.</>}</p>
          <div className="mt-2 flex flex-wrap gap-2">
           <button onClick={()=>{zerarParaDiaNovo(); sincronizarCronograma(marcarDiaCronograma(donoOffline,cron.data,true)); setProximoBloco(lerProximoBloco(donoOffline)); setSessaoMsg(`Dia ${fmtData(cron.data)} concluído. Cronograma avançado, sem dobrar. Cronômetro e blocos zerados para o dia novo.`);}}
             className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-emerald-700"><CheckCircle2 size={16}/> Concluir este dia ({fmtData(cron.data)})</button>
           <button onClick={()=>{const reg=registrarParcial(cron.data); zerarParaDiaNovo(); sincronizarCronograma(atrasado?pularParaHojeCronograma(donoOffline):marcarDiaCronograma(donoOffline,cron.data,true)); setProximoBloco(lerProximoBloco(donoOffline)); setSessaoMsg(`Dia ${fmtData(cron.data)} registrado como PARCIAL (${reg?`${reg.blocosFeitos.length} bloco(s) feito(s), ${reg.minutosRegistrados} min registrados`:"sem blocos/tempo registrados"}), sem fingir completo. Cronômetro e blocos zerados para o dia novo.`);}}
             className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-amber-400 bg-amber-50 px-4 py-2.5 text-sm font-bold text-amber-800 hover:bg-amber-100">Concluir parcialmente</button>
           {atrasado && <button onClick={()=>{zerarParaDiaNovo(); sincronizarCronograma(pularParaHojeCronograma(donoOffline)); setProximoBloco(lerProximoBloco(donoOffline)); setSessaoMsg("Dias anteriores marcados como concluídos/pulados. Você está no dia de hoje, sem dobrar a carga. Cronômetro e blocos zerados.");}}
             className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-blue-300 bg-white px-4 py-2.5 text-sm font-bold text-blue-700 hover:bg-blue-50">Pular para hoje ({dataCompleta(isoLocal())}){disciplinaHoje?` · ${disciplinaHoje}`:""}</button>}
          </div>
         </div>; })()}
       {concurso?.preset==="dpe-pb" && proximoBloco.cronograma && <div className="mt-3 grid gap-2 text-sm leading-6 sm:grid-cols-2">
        <div className="rounded-xl bg-slate-50 p-3"><b>75 min · Principal</b><span className="block text-slate-600">{proximoBloco.cronograma.principal}</span></div>
        <div className="rounded-xl bg-slate-50 p-3"><b>60 min · Manutenção</b><span className="block text-slate-600">{proximoBloco.cronograma.manutencao}</span></div>
        <div className="rounded-xl bg-slate-50 p-3"><b>30 min · Português</b><span className="block text-slate-600">{proximoBloco.cronograma.portugues}</span></div>
        <div className="rounded-xl bg-slate-50 p-3"><b>15 min · Fechamento</b><span className="block text-slate-600">Lista de erros (lei e artigo nas questões já classificadas). Execução: {proximoBloco.cronograma.execucao}</span>
        </div>
       </div>}
       {sessaoMsg && <p role="status" className="mt-2 rounded-lg bg-slate-50 px-3 py-2 text-xs font-medium leading-5 text-slate-600">{sessaoMsg}</p>}
      </div>; })()}
    <TelaHoje key={authToken||"visitante"} api={API} authToken={authToken} acoes={acoesCockpit} presetDpe={concurso?.preset==="dpe-pb"} disciplinaGenerica={disciplinaDoDia}/>
    {offlineCard}
    <div>
     <div className={card}><h2 className="font-bold">Distribuição do acervo por disciplina</h2>
      <p className="mt-0.5 text-xs leading-5 text-slate-500">Barra proporcional à disciplina com mais questões; toque para resolver.</p>
      {loaded && !isDemo && bySubject.length>0 && <p className="mt-1.5 rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">Escopo desta distribuição: <b>{fmtNum(base.length)} questões visíveis nesta conta</b>{bancoStatus ? <> = acervo base {bancoStatus.base_ativada ? <><b>{fmtNum(bancoStatus.questoes_base)}</b> (ativado)</> : <><b>0</b> (base de {fmtNum(bancoStatus.questoes_base)} ainda não ativada nesta conta)</>} + suas questões pessoais <b>{fmtNum(bancoStatus.questoes_pessoais)}</b>. O acervo base total no servidor é {fmtNum(bancoStatus.questoes_base)}; a soma acima pode passar dele porque inclui as pessoais.{foraDoEdital.length>0 && <> Fora do edital DPE-PB, ocultas das telas e contagens do aluno sem apagar dados: <b>{fmtNum(foraDoEdital.length)}</b> ({Array.from(new Set(foraDoEdital.map(x=>canonSubject(x.subject)))).map(n=>`${n}: ${fmtNum(foraDoEdital.filter(x=>canonSubject(x.subject)===n).length)}`).join(", ")}).</>}</> : "."}</p>}
      {!loaded?<div className="mt-4 space-y-3" aria-label="carregando">{[0,1,2,3].map(i=><div key={i} className="h-4 animate-pulse rounded bg-slate-200"/>)}</div>
      :bySubject.length&&!isDemo?<div className="mt-3 grid gap-x-5 gap-y-1 xl:grid-cols-2">{bySubject.map(([s,n])=>{ const maior=Math.max(1,...bySubject.map(([,x])=>x));
        const share=base.length?Math.round(n/base.length*100):0;
        return <button key={s} onClick={()=>{setSubjectFilter(s); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}}
         title={`${s}: ${plural(n,"questão","questões")} (${share}% do acervo). Toque para resolver.`}
         className="grafico-disciplina group block w-full min-w-0 rounded-xl px-2 py-1.5 text-left transition">
         <span className="flex items-baseline justify-between gap-2 text-sm">
          <span className="min-w-0 break-words font-medium text-slate-700 transition group-hover:font-bold group-hover:text-slate-900">{s}{concurso?.preset==="dpe-pb" && !EDITAL.includes(s) && !ehSemClassificacao(s) && <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-800">fora do edital DPE-PB · material extra</span>}</span>
          <b className="shrink-0 tabular-nums text-slate-900">{fmtNum(n)} <span className="text-xs font-semibold text-slate-400">· {share}%</span></b></span>
         <span className="mt-1 block h-2 overflow-hidden rounded-full bg-slate-100">
          <span className="block h-full rounded-full bg-blue-500 transition-all group-hover:bg-blue-600" style={{width:`${Math.max(2,Math.round(n/maior*100))}%`}}/></span>
        </button>; })}</div>
      :<p className="mt-3 text-sm text-slate-500">Importe um material ou adicione o acervo base para ver a distribuição.</p>}</div>
    </div>
   </>}

   {view==="topicos" && <>{demoBanner}<TelaTopicos key={`${authToken||"visitante"}|${bancoStatus?.base_ativada?"base":"sem-base"}`} api={API} authToken={authToken} acoes={acoesCockpit} abrir={abrirTopico} disciplinaInicial={abrirDisciplina} onAtivarBase={ativarBase} ativandoBase={ativandoBase}/></>}

   {view==="resolver" && <>
    {demoBanner}
    {!loaded && <div className={card}>Carregando questões…</div>}
    {loaded && !started && <div className={`${card} w-full sm:p-6`}>
     {poolIds && <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900"><span><b>{poolTitle || "Seleção personalizada"}</b> · {plural(pool.length,"questão","questões")}</span><button className="text-xs font-semibold underline" onClick={()=>{setPoolIds(null);setPoolTitle("");setPoolAplicaModo(false);}}>Limpar seleção</button></div>}
     <div className="text-xs font-semibold uppercase tracking-wider text-blue-600">Sessão de estudo</div>
     <h1 className="titulo-tela titulo-conteudo mt-1.5">Resolver questões</h1>
     <p className="mt-1.5 text-sm leading-6 text-slate-600">{plural(availableCount,"questão disponível","questões disponíveis")} neste filtro{sessionSize!=="all"&&availableCount>Number(sessionSize)?` — a sessão terá ${plural(Number(sessionSize),"questão","questões")}`:""}. São 3 minutos por questão; o tempo só começa ao clicar em Iniciar.</p>
     <div className={`mt-5 grid gap-4 sm:grid-cols-2 ${poolIds?"hidden":""}`}>
      <label className="block text-sm font-medium text-slate-700">Arquivo / caderno de questões
       <select value={fileFilter} onChange={e=>{setFileFilter(e.target.value);setSubjectFilter("all");setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"><option value="all">Todos os arquivos ({fmtNum(base.length)})</option>{filesWithQuestions.map(f=><option key={f.id} value={String(f.id)}>{nomeAmigavel(f.original_name)} ({fmtNum(f.n)})</option>)}</select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Disciplina
       <select value={subjectFilter} onChange={e=>{setSubjectFilter(e.target.value);setPoolIds(null);setPoolTitle("");setPoolAplicaModo(false);setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"><option value="all">Todas ({fmtNum(byFile.length)})</option>{subjects.map(s=>{ const n=s==="A classificar"?byFile.filter(x=>ehSemClassificacao(x.subject)).length:byFile.filter(x=>canonSubject(x.subject)===s).length; return <option key={s} value={s} disabled={n===0}>{s}{concurso?.preset==="dpe-pb" && !EDITAL.includes(s) && s!=="A classificar" ? " (fora do edital DPE-PB)" : ""} ({n===0?"sem questões":fmtNum(n)})</option>; })}</select>
      </label>
     </div>
     {!poolIds && fileFilter!=="all" && <p className="mt-3 text-xs text-slate-500">Você vai responder só as questões deste arquivo{shuffleQuestions?", embaralhadas (desmarque Embaralhar questões para seguir a ordem do arquivo).":", na ordem em que aparecem nele."}</p>}
     <div className="mt-4 grid gap-4 sm:grid-cols-3">
      <label className="block text-sm font-medium text-slate-700">Tamanho da sessão
       <select value={sessionSize} onChange={e=>setSessionSize(e.target.value as any)} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"><option value="10">10 questões</option><option value="20">20 questões</option><option value="50">50 questões</option><option value="all">Todas ({fmtNum(availableCount)})</option></select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Modo
       <select value={sessionMode} onChange={e=>setSessionMode(e.target.value as any)} disabled={!!poolIds && !poolAplicaModo} className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm disabled:cursor-not-allowed disabled:bg-slate-100 disabled:text-slate-400 disabled:opacity-70"><option value="all">Todas as questões</option><option value="erros">Só meus erros ({historyEfetivo?pool.filter(x=>historyEfetivo.error_ids.includes(x.id)).length:"…"})</option><option value="nao">Só não respondidas ({historyEfetivo?pool.filter(x=>!historyEfetivo.answered_ids.includes(x.id)).length:"…"})</option></select>
      </label>
      <label className="block text-sm font-medium text-slate-700">Nível
       <select value={nivelFilter} onChange={e=>{setNivelFilter(e.target.value as any);setIndex(0)}} className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm"><option value="all">Todos ({nivelCounts.all})</option><option value="medio">Médio ({nivelCounts.medio})</option><option value="superior">Superior ({nivelCounts.superior})</option></select>
      </label>
      <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 self-end rounded-xl border border-slate-300 px-3 py-2.5 text-sm font-medium text-slate-700"><input type="checkbox" className="h-5 w-5 shrink-0 accent-violet-600" checked={shuffleQuestions} onChange={e=>setShuffleQuestions(e.target.checked)} /> Embaralhar questões</label>
      <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 self-end rounded-xl border border-slate-300 px-3 py-2.5 text-sm font-medium text-slate-700"><input type="checkbox" className="h-5 w-5 shrink-0 accent-violet-600" checked={shuffleAlternatives} onChange={e=>setShuffleAlternatives(e.target.checked)} /> Embaralhar alternativas</label>
     </div>
     
     {sessionSize==="all" && availableCount>50 && <p role="note" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm leading-6 text-amber-900"><b>Sessão longa:</b> você escolheu responder todas as {fmtNum(availableCount)} questões deste filtro (3 min cada). Dá para encerrar no meio e ficar com o resultado parcial — ou troque o tamanho da sessão para 10, 20 ou 50.</p>}
     {availableCount===0 && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{sessionMode==="erros"?"Você ainda não tem erros registrados neste filtro. Responda questões primeiro ou troque o modo.":sessionMode==="nao"?"Você já respondeu todas as questões deste filtro. Troque o modo ou a disciplina.":(nivelFilter!=="all"?`Nenhuma questão de nível ${nivelFilter==="medio"?"médio":"superior"} neste filtro. Troque o nível ou a disciplina.`:"Nenhuma questão neste filtro.")}</p>}
     <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-4">
      <button onClick={startSession} disabled={!availableCount} className="flex min-h-[48px] flex-1 items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-3 font-semibold text-white shadow-sm hover:bg-blue-700 disabled:opacity-40 sm:flex-none sm:min-w-[220px]"><Play size={18}/> Iniciar sessão</button>
      <span className="text-sm text-slate-500">{availableCount?`${plural(sessionSize==="all"?availableCount:Math.min(availableCount,Number(sessionSize)),"questão","questões")} · 3 min cada`:"Ajuste os filtros para liberar o início."}</span>
     </div>
     <div className="mt-4">{offlineCard}</div>
    </div>}
    {loaded && started && finished && <div className={`${card} w-full sm:p-6`}>
     <div className="text-xs font-semibold uppercase tracking-wider text-emerald-600">{session.total===0?"Sessão encerrada":partial?"Sessão encerrada (resultado parcial)":"Sessão concluída"}</div>
     <h1 className="titulo-tela mt-1.5">{session.total===0?"Nenhuma questão respondida":<>Você acertou {fmtNum(session.correct)} de {plural(session.total,"questão","questões")} ({pct(session.correct,session.total)}%)</>}</h1>{session.total===0&&<p className="mt-2 text-sm leading-6 text-slate-600">A sessão foi encerrada antes da primeira resposta, então não há resultado para mostrar. Nada foi registrado no seu histórico.</p>}
     {(usandoOffline || pendentesOffline>0) && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm font-semibold text-amber-900" role="status">Offline — {plural(pendentesOffline,"resposta guardada","respostas guardadas")} neste aparelho, sincronizam quando a internet voltar.</p>}
     <p className="mt-2 text-sm text-slate-600">Tempo da sessão: {Math.floor(sessionElapsed/60)} min {String(sessionElapsed%60).padStart(2,"0")}s{partial&&sessionQuestions.length>session.total?` · ${plural(sessionQuestions.length-session.total,"questão não respondida","questões não respondidas")}`:""}</p>
     {attempts.length>0 && <div className="mt-5"><div className="font-bold">Por disciplina</div><div className="mt-3 space-y-3">{Object.entries(attempts.reduce((m:Record<string,{t:number;c:number}>,a)=>{ m[a.subject]=m[a.subject]||{t:0,c:0}; m[a.subject].t++; if(a.correct)m[a.subject].c++; return m; },{})).map(([subj,v])=><div key={subj}><div className="flex justify-between text-sm"><span className="text-slate-700">{subj}</span><b>{v.c}/{v.t} ({pct(v.c,v.t)}%)</b></div><div className="mt-1 h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-emerald-500" style={{width:`${pct(v.c,v.t)}%`}}/></div></div>)}</div></div>}
     {attempts.some(a=>!a.correct) && <div className="mt-6"><div className="font-bold">Questões que você errou</div><div className="mt-3 divide-y divide-slate-100">{attempts.filter(a=>!a.correct).map(a=><div key={a.id} className="py-3"><div className="flex flex-wrap items-center gap-2"><span className="text-xs font-semibold uppercase tracking-wide text-blue-600">{a.subject}</span><SeloOrigem questao={a}/></div><div className="mt-1 line-clamp-2 text-sm text-slate-800">{a.statement}</div><div className="mt-1 text-xs text-slate-600">Sua resposta: <b className="text-red-700">{a.selected??"—"}</b> · Gabarito: <b className="text-emerald-700">{a.correctOption??"—"}</b></div></div>)}</div></div>}
     <div className="mt-6 flex flex-wrap gap-3">{attempts.some(a=>!a.correct)&&<button onClick={()=>redoQuestions(attempts.filter(a=>!a.correct).map(a=>a.id),"Revisar erros da sessão")} className="rounded-xl bg-red-600 px-5 py-3 text-sm font-semibold text-white hover:bg-red-700">Revisar erros</button>}<button onClick={startSession} className="rounded-xl bg-blue-600 px-5 py-3 text-sm font-semibold text-white">Refazer sessão</button><button onClick={voltarMaterias} className="flex items-center gap-2 rounded-xl border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"><ArrowLeft size={16}/> Voltar às matérias</button></div>
    </div>}
    {loaded && started && !finished && q && <>
    <div className="sticky top-0 z-30 flex items-center gap-3 bg-[#f4f1fa] px-1 py-2 dark:bg-[#0d0a18] lg:top-[62px]">
     <button onClick={requestVoltarMaterias} className="flex min-h-[44px] shrink-0 items-center gap-2 rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm font-bold text-slate-800 shadow-sm transition hover:bg-slate-50 active:bg-slate-100"><ArrowLeft size={16}/> <span className="hidden sm:inline">Voltar às matérias</span><span className="sm:hidden">Voltar</span></button>
     <div className="min-w-0 flex-1"><div className="flex items-baseline justify-between gap-2 text-xs font-semibold text-slate-500"><h1 className="truncate text-[13px] font-bold text-slate-700">{reviewMode?"Revisão da questão":`Questão ${index+1} de ${activePool.length}`}</h1><span className="shrink-0 tabular-nums">{session.total?`${plural(session.total,"respondida","respondidas")} · ${pct(session.correct,session.total)}% de acerto`:"nenhuma respondida ainda"}</span></div><div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-slate-200" role="progressbar" aria-valuenow={activePool.length?Math.round((index+1)/activePool.length*100):0} aria-valuemin={0} aria-valuemax={100}><div className="h-full rounded-full bg-blue-600 transition-all" style={{width:`${activePool.length?(index+1)/activePool.length*100:0}%`}}/></div></div>
     {(usandoOffline || !online) && <span className="rounded-full bg-amber-100 px-2.5 py-1 text-[11px] font-bold text-amber-900" role="status">Offline — respostas serão sincronizadas{pendentesOffline?` (${plural(pendentesOffline,"pendente","pendentes")})`:""}</span>}
    </div>
    <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,880px)_272px] xl:justify-center">
     <div className="min-w-0 rounded-2xl bg-white p-4 shadow-sm sm:p-6">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 pb-3"><div className="min-w-0 flex-1"><div className="text-xs font-semibold uppercase tracking-wider text-blue-600 break-words">{q.subject}</div>{q.topic && q.topic.trim().toLowerCase()!==q.subject.trim().toLowerCase() && <h2 className="mt-1 break-words text-base font-bold leading-snug text-slate-900">{q.topic.replace(new RegExp(`^${q.subject.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")}\s*[-–—:]\s*`,"i"),"")}</h2>}</div><div className="flex shrink-0 items-center gap-2">{phase==="answering"&&!reviewMode&&<button onClick={()=>setPaused(p=>!p)} title={paused?"Continuar":"Pausar"} aria-label={paused?"Continuar o tempo":"Pausar o tempo"} className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-700 hover:bg-slate-50">{paused?<Play size={18}/>:<Pause size={18}/>}</button>}<div title={overtime?"Tempo de 3 min ultrapassado":undefined} className={`flex items-center gap-1.5 whitespace-nowrap rounded-xl px-2.5 py-2 font-mono text-base font-bold sm:gap-2 sm:px-3 sm:text-lg ${overtime?"timer-blink bg-red-600 text-white":paused?"bg-amber-50 text-amber-700":seconds<=30&&phase==="answering"?"bg-red-50 text-red-600":"bg-slate-100 text-slate-800"}`}><Clock3 size={18} className="hidden sm:block"/>{paused&&<span className="hidden font-sans text-xs sm:inline">Pausado</span>}{mmss}</div></div></div>
      <div className="leitura-compacta mt-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
       <LeituraQuestao api={API} questaoId={q.id} enunciado={q.statement}
        alternativas={displayLetters.map(letra=>({letra, texto:optionsByLetter[letra]||""}))}/>
       <div className="flex items-center gap-2"><SeloOrigem questao={q}/><BarraComentarios superficie={`q:${q.id}:superficie`} rotulo={q.subject} prefixoBusca={`q:${q.id}:`}/></div>
      </div>
      <div className="relative">
      <p data-anotacao-ancora={`q:${q.id}:enunciado`} className="enunciado-questao mt-5 w-full break-words border-t border-slate-100 pt-4 text-slate-900"><TextoDestaque scope={`q:${q.id}:enunciado`} text={q.statement} rotulo={q.subject} /></p>
      {phase==="comment" && showOptions ? <div className="mt-5 w-full space-y-2.5">{selected===null&&<div className="rounded-lg bg-slate-100 px-4 py-2 text-xs text-slate-600">{reviewMode?"Modo revisão: nenhuma resposta sua nesta visualização.":"O tempo acabou e nenhuma alternativa foi marcada."}</div>}{displayLetters.map((letter)=>{ if(!optionsByLetter[letter]) return null; const isRight=q.correct_option===letter; const isMine=selected===letter; const style=isRight?"border-green-600 bg-green-50 text-green-950":isMine?"border-red-600 bg-red-50 text-red-950":"border-slate-200 bg-white text-slate-600"; return <div key={letter} data-anotacao-ancora={`q:${q.id}:alt:${letter}`} className={`flex w-full items-start gap-3 rounded-xl border px-4 py-3 text-left ${style}`}><span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-current/20 text-sm font-bold">{letter}</span><span className={`min-w-0 flex-1 cursor-text select-text break-words pt-1 text-sm leading-6 ${(cortadas[q.id]||[]).includes(letter)?"line-through decoration-2 opacity-60":""}`}><TextoDestaque scope={`q:${q.id}:alt:${letter}`} text={optionsByLetter[letter]} rotulo={q.subject} /></span><span className="ml-auto mt-1 flex shrink-0 flex-col items-end gap-1 text-[11px] font-bold">{isRight&&<span className="flex items-center gap-1 text-green-700"><CheckCircle2 size={16}/> Gabarito</span>}{isMine&&!isRight&&<span className="flex items-center gap-1 text-red-700"><XCircle size={16}/> Sua resposta</span>}{isMine&&isRight&&<span className="text-green-700">Sua resposta</span>}</span></div>})}</div> : phase!=="comment" ? <><AlternativasQuestao
        letras={displayLetters.filter(l=>optionsByLetter[l])}
        ancora={(l)=>`q:${q.id}:alt:${l}`}
        renderTexto={(l)=><TextoDestaque scope={`q:${q.id}:alt:${l}`} text={optionsByLetter[l]} rotulo={q.subject} />}
        marcada={phase==="feedback"?selected:marcada}
        onMarcar={marcarAlternativa}
        cortadas={cortadas[q.id]||[]}
        onCortar={cortarAlternativa}
        bloqueado={answered}
        resultado={phase==="feedback"?{gabarito:q.correct_option,resposta:selected}:null} />
      {phase==="answering"&&!reviewMode&&<BotaoConfirmar marcada={marcada} onConfirmar={answer} />}</> :
       <div role="status" aria-live="polite" className="flip-in mt-6 w-full rounded-2xl border border-emerald-200 bg-emerald-50 p-5"><div className="flex items-center justify-between"><div className="text-xs font-bold uppercase tracking-wider text-emerald-800">Gabarito comentado</div><span className="rounded-full bg-white px-3 py-1 text-xs font-semibold text-emerald-800">{reviewMode?"Revisão":selected===null?"Tempo esgotado":selected===q.correct_option?"Resposta correta":"Resposta incorreta"}</span></div><div className="mt-4 text-3xl font-extrabold text-emerald-800">Alternativa {q.correct_option || "pendente"}</div><p className="mt-3 text-sm font-semibold leading-6 text-slate-800">{q.correct_option?optionsByLetter[q.correct_option as string]:"O gabarito desta questão não foi encontrado no arquivo importado."}</p><div className="mt-4 border-t border-emerald-200 pt-4"><div className="flex flex-wrap items-center gap-2 text-sm font-bold text-slate-900">Comentário{q.review_reasons&&/coment/i.test(q.review_reasons)&&<span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-800" title={q.review_reasons}>comentário a revisar</span>}</div><p className="mt-2 text-sm leading-6 text-slate-700">{q.explanation || "Comentário ainda não cadastrado."}</p>{q.legal_basis&&<p className="mt-3 text-xs font-semibold text-slate-600">Fundamentação: {q.legal_basis}</p>}{revisaoMsg&&<p className="mt-3 rounded-lg bg-violet-100 px-3 py-2 text-xs font-semibold text-violet-900">{revisaoMsg}</p>}</div></div>}
      {phase==="feedback"&&<div role="status" aria-live="polite" aria-atomic="true" className={`mt-4 rounded-lg px-4 py-3 text-sm font-semibold ${correct?"bg-green-50 text-green-800":"bg-red-50 text-red-800"}`}>{correct?"Resposta correta!":"Resposta incorreta."} Exibindo o comentário em 2 segundos…</div>}
      <CamadaAnotacoes superficie={`q:${q.id}:superficie`} rotulo={q.subject}/>
      </div>
      <PainelDestaques prefixo={`q:${q.id}:`} titulo="Anotações desta questão"/><div className="mt-5 grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:gap-3"><button onClick={prev} disabled={index===0} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-5 sm:py-4 sm:text-base whitespace-nowrap disabled:opacity-40"><ChevronLeft size={18}/> Anterior</button>{phase==="comment"&&!reviewMode&&<button onClick={redo} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-5 sm:py-4 sm:text-base whitespace-nowrap"><RotateCcw size={18}/> Refazer questão</button>}{phase==="comment"&&<button onClick={()=>setShowOptions(v=>!v)} className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:bg-slate-50 sm:px-5 sm:py-4 sm:text-base col-span-2 whitespace-nowrap sm:col-span-1">{showOptions?<><EyeOff size={18}/> Ver gabarito comentado</>:<><Eye size={18}/> Ver alternativas</>}</button>}{phase!=="comment"&&!reviewMode&&<button onClick={next} className="flex flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-xl border border-blue-300 px-5 py-3 text-sm font-bold text-blue-700 transition hover:bg-blue-50 sm:min-w-[200px] sm:py-4 sm:text-base">{index<activePool.length-1?"Pular questão":"Pular e finalizar"} <ChevronRight size={18}/></button>}{phase==="comment"&&<button onClick={next} className="col-span-2 flex flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-blue-600 px-5 py-4 font-semibold text-white sm:min-w-[220px] shadow-sm transition hover:bg-blue-700">{reviewMode?"Voltar ao quadro de erros":index<activePool.length-1?"Próxima questão":"Finalizar sessão"} <ChevronRight size={18}/></button>}</div>
      <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-400"><span>As respostas são registradas no seu histórico.</span><span>{isDemo?"Demonstração":<>ID Q{q.id}{q.source_question_number?` · questão ${q.source_question_number} do arquivo`:""}</>}</span></div>
     </div>
     <aside className="min-w-0 xl:sticky xl:top-16">
      <div className={card}><div className="font-semibold">Resumo da sessão</div><div className="mt-3 flex justify-between text-sm text-slate-500"><span>Acertos</span><b className="text-emerald-600">{session.correct}</b></div><div className="mt-2 flex justify-between text-sm text-slate-500"><span>Erros</span><b className="text-red-600">{session.total-session.correct}</b></div><button onClick={requestEndSession} className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg border border-slate-200 py-2 text-sm font-medium text-slate-600"><RotateCcw size={16}/> Encerrar sessão</button></div>
     </aside>
    </div></>}
   </>}

   {view==="simulado" && <Simulado concurso={concurso} key={authToken||"visitante"} api={API} authToken={authToken} onRevisarErros={redoQuestions} onEntregue={()=>{setEmProvaSimulado(false);loadStats();loadHistory();}} onAbandonar={()=>setEmProvaSimulado(false)}/>}

   {view==="provas" && <ProvasAnteriores api={API} authToken={authToken} history={history} onMontar={montarSessaoProvas}/>}

   {view==="erros" && <ErrorBoard key={authToken||"visitante"} api={API} authToken={authToken} logado={!!usuario} disciplinas={EDITAL} onEntrar={()=>abrirConta("criar")} onIrParaMapas={()=>{setAcervoTab("mapas"); setView("acervo");}} onReview={reviewQuestion} onRedo={redoQuestions}/>}

   {view==="acervo" && <>
    {!leiAbertaTitulo && <>
    {!usuario && <p className="text-sm leading-6 text-slate-600">Como visitante, você pode estudar e consultar — excluir e reprocessar pedem conta.</p>}
    <div className="flex flex-wrap gap-2">{([["arquivos","Arquivos e questões"],["mapas","Mapas mentais"],["lei","Lei seca (edital)"]] as const).map(([id,label])=><button key={id} onClick={()=>setAcervoTab(id)} className={`acervo-controle rounded-[10px] px-3.5 py-1.5 text-sm font-semibold ${acervoTab===id?"bg-blue-600 text-white":"bg-white text-slate-600 hover:bg-slate-50"}`}>{label}</button>)}</div></>}
    {acervoTab==="mapas" && <MapasMentais key={authToken||"visitante"} api={API} authToken={authToken} logado={!!usuario} disciplinas={EDITAL} onEntrar={()=>abrirConta("criar")}/>}
    {acervoTab==="lei" && <LeiSeca api={API} abrirLei={abrirLei} onLeiAberta={setLeiAbertaTitulo}/>}
    {acervoTab==="arquivos" && <>
    <Curadoria api={API} authToken={authToken} onChange={()=>{loadQuestions();loadSources();loadStats();}}/>
    <div className={card}><div className="flex items-center justify-between"><div className="font-bold">Arquivos importados</div><button onClick={()=>loadSources(true)} className="flex items-center gap-1 text-xs text-slate-500 hover:text-blue-600"><RefreshCw size={14}/> Atualizar</button></div>
     {sources.length===0?<p className="mt-3 text-sm text-slate-500">{apiQuestions.length?`Acervo com ${plural(apiQuestions.length,"questão","questões")} carregado.`:"Nenhum arquivo ainda. Vá em Importar."}</p>:<div className="mt-4 divide-y divide-slate-100">{sources.map(s=><div key={s.id} className="flex flex-wrap items-center justify-between gap-3 py-3"><div className="min-w-0 flex-1 basis-56"><div className="break-words text-sm font-semibold text-slate-800" title={s.original_name}>{nomeAmigavel(s.original_name)}</div><div className="text-xs leading-5 text-slate-500">{plural(s.questions,"questão","questões")}{(s.without_answer??0)>0&&<span className="font-semibold text-amber-700"> · {plural(s.without_answer??0,"sem gabarito","sem gabarito")}</span>}{(s.with_problems??0)>0&&<span className="font-semibold text-amber-700"> · {plural(s.with_problems??0,"com problema","com problema")}</span>} · {statusAmigavel(s.status)}</div><div className="mt-1 flex flex-wrap items-center gap-2"><SeloOrigem questao={s}/>{s.cargo&&<span className="text-xs text-slate-500">{s.cargo}</span>}</div></div>
       <div className="flex flex-wrap items-center gap-2">{s.questions>0&&<button onClick={()=>answerFile(s.id)} className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700"><Play size={14}/>Responder este arquivo</button>}{usuario&&<button disabled={busyId===s.id} onClick={()=>reparse(s.id)} className="rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40">{busyId===s.id?"Processando…":"Reprocessar questões"}</button>}
          {usuario&&(s.without_answer??0)>0&&<button disabled={busyId===s.id} onClick={()=>setConfirmDel({id:s.id,kind:"noanswer"})} className="rounded-lg border border-amber-300 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-50 disabled:opacity-40">Excluir sem gabarito</button>}
          {usuario&&<button disabled={busyId===s.id} onClick={()=>setConfirmDel({id:s.id,kind:"file"})} title="Excluir arquivo" aria-label={`Excluir ${nomeAmigavel(s.original_name)}`} className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-500 hover:border-red-200 hover:bg-red-50 hover:text-red-700 disabled:opacity-40"><Trash2 size={14}/> Excluir</button>}</div>
      </div>)}</div>}
     {lastImport && <div className="mt-3 grid grid-cols-2 gap-2 text-center sm:grid-cols-4">
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.questions_read??0}</div><div className="text-[11px] text-slate-500">questões lidas</div></div>
    <div className="kpi-card rounded-xl bg-emerald-50 p-3"><div className="text-lg font-bold tabular-nums text-emerald-800">{lastImport.questions_created??0}</div><div className="text-[11px] text-emerald-700">novas no acervo</div></div>
    <div className="kpi-card rounded-xl bg-slate-50 p-3"><div className="text-lg font-bold tabular-nums">{lastImport.duplicates_ignored??0}</div><div className="text-[11px] text-slate-500">repetidas ignoradas</div></div>
    <div className="kpi-card rounded-xl bg-amber-50 p-3"><div className="text-lg font-bold tabular-nums text-amber-800">{lastImport.pending_answer??0}</div><div className="text-[11px] text-amber-700">aguardando gabarito</div></div>
  </div>}
  {uploadMessage&&<p className="mt-3 whitespace-pre-line rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900">{uploadMessage}</p>}
    </div>
    <div className={card}>
     <div className="flex flex-wrap items-center justify-between gap-3">
      <h2 className="font-bold">Questões <span className="font-semibold text-slate-500">({fmtNum(base.length)})</span></h2>
      <label className="relative min-w-[220px] flex-1 sm:max-w-xs">
       <span className="sr-only">Filtrar questões por texto ou disciplina</span>
       <Search size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"/>
       <input type="search" aria-label="Filtrar questões do acervo por texto ou disciplina" value={acervoBusca} onChange={e=>{setAcervoBusca(e.target.value); setAcervoPagina(1);}} placeholder="Filtrar por texto ou disciplina…" className="min-h-[42px] w-full rounded-xl border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm"/>
      </label>
     </div>
     {(()=>{ const termo=acervoBusca.trim().toLowerCase();
       const filtradas=termo?base.filter(x=>x.statement.toLowerCase().includes(termo)||x.subject.toLowerCase().includes(termo)||(x.topic||"").toLowerCase().includes(termo)):base;
       const porPagina=25, totalPaginas=Math.max(1,Math.ceil(filtradas.length/porPagina));
       const pagina=Math.min(acervoPagina,totalPaginas);
       const visiveis=filtradas.slice((pagina-1)*porPagina,pagina*porPagina);
       if(base.length===0) return <p className="mt-3 text-sm text-slate-500">Nenhuma questão no acervo. Importe um material ou adicione o acervo base.</p>;
       if(filtradas.length===0) return <p className="mt-3 text-sm text-slate-500">Nenhuma questão encontrada para “{acervoBusca.trim()}”. <button className="font-semibold text-blue-600 underline" onClick={()=>{setAcervoBusca(""); setAcervoPagina(1);}}>Limpar busca</button></p>;
       return <>
        <p className="mt-2 text-xs text-slate-500" role="status">{plural(filtradas.length,"questão","questões")}{termo?" na busca":""} · página {pagina} de {totalPaginas}</p>
        <div className="mt-1 divide-y divide-slate-100">{visiveis.map(x=><div key={x.id} className="flex w-full items-start gap-3 py-3 hover:bg-slate-50"><button onClick={()=>openQuestion(x.id)} className="flex min-w-0 flex-1 items-start gap-3 text-left"><span className="w-14 shrink-0 text-xs font-bold text-slate-400" title={x.source_question_number?`Questão ${x.source_question_number} do arquivo`:undefined}>Q{x.id}</span><span className="min-w-0 flex-1"><span className="block text-xs font-semibold uppercase tracking-wide text-blue-600">{x.subject}</span><span className="mt-0.5 block"><SeloOrigem questao={x}/></span><span className="block truncate text-sm text-slate-700" title={x.statement}>{x.statement}</span></span></button>{x.correct_option?<button onClick={()=>setRevealedGab(prev=>{const n=new Set(prev); if(n.has(x.id))n.delete(x.id); else n.add(x.id); return n;})} className={`shrink-0 rounded-full px-2 py-1 text-[11px] font-semibold ${revealedGab.has(x.id)?"bg-emerald-50 text-emerald-700":"bg-slate-100 text-slate-600 hover:bg-slate-200"}`}>{revealedGab.has(x.id)?`Gab. ${x.correct_option} · ocultar`:"ver gabarito"}</button>:<span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-[11px] font-semibold text-amber-700">Sem gabarito</span>}</div>)}</div>
        {totalPaginas>1&&<div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
         <button disabled={pagina<=1} onClick={()=>setAcervoPagina(pagina-1)} className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"><ChevronLeft size={16}/> Anterior</button>
         <span className="text-sm tabular-nums text-slate-500">{fmtNum((pagina-1)*porPagina+1)}–{fmtNum(Math.min(filtradas.length,pagina*porPagina))} de {fmtNum(filtradas.length)}</span>
         <button disabled={pagina>=totalPaginas} onClick={()=>setAcervoPagina(pagina+1)} className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40">Próxima <ChevronRight size={16}/></button>
        </div>}
       </>; })()}
    </div>
    </>}
   </>}

   {view==="importar" && <>
    {demoBanner}
    <div><h1 className="titulo-tela titulo-conteudo">Importar materiais</h1>
    <p className="mt-1 text-sm leading-6 text-slate-600">Adicione provas, simulados e cadernos ao seu acervo. Arquivo repetido é recusado sem duplicar questões.</p></div>
    <div className="grid items-start gap-4 xl:grid-cols-2">{uploadCard}
    <div className={card}>
     <h2 className="font-bold">Arquivos já importados <span className="font-semibold text-slate-500">({fmtNum(sources.length)})</span></h2>
     {sources.length===0
       ? <p className="mt-2 text-sm text-slate-500">Nenhum arquivo importado ainda. Quando você enviar um PDF, ele aparece aqui.</p>
       : <div className="mt-2 max-h-[520px] divide-y divide-slate-100 overflow-y-auto pr-1">{sources.map(src=><div key={src.id} className="flex items-start gap-3 py-3">
          <CheckCircle2 size={18} className="mt-0.5 shrink-0 text-emerald-600"/>
          <div className="min-w-0 flex-1">
           <div className="break-words text-sm font-semibold text-slate-800" title={src.original_name}>{nomeAmigavel(src.original_name)}</div>
           <div className="text-xs leading-5 text-slate-500">{plural(src.questions,"questão","questões")} no acervo{(src.without_answer??0)>0&&<span className="font-semibold text-amber-700"> · {plural(src.without_answer??0,"aguardando gabarito","aguardando gabarito")}</span>}{(src.with_problems??0)>0&&<span className="font-semibold text-amber-700"> · {plural(src.with_problems??0,"com problema","com problema")}</span>}{src.created_at&&<> · enviado em {new Date(src.created_at).toLocaleDateString("pt-BR")}</>}</div>
          </div>
         </div>)}</div>}
     <p className="mt-3 text-xs leading-5 text-slate-500">Reenviar arquivo igual é recusado: ele já consta na base de questões.</p>
    </div>
    </div></>}

   {(["objetivos","planejamento","sessoes","mural","estante","flashcards","vespera","revisoes"] as View[]).includes(view) &&
    <TelasNovas concurso={concurso} tela={view as TelaNova} api={API} authToken={authToken} dono={donoOffline} proximoBloco={proximoBloco||undefined} disciplinaDoDia={disciplinaDoDia||undefined}
      urlComAluno={comAluno} stats={apiStats} questions={base} sources={sources} history={historyEfetivo}
      disciplinas={EDITAL} ir={(v)=>{setView(v as View); rolarParaTopo({top:0});}}
      revisarQuestoes={redoQuestions}
      abrirLei={()=>{setAcervoTab("lei"); setView("acervo");}}
      abrirMapas={()=>{setAcervoTab("mapas"); setView("acervo");}}
      importar={()=>setView("importar")} estudarDisciplina={(d)=>{setSubjectFilter(d); setIndex(0); setView("resolver"); rolarParaTopo({top:0});}}/>}
   {view==="desempenho" && <>
    <div className="flex flex-wrap items-start justify-between gap-3">
     <div><h1 className="titulo-tela titulo-conteudo">Estatísticas</h1>
     <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-600">{usuario?<>Progresso da sua conta (<b>{usuario.email}</b>), em qualquer aparelho.</>:<>Você está como visitante: o progresso fica vinculado a este navegador e não aparece em outro aparelho. <button className="font-semibold text-blue-600 underline" onClick={()=>abrirConta("criar")}>Crie uma conta grátis</button> para ele acompanhar você.</>}</p></div>
     <button onClick={()=>setConfirmClear(true)} className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50"><Trash2 size={14}/> Limpar meu progresso</button>
    </div>
    {bancoStatus && <p className="rounded-lg bg-slate-50 px-3 py-2 text-xs leading-5 text-slate-600">Escopo: <b>{fmtNum((bancoStatus.base_ativada?bancoStatus.questoes_base:0)+bancoStatus.questoes_pessoais)} questões visíveis</b> = acervo base <b>{fmtNum(bancoStatus.base_ativada?bancoStatus.questoes_base:0)}</b> + suas pessoais <b>{fmtNum(bancoStatus.questoes_pessoais)}</b>.</p>}
    {apiStats && apiStats.attempts>0 && apiStats.attempts<30 && <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm leading-6 text-amber-900"><b>Amostra pequena:</b> {plural(apiStats.attempts,"resposta","respostas")} até agora. Percentuais como 100% ainda não são termômetro — eles firmam a partir de umas 30 respostas por recorte.</p>}
    {apiStats && apiStats.attempts===0 && <p role="note" className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-sm leading-6 text-blue-900">Ainda sem respostas registradas. Responda uma sessão em <button className="font-semibold underline" onClick={()=>setView("resolver")}>Questões</button> e os indicadores e gráficos aparecem aqui com dados reais.</p>}
    <div className="grid grid-cols-3 gap-2 sm:gap-3">
     {([[apiStats?fmtNum(apiStats.attempts):null,"Respostas registradas"],[apiStats&&apiStats.attempts?`${pct(apiStats.correct,apiStats.attempts)}%`:apiStats?"—":null,"Taxa de acerto"],[apiStats&&apiStats.attempts?`${apiStats.avg_seconds}s`:apiStats?"—":null,"Tempo médio por questão"]] as const).map(([v,r])=>
      <div key={r} className="kpi-card min-w-0 rounded-2xl bg-white p-4 shadow-sm">
       <div className="kpi-valor">{v??<span className="inline-block h-5 w-10 animate-pulse rounded bg-slate-200" aria-label="carregando"/>}</div>
       <div className="kpi-rotulo">{r}</div>
      </div>)}
    </div>
    <div className="grid gap-4 lg:grid-cols-3">
     <Pie title="Acertos e erros" data={apiStats?[{label:"Acertos",value:apiStats.correct,color:OK_COLOR},{label:"Erros",value:apiStats.wrong,color:ERR_COLOR}]:[]} empty={apiStats?"Responda questões para ver acertos e erros.":"Carregando…"}/>
     <Pie title="Progresso no acervo" data={apiStats?(()=>{ const total=Math.max(0,(apiStats.total_questions||apiQuestions.length)-foraDoEdital.length); const feitas=Math.min(total,historyEfetivo?.answered_ids.length??0); return [{label:"Questões já respondidas",value:feitas,color:"#7c3aed"},{label:"Ainda não respondidas",value:Math.max(0,total-feitas),color:"#c4b5fd"}]; })():[]} empty={apiStats?"Sem questões no acervo ainda.":"Carregando…"}/>
     <Pie title="Erros por disciplina" data={apiStats?toSlices(apiStats.by_subject.map(b=>({label:b.subject,value:b.wrong}))):[]} empty={apiStats?"Ainda sem erros registrados.":"Carregando…"}/>
    </div>
    <DashboardIa dono={donoOffline} irFlashcards={()=>{setView("flashcards"); rolarParaTopo({top:0});}}/>
    <EstatisticasAssuntos key={authToken||"visitante"} api={API} authToken={authToken} onAssunto={redoQuestions}/>
    <div className={card}><h2 className="font-bold">Acerto por disciplina</h2>
     <p className="mt-0.5 text-xs text-slate-500">Escala de 0 a 100%. Faixas: abaixo de 50% reforçar · 50–69% em construção · 70% ou mais firme.</p>
     {!apiStats||apiStats.by_subject.length===0?<p className="mt-3 text-sm text-slate-500">Responda questões para ver seu desempenho por disciplina.</p>
     :<div className="mt-4 space-y-3">{[...apiStats.by_subject].sort((a,b)=>pct(a.correct,a.total)-pct(b.correct,b.total)).map(s=>{ const p=pct(s.correct,s.total);
       const faixa=p<50?"bg-red-500":p<70?"bg-amber-500":"bg-emerald-500";
       const rotulo=p<50?"reforçar":p<70?"em construção":"firme";
       return <div key={s.subject} className="group rounded-xl px-2 py-1.5 transition hover:bg-slate-50">
        <div className="flex flex-wrap items-baseline justify-between gap-x-2 text-sm">
         <span className="min-w-0 break-words font-medium text-slate-700 transition group-hover:font-bold group-hover:text-slate-900">{s.subject}</span>
         <b className="tabular-nums">{p}% <span className="text-xs font-semibold text-slate-500">· {rotulo}</span> <span className="font-normal text-slate-400">({fmtNum(s.correct)}/{fmtNum(s.total)}{s.total<10?" · amostra pequena":""})</span></b></div>
        <div className="relative mt-1.5 h-2.5 rounded-full bg-slate-100" role="progressbar" aria-valuenow={p} aria-valuemin={0} aria-valuemax={100} aria-label={`${s.subject}: ${p}% de acerto`}>
         <div className={`h-full rounded-full transition-all ${faixa}`} style={{width:`${p}%`}}/>
         <span className="absolute inset-y-0 left-1/2 w-px bg-white/70" aria-hidden/></div>
       </div>; })}
      <div className="flex justify-between px-2 text-[11px] font-semibold text-slate-400" aria-hidden><span>0%</span><span>50%</span><span>100%</span></div>
     </div>}</div>
   </>}

   </section>
   </div>
  </div>

 {authModal && modalConta}{modalConcurso}
 {visitanteDialog}{onboardingDialog}
 {claimCount!==null && usuario && (
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4">
   <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl">
    <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-emerald-100 text-emerald-700"><CheckCircle2 size={22}/></div>
    <h3 className="mt-4 text-center text-lg font-bold text-slate-900">Trazer o que está neste aparelho?</h3>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">Encontramos{claimCount>0&&<> <b>{plural(claimCount,"resposta","respostas")}</b></>}{claimCount>0&&claimMapas>0&&" e"}{claimMapas>0&&<> <b>{claimMapas} {claimMapas===1?'mapa mental':'mapas mentais'}</b></>} neste aparelho como visitante. Quer trazer para a sua conta (<b>{usuario.email}</b>) para aparecer em qualquer dispositivo?</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button onClick={()=>setClaimCount(null)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Agora não</button>
     <button autoFocus onClick={trazerProgresso} className="rounded-xl bg-emerald-600 px-4 py-3 text-sm font-semibold text-white hover:bg-emerald-700">Trazer para a conta</button>
    </div>
   </div>
  </div>)}
 {confirmEnd&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmEnd(false)}>
   <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e=>e.stopPropagation()}>
    <h3 className="text-center text-lg font-bold text-slate-900">Encerrar a sessão agora?</h3>
    <p className="mt-2 text-center text-sm text-slate-600">Resultado parcial: <b>{session.correct} {session.correct===1?'acerto':'acertos'}</b> em {session.total} respondidas de {sessionQuestions.length}. Você verá o resumo com os erros.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmEnd(false)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar</button>
     <button onClick={finishPartial} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Encerrar e ver resultado</button>
    </div>
   </div>
  </div>)}
 {confirmVoltar&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={cancelarVoltarMaterias}>
   <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-blue-100 text-blue-700"><ArrowLeft size={22}/></div>
    <h3 className="mt-4 text-center text-lg font-bold text-slate-900">Sair da sessão?</h3>
    <p className="mt-2 text-center text-sm leading-6 text-slate-600">Suas respostas ficam salvas. Você volta para a escolha de matérias{naoRespondidas>0&&<> com <b>{plural(naoRespondidas,"questão","questões")}</b> ainda sem responder nesta sessão</>}.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={cancelarVoltarMaterias} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Continuar</button>
     <button onClick={voltarMaterias} className="rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700">Voltar às matérias</button>
    </div>
   </div>
  </div>)}
 {confirmClear&&(
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmClear(false)}>
   <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={22}/></div>
    <h3 className="mt-4 text-center text-lg font-bold text-slate-900">Limpar seu progresso?</h3>
    <p className="mt-2 text-center text-sm text-slate-600">Apaga suas respostas, o quadro de erros e o desempenho {usuario ? <b>da sua conta, em todos os dispositivos</b> : <b>neste aparelho</b>}. As questões do banco não são apagadas. Isso não pode ser desfeito.</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmClear(false)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Cancelar</button>
     <button onClick={limparProgresso} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700">Sim, limpar</button>
    </div>
   </div>
  </div>)}
 {confirmDel&&(()=>{const src=sources.find(x=>x.id===confirmDel.id); const file=confirmDel.kind==="file"; return (
  <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/50 p-4" onClick={()=>setConfirmDel(null)}>
   <div role="dialog" aria-modal="true" className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="mx-auto grid h-12 w-12 place-items-center rounded-full bg-red-100 text-red-600"><Trash2 size={22}/></div>
    <h3 className="mt-4 text-center text-lg font-bold text-slate-900">{file?"Deseja realmente deletar o arquivo?":"Deseja realmente deletar as questões sem gabarito?"}</h3>
    <p className="mt-2 break-words text-center text-sm text-slate-600"><span className="font-semibold" title={src?.original_name}>{nomeAmigavel(src?.original_name)}</span><br/>{file?`${plural(src?.questions??0,"questão será apagada","questões serão apagadas")}, junto com suas respostas nelas.`:`${plural(src?.without_answer??0,"questão sem gabarito será apagada","questões sem gabarito serão apagadas")}.`}</p>
    <div className="mt-6 grid grid-cols-2 gap-3">
     <button autoFocus onClick={()=>setConfirmDel(null)} className="rounded-xl border border-slate-200 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">Não</button>
     <button onClick={()=>removeSource(confirmDel.id,confirmDel.kind)} className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700">Sim</button>
    </div>
   </div>
  </div>);})()}
  {menuMais && <div className="fixed inset-0 z-50 bg-slate-900/50 lg:hidden" onClick={()=>setMenuMais(false)}>
   <div role="dialog" aria-modal="true" aria-label="Mais opções do menu" className="absolute inset-x-0 bottom-0 max-h-[82dvh] overflow-y-auto overscroll-contain rounded-t-3xl bg-white p-4 pb-8 shadow-xl" onClick={e=>e.stopPropagation()}>
    <div className="relative mb-3 flex items-center justify-center">
     <div className="h-1.5 w-12 rounded-full bg-slate-200"/>
     <button onClick={()=>setMenuMais(false)} aria-label="Fechar menu Mais" className="absolute right-0 grid h-10 w-10 place-items-center rounded-full bg-slate-100 text-slate-700"><X size={18}/></button>
    </div>
    <div className="grid grid-cols-3 gap-2">
     {navItems.filter(([id])=>!["painel","topicos","resolver","acervo"].includes(id) && !prefsAparencia.modulosOcultos.includes(id)).map(([id,label,Icon])=>
      <button key={id} onClick={()=>{setView(id); setMenuMais(false); rolarParaTopo({top:0});}} aria-current={view===id?"page":undefined}
       className={`flex min-h-[72px] min-w-0 flex-col items-center justify-center gap-1.5 rounded-2xl px-1.5 py-2 text-xs font-semibold ${view===id?"bg-blue-600 text-white":"bg-slate-50 text-slate-700"}`}>
       <Icon size={20}/><span className="w-full break-words text-center leading-tight">{shortLabel[id]??label}</span></button>)}
    </div>
   </div>
  </div>}
  <nav aria-label="Menu" className={`menu-inferior fixed inset-x-0 bottom-0 z-40 border border-slate-200 bg-white/95 backdrop-blur lg:hidden ${emProvaSimulado?"hidden":""}`} style={{paddingBottom:"env(safe-area-inset-bottom)"}}>
   <div className="mx-auto grid max-w-xl grid-cols-5">
    {navItems.filter(([id])=>["painel","topicos","resolver","acervo"].includes(id) && !prefsAparencia.modulosOcultos.includes(id)).map(([id,label,Icon])=><button key={id} data-tour={`nav-${id}`} onClick={()=>{setView(id); rolarParaTopo({top:0});}} aria-current={view===id?"page":undefined} className={`flex min-h-[56px] min-w-0 flex-col items-center justify-center gap-0.5 px-1 pb-1.5 pt-2 text-[11px] leading-tight ${view===id?"font-semibold text-blue-600":"text-slate-500"}`}><span className={`grid h-8 w-14 place-items-center rounded-full ${view===id?"bg-blue-50":""}`}><Icon size={20}/></span><span className="w-full truncate text-center">{shortLabel[id]??label}</span></button>)}
    <button data-tour="menu-mais" onClick={()=>setMenuMais(true)} aria-haspopup="dialog" aria-expanded={menuMais} aria-current={(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"page":undefined} className={`flex min-h-[56px] min-w-0 flex-col items-center justify-center gap-0.5 px-1 pb-1.5 pt-2 text-[11px] leading-tight ${(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"font-semibold text-blue-600":"text-slate-500"}`}><span className={`grid h-8 w-14 place-items-center rounded-full ${(!menuMais && !["painel","topicos","resolver","acervo"].includes(view))?"bg-blue-50":""}`}><MoreHorizontal size={20}/></span><span className="w-full truncate text-center">Mais</span></button>
   </div>
  </nav>
 </main>;
}
