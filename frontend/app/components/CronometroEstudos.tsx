"use client";
// Cronômetro de estudos flutuante e redondo: anel de progresso ao redor do
// tempo, cores por fase (estudo azul, pausa verde, reta final âmbar),
// clique curto abre o painel; arrastar move na hora e, ao soltar com
// força, a bolinha segue com inércia quicando nas bordas até parar
// (posição final salva). Estado por timestamps: recarregar não perde tempo.
import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Pause, X, SkipForward, Square, Coffee, BookOpen, Flag, CheckCircle2, Timer, Volume2, VolumeX, Pencil, ListChecks, RotateCcw } from "lucide-react";
import {
  FASES, META_MS, avancar, concluido, corAlerta10Min, duracaoFase,
  EXPLOSAO_MS, calorEsfera, editarEstudado, editarRestanteBloco, emAlerta10Min, estadoValido, estudadoMs,
  faltandoMs, fmtHoras, fmtRelogio, pulsoAlertaSeg,
  fraseAvisoAntecipado, novoCronometro, parseTempo, pausar, pularPausa,
  restanteMs, retomar, type EstadoCronometro, type FaseTipo,
} from "../lib/cronometro";
import {
  LARGURA_SIDEBAR, VELOCIDADE_MIN_INERCIA, limitarPosicao, limitesAreaUtil, passoFisica,
  posicaoDock, resgatarPosicao, velocidadeDoArrasto,
  type Limites, type Ponto,
} from "../lib/bolinhaFisica";

const CHAVE = "bancoiq_cronometro_estudos";
const CHAVE_POS = "bancoiq_cronometro_pos";
const CHAVE_PREFS = "bancoiq_cronometro_alertas";

interface PrefsAlerta { som: boolean; avisoMin: number } // avisoMin 0 = sem aviso antecipado
const PREFS_PADRAO: PrefsAlerta = { som: true, avisoMin: 5 };
const TAM = 84;          // diâmetro no desktop
const TAM_MOBILE = 64;   // diâmetro real no celular (sem scale: arrasto 1:1)
const tamAtual = () => (typeof window !== "undefined" && window.innerWidth < 640 ? TAM_MOBILE : TAM);

const CORES: Record<FaseTipo | "fim" | "parado", { anel: string; texto: string; fundo: string }> = {
  estudo:      { anel: "#8b5cf6", texto: "text-violet-700",  fundo: "bg-violet-600" },
  pausa:       { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  "reta-final":{ anel: "#f59e0b", texto: "text-amber-700",   fundo: "bg-amber-500" },
  fim:         { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  parado:      { anel: "#a78bfa", texto: "text-violet-700",  fundo: "bg-violet-500" },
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

// Explosão profissional sintetizada (~3s, sem arquivo): impacto
// inicial curto, corpo grave encorpado (ruído marrom filtrado +
// subgrave caindo), crepitar de fogo e cauda reverberando. Tudo
// passa por compressor + ganho-mestre controlado: sem clipagem e
// sem o chiado feio do ruído branco cru da versão anterior.
let bufferRuidoMarrom: AudioBuffer | null = null;
let bufferImpulso: AudioBuffer | null = null;
function somExplosao() {
  try {
    desbloquearSom();
    if (!ctxAlerta) return;
    const ctx = ctxAlerta, t = ctx.currentTime + 0.01;
    const DUR = 3.1;
    // mestre com compressor: segura o pico, volume controlado
    const mestre = ctx.createGain(); mestre.gain.value = 0.9;
    const comp = ctx.createDynamicsCompressor();
    comp.threshold.value = -14; comp.knee.value = 18;
    comp.ratio.value = 8; comp.attack.value = 0.002; comp.release.value = 0.28;
    mestre.connect(comp); comp.connect(ctx.destination);
    // reverberação: impulso gerado (ruído decaindo), cauda molhada
    if (!bufferImpulso) {
      bufferImpulso = ctx.createBuffer(2, Math.floor(ctx.sampleRate * 2.4), ctx.sampleRate);
      for (let c = 0; c < 2; c++) {
        const d = bufferImpulso.getChannelData(c);
        let ultimo = 0;
        for (let i = 0; i < d.length; i++) {
          const branco = Math.random() * 2 - 1;
          ultimo = (ultimo + 0.08 * branco) / 1.08; // escurece a cauda
          d[i] = ultimo * 3.2 * Math.pow(1 - i / d.length, 2.4);
        }
      }
    }
    const reverb = ctx.createConvolver(); reverb.buffer = bufferImpulso;
    const ganhoReverb = ctx.createGain(); ganhoReverb.gain.value = 0.38;
    reverb.connect(ganhoReverb); ganhoReverb.connect(mestre);
    const enviar = (no: AudioNode, molhado = 0.5) => {
      no.connect(mestre);
      const g = ctx.createGain(); g.gain.value = molhado;
      no.connect(g); g.connect(reverb);
    };
    // ruído marrom (grave, sem chiado) gerado uma vez e reutilizado
    if (!bufferRuidoMarrom) {
      bufferRuidoMarrom = ctx.createBuffer(1, ctx.sampleRate * 4, ctx.sampleRate);
      const d = bufferRuidoMarrom.getChannelData(0);
      let ultimo = 0;
      for (let i = 0; i < d.length; i++) {
        const branco = Math.random() * 2 - 1;
        ultimo = (ultimo + 0.02 * branco) / 1.02;
        d[i] = ultimo * 3.5;
      }
    }
    const fonteRuido = (dur: number) => {
      const f = ctx.createBufferSource(); f.buffer = bufferRuidoMarrom;
      f.loop = true; f.start(t); f.stop(t + dur); return f;
    };
    // 1) impacto inicial: estalo curto e seco (o "baque" de abertura)
    {
      const f = fonteRuido(0.35);
      const filtro = ctx.createBiquadFilter(); filtro.type = "bandpass";
      filtro.frequency.setValueAtTime(900, t);
      filtro.frequency.exponentialRampToValueAtTime(160, t + 0.3);
      filtro.Q.value = 0.7;
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.85, t + 0.008);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.32);
      f.connect(filtro); filtro.connect(g); enviar(g, 0.35);
    }
    // 2) corpo da explosão: grave encorpado varrendo para baixo, ~3s
    {
      const f = fonteRuido(DUR);
      const filtro = ctx.createBiquadFilter(); filtro.type = "lowpass";
      filtro.frequency.setValueAtTime(1100, t);
      filtro.frequency.exponentialRampToValueAtTime(240, t + 0.7);
      filtro.frequency.exponentialRampToValueAtTime(58, t + DUR);
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(1.0, t + 0.03);
      g.gain.setValueAtTime(1.0, t + 0.22);
      g.gain.exponentialRampToValueAtTime(0.32, t + 1.4);
      g.gain.exponentialRampToValueAtTime(0.001, t + DUR);
      f.connect(filtro); filtro.connect(g); enviar(g, 0.55);
    }
    // 3) subgrave que desce (pressão no peito), duas camadas
    for (const [atraso, f0, f1, pico, dur] of
      [[0, 128, 27, 0.95, 2.3], [0.14, 72, 23, 0.7, 2.7]] as const) {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.type = "sine";
      o.frequency.setValueAtTime(f0, t + atraso);
      o.frequency.exponentialRampToValueAtTime(f1, t + atraso + dur * 0.75);
      g.gain.setValueAtTime(0.0001, t + atraso);
      g.gain.exponentialRampToValueAtTime(pico, t + atraso + 0.04);
      g.gain.exponentialRampToValueAtTime(0.001, t + atraso + dur);
      o.connect(g); enviar(g, 0.22);
      o.start(t + atraso); o.stop(t + atraso + dur + 0.05);
    }
    // 4) crepitar de fogo: estalinhos aleatórios depois do baque,
    //    baixinhos e escuros, rareando até a cauda sumir
    for (let i = 0; i < 46; i++) {
      const quando = t + 0.18 + Math.pow(Math.random(), 1.35) * 2.45;
      const dur = 0.015 + Math.random() * 0.05;
      const f = ctx.createBufferSource(); f.buffer = bufferRuidoMarrom;
      f.playbackRate.value = 2.6 + Math.random() * 2.2;
      const filtro = ctx.createBiquadFilter(); filtro.type = "bandpass";
      filtro.frequency.value = 1100 + Math.random() * 2100; filtro.Q.value = 1.1;
      const g = ctx.createGain();
      const pico = (0.025 + Math.random() * 0.085)
        * Math.max(0.15, 1 - (quando - t) / 3.1);
      g.gain.setValueAtTime(0.0001, quando);
      g.gain.exponentialRampToValueAtTime(pico, quando + 0.004);
      g.gain.exponentialRampToValueAtTime(0.001, quando + dur);
      f.connect(filtro); filtro.connect(g); enviar(g, 0.6);
      f.start(quando, Math.random() * 2); f.stop(quando + dur + 0.02);
    }
    // 5) ronco final da cauda, bem grave, fechando os 3s
    {
      const f = fonteRuido(DUR);
      const filtro = ctx.createBiquadFilter(); filtro.type = "lowpass";
      filtro.frequency.value = 130;
      const g = ctx.createGain();
      g.gain.setValueAtTime(0.0001, t);
      g.gain.exponentialRampToValueAtTime(0.5, t + 0.5);
      g.gain.exponentialRampToValueAtTime(0.001, t + DUR);
      f.connect(filtro); filtro.connect(g); enviar(g, 0.7);
    }
  } catch {}
  try { navigator.vibrate?.([380, 70, 260, 90, 200, 120, 320]); } catch {}
}

const duracaoFaseAtual = (e: EstadoCronometro | null) =>
  e && !concluido(e) ? duracaoFase(e.faseIdx) : 0;

export default function CronometroEstudos({ silencioso = false, disciplinaAtual = "", onQuestao, onRevisao, larguraSidebar = LARGURA_SIDEBAR, dono = "visitante", recolherBarraAuto = false }: {
  silencioso?: boolean; disciplinaAtual?: string; recolherBarraAuto?: boolean;
  onQuestao?: () => void; onRevisao?: () => void;
  larguraSidebar?: number; dono?: string;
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
  const [vistaBola, setVistaBola] = useState<"principal" | "editar" | "alertas">("principal");
  const [barraRecolhida, setBarraRecolhida] = useState(false);
  const [modalExterno, setModalExterno] = useState(false);
  // Modal de outra tela aberto (Minha conta/login, confirmações):
  // a bolinha recolhe e sai da frente — nunca flutua dentro do modal.
  // Observa o DOM porque esses modais vivem em outros componentes;
  // o painel próprio da bola (data-cronometro-painel) não conta.
  useEffect(() => {
    let agendado = false;
    const verificar = () => {
      agendado = false;
      const aberto = Array.from(document.querySelectorAll('[aria-modal="true"], [role="dialog"]'))
        .some(el => !el.closest("[data-cronometro-painel]")
          && el.getClientRects().length > 0
          && getComputedStyle(el as HTMLElement).visibility !== "hidden");
      setModalExterno(aberto);
    };
    const agendar = () => { if (!agendado) { agendado = true; requestAnimationFrame(verificar); } };
    verificar();
    const obs = new MutationObserver(agendar);
    obs.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["class", "style", "aria-modal", "role"] });
    return () => obs.disconnect();
  }, []);
  useEffect(()=>{ // barra recolhe sozinha após 6s (preferência da conta)
    if(!recolherBarraAuto){ setBarraRecolhida(false); return; }
    const t=window.setTimeout(()=>setBarraRecolhida(true),6000);
    return ()=>window.clearTimeout(t);
  },[recolherBarraAuto,barraRecolhida]);
  // Explosão ao zerar o bloco: id único por disparo (não repete), centro
  // capturado no momento (bolinha ou bola gigante) e some sozinha.
  const [explosao, setExplosao] = useState<{ id: number; cx: number; cy: number; raio: number } | null>(null);
  const explosaoTimer = useRef<number | null>(null);
  const estadoRef = useRef<EstadoCronometro | null>(null);
  const silenciosoRef = useRef(silencioso);
  silenciosoRef.current = silencioso;
  const painelRef = useRef(painel);
  painelRef.current = painel;
  const prefsRef = useRef(prefs);
  prefsRef.current = prefs;

  const mudarPrefs = useCallback((p: Partial<PrefsAlerta>) => {
    setPrefs(atual => {
      const novo = { ...atual, ...p };
      try { localStorage.setItem(CHAVE_PREFS, JSON.stringify(novo)); } catch {}
      return novo;
    });
  }, []);

  // Explosão visual centrada onde a bola está (pequena ou gigante).
  const dispararExplosaoVisual = useCallback(() => {
    if (silenciosoRef.current) return; // simulado: sem explosão
  const tam = tamAtual();
    const p = posRef.current ?? posicaoDock(window.innerWidth, window.innerHeight, tam, larguraSidebar);
    // painel aberto: explode no centro da bola gigante
    const painelAberto = painelRef.current;
    const vw = window.innerWidth, vh = window.innerHeight;
    const reserva = vw >= 1024 ? 104 : 116;
    const deslocSidebar = vw >= 1024 ? larguraSidebar : 0;
    const diametro = Math.max(280, Math.min(vw - deslocSidebar - 24, vh - reserva - 24, 400));
    const cx = painelAberto ? deslocSidebar + (vw - deslocSidebar) / 2 : p.x + tam / 2;
    const cy = painelAberto ? Math.max(8, (vh - reserva - diametro) / 2) + diametro / 2 : p.y + tam / 2;
    setExplosao({ id: Date.now(), cx, cy, raio: painelAberto ? diametro / 2 : tam / 2 });
    if (explosaoTimer.current) window.clearTimeout(explosaoTimer.current);
    explosaoTimer.current = window.setTimeout(() => setExplosao(null), EXPLOSAO_MS + 250);
  }, [larguraSidebar]);

  // Alerta sonoro discreto e profissional (sem voz). Com `explodir`,
  // o som acompanha a animação de fim de bloco.
  const dispararAlerta = useCallback((tipo: FaseTipo | "fim" | "aviso", explodir = false) => {
    if (silenciosoRef.current) return; // simulado: só aviso visual
    const p = prefsRef.current;
    if (explodir) dispararExplosaoVisual();
    if (p.som) { if (explodir) somExplosao(); else alertaSonoro(tipo); }
    else { try { navigator.vibrate?.([200, 90, 200]); } catch {} }
  }, [dispararExplosaoVisual]);
  // Registro da sessão: minutos líquidos de estudo vão para
  // bancoiq_sessoes_log_<dono> (data local -> minutos), que Sessões e
  // Planejamento leem. Antes ninguém escrevia essa chave: KPI sempre
  // "sem dados". Crédito por delta do estudadoMs (timestamp), minuto
  // inteiro por vez, resto guardado; edição manual NÃO vira crédito.
  const creditoRef = useRef<{ sessao: number; estudadoMs: number } | null>(null);
  const restoRef = useRef<number | null>(null);
  const naoCreditarRef = useRef(false);
  const creditarEstudo = useCallback((e: EstadoCronometro | null, agoraMs: number) => {
    if (!e) { creditoRef.current = null; return; }
    const estudado = estudadoMs(e, agoraMs);
    const base = creditoRef.current;
    if (!base || base.sessao !== e.iniciadoEm) {
      // Sessão restaurada que começou hoje: credita o já estudado dela
      // (o log nunca era escrito). De outro dia: só daqui para frente.
      const hoje = new Date(); const ini = new Date(e.iniciadoEm);
      const mesmoDia = ini.getFullYear() === hoje.getFullYear()
        && ini.getMonth() === hoje.getMonth() && ini.getDate() === hoje.getDate();
      // Crédito já dado nesta sessão fica persistido: recarregar a
      // página não credita o mesmo tempo de novo.
      let jaCreditado: number | null = null;
      try { const salvo = JSON.parse(localStorage.getItem(
          `bancoiq_sessoes_credito_${dono}`) || "null");
        if (salvo?.sessao === e.iniciadoEm) jaCreditado = Number(salvo.estudadoMs) || 0;
      } catch {}
      creditoRef.current = { sessao: e.iniciadoEm,
        estudadoMs: jaCreditado ?? (mesmoDia ? 0 : estudado) };
    }
    const anterior = creditoRef.current!.estudadoMs;
    creditoRef.current!.estudadoMs = estudado;
    try { localStorage.setItem(`bancoiq_sessoes_credito_${dono}`,
      JSON.stringify(creditoRef.current)); } catch {}
    if (naoCreditarRef.current) { naoCreditarRef.current = false; return; }
    const delta = estudado - anterior;
    if (delta <= 0) return;
    try {
      const chaveResto = `bancoiq_sessoes_resto_${dono}`;
      if (restoRef.current === null)
        restoRef.current = Number(localStorage.getItem(chaveResto) || 0) || 0;
      restoRef.current += delta;
      const minutos = Math.floor(restoRef.current / 60000);
      restoRef.current -= minutos * 60000;
      localStorage.setItem(chaveResto, String(Math.round(restoRef.current)));
      if (minutos > 0) {
        const chaveLog = `bancoiq_sessoes_log_${dono}`;
        const log = JSON.parse(localStorage.getItem(chaveLog) || "{}");
        const d = new Date();
        const dia = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
        log[dia] = (Number(log[dia]) || 0) + minutos;
        localStorage.setItem(chaveLog, JSON.stringify(log));
        window.dispatchEvent(new CustomEvent("bancoiq:sessoes-log",
          { detail: { chave: chaveLog, dia, minutos: log[dia] } }));
      }
    } catch {}
  }, [dono]);
  const gesto = useRef<{ x0: number; y0: number; dx: number; dy: number;
    moveu: boolean; amostras: { x: number; y: number; t: number }[] } | null>(null);
  const inercia = useRef<number | null>(null);
  const posRef = useRef<Ponto | null>(null);

  const chaveEstado = `${CHAVE}_${dono}`;
  const salvar = useCallback((e: EstadoCronometro | null) => {
    estadoRef.current = e; setEstado(e);
    try {
      if (e) localStorage.setItem(chaveEstado, JSON.stringify(e));
      else localStorage.removeItem(chaveEstado);
    } catch {}
  }, [chaveEstado]);

  // Carrega o estado salvo e atravessa fases que venceram com a aba fechada.
  useEffect(() => {
    try {
      const bruto = JSON.parse(localStorage.getItem(chaveEstado) || localStorage.getItem(CHAVE) || "null");
      if (estadoValido(bruto)) {
        const { estado: atual, entrouEm } = avancar(bruto, Date.now());
        salvar(atual);
        if (entrouEm.length && !concluido(atual)) {
          setAviso(`Você voltou na fase: ${FASES[atual.faseIdx].rotulo}.`);
        } else if (entrouEm.length || (concluido(atual) && bruto.faseIdx < FASES.length)) {
          setAviso("Sessão de 3h concluída enquanto você estava fora.");
        }
      }
    } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_POS) || "null");
      if (p && typeof p.x === "number" && typeof p.y === "number") {
        // Resgate: posição salva sob a sidebar, fora da área útil ou
        // pousada no centro da tela (legado) volta para o dock
        // inferior direito, sem tampar o conteúdo.
        const resgatada = resgatarPosicao(p, window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar);
        setPosViva(resgatada.x !== p.x || resgatada.y !== p.y ? null : resgatada);
        if (resgatada.x !== p.x || resgatada.y !== p.y) {
          try { localStorage.setItem(CHAVE_POS, JSON.stringify(resgatada)); } catch {}
        }
      } } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_PREFS) || "null");
      if (p) setPrefs({ som: p.som !== false,
        avisoMin: [0, 1, 5, 10].includes(p.avisoMin) ? p.avisoMin : 5 }); } catch {}
  }, [salvar, chaveEstado, larguraSidebar]);


  // Tick: atualiza o relógio e dispara a transição de fase com aviso.
  useEffect(() => {
    const t = window.setInterval(() => {
      const n = Date.now(); setAgora(n);
      const e = estadoRef.current;
      creditarEstudo(e, n);
      if (!e || !e.rodando || concluido(e)) return;
      // Explode só quando o bloco de estudo/reta final zera AO VIVO
      // (deadline nos últimos segundos). Recarregar com fase vencida
      // atravessa no carregamento, sem explosão; aba dormindo muito
      // tempo também não explode fora de contexto. Explodindo, a
      // próxima fase ganha os ~3s da sequência: o descanso só começa
      // a contar depois da explosão, sem roubar pausa do John.
      const explodir = !silenciosoRef.current
        && FASES[e.faseIdx].tipo !== "pausa"
        && e.terminaEm != null && n >= e.terminaEm && n - e.terminaEm < 4000;
      const { estado: novo, entrouEm } = avancar(e, n, explodir ? EXPLOSAO_MS : 0);
      if (novo !== e) {
        salvar(novo);
        const tipo: FaseTipo | "fim" = concluido(novo) ? "fim" : FASES[novo.faseIdx].tipo;
        dispararAlerta(tipo, explodir);
        setAviso(concluido(novo)
          ? "Meta de 3h de estudo concluída."
          : tipo === "pausa" ? "Bloco concluído. Pausa de 10 minutos: levante-se, hidrate-se e afaste-se da tela."
          : tipo === "reta-final" ? "Reta final: 30 minutos para concluir as 3h."
          : "Pausa encerrada. Início do próximo bloco de estudo.");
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
          dispararAlerta("aviso");
          setAviso(p.avisoMin === 1
            ? "Falta 1 minuto para o fim do bloco de estudo."
            : `Faltam ${p.avisoMin} minutos para o fim do bloco de estudo.`);
          window.setTimeout(() => setAviso(""), 15000);
        }
      }
    }, 500);
    return () => window.clearInterval(t);
  }, [salvar, dispararAlerta, creditarEstudo]);

  const limites = useCallback((): Limites => {
    const w = typeof window !== "undefined" ? window.innerWidth : 400;
    const h = typeof window !== "undefined" ? window.innerHeight : 700;
    // Área útil: desktop exclui a sidebar esquerda (240px) e a barra
    // inferior; celular exclui o menu inferior. A bolinha nunca entra
    // atrás do menu lateral nem sobre o Revisão.
    return limitesAreaUtil(w, h, tamAtual(), larguraSidebar);
  }, [larguraSidebar]);
  const posPadrao = (): Ponto => {
    const dock = posicaoDock(
      typeof window !== "undefined" ? window.innerWidth : 400,
      typeof window !== "undefined" ? window.innerHeight : 700,
      tamAtual(), larguraSidebar);
    // Folga extra acima da barra inferior: o dock cru pousava sobre o
    // CTA do fim da tela. Posição arrastada pelo usuário é respeitada.
    return limitarPosicao({ x: dock.x - 4, y: dock.y - 34 }, limites());
  };
  const posEstadoBruta = estado?.pos && typeof window !== "undefined"
    ? resgatarPosicao(estado.pos, window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar)
    : estado?.pos;
  const posEstado = posEstadoBruta && estado?.pos
    && (posEstadoBruta.x !== estado.pos.x || posEstadoBruta.y !== estado.pos.y)
    ? null : posEstadoBruta;
  const pos = posViva ?? posEstado ?? posPadrao();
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
    desbloquearSom(); // gesto libera o som dos alertas futuros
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

  const iniciar = () => { desbloquearSom(); creditoRef.current = null;
    salvar(novoCronometro(Date.now(), posClamp)); setAviso(""); };
  // Botão "Iniciar timer" de outras telas (Sessões): inicia de verdade.
  const anunciarEstado = useCallback(() => {
    const e = estadoRef.current;
    window.dispatchEvent(new CustomEvent("bancoiq:timer-estado", { detail: {
      temSessao: !!e && !concluido(e), rodando: !!e?.rodando && !concluido(e),
      fase: e && !concluido(e) ? FASES[e.faseIdx].tipo : null,
      estudadoMin: e ? Math.floor(estudadoMs(e, Date.now()) / 60000) : 0,
    } }));
  }, []);
  useEffect(() => { anunciarEstado(); }, [estado, anunciarEstado]);
  useEffect(()=>{
    const aoIniciar = ()=>{ if(!estadoRef.current || concluido(estadoRef.current)) iniciar(); };
    const aoPausar = ()=>{ const e = estadoRef.current;
      if (e?.rodando) { creditarEstudo(e, Date.now()); salvar(pausar(e, Date.now())); } };
    const aoRetomar = ()=>{ const e = estadoRef.current;
      if (e && !e.rodando && !concluido(e)) salvar(retomar(e, Date.now())); };
    window.addEventListener("bancoiq:iniciar-timer", aoIniciar);
    window.addEventListener("bancoiq:pausar-timer", aoPausar);
    window.addEventListener("bancoiq:retomar-timer", aoRetomar);
    const aoEncerrar = ()=>{ const e=estadoRef.current; if(e) creditarEstudo(e,Date.now()); salvar(null); fecharPainel(); setAviso(""); };
    window.addEventListener("bancoiq:encerrar-timer", aoEncerrar);
    window.addEventListener("bancoiq:consultar-timer", anunciarEstado);
    return ()=>{
      window.removeEventListener("bancoiq:iniciar-timer", aoIniciar);
      window.removeEventListener("bancoiq:pausar-timer", aoPausar);
      window.removeEventListener("bancoiq:retomar-timer", aoRetomar);
      window.removeEventListener("bancoiq:encerrar-timer", aoEncerrar);
      window.removeEventListener("bancoiq:consultar-timer", anunciarEstado);
    };
  });
  const encerrar = () => { salvar(null); fecharPainel(); setAviso(""); };

  // Testar o alerta agora: animação e som, sem esperar
  // o bloco acabar. Editar para faltar 0:10 testa o caminho real.
  const testarAlerta = () => {
    desbloquearSom();
    const min = prefs.avisoMin > 0 ? prefs.avisoMin : 5;
    dispararAlerta("aviso", true);
    setAviso(`Teste de alerta: ${fraseAvisoAntecipado(min)}`);
  };

  // Edição manual do tempo: só quando o John aplica. O cronômetro
  // passa a contar a partir do valor editado (ex. faltar 0:10 para
  // testar o alerta em segundos).
  const aplicarFaltaBloco = (ms: number | null) => {
    if (estado && concluido(estado)) return;
    if (ms == null) { setErroEdicao("Tempo inválido. Use mm:ss (ex. 0:10) ou minutos (ex. 5)."); return; }
    desbloquearSom(); naoCreditarRef.current = true;
    // sem sessão: inicia já contando do tempo editado (testar o alerta)
    salvar(retomar(editarRestanteBloco(estado ?? novoCronometro(Date.now(), posClamp), Date.now(), ms), Date.now()));
    setErroEdicao(""); setEditFalta("");
    setAviso(`Tempo editado: faltam ${fmtRelogio(Math.min(ms, duracaoFase(estado?.faseIdx ?? 0)))} neste bloco. Contando daí.`);
  };
  const aplicarEstudado = () => {
    // aqui "1:35" é 1h35 (h:mm), não mm:ss
    const m = editEstudado.trim().match(/^(\d+):([0-5]\d)$/);
    const ms = m ? (Number(m[1]) * 60 + Number(m[2])) * 60 * 1000 : parseTempo(editEstudado);
    if (ms == null) { setErroEdicao("Tempo inválido. Use minutos (ex. 95) ou h:mm (ex. 1:35)."); return; }
    desbloquearSom(); naoCreditarRef.current = true;
    salvar(retomar(editarEstudado(estado ?? novoCronometro(Date.now(), posClamp), Date.now(), ms), Date.now()));
    setErroEdicao(""); setEditEstudado("");
    setAviso(`Tempo editado: já estudado ajustado para ${fmtHoras(Math.min(ms, META_MS))}. Contando daí.`);
  };

  // ---- valores exibidos
  const semSessao = !estado;
  const fim = !!estado && concluido(estado) && estado.estudadoBaseMs > 0;
  const fase = estado && !concluido(estado) ? FASES[estado.faseIdx] : null;
  const restanteBruto = estado ? restanteMs(estado, agora) : 0;
  const restante = duracaoFaseAtual(estado) > 0
    ? Math.min(restanteBruto, duracaoFaseAtual(estado)) : restanteBruto;
  const estudado = estado ? estudadoMs(estado, agora) : 0;
  const faltando = estado ? faltandoMs(estado, agora) : META_MS;
  const corBase = CORES[fim ? "fim" : !fase ? "parado" : estado && !estado.rodando ? "parado" : fase.tipo];
  // Últimos 10min do bloco: cor esquenta âmbar→laranja→vermelho e pulsa.
  const alerta10 = emAlerta10Min(fase?.tipo ?? null, !!estado?.rodando, restante);
  const corAlerta = alerta10 ? corAlerta10Min(restante) : null;
  const cor = corAlerta ? { ...corBase, anel: corAlerta } : corBase;
  // Esfera esquentando: corpo inteiro muda de cor ao longo do bloco
  // (rodando ou pausado; editar p/ 0:10 já mostra bola de fogo).
  const calor = calorEsfera(fim ? null : fase?.tipo ?? null, restante,
    fase && estado ? duracaoFase(estado.faseIdx) : 0);
  const fracaoFase = fase ? 1 - restante / duracaoFase(estado!.faseIdx) : fim ? 1 : 0;
  const fracaoMeta = estudado / META_MS;

  // anel de progresso (SVG)
  const R = 36, CIRC = 2 * Math.PI * R;
  const icone = fim ? <CheckCircle2 size={18}/> : fase?.tipo === "pausa" ? <Coffee size={18}/>
    : fase?.tipo === "reta-final" ? <Flag size={18}/> : fase ? <BookOpen size={18}/> : <Timer size={18}/>;

  // Fundo flat no tema: gradiente violeta discreto, sem o brilho
  // glossy azul. O esquentar continua: conforme o calor sobe, o tom
  // migra violeta -> magenta -> laranja; no último minuto entram as
  // chamas e o fundo de fogo do calorEsfera. Pausa esfria em verde.
  const fundoBolinha = calor.chamas ? calor.fundo
    : fase?.tipo === "pausa" ? "linear-gradient(145deg, #0d9488, #115e59)"
    : calor.nivel > 0.5 ? "linear-gradient(145deg, #d946ef, #86198f)"
    : calor.nivel > 0.32 ? "linear-gradient(145deg, #a855f7, #6b21a8)"
    : "linear-gradient(145deg, #7c3aed, #4c1d95)";
  const sombraBolinha = calor.chamas || alerta10 ? calor.brilho
    : "0 8px 22px rgba(76,29,149,0.38)";
  // Bola gigante: mesmo flat roxo escuro (conteúdo claro por cima),
  // esquentando junto no fim do bloco — sem radial glossy.
  const fundoBolaGigante = calor.chamas ? calor.fundoBola
    : fase?.tipo === "pausa" ? "linear-gradient(160deg, #134e4a, #042f2e)"
    : calor.nivel > 0.5 ? "linear-gradient(160deg, #701a75, #3b0764)"
    : "linear-gradient(160deg, #4c1d95, #2e1065)";

  const tam = tamAtual();
  const vw = typeof window !== "undefined" ? window.innerWidth : 400;
  const vh = typeof window !== "undefined" ? window.innerHeight : 700;
  const reservaInferior = vw >= 1024 ? 104 : 116;
  // Bola gigante: quase a largura da tela no celular, proporcional no
  // desktop centrada na área de conteúdo (fora da sidebar), sempre
  // acima do menu inferior. Cresce a partir da bolinha.
  const deslocSidebar = vw >= 1024 ? larguraSidebar : 0;
  const diametro = Math.max(280, Math.min(vw - deslocSidebar - 24, vh - reservaInferior - 24, 400));
  const bolaLeft = deslocSidebar + Math.max(8, (vw - deslocSidebar - diametro) / 2);
  const bolaTop = Math.max(8, (vh - reservaInferior - diametro) / 2);
  const painelPos = {
    left: Math.min(Math.max(deslocSidebar + 8, posClamp.x + tam / 2 - 128), Math.max(deslocSidebar + 8, vw - 264)),
    top: posClamp.y > vh / 2 ? undefined : posClamp.y + tam + 10,
    bottom: posClamp.y > vh / 2 ? vh - posClamp.y + 10 : undefined,
  } as React.CSSProperties;

  const interruptor = (rotulo: string, ligado: boolean, aoMudar: () => void) => (
    <button type="button" role="switch" aria-checked={ligado} aria-label={rotulo} onClick={aoMudar}
      className="flex items-center gap-2 text-sm font-medium text-slate-700">
      <span className={`relative h-6 w-11 shrink-0 rounded-full transition ${ligado ? "bg-violet-600" : "bg-slate-300"}`}>
        <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${ligado ? "left-[22px]" : "left-0.5"}`}/>
      </span>{rotulo}
    </button>
  );

  const secaoAlertas = (
    <div className="flex flex-col items-center gap-2.5 text-center">
      <button onClick={testarAlerta}
        className="flex items-center gap-1.5 rounded-full bg-amber-500 px-4 py-2 text-xs font-bold text-white hover:bg-amber-600">
        <Volume2 size={14}/> Testar alerta agora
      </button>
      <div className="flex items-center justify-center gap-4">
        {interruptor("Som", prefs.som, () => mudarPrefs({ som: !prefs.som }))}
      </div>
      <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
        Avisar antes
        <select aria-label="Avisar quantos minutos antes do fim do bloco" value={prefs.avisoMin}
          onChange={e => mudarPrefs({ avisoMin: Number(e.target.value) })}
          className="rounded-full border border-slate-200 bg-white px-2 py-1 text-xs font-semibold text-slate-800">
          <option value={0}>não</option>
          <option value={1}>1 min</option>
          <option value={5}>5 min</option>
          <option value={10}>10 min</option>
        </select>
      </label>
      <p className="text-[11px] leading-4 text-slate-500">No simulado fica silencioso.</p>
    </div>
  );

  const campoPilula = "min-w-0 flex-1 rounded-full border border-slate-200 px-3 py-2 text-center text-sm text-slate-800";
  const botaoPilula = "shrink-0 rounded-full bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-700";
  const secaoEditar = !fim ? (
    <div className="flex w-full flex-col items-center gap-2">
      <div className="flex w-full gap-1.5">
        <input value={editFalta} onChange={e => setEditFalta(e.target.value)}
          inputMode="numeric" placeholder="Falta: mm:ss"
          aria-label="Editar quanto falta neste bloco, em minutos e segundos" className={campoPilula}/>
        <button onClick={() => aplicarFaltaBloco(parseTempo(editFalta))} className={botaoPilula}>Aplicar</button>
      </div>
      <button onClick={() => aplicarFaltaBloco(10 * 1000)}
        className="w-full rounded-full border border-amber-300 bg-amber-50 py-2 text-xs font-semibold text-amber-900 hover:bg-amber-100">
        Adiantar p/ faltar 0:10
      </button>
      <div className="flex w-full gap-1.5">
        <input value={editEstudado} onChange={e => setEditEstudado(e.target.value)}
          inputMode="numeric" placeholder="Já estudado: min"
          aria-label="Editar total já estudado, em minutos ou horas e minutos" className={campoPilula}/>
        <button onClick={aplicarEstudado} className={botaoPilula}>Aplicar</button>
      </div>
      {erroEdicao && <p role="alert" className="text-center text-[11px] font-medium text-red-700">{erroEdicao}</p>}
    </div>
  ) : null;

  return <>
    {/* barra inferior persistente da sessão: disciplina do planejamento,
        relógio da sessão, total estudado e ações rápidas. O círculo
        redondo continua arrastável por cima, sem duplicar o controle:
        clicar no relógio da barra abre o mesmo painel do círculo. */}
    <div onMouseEnter={()=>setBarraRecolhida(false)} onFocus={()=>setBarraRecolhida(false)}
         className="barra-rodape fixed bottom-0 right-0 z-30 hidden border-t border-slate-200 bg-white/95 backdrop-blur transition-all duration-500 lg:block"
         style={{ paddingBottom: "env(safe-area-inset-bottom)", left: larguraSidebar,
           transform: recolherBarraAuto && barraRecolhida ? "translateY(calc(100% - 12px))" : "none" }}>
      {recolherBarraAuto && barraRecolhida &&
        <div className="mx-auto -mt-0 h-1.5 w-16 rounded-full bg-violet-400/70" aria-hidden/>}
      <div className="flex items-center gap-4 px-5 py-2.5">
        <div className="min-w-0 flex-1">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Para estudar
          </div>
          <div className="truncate text-sm font-bold text-slate-900">
            {disciplinaAtual || "Sessão de estudos"}
          </div>
        </div>
        <button onClick={alternarPainel}
          aria-label="Abrir painel do cronômetro de estudos"
          className="flex shrink-0 items-center gap-2 rounded-xl bg-slate-100 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-200">
          <Timer size={16}/> Cronômetro
        </button>
        <div className="shrink-0 text-sm text-slate-500">
          Hoje: <b className="text-slate-900">{fmtHoras(estudado)}</b>
          <span className="text-slate-400"> / 3h</span>
        </div>
        {onQuestao && <button onClick={onQuestao}
          className="flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-violet-50">
          <ListChecks size={16}/> Questão</button>}
        {onRevisao && <button onClick={onRevisao}
          className="flex shrink-0 items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-violet-50">
          <RotateCcw size={16}/> Flashcard</button>}
      </div>
    </div>
    {/* círculo flutuante */}
    <button type="button" aria-label={fase
        ? `Cronômetro de estudos: ${fase.rotulo}, faltam ${fmtRelogio(restante)} do bloco e ${fmtHoras(faltando)} de estudo. Toque para detalhes, arraste para mover.`
        : "Cronômetro de estudos de 3 horas. Toque para abrir, arraste para mover."}
      onPointerDown={aoPressionar} onPointerMove={aoMover}
      onPointerUp={aoSoltar} onPointerCancel={aoSoltar}
      onContextMenu={e => e.preventDefault()}
      aria-hidden={modalExterno || painel} tabIndex={modalExterno || painel ? -1 : 0}
      className={`cronometro-circulo fixed z-40 select-none rounded-full ring-1 ring-violet-300/50 transition-[opacity,transform] duration-200 ${painel || modalExterno ? "pointer-events-none scale-75 opacity-0" : ""} ${arrastando ? "scale-110 cursor-grabbing" : "cursor-pointer"} ${alerta10 && !modalExterno ? "cronometro-alerta10" : ""} ${explosao && !painel ? "cronometro-explodindo" : ""}`}
      style={{ left: posClamp.x, top: posClamp.y, width: tam, height: tam, touchAction: "none",
        background: fundoBolinha, boxShadow: sombraBolinha,
        ...(alerta10 ? { animationDuration: `${pulsoAlertaSeg(restante)}s` } : {}) }}>
      {calor.chamas && fase && <span aria-hidden className="esfera-chamas"/>}
      <span aria-hidden className="cronometro-ponteiros">
        <span className="ponteiro ponteiro-hora"/><span className="ponteiro ponteiro-minuto"/><span className="ponteiro-centro"/>
      </span>
      <svg viewBox="0 0 84 84" className="cronometro-anel absolute inset-0 h-full w-full -rotate-90">
        <circle cx="42" cy="42" r={R} fill="none" strokeWidth="6" stroke="rgba(255,255,255,0.35)"/>
        <circle cx="42" cy="42" r={R} fill="none" stroke="rgba(255,255,255,0.95)" strokeWidth="6"
          strokeLinecap="round" strokeDasharray={CIRC}
          strokeDashoffset={CIRC * (1 - Math.min(1, Math.max(0, fracaoFase)))}
          style={{ transition: "stroke-dashoffset .5s linear, stroke .3s" }}/>
      </svg>
      <span className="cronometro-miolo absolute inset-0 flex flex-col items-center justify-center gap-0.5 px-1 text-center">
        <span className="text-white">{icone}</span>
        <span className="whitespace-nowrap font-mono font-bold leading-none text-white"
          style={{ fontSize: tam < 70 ? 12.5 : 14 }}>
          {fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h"}
        </span>
        <span className="whitespace-nowrap font-semibold uppercase tracking-wide text-white/85"
          style={{ fontSize: tam < 70 ? 9 : 11 }}>
          {fim ? "fechado" : fase ? (estado!.rodando ? fase.tipo === "pausa" ? "pausa" : fase.tipo === "reta-final" ? "reta final" : "estudo" : "pausado") : "estudar"}
        </span>
      </span>
      {aviso && <span className="absolute -right-1 -top-1 h-3.5 w-3.5 animate-ping rounded-full bg-amber-400"/>}
    </button>

    {/* aviso de transição */}
    {aviso && !painel && !modalExterno && (
      <div role="status" className="fixed z-40 w-[min(16rem,calc(100vw-16px))] rounded-2xl bg-slate-900 px-4 py-3 text-sm font-medium leading-5 text-white shadow-xl"
        style={{ left: painelPos.left, top: painelPos.top, bottom: painelPos.bottom }}>
        {aviso}
      </div>
    )}

    {/* painel ao clicar: a bolinha cresce virando bola gigante */}
    {painel && <>
      <div aria-hidden onClick={fecharPainel}
        className="fixed inset-0 z-[60] bg-slate-950/45 backdrop-blur-[2px]"/>
      <div role="dialog" aria-label="Cronômetro de estudos" data-cronometro-painel
        className={`cronometro-painel ${fechandoPainel ? "cronometro-painel-fechando" : ""} bola-calor fixed z-[70] overflow-hidden rounded-full shadow-[0_24px_60px_rgba(2,6,23,0.55)] ring-1 ring-white/40`}
        style={{ left: bolaLeft, top: bolaTop, width: diametro, height: diametro,
          background: fundoBolaGigante,
          boxShadow: calor.chamas ? calor.brilho : "0 24px 60px rgba(46,16,101,0.5)",
          transformOrigin: `${posClamp.x + tam / 2 - bolaLeft}px ${posClamp.y + tam / 2 - bolaTop}px` }}>
        <svg viewBox="0 0 100 100" className="pointer-events-none absolute inset-0 h-full w-full -rotate-90" aria-hidden>
          <circle cx="50" cy="50" r="48.2" fill="none" strokeWidth="1.6" stroke="rgba(255,255,255,0.22)"/>
          <circle cx="50" cy="50" r="48.2" fill="none" stroke={cor.anel} strokeWidth="1.6"
            strokeLinecap="round" strokeDasharray={2 * Math.PI * 48.2}
            strokeDashoffset={2 * Math.PI * 48.2 * (1 - Math.min(1, Math.max(0, fracaoFase)))}
            style={{ transition: "stroke-dashoffset .5s linear, stroke .3s" }}/>
        </svg>
        <button aria-label="Fechar painel" onClick={fecharPainel}
          className="absolute left-1/2 top-[5%] z-10 grid h-8 w-8 -translate-x-1/2 place-items-center rounded-full bg-slate-100 text-slate-500 shadow hover:bg-slate-200"><X size={16}/></button>
        {/* conteúdo inscrito no quadrado central do círculo (64%):
            nada encosta na curvatura, topo/base mais estreitos */}
        <div className="bola-conteudo absolute left-1/2 top-1/2 flex max-h-[78%] w-[72%] -translate-x-1/2 -translate-y-1/2 flex-col items-center overflow-y-auto overscroll-contain py-1 text-center"
          style={{ fontSize: Math.max(13, Math.min(16, diametro * 0.038)) }}>
          <div className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">Cronômetro</div>
          <div className="mt-0.5 max-w-full text-balance text-sm font-bold leading-snug text-slate-900">
            {fim ? "Sessão concluída" : fase ? fase.rotulo : "Meta: 3h líquido"}
          </div>
          <div className={`mt-1 font-mono font-bold leading-none ${cor.texto}`}
            style={{ fontSize: Math.max(30, Math.min(44, diametro * 0.105)), ...(corAlerta ? { color: corAlerta } : {}) }}>
            {fim ? "3h00" : fase ? fmtRelogio(restante) : "3h00"}
          </div>
          <div className="mt-1 text-[11px] font-medium text-slate-500">
            {semSessao && !fim ? "50 + 10 + 50 + 10 + 50 + 30"
              : `Feito ${fmtHoras(estudado)} · falta ${fmtHoras(faltando)}`}
          </div>
          {disciplinaAtual && <div className="mt-0.5 max-w-full truncate text-[11px] font-semibold text-slate-600">
            {disciplinaAtual}</div>}
          <div className="mt-2 flex flex-wrap justify-center gap-1" aria-label="Fases da sessão">
            {FASES.map((f, i) => (
              <span key={i} className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                estado && !fim && i === estado.faseIdx ? "bg-violet-600 text-white"
                : estado && (fim || i < estado.faseIdx) ? "bg-emerald-100 text-emerald-800"
                : "bg-slate-100 text-slate-500"}`}>
                {f.minutos}{f.tipo === "pausa" ? " pausa" : ""}
              </span>))}
          </div>
          <div className="mt-2 h-2 w-[86%] overflow-hidden rounded-full bg-slate-100" aria-hidden>
            <div className={`h-full rounded-full ${cor.fundo} transition-all duration-500`}
              style={{ width: `${Math.round(fracaoMeta * 100)}%`,
                ...(corAlerta ? { backgroundColor: corAlerta } : {}) }}/>
          </div>
          {aviso && <p role="status" className="mt-2 w-full rounded-full bg-amber-50 px-3 py-1.5 text-[11px] font-medium leading-4 text-amber-900">{aviso}</p>}

          {vistaBola === "principal" && <>
            {semSessao && !fim && (
              <button onClick={iniciar}
                className="mt-3 flex w-[92%] items-center justify-center gap-2 rounded-full bg-violet-600 py-2.5 text-sm font-semibold text-white hover:bg-violet-700">
                <Play size={16}/> Iniciar sessão de 3h
              </button>
            )}
            {!semSessao && !fim && estado && (
              <div className="mt-3 flex w-full justify-center gap-1.5">
                <span className="flex flex-1 items-center justify-center rounded-full bg-slate-100 px-2 py-2 text-[11px] font-semibold text-slate-600">
                  {estado.rodando ? "Contando" : "Pausado"}</span>
                {fase?.tipo === "pausa"
                  ? <button onClick={() => salvar(pularPausa(estado, Date.now()))}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-full bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700">
                      <SkipForward size={14}/> Pular pausa</button>
                  : <button onClick={encerrar}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-full border border-red-200 py-2 text-xs font-semibold text-red-700 hover:bg-red-50">
                      <Square size={14}/> Encerrar</button>}
              </div>
            )}
            {fim && (
              <button onClick={iniciar}
                className="mt-3 flex w-[92%] items-center justify-center gap-2 rounded-full bg-emerald-600 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700">
                <Play size={16}/> Nova sessão de 3h
              </button>
            )}
          </>}
          {vistaBola === "editar" && <div className="mt-3 w-full">{secaoEditar}</div>}
          {vistaBola === "alertas" && <div className="mt-3 w-full">{secaoAlertas}</div>}

          {!semSessao && !fim && estado && (
            estado.rodando
              ? <button onClick={() => { creditarEstudo(estado, Date.now()); salvar(pausar(estado, Date.now())); }}
                  className="mt-3 flex shrink-0 items-center gap-1.5 rounded-full border border-slate-300 bg-white px-5 py-2 text-xs font-bold text-slate-800 hover:bg-slate-50">
                  <Pause size={14}/> Pausar</button>
              : <button onClick={() => salvar(retomar(estado, Date.now()))}
                  className="mt-3 flex shrink-0 items-center gap-1.5 rounded-full bg-violet-600 px-5 py-2 text-xs font-bold text-white hover:bg-violet-700">
                  <Play size={14}/> Retomar</button>)}
          <div className="mt-2.5 flex shrink-0 rounded-full bg-slate-100 p-1" role="tablist" aria-label="Seções do cronômetro">
            {([["principal", "Tempo"], ["editar", "Editar"], ["alertas", "Alertas"]] as const).map(([v, rotulo]) => (
              <button key={v} role="tab" aria-selected={vistaBola === v}
                onClick={() => setVistaBola(v)}
                className={`rounded-full px-3 py-1.5 text-[11px] font-semibold transition ${vistaBola === v ? "bg-slate-900 text-white" : "text-slate-600 hover:text-slate-900"}`}>
                {rotulo}
              </button>
            ))}
          </div>
        </div>
      </div>
    </>}

    {/* explosão ao zerar o bloco (~3s): clarão, bola de fogo
        expandindo, ondas, partículas/faíscas e fumaça subindo;
        depois a bolinha recompõe esfriando e o descanso conta */}
    {explosao && (
      <div key={explosao.id} aria-hidden className="pointer-events-none fixed inset-0 z-40 overflow-hidden">
        <span className="explosao-clarao" style={{ left: explosao.cx, top: explosao.cy,
          width: explosao.raio * 3.2, height: explosao.raio * 3.2 }}/>
        <span className="explosao-bola-fogo" style={{ left: explosao.cx, top: explosao.cy,
          width: explosao.raio * 2, height: explosao.raio * 2 }}/>
        <span className="explosao-onda" style={{ left: explosao.cx, top: explosao.cy,
          width: explosao.raio * 2, height: explosao.raio * 2 }}/>
        <span className="explosao-onda explosao-onda-2" style={{ left: explosao.cx, top: explosao.cy,
          width: explosao.raio * 2, height: explosao.raio * 2 }}/>
        <span className="explosao-onda explosao-onda-3" style={{ left: explosao.cx, top: explosao.cy,
          width: explosao.raio * 2, height: explosao.raio * 2 }}/>
        {Array.from({ length: 42 }, (_, i) => {
          const ang = (i / 42) * Math.PI * 2 + (i % 7) * 0.11;
          const dist = explosao.raio * (1.9 + ((i * 37) % 11) / 4.2);
          const cores = ["#f59e0b", "#f97316", "#ef4444", "#fbbf24", "#fff7ed"];
          const faisca = i % 3 === 0;
          return <span key={i} className={faisca ? "explosao-faisca" : "explosao-particula"} style={{
            left: explosao.cx, top: explosao.cy,
            width: faisca ? 14 + (i % 4) * 5 : 4 + (i % 4) * 2,
            height: faisca ? 2 : 4 + (i % 4) * 2,
            backgroundColor: cores[i % cores.length],
            ["--dx" as any]: `${Math.cos(ang) * dist}px`,
            ["--dy" as any]: `${Math.sin(ang) * dist + explosao.raio * 0.85}px`,
            ["--rot" as any]: `${(ang * 180) / Math.PI}deg`,
            animationDelay: `${(i % 8) * 26}ms`,
          }}/>;
        })}
        {Array.from({ length: 11 }, (_, i) => {
          const desvio = ((i * 53) % 9 - 4) * explosao.raio * 0.22;
          return <span key={`f${i}`} className="explosao-fumaca" style={{
            left: explosao.cx + desvio, top: explosao.cy,
            width: explosao.raio * (0.9 + (i % 4) * 0.35),
            height: explosao.raio * (0.9 + (i % 4) * 0.35),
            ["--dx" as any]: `${desvio * 1.6}px`,
            ["--dy" as any]: `${-explosao.raio * (1.7 + (i % 5) * 0.4)}px`,
            animationDelay: `${380 + i * 130}ms`,
          }}/>;
        })}
      </div>
    )}
  </>;
}
