"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, CalendarRange, CheckCircle2, Compass, Flag, GraduationCap, Layers, ListChecks, NotebookTabs, Repeat, Sparkles, Target, Timer } from "lucide-react";

// Página inicial pública do Editalize: aparece para quem ainda não entrou
// e ao sair da conta. Textos próprios, foco por enquanto na DPE-PB
// (Técnico da Defensoria, banca FCC) e tudo gratuito. Animações suaves com IntersectionObserver; quem prefere
// menos movimento (prefers-reduced-motion) vê tudo parado e legível.
// 9 matérias/blocos do edital (3 gerais + 6 específicos). Cada card diz o que a FCC cobra na matéria — nada de legenda repetida.
const DISCIPLINAS = [
  ["Língua Portuguesa", "Interpretação, crase, concordância e regência. Sugestão: 30 min por dia, no seu ritmo."],
  ["Legislação da Defensoria", "Lei Orgânica da Defensoria e a atuação institucional na DPE-PB."],
  ["Conhecimentos Jurídicos e Institucionais", "Instituições, funções essenciais à Justiça e noções do edital."],
  ["Administração Pública Aplicada às Defensorias", "Gestão pública, planejamento e atendimento na Defensoria."],
  ["Direito do Consumidor", "CDC na prática: práticas abusivas, defeitos e prazos."],
  ["Direito Constitucional", "Art. 5º, organização do Estado e competências."],
  ["Direito Administrativo", "Atos, licitação, contratos e responsabilidade do Estado."],
  ["Direitos Humanos", "Tratados, sistema interamericano e grupos vulneráveis."],
  ["Direito da Criança, do Adolescente, do Idoso, da Pessoa com Deficiência, da Mulher e da Pessoa em Situação de Rua", "Bloco único do edital: ECA, Estatuto do Idoso, LBI, Lei Maria da Penha e política para a população em situação de rua, organizados por subtema dentro do app."],
] as const;

const ROTA = [
  ["Edital mapeado", "Cada disciplina e tópico do edital da DPE-PB para Técnico da Defensoria, banca FCC.", Layers],
  ["Hoje, sem pensar", "A fila do dia organiza revisão, matéria e Português no seu ritmo, em blocos de 50 + 10 minutos.", Compass],
  ["Questões com gabarito comentado", "Oficiais da FCC e inéditas do acervo DPE-PB, com gabarito comentado; nas questões já classificadas, a lei e o artigo da resposta.", ListChecks],
  ["Revisões que voltam", "Errou a questão, ela volta em 1 dia; acertando, espaça para 3, 7 e 15 dias até sair da fila.", Repeat],
  ["Simulados no peso da prova", "20 questões gerais e 40 específicas, com nota ponderada de até 100 pontos.", Timer],
  ["Reta final guiada", "Revisão de véspera com os seus erros e grifos.", Flag],
] as const;

const MODULOS = [
  ["Planejamento", "Ciclo, semana ou dia com a meta que você definir e blocos de 50 + 10 minutos e ajustes no planejamento.", CalendarRange],
  ["Lei seca com marcador", "Busque o artigo (ex.: 5º, XXIII), grife em 8 cores, anote ao lado e gere questões só daquele trecho.", BookOpen],
  ["Cartões de revisão dos seus erros", "Errou um prazo? Vira cartão frente/verso e retorna nas revisões; depois de fixar, continua voltando a cada 15 dias.", NotebookTabs],
  ["Objetivos e sessões", "Contagem até a data prevista da prova da DPE-PB, constância da semana e tempo líquido real no cronômetro em blocos.", Target],
] as const;

function useRevelar() {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const raiz = ref.current;
    if (!raiz) return;
    const alvos = raiz.querySelectorAll(".landing-revela");
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      alvos.forEach(el => el.classList.add("visivel"));
      return;
    }
    const obs = new IntersectionObserver(entradas => {
      entradas.forEach(e => { if (e.isIntersecting) { e.target.classList.add("visivel"); obs.unobserve(e.target); } });
    }, { threshold: 0.12 });
    alvos.forEach(el => obs.observe(el));
    // Anti-flash ilegível: se o observer não disparar, revela tudo.
    const reserva = window.setTimeout(
      () => alvos.forEach(el => el.classList.add("visivel")), 500);
    return () => { obs.disconnect(); window.clearTimeout(reserva); };
  }, []);
  return ref;
}

export default function Landing({ onCriar, onEntrar, onVisitante, logado = false, nomeUsuario = "", onVoltarApp, concurso = null }: {
  onCriar: () => void; onEntrar: () => void; onVisitante: () => void; concurso?: { nome: string; cargo: string; dataProva: string } | null;
  logado?: boolean; nomeUsuario?: string; onVoltarApp?: () => void;
}) {
  const ref = useRevelar();
  const [questoesBase, setQuestoesBase] = useState<number | null>(null);
  useEffect(() => {
    const api = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");
    if (!api) return;
    fetch(`${api}/banco/status?aluno=landing-publico`).then(r => r.json())
      .then(d => { if (typeof d?.questoes_base === "number") setQuestoesBase(d.questoes_base); })
      .catch(() => {});
  }, []);
  const dataProva = concurso?.dataProva || "2027-02-28";
  const temData = true;
  const dias = Math.max(0, Math.ceil(
    (new Date(`${dataProva}T08:00:00-03:00`).getTime() - Date.now()) / 86400000));
  const dataProvaTexto = new Date(`${dataProva}T12:00:00-03:00`)
    .toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" });
  const irComoFunciona = () => document.getElementById("como-funciona")?.scrollIntoView({ behavior: "smooth" });

  return <div ref={ref} className="landing min-h-screen overflow-x-clip text-white">
    {/* topo */}
    <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-5 sm:px-6">
      <div className="flex min-w-0 flex-wrap items-center gap-2.5">
        <span className="grid h-10 w-10 place-items-center rounded-2xl bg-violet-600 shadow-lg shadow-violet-900/50"><GraduationCap size={20} /></span>
        <span className="text-lg font-extrabold tracking-wide">Edital<span className="text-violet-400">ize</span></span>
        <span className="inline-flex max-w-full flex-wrap items-center rounded-2xl border border-violet-400/40 px-2.5 py-1 text-[11px] font-semibold leading-4 text-violet-200 sm:ml-1 sm:rounded-full">{concurso ? [concurso.nome, concurso.cargo].filter(Boolean).join(" · ") : "DPE-PB · Técnico da Defensoria"}{temData ? ` · prova prevista em ${dataProvaTexto} (previsão, sem confirmação oficial da banca)` : " · prova prevista (previsão, sem confirmação oficial da banca)"}</span>
      </div>
      <nav className="flex items-center gap-2">
        {logado
          ? null
          : <>
            <button onClick={onEntrar} className="inline-flex min-h-[44px] items-center rounded-full border border-white/25 px-3 py-2 text-[13px] font-semibold text-white transition hover:bg-white/10 sm:px-4 sm:py-2.5 sm:text-sm">Entrar</button>
            <button onClick={onCriar} className="inline-flex min-h-[44px] items-center whitespace-nowrap rounded-full bg-violet-600 px-3 py-2 text-[13px] font-bold text-white shadow-lg shadow-violet-900/50 transition hover:bg-violet-500 sm:px-4 sm:py-2.5 sm:text-sm">Criar conta grátis</button>
          </>}
      </nav>
    </header>

    {/* hero */}
    <section className="relative mx-auto grid w-full max-w-6xl items-center gap-10 px-4 pb-14 pt-6 sm:px-6 lg:grid-cols-[1.05fr_.95fr] lg:gap-10 lg:pb-20 lg:pt-10">
      <div className="min-w-0">
        <p className="inline-flex items-center gap-2 rounded-full border border-violet-400/40 bg-violet-500/10 px-3 py-1.5 text-xs font-semibold text-violet-200">
          <Sparkles size={14} /> Grátis no acesso atual, sem plano
        </p>
        <h1 className="mt-5 max-w-[16ch] text-balance text-[2.35rem] font-extrabold leading-[1.06] tracking-normal sm:text-5xl lg:text-[3.35rem]">
          Seu estudo para a DPE-PB,{" "}<span className="bg-gradient-to-r from-violet-400 to-fuchsia-300 bg-clip-text text-transparent">um dia de cada vez</span>.
        </h1>
        <p className="mt-5 max-w-xl text-base leading-7 text-violet-100/80 sm:text-lg">
          Questões oficiais da FCC e inéditas do acervo DPE-PB com gabarito comentado (nas já classificadas, com a lei e o artigo), lei seca com marcador, revisões que voltam na hora certa e simulados no peso da prova — no seu ritmo, em blocos de 50 + 10 minutos.
        </p>
        <div className="mt-7 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          {logado
            ? <button onClick={onVoltarApp} className="inline-flex items-center justify-center gap-2 rounded-full bg-violet-600 px-6 py-3.5 text-sm font-bold shadow-xl shadow-violet-900/50 transition hover:-translate-y-0.5 hover:bg-violet-500">
                Voltar ao estudo{nomeUsuario ? `, ${nomeUsuario.trim().split(" ")[0].charAt(0).toUpperCase() + nomeUsuario.trim().split(" ")[0].slice(1)}` : ""} <ArrowRight size={16} />
              </button>
            : <button onClick={onCriar} className="inline-flex items-center justify-center gap-2 rounded-full bg-violet-600 px-6 py-3.5 text-sm font-bold shadow-xl shadow-violet-900/50 transition hover:-translate-y-0.5 hover:bg-violet-500">
                Criar conta grátis <ArrowRight size={16} />
              </button>}
          <button onClick={irComoFunciona} className="rounded-full border border-white/25 px-6 py-3.5 text-sm font-semibold transition hover:bg-white/10">Ver como funciona</button>
          {!logado && <button onClick={onVisitante} className="rounded-full border border-white/25 px-6 py-3.5 text-sm font-semibold text-violet-100 transition hover:bg-white/10">Continuar como visitante</button>}
        </div>
        {!logado && <p className="mt-5 max-w-xl text-sm leading-6 text-violet-100/70">Como <b className="text-violet-100">visitante</b>, seu progresso fica vinculado a este navegador e não aparece em outro aparelho. Com <b className="text-violet-100">conta grátis</b>, ele acompanha você em qualquer aparelho.</p>}
        <ul className="mt-8 flex flex-wrap gap-x-5 gap-y-2 text-sm text-violet-100/75">
          {["Conta nova começa zerada", "Seu progresso e banco pessoal são só seus", "Sem internet com pacote baixado no aparelho"].map(t =>
            <li key={t} className="flex items-center gap-1.5"><CheckCircle2 size={16} className="text-emerald-400" />{t}</li>)}
        </ul>
        {questoesBase !== null && <p className="mt-5 max-w-xl rounded-2xl border border-white/10 bg-white/[.04] px-4 py-3 text-sm leading-6 text-violet-100/80">
          <b className="text-white">{questoesBase.toLocaleString("pt-BR")} questões</b> na base DPE-PB, nas <b className="text-white">9 matérias do edital</b> (3 de Conhecimentos Gerais + 6 blocos de Conhecimentos Específicos); dentro do app você vê quantas já estão classificadas por assunto e quantas ainda estão a classificar, sem número congelado aqui fora.
        </p>}
      </div>

      {/* bússola de score + card flutuante */}
      <div className="relative mx-auto w-full max-w-lg min-w-0 lg:max-w-none" aria-hidden>
        <div className="landing-bussola relative mx-auto aspect-square w-[min(72vw,300px)] sm:w-[324px]">
          <svg viewBox="0 0 200 200" className="h-full w-full">
            <circle cx="100" cy="100" r="92" fill="none" stroke="rgba(167,139,250,.18)" strokeWidth="10" />
            <circle cx="100" cy="100" r="92" fill="none" stroke="url(#gradBussola)" strokeWidth="10"
              strokeLinecap="round" strokeDasharray="578" strokeDashoffset="150" transform="rotate(-90 100 100)" className="landing-anel" />
            <defs><linearGradient id="gradBussola" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#8b5cf6" /><stop offset="100%" stopColor="#e879f9" />
            </linearGradient></defs>
          </svg>
          <div className="absolute inset-0 grid place-items-center text-center">
            {temData ? <div>
              <div className="text-4xl font-extrabold sm:text-[2.6rem]">{dias}</div>
              <div className="mt-1 text-xs font-semibold uppercase tracking-widest text-violet-200/80">{dias === 1 ? "dia até a prova" : "dias até a prova"}</div>
              <div className="mx-auto mt-1.5 max-w-[200px] text-[11px] leading-snug text-violet-100/60">prova prevista: {dataProvaTexto} (previsão, sem confirmação oficial da banca)</div>
            </div> : <div className="px-6">
              <div className="text-xl font-extrabold leading-snug sm:text-2xl">{concurso ? [concurso.nome, concurso.cargo].filter(Boolean).join(" · ") : "DPE-PB · Técnico da Defensoria"}</div>
              <div className="mt-1.5 text-xs font-semibold uppercase tracking-widest text-violet-200/80">configure a data da prova e a contagem aparece aqui</div>
            </div>}
          </div>
          {DISCIPLINAS.map(([nome], i) => {
            const ang = (i / DISCIPLINAS.length) * Math.PI * 2 - Math.PI / 2;
            const x = 50 + Math.cos(ang) * 50, y = 50 + Math.sin(ang) * 50;
            return <span key={nome} className="landing-ponto" style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${i * 0.35}s` }} />;
          })}
        </div>
        <div className="landing-flutua mx-auto mt-6 w-full max-w-md rounded-3xl border border-white/10 bg-[#15151f]/95 p-4 shadow-2xl shadow-black/50">
          <div className="flex items-center justify-between gap-2">
            <span className="rounded-full bg-violet-600 px-2.5 py-1 text-[11px] font-bold">Rumo de hoje</span>
            <span className="text-xs text-violet-100/60">exemplo de um dia</span>
          </div>
          <ul className="mt-3 space-y-2 text-sm">
            {[["1 · Revisões vencidas", "comece por elas"], ["2 · Matéria principal", "bloco do dia"], ["3 · Língua Portuguesa", "sugestão diária"], ["4 · Fechamento: lista de erros", "lei e artigo nas classificadas"]].map(([a, b]) =>
              <li key={a} className="flex items-center justify-between gap-3 rounded-2xl bg-white/5 px-3 py-2.5">
                <span className="min-w-0 break-words leading-snug">{a}</span><b className="max-w-[42%] shrink-0 break-words text-right leading-snug text-violet-300">{b}</b>
              </li>)}
          </ul>
        </div>
      </div>
    </section>

    {/* disciplinas */}
    <section className="mx-auto w-full max-w-6xl px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-2xl font-extrabold tracking-normal sm:text-3xl">{DISCIPLINAS.length}{" "}matérias do edital DPE-PB</h2>
      <p className="landing-revela mt-2 max-w-2xl text-sm leading-6 text-violet-100/70">São 3 matérias de Conhecimentos Gerais (Português, Legislação da Defensoria e Conhecimentos Jurídicos e Institucionais) e 6 blocos de Conhecimentos Específicos. Os direitos da criança/adolescente, do idoso, da pessoa com deficiência, da mulher e da pessoa em situação de rua formam um bloco único do edital, com subtemas internos no app. Material de outras bancas ou disciplinas fora do edital fica fora das telas e contagens do aluno DPE-PB — nunca disfarçado de matéria da prova.</p>
      <div className="landing-revela mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {DISCIPLINAS.map(([nome, foco]) =>
          <div key={nome} className="min-w-0 rounded-3xl border border-white/10 bg-white/[.04] p-4 transition hover:-translate-y-0.5 hover:border-violet-400/60 hover:bg-violet-500/10">
            <div className="break-words text-sm font-semibold leading-snug">{nome}</div>
            <div className="mt-2 text-xs leading-5 text-violet-100/60">{foco}</div>
          </div>)}
      </div>
    </section>

    {/* rota */}
    <section id="como-funciona" className="mx-auto w-full max-w-6xl scroll-mt-6 px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-3xl font-extrabold tracking-normal sm:text-4xl">A rota, parada por parada</h2>
      <p className="landing-revela mt-3 max-w-2xl leading-7 text-violet-100/75">Nada de estudar no escuro: o Editalize mostra onde você está, o que vence hoje e o que falta para a prova.</p>
      <div className="relative mt-10">
        <div className="landing-rota-linha sm:hidden" aria-hidden />
        <ol className="relative grid gap-4 sm:grid-cols-2 sm:gap-5">
          {ROTA.map(([titulo, texto, Icon], i) =>
            <li key={titulo} className="landing-revela flex h-full gap-4" style={{ transitionDelay: `${i * 60}ms` }}>
              <span className="z-10 grid h-11 w-11 shrink-0 place-items-center rounded-full border border-violet-400/50 bg-[#15151f] text-violet-300 shadow-lg shadow-violet-950/60"><Icon size={18} /></span>
              <div className="min-w-0 flex-1 rounded-3xl border border-white/10 bg-white/[.04] p-4 sm:p-5">
                <div className="text-[11px] font-bold uppercase tracking-widest text-violet-300/80">Parada {i + 1} de {ROTA.length}</div>
                <div className="mt-1 font-bold">{titulo}</div>
                <p className="mt-1 text-sm leading-6 text-violet-100/70">{texto}</p>
              </div>
            </li>)}
        </ol>
      </div>
    </section>

    {/* módulos + score */}
    <section className="mx-auto grid w-full max-w-6xl items-stretch gap-4 px-4 pb-16 sm:px-6 lg:grid-cols-2">
      <div className="landing-revela flex h-full flex-col rounded-[2rem] border border-white/10 bg-white/[.04] p-6">
        <h2 className="text-2xl font-extrabold tracking-normal">Todos os módulos no acesso atual</h2>
        <div className="mt-5 flex flex-1 flex-col justify-between gap-4">
          {MODULOS.map(([titulo, texto, Icon]) =>
            <div key={titulo} className="flex gap-3">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-violet-600/20 text-violet-300"><Icon size={18} /></span>
              <div className="min-w-0"><div className="font-semibold">{titulo}</div>
                <p className="text-sm leading-6 text-violet-100/70">{texto}</p></div>
            </div>)}
        </div>
        <p className="mt-5 rounded-2xl bg-white/5 px-4 py-3 text-sm leading-6 text-violet-100/75">
          Questão, lei seca, cartões de revisão, simulado e pacote sem internet são grátis no acesso atual. Gerar questões por IA e ouvir a questão pedem conta grátis; conta nova começa zerada e você adiciona o acervo base grátis num toque.</p>
      </div>
      <div className="landing-revela flex h-full flex-col rounded-[2rem] border border-violet-400/30 bg-gradient-to-br from-violet-600/25 to-fuchsia-600/10 p-6">
        <h2 className="text-2xl font-extrabold tracking-normal">Pontuação que você entende</h2>
        <p className="mt-3 leading-7 text-violet-100/80">Cada tópico ganha uma nota de 0 a 100 feita de desempenho, prática, revisão e recência. Sem caixa-preta: você vê exatamente o que puxa a nota para baixo — e o que fazer hoje para subir.</p>
        <ul className="mt-5 flex flex-1 flex-col justify-between gap-2.5 text-sm">
          {[["Desempenho", "60 pts"], ["Prática", "15 pts"], ["Revisão em dia", "10 pts"], ["Recência", "15 pts"]].map(([a, b]) =>
            <li key={a} className="flex items-center justify-between rounded-2xl bg-black/25 px-4 py-3"><span>{a}</span><b className="text-violet-200">{b}</b></li>)}
        </ul>
        <p className="mt-4 text-sm leading-6 text-violet-100/75">
          Exemplo: acertar muito mas não revisar há semanas derruba a recência — o painel mostra qual dos quatro fatores merece atenção hoje.</p>
      </div>
    </section>

    <footer className="border-t border-white/10">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-7 text-sm text-violet-100/60 sm:px-6">
        <span><b className="text-white">Edital<span className="text-violet-400">ize</span></b> · feito para a DPE-PB<br/><a href="mailto:jonathansantiagodev@gmail.com" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Desenvolvido por jonathansantiagodev</a></span>
        <span className="flex gap-2">
          {logado
            ? null
            : <>
              <button onClick={onEntrar} className="inline-flex min-h-[44px] items-center rounded-full border border-white/25 px-4 py-2 font-semibold text-white transition hover:bg-white/10">Entrar</button>
              <button onClick={onVisitante} className="inline-flex min-h-[44px] items-center rounded-full border border-white/25 px-4 py-2 font-semibold text-white transition hover:bg-white/10">Continuar como visitante</button>
            </>}
        </span>
      </div>
    </footer>
  </div>;
}
