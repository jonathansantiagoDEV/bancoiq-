"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, CalendarRange, CheckCircle2, Compass, Flag, GraduationCap, Layers, ListChecks, NotebookTabs, Repeat, Sparkles, Target, Timer } from "lucide-react";

// Página inicial pública do Editalize: aparece para quem ainda não entrou
// e ao sair da conta. Qualquer concurso: a pessoa monta o próprio
// edital, do zero. Grátis no acesso atual. Animações suaves com IntersectionObserver; quem prefere
// menos movimento (prefers-reduced-motion) vê tudo parado e legível.
// Sem matéria padrão: quem cria a conta cadastra as matérias do
// próprio edital, do zero. Nenhum preset entra na conta nova.
const DISCIPLINAS = [
  ["1 · Seu concurso", "Nome, cargo, banca e data da prova, se já souber."],
  ["2 · Suas matérias", "Você cadastra as matérias do seu edital, uma por linha."],
  ["3 · Seu cronograma", "A grade nasce só das matérias que você cadastrou."],
  ["4 · Seu progresso", "Respostas, revisões e metas são só da sua conta."],
] as const;

const ROTA = [
  ["Edital mapeado", "Cadastre as matérias do seu edital, do zero, na sua conta.", Layers],
  ["Hoje, sem pensar", "A fila do dia organiza revisão e matérias do seu edital, no seu ritmo.", Compass],
  ["Questões com gabarito comentado", "Questões do acervo e do seu material, com gabarito comentado e lei/artigo nas classificadas.", ListChecks],
  ["Revisões que voltam", "Errou a questão, ela volta em 1 dia; acertando, espaça para 3, 7 e 15 dias até sair da fila.", Repeat],
  ["Simulado com nota ponderada", "Formato padrão de 60 questões em 3 horas, com as matérias do seu edital: Gerais peso 1, Específicos peso 2. Confira o formato do seu concurso no edital oficial.", Timer],
  ["Reta final guiada", "Revisão de véspera com os seus erros e grifos.", Flag],
] as const;

const MODULOS = [
  ["Planejamento", "Ciclo, semana ou dia, com a meta que você definir.", CalendarRange],
  ["Lei seca com marcador", "Busque o artigo (ex.: 5º, XXIII), grife em 8 cores, anote ao lado e gere questões só daquele trecho.", BookOpen],
  ["Cartões de revisão dos seus erros", "Errou um prazo? Vira cartão e volta nas revisões espaçadas.", NotebookTabs],
  ["Objetivos e sessões", "Contagem até a data da sua prova, constância da semana e tempo líquido real no cronômetro.", Target],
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
  const dataProva = concurso?.dataProva || "";
  const temData = !!dataProva;
  // Datas do calendário, não horas: 21/12 -> 28/02 = 69 dias.
  const dias = (() => { if (!dataProva) return 0; const [a, m, d] = dataProva.split("-").map(Number);
    const hoje = new Date();
    return Math.max(0, Math.round((Date.UTC(a, m - 1, d)
      - Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate())) / 86400000)); })();
  const dataProvaTexto = dataProva ? new Date(`${dataProva}T12:00:00-03:00`)
    .toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" }) : "";
  const irComoFunciona = () => document.getElementById("como-funciona")?.scrollIntoView({ behavior: "smooth" });

  return <div ref={ref} className="landing min-h-screen overflow-x-clip text-white"><a href="#conteudo-landing" className="pular-conteudo" onClick={e=>{e.preventDefault(); document.getElementById("conteudo-landing")?.focus();}}>Pular para o conteúdo</a>
    {/* topo */}
    <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-3 gap-y-2 px-4 py-4 sm:px-6">
      <div className="flex min-w-0 flex-wrap items-center gap-2.5">
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-violet-600"><GraduationCap size={18} strokeWidth={1.75} /></span>
        <span className="text-base font-extrabold tracking-wide">Edital<span className="text-violet-400">ize</span></span>
        <span className="inline-flex max-w-full flex-wrap items-center rounded-full border border-violet-400/40 px-2.5 py-1 text-[11px] font-semibold leading-4 text-violet-200 sm:ml-1">{concurso ? [concurso.nome, concurso.cargo].filter(Boolean).join(" · ") : "Qualquer concurso · seu edital"}{temData ? ` · prova prevista em ${dataProvaTexto} (previsão, sem confirmação oficial)` : " · monte seu edital"}</span>
      </div>
      <nav aria-label="Acesso à conta" className="flex items-center gap-2">
        {logado
          ? null
          : <>
            <button aria-haspopup="dialog" onClick={onEntrar} className="inline-flex h-11 items-center rounded-xl border border-white/25 px-4 text-sm font-semibold text-white transition hover:bg-white/10">Entrar</button>
            <button aria-haspopup="dialog" onClick={onCriar} className="inline-flex h-11 items-center whitespace-nowrap rounded-xl bg-violet-600 px-4 text-sm font-bold text-white transition hover:bg-violet-500">Criar conta grátis</button>
          </>}
      </nav>
    </header>

    <main>
    {/* hero */}
    <section id="conteudo-landing" tabIndex={-1} className="relative mx-auto grid w-full max-w-6xl outline-none items-center gap-12 px-4 pb-16 pt-10 sm:px-6 sm:pt-12 lg:grid-cols-[1.05fr_.95fr] lg:gap-16 lg:pb-20 lg:pt-14">
      <div className="min-w-0">
        <p className="inline-flex items-center gap-2 rounded-full border border-violet-400/40 bg-violet-500/10 px-3 py-1.5 text-xs font-semibold text-violet-200">
          <Sparkles size={14} strokeWidth={1.75} /> Grátis no acesso atual, sem plano
        </p>
        <h1 className="mt-6 max-w-[22ch] text-balance text-2xl font-extrabold leading-tight tracking-normal sm:text-[28px]">
          Seu estudo para qualquer concurso,{" "}<span className="bg-gradient-to-r from-violet-400 to-fuchsia-300 bg-clip-text text-transparent">um dia de cada vez</span>.
        </h1>
        <p className="mt-5 max-w-xl text-[15px] leading-6 text-violet-100/80 sm:text-base">
          Questões, lei seca, revisões e simulados pelo seu edital.
        </p>
        <div className="mt-8 flex flex-col items-stretch gap-3 sm:items-start"><div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
          {logado
            ? <button onClick={onVoltarApp} className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 text-sm font-bold transition hover:bg-violet-500">
                Voltar ao estudo{nomeUsuario ? `, ${nomeUsuario.trim().split(" ")[0].charAt(0).toUpperCase() + nomeUsuario.trim().split(" ")[0].slice(1)}` : ""} <ArrowRight size={16} />
              </button>
            : <button aria-haspopup="dialog" onClick={onCriar} className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-violet-600 px-5 text-sm font-bold transition hover:bg-violet-500">
                Criar conta grátis <ArrowRight size={16} />
              </button>}
          <button onClick={irComoFunciona} className="inline-flex h-12 items-center justify-center rounded-xl border border-white/25 px-5 text-sm font-semibold transition hover:bg-white/10">Ver como funciona</button>
          </div>
          {!logado && <button onClick={onVisitante} className="inline-flex h-11 items-center justify-center self-center rounded-xl px-4 text-sm font-semibold text-violet-200 underline-offset-4 transition hover:bg-white/10 hover:underline sm:self-start">Continuar como visitante</button>}
        </div>
        {!logado && <p className="mt-8 max-w-xl text-sm leading-6 text-violet-100/70">Visitante: progresso neste navegador. Conta: seu progresso acompanha você nos aparelhos em que entrar.</p>}
        <ul className="mt-8 flex flex-wrap gap-x-5 gap-y-3 text-sm text-violet-100/75">
          {["Conta nova começa zerada, sem progresso nem questões suas", "Seu progresso e banco pessoal ficam na sua conta", "Sem internet com pacote baixado no aparelho"].map(t =>
            <li key={t} className="flex items-center gap-1.5"><CheckCircle2 size={16} strokeWidth={1.75} className="shrink-0 text-emerald-400" />{t}</li>)}
        </ul>
        {questoesBase !== null && <p className="mt-6 max-w-xl text-sm leading-6 text-violet-100/80">
          <b className="text-white">{questoesBase.toLocaleString("pt-BR")} questões</b> no acervo base atual, que você adiciona à sua conta quando quiser — a conta nova começa zerada, e <b className="text-white">suas matérias são cadastradas por você</b>.
        </p>}
      </div>

      {temData && <p className="sr-only">{dias} {dias === 1 ? "dia" : "dias"} até a prova em {dataProvaTexto}.</p>}
      {/* bússola de score + card flutuante */}
      <div className="relative mx-auto w-full max-w-lg min-w-0 lg:max-w-none" aria-hidden>
        <div className="landing-bussola relative mx-auto aspect-square w-[min(60vw,216px)] sm:w-[232px]">
          <svg viewBox="0 0 200 200" className="h-full w-full">
            <circle cx="100" cy="100" r="92" fill="none" stroke="rgba(167,139,250,.18)" strokeWidth="7" />
            <circle cx="100" cy="100" r="92" fill="none" stroke="url(#gradBussola)" strokeWidth="7"
              strokeLinecap="round" strokeDasharray="578" strokeDashoffset="150" transform="rotate(-90 100 100)" className="landing-anel" />
            <defs><linearGradient id="gradBussola" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="#8b5cf6" /><stop offset="100%" stopColor="#e879f9" />
            </linearGradient></defs>
          </svg>
          <div className="absolute inset-0 grid place-items-center text-center">
            {temData ? <div>
              <div className="text-[28px] font-extrabold leading-none">{dias}</div>
              <div className="mt-1 text-xs font-semibold uppercase tracking-widest text-violet-200/80">{dias === 1 ? "dia até a prova" : "dias até a prova"}</div>
            </div> : <div className="px-6">
              <div className="text-lg font-extrabold leading-snug">{concurso ? [concurso.nome, concurso.cargo].filter(Boolean).join(" · ") : "Qualquer concurso"}</div>
              <div className="mt-1.5 text-xs font-semibold uppercase tracking-widest text-violet-200/80">escolha seu concurso e monte seu edital</div>
            </div>}
          </div>
          {DISCIPLINAS.map(([nome], i) => {
            const ang = (i / DISCIPLINAS.length) * Math.PI * 2 - Math.PI / 2;
            const x = 50 + Math.cos(ang) * 50, y = 50 + Math.sin(ang) * 50;
            return <span key={nome} className="landing-ponto" style={{ left: `${x}%`, top: `${y}%`, animationDelay: `${i * 0.35}s` }} />;
          })}
        </div>
        <div className="landing-flutua mx-auto mt-10 w-full max-w-md rounded-2xl border border-white/10 bg-[#15151f]/95 p-6">
          <div className="flex items-center justify-between gap-2">
            <span className="rounded-full bg-violet-600 px-2.5 py-1 text-[11px] font-bold">Rumo de hoje</span>
            <span className="text-xs text-violet-100/80">exemplo de um dia</span>
          </div>
          <ul className="mt-4 divide-y divide-white/[.07] text-sm">
            {[["1 · Revisões vencidas", "comece por elas"], ["2 · Matéria principal", "bloco do dia"], ["3 · Matéria de manutenção", "bloco curto"], ["4 · Fechamento: lista de erros", "lei e artigo nas classificadas"]].map(([a, b]) =>
              <li key={a} className="flex items-baseline justify-between gap-3 py-3.5">
                <span className="min-w-0 break-words leading-snug">{a}</span><b className="max-w-[42%] shrink-0 break-words text-right leading-snug text-violet-300">{b}</b>
              </li>)}
          </ul>
        </div>
      </div>
    </section>

    {/* disciplinas */}
    <section className="mx-auto mt-6 w-full max-w-6xl px-4 pb-14 sm:mt-10 sm:px-6">
      <h2 className="landing-revela text-xl font-extrabold tracking-normal sm:text-2xl">Sem matéria padrão: você cadastra as suas</h2>
      <p className="landing-revela mt-3 max-w-2xl text-sm leading-6 text-violet-100/70">O cronograma nasce das matérias que você cadastrar.</p>
      <div className="landing-revela mt-8 grid grid-cols-2 gap-4 lg:grid-cols-4">
        {DISCIPLINAS.map(([nome, foco]) =>
          <div key={nome} className="min-w-0 rounded-2xl border border-white/10 bg-white/[.04] p-5 transition hover:border-violet-400/60 sm:p-6 hover:bg-violet-500/10">
            <h3 className="break-words text-sm font-semibold leading-snug">{nome}</h3>
            <div className="mt-3 text-xs leading-5 text-violet-100/80">{foco}</div>
          </div>)}
      </div>
    </section>

    {/* rota */}
    <section id="como-funciona" className="mx-auto w-full max-w-6xl scroll-mt-6 px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-xl font-extrabold tracking-normal sm:text-2xl">Como funciona</h2>
      
      <div className="relative mt-5">
        <div className="landing-rota-linha sm:hidden" aria-hidden />
        <ol className="relative grid gap-2.5 sm:grid-cols-2">
          {ROTA.map(([titulo, texto, Icon], i) =>
            <li key={titulo} className="landing-revela flex h-full gap-3 rounded-2xl border border-white/10 bg-white/[.04] p-4" style={{ transitionDelay: `${i * 60}ms` }}>
              <span className="z-10 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-violet-600/20 text-violet-300"><Icon size={17} strokeWidth={1.75} /></span>
              <div className="min-w-0 flex-1">
                <h3 className="text-[15px] font-bold leading-snug">{titulo}</h3>
                <p className="mt-1 text-sm leading-6 text-violet-100/70">{texto}</p>
              </div>
            </li>)}
        </ol>
      </div>
    </section>

    {/* módulos + score */}
    <section className="mx-auto grid w-full max-w-6xl items-stretch gap-2.5 px-4 pb-10 sm:px-6 lg:grid-cols-2">
      <div className="landing-revela flex h-full flex-col rounded-2xl border border-white/10 bg-white/[.04] p-4 sm:p-5">
        <h2 className="text-xl font-extrabold tracking-normal">Módulos incluídos</h2>
        <div className="mt-4 flex flex-1 flex-col gap-4">
          {MODULOS.map(([titulo, texto, Icon]) =>
            <div key={titulo} className="flex gap-3">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-violet-600/20 text-violet-300"><Icon size={17} strokeWidth={1.75} /></span>
              <div className="min-w-0"><h3 className="font-semibold leading-[inherit]">{titulo}</h3>
                <p className="text-sm leading-6 text-violet-100/70">{texto}</p></div>
            </div>)}
        </div>
        <p className="mt-4 border-t border-white/10 pt-3 text-sm leading-6 text-violet-100/75">
          IA e áudio pedem conta grátis.</p>
      </div>
      <div className="landing-revela flex h-full flex-col rounded-2xl border border-violet-400/30 bg-gradient-to-br from-violet-600/25 to-fuchsia-600/10 p-4 sm:p-5">
        <h2 className="text-xl font-extrabold tracking-normal">Pontuação que você entende</h2>
        <p className="mt-2 text-sm leading-6 text-violet-100/80">Nota de 0 a 100 por tópico, com o motivo à vista.</p>
        <ul className="mt-3 flex-1 divide-y divide-white/[.08] text-sm">
          {[["Desempenho", "60 pts"], ["Prática", "15 pts"], ["Revisão em dia", "10 pts"], ["Recência", "15 pts"]].map(([a, b]) =>
            <li key={a} className="flex items-baseline justify-between py-2.5"><span>{a}</span><b className="text-violet-200">{b}</b></li>)}
        </ul>
        
      </div>
    </section>
    </main>

    <footer className="border-t border-white/10">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-5 text-sm text-violet-100/80 sm:px-6">
        <span><b className="text-white">Edital<span className="text-violet-400">ize</span></b> · para qualquer concurso<br/><a href="mailto:jonathansantiagodev@gmail.com" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Desenvolvido por jonathansantiagodev</a></span>
        <span className="flex flex-wrap items-center gap-x-2"><a href="/termos" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Termos de uso</a><span aria-hidden>·</span><a href="/privacidade" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Privacidade</a></span>
        <span className="flex gap-2">
          {logado
            ? null
            : <>
              <button aria-haspopup="dialog" onClick={onEntrar} className="inline-flex h-11 items-center rounded-xl border border-white/25 px-4 text-sm font-semibold text-white transition hover:bg-white/10">Entrar</button>
              <button onClick={onVisitante} className="inline-flex h-11 items-center rounded-xl border border-white/25 px-4 text-sm font-semibold text-white transition hover:bg-white/10">Continuar como visitante</button>
            </>}
        </span>
      </div>
    </footer>
  </div>;
}
