"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";

// Tour guiado do BancoIQ (botão "?"): passo a passo destacando a parte
// real da tela, com Voltar/Próximo, Pular tour e progresso. Textos
// próprios, escritos para as funções que existem aqui.

type Passo = { tela?: string; alvo?: string; titulo: string; texto: string };

const PASSOS: Passo[] = [
  { tela: "painel", titulo: "Bem-vindo ao Editalize",
    texto: "Onde fica cada coisa, em passos curtos. Pule quando quiser; refaça pelo botão de interrogação no topo." },
  { tela: "painel", alvo: '[data-tour="nav-painel"]', titulo: "Hoje: seu rumo do dia",
    texto: "Matéria principal, manutenção, Português e quanto falta para fechar o dia, conforme o seu cronograma." },
  { tela: "painel", alvo: '[data-tour="busca-topo"], [aria-label="Busca global"]', titulo: "Busca no topo",
    texto: "Este campo pesquisa em tudo: lei seca, questões, grifos, mapas e tópicos. No computador, o atalho Ctrl+K abre a mesma busca de qualquer tela." },
  { tela: "topicos", alvo: '[data-tour="nav-topicos"]', titulo: "Disciplinas e tópicos",
    texto: "Aqui ficam as matérias do edital com a sua pontuação em cada tópico. Toque num tópico para ver lei, questões, erros e mapas dele num lugar só." },
  { tela: "resolver", alvo: '[data-tour="nav-resolver"]', titulo: "Questões",
    texto: "Monte a sessão do seu jeito: disciplina, quantidade, só erros ou só não respondidas, com gabarito comentado e fundamento na lei." },
  { tela: "provas", alvo: '[data-tour="nav-provas"], [data-tour="menu-mais"]', titulo: "Provas anteriores",
    texto: "Provas oficiais anteriores para importar e resolver com o selo de origem. Filtre por banca, nível médio ou superior, ano e órgão. No celular, ela fica dentro do menu Mais." },
  { tela: "flashcards", alvo: '[data-tour="nav-flashcards"], [data-tour="menu-mais"]', titulo: "Flashcards",
    texto: "Cartões de memória frente e verso para prazo seco e letra de lei. Você cria os seus ou transforma um trecho grifado da lei em cartão." },
  { tela: "revisoes", alvo: '[data-tour="nav-revisoes"], [data-tour="menu-mais"]', titulo: "Revisões",
    texto: "O que você erra volta aqui na revisão espaçada: 1, 3, 7 e 15 dias. Revisão vencida aparece com aviso no menu." },
  { tela: "acervo", alvo: '[data-tour="nav-acervo"]', titulo: "Acervo e lei seca",
    texto: "Sua lei seca com busca por artigo e inciso, marcador de cores, comentários e mapas mentais, tudo sincronizado com a sua conta." },
  { tela: "simulado", alvo: '[data-tour="nav-simulado"], [data-tour="menu-mais"]', titulo: "Simulados",
    texto: "No formato do seu concurso, sem gabarito durante a prova e com correção comentada no fim." },
  { tela: "painel", alvo: ".cronometro-circulo", titulo: "Bolinha do cronômetro",
    texto: "A bolinha comanda a sua sessão de estudo em blocos de estudo e descanso. Toque para abrir, arraste para mover e jogue para ela quicar na tela." },
  { tela: "painel", alvo: '[data-tour="tutorial"]', titulo: "Pronto para estudar",
    texto: "Se esquecer onde fica algo, toque neste botão de interrogação e o tour começa de novo. Bons estudos!" },
];

type Retangulo = { top: number; left: number; width: number; height: number };

function acharAlvo(seletor?: string): Retangulo | null {
  if (!seletor) return null;
  // Entre duplicatas responsivas (sidebar x menu inferior), vale a de
  // maior área visível na tela — nunca uma cortada/fora da janela.
  let melhor: Retangulo | null = null; let maiorArea = 0;
  for (const el of Array.from(document.querySelectorAll(seletor))) {
    const r = el.getBoundingClientRect();
    const visivelW = Math.min(r.right, window.innerWidth) - Math.max(r.left, 0);
    const visivelH = Math.min(r.bottom, window.innerHeight) - Math.max(r.top, 0);
    if (visivelW > 4 && visivelH > 4 && visivelW * visivelH > maiorArea) {
      maiorArea = visivelW * visivelH;
      melhor = { top: Math.max(0, r.top), left: Math.max(0, r.left),
        width: Math.min(r.width, window.innerWidth - Math.max(0, r.left)),
        height: Math.min(r.height, window.innerHeight - Math.max(0, r.top)) };
    }
  }
  return melhor;
}

export default function TourGuiado({ aberto, fechar, irPara }: {
  aberto: boolean; fechar: () => void; irPara: (tela: string) => void;
}) {
  const [passo, setPasso] = useState(0);
  const telaAnteriorRef = useRef<string | null>(null);
  const irParaRef = useRef(irPara); irParaRef.current = irPara;
  // Ao fechar (pular/concluir/Esc), volta para a tela de onde o tour saiu.
  const fecharRestaurando = useCallback(() => {
    const anterior = telaAnteriorRef.current;
    telaAnteriorRef.current = null;
    fechar();
    if (anterior) irParaRef.current(anterior);
  }, [fechar]);
  const [ret, setRet] = useState<Retangulo | null>(null);
  const [alturaCartao, setAlturaCartao] = useState(240);
  const cartaoRef = useRef<HTMLDivElement>(null);

  // Medir nunca rola a página (rolar no scroll virava loop e o
  // destaque atrasava); a rolagem até o alvo é uma vez por passo.
  const medir = useCallback(() => {
    setRet(acharAlvo(PASSOS[passo]?.alvo));
    const h = cartaoRef.current?.offsetHeight;
    if (h) setAlturaCartao(h);
  }, [passo]);

  useEffect(() => { if (aberto) { setPasso(0);
    try { const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
      const dono = localStorage.getItem("bancoiq_token") && u?.id ? `user:${u.id}`
        : `aluno:${localStorage.getItem("bancoiq_aluno") || "visitante"}`;
      telaAnteriorRef.current = localStorage.getItem(`bancoiq_ultima_tela_${dono}`); } catch {}
  } }, [aberto]);

  useEffect(() => {
    if (!aberto) return;
    const p = PASSOS[passo];
    if (p?.tela) irPara(p.tela);
    const rolar = window.setTimeout(() => {
      if (p?.alvo) {
        const el = Array.from(document.querySelectorAll(p.alvo))
          .find(e => { const r = e.getBoundingClientRect();
            return r.width > 4 && r.height > 4 && (r.top < 0 || r.bottom > window.innerHeight); });
        el?.scrollIntoView({ block: "center", behavior: "smooth" });
      }
    }, 180);
    const t = window.setTimeout(medir, 220);
    const t2 = window.setTimeout(medir, 620);
    const t3 = window.setTimeout(medir, 1100);
    window.addEventListener("resize", medir);
    window.addEventListener("scroll", medir, true);
    return () => { window.clearTimeout(rolar); window.clearTimeout(t);
      window.clearTimeout(t2); window.clearTimeout(t3);
      window.removeEventListener("resize", medir);
      window.removeEventListener("scroll", medir, true); };
  }, [aberto, passo, irPara, medir]);

  useEffect(() => {
    if (!aberto) return;
    cartaoRef.current?.querySelector<HTMLElement>("[data-tour-proximo]")?.focus();
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape") fecharRestaurando();
      else if (e.key === "ArrowRight") setPasso(p => Math.min(p + 1, PASSOS.length - 1));
      else if (e.key === "ArrowLeft") setPasso(p => Math.max(p - 1, 0));
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [aberto, passo, fecharRestaurando]);

  if (!aberto) return null;
  const atual = PASSOS[passo];
  const ultimo = passo === PASSOS.length - 1;
  const larguraCartao = Math.min(360, window.innerWidth - 24);
  // Cartão medido de verdade: tenta abaixo, acima, à direita e à
  // esquerda do destaque; só usa um lado onde ele cabe inteiro sem
  // cobrir o alvo. Sem lado livre, fica no lado com mais espaço,
  // preso dentro da janela (nunca cortado).
  let estiloCartao: React.CSSProperties;
  if (ret) {
    const M = 14, W = window.innerWidth, H = window.innerHeight;
    const alt = Math.min(alturaCartao, H - 24);
    const clampX = (x: number) => Math.max(12, Math.min(x, W - larguraCartao - 12));
    const clampY = (y: number) => Math.max(12, Math.min(y, H - alt - 12));
    const candidatos = [
      { left: clampX(ret.left), top: ret.top + ret.height + M,
        cabe: ret.top + ret.height + M + alt <= H - 12 },
      { left: clampX(ret.left), top: ret.top - M - alt,
        cabe: ret.top - M - alt >= 12 },
      { left: ret.left + ret.width + M, top: clampY(ret.top),
        cabe: ret.left + ret.width + M + larguraCartao <= W - 12 },
      { left: ret.left - M - larguraCartao, top: clampY(ret.top),
        cabe: ret.left - M - larguraCartao >= 12 },
    ];
    const escolhido = candidatos.find(c => c.cabe) || (() => {
      const espacos = [H - (ret.top + ret.height), ret.top,
        W - (ret.left + ret.width), ret.left];
      const i = espacos.indexOf(Math.max(...espacos));
      const c = candidatos[i];
      return { left: clampX(c.left), top: clampY(c.top), cabe: false };
    })();
    estiloCartao = { width: larguraCartao, left: escolhido.left, top: escolhido.top };
  } else {
    estiloCartao = { width: larguraCartao, left: "50%", top: "50%",
      transform: "translate(-50%,-50%)" };
  }

  return (
    <div className="fixed inset-0 z-[90]" role="dialog" aria-modal="true"
      aria-label={`Tour guiado, passo ${passo + 1} de ${PASSOS.length}: ${atual.titulo}`}>
      {ret ? (
        <div aria-hidden className="pointer-events-none fixed rounded-2xl ring-[3px] ring-violet-400 transition-all duration-300"
          style={{ top: ret.top - 6, left: ret.left - 6, width: ret.width + 12, height: ret.height + 12,
            boxShadow: "0 0 0 9999px rgba(10,6,24,0.72)" }} />
      ) : (
        <div aria-hidden className="fixed inset-0" style={{ background: "rgba(10,6,24,0.72)" }} />
      )}
      <div ref={cartaoRef} className="fixed max-h-[calc(100dvh-24px)] overflow-y-auto rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xl transition-all duration-300 dark:bg-[#1b1433] sm:p-5"
        style={estiloCartao}>
        <div className="flex items-start justify-between gap-3">
          <div className="pt-3.5 text-[11px] font-extrabold uppercase tracking-[0.12em] text-violet-600 dark:text-violet-300">
            Tour · passo {passo + 1} de {PASSOS.length}
          </div>
          <button type="button" onClick={fecharRestaurando} aria-label="Fechar tour"
            className="-mr-2 grid h-11 w-11 shrink-0 place-items-center rounded-full text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 dark:text-slate-300 dark:hover:bg-white/10">
            <X size={18} strokeWidth={1.8} aria-hidden />
          </button>
        </div>
        <div aria-live="polite" aria-atomic="true">
        <h2 className="mt-1 text-[18px] font-extrabold leading-snug text-slate-900 dark:text-white">{atual.titulo}</h2>
        <p className="mt-1.5 text-sm leading-6 text-slate-600 dark:text-slate-300">{atual.texto}</p>
        </div>
        <div className="mt-4 flex gap-1.5" aria-hidden>
          {PASSOS.map((_, i) => (
            <span key={i} className={`h-1 flex-1 rounded-full transition-colors ${i <= passo ? "bg-violet-600" : "bg-slate-200 dark:bg-white/15"}`} />
          ))}
        </div>
        {/* 360px: cartão 336 - respiro 32 = 304 úteis; botões compactos
            no celular (~260 no total) p/ caber sem cortar nem quebrar */}
        <div className="mt-4 flex flex-nowrap items-center gap-1 sm:gap-2">
          <button type="button" onClick={fecharRestaurando}
            className="tour-pular inline-flex min-h-[44px] shrink-0 items-center whitespace-nowrap rounded-xl px-2 py-2.5 text-[13px] font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-800 dark:text-slate-300 dark:hover:bg-white/10 sm:px-3 sm:text-sm">
            Pular tour
          </button>
          <span className="min-w-1 flex-1" />
          <button type="button" onClick={() => setPasso(p => Math.max(p - 1, 0))} disabled={passo === 0}
            className="inline-flex min-h-[44px] shrink-0 items-center gap-0.5 whitespace-nowrap rounded-xl border border-slate-200 px-2 py-2.5 text-[13px] font-bold text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-100 disabled:text-slate-500 disabled:opacity-70 dark:border-white/15 dark:text-slate-200 dark:hover:bg-white/10 sm:gap-1 sm:px-4 sm:text-sm">
            <ChevronLeft size={16} strokeWidth={1.8} aria-hidden className="shrink-0" /> Voltar
          </button>
          <button type="button" data-tour-proximo
            onClick={() => ultimo ? fecharRestaurando() : setPasso(p => p + 1)}
            className="inline-flex min-h-[44px] shrink-0 items-center gap-0.5 whitespace-nowrap rounded-xl bg-violet-600 px-3 py-2.5 text-[13px] font-bold text-white shadow-lg shadow-violet-900/30 transition hover:bg-violet-700 sm:gap-1 sm:px-5 sm:text-sm">
            {ultimo ? "Concluir" : "Próximo"} {!ultimo && <ChevronRight size={16} strokeWidth={1.8} aria-hidden />}
          </button>
        </div>
      </div>
    </div>
  );
}
