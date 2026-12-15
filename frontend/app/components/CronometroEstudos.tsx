"use client";
// Cronômetro de estudos flutuante e redondo: anel de progresso ao redor do
// tempo, cores por fase (estudo azul, pausa verde, reta final âmbar),
// clique curto abre o painel; arrastar move na hora e, ao soltar com
// força, a bolinha segue com inércia quicando nas bordas até parar
// (posição final salva). Estado por timestamps: recarregar não perde tempo.
import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Pause, X, SkipForward, Square, Coffee, BookOpen, Flag, CheckCircle2, Timer, Volume2, VolumeX, Pencil, ListChecks, RotateCcw } from "lucide-react";
import {
  FASES, FRASES_TRANSICAO, META_MS, avancar, concluido, duracaoFase, editarEstudado,
  editarRestanteBloco, estadoValido, estudadoMs, faltandoMs, fmtHoras, fmtRelogio,
  fraseAvisoAntecipado, novoCronometro, parseTempo, pausar, pularPausa,
  restanteMs, retomar, type EstadoCronometro, type FaseTipo,
} from "../lib/cronometro";
import { aquecerComandante, desbloquearComandante, falarTextoComandante, preCarregarLeitura } from "./Comandante";
import {
  VELOCIDADE_MIN_INERCIA, limitarPosicao, passoFisica, velocidadeDoArrasto,
  type Limites, type Ponto,
} from "../lib/bolinhaFisica";

const CHAVE = "bancoiq_cronometro_estudos";
const CHAVE_POS = "bancoiq_cronometro_pos";
const CHAVE_PREFS = "bancoiq_cronometro_alertas";

interface PrefsAlerta { som: boolean; voz: boolean; avisoMin: number } // avisoMin 0 = sem aviso antecipado
const PREFS_PADRAO: PrefsAlerta = { som: true, voz: true, avisoMin: 5 };
const TAM = 84;          // diâmetro no desktop
const TAM_MOBILE = 64;   // diâmetro real no celular (sem scale: arrasto 1:1)
const tamAtual = () => (typeof window !== "undefined" && window.innerWidth < 640 ? TAM_MOBILE : TAM);

const CORES: Record<FaseTipo | "fim" | "parado", { anel: string; texto: string; fundo: string }> = {
  estudo:      { anel: "#3b82f6", texto: "text-blue-700",    fundo: "bg-blue-600" },
  pausa:       { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  "reta-final":{ anel: "#f59e0b", texto: "text-amber-700",   fundo: "bg-amber-500" },
  fim:         { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  parado:      { anel: "#94a3b8", texto: "text-slate-600",   fundo: "bg-slate-500" },
};

// Alerta sonoro claro (não é bipe discreto): sequência de tons fortes,
// repetida, para o John ouvir mesmo longe da tela. O AudioContext é
// único e desbloqueado nos toques (iniciar/testar/editar), porque o
// navegador pode bloquear som sem gesto prévio do usuário.
let ctxAlerta: AudioContext | null = null;
function desbloquearSom() {
  try {
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext;
    if (!Ctx) return;
    if (!ctxAlerta) ctxAlerta = new Ctx();
    void ctxAlerta?.resume();
  } catch {}
  desbloquearComandante(); // elemento de áudio da voz, idem
}
function alertaSonoro(tipo: FaseTipo | "fim" | "aviso") {
  try {
    desbloquearSom();
    if (ctxAlerta) {
      const ctx = ctxAlerta;
      const notas = tipo === "pausa" ? [784, 988, 784, 988]
        : tipo === "fim" ? [880, 880, 1175, 1568, 1568]
        : tipo === "aviso" ? [988, 988, 988]
        : [988, 784, 988, 784];
      notas.forEach((f, i) => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.type = "triangle"; o.frequency.value = f;
        const t = ctx.currentTime + i * 0.32;
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.35, t + 0.03);
        g.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
        o.connect(g); g.connect(ctx.destination); o.start(t); o.stop(t + 0.32);
      });
    }
  } catch {}
  try { navigator.vibrate?.(tipo === "fim" ? [250, 100, 250, 100, 400] : [200, 90, 200, 90, 200]); } catch {}
}

export default function CronometroEstudos({ silencioso = false, disciplinaAtual = "", onQuestao, onRevisao }: {
  silencioso?: boolean; disciplinaAtual?: string;
  onQuestao?: () => void; onRevisao?: () => void;
}) {
  const [estado, setEstado] = useState<EstadoCronometro | null>(null);
  const [agora, setAgora] = useState(() => Date.now());
  const [painel, setPainel] = useState(false);
  const [fechandoPainel, setFechandoPainel] = useState(false);
  const fecharPainel = useCallback(() => {
    setFechandoPainel(true);
    window.setTimeout(() => { setPainel(false); setFechandoPainel(false); }, 200);
  }, []);
  const alternarPainel = useCallback(() => {
    setPainel(aberto => { if (aberto) { setFechandoPainel(true);
      window.setTimeout(() => { setPainel(false); setFechandoPainel(false); }, 200); return true; }
      return true; });
  }, []);
  const [aviso, setAviso] = useState("");
  const [arrastando, setArrastando] = useState(false);
  const [posViva, setPosViva] = useState<Ponto | null>(null);
  const [prefs, setPrefs] = useState<PrefsAlerta>(PREFS_PADRAO);
  const [editFalta, setEditFalta] = useState("");
  const [editEstudado, setEditEstudado] = useState("");
  const [erroEdicao, setErroEdicao] = useState("");
  const estadoRef = useRef<EstadoCronometro | null>(null);
  const silenciosoRef = useRef(silencioso);
  silenciosoRef.current = silencioso;
  const prefsRef = useRef(prefs);
  prefsRef.current = prefs;

  const mudarPrefs = useCallback((p: Partial<PrefsAlerta>) => {
    setPrefs(atual => {
      const novo = { ...atual, ...p };
      try { localStorage.setItem(CHAVE_PREFS, JSON.stringify(novo)); } catch {}
      return novo;
    });
  }, []);

  // Dispara som + voz do alerta (respeita simulado e os interruptores).
  const dispararAlerta = useCallback((tipo: FaseTipo | "fim" | "aviso", frase: string) => {
    if (silenciosoRef.current) return; // simulado: só aviso visual
    const p = prefsRef.current;
    if (p.som) alertaSonoro(tipo);
    else { try { navigator.vibrate?.([200, 90, 200]); } catch {} }
    if (p.voz) {
      // A voz entra logo depois do som, sem falar por cima dele.
      window.setTimeout(() => {
        if (silenciosoRef.current) return;
        falarTextoComandante(frase, {
          aoBloqueado: () => setAviso(`${frase} (o navegador bloqueou a voz: toque no cronômetro e em Testar alerta)`),
          aoFalhar: () => setAviso(`${frase} (voz indisponível agora: servidor sem responder)`),
        });
      }, p.som ? 1400 : 0);
    }
  }, []);
  const gesto = useRef<{ x0: number; y0: number; dx: number; dy: number;
    moveu: boolean; amostras: { x: number; y: number; t: number }[] } | null>(null);
  const inercia = useRef<number | null>(null);
  const posRef = useRef<Ponto | null>(null);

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
      if (p && typeof p.x === "number" && typeof p.y === "number") setPosViva(p); } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_PREFS) || "null");
      if (p) setPrefs({ som: p.som !== false, voz: p.voz !== false,
        avisoMin: [0, 1, 5, 10].includes(p.avisoMin) ? p.avisoMin : 5 }); } catch {}
  }, [salvar]);

  // Pré-busca as frases da voz da sessão ativa: no fim do bloco o
  // áudio já está pronto, sem esperar o servidor acordar/sintetizar.
  useEffect(() => {
    if (!estado || concluido(estado) || !prefs.voz) return;
    aquecerComandante();
    if (prefs.avisoMin > 0) preCarregarLeitura(fraseAvisoAntecipado(prefs.avisoMin));
    Object.values(FRASES_TRANSICAO).forEach(f => preCarregarLeitura(f));
  }, [estado?.faseIdx, prefs.voz, prefs.avisoMin]); // eslint-disable-line react-hooks/exhaustive-deps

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
        dispararAlerta(tipo, FRASES_TRANSICAO[tipo]);
        setAviso(concluido(novo)
          ? "3h de estudo líquido fechadas. Missão cumprida! 🎉"
          : tipo === "pausa" ? "Bloco fechado. Pausa de 10min — levanta, água, longe da tela."
          : tipo === "reta-final" ? "Reta final: 30min e você fecha as 3h."
          : "Pausa acabou. Bora pro próximo bloco.");
        window.setTimeout(() => setAviso(""), 15000);
        return;
      }
      // Aviso antecipado: X min antes do fim do bloco de estudo,
      // uma vez por bloco (chave salva no estado; editar o tempo limpa).
      const p = prefsRef.current;
      if (p.avisoMin > 0 && FASES[e.faseIdx].tipo !== "pausa") {
        const restante = restanteMs(e, n);
        const chave = `antes:${e.faseIdx}:${p.avisoMin}`;
        if (restante > 0 && restante <= p.avisoMin * 60 * 1000 && !(e.avisos || []).includes(chave)) {
          salvar({ ...e, avisos: [...(e.avisos || []), chave] });
          dispararAlerta("aviso", fraseAvisoAntecipado(p.avisoMin));
          setAviso(p.avisoMin === 1
            ? "Falta 1 minuto para o fim do bloco de estudo."
            : `Faltam ${p.avisoMin} minutos para o fim do bloco de estudo.`);
          window.setTimeout(() => setAviso(""), 15000);
        }
      }
    }, 500);
    return () => window.clearInterval(t);
  }, [salvar, dispararAlerta]);

  const limites = useCallback((): Limites => {
    const w = typeof window !== "undefined" ? window.innerWidth : 400;
    const h = typeof window !== "undefined" ? window.innerHeight : 700;
    // reserva a faixa da barra inferior de sessão (desktop) / menu
    // inferior (celular): a bolinha quica acima dela, nunca sobre o Revisão
    const reservaInferior = w >= 1024 ? 104 : 116;
    const tam = tamAtual();
    return { minX: 4, minY: 4, maxX: Math.max(4, w - tam - 4),
             maxY: Math.max(4, h - tam - reservaInferior) };
  }, []);
  const posPadrao = (): Ponto => ({
    x: Math.max(8, (typeof window !== "undefined" ? window.innerWidth : 400) - tamAtual() - 16),
    y: Math.max(8, (typeof window !== "undefined" ? window.innerHeight : 700) - tamAtual() - 190),
  });
  const pos = posViva ?? estado?.pos ?? posPadrao();
  const posClamp = limitarPosicao(pos, limites());
  posRef.current = posClamp;

  const pararInercia = useCallback(() => {
    if (inercia.current != null) { cancelAnimationFrame(inercia.current); inercia.current = null; }
  }, []);
  const salvarPos = useCallback((p: Ponto) => {
    try { localStorage.setItem(CHAVE_POS, JSON.stringify(p)); } catch {}
  }, []);

  // Inércia tipo game: solta com força, ela voa, quica nas bordas e
  // o atrito para. Posição final salva ao parar.
  const soltarComInercia = useCallback((velInicial: Ponto) => {
    pararInercia();
    let vel = velInicial;
    let atual = posRef.current ?? posPadrao();
    let ultimo = performance.now();
    const passo = (agoraMs: number) => {
      const dt = (agoraMs - ultimo) / 1000;
      ultimo = agoraMs;
      const r = passoFisica(atual, vel, dt, limites());
      atual = r.pos; vel = r.vel;
      setPosViva(atual);
      if (r.movendo) { inercia.current = requestAnimationFrame(passo); }
      else { inercia.current = null; salvarPos(atual); }
    };
    inercia.current = requestAnimationFrame(passo);
  }, [limites, pararInercia, salvarPos]);

  // Redimensionar/rotacionar: bolinha volta pra dentro da tela.
  useEffect(() => {
    const aoRedimensionar = () => {
      pararInercia();
      setPosViva(p => {
        const nova = limitarPosicao(p ?? posPadrao(), limites());
        salvarPos(nova);
        return nova;
      });
    };
    window.addEventListener("resize", aoRedimensionar);
    window.addEventListener("orientationchange", aoRedimensionar);
    return () => {
      window.removeEventListener("resize", aoRedimensionar);
      window.removeEventListener("orientationchange", aoRedimensionar);
      pararInercia();
    };
  }, [limites, pararInercia, salvarPos]); // eslint-disable-line react-hooks/exhaustive-deps

  // ---- gesto: toque curto = painel; arrastar move na hora e soltar
  // com força joga a bolinha (inércia + quique nas bordas)
  const aoPressionar = (ev: React.PointerEvent) => {
    desbloquearSom(); // gesto do John libera som/voz dos alertas futuros
    pararInercia();   // pegar a bolinha no voo para ela na mão
    try { (ev.target as HTMLElement).setPointerCapture?.(ev.pointerId); } catch {}
    gesto.current = { x0: ev.clientX, y0: ev.clientY,
      dx: ev.clientX - posClamp.x, dy: ev.clientY - posClamp.y,
      moveu: false, amostras: [{ x: ev.clientX, y: ev.clientY, t: performance.now() }] };
  };
  const aoMover = (ev: React.PointerEvent) => {
    const g = gesto.current; if (!g) return;
    if (Math.hypot(ev.clientX - g.x0, ev.clientY - g.y0) > 6) {
      if (!g.moveu) { g.moveu = true; setArrastando(true); }
    }
    if (!g.moveu) return;
    g.amostras.push({ x: ev.clientX, y: ev.clientY, t: performance.now() });
    if (g.amostras.length > 24) g.amostras.splice(0, g.amostras.length - 24);
    setPosViva(limitarPosicao({ x: ev.clientX - g.dx, y: ev.clientY - g.dy }, limites()));
  };
  const aoSoltar = (ev: React.PointerEvent) => {
    const g = gesto.current; gesto.current = null;
    if (!g) return;
    if (!g.moveu) { alternarPainel(); return; } // toque curto: bolinha cresce/recolhe
    setArrastando(false);
    g.amostras.push({ x: ev.clientX, y: ev.clientY, t: performance.now() });
    const vel = velocidadeDoArrasto(g.amostras);
    if (Math.hypot(vel.x, vel.y) >= VELOCIDADE_MIN_INERCIA) {
      soltarComInercia(vel); // jogou: voa e quica até o atrito parar
    } else if (posRef.current) {
      salvarPos(posRef.current); // soltou devagar: pousa onde está
    }
  };

  const iniciar = () => { desbloquearSom(); salvar(novoCronometro(Date.now(), posClamp)); setAviso(""); };
  const encerrar = () => { salvar(null); fecharPainel(); setAviso(""); };

  // Testar o alerta agora (som + voz), sem esperar o bloco acabar.
  const testarAlerta = () => {
    desbloquearSom();
    const min = prefs.avisoMin > 0 ? prefs.avisoMin : 5;
    dispararAlerta("aviso", fraseAvisoAntecipado(min));
    setAviso(`Teste de alerta: ${fraseAvisoAntecipado(min)}`);
  };

  // Edição manual do tempo: só quando o John aplica. O cronômetro
  // passa a contar a partir do valor editado (ex. faltar 0:10 para
  // testar o alerta em segundos).
  const aplicarFaltaBloco = (ms: number | null) => {
    if (estado && concluido(estado)) return;
    if (ms == null) { setErroEdicao("Tempo inválido. Use mm:ss (ex. 0:10) ou minutos (ex. 5)."); return; }
    desbloquearSom();
    // sem sessão: inicia já contando do tempo editado (testar o alerta)
    salvar(editarRestanteBloco(estado ?? novoCronometro(Date.now(), posClamp), Date.now(), ms));
    setErroEdicao(""); setEditFalta("");
    setAviso(`Tempo editado: faltam ${fmtRelogio(Math.min(ms, duracaoFase(estado?.faseIdx ?? 0)))} neste bloco. Contando daí.`);
  };
  const aplicarEstudado = () => {
    // aqui "1:35" é 1h35 (h:mm), não mm:ss
    const m = editEstudado.trim().match(/^(\d+):([0-5]\d)$/);
    const ms = m ? (Number(m[1]) * 60 + Number(m[2])) * 60 * 1000 : parseTempo(editEstudado);
    if (ms == null) { setErroEdicao("Tempo inválido. Use minutos (ex. 95) ou h:mm (ex. 1:35)."); return; }
    desbloquearSom();
    salvar(editarEstudado(estado ?? novoCronometro(Date.now(), posClamp), Date.now(), ms));
    setErroEdicao(""); setEditEstudado("");
    setAviso(`Tempo editado: já estudado ajustado para ${fmtHoras(Math.min(ms, META_MS))}. Contando daí.`);
  };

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

  const tam = tamAtual();
  const vw = typeof window !== "undefined" ? window.innerWidth : 400;
  const vh = typeof window !== "undefined" ? window.innerHeight : 700;
  const reservaInferior = vw >= 1024 ? 104 : 116;
  // Bola gigante: quase a largura da tela no celular, proporcional no
  // desktop, sempre acima do menu inferior. Cresce a partir da bolinha.
  const diametro = Math.max(280, Math.min(vw - 16, vh - reservaInferior - 16, 560));
  const bolaLeft = Math.max(8, (vw - diametro) / 2);
  const bolaTop = Math.max(8, (vh - reservaInferior - diametro) / 2);
  const painelPos = {
    left: Math.min(Math.max(8, posClamp.x + tam / 2 - 128), Math.max(8, vw - 264)),
    top: posClamp.y > vh / 2 ? undefined : posClamp.y + tam + 10,
    bottom: posClamp.y > vh / 2 ? vh - posClamp.y + 10 : undefined,
  } as React.CSSProperties;

  const interruptor = (rotulo: string, ligado: boolean, aoMudar: () => void) => (
    <button type="button" role="switch" aria-checked={ligado} aria-label={rotulo} onClick={aoMudar}
      className="flex items-center gap-2 text-sm font-medium text-slate-700">
      <span className={`relative h-6 w-11 shrink-0 rounded-full transition ${ligado ? "bg-blue-600" : "bg-slate-300"}`}>
        <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${ligado ? "left-[22px]" : "left-0.5"}`}/>
      </span>{rotulo}
    </button>
  );

  const secaoAlertas = (
    <div className="mt-4 border-t border-slate-100 pt-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Alertas</span>
        <button onClick={testarAlerta}
          className="flex items-center gap-1.5 rounded-xl bg-amber-500 px-3 py-1.5 text-xs font-bold text-white hover:bg-amber-600">
          <Volume2 size={14}/> Testar alerta agora
        </button>
      </div>
      <div className="mt-2.5 flex flex-wrap items-center gap-x-5 gap-y-2">
        {interruptor("Som", prefs.som, () => mudarPrefs({ som: !prefs.som }))}
        {interruptor("Voz", prefs.voz, () => mudarPrefs({ voz: !prefs.voz }))}
        <label className="flex items-center gap-2 text-sm font-medium text-slate-700">
          Avisar antes
          <select aria-label="Avisar quantos minutos antes do fim do bloco" value={prefs.avisoMin}
            onChange={e => mudarPrefs({ avisoMin: Number(e.target.value) })}
            className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-sm font-semibold text-slate-800">
            <option value={0}>não</option>
            <option value={1}>1 min</option>
            <option value={5}>5 min</option>
            <option value={10}>10 min</option>
          </select>
        </label>
      </div>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        No fim do bloco toca o alerta e a voz avisa a pausa; no fim da pausa, chama de volta.
        No simulado fica silencioso.
      </p>
    </div>
  );

  const secaoEditar = !fim ? (
    <div className="mt-4 border-t border-slate-100 pt-3">
      <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
        <Pencil size={13}/> Editar tempo
      </div>
      <div className="mt-2.5 flex gap-2">
        <input value={editFalta} onChange={e => setEditFalta(e.target.value)}
          inputMode="numeric" placeholder="Falta no bloco: mm:ss"
          aria-label="Editar quanto falta neste bloco, em minutos e segundos"
          className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800"/>
        <button onClick={() => aplicarFaltaBloco(parseTempo(editFalta))}
          className="shrink-0 rounded-xl bg-slate-900 px-3 py-2 text-sm font-semibold text-white hover:bg-slate-700">
          Aplicar
        </button>
      </div>
      <button onClick={() => aplicarFaltaBloco(10 * 1000)}
        className="mt-2 w-full rounded-xl border border-amber-300 bg-amber-50 py-2 text-sm font-semibold text-amber-900 hover:bg-amber-100">
        Adiantar p/ faltar 0:10 (testar o alerta)
      </button>
      <div className="mt-2 flex gap-2">
        <input value={editEstudado} onChange={e => setEditEstudado(e.target.value)}
          inputMode="numeric" placeholder="Já estudado: min ou h:mm"
          aria-label="Editar total já estudado, em minutos ou horas e minutos"
          className="min-w-0 flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800"/>
        <button onClick={aplicarEstudado}
          className="shrink-0 rounded-xl bg-slate-900 px-3 py-2 text-sm font-semibold text-white hover:bg-slate-700">
          Aplicar
        </button>
      </div>
      {erroEdicao && <p role="alert" className="mt-2 text-xs font-medium text-red-700">{erroEdicao}</p>}
      <p className="mt-2 text-xs leading-5 text-slate-500">
        Só muda quando você aplica; depois conta normalmente a partir do tempo editado.
      </p>
    </div>
  ) : null;

  return <>
    {/* barra inferior persistente da sessão: disciplina do planejamento,
        relógio da sessão, total estudado e ações rápidas. O círculo
        redondo continua arrastável por cima, sem duplicar o controle:
        clicar no relógio da barra abre o mesmo painel do círculo. */}
    <div className="fixed bottom-0 right-0 z-30 hidden border-t border-slate-200 bg-white/95 backdrop-blur lg:left-60 lg:block"
         style={{ paddingBottom: "env(safe-area-inset-bottom)" }}>
      <div className="flex items-center gap-4 px-5 py-2.5">
        <div className="min-w-0 flex-1">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
            Pelo planejamento
          </div>
          <div className="truncate text-sm font-bold text-slate-900">
            {disciplinaAtual || "Sessão de estudos"}
          </div>
        </div>
        <button onClick={alternarPainel}
          aria-label="Abrir painel do cronômetro de estudos"
          className="flex shrink-0 items-center gap-2 rounded-xl bg-slate-100 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200">
          <Timer size={15}/> Cronômetro
        </button>
        <div className="shrink-0 text-sm text-slate-500">
          Hoje: <b className="text-slate-900">{fmtHoras(estudado)}</b>
          <span className="text-slate-400"> / 3h</span>
        </div>
        {onQuestao && <button onClick={onQuestao}
          className="flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-blue-50">
          <ListChecks size={16}/> Questão</button>}
        {onRevisao && <button onClick={onRevisao}
          className="flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-blue-50">
          <RotateCcw size={16}/> Revisão</button>}
      </div>
    </div>
    {/* círculo flutuante */}
    <button type="button" aria-label={fase
        ? `Cronômetro de estudos: ${fase.rotulo}, faltam ${fmtRelogio(restante)} do bloco e ${fmtHoras(faltando)} de estudo. Toque para detalhes, arraste para mover e jogue para ela quicar.`
        : "Cronômetro de estudos de 3 horas. Toque para abrir, arraste para mover e jogue para ela quicar."}
      onPointerDown={aoPressionar} onPointerMove={aoMover}
      onPointerUp={aoSoltar} onPointerCancel={aoSoltar}
      onContextMenu={e => e.preventDefault()}
      className={`cronometro-circulo fixed z-40 select-none rounded-full bg-white shadow-[0_10px_30px_rgba(15,23,42,0.35)] ring-1 ring-slate-200 transition-transform ${painel ? "pointer-events-none opacity-0" : ""} ${arrastando ? "scale-110 cursor-grabbing" : "cursor-pointer"}`}
      style={{ left: posClamp.x, top: posClamp.y, width: tam, height: tam, touchAction: "none" }}>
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
        className={`cronometro-painel ${fechandoPainel ? "cronometro-painel-fechando" : ""} fixed z-40 overflow-hidden rounded-full bg-white shadow-[0_20px_50px_rgba(15,23,42,0.35)] ring-1 ring-slate-200`}
        style={{ left: bolaLeft, top: bolaTop, width: diametro, height: diametro,
          transformOrigin: `${posClamp.x + tam / 2 - bolaLeft}px ${posClamp.y + tam / 2 - bolaTop}px` }}>
        {/* anel de progresso acompanhando a bola gigante */}
        <svg viewBox="0 0 100 100" className="pointer-events-none absolute inset-0 h-full w-full -rotate-90" aria-hidden>
          <circle cx="50" cy="50" r="47.5" fill="none" strokeWidth="2.4" className="stroke-slate-200"/>
          <circle cx="50" cy="50" r="47.5" fill="none" stroke={cor.anel} strokeWidth="2.4"
            strokeLinecap="round" strokeDasharray={2 * Math.PI * 47.5}
            strokeDashoffset={2 * Math.PI * 47.5 * (1 - Math.min(1, Math.max(0, fracaoFase)))}
            style={{ transition: "stroke-dashoffset .5s linear, stroke .3s" }}/>
        </svg>
        <button aria-label="Fechar painel" onClick={fecharPainel}
          className="absolute left-1/2 top-[4.5%] z-10 grid h-9 w-9 -translate-x-1/2 place-items-center rounded-full bg-slate-100 text-slate-500 hover:bg-slate-200"><X size={17}/></button>
        {/* itens dentro da bola: coluna central inscrita no círculo */}
        <div className="absolute inset-0 overflow-y-auto overscroll-contain">
        <div className="mx-auto flex min-h-full w-[74%] flex-col py-[15%]">
        <div className="text-center">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">Cronômetro de estudos</div>
          <div className="mt-0.5 font-bold text-slate-900">
            {fim ? "Sessão concluída 🎉" : fase ? fase.rotulo : "Meta: 3h de estudo líquido"}
          </div>
        </div>

        {semSessao && !fim ? <>
          <p className="mt-3 text-sm leading-6 text-slate-600">
            Blocos de <b>50min</b> com <b>2 pausas de 10min</b> e uma reta final de 30min:
            50 + 10 + 50 + 10 + 50 + 30 = <b>3h de estudo líquido</b> (3h20 de relógio).
          </p>
          {secaoEditar}
          <button onClick={iniciar}
            className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-blue-600 py-3 text-sm font-semibold text-white hover:bg-blue-700">
            <Play size={17}/> Iniciar sessão de 3h
          </button>
          <p className="mt-3 text-xs leading-5 text-slate-500">
            O círculo fica flutuante em todas as telas. Arraste para mover, jogue com força pra ela quicar nas bordas; toque para ver quanto falta.
          </p>
          {secaoAlertas}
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
          {secaoEditar}
          {fim && (
            <button onClick={iniciar}
              className="mt-4 flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-600 py-3 text-sm font-semibold text-white hover:bg-emerald-700">
              <Play size={17}/> Nova sessão de 3h
            </button>
          )}
          {secaoAlertas}
          <p className="mt-3 text-xs leading-5 text-slate-500">
            Arraste o círculo para mover e jogue com força pra ele quicar. Recarregar a página não perde o tempo.
          </p>
        </>}
        </div>
        </div>
      </div>
    )}
  </>;
}
