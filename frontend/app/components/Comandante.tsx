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

export function desbloquearComandante() {
  // Toque do usuário (ligar/iniciar): destrava o áudio do navegador.
  try {
    const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (Ctx) void new Ctx().resume();
  } catch {}
}

function buscarAudioLeitura(texto: string): Promise<string> {
  const existente = cacheLeitura.get(texto);
  if (existente) return existente;
  const promessa = (async () => {
    let ultimoErro: unknown = null;
    for (let tentativa = 0; tentativa < 2; tentativa++) {
      try {
        const controle = new AbortController();
        const limite = window.setTimeout(() => controle.abort(), 45000);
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
let audioAtual: HTMLAudioElement | null = null;
const EVENTO_AUDIO_PAROU = "bancoiq-comandante-audio-parou";
function avisarAudioParou() {
  try { window.dispatchEvent(new Event(EVENTO_AUDIO_PAROU)); } catch {}
}
export function pararAudioGravado() {
  if (!audioAtual) return;
  try { audioAtual.pause(); audioAtual.currentTime = 0; } catch {}
  audioAtual = null;
  avisarAudioParou();
}
// Reação é SOMENTE o MP3 gravado do Comandante Zero. Se o arquivo
// falhar (rede/play rejeitado), tenta o MP3 de novo uma vez; em
// último caso, silêncio + aoFalhar. NUNCA cai para a voz do aparelho
// — era essa a "outra voz" que o John ouviu ao responder.
export function tocarAudioGravado(
  src: string,
  opcoes?: { aoTerminar?: () => void; aoFalhar?: () => void },
) {
  if (typeof window === "undefined") return false;
  pararAudioGravado();
  let tentativas = 0;
  const tentar = () => {
    tentativas++;
    const audio = new Audio(tentativas > 1 && !src.startsWith("blob:") ? `${src}?retry=1` : src);
    audio.preload = "auto";
    audioAtual = audio;
    let resolvido = false;
    const falhou = () => {
      if (resolvido) return;
      resolvido = true;
      if (audioAtual !== audio) return; // outro áudio assumiu: não interfere
      audioAtual = null;
      if (tentativas < 2) { tentar(); return; }
      avisarAudioParou();
      opcoes?.aoFalhar?.();
    };
    audio.addEventListener("error", falhou);
    audio.addEventListener("ended", () => {
      if (resolvido) return;
      resolvido = true;
      if (audioAtual === audio) audioAtual = null;
      avisarAudioParou();
      opcoes?.aoTerminar?.();
    });
    try {
      const promessa = audio.play();
      if (promessa && typeof promessa.catch === "function") promessa.catch(falhou);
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
  return (
    <div className="flex flex-wrap items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-3 py-2.5">
      <img src="/comandante.webp" alt="" width={28} height={37} className="h-9 w-7 shrink-0 rounded-md object-cover object-top" />
      <div className="min-w-0 flex-1">
        <div className="text-sm font-bold text-red-900">Modo Comandante</div>
        <div className="text-xs text-red-900/80">Comandante Zero — Operação DPE-PB: lê o enunciado e grita contigo.</div>
      </div>
      <button
        type="button" role="switch" aria-checked={prefs.ligado}
        aria-label="Modo Comandante"
        onClick={() => { if (prefs.ligado) pararVoz(); else desbloquearComandante(); mudar({ ligado: !prefs.ligado, voz: true, auto: true }); }}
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
  const [lendo, setLendo] = useState(false);
  const [aviso, setAviso] = useState("");
  const ultimaReacao = useRef(0);

  // Trocar de questão interrompe qualquer leitura em andamento.
  useEffect(() => { pararVoz(); setLendo(false); setAviso(""); }, [questaoId]);
  useEffect(() => () => pararVoz(), []);

  // Leitura automática: abriu a questão com o comandante ligado, ele lê.
  // Se há fala de abertura (neutro), ela toca primeiro e a leitura
  // encadeia ao terminar — um áudio por vez, sem narrador.
  const textoRef = useRef(textoQuestao);
  textoRef.current = textoQuestao;
  const lerQuestao = useCallback(() => {
    const geracao = geracaoAudio;
    const texto = textoRef.current;
    setAviso("");
    void buscarAudioLeitura(texto).then((url) => {
      if (geracao !== geracaoAudio) return; // respondeu/avançou: não fala
      setLendo(true);
      tocarAudioGravado(url, {
        aoTerminar: () => setLendo(false),
        aoFalhar: () => { setLendo(false); setAviso("Soldado, não consegui tocar a leitura agora. Minhas reações continuam firmes!"); },
      });
    }).catch(() => {
      if (geracao !== geracaoAudio) return;
      setLendo(false);
      setAviso("Soldado, o servidor não conseguiu gerar minha leitura agora. Responde a questão que eu reajo do mesmo jeito!");
    });
  }, []);
  useEffect(() => {
    if (!prefs.ligado || !respondendo) return;
    // Abertura pendente (ainda não tocada): quem encadeia a leitura é
    // o efeito da reação, ao terminar/falhar o MP3 de abertura.
    if (reacao?.tipo === "neutro" && reacao.id !== ultimaReacao.current) return;
    const t = window.setTimeout(lerQuestao, 60);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId, prefs.ligado, respondendo]);

  useEffect(() => {
    if (prefs.ligado && respondendo && textoProximaQuestao) preCarregarLeitura(textoProximaQuestao);
  }, [prefs.ligado, respondendo, textoProximaQuestao]);

  // Reação/abertura: SOMENTE MP3 gravado do Zero, nunca voz do aparelho.
  // prefs nasce desligado e carrega no efeito seguinte; por isso NÃO
  // marcar a reação como tocada antes de prefs.ligado ser verdade —
  // era isso que matava a abertura (e, com ela, a leitura) ao iniciar.
  useEffect(() => {
    if (!reacao || reacao.id === ultimaReacao.current) return;
    if (!prefs.ligado) return; // aguarda prefs carregarem; não consome
    ultimaReacao.current = reacao.id;
    setLendo(false);
    pararVoz(); // responder interrompe leitura e o Comandante Zero
    const depois = reacao.tipo === "neutro" && respondendo ? lerQuestao : undefined;
    if (reacao.audio) {
      tocarAudioGravado(reacao.audio, { aoTerminar: depois, aoFalhar: depois });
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
        {aviso && <p className="mt-1 text-xs font-medium text-red-800">{aviso}</p>}
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          {lendo && (
            <button type="button" onClick={() => { pararVoz(); setLendo(false); }} className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
              <Square size={14} /> Parar o comandante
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
