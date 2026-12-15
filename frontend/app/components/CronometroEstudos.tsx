"use client";
// Cronômetro de estudos flutuante e redondo: anel de progresso ao redor do
// tempo, cores por fase (estudo azul, pausa verde, reta final âmbar),
// clique curto abre o painel, segurar ~1s arrasta para qualquer lugar
// (posição salva). Estado por timestamps: recarregar não perde tempo.
import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Pause, X, SkipForward, Square, Coffee, BookOpen, Flag, CheckCircle2, Timer } from "lucide-react";
import {
  FASES, META_MS, avancar, concluido, duracaoFase, estadoValido, estudadoMs,
  faltandoMs, fmtHoras, fmtRelogio, novoCronometro, pausar, pularPausa,
  restanteMs, retomar, type EstadoCronometro, type FaseTipo,
} from "../lib/cronometro";

const CHAVE = "bancoiq_cronometro_estudos";
const CHAVE_POS = "bancoiq_cronometro_pos";
const TAM = 84;          // diâmetro do círculo (compacto, não cobre a tela)
const SEGURAR_MS = 900;  // toque longo para arrastar

const CORES: Record<FaseTipo | "fim" | "parado", { anel: string; texto: string; fundo: string }> = {
  estudo:      { anel: "#3b82f6", texto: "text-blue-700",    fundo: "bg-blue-600" },
  pausa:       { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  "reta-final":{ anel: "#f59e0b", texto: "text-amber-700",   fundo: "bg-amber-500" },
  fim:         { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  parado:      { anel: "#94a3b8", texto: "text-slate-600",   fundo: "bg-slate-500" },
};

function bip(tipo: FaseTipo | "fim") {
  try {
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext;
    if (Ctx) {
      const ctx = new Ctx();
      const notas = tipo === "pausa" ? [660, 880] : tipo === "fim" ? [880, 880, 1320] : [880, 660];
      notas.forEach((f, i) => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.type = "sine"; o.frequency.value = f;
        const t = ctx.currentTime + i * 0.28;
        g.gain.setValueAtTime(0.12, t);
        g.gain.exponentialRampToValueAtTime(0.001, t + 0.24);
        o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + 0.26);
      });
      window.setTimeout(() => ctx.close(), 1600);
    }
  } catch {}
  try { navigator.vibrate?.(tipo === "fim" ? [200, 100, 200] : [150, 80, 150]); } catch {}
}

export default function CronometroEstudos({ silencioso = false }: { silencioso?: boolean }) {
  const [estado, setEstado] = useState<EstadoCronometro | null>(null);
  const [agora, setAgora] = useState(() => Date.now());
  const [painel, setPainel] = useState(false);
  const [aviso, setAviso] = useState("");
  const [arrastando, setArrastando] = useState(false);
  const [posSalva, setPosSalva] = useState<{x:number;y:number}|null>(null);
  const estadoRef = useRef<EstadoCronometro | null>(null);
  const silenciosoRef = useRef(silencioso);
  silenciosoRef.current = silencioso;
  const gesto = useRef<{ x0: number; y0: number; dx: number; dy: number;
    timer: number | null; arrastou: boolean; moveu: boolean } | null>(null);

  const salvar = useCallback((e: EstadoCronometro | null) => {
    estadoRef.current = e; setEstado(e);
    try {
      if (e) localStorage.setItem(CHAVE, JSON.stringify(e));
      else localStorage.removeItem(CHAVE);
    } catch {}
  }, []);

  // Carrega o estado salvo e atravessa fases que venceram com a aba fechada.
  useEffect(() => {
    try {
      const bruto = JSON.parse(localStorage.getItem(CHAVE) || "null");
      if (estadoValido(bruto)) {
        const { estado: atual, entrouEm } = avancar(bruto, Date.now());
        salvar(atual);
        if (entrouEm.length && !concluido(atual)) {
          setAviso(`Você voltou na fase: ${FASES[atual.faseIdx].rotulo}.`);
        } else if (entrouEm.length || (concluido(atual) && bruto.faseIdx < FASES.length)) {
          setAviso("Sessão de 3h concluída enquanto você estava fora. 🎉");
        }
      }
    } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_POS) || "null");
      if (p && typeof p.x === "number" && typeof p.y === "number") setPosSalva(p); } catch {}
  }, [salvar]);

  // Tick: atualiza o relógio e dispara a transição de fase com aviso.
  useEffect(() => {
    const t = window.setInterval(() => {
      const n = Date.now(); setAgora(n);
      const e = estadoRef.current;
      if (!e || !e.rodando || concluido(e)) return;
      const { estado: novo, entrouEm } = avancar(e, n);
      if (novo !== e) {
        salvar(novo);
        const tipo: FaseTipo | "fim" = concluido(novo) ? "fim" : FASES[novo.faseIdx].tipo;
        if (!silenciosoRef.current && !document.hidden) bip(tipo);
        setAviso(concluido(novo)
          ? "3h de estudo líquido fechadas. Missão cumprida! 🎉"
          : tipo === "pausa" ? "Bloco fechado. Pausa de 10min — levanta, água, longe da tela."
          : tipo === "reta-final" ? "Reta final: 30min e você fecha as 3h."
          : "Pausa acabou. Bora pro próximo bloco.");
        window.setTimeout(() => setAviso(""), 12000);
      }
    }, 500);
    return () => window.clearInterval(t);
  }, [salvar]);

  const posPadrao = () => ({
    x: Math.max(8, window.innerWidth - TAM - 16),
    y: Math.max(8, window.innerHeight - TAM - 96), // acima do menu inferior
  });
  const pos = posSalva ?? estado?.pos ?? (typeof window !== "undefined" ? posPadrao() : { x: 16, y: 16 });
  const posClamp = {
    x: Math.min(Math.max(4, pos.x), Math.max(4, (typeof window !== "undefined" ? window.innerWidth : 400) - TAM - 4)),
    y: Math.min(Math.max(4, pos.y), Math.max(4, (typeof window !== "undefined" ? window.innerHeight : 700) - TAM - 4)),
  };

  // ---- gesto: clique curto = painel; segurar ~1s = arrastar
  const aoPressionar = (ev: React.PointerEvent) => {
    try { (ev.target as HTMLElement).setPointerCapture?.(ev.pointerId); } catch {}
    const g = { x0: ev.clientX, y0: ev.clientY, dx: ev.clientX - posClamp.x,
                dy: ev.clientY - posClamp.y, timer: null as number | null,
                arrastou: false, moveu: false };
    g.timer = window.setTimeout(() => {
      g.arrastou = true; setArrastando(true);
      try { navigator.vibrate?.(40); } catch {}
    }, SEGURAR_MS);
    gesto.current = g;
  };
  const aoMover = (ev: React.PointerEvent) => {
    const g = gesto.current; if (!g) return;
    if (Math.abs(ev.clientX - g.x0) + Math.abs(ev.clientY - g.y0) > 10) g.moveu = true;
    if (!g.arrastou) return;
    const novaPos = {
      x: Math.min(Math.max(4, ev.clientX - g.dx), window.innerWidth - TAM - 4),
      y: Math.min(Math.max(4, ev.clientY - g.dy), window.innerHeight - TAM - 4),
    };
    setPosSalva(novaPos);
  };
  const aoSoltar = () => {
    const g = gesto.current; gesto.current = null;
    if (!g) return;
    if (g.timer) window.clearTimeout(g.timer);
    if (g.arrastou) {
      setArrastando(false);
      setPosSalva(p => { try { if (p) localStorage.setItem(CHAVE_POS, JSON.stringify(p)); } catch {} return p; });
      return;
    }
    if (!g.moveu) setPainel(p => !p); // clique curto
  };

  const iniciar = () => { salvar(novoCronometro(Date.now(), posClamp)); setAviso(""); };
  const encerrar = () => { salvar(null); setPainel(false); setAviso(""); };

  // ---- valores exibidos
  const semSessao = !estado;
  const fim = !!estado && concluido(estado) && estado.estudadoBaseMs > 0;
  const fase = estado && !concluido(estado) ? FASES[estado.faseIdx] : null;
  const restante = estado ? restanteMs(estado, agora) : 0;
  const estudado = estado ? estudadoMs(estado, agora) : 0;
  const faltando = estado ? faltandoMs(estado, agora) : META_MS;
  const cor = CORES[fim ? "fim" : !fase ? "parado" : estado && !estado.rodando ? "parado" : fase.tipo];
  const fracaoFase = fase ? 1 - restante / duracaoFase(estado!.faseIdx) : fim ? 1 : 0;
  const fracaoMeta = estudado / META_MS;

  // anel de progresso (SVG)
  const R = 36, CIRC = 2 * Math.PI * R;
  const icone = fim ? <CheckCircle2 size={18}/> : fase?.tipo === "pausa" ? <Coffee size={18}/>
    : fase?.tipo === "reta-final" ? <Flag size={18}/> : fase ? <BookOpen size={18}/> : <Timer size={18}/>;

  const painelPos = {
    left: Math.min(Math.max(8, posClamp.x + TAM / 2 - 160), Math.max(8, (typeof window !== "undefined" ? window.innerWidth : 400) - 328)),
    top: posClamp.y > (typeof window !== "undefined" ? window.innerHeight : 700) / 2
      ? undefined : posClamp.y + TAM + 10,
    bottom: posClamp.y > (typeof window !== "undefined" ? window.innerHeight : 700) / 2
      ? (typeof window !== "undefined" ? window.innerHeight : 700) - posClamp.y + 10 : undefined,
  } as React.CSSProperties;

  return <>
    {/* círculo flutuante */}
    <button type="button" aria-label={fase
        ? `Cronômetro de estudos: ${fase.rotulo}, faltam ${fmtRelogio(restante)} do bloco e ${fmtHoras(faltando)} de estudo. Toque para detalhes, segure para arrastar.`
        : "Cronômetro de estudos de 3 horas. Toque para abrir, segure para arrastar."}
      onPointerDown={aoPressionar} onPointerMove={aoMover}
      onPointerUp={aoSoltar} onPointerCancel={aoSoltar}
      onContextMenu={e => e.preventDefault()}
      className={`fixed z-40 select-none rounded-full bg-white shadow-[0_10px_30px_rgba(15,23,42,0.35)] ring-1 ring-slate-200 transition-transform ${arrastando ? "scale-110 cursor-grabbing" : "cursor-pointer"}`}
      style={{ left: posClamp.x, top: posClamp.y, width: TAM, height: TAM, touchAction: "none" }}>
      <svg viewBox="0 0 84 84" className="absolute inset-0 h-full w-full -rotate-90">
        <circle cx="42" cy="42" r={R} fill="none" strokeWidth="6" className="stroke-slate-200"/>
        <circle cx="42" cy="42" r={R} fill="none" stroke={cor.anel} strokeWidth="6"
          strokeLinecap="round" strokeDasharray={CIRC}
          strokeDashoffset={CIRC * (1 - Math.min(1, Math.max(0, fracaoFase)))}
          style={{ transition: "stroke-dashoffset .5s linear, stroke .3s" }}/>
      </svg>
      <span className="absolute inset-0 flex flex-col items-center justify-center gap-0.5 px-1 text-center">
        <span className={cor.texto}>{icone}</span>
        <span className="font-mono text-[15px] font-bold leading-none text-slate-900">
          {fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h"}
        </span>
        <span className="text-[9px] font-semibold uppercase tracking-wide text-slate-500">
          {fim ? "fechado" : fase ? (estado!.rodando ? fase.tipo === "pausa" ? "pausa" : fase.tipo === "reta-final" ? "reta final" : "estudo" : "pausado") : "estudar"}
        </span>
      </span>
      {aviso && <span className="absolute -right-1 -top-1 h-3.5 w-3.5 animate-ping rounded-full bg-amber-400"/>}
    </button>

    {/* aviso de transição */}
    {aviso && !painel && (
      <div role="status" className="fixed z-40 w-64 rounded-2xl bg-slate-900 px-4 py-3 text-sm font-medium leading-5 text-white shadow-xl"
        style={{ left: painelPos.left, top: painelPos.top, bottom: painelPos.bottom }}>
        {aviso}
      </div>
    )}

    {/* painel ao clicar */}
    {painel && (
      <div role="dialog" aria-label="Cronômetro de estudos"
        className="fixed z-40 w-80 max-w-[calc(100vw-16px)] rounded-3xl bg-white p-5 shadow-[0_20px_50px_rgba(15,23,42,0.35)] ring-1 ring-slate-200"
        style={painelPos}>
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Cronômetro de estudos</div>
            <div className="mt-0.5 font-bold text-slate-900">
              {fim ? "Sessão concluída 🎉" : fase ? fase.rotulo : "Meta: 3h de estudo líquido"}
            </div>
          </div>
          <button aria-label="Fechar painel" onClick={() => setPainel(false)}
            className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-slate-500 hover:bg-slate-100"><X size={17}/></button>
        </div>

        {semSessao && !fim ? <>
          <p className="mt-3 text-sm leading-6 text-slate-600">
            Blocos de <b>50min</b> com <b>2 pausas de 10min</b> e uma reta final de 30min:
            50 + 10 + 50 + 10 + 50 + 30 = <b>3h de estudo líquido</b> (3h20 de relógio).
          </p>
          <button onClick={iniciar}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-blue-600 py-3 text-sm font-semibold text-white hover:bg-blue-700">
            <Play size={17}/> Iniciar sessão de 3h
          </button>
          <p className="mt-3 text-xs leading-5 text-slate-500">
            O círculo fica flutuante em todas as telas. Segure ~1s para arrastar; toque para ver quanto falta.
          </p>
        </> : <>
          <div className="mt-3 flex items-end justify-between">
            <div>
              <div className="text-xs text-slate-500">{fim ? "Estudo líquido" : "Falta neste bloco"}</div>
              <div className={`font-mono text-4xl font-bold leading-none ${cor.texto}`}>
                {fim ? "3h00" : fmtRelogio(restante)}
              </div>
            </div>
            <div className="text-right text-sm leading-6 text-slate-600">
              <div>Feito: <b className="text-slate-900">{fmtHoras(estudado)}</b></div>
              <div>Faltando: <b className="text-slate-900">{fmtHoras(faltando)}</b></div>
            </div>
          </div>
          <div className="mt-3 h-2.5 overflow-hidden rounded-full bg-slate-100" aria-hidden>
            <div className={`h-full rounded-full ${cor.fundo} transition-all duration-500`}
              style={{ width: `${Math.round(fracaoMeta * 100)}%` }}/>
          </div>
          <div className="mt-1.5 flex justify-between text-[11px] font-medium text-slate-500">
            <span>{Math.round(fracaoMeta * 100)}% da meta</span>
            <span>50 + 10 + 50 + 10 + 50 + 30 final</span>
          </div>
          {aviso && <p role="status" className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-sm font-medium text-amber-900">{aviso}</p>}
          {!fim && estado && (
            <div className="mt-4 grid grid-cols-2 gap-2">
              {estado.rodando
                ? <button onClick={() => salvar(pausar(estado, Date.now()))}
                    className="flex items-center justify-center gap-2 rounded-2xl border border-slate-200 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">
                    <Pause size={16}/> Pausar</button>
                : <button onClick={() => salvar(retomar(estado, Date.now()))}
                    className="flex items-center justify-center gap-2 rounded-2xl bg-blue-600 py-2.5 text-sm font-semibold text-white hover:bg-blue-700">
                    <Play size={16}/> Retomar</button>}
              {fase?.tipo === "pausa"
                ? <button onClick={() => salvar(pularPausa(estado, Date.now()))}
                    className="flex items-center justify-center gap-2 rounded-2xl bg-emerald-600 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700">
                    <SkipForward size={16}/> Pular pausa</button>
                : <button onClick={encerrar}
                    className="flex items-center justify-center gap-2 rounded-2xl border border-red-200 py-2.5 text-sm font-semibold text-red-700 hover:bg-red-50">
                    <Square size={15}/> Encerrar</button>}
            </div>
          )}
          {fase?.tipo === "pausa" && (
            <button onClick={encerrar}
              className="mt-2 flex w-full items-center justify-center gap-2 rounded-2xl border border-red-200 py-2.5 text-sm font-semibold text-red-700 hover:bg-red-50">
              <Square size={15}/> Encerrar sessão
            </button>
          )}
          {fim && (
            <button onClick={iniciar}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 py-3 text-sm font-semibold text-white hover:bg-emerald-700">
              <Play size={17}/> Nova sessão de 3h
            </button>
          )}
          <p className="mt-3 text-xs leading-5 text-slate-500">
            Segure o círculo ~1s para arrastar. Recarregar a página não perde o tempo.
          </p>
        </>}
      </div>
    )}
  </>;
}
