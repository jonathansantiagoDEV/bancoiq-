"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Megaphone, Square, Volume2 } from "lucide-react";
import { AUDIO_COMANDANTE_ZERO, AUDIO_TESTE_COMANDANTE, audioSimulado, fraseSimulado } from "../lib/comandanteFrases";
import { ESTADO_ZERO_INICIAL, falaEncerramentoZero } from "../lib/comandanteZeroFalas";

// Modo Comandante: o John em forma de anime gritando com ele mesmo.
// Preferência salva neste aparelho (localStorage), sincronizada entre
// telas por evento. Desligado = site exatamente como antes.
export type ComandantePrefs = {
  ligado: boolean; voz: boolean; auto: boolean;
  // Sem fonte de voz configurável: leitura e reações são sempre áudio
  // do comandante (servidor/MP3). Voz do aparelho é proibida.
};
const CHAVE = "bancoiq_comandante";
const EVENTO = "bancoiq-comandante";
const PADRAO: ComandantePrefs = { ligado: false, voz: true, auto: true };

function lerPrefs(): ComandantePrefs {
  try {
    const raw = localStorage.getItem(CHAVE);
    if (!raw) return PADRAO;
    const p = JSON.parse(raw);
    return {
      ligado: !!p.ligado, voz: true, auto: true, // ligado = comandante lê e reage, sem interruptores separados
    };
  } catch { return PADRAO; }
}
function salvarPrefs(p: ComandantePrefs) {
  try { localStorage.setItem(CHAVE, JSON.stringify(p)); } catch {}
  window.dispatchEvent(new CustomEvent(EVENTO, { detail: p }));
}
export function useComandantePrefs(): [ComandantePrefs, (p: Partial<ComandantePrefs>) => void] {
  const [prefs, setPrefs] = useState<ComandantePrefs>(PADRAO);
  useEffect(() => {
    setPrefs(lerPrefs());
    const on = (e: Event) => setPrefs((e as CustomEvent<ComandantePrefs>).detail);
    window.addEventListener(EVENTO, on);
    return () => window.removeEventListener(EVENTO, on);
  }, []);
  const mudar = useCallback((p: Partial<ComandantePrefs>) => {
    const novo = { ...lerPrefs(), ...p };
    setPrefs(novo); salvarPrefs(novo);
  }, []);
  return [prefs, mudar];
}

// ------------------------------------------------- leitura (servidor)
// A leitura da questão é áudio gerado no backend, na voz grave do
// comandante — igual em qualquer aparelho. speechSynthesis do aparelho
// é PROIBIDO (saía outra voz, feia, que não era o comandante).
const API_COMANDANTE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
let geracaoAudio = 0;
const cacheLeitura = new Map<string, Promise<string>>();
// Versão visível no interruptor: o John confirma no celular se a
// versão nova já chegou (cache antigo era uma das causas do silêncio).
export const VERSAO_VOZ_COMANDANTE = "voz-3";

// ------------------------------------------------- elemento de áudio único
// CAUSA RAIZ no celular: cada áudio criava um `new Audio()` novo DEPOIS
// de um fetch assíncrono. No Chrome Android, play() fora do gesto do
// usuário é bloqueado (NotAllowedError) e a leitura morria em silêncio.
// Correção: UM elemento reutilizável, desbloqueado dentro do toque
// (ligar/iniciar/ouvir), usado para abertura, leitura e reações. Um
// elemento que já tocou num gesto pode tocar depois sem novo gesto.
let elementoAudio: HTMLAudioElement | null = null;
let desbloqueado = false;
let idReproducao = 0;
let pendenteBloqueado: (() => void) | null = null;
const SILENCIO = "data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YQAAAAA=";

function obterElementoAudio(): HTMLAudioElement {
  if (!elementoAudio) {
    elementoAudio = new Audio();
    elementoAudio.preload = "auto";
    // playsInline: sem isso alguns navegadores móveis tratam como vídeo.
    elementoAudio.setAttribute("playsinline", "true");
  }
  return elementoAudio;
}

export function desbloquearComandante() {
  // Chamar SINCRONAMENTE dentro do toque (ligar/iniciar/ouvir enunciado).
  try {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (Ctx) void new Ctx().resume();
  } catch {}
  try {
    const audio = obterElementoAudio();
    if (desbloqueado || !audio.paused) return;
    const volume = audio.volume;
    audio.volume = 0;
    audio.src = SILENCIO;
    const promessa = audio.play();
    const concluir = () => {
      // Só pausa se o elemento ainda estiver no silêncio: se a reação/
      // leitura já trocou o src, pausar aqui mataria o áudio do John.
      if (audio.src === SILENCIO) {
        try { audio.pause(); audio.currentTime = 0; } catch {}
        audio.volume = volume;
      }
      desbloqueado = true;
    };
    if (promessa && typeof promessa.catch === "function") {
      promessa.then(concluir).catch(() => { audio.volume = volume; });
    } else concluir();
  } catch {}
}

// Se um play() for bloqueado, o próximo toque em qualquer lugar da tela
// tenta de novo — sem o John precisar adivinhar o que aconteceu.
let desbloqueioGlobalInstalado = false;
function instalarDesbloqueioGlobal() {
  if (desbloqueioGlobalInstalado || typeof document === "undefined") return;
  desbloqueioGlobalInstalado = true;
  const aoTocar = () => {
    desbloquearComandante();
    if (pendenteBloqueado) {
      const tentar = pendenteBloqueado;
      pendenteBloqueado = null;
      tentar();
    }
  };
  document.addEventListener("pointerdown", aoTocar, true);
  document.addEventListener("keydown", aoTocar, true);
}

// Acorda o servidor gratuito (Render hiberna) já na tela de configuração,
// para a primeira leitura não pagar o custo de acordar + sintetizar.
let aquecido = false;
export function aquecerComandante() {
  if (aquecido || typeof window === "undefined") return;
  aquecido = true;
  instalarDesbloqueioGlobal();
  void fetch(`${API_COMANDANTE}/comandante/aquecer`).catch(() => { aquecido = false; });
}

function buscarAudioLeitura(texto: string): Promise<string> {
  const existente = cacheLeitura.get(texto);
  if (existente) return existente;
  const promessa = (async () => {
    let ultimoErro: unknown = null;
    for (let tentativa = 0; tentativa < 2; tentativa++) {
      try {
        const controle = new AbortController();
        const limite = window.setTimeout(() => controle.abort(), 60000); // Render frio pode demorar
        const r = await fetch(`${API_COMANDANTE}/comandante/ler`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ texto }),
          signal: controle.signal,
        });
        window.clearTimeout(limite);
        if (!r.ok) throw new Error(`leitura ${r.status}`);
        const blob = await r.blob();
        if (!blob.size) throw new Error("leitura vazia");
        return URL.createObjectURL(blob);
      } catch (e) { ultimoErro = e; }
    }
    cacheLeitura.delete(texto); // falha não fica em cache: pode tentar de novo
    throw ultimoErro instanceof Error ? ultimoErro : new Error("leitura falhou");
  })();
  cacheLeitura.set(texto, promessa);
  return promessa;
}

// Pré-busca do áudio da próxima questão enquanto o John responde a atual.
export function preCarregarLeitura(texto: string) {
  if (texto) void buscarAudioLeitura(texto).catch(() => {});
}

// ------------------------------------------------- voz gravada (MP3)
// Frases de reação pré-gravadas em /comandante-voz/*.mp3: voz masculina
// grave e firme, igual em qualquer aparelho — sem depender da voz que o
// navegador entrega. Um áudio por vez: tocar outro para o anterior.
const EVENTO_AUDIO_PAROU = "bancoiq-comandante-audio-parou";
function avisarAudioParou() {
  try { window.dispatchEvent(new Event(EVENTO_AUDIO_PAROU)); } catch {}
}
export function pararAudioGravado() {
  idReproducao++;
  pendenteBloqueado = null;
  if (elementoAudio) {
    try { elementoAudio.pause(); elementoAudio.currentTime = 0; } catch {}
    elementoAudio.onended = null;
    elementoAudio.onerror = null;
  }
  avisarAudioParou();
}
// Reação/leitura é SOMENTE áudio do comandante (MP3 gravado ou gerado no
// servidor). Se o play() for bloqueado pelo navegador móvel, chama
// aoBloqueado e guarda a tentativa para o próximo toque — nunca silêncio
// misterioso, nunca voz do aparelho.
export function tocarAudioGravado(
  src: string,
  opcoes?: { aoTerminar?: () => void; aoFalhar?: () => void; aoBloqueado?: () => void },
) {
  if (typeof window === "undefined") return false;
  instalarDesbloqueioGlobal();
  const meuId = ++idReproducao;
  pendenteBloqueado = null;
  const audio = obterElementoAudio();
  let tentativas = 0;
  let resolvido = false;
  const vigente = () => meuId === idReproducao && !resolvido;
  const falhou = () => {
    if (!vigente()) return;
    if (tentativas < 3) { tentar(); return; }
    resolvido = true;
    avisarAudioParou();
    opcoes?.aoFalhar?.();
  };
  const tentar = () => {
    if (!vigente()) return;
    tentativas++;
    try {
      audio.pause();
      audio.src = tentativas > 2 && !src.startsWith("blob:") && !src.startsWith("data:") ? `${src}?retry=1` : src;
      // load() explícito: no Chrome Android, trocar o src do elemento
      // reutilizado sem load() pode deixar o play() pendurado/abortado.
      try { audio.load(); } catch {}
      audio.volume = 1;
      audio.onended = () => {
        if (!vigente()) return;
        resolvido = true;
        avisarAudioParou();
        opcoes?.aoTerminar?.();
      };
      audio.onerror = falhou;
      const promessa = audio.play();
      if (promessa && typeof promessa.catch === "function") {
        promessa.then(() => { desbloqueado = true; }).catch((erro: unknown) => {
          if (!vigente()) return;
          const nome = (erro as { name?: string })?.name || "";
          if (nome === "NotAllowedError") {
            // Autoplay bloqueado: avisa e tenta de novo no próximo toque.
            resolvido = true;
            pendenteBloqueado = () => tocarAudioGravado(src, opcoes);
            avisarAudioParou();
            opcoes?.aoBloqueado?.();
          } else if (nome === "AbortError") {
            // CAUSA do esculacho mudo (voz-2): responder pausa a leitura
            // e troca o src do mesmo elemento; o play() da reação rejeita
            // com AbortError e a reprodução NÃO começa. Ignorar = silêncio.
            // Correção: retentar já, com load() novo, enquanto vigente.
            if (audio.paused && tentativas < 4) window.setTimeout(() => { if (vigente() && audio.paused) tentar(); }, 60);
            else if (audio.paused) falhou();
          } else falhou();
        });
      }
    } catch { falhou(); }
  };
  tentar();
  return true;
}
// Para tudo e invalida leitura ainda buscando áudio no servidor,
// para a questão antiga não falar por cima da nova.
export function pararVoz() {
  geracaoAudio++;
  pararAudioGravado();
}

// ------------------------------------------------- Comandante Zero (voz do John)
// Apresentação gravada pelo próprio John ("Comandante Zero — Operação
// DPE-PB"). Só toca quando ele toca no botão; tocar de novo, iniciar
// questão, responder ou desligar o modo interrompe (pararVoz global).
export function BotaoComandanteZero() {
  const [tocando, setTocando] = useState(false);
  const [aviso, setAviso] = useState("");
  useEffect(() => {
    const parou = () => setTocando(false);
    window.addEventListener(EVENTO_AUDIO_PAROU, parou);
    return () => window.removeEventListener(EVENTO_AUDIO_PAROU, parou);
  }, []);
  const alternar = () => {
    if (tocando) { pararVoz(); setTocando(false); return; }
    setAviso("");
    const ok = tocarAudioGravado(AUDIO_COMANDANTE_ZERO, {
      aoTerminar: () => setTocando(false),
      aoFalhar: () => {
        setTocando(false);
        setAviso("Não consegui tocar o áudio do Comandante Zero agora. Confere a conexão e tenta de novo, SOLDADO!");
      },
    });
    setTocando(ok);
    if (!ok) setAviso("Não consegui tocar o áudio do Comandante Zero agora. Tenta de novo, SOLDADO!");
  };
  return (
    <span className="inline-flex flex-wrap items-center gap-2">
      <button
        type="button" onClick={alternar} aria-pressed={tocando}
        className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700"
      >
        {tocando ? <><Square size={14} /> Parar o Comandante Zero</> : <><Megaphone size={14} /> Ouvir o Comandante Zero</>}
      </button>
      <span className="text-xs font-medium text-red-900/80">Operação DPE-PB — com a tua voz, John.</span>
      {aviso && <span className="w-full text-xs font-medium text-red-800">{aviso}</span>}
    </span>
  );
}

// ------------------------------------------------------------ interruptor
export function ComandanteToggle() {
  const [prefs, mudar] = useComandantePrefs();
  useEffect(() => { if (prefs.ligado) aquecerComandante(); }, [prefs.ligado]);
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2.5">
      <img src="/comandante.webp" alt="" width={28} height={37} className="h-9 w-7 shrink-0 rounded-md object-cover object-top" />
      <div className="min-w-0 flex-1">
        <div className="text-sm font-bold text-red-900">Modo Comandante</div>
        <div className="text-xs text-red-900/80">Comandante Zero — Operação DPE-PB: lê o enunciado e grita contigo. <span className="opacity-60">({VERSAO_VOZ_COMANDANTE})</span></div>
      </div>
      <button
        type="button" role="switch" aria-checked={prefs.ligado}
        aria-label="Modo Comandante"
        onClick={() => { if (prefs.ligado) pararVoz(); else { desbloquearComandante(); aquecerComandante(); } mudar({ ligado: !prefs.ligado, voz: true, auto: true }); }}
        className={`relative h-7 w-12 shrink-0 rounded-full transition ${prefs.ligado ? "bg-red-600" : "bg-slate-300"}`}
      >
        <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${prefs.ligado ? "left-[22px]" : "left-0.5"}`} />
      </button>
      <span className="text-xs font-semibold text-red-900">{prefs.ligado ? "Ligado" : "Desligado"}</span>
      {prefs.ligado && (
        <div className="w-full border-t border-red-200 pt-2.5">
          <BotaoComandanteZero />
          <p className="mt-2 text-xs font-medium text-red-900/80">Ligado, o comandante lê o enunciado ao abrir cada questão e reage na hora que você responde. Sem narrador, sem ler alternativas.</p>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------ painel na questão
export type Reacao = { tipo: "elogio" | "esculacho" | "neutro"; frase: string; audio?: string; id: number } | null;

export function ComandantePanel({ questaoId, textoQuestao, textoProximaQuestao, reacao, respondendo }: {
  questaoId: number;
  textoQuestao: string; // SOMENTE o enunciado (sem alternativas), por decisão do John
  textoProximaQuestao?: string; // enunciado da próxima, para pré-busca do áudio
  reacao: Reacao;
  respondendo: boolean;
}) {
  const [prefs] = useComandantePrefs();
  // Estado da leitura SEMPRE visível: preparando, lendo, bloqueada ou
  // falhou (com botão manual). Silêncio sem explicação é proibido.
  const [estadoLeitura, setEstadoLeitura] = useState<"ociosa" | "preparando" | "lendo" | "bloqueada" | "falhou">("ociosa");
  const [aviso, setAviso] = useState("");
  const [reacaoFalhou, setReacaoFalhou] = useState(false);
  const ultimaReacao = useRef(0);
  const textoRef = useRef(textoQuestao);
  textoRef.current = textoQuestao;

  useEffect(() => { if (prefs.ligado) aquecerComandante(); }, [prefs.ligado]);

  // Trocar de questão interrompe qualquer leitura em andamento.
  useEffect(() => { pararVoz(); setEstadoLeitura("ociosa"); setAviso(""); }, [questaoId]);
  useEffect(() => () => pararVoz(), []);

  const lerQuestao = useCallback(() => {
    const geracao = geracaoAudio;
    const texto = textoRef.current;
    setAviso("");
    setEstadoLeitura("preparando"); // indicador imediato, mesmo com servidor lento
    void buscarAudioLeitura(texto).then((url) => {
      if (geracao !== geracaoAudio) return; // respondeu/avançou: não fala
      tocarAudioGravado(url, {
        aoTerminar: () => setEstadoLeitura("ociosa"),
        aoBloqueado: () => {
          setEstadoLeitura("bloqueada");
          setAviso("Soldado, o navegador bloqueou minha voz automática. Toque em Ouvir enunciado!");
        },
        aoFalhar: () => {
          setEstadoLeitura("falhou");
          setAviso("Soldado, não consegui tocar a leitura agora. Toque em Ouvir enunciado para tentar de novo!");
        },
      });
      setEstadoLeitura("lendo");
    }).catch(() => {
      if (geracao !== geracaoAudio) return;
      setEstadoLeitura("falhou");
      setAviso("Soldado, o servidor não conseguiu gerar minha leitura agora. Toque em Ouvir enunciado para tentar de novo!");
    });
  }, []);

  // Botão manual: o toque desbloqueia o elemento e a leitura entra
  // mesmo se o fetch demorar (elemento já autorizado pelo gesto).
  const ouvirManual = useCallback(() => {
    desbloquearComandante();
    lerQuestao();
  }, [lerQuestao]);

  useEffect(() => {
    if (!prefs.ligado || !respondendo) return;
    // Abertura pendente: busca o áudio da leitura JÁ (em paralelo com a
    // abertura) para não somar latências; quem toca é o encadeamento.
    if (reacao?.tipo === "neutro" && reacao.id !== ultimaReacao.current) {
      preCarregarLeitura(textoRef.current);
      return;
    }
    const t = window.setTimeout(lerQuestao, 60);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId, prefs.ligado, respondendo]);

  useEffect(() => {
    if (prefs.ligado && respondendo && textoProximaQuestao) preCarregarLeitura(textoProximaQuestao);
  }, [prefs.ligado, respondendo, textoProximaQuestao]);

  // Reação/abertura: SOMENTE MP3 gravado do Zero, nunca voz do aparelho.
  // prefs nasce desligado e carrega no efeito seguinte; por isso NÃO
  // marcar a reação como tocada antes de prefs.ligado ser verdade.
  // Abertura bloqueada/falhada NÃO bloqueia a leitura: ela entra mesmo assim.
  useEffect(() => {
    if (!reacao || reacao.id === ultimaReacao.current) return;
    if (!prefs.ligado) return; // aguarda prefs carregarem; não consome
    ultimaReacao.current = reacao.id;
    setEstadoLeitura("ociosa");
    setReacaoFalhou(false);
    pararVoz(); // responder interrompe leitura e o Comandante Zero
    const depois = reacao.tipo === "neutro" && respondendo ? lerQuestao : undefined;
    if (reacao.audio) {
      tocarAudioGravado(reacao.audio, {
        aoTerminar: depois,
        aoFalhar: depois ?? (() => { setReacaoFalhou(true); setAviso("Soldado, minha reação não tocou. Toque em Ouvir reação!"); }),
        aoBloqueado: depois ?? (() => { setReacaoFalhou(true); setAviso("Soldado, o navegador bloqueou minha reação. Toque em Ouvir reação!"); }),
      });
    } else {
      depois?.(); // sem MP3: silêncio visual, jamais TTS do aparelho
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reacao, prefs.ligado]);

  if (!prefs.ligado) return null;

  const frase = reacao?.frase || "ATENÇÃO, SOLDADO! APRESENTE-SE! HOJE NÃO É DIA DE DESCULPAS. É DIA DE EVOLUÇÃO!";
  const anim = reacao ? (reacao.tipo === "esculacho" ? "comandante-tremida" : "comandante-pulso") : "comandante-entra";

  return (
    <div className="comandante-entra mt-4 flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-3 sm:p-4" aria-live="polite">
      <img
        src="/comandante.webp" alt="Você em forma de anime, como comandante, gritando"
        width={72} height={95}
        className={`${anim} h-20 w-14 shrink-0 rounded-xl object-cover object-top shadow-sm sm:h-24 sm:w-[72px]`}
        key={reacao?.id ?? "espera"}
      />
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-extrabold uppercase tracking-wider text-red-700">Comandante Zero</div>
        <p className={`mt-1 break-words text-sm font-bold leading-6 ${reacao?.tipo === "elogio" ? "text-emerald-800" : "text-red-900"}`}>{frase}</p>
        {estadoLeitura === "preparando" && (
          <p className="mt-1 flex items-center gap-2 text-xs font-semibold text-red-800">
            <span className="inline-block h-3 w-3 animate-spin rounded-full border-2 border-red-300 border-t-red-700" aria-hidden="true" />
            Comandante preparando a leitura do enunciado…
          </p>
        )}
        {estadoLeitura === "lendo" && <p className="mt-1 text-xs font-semibold text-red-800">Comandante lendo o enunciado…</p>}
        {aviso && <p className="mt-1 text-xs font-medium text-red-800">{aviso}</p>}
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          {respondendo && estadoLeitura === "lendo" ? (
            <button type="button" onClick={() => { pararVoz(); setEstadoLeitura("ociosa"); }} className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
              <Square size={14} /> Parar o comandante
            </button>
          ) : respondendo ? (
            <button type="button" onClick={ouvirManual} className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
              <Volume2 size={14} /> Ouvir enunciado
            </button>
          ) : null}
          {reacaoFalhou && reacao?.audio && (
            <button type="button" onClick={() => { desbloquearComandante(); setReacaoFalhou(false); setAviso(""); tocarAudioGravado(reacao.audio!, { aoFalhar: () => setReacaoFalhou(true), aoBloqueado: () => setReacaoFalhou(true) }); }} className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
              <Volume2 size={14} /> Ouvir reação
            </button>
          )}
          <BotaoComandanteZero />
        </div>
      </div>
    </div>
  );
}


// ------------------------------------------------- encerramento da sessão
export function ComandanteEncerramento({ percentual, total }: { percentual: number; total: number }) {
  const [prefs] = useComandantePrefs();
  const [fala] = useState(() => falaEncerramentoZero(percentual, ESTADO_ZERO_INICIAL));
  const jaTocou = useRef(false);
  const ouvir = useCallback(() => {
    tocarAudioGravado(fala.audio);
  }, [fala]);
  useEffect(() => {
    if (!prefs.ligado || jaTocou.current || total === 0) return;
    jaTocou.current = true;
    ouvir();
  }, [prefs.ligado, total, ouvir]);
  useEffect(() => () => pararVoz(), []);
  if (!prefs.ligado || total === 0) return null;
  return (
    <div className="comandante-entra mt-5 flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4" aria-live="polite">
      <img src="/comandante.webp" alt="Você em forma de anime, como comandante, gritando" width={72} height={95}
        className={`${percentual >= 70 ? "comandante-pulso" : "comandante-tremida"} h-20 w-14 shrink-0 rounded-xl object-cover object-top shadow-sm sm:h-24 sm:w-[72px]`} />
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-extrabold uppercase tracking-wider text-red-700">Comandante Zero — encerramento</div>
        <p className={`mt-1 break-words text-sm font-bold leading-6 ${percentual >= 70 ? "text-emerald-800" : "text-red-900"}`}>{fala.frase}</p>
        {(
          <button type="button" onClick={ouvir}
            className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
            <Volume2 size={14} /> Ouvir o comandante
          </button>
        )}
      </div>
    </div>
  );
}

// ------------------------------------------------------------ resultado do simulado
export function ComandanteSimulado({ nota }: { nota: number }) {
  const [prefs] = useComandantePrefs();
  const frase = fraseSimulado(nota);
  const jaTocou = useRef(false);
  const ouvir = useCallback(() => {
    tocarAudioGravado(audioSimulado(nota));
  }, [nota, frase]);
  // Resultado só aparece depois de entregar o simulado (interação do
  // John): toca a frase da faixa uma vez, se a voz estiver ligada.
  useEffect(() => {
    if (!prefs.ligado || jaTocou.current) return;
    jaTocou.current = true;
    ouvir();
  }, [prefs.ligado, ouvir]);
  useEffect(() => () => pararVoz(), []);
  if (!prefs.ligado) return null;
  return (
    <div className="comandante-entra flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4" aria-live="polite">
      <img src="/comandante.webp" alt="Você em forma de anime, como comandante, gritando" width={72} height={95}
        className={`${nota >= 70 ? "comandante-pulso" : "comandante-tremida"} h-20 w-14 shrink-0 rounded-xl object-cover object-top shadow-sm sm:h-24 sm:w-[72px]`} />
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-extrabold uppercase tracking-wider text-red-700">Comandante Zero</div>
        <p className={`mt-1 break-words text-sm font-bold leading-6 ${nota >= 70 ? "text-emerald-800" : "text-red-900"}`}>{frase}</p>
        {(
          <button type="button" onClick={ouvir}
            className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
            <Volume2 size={14} /> Ouvir o comandante
          </button>
        )}
      </div>
    </div>
  );
}
