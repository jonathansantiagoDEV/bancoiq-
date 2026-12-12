"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Megaphone, Square, Volume2 } from "lucide-react";
import { AUDIO_COMANDANTE_ZERO, AUDIO_TESTE_COMANDANTE, audioSimulado, fraseSimulado } from "../lib/comandanteFrases";
import { ESTADO_ZERO_INICIAL, falaEncerramentoZero } from "../lib/comandanteZeroFalas";
import {
  escolherVoz, generoDaVoz, parametrosVoz, vozesPortuguesOrdenadas,
} from "../lib/comandanteVoz";

// Modo Comandante: o John em forma de anime gritando com ele mesmo.
// Preferência salva neste aparelho (localStorage), sincronizada entre
// telas por evento. Desligado = site exatamente como antes.
export type ComandantePrefs = {
  ligado: boolean; voz: boolean; auto: boolean;
  // "gravada" = áudios pré-gravados do comandante (padrão);
  // "navegador" = speechSynthesis do aparelho (reserva/avançado).
  fonteVoz: "gravada" | "navegador";
  vozURI: string; // "" = automática (melhor voz masculina do aparelho)
};
const CHAVE = "bancoiq_comandante";
const EVENTO = "bancoiq-comandante";
const PADRAO: ComandantePrefs = { ligado: false, voz: true, auto: true, fonteVoz: "gravada", vozURI: "" };

function lerPrefs(): ComandantePrefs {
  try {
    const raw = localStorage.getItem(CHAVE);
    if (!raw) return PADRAO;
    const p = JSON.parse(raw);
    return {
      ligado: !!p.ligado, voz: true, auto: true, // ligado = comandante lê e reage, sem interruptores separados
      fonteVoz: p.fonteVoz === "navegador" ? "navegador" : "gravada",
      vozURI: typeof p.vozURI === "string" ? p.vozURI : "",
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

// ------------------------------------------------------------ voz (pt-BR)
export function vozSuportada() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}
export function falar(texto: string, energetico = false, vozURI?: string) {
  if (!vozSuportada()) return false;
  try {
    pararAudioGravado();
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(texto);
    u.lang = "pt-BR";
    // Não é "a primeira voz pt" (era a feminina padrão do aparelho):
    // é a preferida do John ou a melhor masculina encontrada. Sem voz
    // pt, fala com a padrão do navegador, mas com pitch de comandante.
    const vozes = window.speechSynthesis.getVoices();
    let escolhida = escolherVoz(vozes, vozURI !== undefined ? vozURI : lerPrefs().vozURI);
    // Nunca a voz feminina do narrador: se a escolhida/preferida for
    // feminina conhecida, troca pela melhor masculina/desconhecida pt;
    // se só houver feminina, não fala (melhor silêncio que narradora).
    if (escolhida && generoDaVoz(escolhida) === "feminina") {
      escolhida = vozesPortuguesOrdenadas(vozes).find((v) => generoDaVoz(v) !== "feminina") ?? null;
    }
    if (!escolhida) return false;
    u.voice = escolhida;
    const { pitch, rate } = parametrosVoz(
      escolhida ? generoDaVoz(escolhida) : "desconhecida",
      energetico,
    );
    u.pitch = pitch;
    u.rate = rate;
    window.speechSynthesis.speak(u);
    return true;
  } catch { return false; }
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
export function tocarAudioGravado(
  src: string,
  textoReserva?: string,
  opcoes?: { aoTerminar?: () => void; aoFalhar?: () => void },
) {
  if (typeof window === "undefined") return false;
  try {
    try { window.speechSynthesis?.cancel(); } catch {}
    pararAudioGravado();
    const audio = new Audio(src);
    audio.preload = "auto";
    audioAtual = audio;
    let reservaUsada = false;
    const reserva = () => {
      if (reservaUsada) return;
      reservaUsada = true;
      if (audioAtual === audio) audioAtual = null;
      avisarAudioParou();
      opcoes?.aoFalhar?.();
      // Áudio falhou (rede/arquivo): cai para a voz do navegador.
      if (textoReserva) falar(textoReserva, true);
    };
    audio.addEventListener("error", reserva);
    audio.addEventListener("ended", () => {
      if (audioAtual === audio) audioAtual = null;
      avisarAudioParou();
      opcoes?.aoTerminar?.();
    });
    const promessa = audio.play();
    if (promessa && typeof promessa.catch === "function") promessa.catch(reserva);
    return true;
  } catch {
    opcoes?.aoFalhar?.();
    if (textoReserva) return falar(textoReserva, true);
    return false;
  }
}
// Para tudo: leitura do navegador e áudio gravado (sem sobrepor).
export function pararVoz() {
  pararAudioGravado();
  try { window.speechSynthesis?.cancel(); } catch {}
}

// A lista de vozes costuma chegar vazia e preencher depois
// (voiceschanged); sem ouvir o evento, o seletor nasce vazio.
function useVozesPt(): SpeechSynthesisVoice[] {
  const [vozes, setVozes] = useState<SpeechSynthesisVoice[]>([]);
  useEffect(() => {
    if (!vozSuportada()) return;
    const atualizar = () =>
      setVozes(vozesPortuguesOrdenadas(window.speechSynthesis.getVoices()));
    atualizar();
    window.speechSynthesis.addEventListener?.("voiceschanged", atualizar);
    return () =>
      window.speechSynthesis.removeEventListener?.("voiceschanged", atualizar);
  }, []);
  return vozes;
}

// Seletor de voz + teste: o John ouve e escolhe, sem ficar refém da
// voz que o navegador entrega por padrão neste aparelho.
const FRASE_TESTE = "É ASSIM, SOLDADO! A Defensoria já tá separando tua cadeira!";
export function SeletorVozComandante() {
  const [prefs, mudar] = useComandantePrefs();
  const vozes = useVozesPt();
  const automatica = vozes[0];
  const testar = () => {
    if (prefs.fonteVoz === "gravada") tocarAudioGravado(AUDIO_TESTE_COMANDANTE, FRASE_TESTE);
    else falar(FRASE_TESTE, true);
  };
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-1.5 text-xs font-medium text-red-900">
        Voz do comandante
        <select
          value={prefs.fonteVoz}
          onChange={(e) => { pararVoz(); mudar({ fonteVoz: e.target.value === "navegador" ? "navegador" : "gravada" }); }}
          className="max-w-[240px] rounded-lg border border-red-300 bg-white px-2 py-2 text-xs font-semibold text-red-900"
          aria-label="Fonte da voz do comandante"
        >
          <option value="gravada">Voz do comandante (gravada)</option>
          <option value="navegador">Voz do navegador (reserva)</option>
        </select>
      </label>
      {prefs.fonteVoz === "navegador" && vozSuportada() && (
        <label className="flex items-center gap-1.5 text-xs font-medium text-red-900">
          Voz do aparelho
          <select
            value={prefs.vozURI}
            onChange={(e) => mudar({ vozURI: e.target.value })}
            className="max-w-[220px] rounded-lg border border-red-300 bg-white px-2 py-2 text-xs font-semibold text-red-900"
            aria-label="Voz do aparelho"
          >
            <option value="">
              Automática{automatica ? ` (${automatica.name})` : ""}
            </option>
            {vozes.map((v) => (
              <option key={v.voiceURI} value={v.voiceURI}>
                {v.name} ({v.lang})
                {generoDaVoz(v) === "masculina" ? " — masculina"
                  : generoDaVoz(v) === "feminina" ? " — feminina" : ""}
              </option>
            ))}
          </select>
        </label>
      )}
      <button
        type="button"
        onClick={testar}
        className="flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-bold text-red-900 hover:bg-red-100"
      >
        <Volume2 size={14} /> Testar voz
      </button>
      {prefs.fonteVoz === "navegador" && vozes.length === 0 && (
        <span className="text-xs font-medium text-red-800">
          Nenhuma voz em português encontrada neste aparelho ainda — o
          comandante fala com a voz padrão, bem grave.
        </span>
      )}
    </div>
  );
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
    const ok = tocarAudioGravado(AUDIO_COMANDANTE_ZERO, undefined, {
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
        <div className="text-xs text-red-900/80">Comandante Zero — Operação DPE-PB: lê a questão e grita contigo.</div>
      </div>
      <button
        type="button" role="switch" aria-checked={prefs.ligado}
        aria-label="Modo Comandante"
        onClick={() => { if (prefs.ligado) pararVoz(); mudar({ ligado: !prefs.ligado, voz: true, auto: true, fonteVoz: "gravada" }); }}
        className={`relative h-7 w-12 shrink-0 rounded-full transition ${prefs.ligado ? "bg-red-600" : "bg-slate-300"}`}
      >
        <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${prefs.ligado ? "left-[22px]" : "left-0.5"}`} />
      </button>
      <span className="text-xs font-semibold text-red-900">{prefs.ligado ? "Ligado" : "Desligado"}</span>
      {prefs.ligado && (
        <div className="w-full border-t border-red-200 pt-2.5">
          <BotaoComandanteZero />
          <p className="mt-2 text-xs font-medium text-red-900/80">Ligado, o comandante lê cada questão ao abrir e reage na hora que você responde. Sem narrador.</p>
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------ painel na questão
export type Reacao = { tipo: "elogio" | "esculacho" | "neutro"; frase: string; audio?: string; id: number } | null;

export function ComandantePanel({ questaoId, textoQuestao, reacao, respondendo }: {
  questaoId: number;
  textoQuestao: string; // enunciado + alternativas, para leitura em voz alta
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
  const lerQuestao = useCallback(() => {
    if (falar(textoQuestao)) {
      setLendo(true);
      const vigia = window.setInterval(() => {
        if (!window.speechSynthesis.speaking) { setLendo(false); window.clearInterval(vigia); }
      }, 400);
    } else {
      setLendo(false);
      setAviso("Soldado, este aparelho não tem voz masculina em português para eu ler a questão. Minhas reações gravadas continuam firmes!");
    }
  }, [textoQuestao]);
  useEffect(() => {
    if (!prefs.ligado || !respondendo) return;
    if (reacao?.tipo === "neutro") return; // abertura encadeia abaixo
    const t = window.setTimeout(lerQuestao, 60);
    return () => window.clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId, prefs.ligado, respondendo]);

  // Voz da reação, só com o som ligado e após a interação de responder.
  useEffect(() => {
    if (!reacao || reacao.id === ultimaReacao.current) return;
    ultimaReacao.current = reacao.id;
    setLendo(false);
    // Responder interrompe o Comandante Zero (e qualquer leitura); se a
    // voz da reação estiver ligada, ela toca em seguida, sem sobrepor.
    pararVoz();
    if (prefs.ligado) {
      // Reação imediata ao responder (MP3 do Zero); abertura encadeia a
      // leitura automática da questão ao terminar.
      const depois = reacao.tipo === "neutro" && respondendo ? lerQuestao : undefined;
      if (reacao.audio) {
        tocarAudioGravado(reacao.audio, reacao.tipo === "neutro" ? undefined : reacao.frase, { aoTerminar: depois, aoFalhar: depois });
      } else if (!falar(reacao.frase, true)) {
        depois?.();
      } else if (depois) {
        const vigia = window.setInterval(() => {
          if (!window.speechSynthesis.speaking) { window.clearInterval(vigia); depois(); }
        }, 400);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reacao]);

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
    tocarAudioGravado(fala.audio, fala.frase);
  }, [fala, prefs.fonteVoz]);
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
    tocarAudioGravado(audioSimulado(nota), frase);
  }, [nota, frase, prefs.fonteVoz]);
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
