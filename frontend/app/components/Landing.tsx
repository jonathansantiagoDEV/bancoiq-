"use client";
import { useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, CalendarRange, CheckCircle2, Compass, Flag, Layers, ListChecks, NotebookTabs, Repeat, Scissors, Sparkles, Sunrise, Target, Timer, XCircle } from "lucide-react";
import RotaScroll from "./RotaScroll";

// Página inicial pública premium do Editalize (redesenho 2026-12-23 a
// pedido do Jon: logo grande, nome grande, tipografia proporcional e
// amostras reais do produto). Qualquer concurso: a pessoa monta o
// próprio edital, do zero. Grátis no acesso atual, sem promessa de
// aprovação nem de formato. Conta nova começa zerada, sem preset.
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
  ["Simulado com nota ponderada", "Simulado com nota ponderada no formato padrão atual; confira o formato do seu concurso no edital.", Timer],
  ["Reta final guiada", "Revisão de véspera com os seus erros e grifos.", Flag],
] as const;

const MODULOS = [
  ["Planejamento", "Ciclo, semana ou dia, com a meta que você definir.", CalendarRange],
  ["Lei seca com marcador", "Busque o artigo (ex.: 5º, XXIII), grife em 8 cores, anote ao lado e gere questões só daquele trecho.", BookOpen],
  ["Cartões de revisão dos seus erros", "Errou um prazo? Vira cartão e volta nas revisões espaçadas.", NotebookTabs],
  ["Objetivos e sessões", "Contagem até a data da sua prova, constância da semana e tempo líquido real no cronômetro.", Target],
] as const;

// Amostra interativa: o visitante sente a questão antes de criar conta.
// Tesoura só no hover/foco (regra do Jon), confirmar revela gabarito+lei.
const AMOSTRA = {
  enunciado: "Segundo a Constituição Federal, são direitos sociais, entre outros:",
  alternativas: [
    ["A", "a educação, a saúde e a alimentação"],
    ["B", "a educação, a saúde e o lazer"],
    ["C", "a saúde, o transporte e a herança"],
    ["D", "a educação, a propriedade e a segurança"],
  ] as const,
  certa: "B",
  lei: "CF, art. 6º — são direitos sociais a educação, a saúde, a alimentação, o trabalho, a moradia, o transporte, o lazer, a segurança, a previdência social, a proteção à maternidade e à infância e a assistência aos desamparados.",
};

function QuestaoAmostra() {
  const [marcada, setMarcada] = useState<string | null>(null);
  const [cortadas, setCortadas] = useState<string[]>([]);
  const [confirmou, setConfirmou] = useState(false);
  const [grifou, setGrifou] = useState(false);
  const acertou = confirmou && marcada === AMOSTRA.certa;
  return <div className="landing-flutua relative mx-auto w-full max-w-xl rounded-[1.75rem] border border-amber-300/30 bg-[#15151f]/95 p-5 shadow-[0_30px_80px_-20px_rgba(124,58,237,.65)] sm:p-7">
    <div className="flex flex-wrap items-center justify-between gap-2">
      <span className="rounded-full bg-gradient-to-r from-violet-600 to-fuchsia-500 px-3.5 py-1.5 text-[13px] font-bold text-white">Questão de exemplo</span>
      <span className="text-[13px] font-semibold text-amber-300">toque, corte e confirme</span>
    </div>
    <p className="mt-5 text-[17px] font-semibold leading-7 sm:text-lg sm:leading-8">
      Segundo a Constituição Federal, são{" "}
      <button type="button" onClick={() => setGrifou(g => !g)} aria-pressed={grifou}
        title="Grifar o trecho"
        className={`rounded px-1 font-bold underline decoration-amber-300 decoration-2 underline-offset-4 transition ${grifou ? "bg-amber-300/80 text-[#1c2433]" : ""}`}>
        direitos sociais
      </button>, entre outros:
    </p>
    <div className="mt-5 space-y-2.5" role="group" aria-label="Alternativas da questão de exemplo">
      {AMOSTRA.alternativas.map(([letra, texto]) => {
        const cortada = cortadas.includes(letra);
        const escolhida = marcada === letra;
        const certa = confirmou && letra === AMOSTRA.certa;
        const errada = confirmou && escolhida && letra !== AMOSTRA.certa;
        return <div key={letra} className="group relative flex items-stretch gap-1.5">
          <button type="button" disabled={confirmou} aria-pressed={escolhida}
            onClick={() => setMarcada(letra)}
            className={`flex min-h-[52px] flex-1 items-center gap-3 rounded-2xl border-2 px-4 py-3 text-left text-base leading-6 transition ${
              certa ? "border-emerald-400 bg-emerald-400/15 font-bold"
              : errada ? "border-red-400 bg-red-400/15 font-bold"
              : escolhida ? "border-amber-300 bg-amber-300/10 font-bold"
              : "border-white/15 hover:border-violet-400/70 hover:bg-violet-500/10"} ${cortada ? "opacity-45" : ""}`}>
            <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-full text-sm font-extrabold ${escolhida || certa ? "bg-amber-300 text-[#1c2433]" : "bg-violet-600/30 text-violet-200"}`}>{letra}</span>
            <span className={cortada ? "line-through" : ""}>{texto}</span>
            {certa && <CheckCircle2 size={22} className="ml-auto shrink-0 text-emerald-400" />}
            {errada && <XCircle size={22} className="ml-auto shrink-0 text-red-400" />}
          </button>
          {!confirmou && <button type="button"
            aria-label={cortada ? `Restaurar alternativa ${letra}` : `Cortar alternativa ${letra}`}
            title={cortada ? "Restaurar" : "Cortar alternativa"}
            onClick={() => setCortadas(c => cortada ? c.filter(x => x !== letra) : [...c, letra])}
            className="grid w-11 shrink-0 place-items-center rounded-2xl text-violet-300 opacity-0 transition hover:bg-violet-500/15 focus-visible:opacity-100 group-hover:opacity-100">
            <Scissors size={18} />
          </button>}
        </div>;
      })}
    </div>
    {!confirmou
      ? <button type="button" disabled={!marcada} onClick={() => setConfirmou(true)}
          className="mt-5 inline-flex h-13 min-h-[52px] w-full items-center justify-center rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-6 text-base font-bold text-white transition enabled:hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-40">
          {marcada ? "Confirmar resposta" : "Marque uma alternativa"}
        </button>
      : <div className={`mt-5 rounded-2xl border p-4 text-[15px] leading-6 ${acertou ? "border-emerald-400/50 bg-emerald-400/10" : "border-red-400/50 bg-red-400/10"}`} role="status">
          <b className="text-base">{acertou ? "Você acertou." : `Não foi dessa vez — o gabarito é ${AMOSTRA.certa}.`}</b>
          <p className="mt-1.5 text-violet-100/85">{AMOSTRA.lei}</p>
          <p className="mt-2 font-semibold text-amber-300">Na sua conta, o erro vira revisão e cartão até você dominar.</p>
        </div>}
  </div>;
}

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
  const dias = (() => { if (!dataProva) return 0; const [a, m, d] = dataProva.split("-").map(Number);
    const hoje = new Date();
    return Math.max(0, Math.round((Date.UTC(a, m - 1, d)
      - Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate())) / 86400000)); })();
  const dataProvaTexto = dataProva ? new Date(`${dataProva}T12:00:00-03:00`)
    .toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" }) : "";
  const irComoFunciona = () => document.getElementById("como-funciona")?.scrollIntoView({ behavior: "smooth" });
  const primeiroNome = nomeUsuario.trim().split(" ")[0] || "";

  return <div ref={ref} className="landing min-h-screen overflow-x-clip text-white"><a href="#conteudo-landing" className="pular-conteudo" onClick={e=>{e.preventDefault(); document.getElementById("conteudo-landing")?.focus();}}>Pular para o conteúdo</a>
    {/* topo: logo e nome grandes, como o produto merece */}
    <header className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-x-4 gap-y-3 px-4 py-5 sm:px-6">
      <div className="flex min-w-0 flex-wrap items-center gap-3.5">
        <img src="/icon.svg" alt="Logo do Editalize" width={60} height={60} className="h-[60px] w-[60px] shrink-0 rounded-2xl shadow-[0_12px_32px_-8px_rgba(245,197,66,.55)] ring-1 ring-amber-300/50" />
        <span className="text-[30px] font-extrabold leading-none tracking-tight sm:text-[34px]">Edital<span className="bg-gradient-to-r from-amber-200 via-amber-400 to-yellow-500 bg-clip-text text-transparent">ize</span></span>
        <span className="inline-flex max-w-full flex-wrap items-center rounded-full border border-amber-300/40 bg-amber-300/10 px-3.5 py-1.5 text-[13px] font-semibold leading-5 text-amber-200 sm:ml-1">{concurso ? [concurso.nome, concurso.cargo].filter(Boolean).join(" · ") : "Qualquer concurso · seu edital"}{temData ? ` · prova prevista em ${dataProvaTexto} (previsão, sem confirmação oficial)` : " · monte seu edital"}</span>
      </div>
      <nav aria-label="Acesso à conta" className="flex items-center gap-2.5">
        {logado
          ? null
          : <>
            <button aria-haspopup="dialog" onClick={onEntrar} className="inline-flex h-12 items-center rounded-2xl border border-white/25 px-5 text-base font-semibold text-white transition hover:bg-white/10">Entrar</button>
            <button aria-haspopup="dialog" onClick={onCriar} className="inline-flex h-12 items-center whitespace-nowrap rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-5 text-base font-bold text-white transition hover:brightness-110">Criar conta grátis</button>
          </>}
      </nav>
    </header>

    <main>
    {/* hero premium: marca grande + amostra interativa */}
    <section id="conteudo-landing" tabIndex={-1} className="relative mx-auto grid w-full max-w-6xl items-center gap-12 px-4 pb-16 pt-8 outline-none sm:px-6 sm:pt-10 lg:grid-cols-[1.02fr_.98fr] lg:gap-14 lg:pb-20">
      <div className="min-w-0">
        <div className="flex items-center gap-5">
          <img src="/icon.svg" alt="" aria-hidden width={120} height={120} className="h-24 w-24 shrink-0 rounded-[1.6rem] shadow-[0_24px_60px_-12px_rgba(245,197,66,.6)] ring-2 ring-amber-300/60 sm:h-[120px] sm:w-[120px]" />
          <div className="min-w-0">
            <p className="text-[13px] font-bold uppercase tracking-[.22em] text-amber-300">Estudo pelo seu edital</p>
            <p className="mt-1.5 text-4xl font-extrabold leading-none tracking-tight sm:text-5xl">Edital<span className="bg-gradient-to-r from-amber-200 via-amber-400 to-yellow-500 bg-clip-text text-transparent">ize</span></p>
          </div>
        </div>
        <h1 className="mt-9 max-w-[20ch] text-balance text-[34px] font-extrabold leading-[1.12] tracking-tight sm:text-[44px] lg:text-[50px]">
          Seu estudo para qualquer concurso,{" "}<span className="bg-gradient-to-r from-violet-400 via-fuchsia-300 to-amber-300 bg-clip-text text-transparent">um dia de cada vez</span>.
        </h1>
        <p className="mt-6 max-w-xl text-lg leading-8 text-violet-100/85 sm:text-xl sm:leading-9">
          Questões comentadas, lei seca com grifo, revisões que voltam e simulados — tudo organizado pelo edital que <b className="text-white">você</b> cadastrar.
        </p>
        <div className="mt-9 flex flex-col items-stretch gap-3 sm:items-start">
          <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap">
            {logado
              ? <button onClick={onVoltarApp} className="inline-flex min-h-[56px] items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-7 text-base font-bold text-white transition hover:brightness-110">
                  Voltar ao estudo{primeiroNome ? `, ${primeiroNome.charAt(0).toUpperCase() + primeiroNome.slice(1)}` : ""} <ArrowRight size={18} />
                </button>
              : <button aria-haspopup="dialog" onClick={onCriar} className="inline-flex min-h-[56px] items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-7 text-base font-bold text-white transition hover:brightness-110">
                  Criar conta grátis <ArrowRight size={18} />
                </button>}
            <button onClick={irComoFunciona} className="inline-flex min-h-[56px] items-center justify-center rounded-2xl border border-white/25 px-7 text-base font-semibold text-white transition hover:bg-white/10">Ver como funciona</button>
          </div>
          {!logado && <button onClick={onVisitante} className="inline-flex min-h-[48px] items-center justify-center self-center rounded-2xl px-4 text-base font-semibold text-violet-200 underline-offset-4 transition hover:bg-white/10 hover:underline sm:self-start">Continuar como visitante</button>}
        </div>
        <p className="mt-7 inline-flex items-center gap-2 rounded-full border border-violet-400/40 bg-violet-500/10 px-4 py-2 text-sm font-semibold text-violet-200">
          <Sparkles size={16} strokeWidth={1.75} /> Grátis no acesso atual, sem plano
        </p>
        <ul className="mt-7 space-y-3 text-base leading-6 text-violet-100/85">
          {["Conta nova começa zerada: sem progresso, sem questões suas, sem matéria padrão",
            "Suas matérias são cadastradas por você, do seu edital",
            "Visitante guarda o progresso neste navegador; com conta, ele acompanha você nos aparelhos",
            "Sem internet com o pacote baixado no aparelho"].map(t =>
            <li key={t} className="flex items-start gap-2.5"><CheckCircle2 size={20} strokeWidth={1.75} className="mt-0.5 shrink-0 text-emerald-400" /><span>{t}</span></li>)}
        </ul>
        {questoesBase !== null && <p className="mt-7 max-w-xl text-base leading-7 text-violet-100/85">
          <b className="text-xl text-amber-300">{questoesBase.toLocaleString("pt-BR")} questões</b> no acervo base atual, que você adiciona à sua conta quando quiser — a conta nova começa zerada.
        </p>}
        {temData && <p className="mt-6 text-base font-semibold text-amber-200">{dias} {dias === 1 ? "dia" : "dias"} até a prova prevista em {dataProvaTexto} <span className="font-normal text-violet-100/70">(previsão, sem confirmação oficial)</span>.</p>}
      </div>

      <QuestaoAmostra />
    </section>

    {/* amostras do produto */}
    <section className="mx-auto w-full max-w-6xl px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-[28px] font-extrabold tracking-tight sm:text-4xl">Veja por dentro, sem criar conta</h2>
      <p className="landing-revela mt-3 max-w-2xl text-base leading-7 text-violet-100/75 sm:text-lg">Amostras ilustrativas das telas que você usa todo dia. Na sua conta, tudo nasce do seu edital e do seu progresso.</p>
      <div className="mt-9 grid gap-5 md:grid-cols-3">
        <article className="landing-revela rounded-[1.6rem] border border-white/10 bg-white/[.04] p-6">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white"><Sunrise size={24} strokeWidth={1.75} /></span>
          <h3 className="mt-5 text-xl font-extrabold">Hoje, sem pensar</h3>
          <ul className="mt-4 space-y-3 text-base leading-6">
            {[["Revisões vencidas", "comece por elas"], ["Matéria principal", "bloco do dia"], ["Manutenção", "bloco curto"], ["Lista de erros", "lei e artigo"]].map(([a, b]) =>
              <li key={a} className="flex items-baseline justify-between gap-3 border-b border-white/[.07] pb-3 last:border-0 last:pb-0">
                <span className="min-w-0 font-semibold leading-snug">{a}</span>
                <b className="shrink-0 text-right font-semibold leading-snug text-amber-300">{b}</b>
              </li>)}
          </ul>
          <p className="mt-4 text-sm leading-6 text-violet-100/70">A fila do dia monta sozinha a partir das suas matérias e revisões.</p>
        </article>
        <article className="landing-revela rounded-[1.6rem] border border-white/10 bg-white/[.04] p-6">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white"><BookOpen size={24} strokeWidth={1.75} /></span>
          <h3 className="mt-5 text-xl font-extrabold">Lei seca com grifo</h3>
          <p className="mt-4 rounded-2xl bg-black/25 p-4 text-base leading-7">
            <b className="text-amber-300">Art. 6º</b> São direitos sociais a <mark className="rounded bg-amber-300/80 px-1 font-semibold text-[#1c2433]">educação</mark>, a <mark className="rounded bg-emerald-300/70 px-1 font-semibold text-[#1c2433]">saúde</mark>, a alimentação, o trabalho, a moradia, o transporte, o lazer…
          </p>
          <p className="mt-4 text-sm leading-6 text-violet-100/70">Busque o artigo, grife em 8 cores, anote ao lado e gere questões só daquele trecho.</p>
        </article>
        <article className="landing-revela rounded-[1.6rem] border border-white/10 bg-white/[.04] p-6">
          <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-violet-600 to-fuchsia-500 text-white"><NotebookTabs size={24} strokeWidth={1.75} /></span>
          <h3 className="mt-5 text-xl font-extrabold">Cartões dos seus erros</h3>
          <div className="mt-4 rounded-2xl border border-amber-300/40 bg-amber-300/10 p-4">
            <p className="text-[13px] font-bold uppercase tracking-widest text-amber-300">Frente do cartão</p>
            <p className="mt-2 text-base font-semibold leading-7">Quais são os direitos sociais do art. 6º?</p>
            <p className="mt-3 border-t border-amber-300/30 pt-3 text-sm leading-6 text-violet-100/80">Verso: educação, saúde, alimentação, trabalho, moradia, transporte, lazer, segurança…</p>
          </div>
          <p className="mt-4 text-sm leading-6 text-violet-100/70">Errou, vira cartão e volta em 1, 3, 7 e 15 dias até sair da fila.</p>
        </article>
      </div>
    </section>

    {/* disciplinas */}
    <section className="mx-auto w-full max-w-6xl px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-[28px] font-extrabold tracking-tight sm:text-4xl">Sem matéria padrão: você cadastra as suas</h2>
      <p className="landing-revela mt-3 max-w-2xl text-base leading-7 text-violet-100/75 sm:text-lg">O cronograma nasce só das matérias que você cadastrar — nada vem presumido.</p>
      <div className="landing-revela mt-9 grid grid-cols-1 gap-4 min-[480px]:grid-cols-2 lg:grid-cols-4">
        {DISCIPLINAS.map(([nome, foco]) =>
          <div key={nome} className="min-w-0 rounded-[1.4rem] border border-white/10 bg-white/[.04] p-6 transition hover:border-amber-300/50 hover:bg-violet-500/10">
            <h3 className="break-words text-lg font-bold leading-snug">{nome}</h3>
            <p className="mt-3 text-base leading-6 text-violet-100/80">{foco}</p>
          </div>)}
      </div>
    </section>

    {/* rota */}
    <section id="como-funciona" className="mx-auto w-full max-w-6xl scroll-mt-6 px-4 pb-16 sm:px-6">
      <h2 className="landing-revela text-[28px] font-extrabold tracking-tight sm:text-4xl">Como funciona</h2>
      <p className="landing-revela mt-3 max-w-2xl text-base leading-7 text-violet-100/75 sm:text-lg">Role a página e veja o caminho: do seu edital à reta final, um passo de cada vez.</p>
      <RotaScroll passos={ROTA} />
    </section>

    {/* módulos + score */}
    <section className="mx-auto grid w-full max-w-6xl items-stretch gap-5 px-4 pb-14 sm:px-6 lg:grid-cols-2">
      <div className="landing-revela flex h-full flex-col rounded-[1.6rem] border border-white/10 bg-white/[.04] p-6 sm:p-7">
        <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Módulos incluídos</h2>
        <div className="mt-6 flex flex-1 flex-col gap-5">
          {MODULOS.map(([titulo, texto, Icon]) =>
            <div key={titulo} className="flex gap-4">
              <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl bg-violet-600/25 text-violet-300"><Icon size={22} strokeWidth={1.75} /></span>
              <div className="min-w-0">
                <h3 className="text-lg font-bold leading-snug">{titulo}</h3>
                <p className="mt-1 text-base leading-6 text-violet-100/75">{texto}</p>
              </div>
            </div>)}
        </div>
        <p className="mt-6 border-t border-white/10 pt-4 text-base leading-6 text-violet-100/75">IA e áudio pedem conta grátis.</p>
      </div>
      <div className="landing-revela flex h-full flex-col rounded-[1.6rem] border border-amber-300/30 bg-gradient-to-br from-violet-600/25 to-fuchsia-600/10 p-6 sm:p-7">
        <h2 className="text-2xl font-extrabold tracking-tight sm:text-3xl">Pontuação que você entende</h2>
        <p className="mt-3 text-base leading-7 text-violet-100/85 sm:text-lg">Nota de 0 a 100 por tópico, com o motivo à vista — sem caixa-preta.</p>
        <ul className="mt-5 flex-1 divide-y divide-white/[.08] text-base">
          {[["Desempenho", "60 pts"], ["Prática", "15 pts"], ["Revisão em dia", "10 pts"], ["Recência", "15 pts"]].map(([a, b]) =>
            <li key={a} className="flex items-baseline justify-between py-3.5"><span className="font-semibold">{a}</span><b className="text-lg text-amber-300">{b}</b></li>)}
        </ul>
        <div className="mt-6 flex items-center gap-4 rounded-2xl bg-black/25 p-4">
          <img src="/icon.svg" alt="" aria-hidden width={56} height={56} className="h-14 w-14 shrink-0 rounded-2xl ring-1 ring-amber-300/50" />
          <p className="text-base leading-6"><b>Pronto para começar do seu edital?</b><br /><span className="text-violet-100/75">Conta nova zerada, no seu ritmo.</span></p>
        </div>
        {!logado && <button aria-haspopup="dialog" onClick={onCriar} className="mt-5 inline-flex min-h-[56px] items-center justify-center gap-2 rounded-2xl bg-gradient-to-r from-violet-600 to-fuchsia-500 px-7 text-base font-bold text-white transition hover:brightness-110">Criar conta grátis <ArrowRight size={18} /></button>}
      </div>
    </section>
    </main>

    <footer className="border-t border-white/10">
      <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-6 text-base text-violet-100/80 sm:px-6">
        <span className="flex items-center gap-3">
          <img src="/icon.svg" alt="" aria-hidden width={44} height={44} className="h-11 w-11 shrink-0 rounded-xl ring-1 ring-amber-300/40" />
          <span><b className="text-lg text-white">Edital<span className="text-amber-300">ize</span></b> · para qualquer concurso<br />
          <a href="mailto:jonathansantiagodev@gmail.com" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Desenvolvido por jonathansantiagodev</a></span>
        </span>
        <span className="flex flex-wrap items-center gap-x-2">
          <a href="/termos" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Termos de uso</a><span aria-hidden>·</span>
          <a href="/privacidade" className="inline-flex min-h-[44px] items-center font-semibold text-violet-200 underline-offset-4 hover:underline">Privacidade</a>
        </span>
        <span className="flex flex-wrap gap-2.5">
          {logado
            ? null
            : <>
              <button aria-haspopup="dialog" onClick={onEntrar} className="inline-flex h-12 items-center rounded-2xl border border-white/25 px-5 text-base font-semibold text-white transition hover:bg-white/10">Entrar</button>
              <button onClick={onVisitante} className="inline-flex h-12 items-center rounded-2xl border border-white/25 px-5 text-base font-semibold text-white transition hover:bg-white/10">Continuar como visitante</button>
            </>}
        </span>
      </div>
    </footer>
  </div>;
}
