"use client";
// Cronômetro de estudos flutuante e redondo: anel de progresso ao redor do
// tempo, cores por fase (estudo azul, pausa verde, reta final âmbar),
// clique curto abre o painel; arrastar move na hora e, ao soltar com
// força, a bolinha segue com inércia quicando nas bordas até parar
// (posição final salva). Estado por timestamps: recarregar não perde tempo.
import { useCallback, useEffect, useRef, useState } from "react";
import { Play, Pause, X, SkipForward, Square, Coffee, BookOpen, Flag, CheckCircle2, Timer, Volume2, VolumeX, Pencil, Maximize2, Minimize2, Settings2, Crosshair, ChevronDown, PictureInPicture2 } from "lucide-react";
import {
  FASES, META_MS, avancar, concluido, corAlerta10Min, duracaoFase, fasesDe, metaDe,
  CONFIG_TIMER_PADRAO, configTimerValida, fasesDaConfig, metaDaConfig,
  EXPLOSAO_MS, calorEsfera, editarEstudado, editarRestanteBloco, emAlerta10Min, estadoValido, estudadoMs,
  faltandoMs, fmtHoras, fmtRelogio, pulsoAlertaSeg,
  fraseAvisoAntecipado, novoCronometro, parseTempo, pausar, pularPausa,
  restanteMs, retomar, type EstadoCronometro, type FaseTipo, type ConfigTimer, type SomAmbiente,
} from "../lib/cronometro";
import {
  LARGURA_SIDEBAR, VELOCIDADE_MIN_INERCIA, limitarPosicao, limitesAreaUtil, passoFisica,
  resgatarPosicao, velocidadeDoArrasto,
  type Limites, type Ponto,
} from "../lib/bolinhaFisica";
import { concluidosCronograma, naoEstudouCronograma, registrosNaoEstudouCronograma, sessaoDeDiaEncerrado } from "../lib/cronograma";

const CHAVE = "bancoiq_cronometro_estudos";
// v2: posição legada (meio da tela/fora da borda) não é herdada;
   // a bolinha renasce no dock seguro e a escolha nova é respeitada.
const CHAVE_POS = "bancoiq_cronometro_pos_v2";
const CHAVE_PREFS = "bancoiq_cronometro_alertas";
const CHAVE_RECOLHIDA = "bancoiq_cronometro_recolhida";

interface PrefsAlerta { som: boolean; avisoMin: number } // avisoMin 0 = sem aviso antecipado
const PREFS_PADRAO: PrefsAlerta = { som: true, avisoMin: 5 };
const TAM = 86;          // diâmetro no desktop: tempo + rótulo cabem sem corte
const TAM_MOBILE = 74;   // diâmetro real no celular (sem scale: arrasto 1:1)

// Dock inicial/reset: canto inferior direito COM respiro acima do
// rodapé/menu inferior (a lib pousava colada na reserva, sobre o
// conteúdo/botões do fim da tela). O pouso seguro desvia daí se
// ainda houver clicável embaixo.
function posicaoDockSegura(vw: number, vh: number, tam: number, larguraSidebar: number): Ponto {
  const reserva = vw >= 1024 ? 120 : 132; // rodapé flutuante/menu + respiro
  return limitarPosicao({ x: vw - tam - 16, y: vh - reserva - tam },
    limitesAreaUtil(vw, vh, tam, larguraSidebar));
}
// Posição salva fora da área útil volta para o dock seguro (não para
// o dock colado da lib); dentro da área, respeita a escolha.
function resgatarSegura(pos: Ponto, vw: number, vh: number, tam: number, larguraSidebar: number): Ponto {
  const r = resgatarPosicao(pos, vw, vh, tam, larguraSidebar);
  return r.x !== pos.x || r.y !== pos.y
    ? posicaoDockSegura(vw, vh, tam, larguraSidebar) : r;
}

const tamAtual = () => (typeof window !== "undefined" && window.innerWidth < 640 ? TAM_MOBILE : TAM);

// v17.22i: rotulo curto SO na lista do seletor de disciplina. A lista
// nativa do <select> cresce ate o nome mais longo e vazava da tela
// cortando o comeco das opcoes (auditoria 22/12, mesmo apos fonte
// menor na v17.22h). O valor guardado segue o nome inteiro; o titulo
// do campo mostra o nome completo. Bolinha/arrasto intocados.
const ROTULO_CURTO_DISCIPLINA: Record<string, string> = {
  "Conhecimentos Jurídicos e Institucionais": "Jurídicos e Institucionais",
  "Administração Pública Aplicada às Defensorias": "Administração Pública",
  "Direito da Criança, do Adolescente, do Idoso, da Pessoa com Deficiência, da Mulher e da Pessoa em Situação de Rua": "Grupos Vulneráveis",
};
const rotuloDisciplinaCurto = (d: string): string => {
  const curto = ROTULO_CURTO_DISCIPLINA[d] || d;
  return curto.length > 34 ? `${curto.slice(0, 33).trimEnd()}…` : curto;
};

const CORES: Record<FaseTipo | "fim" | "parado", { anel: string; texto: string; fundo: string }> = {
  estudo:      { anel: "#8b5cf6", texto: "text-violet-700",  fundo: "bg-violet-600" },
  pausa:       { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  "reta-final":{ anel: "#f59e0b", texto: "text-amber-700",   fundo: "bg-amber-500" },
  fim:         { anel: "#10b981", texto: "text-emerald-700", fundo: "bg-emerald-600" },
  parado:      { anel: "#a78bfa", texto: "text-violet-700",  fundo: "bg-violet-500" },
};

// Paleta escolhida pelo usuário (Ajustes): muda bolinha, painel e
// barra sem tocar em arrasto/funções. "roxo" é o padrão de sempre.
const PALETA_CRONOMETRO = [
  { id: "roxo", nome: "Roxo", cor: "#7c3aed" },
  { id: "azul", nome: "Azul", cor: "#2563eb" },
  { id: "verde", nome: "Verde", cor: "#059669" },
  { id: "rosa", nome: "Rosa", cor: "#db2777" },
  { id: "laranja", nome: "Laranja", cor: "#ea580c" },
  { id: "vermelho", nome: "Vermelho", cor: "#dc2626" },
  { id: "ciano", nome: "Ciano", cor: "#0891b2" },
  { id: "preto", nome: "Preto", cor: "#1f2937" },
] as const;
const corCronometro = (escolha: string) =>
  PALETA_CRONOMETRO.find(c => c.id === escolha)?.cor
  || (/^#[0-9a-fA-F]{6}$/.test(escolha) ? escolha : "#7c3aed");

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

// Voz do aviso (navegador, pt-BR, neutra): só quando o John liga.
function falarAviso(texto: string) {
  try {
    const u = new SpeechSynthesisUtterance(texto);
    u.lang = "pt-BR"; u.rate = 1; u.pitch = 1;
    const voz = window.speechSynthesis.getVoices()
      .find(v => v.lang.toLowerCase().startsWith("pt"));
    if (voz) u.voice = voz;
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(u);
  } catch {}
}

// Janela flutuante fora da página (Document Picture-in-Picture):
// no Chrome/Edge de desktop ela fica por cima de outras abas e
// programas, acompanhando o John nas pausas. Celular e outros
// navegadores não permitem flutuar sobre outros apps: aí o
// acompanhamento é título da guia + som/voz + notificação.
const pipSuportadoNesteNavegador = () =>
  typeof window !== "undefined" && "documentPictureInPicture" in window;
const CHAVE_NOTIFICACOES = "bancoiq_timer_notificacoes";
function notificarNavegador(titulo: string, corpo: string) {
  try {
    if (!("Notification" in window) || Notification.permission !== "granted") return;
    if (localStorage.getItem(CHAVE_NOTIFICACOES) !== "1") return;
    const n = new Notification(titulo, { body: corpo, tag: "bancoiq-cronometro" });
    n.onclick = () => { try { window.focus(); n.close(); } catch {} };
  } catch {}
}

// Som ambiente enquanto estuda, 100% sintetizado (ruído filtrado):
// chuva, ondas, ventilador, ruído branco e marrom. Sem arquivo,
// sem custo, volume controlado; para na pausa e ao pausar.
interface SomAmbienteAtivo { parar: () => void; ganho: GainNode }
function iniciarSomAmbiente(tipo: SomAmbiente, volume: number): SomAmbienteAtivo | null {
  try {
    desbloquearSom();
    if (!ctxAlerta || tipo === "nenhum") return null;
    const ctx = ctxAlerta;
    const dur = 4, buffer = ctx.createBuffer(1, ctx.sampleRate * dur, ctx.sampleRate);
    const d = buffer.getChannelData(0);
    let ultimo = 0;
    for (let i = 0; i < d.length; i++) {
      const branco = Math.random() * 2 - 1;
      ultimo = (ultimo + 0.02 * branco) / 1.02;
      d[i] = (tipo === "branco" || tipo === "chuva") ? branco * 0.55 : ultimo * 3.2;
    }
    const fonte = ctx.createBufferSource(); fonte.buffer = buffer; fonte.loop = true;
    const filtro = ctx.createBiquadFilter();
    const ganho = ctx.createGain();
    const base = Math.max(0, Math.min(1, volume / 100)) * 0.22;
    ganho.gain.setValueAtTime(0.0001, ctx.currentTime);
    ganho.gain.exponentialRampToValueAtTime(Math.max(0.0002, base), ctx.currentTime + 1.2);
    const extras: AudioNode[] = [];
    if (tipo === "chuva") { filtro.type = "lowpass"; filtro.frequency.value = 1400; }
    else if (tipo === "ondas") {
      filtro.type = "lowpass"; filtro.frequency.value = 520;
      const lfo = ctx.createOscillator(), lfoGanho = ctx.createGain();
      lfo.frequency.value = 0.09; lfoGanho.gain.value = base * 0.75;
      lfo.connect(lfoGanho); lfoGanho.connect(ganho.gain); lfo.start(); extras.push(lfo);
    } else if (tipo === "ventilador") {
      filtro.type = "bandpass"; filtro.frequency.value = 320; filtro.Q.value = 0.6;
      const lfo = ctx.createOscillator(), lfoGanho = ctx.createGain();
      lfo.frequency.value = 11; lfoGanho.gain.value = base * 0.28;
      lfo.connect(lfoGanho); lfoGanho.connect(ganho.gain); lfo.start(); extras.push(lfo);
    } else if (tipo === "marrom") { filtro.type = "lowpass"; filtro.frequency.value = 420; }
    else { filtro.type = "highpass"; filtro.frequency.value = 120; }
    fonte.connect(filtro); filtro.connect(ganho); ganho.connect(ctx.destination);
    fonte.start();
    return { ganho, parar: () => {
      try { ganho.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.6);
        window.setTimeout(() => { try { fonte.stop(); } catch {}
          extras.forEach(n => { try { (n as OscillatorNode).stop(); } catch {} }); }, 700);
      } catch {}
    } };
  } catch { return null; }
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
  e && !concluido(e) ? duracaoFase(e.faseIdx, fasesDe(e)) : 0;

export default function CronometroEstudos({ silencioso = false, disciplinaAtual = "", disciplinas = [], larguraSidebar = LARGURA_SIDEBAR, dono = "visitante", recolherBarraAuto = false, api = "", authToken = "" }: {
  silencioso?: boolean; disciplinaAtual?: string; disciplinas?: string[];
  recolherBarraAuto?: boolean;
  onQuestao?: (disciplina: string) => void; onRevisao?: () => void;
  larguraSidebar?: number; dono?: string; api?: string; authToken?: string;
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
  // Aviso é transitório: some sozinho em 10s (antes "Onde você parou"
  // ficava para sempre cobrindo a leitura) e tem X para fechar na hora.
  useEffect(() => {
    if (!aviso) return;
    const t = window.setTimeout(() => setAviso(""), 10000);
    return () => window.clearTimeout(t);
  }, [aviso]);
  const [arrastando, setArrastando] = useState(false);
  // Recolhida: vira um botãozinho na borda (não tampa conteúdo);
  // o timer continua contando e o toque expande de volta.
  const [recolhida, setRecolhida] = useState(false);
  const recolhidaRef = useRef(false);
  const modalExternoRef = useRef(false);
  const cliqueSuprimidoAte = useRef(0);
  const [posViva, setPosViva] = useState<Ponto | null>(null);
  const [prefs, setPrefs] = useState<PrefsAlerta>(PREFS_PADRAO);
  const [editFalta, setEditFalta] = useState("");
  const [editEstudado, setEditEstudado] = useState("");
  const [erroEdicao, setErroEdicao] = useState("");
  const [vistaBola, setVistaBola] = useState<"principal" | "editar" | "alertas" | "ajustes">("principal");
  const [config, setConfig] = useState<ConfigTimer>(CONFIG_TIMER_PADRAO);
  const configRef = useRef(config); configRef.current = config;
  const [disciplinaSel, setDisciplinaSel] = useState("");
  const [telaCheia, setTelaCheia] = useState(false);
  const [pipAberto, setPipAberto] = useState(false);
  const [pipSuportado, setPipSuportado] = useState(false);
  const [notificacoes, setNotificacoes] = useState(false);
  const pipJanelaRef = useRef<Window | null>(null);
  const pipElsRef = useRef<{ tempo: HTMLElement; fase: HTMLElement;
    disciplina: HTMLElement; botao: HTMLButtonElement; barra: HTMLElement } | null>(null);
  const acaoPipRef = useRef<() => void>(() => {});
  const [saidasFoco, setSaidasFoco] = useState(0);
  const ambienteRef = useRef<SomAmbienteAtivo | null>(null);
  const ambienteTipoRef = useRef<SomAmbiente>("nenhum");
  const tituloOriginalRef = useRef<string | null>(null);
  const mudarConfig = useCallback((p: Partial<ConfigTimer>) => {
    setConfig(atual => {
      const novo = configTimerValida({ ...atual, ...p });
      try { localStorage.setItem(`bancoiq_timer_config_${dono}`, JSON.stringify(novo)); } catch {}
      return novo;
    });
  }, [dono]);
  const disciplinaTimer = disciplinaSel || estado?.disciplina || disciplinaAtual || "Sessão de estudos";
  const [barraRecolhida, setBarraRecolhida] = useState(false);
  const fecharBtnRef = useRef<HTMLButtonElement | null>(null);
  const mioloRef = useRef<HTMLDivElement | null>(null);
  const [temMaisAbaixo, setTemMaisAbaixo] = useState(false);
  const atualizarIndicadorRolagem = useCallback(() => {
    const el = mioloRef.current;
    setTemMaisAbaixo(!!el && el.scrollHeight - el.scrollTop - el.clientHeight > 8);
  }, []);
  // Escape fecha (tela cheia primeiro, depois o painel) e o foco vai
  // para o botão fechar ao abrir: teclado nunca fica preso no oval.
  useEffect(() => {
    if (!painel && !telaCheia) return;
    const aoTeclar = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.preventDefault();
      if (telaCheia) { setTelaCheia(false);
        if (document.fullscreenElement) void document.exitFullscreen().catch(() => {}); }
      else fecharPainel();
    };
    document.addEventListener("keydown", aoTeclar, true);
    return () => document.removeEventListener("keydown", aoTeclar, true);
  }, [painel, telaCheia, fecharPainel]);
  useEffect(() => {
    if (!painel) return;
    const t = window.setTimeout(() => {
      fecharBtnRef.current?.focus({ preventScroll: true });
      atualizarIndicadorRolagem();
    }, 60);
    return () => window.clearTimeout(t);
  }, [painel, atualizarIndicadorRolagem]);
  useEffect(() => {
    if (!painel) return;
    const t = window.setTimeout(atualizarIndicadorRolagem, 40);
    return () => window.clearTimeout(t);
  }, [painel, vistaBola, config, atualizarIndicadorRolagem]);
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
  const recolherEfetivo = recolherBarraAuto || config.recolherBarraAuto;
  useEffect(()=>{ // barra recolhe sozinha após 6s (preferência da conta/timer)
    if(!recolherEfetivo){ setBarraRecolhida(false); return; }
    const t=window.setTimeout(()=>setBarraRecolhida(true),6000);
    return ()=>window.clearTimeout(t);
  },[recolherEfetivo,barraRecolhida]);
  // Explosão ao zerar o bloco: id único por disparo (não repete), centro
  // capturado no momento (bolinha ou bola gigante) e some sozinha.
  const [explosao, setExplosao] = useState<{ id: number; cx: number; cy: number; raio: number } | null>(null);
  const explosaoTimer = useRef<number | null>(null);
  const estadoRef = useRef<EstadoCronometro | null>(null);
  const silenciosoRef = useRef(silencioso);
  silenciosoRef.current = silencioso;
  const painelRef = useRef(painel);
  painelRef.current = painel;
  recolhidaRef.current = recolhida;
  modalExternoRef.current = modalExterno;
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
    const p = posRef.current ?? posicaoDockSegura(window.innerWidth, window.innerHeight, tam, larguraSidebar);
    // painel aberto: explode no centro da bola gigante
    const painelAberto = painelRef.current;
    const vw = window.innerWidth, vh = window.innerHeight;
    const reserva = vw >= 1024 ? 104 : 116;
    const deslocSidebar = vw >= 1024 ? larguraSidebar : 0;
    const larguraCartao = Math.min(560, vw - deslocSidebar - 24);
    const miniX = p.x + tam / 2 < vw / 2 ? (vw >= 1024 ? larguraSidebar + 16 : 16) : vw - 62;
    const miniY = Math.min(Math.max(8, p.y), Math.max(8, vh - 54 - reserva));
    const cx = painelAberto ? deslocSidebar + (vw - deslocSidebar) / 2
      : recolhidaRef.current ? miniX + 23 : p.x + tam / 2;
    const cy = painelAberto ? (vh - reserva) / 2
      : recolhidaRef.current ? miniY + 23 : p.y + tam / 2;
    setExplosao({ id: Date.now(), cx, cy, raio: painelAberto ? Math.min(220, larguraCartao / 2) : recolhidaRef.current ? 23 : tam / 2 });
    if (explosaoTimer.current) window.clearTimeout(explosaoTimer.current);
    explosaoTimer.current = window.setTimeout(() => setExplosao(null), EXPLOSAO_MS + 250);
  }, [larguraSidebar]);

  // Alerta sonoro discreto e profissional (sem voz). Com `explodir`,
  // o som acompanha a animação de fim de bloco.
  const dispararAlerta = useCallback((tipo: FaseTipo | "fim" | "aviso", explodir = false) => {
    if (silenciosoRef.current) return; // simulado: só aviso visual
    const p = prefsRef.current, c = configRef.current;
    if (explodir) dispararExplosaoVisual();
    // Som ao completar pode ser desligado sem matar o aviso antecipado.
    const podeSom = p.som && (tipo === "aviso" || c.somCompletar);
    if (podeSom) { if (explodir) somExplosao(); else alertaSonoro(tipo); }
    else { try { navigator.vibrate?.([200, 90, 200]); } catch {} }
    if (tipo === "aviso" && c.vozAviso)
      falarAviso(fraseAvisoAntecipado(5));
    if (tipo === "fim" && c.vozAviso) falarAviso("Sessão de estudo concluída.");
    // Fora da página: notificação do navegador (só com permissão
    // dele, ligada nos Alertas) ao fim do bloco e da pausa.
    if (tipo === "pausa") notificarNavegador("Editalize · pausa",
      "Bloco concluído. Pausa de 10 minutos: levante-se e hidrate-se.");
    else if (tipo === "estudo" || tipo === "reta-final")
      notificarNavegador("Editalize · voltar ao estudo",
        tipo === "reta-final" ? "Reta final: 30 minutos para concluir."
          : "Pausa encerrada. Início do próximo bloco de estudo.");
    else if (tipo === "fim") notificarNavegador("Editalize · concluído",
      "Meta de estudo concluída. Parabéns!");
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
  // Sincronia por conta: pausar no PC, abrir logado no celular continua
  // fase/restante/disciplina. Visitante fica só local. Conflito: o
  // atualizadoEm mais recente vence, nunca zera.
  const logado = dono.startsWith("user:") && !!api && !!authToken;
  const tumuloRef = useRef(0); // quando encerrou (p/ não ressuscitar)
  const pushTimer = useRef<number | null>(null);
  const empurrar = useCallback((e: EstadoCronometro | null, quando: number) => {
    if (!logado) return;
    if (pushTimer.current) window.clearTimeout(pushTimer.current);
    const tentar = (tentativa: number) => {
      fetch(`${api}/cronometro`, { method: "PUT", keepalive: true,
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${authToken}` },
        body: JSON.stringify({ estado: e, atualizadoEm: quando }) })
        .then(async r => {
          if (!r.ok) throw new Error(String(r.status));
          return r.json();
        })
        .then(d => { // escrita perdeu p/ estado mais novo de outro aparelho: adota
          if (d && d.aceito === false && d.atualizadoEm > quando) {
            if (estadoValido(d.estado)) {
              const { estado: atual } = avancar(d.estado, Date.now());
              estadoRef.current = atual; setEstado(atual);
              try { localStorage.setItem(chaveEstado, JSON.stringify(atual)); } catch {}
            } else if (d.estado === null) {
              tumuloRef.current = d.atualizadoEm;
              estadoRef.current = null; setEstado(null);
              try { localStorage.removeItem(chaveEstado); } catch {}
            }
          }
        })
        .catch(() => {
          // Servidor acordando/rede oscilando não pode perder a
          // migração do estado pausado: tenta de novo sozinho.
          if (tentativa < 4) window.setTimeout(() => tentar(tentativa + 1), 1500 * (tentativa + 1));
        });
    };
    pushTimer.current = window.setTimeout(() => tentar(0), 150);
  }, [logado, api, authToken, chaveEstado]);
  const salvar = useCallback((e: EstadoCronometro | null, carimbar = true) => {
    const quando = Date.now();
    const final = e && carimbar ? { ...e, atualizadoEm: quando } : e;
    if (!final && carimbar) tumuloRef.current = quando;
    estadoRef.current = final; setEstado(final);
    try {
      if (final) localStorage.setItem(chaveEstado, JSON.stringify(final));
      else localStorage.removeItem(chaveEstado);
    } catch {}
    if (carimbar) empurrar(final, final?.atualizadoEm ?? quando);
  }, [chaveEstado, empurrar]);
  // Puxa o estado da conta ao entrar e ao voltar p/ a tela/periodicamente:
  // o mais recente (PC ou celular) vence.
  useEffect(() => {
    if (!logado) return;
    let vivo = true;
    const puxar = () => {
      fetch(`${api}/cronometro`, { headers: { Authorization: `Bearer ${authToken}` } })
        .then(r => r.ok ? r.json() : null)
        .then(d => {
          if (!vivo || !d) return;
          const local = estadoRef.current;
          // Migração: ele pulou/concluiu o dia ANTES da correção que
          // zerava ao pular (ou pulou em outro aparelho): sessão pausada
          // de dia já encerrado não ressuscita — encerra e sobe o
          // túmulo p/ limpar PC e celular. Histórico já creditado fica.
          const concluidos = concluidosCronograma(dono);
          const remotoVelho = estadoValido(d.estado)
            && sessaoDeDiaEncerrado(d.estado.iniciadoEm, undefined, concluidos, naoEstudouCronograma(dono), registrosNaoEstudouCronograma(dono));
          const localVelho = !!local
            && sessaoDeDiaEncerrado(local.iniciadoEm, undefined, concluidos, naoEstudouCronograma(dono), registrosNaoEstudouCronograma(dono));
          if (remotoVelho || localVelho) {
            if (local) creditarEstudo(local, Date.now());
            salvar(null);
            setAviso("Sessão do dia anterior encerrada: cronômetro zerado para o dia de hoje.");
            return;
          }
          const tsLocal = local?.atualizadoEm || local?.iniciadoEm || tumuloRef.current || 0;
          const tsRemoto = Number(d.atualizadoEm) || 0;
          if (tsRemoto > tsLocal) {
            if (estadoValido(d.estado)) {
              const { estado: atual } = avancar({ ...d.estado, atualizadoEm: tsRemoto }, Date.now());
              estadoRef.current = atual; setEstado(atual);
              if (atual.disciplina) setDisciplinaSel(atual.disciplina);
              try { localStorage.setItem(chaveEstado, JSON.stringify(atual)); } catch {}
            } else if (d.estado === null && local) {
              tumuloRef.current = tsRemoto;
              estadoRef.current = null; setEstado(null);
              try { localStorage.removeItem(chaveEstado); } catch {}
            }
          } else if (local && tsLocal >= tsRemoto) {
            /* Migração automática: estado antigo deste aparelho (de
               antes da sincronia, sem atualizadoEm) sobe para a conta
               sem o aluno precisar tocar em nada. Conta ainda vazia
               (tsRemoto 0) ou sessão iniciada depois do registro
               remoto: carimba agora e sobe. Túmulo remoto mais novo
               que o início da sessão já foi adotado acima, então
               sessão encerrada em outro aparelho não ressuscita. */
            const legado = !local.atualizadoEm;
            if (!legado && tsLocal === tsRemoto) return; // já sincronizado
            const quando = legado ? Date.now() : tsLocal;
            const subir = legado ? { ...local, atualizadoEm: quando } : local;
            if (legado) {
              estadoRef.current = subir; setEstado(subir);
              try { localStorage.setItem(chaveEstado, JSON.stringify(subir)); } catch {}
            }
            empurrar(subir, quando);
          }
        }).catch(() => {});
    };
    puxar();
    const t = window.setInterval(puxar, 5000);
    const aoVoltar = () => { if (document.visibilityState === "visible") puxar(); };
    document.addEventListener("visibilitychange", aoVoltar);
    window.addEventListener("focus", puxar);
    window.addEventListener("online", puxar);
    return () => { vivo = false; window.clearInterval(t);
      document.removeEventListener("visibilitychange", aoVoltar);
      window.removeEventListener("focus", puxar);
      window.removeEventListener("online", puxar); };
  }, [logado, api, authToken, chaveEstado, empurrar, salvar, creditarEstudo, dono]);

  // Carrega o estado salvo e atravessa fases que venceram com a aba fechada.
  useEffect(() => {
    try {
      let bruto = JSON.parse(localStorage.getItem(chaveEstado) || localStorage.getItem(CHAVE) || "null");
      if (!estadoValido(bruto)) {
        // Login não pode zerar o cronômetro: adota a sessão mais
        // recente guardada sob outro dono neste aparelho (visitante
        // que entrou na conta) com o mesmo tempo/fase.
        let melhor: any = null;
        for (let i = 0; i < localStorage.length; i++) {
          const k = localStorage.key(i) || "";
          if (!k.startsWith(`${CHAVE}_`)) continue;
          try { const v = JSON.parse(localStorage.getItem(k) || "null");
            if (estadoValido(v) && (!melhor || v.iniciadoEm > melhor.iniciadoEm)) melhor = v;
          } catch {}
        }
        bruto = melhor;
      }
      if (estadoValido(bruto)
          && sessaoDeDiaEncerrado(bruto.iniciadoEm, undefined, concluidosCronograma(dono), naoEstudouCronograma(dono), registrosNaoEstudouCronograma(dono))) {
        // Pulou/concluiu antes da correção: não restaura a pausa de
        // ontem; encerra (túmulo sincroniza) e o dia novo nasce zerado.
        salvar(null);
        setAviso("Sessão do dia anterior encerrada: cronômetro zerado para o dia de hoje.");
      } else if (estadoValido(bruto)) {
        const { estado: atual, entrouEm } = avancar(bruto, Date.now());
        salvar(atual, false);
        if (entrouEm.length && !concluido(atual)) {
          setAviso(`Você voltou na fase: ${fasesDe(atual)[atual.faseIdx].rotulo}.`);
        } else if (entrouEm.length || (concluido(atual) && bruto.faseIdx < fasesDe(bruto).length)) {
          setAviso(`Sessão de ${fmtHoras(metaDe(atual))} concluída enquanto você estava fora.`);
        }
      }
    } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_POS) || "null");
      if (!p || typeof p.x !== "number" || typeof p.y !== "number") {
        const dock = posicaoDockSegura(window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar);
        setPosViva(dock);
        try { localStorage.setItem(CHAVE_POS, JSON.stringify(dock)); } catch {}
      } else {
        // Resgate: posição salva sob a sidebar, fora da área útil ou
        // pousada no centro da tela (legado) volta para o dock
        // inferior direito, sem tampar o conteúdo.
        const resgatada = resgatarSegura(p, window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar);
        setPosViva(resgatada);
        if (resgatada.x !== p.x || resgatada.y !== p.y) {
          try { localStorage.setItem(CHAVE_POS, JSON.stringify(resgatada)); } catch {}
        }
      } } catch {}
    try { setConfig(configTimerValida(JSON.parse(
      localStorage.getItem(`bancoiq_timer_config_${dono}`) || "null"))); } catch {}
    try { setDisciplinaSel(localStorage.getItem(`bancoiq_timer_disciplina_${dono}`) || ""); } catch {}
    try { setRecolhida(localStorage.getItem(CHAVE_RECOLHIDA) === "1"); } catch {}
    setPipSuportado(pipSuportadoNesteNavegador());
    try { setNotificacoes(localStorage.getItem(CHAVE_NOTIFICACOES) === "1"
      && "Notification" in window && Notification.permission === "granted"); } catch {}
    try { const p = JSON.parse(localStorage.getItem(CHAVE_PREFS) || "null");
      if (p) setPrefs({ som: p.som !== false,
        avisoMin: [0, 1, 5, 10].includes(p.avisoMin) ? p.avisoMin : 5 }); } catch {}
  }, [salvar, chaveEstado, larguraSidebar, dono]);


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
        && fasesDe(e)[e.faseIdx].tipo !== "pausa"
        && e.terminaEm != null && n >= e.terminaEm && n - e.terminaEm < 4000;
      const { estado: novo, entrouEm } = avancar(e, n, explodir ? EXPLOSAO_MS : 0);
      if (novo !== e) {
        salvar(novo);
        const tipo: FaseTipo | "fim" = concluido(novo) ? "fim" : fasesDe(novo)[novo.faseIdx].tipo;
        dispararAlerta(tipo, explodir);
        setAviso(concluido(novo)
          ? `Sessão de ${fmtHoras(metaDe(novo))} de estudo concluída.`
          : tipo === "pausa" ? `Bloco concluído. Pausa de ${fasesDe(novo)[novo.faseIdx].minutos} minutos: levante-se, hidrate-se e afaste-se da tela.`
          : tipo === "reta-final" ? `Reta final: ${fasesDe(novo)[novo.faseIdx].minutos} minutos para concluir a sessão.`
          : "Pausa encerrada. Início do próximo bloco de estudo.");
        window.setTimeout(() => setAviso(""), 15000);
        return;
      }
      // Aviso antecipado: X min antes do fim do bloco de estudo,
      // uma vez por bloco (chave salva no estado; editar o tempo limpa).
      const p = prefsRef.current;
      const avisoEfetivo = configRef.current.vozAviso ? 5 : p.avisoMin;
      if (avisoEfetivo > 0 && fasesDe(e)[e.faseIdx].tipo !== "pausa") {
        const restante = restanteMs(e, n);
        const chave = `antes:${e.faseIdx}:${avisoEfetivo}`;
        if (restante > 0 && restante <= avisoEfetivo * 60 * 1000 && !(e.avisos || []).includes(chave)) {
          salvar({ ...e, avisos: [...(e.avisos || []), chave] });
          dispararAlerta("aviso");
          setAviso(avisoEfetivo === 1
            ? "Falta 1 minuto para o fim do bloco de estudo."
            : `Faltam ${avisoEfetivo} minutos para o fim do bloco de estudo.`);
          window.setTimeout(() => setAviso(""), 15000);
        }
      }
    }, 500);
    return () => window.clearInterval(t);
  }, [salvar, dispararAlerta, creditarEstudo]);

  const limites = useCallback((): Limites => {
    const w = typeof window !== "undefined" ? window.innerWidth : 400;
    const h = typeof window !== "undefined" ? window.innerHeight : 700;
    // Tela inteira: arrasto/quique/pouso livres em qualquer canto,
    // inclusive sobre menu lateral e rodapé (bolinha por cima).
    return limitesAreaUtil(w, h, tamAtual(), larguraSidebar);
  }, [larguraSidebar]);
  const posPadrao = (): Ponto => posicaoDockSegura(
    typeof window !== "undefined" ? window.innerWidth : 400,
    typeof window !== "undefined" ? window.innerHeight : 700,
    tamAtual(), larguraSidebar);
  const posEstadoBruta = estado?.pos && typeof window !== "undefined"
    ? resgatarSegura(estado.pos, window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar)
    : estado?.pos;
  const posEstado = posEstadoBruta; // fora da tela já virou dock no resgate
  const pos = posViva ?? posEstado ?? posPadrao();
  const posClamp = limitarPosicao(pos, limites());
  posRef.current = posClamp;

  const pararInercia = useCallback(() => {
    if (inercia.current != null) { cancelAnimationFrame(inercia.current); inercia.current = null; }
  }, []);
  const salvarPos = useCallback((p: Ponto) => {
    try { localStorage.setItem(CHAVE_POS, JSON.stringify(p)); } catch {}
  }, []);

  // Pouso livre (pedido do John): fica exatamente onde soltou/parou,
  // inclusive sobre menu lateral ou rodapé. Recolocar/recolher nos
  // satélites, na barra e no painel destravam qualquer pouso.
  const pousarSeguro = useCallback((destino: Ponto): Ponto => {
    const livre = limitarPosicao(destino, limites());
    setPosViva(livre); salvarPos(livre);
    return livre;
  }, [limites, salvarPos]);

  // Rolagem NÃO move a bolinha: onde ele deixou, ela fica.

  // Reset/dock e recolher/expandir: sempre acessíveis nos botõezinhos
  // ao lado da bolinha e dentro do painel.
  const recolocarNoDock = useCallback(() => {
    pararInercia();
    setRecolhida(false);
    try { localStorage.setItem(CHAVE_RECOLHIDA, "0"); } catch {}
    pousarSeguro(posicaoDockSegura(window.innerWidth, window.innerHeight, tamAtual(), larguraSidebar));
  }, [pararInercia, pousarSeguro, larguraSidebar]);
  const alternarRecolhida = useCallback((valor: boolean) => {
    pararInercia();
    setRecolhida(valor);
    try { localStorage.setItem(CHAVE_RECOLHIDA, valor ? "1" : "0"); } catch {}
    // expandiu: fica no ponto guardado, sem desvio
  }, [pararInercia, pousarSeguro]);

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
      else { inercia.current = null; pousarSeguro(atual); }
    };
    inercia.current = requestAnimationFrame(passo);
  }, [limites, pararInercia, pousarSeguro]);

  // Redimensionar/rotacionar: bolinha volta pra dentro da tela.
  useEffect(() => {
    const aoRedimensionar = () => {
      pararInercia();
      pousarSeguro(limitarPosicao(posRef.current ?? posPadrao(), limites()));
    };
    window.addEventListener("resize", aoRedimensionar);
    window.addEventListener("orientationchange", aoRedimensionar);
    return () => {
      window.removeEventListener("resize", aoRedimensionar);
      window.removeEventListener("orientationchange", aoRedimensionar);
      pararInercia();
    };
  }, [limites, pararInercia, pousarSeguro]); // eslint-disable-line react-hooks/exhaustive-deps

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
    cliqueSuprimidoAte.current = Date.now() + 400; // click do ponteiro não reabre
    if (!g.moveu) { alternarPainel(); return; } // toque curto: bolinha cresce/recolhe
    setArrastando(false);
    g.amostras.push({ x: ev.clientX, y: ev.clientY, t: performance.now() });
    const vel = velocidadeDoArrasto(g.amostras);
    if (Math.hypot(vel.x, vel.y) >= VELOCIDADE_MIN_INERCIA) {
      soltarComInercia(vel); // jogou: voa e quica até o atrito parar
    } else if (posRef.current) {
      pousarSeguro(posRef.current); // soltou devagar: pousa onde está, sem cobrir clicável
    }
  };

  const guardarOndeParei = useCallback((e: EstadoCronometro | null) => {
    if (!e || concluido(e)) return;
    try { localStorage.setItem(`bancoiq_timer_onde_parei_${dono}`, JSON.stringify({
      disciplina: e.disciplina || disciplinaSel || disciplinaAtual,
      fase: fasesDe(e)[e.faseIdx]?.rotulo || "",
      estudadoMin: Math.floor(estudadoMs(e, Date.now()) / 60000),
      restanteMin: Math.ceil(restanteMs(e, Date.now()) / 60000),
      quando: Date.now(),
    })); } catch {}
  }, [dono, disciplinaSel, disciplinaAtual]);
  const iniciar = (cfg: ConfigTimer = configRef.current) => {
    desbloquearSom(); creditoRef.current = null;
    salvar(novoCronometro(Date.now(), posClamp, cfg, disciplinaTimer));
    if (cfg.mostrarOndeParei) {
      try { const onde = JSON.parse(localStorage.getItem(
          `bancoiq_timer_onde_parei_${dono}`) || "null");
        if (onde?.disciplina) setAviso(
          `Onde você parou: ${onde.disciplina}${onde.fase ? ` · ${onde.fase}` : ""}` +
          `${onde.estudadoMin ? ` · ${onde.estudadoMin} min estudados` : ""}. Nova sessão contando.`);
        else setAviso("");
      } catch { setAviso(""); }
    } else setAviso("");
  };
  // Botão "Iniciar timer" de outras telas (Sessões): inicia de verdade.
  const anunciarEstado = useCallback(() => {
    const e = estadoRef.current;
    window.dispatchEvent(new CustomEvent("bancoiq:timer-estado", { detail: {
      temSessao: !!e && !concluido(e), rodando: !!e?.rodando && !concluido(e),
      fase: e && !concluido(e) ? fasesDe(e)[e.faseIdx].tipo : null,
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
    const aoEncerrar = ()=>{ const e=estadoRef.current; if(e){ creditarEstudo(e,Date.now()); guardarOndeParei(e); } salvar(null); fecharPainel(); setAviso(""); };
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
  const encerrar = () => { guardarOndeParei(estadoRef.current); salvar(null); fecharPainel(); setAviso(""); };

  // Ação principal da janela flutuante: iniciar/pausar/retomar sem
  // voltar para a página do BancoIQ.
  acaoPipRef.current = () => {
    desbloquearSom();
    const e = estadoRef.current;
    if (!e || concluido(e)) iniciar();
    else if (e.rodando) { creditarEstudo(e, Date.now());
      guardarOndeParei(e); salvar(pausar(e, Date.now())); }
    else salvar(retomar(e, Date.now()));
  };
  const fecharJanelaFlutuante = useCallback(() => {
    try { pipJanelaRef.current?.close(); } catch {}
    pipJanelaRef.current = null; pipElsRef.current = null; setPipAberto(false);
  }, []);
  const alternarNotificacoes = useCallback(async () => {
    if (notificacoes) {
      setNotificacoes(false);
      try { localStorage.setItem(CHAVE_NOTIFICACOES, "0"); } catch {}
      return;
    }
    if (!("Notification" in window)) {
      setAviso("Este navegador não suporta notificações. O acompanhamento fora da página fica pelo título da guia e pelo som/voz.");
      return;
    }
    try {
      const permissao = Notification.permission === "granted"
        ? "granted" : await Notification.requestPermission();
      if (permissao === "granted") {
        setNotificacoes(true);
        try { localStorage.setItem(CHAVE_NOTIFICACOES, "1"); } catch {}
        setAviso("Notificações ligadas: aviso ao fim do bloco e da pausa, mesmo fora da página.");
      } else setAviso("Permissão de notificação negada no navegador. Sem ela, o acompanhamento é título da guia + som/voz.");
    } catch { setAviso("Não deu para pedir a permissão de notificação neste navegador."); }
  }, [notificacoes]);
  const abrirJanelaFlutuante = useCallback(async () => {
    desbloquearSom();
    if (pipJanelaRef.current && !pipJanelaRef.current.closed) {
      fecharJanelaFlutuante(); return;
    }
    if (!pipSuportadoNesteNavegador()) {
      // Fallback honesto: celular/outros navegadores não deixam a
      // página flutuar sobre outros apps.
      mudarConfig({ tituloGuia: true });
      setAviso("Neste aparelho o navegador não permite janela flutuante sobre outros apps. Deixei o tempo no título da guia e, com as notificações ligadas, aviso ao fim do bloco e da pausa.");
      if (!notificacoes) void alternarNotificacoes();
      return;
    }
    try {
      const dpip = (window as any).documentPictureInPicture;
      const janela: Window = await dpip.requestWindow({ width: 320, height: 230 });
      pipJanelaRef.current = janela;
      const doc = janela.document;
      doc.title = "Cronômetro · Editalize";
      doc.body.style.cssText = "margin:0;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;"
        + "background:linear-gradient(160deg,#4c1d95,#2e1065);color:#fff;"
        + "display:flex;flex-direction:column;align-items:center;justify-content:center;"
        + "gap:6px;height:100vh;padding:14px;box-sizing:border-box;text-align:center;overflow:hidden";
      const disciplina = doc.createElement("div");
      disciplina.style.cssText = "font-size:12px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;opacity:.75;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap";
      const faseEl = doc.createElement("div");
      faseEl.style.cssText = "font-size:15px;font-weight:700;max-width:100%";
      const tempo = doc.createElement("div");
      tempo.style.cssText = "font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:56px;font-weight:800;line-height:1;font-variant-numeric:tabular-nums";
      const trilho = doc.createElement("div");
      trilho.style.cssText = "width:88%;height:8px;border-radius:999px;background:rgba(255,255,255,.22);overflow:hidden";
      const barra = doc.createElement("div");
      barra.style.cssText = "height:100%;width:0%;border-radius:999px;background:#a78bfa;transition:width .5s linear";
      trilho.appendChild(barra);
      const botao = doc.createElement("button");
      botao.type = "button";
      botao.style.cssText = "margin-top:6px;min-height:44px;padding:10px 26px;border:0;border-radius:999px;"
        + "background:#7c3aed;color:#fff;font-size:16px;font-weight:800;cursor:pointer";
      botao.addEventListener("click", () => acaoPipRef.current());
      const dica = doc.createElement("div");
      dica.textContent = "Acompanha você fora do Editalize";
      dica.style.cssText = "font-size:11px;opacity:.65";
      doc.body.append(disciplina, faseEl, tempo, trilho, botao, dica);
      pipElsRef.current = { tempo, fase: faseEl, disciplina, botao, barra };
      janela.addEventListener("pagehide", () => {
        if (pipJanelaRef.current === janela) {
          pipJanelaRef.current = null; pipElsRef.current = null; setPipAberto(false);
        }
      });
      setPipAberto(true);
      setAviso("Janela flutuante aberta: ela acompanha você em outras abas e programas. Feche pelo X dela ou pelo botão de novo.");
    } catch {
      setAviso("Não deu para abrir a janela flutuante agora. Tente de novo pelo botão, com o Editalize em primeiro plano.");
    }
  }, [fecharJanelaFlutuante, mudarConfig, notificacoes, alternarNotificacoes]);
  useEffect(() => () => { try { pipJanelaRef.current?.close(); } catch {} }, []);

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
    salvar(retomar(editarRestanteBloco(estado ?? novoCronometro(Date.now(), posClamp, configRef.current, disciplinaTimer), Date.now(), ms), Date.now()));
    setErroEdicao(""); setEditFalta("");
    setAviso(`Tempo editado: faltam ${fmtRelogio(Math.min(ms, estado ? duracaoFase(estado.faseIdx, fasesDe(estado)) : duracaoFase(0, fasesDaConfig(configRef.current))))} neste bloco. Contando daí.`);
  };
  const aplicarEstudado = () => {
    // aqui "1:35" é 1h35 (h:mm), não mm:ss
    const m = editEstudado.trim().match(/^(\d+):([0-5]\d)$/);
    const ms = m ? (Number(m[1]) * 60 + Number(m[2])) * 60 * 1000 : parseTempo(editEstudado);
    if (ms == null) { setErroEdicao("Tempo inválido. Use minutos (ex. 95) ou h:mm (ex. 1:35)."); return; }
    desbloquearSom(); naoCreditarRef.current = true;
    salvar(retomar(editarEstudado(estado ?? novoCronometro(Date.now(), posClamp, configRef.current, disciplinaTimer), Date.now(), ms), Date.now()));
    setErroEdicao(""); setEditEstudado("");
    setAviso(`Tempo editado: já estudado ajustado para ${fmtHoras(Math.min(ms, estado ? metaDe(estado) : metaDaConfig(configRef.current)))}. Contando daí.`);
  };

  // Som ambiente: só enquanto estuda (rodando, fora da pausa).
  useEffect(() => {
    const faseAgora = estado && !concluido(estado) ? fasesDe(estado)[estado.faseIdx] : null;
    const deveTocar = !silencioso && !!estado?.rodando && !!faseAgora && faseAgora.tipo !== "pausa"
      && config.somAmbiente !== "nenhum";
    if (deveTocar && ambienteRef.current && ambienteTipoRef.current !== config.somAmbiente) {
      ambienteRef.current.parar(); ambienteRef.current = null;
    }
    if (deveTocar && !ambienteRef.current) {
      ambienteRef.current = iniciarSomAmbiente(config.somAmbiente, config.volumeAmbiente);
      ambienteTipoRef.current = config.somAmbiente;
    }
    if (!deveTocar && ambienteRef.current) {
      ambienteRef.current.parar(); ambienteRef.current = null;
      ambienteTipoRef.current = "nenhum";
    }
    if (ambienteRef.current)
      ambienteRef.current.ganho.gain.value =
        Math.max(0.0002, (config.volumeAmbiente / 100) * 0.22);
  });
  useEffect(() => () => { ambienteRef.current?.parar(); ambienteRef.current = null; }, []);
  // Timer no título da guia do navegador.
  useEffect(() => {
    if (!config.tituloGuia || !estado || concluido(estado)) {
      if (tituloOriginalRef.current) { document.title = tituloOriginalRef.current;
        tituloOriginalRef.current = null; }
      return;
    }
    if (!tituloOriginalRef.current) tituloOriginalRef.current = document.title;
    const tempo = estado.modo === "progressiva" ? fmtRelogio(estudadoMs(estado, agora))
      : fmtRelogio(restanteMs(estado, agora));
    document.title = `${tempo} · ${disciplinaTimer} · Editalize`;
  });
  // Modo foco: sem extensão não dá para bloquear outros sites; o que
  // dá é registrar as saídas da aba durante o foco e avisar na volta.
  useEffect(() => {
    if (!config.focoAtivo || !estado?.rodando) return;
    const aoMudar = () => {
      if (document.visibilityState === "hidden") setSaidasFoco(n => n + 1);
      else setAviso("Você saiu da aba durante o modo foco. Volte para a sessão.");
    };
    document.addEventListener("visibilitychange", aoMudar);
    return () => document.removeEventListener("visibilitychange", aoMudar);
  }, [config.focoAtivo, estado?.rodando]);

  // Timer dinâmico: a atividade define a duração do bloco atual.
  const aplicarAtividade = (atividade: string) => {
    const c = configRef.current;
    if (!c.dinamico) return;
    const e = estadoRef.current;
    if (!e || concluido(e) || fasesDe(e)[e.faseIdx].tipo === "pausa") return;
    const alvoMin = atividade === "flashcards" || atividade === "revisao"
      ? c.revisaoMin : c.focoMin;
    const decorrido = duracaoFase(e.faseIdx, fasesDe(e)) - restanteMs(e, Date.now());
    const novoRestante = Math.max(60 * 1000, alvoMin * 60 * 1000 - decorrido);
    naoCreditarRef.current = true;
    salvar({ ...editarRestanteBloco(e, Date.now(), novoRestante), atividade });
    setAviso(`Cronômetro dinâmico: ${atividade} = bloco de ${alvoMin} min.`);
  };

  // ---- valores exibidos
  const semSessao = !estado;
  const fim = !!estado && concluido(estado) && estado.estudadoBaseMs > 0;
  const fasesAtuais = estado ? fasesDe(estado) : fasesDaConfig(config);
  const metaAtual = estado ? metaDe(estado) : metaDaConfig(config);
  const fase = estado && !concluido(estado) ? fasesAtuais[estado.faseIdx] : null;
  const restanteBruto = estado ? restanteMs(estado, agora) : 0;
  const restante = duracaoFaseAtual(estado) > 0
    ? Math.min(restanteBruto, duracaoFaseAtual(estado)) : restanteBruto;
  const estudado = estado ? estudadoMs(estado, agora) : 0;
  const faltando = estado ? faltandoMs(estado, agora) : metaAtual;
  const corBase = CORES[fim ? "fim" : !fase ? "parado" : estado && !estado.rodando ? "parado" : fase.tipo];
  // Últimos 10min do bloco: cor esquenta âmbar→laranja→vermelho e pulsa.
  const alerta10 = emAlerta10Min(fase?.tipo ?? null, !!estado?.rodando, restante);
  const corAlerta = alerta10 ? corAlerta10Min(restante) : null;
  const cor = corAlerta ? { ...corBase, anel: corAlerta } : corBase;
  // Esfera esquentando: corpo inteiro muda de cor ao longo do bloco
  // (rodando ou pausado; editar p/ 0:10 já mostra bola de fogo).
  const calor = calorEsfera(fim ? null : fase?.tipo ?? null, restante,
    fase && estado ? duracaoFase(estado.faseIdx, fasesAtuais) : 0);
  const fracaoFase = fase ? 1 - restante / duracaoFase(estado!.faseIdx, fasesAtuais) : fim ? 1 : 0;
  const fracaoMeta = metaAtual ? estudado / metaAtual : 0;

  // Sincroniza a janela flutuante a cada tick: relógio, fase,
  // disciplina, barra e botão pausar/retomar sempre atuais.
  useEffect(() => {
    const els = pipElsRef.current, janela = pipJanelaRef.current;
    if (!els || !janela || janela.closed) return;
    els.disciplina.textContent = disciplinaTimer;
    els.fase.textContent = fim ? "Sessão concluída"
      : fase ? fase.rotulo : "Pronto para estudar";
    els.tempo.textContent = fim ? fmtHoras(metaAtual)
      : fase ? (estado?.modo === "progressiva" ? fmtRelogio(estudado) : fmtRelogio(restante))
      : fmtHoras(metaAtual);
    els.tempo.style.color = corAlerta || "#ffffff";
    els.barra.style.width = `${Math.round(Math.min(1, Math.max(0, fracaoMeta)) * 100)}%`;
    els.barra.style.background = corCronometro(configRef.current.cor);
    els.botao.textContent = !estado || fim ? "▶ Iniciar"
      : estado.rodando ? "⏸ Pausar" : "▶ Retomar";
    try { janela.document.title = `${els.tempo.textContent} · ${disciplinaTimer} · Editalize`; } catch {}
  });

  // anel de progresso (SVG)
  const R = 36, CIRC = 2 * Math.PI * R;
  const tamIcone = tamAtual() < 80 ? 15 : 18;
  const icone = fim ? <CheckCircle2 size={tamIcone}/> : fase?.tipo === "pausa" ? <Coffee size={tamIcone}/>
    : fase?.tipo === "reta-final" ? <Flag size={tamIcone}/> : fase ? <BookOpen size={tamIcone}/> : <Timer size={tamIcone}/>;

  // Fundo flat no tema: gradiente violeta discreto, sem o brilho
  // glossy azul. O esquentar continua: conforme o calor sobe, o tom
  // migra violeta -> magenta -> laranja; no último minuto entram as
  // chamas e o fundo de fogo do calorEsfera. Pausa esfria em verde.
  const corEscolhida = corCronometro(config.cor);
  const fundoBolinha = calor.chamas ? calor.fundo
    : `linear-gradient(145deg, ${corEscolhida}, color-mix(in srgb, ${corEscolhida} 55%, #000))`;
  const sombraBolinha = calor.chamas || alerta10 ? calor.brilho
    : `0 8px 22px color-mix(in srgb, ${corEscolhida} 45%, transparent)`;
  // Bola gigante: mesmo flat roxo escuro (conteúdo claro por cima),
  // esquentando junto no fim do bloco — sem radial glossy.
  const fundoBolaGigante = calor.chamas ? calor.fundoBola
    : `linear-gradient(160deg, color-mix(in srgb, ${corEscolhida} 62%, #000), color-mix(in srgb, ${corEscolhida} 32%, #000))`;

  const tam = tamAtual();
  const vw = typeof window !== "undefined" ? window.innerWidth : 400;
  const vh = typeof window !== "undefined" ? window.innerHeight : 700;
  const reservaInferior = vw >= 1024 ? 88 : 140;
  // Bola gigante: quase a largura da tela no celular, proporcional no
  // desktop centrada na área de conteúdo (fora da sidebar), sempre
  // acima do menu inferior. Cresce a partir da bolinha.
  const deslocSidebar = vw >= 1024 ? larguraSidebar : 0;
  // Cartão arredondado proporcional: largura até 560px dentro da área
  // de conteúdo, altura pelo conteúdo com teto acima do rodapé.
  // (Antes width=diâmetro quadrado + animação global terminando em
  // border-radius:50% com fill both = oval gigante cortando abas e
  // botões dos cantos, mesmo com rounded-[28px] na classe.)
  const larguraCartao = Math.max(272, Math.min(560, vw - deslocSidebar - 24));
  const origemX = Math.min(larguraCartao, Math.max(0,
    posClamp.x + tam / 2 - (deslocSidebar + (vw - deslocSidebar - larguraCartao) / 2)));
  const origemY = posClamp.y + tam / 2 > vh / 2 ? "bottom" : "top";
  // Fundo da bola é escuro nos dois temas e o CSS global força texto
  // branco dentro dela: todo controle usa fundo sólido/translúcido
  // escuro (botões) ou claro com texto escuro (inputs/selects, via
  // globals) — nunca fundo claro com texto branco.
  const campoSelect = "min-h-11 w-full min-w-0 rounded-full border border-white/40 bg-white px-3 py-2 text-sm font-bold text-slate-900 shadow-sm outline-none focus:ring-2 focus:ring-violet-300";
  const rotuloCampo = "flex w-full flex-col items-stretch gap-1 text-left text-sm font-bold text-white";
  const interruptor = (rotulo: string, ligado: boolean, aoMudar: () => void) => (
    <button type="button" role="switch" aria-checked={ligado} aria-label={rotulo} onClick={aoMudar}
      className="flex min-h-11 w-full items-center gap-3 rounded-2xl bg-white/10 px-3 py-2 text-left text-[15px] font-semibold leading-snug text-white ring-1 ring-white/15 transition hover:bg-white/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
      <span className="min-w-0 flex-1 break-words">{rotulo}</span>
      <span aria-hidden className={`relative h-6 w-11 shrink-0 rounded-full transition ${ligado ? "bg-violet-400" : "bg-white/30"}`}>
        <span className={`absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-all ${ligado ? "left-[22px]" : "left-0.5"}`}/>
      </span>
    </button>
  );

  const secaoAlertas = (
    <div className="flex flex-col items-center gap-2.5 text-center">
      <button onClick={testarAlerta}
        className="flex min-h-11 items-center gap-1.5 rounded-full bg-amber-700 px-4 py-2 text-sm font-bold text-white hover:bg-amber-800">
        <Volume2 size={14}/> Testar alerta agora
      </button>
      <div className="w-full">
        {interruptor("Som", prefs.som, () => mudarPrefs({ som: !prefs.som }))}
      </div>
      <label className={rotuloCampo}>
        Avisar antes
        <select aria-label="Avisar quantos minutos antes do fim do bloco" value={prefs.avisoMin}
          onChange={e => mudarPrefs({ avisoMin: Number(e.target.value) })}
          className={campoSelect}>
          <option value={0}>não</option>
          <option value={1}>1 min</option>
          <option value={5}>5 min</option>
          <option value={10}>10 min</option>
        </select>
      </label>
      <div className="w-full">
        {interruptor("Notificação do navegador ao fim do bloco/pausa", notificacoes,
          () => void alternarNotificacoes())}
      </div>
      <p className="text-[13px] leading-5 text-white/75">No simulado fica silencioso. A notificação só aparece com a permissão que você der ao navegador.</p>
    </div>
  );

  const campoPilula = "min-h-11 min-w-0 flex-1 rounded-full border border-white/40 bg-white px-3 py-2.5 text-center text-base font-semibold text-slate-900 placeholder:text-slate-500 outline-none focus:ring-2 focus:ring-violet-300";
  const botaoPilula = "min-h-11 shrink-0 rounded-full bg-violet-600 px-4 py-2.5 text-sm font-bold text-white ring-1 ring-white/25 hover:bg-violet-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white";
  const secaoEditar = !fim ? (
    <div className="flex w-full flex-col items-center gap-2">
      <div className="flex w-full gap-1.5">
        <input value={editFalta} onChange={e => setEditFalta(e.target.value)}
          inputMode="numeric" placeholder="Falta: mm:ss"
          aria-label="Editar quanto falta neste bloco, em minutos e segundos" className={campoPilula}/>
        <button onClick={() => aplicarFaltaBloco(parseTempo(editFalta))} className={botaoPilula}>Aplicar</button>
      </div>
      <button onClick={() => aplicarFaltaBloco(10 * 1000)}
        className="min-h-11 w-full rounded-full border border-amber-300/70 bg-amber-500/25 py-2 text-sm font-bold text-white hover:bg-amber-500/40">
        Adiantar p/ faltar 0:10
      </button>
      <div className="flex w-full gap-1.5">
        <input value={editEstudado} onChange={e => setEditEstudado(e.target.value)}
          inputMode="numeric" placeholder="Já estudado: min"
          aria-label="Editar total já estudado, em minutos ou horas e minutos" className={campoPilula}/>
        <button onClick={aplicarEstudado} className={botaoPilula}>Aplicar</button>
      </div>
      {erroEdicao && <p role="alert" className="rounded-full bg-red-600/85 px-3 py-1.5 text-center text-[13px] font-semibold text-white">{erroEdicao}</p>}
    </div>
  ) : null;

  const numeroAjuste = (rotulo: string, valor: number, campo: keyof ConfigTimer,
    min: number, max: number) => (
    <label className="flex min-h-11 items-center justify-between gap-3 rounded-2xl bg-white/10 px-3 py-1.5 text-left text-sm font-semibold leading-snug text-white ring-1 ring-white/15">
      <span className="min-w-0 flex-1 break-words">{rotulo}</span>
      <input type="number" min={min} max={max} value={valor} aria-label={rotulo}
        onChange={e => mudarConfig({ [campo]: Number(e.target.value) } as Partial<ConfigTimer>)}
        className="min-h-11 w-20 shrink-0 rounded-full border border-white/40 bg-white px-2 py-1 text-center text-sm font-bold text-slate-900 outline-none focus:ring-2 focus:ring-violet-300"/>
    </label>
  );
  const secaoAjustes = (
    <div className="flex w-full flex-col gap-2.5 text-left">
      <label className={rotuloCampo}>
        Disciplina
        <select aria-label={`Disciplina para estudar: ${disciplinaTimer}`} title={disciplinaTimer} value={disciplinaTimer}
          onChange={e => { setDisciplinaSel(e.target.value);
            try { localStorage.setItem(`bancoiq_timer_disciplina_${dono}`, e.target.value); } catch {}
            if (estadoRef.current) salvar({ ...estadoRef.current, disciplina: e.target.value }); }}
          className={campoSelect}>
          {[disciplinaTimer, ...disciplinas.filter(d => d !== disciplinaTimer)]
            .map(d => <option key={d} value={d}>{rotuloDisciplinaCurto(d)}</option>)}
        </select>
      </label>
      <div className="rounded-2xl bg-white/10 p-3 ring-1 ring-white/15">
        <div className="text-sm font-bold text-white">Cor do cronômetro</div>
        <div className="mt-2 flex flex-wrap gap-2" role="group" aria-label="Paleta de cores do cronômetro">
          {PALETA_CRONOMETRO.map(c => (
            <button key={c.id} type="button" aria-label={`Cor ${c.nome}`}
              aria-pressed={config.cor === c.id} title={c.nome}
              onClick={() => mudarConfig({ cor: c.id })}
              className={`grid h-11 w-11 place-items-center rounded-full text-white ring-2 transition hover:scale-105 focus-visible:outline-none focus-visible:ring-white ${config.cor === c.id ? "ring-white" : "ring-white/30"}`}
              style={{ background: `linear-gradient(145deg, ${c.cor}, color-mix(in srgb, ${c.cor} 55%, #000))` }}>
              {config.cor === c.id ? <CheckCircle2 size={18}/> : null}
            </button>))}
          <label className="relative grid h-11 w-11 cursor-pointer place-items-center overflow-hidden rounded-full ring-2 ring-white/30 transition hover:scale-105 focus-within:ring-white"
            title="Cor personalizada" aria-label="Escolher cor personalizada do cronômetro"
            style={{ background: "conic-gradient(#ef4444,#f59e0b,#22c55e,#06b6d4,#3b82f6,#a855f7,#ef4444)" }}>
            <Pencil size={16} className="text-white drop-shadow"/>
            <input type="color" aria-label="Cor personalizada do cronômetro"
              value={corEscolhida}
              onChange={e => mudarConfig({ cor: e.target.value })}
              className="absolute inset-0 h-full w-full cursor-pointer opacity-0"/>
          </label>
        </div>
        <p className="mt-2 text-[13px] leading-5 text-white/75">
          Vale para a bolinha e o painel. Fica salva na sua conta e neste aparelho.
        </p>
      </div>
      <label className={rotuloCampo}>
        Modo do timer
        <select aria-label="Modo do cronômetro" value={config.modo}
          onChange={e => mudarConfig({ modo: e.target.value as ConfigTimer["modo"] })}
          className={campoSelect}>
          <option value="cronograma">Cronograma 3h (50+10)</option>
          <option value="progressiva">Contagem progressiva</option>
          <option value="regressiva">Contagem regressiva</option>
          <option value="pomodoro">Pomodoro</option>
          <option value="revisao">Tempo de revisão</option>
        </select>
      </label>
      {config.modo === "pomodoro" && <>
        {numeroAjuste("Foco (min)", config.focoMin, "focoMin", 1, 240)}
        {numeroAjuste("Pausa curta (min)", config.pausaMin, "pausaMin", 1, 60)}
        {numeroAjuste("Pausa longa (min)", config.pausaLongaMin, "pausaLongaMin", 1, 120)}
        {numeroAjuste("Ciclos", config.ciclos, "ciclos", 1, 12)}
      </>}
      {config.modo === "regressiva" &&
        numeroAjuste("Regressiva (min)", config.regressivaMin, "regressivaMin", 1, 600)}
      {config.modo === "revisao" &&
        numeroAjuste("Revisão (min)", config.revisaoMin, "revisaoMin", 1, 240)}
      {config.modo !== "pomodoro" && config.modo !== "revisao" &&
        numeroAjuste("Tempo de revisão (min)", config.revisaoMin, "revisaoMin", 1, 240)}
      <div className="grid grid-cols-1 gap-1.5">
        {interruptor("Cronômetro dinâmico (questões/cartões de revisão)", config.dinamico,
          () => mudarConfig({ dinamico: !config.dinamico }))}
        {interruptor("Voz avisa faltando 5 min", config.vozAviso,
          () => mudarConfig({ vozAviso: !config.vozAviso }))}
        {interruptor("Som ao completar", config.somCompletar,
          () => mudarConfig({ somCompletar: !config.somCompletar }))}
        {interruptor("Recolher barra automaticamente", config.recolherBarraAuto,
          () => mudarConfig({ recolherBarraAuto: !config.recolherBarraAuto }))}
        {interruptor("Tempo no título da guia", config.tituloGuia,
          () => mudarConfig({ tituloGuia: !config.tituloGuia }))}
        {interruptor("Mostrar onde parei ao iniciar", config.mostrarOndeParei,
          () => mudarConfig({ mostrarOndeParei: !config.mostrarOndeParei }))}
      </div>
      <label className={rotuloCampo}>
        Som enquanto estuda
        <select aria-label="Som ambiente enquanto estuda" value={config.somAmbiente}
          onChange={e => { desbloquearSom();
            mudarConfig({ somAmbiente: e.target.value as SomAmbiente }); }}
          className={campoSelect}>
          <option value="nenhum">Nenhum</option>
          <option value="chuva">Chuva</option>
          <option value="ondas">Ondas do mar</option>
          <option value="ventilador">Ventilador</option>
          <option value="branco">Ruído branco</option>
          <option value="marrom">Ruído marrom</option>
        </select>
      </label>
      {config.somAmbiente !== "nenhum" && (
        <label className="flex min-h-11 items-center gap-2 rounded-2xl bg-white/10 px-3 py-2 text-sm font-semibold text-white ring-1 ring-white/15">
          Volume
          <input type="range" min={0} max={100} value={config.volumeAmbiente}
            aria-label="Volume do som ambiente"
            onChange={e => mudarConfig({ volumeAmbiente: Number(e.target.value) })}
            className="flex-1 accent-violet-600"/>
          <span className="w-9 text-right font-semibold">{config.volumeAmbiente}%</span>
        </label>)}
      <div className="rounded-2xl bg-white/10 p-2.5 ring-1 ring-white/15">
        {interruptor("Modo foco", config.focoAtivo,
          () => mudarConfig({ focoAtivo: !config.focoAtivo }))}
        <textarea value={config.focoSites.join("\n")} rows={2}
          aria-label="Sites para evitar durante o foco, um por linha"
          placeholder={"Sites para evitar, um por linha\nex.: youtube.com"}
          onChange={e => mudarConfig({ focoSites: e.target.value.split("\n")
            .map(v => v.trim()).filter(Boolean).slice(0, 30) })}
          className="mt-2 min-h-11 w-full rounded-xl border border-white/40 bg-white px-2.5 py-2 text-sm font-medium text-slate-900 placeholder:text-slate-500 outline-none focus:ring-2 focus:ring-violet-300"/>
        <p className="mt-1.5 text-[13px] leading-5 text-white/75">
          Sem extensão no navegador, o Editalize não bloqueia outros sites.
          O modo foco registra as saídas da aba e avisa na volta
          {saidasFoco > 0 ? ` (${saidasFoco} nesta sessão)` : ""}.
        </p>
      </div>
      <button onClick={() => iniciar(config)}
        className="flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-violet-600 py-3 text-base font-bold text-white ring-1 ring-white/25 hover:bg-violet-500">
        <Play size={16}/> Iniciar com estes ajustes
      </button>
      <p className="pb-1 text-center text-[12px] leading-5 text-white/70">
        Ajustes ficam salvos na sua conta e neste aparelho.
      </p>
    </div>
  );


  return <>
    {/* Estilos locais do cronômetro. Causa do painel oval ao vivo: os
        keyframes globais cronometroCresce/Recolhe terminam em
        border-radius:50% e a animação roda com fill "both", vencendo
        o rounded-[28px] para sempre (largura 560 x altura do conteúdo
        = oval cortando abas/botões). Aqui o cartão usa keyframes
        próprios que morfam de círculo pequeno para raio de 28px, sem
        depender de editar o CSS global. Também: .bola-calor força
        texto branco com !important em tudo, inclusive select/input
        (branco sobre branco no tema escuro); as regras abaixo vencem
        com especificidade maior + !important nos campos. */}
    <style>{`
      @keyframes cronometroCartaoCresce {
        from { transform: scale(.18); opacity: .35; }
        60% { opacity: 1; }
        to { transform: scale(1); opacity: 1; }
      }
      @keyframes cronometroCartaoRecolhe {
        from { transform: scale(1); opacity: 1; }
        to { transform: scale(.18); opacity: .35; }
      }
      .cronometro-cartao { border-radius: 28px !important; }
      .cronometro-cartao .bola-conteudo select,
      .cronometro-cartao .bola-conteudo input,
      .cronometro-cartao .bola-conteudo textarea {
        color: #0f172a !important; -webkit-text-fill-color: #0f172a !important;
        background-color: #ffffff !important; opacity: 1 !important;
        color-scheme: light;
      }
      .cronometro-cartao .bola-conteudo select option {
        color: #0f172a; background-color: #ffffff;
      }
      .cronometro-barra-select { color-scheme: light; }
      html.dark .cronometro-barra-select {
        color: #ffffff !important; background-color: #241a45 !important;
        color-scheme: dark;
      }
      html.dark .cronometro-barra-select option {
        color: #ffffff; background-color: #241a45;
      }
      html:not(.dark) .cronometro-barra-select {
        color: #0f172a !important; background-color: #ffffff !important;
      }
      .cronometro-miolo-rolagem {
        scrollbar-width: thin;
        scrollbar-color: rgba(255,255,255,.5) transparent;
      }
      .cronometro-miolo-rolagem::-webkit-scrollbar { width: 6px; }
      .cronometro-miolo-rolagem::-webkit-scrollbar-thumb {
        background: rgba(255,255,255,.5); border-radius: 999px;
      }
      .cronometro-miolo-rolagem::-webkit-scrollbar-track { background: transparent; }
      .cronometro-cartao .bg-violet-600, .barra-rodape .bg-violet-600 {
        background-color: var(--cron-cor, #7c3aed) !important;
      }
      @media (prefers-reduced-motion: reduce) {
        .cronometro-cartao { animation-duration: .01s !important; }
      }
    `}</style>
    {/* barra inferior persistente da sessão: disciplina do planejamento,
        relógio da sessão, total estudado e ações rápidas. O círculo
        redondo continua arrastável por cima, sem duplicar o controle:
        clicar no relógio da barra abre o mesmo painel do círculo. */}
    <div onMouseEnter={()=>setBarraRecolhida(false)} onFocus={()=>setBarraRecolhida(false)}
         onClick={()=>setBarraRecolhida(false)}
         className="barra-rodape fixed bottom-0 right-0 z-30 block border-t border-slate-200 bg-white/95 text-slate-900 backdrop-blur transition-all duration-500 dark:border-white/15 dark:bg-[#1b1433]/95 dark:text-white"
         style={{ paddingBottom: "env(safe-area-inset-bottom)", ["--sidebar-w" as string]: `${larguraSidebar}px`, ["--cron-cor" as string]: corEscolhida,
           transform: recolherEfetivo && barraRecolhida ? "translateY(calc(100% - 44px))" : "none" }}>
      {/* Recolhida, sobra uma faixa de 44px: alvo de toque cheio para
          expandir, cobrindo os controles (nada de pausar sem querer). */}
      {recolherEfetivo && barraRecolhida &&
        <button type="button" aria-label="Expandir barra do cronômetro" aria-expanded={false}
          onClick={(e) => { e.stopPropagation(); const barra = e.currentTarget.parentElement;
            const teclado = e.detail === 0; setBarraRecolhida(false);
            if (teclado) requestAnimationFrame(() => barra?.querySelector<HTMLElement>("select")?.focus({ preventScroll: true })); }}
          className="absolute inset-x-0 top-0 z-10 grid h-11 w-full place-items-center bg-white/95 dark:bg-[#1b1433]/95">
          <span className="h-1.5 w-16 rounded-full bg-violet-400/70" aria-hidden/>
        </button>}
      <div className={`flex h-full items-center gap-3 px-3 py-2 lg:gap-5 lg:px-5 min-[1400px]:gap-6 min-[1400px]:px-6 ${recolherEfetivo && barraRecolhida ? "pointer-events-none" : ""}`}>
        <div className="min-w-0">
          <div className="sr-only">
            Para estudar
          </div>
          <select aria-label="Disciplina para estudar" title={disciplinaTimer} value={disciplinaTimer}
            onChange={e => { setDisciplinaSel(e.target.value);
              try { localStorage.setItem(`bancoiq_timer_disciplina_${dono}`, e.target.value); } catch {}
              if (estadoRef.current) salvar({ ...estadoRef.current, disciplina: e.target.value }); }}
            className="cronometro-barra-select min-h-11 w-[104px] max-w-[104px] truncate rounded-lg border border-transparent bg-white px-1 text-base font-bold text-slate-900 outline-none hover:bg-slate-100 focus:border-violet-400 dark:bg-[#241a45] dark:text-white dark:hover:bg-[#2d2054] sm:w-[148px] sm:max-w-[148px] sm:text-sm min-[1280px]:w-[190px] min-[1280px]:max-w-[190px] min-[1400px]:w-[240px] min-[1400px]:max-w-[240px]">
            {[disciplinaTimer, ...disciplinas.filter(d => d !== disciplinaTimer)]
              .map(d => <option key={d} value={d}>{rotuloDisciplinaCurto(d)}</option>)}
          </select>
        </div>
        <button aria-label={estado?.rodando ? "Pausar cronômetro" : "Iniciar cronômetro"}
          onClick={() => { desbloquearSom();
            if (!estado || fim) iniciar();
            else if (estado.rodando) { creditarEstudo(estado, Date.now());
              guardarOndeParei(estado); salvar(pausar(estado, Date.now())); }
            else salvar(retomar(estado, Date.now())); }}
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-violet-600 text-white shadow hover:bg-violet-700">
          {estado?.rodando && !fim ? <Pause size={17}/> : <Play size={17}/>}
        </button>
        <button onClick={alternarPainel}
          aria-label="Abrir painel do cronômetro de estudos"
          className="flex min-h-11 shrink-0 items-center gap-2 rounded-xl bg-slate-100 px-3 py-2 font-mono text-sm font-bold text-slate-900 hover:bg-slate-200 dark:bg-white/10 dark:text-white dark:hover:bg-white/15">
          <Timer size={16}/> {fim ? "concluído" : fase
            ? (estado?.modo === "progressiva" ? fmtRelogio(estudado) : fmtRelogio(restante))
            : fmtHoras(metaAtual)}
        </button>
        <button aria-label="Cronômetro em tela cheia" onClick={() => setTelaCheia(true)}
          className="hidden h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-700 hover:bg-violet-50 dark:text-slate-100 dark:hover:bg-white/10 sm:grid">
          <Maximize2 size={16}/></button>
        <button aria-label={pipAberto ? "Fechar janela flutuante do cronômetro" : "Abrir cronômetro em janela flutuante fora da página"}
          title={pipAberto ? "Fechar janela flutuante" : "Janela flutuante (acompanha fora do Editalize)"}
          onClick={() => void abrirJanelaFlutuante()}
          className={`hidden h-11 w-11 shrink-0 place-items-center rounded-xl hover:bg-violet-50 dark:hover:bg-white/10 sm:grid ${pipAberto ? "bg-violet-600 text-white hover:bg-violet-500 dark:hover:bg-violet-500" : "text-slate-700 dark:text-slate-100"}`}>
          <PictureInPicture2 size={16}/></button>
        <button aria-label="Configurações do timer"
          onClick={() => { setVistaBola("ajustes"); if (!painel) alternarPainel(); }}
          className="hidden h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-700 hover:bg-violet-50 dark:text-slate-100 dark:hover:bg-white/10 sm:grid">
          <Settings2 size={16}/></button>
        <button aria-label="Recolocar bolinha do cronômetro no canto seguro" title="Recolocar bolinha no canto"
          onClick={recolocarNoDock}
          className="hidden h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-700 hover:bg-violet-50 dark:text-slate-100 dark:hover:bg-white/10 min-[1280px]:grid">
          <Crosshair size={16}/></button>
        <button aria-label={recolhida ? "Expandir bolinha do cronômetro" : "Recolher bolinha do cronômetro"}
          title={recolhida ? "Expandir bolinha" : "Recolher bolinha"}
          onClick={() => alternarRecolhida(!recolhida)}
          className="hidden h-11 w-11 shrink-0 place-items-center rounded-xl text-slate-700 hover:bg-violet-50 dark:text-slate-100 dark:hover:bg-white/10 min-[1280px]:grid">
          {recolhida ? <Maximize2 size={16}/> : <Minimize2 size={16}/>}</button>
        <div className="hidden shrink-0 whitespace-nowrap text-[13px] text-slate-600 dark:text-slate-300 sm:block min-[1400px]:text-sm">
          {estado ? <>Sessão: <b className="text-slate-900 dark:text-white">{fmtHoras(estudado)}</b>
          <span className="text-slate-500 dark:text-slate-400"> / {fmtHoras(metaAtual)}</span></>
          : <span title="Tempo da sessão do cronômetro neste aparelho; não soma com o tempo em questões do Hoje">Neste aparelho: <b className="text-slate-900 dark:text-white">{fmtHoras(estudado)}</b></span>}
        </div>
        {config.focoAtivo && estado?.rodando && (
          <span className="flex shrink-0 items-center gap-1 rounded-full bg-violet-100 px-2.5 py-1 text-[11px] font-bold text-violet-800">
            <Crosshair size={12}/> Foco{saidasFoco ? ` · ${saidasFoco} saída(s)` : ""}
          </span>)}
        <span className="flex-1"/>
      </div>
    </div>
    {/* bolinha livre do cronômetro (decisão do Jon): arrastável para
        qualquer lugar, com inércia/quique, posição inicial no dock
        seguro e clamp nas bordas. Recolhida, vira botãozinho de
        54px na borda; o cronômetro segue contando. */}
    {recolhida && !painel && !modalExterno ? (
      <button type="button" data-cronometro-flutuante
        aria-label={`Cronômetro recolhido${fase ? `: ${fase.rotulo}, faltam ${fmtRelogio(restante)}` : ""}. Toque para expandir a bolinha.`}
        title="Expandir cronômetro"
        onClick={() => alternarRecolhida(false)}
        className={`fixed z-[80] flex select-none flex-col items-center justify-center gap-0 rounded-full text-white ring-1 ring-violet-300/60 transition hover:scale-105 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white ${explosao ? "cronometro-explodindo" : ""}`}
        style={{ width: 54, height: 54, background: fundoBolinha, boxShadow: sombraBolinha,
          left: posClamp.x + tam / 2 < vw / 2 ? (vw >= 1024 ? larguraSidebar + 16 : 16) : vw - 62,
          top: Math.min(Math.max(8, posClamp.y), Math.max(8, vh - 54 - reservaInferior)) }}>
        {icone}
        <span className="whitespace-nowrap font-mono font-bold leading-none"
          style={{ fontSize: (fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h").length >= 7 ? 9.5 : 11 }}>
          {fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h"}
        </span>
      </button>
    ) : (
    <div data-cronometro-flutuante aria-hidden={modalExterno || painel}
      className={`group fixed z-[80] transition-[opacity,transform] duration-200 ${painel || modalExterno ? "pointer-events-none scale-75 opacity-0" : "pointer-events-none"}`}
      style={{ left: posClamp.x, top: posClamp.y, width: tam, height: tam }}>
      <button type="button" aria-label={fase
          ? `Cronômetro de estudos: ${fase.rotulo}, faltam ${fmtRelogio(restante)} do bloco e ${fmtHoras(faltando)} de estudo. Toque para detalhes, arraste para mover.`
          : "Cronômetro de estudos de 3 horas. Toque para abrir, arraste para mover."}
        onPointerDown={aoPressionar} onPointerMove={aoMover}
        onPointerUp={aoSoltar} onPointerCancel={aoSoltar}
        onClick={() => { if (Date.now() > cliqueSuprimidoAte.current) alternarPainel(); }}
        onContextMenu={e => e.preventDefault()}
        tabIndex={modalExterno || painel ? -1 : 0}
        className={`cronometro-circulo pointer-events-auto absolute inset-0 select-none rounded-full ring-1 ring-violet-300/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white ${arrastando ? "cursor-grabbing" : "cursor-pointer"} ${alerta10 && !modalExterno ? "cronometro-alerta10" : ""} ${explosao && !painel ? "cronometro-explodindo" : ""}`}
        style={{ width: tam, height: tam, touchAction: "none",
          background: fundoBolinha, boxShadow: sombraBolinha,
          ...(alerta10 ? { animationDuration: `${pulsoAlertaSeg(restante)}s` } : {}) }}>
        {calor.chamas && fase && <span aria-hidden className="esfera-chamas"/>}
        <svg viewBox="0 0 84 84" aria-hidden className="cronometro-anel absolute inset-0 h-full w-full -rotate-90">
          <circle cx="42" cy="42" r={R} fill="none" strokeWidth="6" stroke="rgba(255,255,255,0.35)"/>
          <circle cx="42" cy="42" r={R} fill="none" stroke="rgba(255,255,255,0.95)" strokeWidth="6"
            strokeLinecap="round" strokeDasharray={CIRC}
            strokeDashoffset={CIRC * (1 - Math.min(1, Math.max(0, fracaoFase)))}
            style={{ transition: "stroke-dashoffset .5s linear, stroke .3s" }}/>
        </svg>
        {/* miolo sem ponteiros sobre o texto: ícone, tempo e rótulo
            empilhados com folga — "ESTUDAR" cabe inteiro no celular */}
        <span aria-hidden className="cronometro-ponteiros">
          <span className="ponteiro ponteiro-hora"/><span className="ponteiro ponteiro-minuto"/>
          <span className="ponteiro-centro"/>
        </span>
        <span className="cronometro-miolo absolute inset-0 z-10 flex flex-col items-center justify-center px-1 text-center" style={{ gap: 2 }}>
          <span aria-hidden className="leading-none text-white">{icone}</span>
          <span className="whitespace-nowrap font-mono font-bold leading-none text-white [text-shadow:0_1px_3px_rgba(0,0,0,0.45)]"
            style={{ fontSize: (fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h").length >= 7
              ? (tam < 80 ? 12 : 13.5) : (tam < 80 ? 15.5 : 17) }}>
            {fim ? "3h ✓" : fase ? fmtRelogio(restante) : "3h"}
          </span>
          <span className="max-w-[86%] whitespace-nowrap font-bold uppercase leading-none text-white/95 [text-shadow:0_1px_3px_rgba(0,0,0,0.45)]"
            style={{ fontSize: tam < 80 ? 8.5 : 9.5, letterSpacing: "0.04em" }}>
            {fim ? "fechado" : fase ? (estado!.rodando ? fase.tipo === "pausa" ? "pausa" : fase.tipo === "reta-final" ? "reta final" : "estudo" : "pausado") : "estudar"}
          </span>
        </span>
        {aviso && <span aria-hidden className="absolute -right-1 -top-1 h-3.5 w-3.5 animate-ping rounded-full bg-amber-400"/>}
      </button>
      {/* sem satélites ao lado da bolinha (pedido do John):
          recolocar/recolher ficam no painel e no rodapé */}
    </div>
    )}

    {/* aviso de transição: canto inferior direito, acima da barra de
        sessão/menu — nunca no meio da leitura (antes nascia colado na
        bolinha, cobrindo o texto da lei). Fecha no X ou sozinho em 10s. */}
    {aviso && !painel && !modalExterno && (
      <div role="status" className="fixed z-[80] flex max-h-[40dvh] w-[min(20rem,calc(100vw-24px))] items-start gap-2 overflow-y-auto rounded-2xl bg-slate-900 py-3 pl-4 pr-2 text-sm font-medium leading-5 text-white shadow-xl ring-1 ring-white/20"
        style={{ right: 12, bottom: reservaInferior + 12 }}>
        <span className="min-w-0 flex-1">{aviso}</span>
        <button type="button" aria-label="Fechar aviso" onClick={() => setAviso("")}
          className="grid h-11 w-11 min-h-11 shrink-0 place-items-center rounded-full text-white/80 transition hover:bg-white/10 hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white">
          <X size={16}/>
        </button>
      </div>
    )}

    {/* painel ao clicar: cartão arredondado proporcional (máx.
        560px, altura pelo conteúdo com teto), centrado na área de
        conteúdo acima do rodapé. Três faixas em fluxo — cabeçalho
        fixo (botões fechar/recolocar/recolher sempre visíveis e
        clicáveis, sem cobrir o conteúdo), miolo rolável com barra
        discreta + indicador "role para ver mais" e abas fixas no
        rodapé do cartão, sempre dentro e visíveis. Escape fecha. */}
    {painel && <>
      <div aria-hidden onClick={fecharPainel}
        className="fixed inset-0 z-[60] bg-slate-950/45 backdrop-blur-[2px]"/>
      <div className="pointer-events-none fixed inset-0 z-[70] flex items-center justify-center"
        style={{ padding: `12px 12px ${reservaInferior}px ${deslocSidebar + 12}px` }}>
      <div role="dialog" aria-modal="true" aria-label="Cronômetro de estudos" data-cronometro-painel
        className="cronometro-cartao bola-calor pointer-events-auto flex max-h-full w-full flex-col overflow-hidden shadow-[0_24px_60px_rgba(2,6,23,0.55)] ring-1 ring-white/40"
        style={{ width: larguraCartao, maxWidth: "100%", borderRadius: 28, ["--cron-cor" as string]: corEscolhida,
          background: fundoBolaGigante,
          boxShadow: calor.chamas ? calor.brilho : `0 24px 60px color-mix(in srgb, ${corEscolhida} 45%, transparent)`,
          animation: fechandoPainel
            ? "cronometroCartaoRecolhe .2s ease-in both"
            : "cronometroCartaoCresce .38s cubic-bezier(.22,1.15,.36,1) both",
          transformOrigin: `${origemX}px ${origemY}` }}>
        <div className="bola-conteudo flex min-h-0 w-full flex-1 flex-col px-5 pb-4 pt-3 sm:px-7">
          {/* barra de ações em fluxo: nada absoluto sobre o conteúdo */}
          <div className="relative z-10 flex w-full shrink-0 items-center justify-between gap-2">
            <button aria-label="Recolocar bolinha no canto seguro" title="Recolocar bolinha no canto"
              onClick={() => { fecharPainel(); recolocarNoDock(); }}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/15 text-white ring-1 ring-white/40 transition hover:bg-white/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"><Crosshair size={17}/></button>
            <span className="min-w-0 flex-1 truncate text-center text-[11px] font-bold uppercase tracking-[0.18em] text-white/70">
              Cronômetro</span>
            <button aria-label="Recolher bolinha do cronômetro" title="Recolher bolinha"
              onClick={() => { fecharPainel(); alternarRecolhida(true); }}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/15 text-white ring-1 ring-white/40 transition hover:bg-white/25 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"><Minimize2 size={17}/></button>
            <button ref={fecharBtnRef} aria-label="Fechar painel" title="Fechar (Esc)" onClick={fecharPainel}
              className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-white/20 text-white ring-1 ring-white/50 transition hover:bg-white/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white"><X size={19}/></button>
          </div>
          {/* cabeçalho fixo */}
          <div className="w-full shrink-0 px-2 pt-1 text-center">
            <div className="mx-auto mt-0.5 max-w-full text-balance break-words font-bold leading-snug text-white" style={{ fontSize: Math.max(15, Math.min(22, larguraCartao * 0.044)) }}>
              {fim ? "Sessão concluída" : fase ? fase.rotulo : `Sessão de ${fmtHoras(metaAtual)} de estudo`}
            </div>
            <div className="mt-0.5 font-mono font-bold leading-none text-white"
              style={{ fontSize: Math.max(36, Math.min(64, larguraCartao * 0.12)), ...(corAlerta ? { color: corAlerta } : {}) }}>
              {fim ? fmtHoras(metaAtual) : fase ? (estado?.modo === "progressiva" ? fmtRelogio(estudado) : fmtRelogio(restante)) : fmtHoras(metaAtual)}
            </div>
            <div className="mx-auto mt-1 max-w-full text-balance break-words font-bold leading-snug text-white/90" style={{ fontSize: Math.max(13, Math.min(19, larguraCartao * 0.038)) }}>{disciplinaTimer}</div>
          </div>

          <div className="relative mt-1.5 flex min-h-0 w-full flex-1 flex-col border-t border-white/15"
            style={{ paddingBottom: temMaisAbaixo ? 26 : 0, transition: "padding-bottom .2s" }}>
          {/* miolo rolável: fases, progresso e a seção da aba ativa.
              Ajustes/Editar rolam aqui dentro, toggles inteiros. */}
          <div ref={mioloRef} onScroll={atualizarIndicadorRolagem}
              className="cronometro-miolo-rolagem min-h-0 w-full flex-1 overflow-y-auto overscroll-contain px-1 pb-12 pt-2 text-center">
            <div className="font-semibold text-white/80" style={{ fontSize: Math.max(13, Math.min(17, larguraCartao * 0.034)) }}>
              {semSessao && !fim ? fasesAtuais.map(f => f.minutos).join(" + ")
                : `Feito ${fmtHoras(estudado)} · falta ${fmtHoras(faltando)}`}
            </div>
            {vistaBola === "principal" && <>
            <div className="mt-2 flex flex-wrap justify-center gap-1.5" aria-label="Fases da sessão">
              {fasesAtuais.map((f, i) => (
                <span key={i} className={`rounded-full px-2.5 py-1 font-bold ${
                  estado && !fim && i === estado.faseIdx ? "bg-violet-500 text-white ring-1 ring-white/40"
                  : estado && (fim || i < estado.faseIdx) ? "bg-emerald-500/85 text-white"
                  : "bg-white/15 text-white/85"}`}
                  style={{ fontSize: Math.max(12, Math.min(15, larguraCartao * 0.03)) }}>
                  {f.minutos}{f.tipo === "pausa" ? " pausa" : ""}
                </span>))}
            </div>
            <div className="mx-auto mt-2.5 h-3 w-[92%] overflow-hidden rounded-full bg-white/20" aria-hidden>
              <div className={`h-full rounded-full ${cor.fundo} transition-all duration-500`}
                style={{ width: `${Math.round(fracaoMeta * 100)}%`,
                  backgroundColor: corAlerta || corEscolhida }}/>
            </div>
            </>}
            {aviso && <p role="status" className="mt-2 w-full rounded-2xl bg-amber-400/25 px-3 py-2 text-sm font-semibold leading-5 text-white ring-1 ring-amber-300/40">{aviso}</p>}

            {vistaBola === "principal" && <>
              {semSessao && !fim && (
                <button onClick={() => iniciar()}
                  className="mt-3.5 flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-violet-600 py-3 text-lg font-bold text-white ring-1 ring-white/25 hover:bg-violet-500">
                  <Play size={20}/> Iniciar sessão
                </button>
              )}
              {!semSessao && !fim && estado && (
                <div className="mt-3 flex w-full justify-center gap-1.5">
                  <span className="flex min-h-11 flex-1 items-center justify-center rounded-full bg-white/15 px-3 py-2.5 text-sm font-bold text-white ring-1 ring-white/20">
                    {estado.rodando ? "Contando" : "Pausado"}</span>
                  {fase?.tipo === "pausa"
                    ? <button onClick={() => salvar(pularPausa(estado, Date.now()))}
                        className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-full bg-emerald-600 py-2.5 text-base font-bold text-white hover:bg-emerald-500">
                        <SkipForward size={17}/> Pular pausa</button>
                    : <button onClick={encerrar}
                        className="flex min-h-11 flex-1 items-center justify-center gap-1.5 rounded-full border border-red-300/60 bg-red-500/25 py-2.5 text-base font-bold text-white hover:bg-red-500/40">
                        <Square size={17}/> Encerrar</button>}
                </div>
              )}
              {fim && (
                <button onClick={() => iniciar()}
                  className="mt-3.5 flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-emerald-600 py-3 text-lg font-bold text-white ring-1 ring-white/25 hover:bg-emerald-500">
                  <Play size={20}/> Nova sessão
                </button>
              )}
            </>}
            {vistaBola === "editar" && <div className="mt-3 w-full">{secaoEditar}</div>}
            {vistaBola === "alertas" && <div className="mt-3 w-full">{secaoAlertas}</div>}
            {vistaBola === "ajustes" && <div className="mt-3 w-full">{secaoAjustes}</div>}

            {!semSessao && !fim && estado && (
              estado.rodando
                ? <button onClick={() => { creditarEstudo(estado, Date.now()); salvar(pausar(estado, Date.now())); }}
                    className="mx-auto mt-3 flex min-h-11 w-fit shrink-0 items-center justify-center gap-2 rounded-full border border-white/35 bg-white/15 px-6 py-2.5 text-base font-bold text-white hover:bg-white/25">
                    <Pause size={17}/> Pausar</button>
                : <button onClick={() => salvar(retomar(estado, Date.now()))}
                    className="mx-auto mt-3 flex min-h-11 w-fit shrink-0 items-center justify-center gap-2 rounded-full bg-violet-600 px-6 py-2.5 text-base font-bold text-white ring-1 ring-white/25 hover:bg-violet-500">
                    <Play size={17}/> Retomar</button>)}
            <div className="mx-auto mt-2.5 flex w-fit max-w-full flex-wrap items-center justify-center gap-2">
            <button onClick={() => { fecharPainel(); setTelaCheia(true); }}
              className="flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-full border border-white/35 bg-white/15 px-5 py-2 text-sm font-bold text-white hover:bg-white/25">
              <Maximize2 size={16}/> Tela cheia
            </button>
            <button onClick={() => void abrirJanelaFlutuante()}
              aria-label={pipAberto ? "Fechar janela flutuante do cronômetro" : "Abrir cronômetro em janela flutuante fora da página"}
              className={`flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-full px-5 py-2 text-sm font-bold text-white ring-1 ring-white/25 ${pipAberto ? "bg-violet-600 hover:bg-violet-500" : "border border-white/35 bg-white/15 hover:bg-white/25"}`}>
              <PictureInPicture2 size={16}/> {pipAberto ? "Fechar janela flutuante" : "Janela flutuante"}
            </button>
            </div>
            <p className="mx-auto mt-1.5 max-w-sm text-center text-[12px] leading-5 text-white/70">
              {pipSuportado
                ? "No computador, a janela flutuante acompanha você em outras abas e programas, inclusive nas pausas."
                : "Neste aparelho o navegador não deixa flutuar sobre outros apps: o acompanhamento é pelo título da guia, som/voz e notificação."}
            </p>
          </div>

            {temMaisAbaixo && (
              <span aria-hidden className="pointer-events-none absolute bottom-0.5 left-1/2 z-10 flex -translate-x-1/2 items-center gap-0.5 whitespace-nowrap rounded-full bg-slate-950/70 px-2.5 py-0.5 text-[11px] font-bold text-white ring-1 ring-white/30">
                Role para ver mais <ChevronDown size={14}/>
              </span>)}
          </div>

          {/* abas fixas: sempre dentro do cartão e visíveis */}
          <div className="mt-2 grid w-full shrink-0 grid-cols-4 rounded-full bg-white/15 p-1 ring-1 ring-white/20" role="tablist" aria-label="Seções do cronômetro">
            {([["principal", "Tempo"], ["editar", "Editar"], ["alertas", "Alertas"], ["ajustes", "Ajustes"]] as const).map(([v, rotulo]) => (
              <button key={v} role="tab" aria-selected={vistaBola === v}
                onClick={() => setVistaBola(v)}
                className={`min-h-11 whitespace-nowrap rounded-full px-1 py-2 font-bold transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white ${vistaBola === v ? "bg-violet-600 text-white shadow" : "text-white/85 hover:bg-white/10 hover:text-white"}`}
                style={{ fontSize: larguraCartao < 380 ? 13 : 14.5 }}>
                {rotulo}
              </button>
            ))}
          </div>
        </div>
      </div>
      </div>
    </>}

    {/* cronômetro grande em tela cheia (janela do app; o botão de
        expandir pede também a tela cheia do navegador) */}
    {telaCheia && (
      <div role="dialog" aria-modal="true" aria-label="Cronômetro em tela cheia"
        data-cronometro-painel
        className="fixed inset-0 z-[85] flex flex-col items-center justify-center gap-4 overflow-y-auto px-4 py-8 text-center text-white"
        style={{ background: fundoBolaGigante }}>
        <button aria-label="Sair da tela cheia do cronômetro"
          onClick={() => { setTelaCheia(false);
            if (document.fullscreenElement) void document.exitFullscreen().catch(() => {}); }}
          className="absolute right-4 top-4 grid h-11 w-11 place-items-center rounded-full bg-white/10 hover:bg-white/20">
          <X size={18}/></button>
        <div className="text-xs font-bold uppercase tracking-[0.22em] text-white/70">
          {disciplinaTimer}</div>
        <div className="text-lg font-bold">
          {fim ? "Sessão concluída" : fase ? fase.rotulo : "Pronto para estudar"}</div>
        <div className="font-mono font-bold leading-none tabular-nums"
          style={{ fontSize: "clamp(72px, 18vw, 190px)" }}>
          {fim ? fmtHoras(metaAtual) : fase
            ? (estado?.modo === "progressiva" ? fmtRelogio(estudado) : fmtRelogio(restante))
            : fmtHoras(metaAtual)}
        </div>
        <div className="h-2.5 w-[min(560px,86vw)] overflow-hidden rounded-full bg-white/15" aria-hidden>
          <div className="h-full rounded-full bg-white transition-all duration-500"
            style={{ width: `${Math.round(fracaoMeta * 100)}%` }}/>
        </div>
        <div className="text-sm font-medium text-white/80">
          Feito {fmtHoras(estudado)} · falta {fmtHoras(faltando)}
          {config.focoAtivo && estado?.rodando
            ? ` · modo foco${saidasFoco ? ` · ${saidasFoco} saída(s) da aba` : ""}` : ""}
        </div>
        {aviso && <p role="status" className="max-w-md rounded-full bg-white/10 px-4 py-2 text-sm">{aviso}</p>}
        <div className="flex flex-wrap items-center justify-center gap-2">
          {!estado || fim
            ? <button onClick={() => iniciar()}
                className="flex items-center gap-2 rounded-full bg-white px-6 py-3 font-bold text-violet-900 hover:bg-violet-100">
                <Play size={18}/> Iniciar</button>
            : estado.rodando
              ? <button onClick={() => { creditarEstudo(estado, Date.now());
                    guardarOndeParei(estado); salvar(pausar(estado, Date.now())); }}
                  className="flex items-center gap-2 rounded-full bg-white px-6 py-3 font-bold text-violet-900 hover:bg-violet-100">
                  <Pause size={18}/> Pausar</button>
              : <button onClick={() => salvar(retomar(estado, Date.now()))}
                  className="flex items-center gap-2 rounded-full bg-white px-6 py-3 font-bold text-violet-900 hover:bg-violet-100">
                  <Play size={18}/> Retomar</button>}
          {estado && !fim && fase?.tipo === "pausa" && (
            <button onClick={() => salvar(pularPausa(estado, Date.now()))}
              className="flex items-center gap-2 rounded-full bg-emerald-500 px-5 py-3 font-bold text-white hover:bg-emerald-600">
              <SkipForward size={17}/> Pular pausa</button>)}
          {estado && !fim && (
            <button onClick={() => { encerrar(); setTelaCheia(false); }}
              className="flex items-center gap-2 rounded-full border border-white/40 px-5 py-3 font-bold hover:bg-white/10">
              <Square size={16}/> Encerrar</button>)}
          <button aria-label="Alternar tela cheia do navegador"
            onClick={() => { try {
              if (document.fullscreenElement) void document.exitFullscreen();
              else void document.documentElement.requestFullscreen();
            } catch {} }}
            className="grid h-11 w-11 place-items-center rounded-full border border-white/40 hover:bg-white/10">
            <Maximize2 size={17}/></button>
          <button aria-label="Configurações do timer"
            onClick={() => { setTelaCheia(false); setVistaBola("ajustes");
              if (!painel) alternarPainel(); }}
            className="grid h-11 w-11 place-items-center rounded-full border border-white/40 hover:bg-white/10">
            <Settings2 size={17}/></button>
        </div>
        <div className="flex flex-wrap justify-center gap-1.5" aria-label="Fases da sessão">
          {fasesAtuais.map((f, i) => (
            <span key={i} className={`rounded-full px-2.5 py-1 text-[11px] font-bold ${
              estado && !fim && i === estado.faseIdx ? "bg-white text-violet-900"
              : estado && (fim || i < estado.faseIdx) ? "bg-emerald-400/80 text-emerald-950"
              : "bg-white/10 text-white/75"}`}>
              {f.minutos}{f.tipo === "pausa" ? " pausa" : ""}
            </span>))}
        </div>
      </div>
    )}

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
