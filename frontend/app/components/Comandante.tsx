"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { Megaphone, Square, Volume2, VolumeX } from "lucide-react";
import { fraseSimulado } from "../lib/comandanteFrases";
import {
  escolherVoz, generoDaVoz, parametrosVoz, vozesPortuguesOrdenadas,
} from "../lib/comandanteVoz";

// Modo Comandante: o John em forma de anime gritando com ele mesmo.
// Preferência salva neste aparelho (localStorage), sincronizada entre
// telas por evento. Desligado = site exatamente como antes.
export type ComandantePrefs = {
  ligado: boolean; voz: boolean; auto: boolean;
  vozURI: string; // "" = automática (melhor voz masculina do aparelho)
};
const CHAVE = "bancoiq_comandante";
const EVENTO = "bancoiq-comandante";
const PADRAO: ComandantePrefs = { ligado: false, voz: false, auto: false, vozURI: "" };

function lerPrefs(): ComandantePrefs {
  try {
    const raw = localStorage.getItem(CHAVE);
    if (!raw) return PADRAO;
    const p = JSON.parse(raw);
    return {
      ligado: !!p.ligado, voz: !!p.voz, auto: !!p.auto,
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
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(texto);
    u.lang = "pt-BR";
    // Não é "a primeira voz pt" (era a feminina padrão do aparelho):
    // é a preferida do John ou a melhor masculina encontrada. Sem voz
    // pt, fala com a padrão do navegador, mas com pitch de comandante.
    const escolhida = escolherVoz(
      window.speechSynthesis.getVoices(),
      vozURI !== undefined ? vozURI : lerPrefs().vozURI,
    );
    if (escolhida) u.voice = escolhida;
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
export function pararVoz() {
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
export function SeletorVozComandante() {
  const [prefs, mudar] = useComandantePrefs();
  const vozes = useVozesPt();
  if (!vozSuportada()) return null;
  const automatica = vozes[0];
  return (
    <div className="flex flex-wrap items-center gap-2">
      <label className="flex items-center gap-1.5 text-xs font-medium text-red-900">
        Voz do comandante
        <select
          value={prefs.vozURI}
          onChange={(e) => mudar({ vozURI: e.target.value })}
          className="max-w-[220px] rounded-lg border border-red-300 bg-white px-2 py-2 text-xs font-semibold text-red-900"
          aria-label="Voz do comandante"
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
      <button
        type="button"
        onClick={() => falar("É ASSIM, SOLDADO! A Defensoria já tá separando tua cadeira!", true)}
        className="flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-bold text-red-900 hover:bg-red-100"
      >
        <Volume2 size={14} /> Testar voz
      </button>
      {vozes.length === 0 && (
        <span className="text-xs font-medium text-red-800">
          Nenhuma voz em português encontrada neste aparelho ainda — o
          comandante fala com a voz padrão, bem grave.
        </span>
      )}
    </div>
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
        <div className="text-xs text-red-900/80">Você em anime, lendo a questão e gritando contigo.</div>
      </div>
      <button
        type="button" role="switch" aria-checked={prefs.ligado}
        aria-label="Modo Comandante"
        onClick={() => { if (prefs.ligado) pararVoz(); mudar({ ligado: !prefs.ligado }); }}
        className={`relative h-7 w-12 shrink-0 rounded-full transition ${prefs.ligado ? "bg-red-600" : "bg-slate-300"}`}
      >
        <span className={`absolute top-0.5 h-6 w-6 rounded-full bg-white shadow transition-all ${prefs.ligado ? "left-[22px]" : "left-0.5"}`} />
      </button>
      <span className="text-xs font-semibold text-red-900">{prefs.ligado ? "Ligado" : "Desligado"}</span>
      {prefs.ligado && (
        <div className="w-full border-t border-red-200 pt-2.5">
          <SeletorVozComandante />
        </div>
      )}
    </div>
  );
}

// ------------------------------------------------------------ painel na questão
export type Reacao = { tipo: "elogio" | "esculacho"; frase: string; id: number } | null;

export function ComandantePanel({ questaoId, textoQuestao, reacao, respondendo }: {
  questaoId: number;
  textoQuestao: string; // enunciado + alternativas, para leitura em voz alta
  reacao: Reacao;
  respondendo: boolean;
}) {
  const [prefs, mudar] = useComandantePrefs();
  const [lendo, setLendo] = useState(false);
  const [aviso, setAviso] = useState("");
  const ultimaReacao = useRef(0);

  // Trocar de questão interrompe qualquer leitura em andamento.
  useEffect(() => { pararVoz(); setLendo(false); setAviso(""); }, [questaoId]);
  useEffect(() => () => pararVoz(), []);

  // Leitura automática (só se o John ligar; desligada por padrão).
  useEffect(() => {
    if (!prefs.ligado || !prefs.auto || !respondendo) return;
    if (falar(textoQuestao)) setLendo(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId, prefs.ligado, prefs.auto]);

  // Voz da reação, só com o som ligado e após a interação de responder.
  useEffect(() => {
    if (!reacao || reacao.id === ultimaReacao.current) return;
    ultimaReacao.current = reacao.id;
    setLendo(false);
    if (prefs.ligado && prefs.voz) falar(reacao.frase, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reacao]);

  if (!prefs.ligado) return null;

  const ler = () => {
    if (lendo) { pararVoz(); setLendo(false); return; }
    if (!vozSuportada()) { setAviso("Este navegador não suporta leitura em voz alta. Tenta no Chrome, SOLDADO!"); return; }
    setAviso("");
    if (falar(textoQuestao)) {
      setLendo(true);
      const vigia = window.setInterval(() => {
        if (!window.speechSynthesis.speaking) { setLendo(false); window.clearInterval(vigia); }
      }, 500);
    }
  };

  const frase = reacao?.frase || "ATENÇÃO, SOLDADO! Lê a questão com calma e responde como quem quer a vaga!";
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
        <div className="text-[11px] font-extrabold uppercase tracking-wider text-red-700">Comandante John</div>
        <p className={`mt-1 break-words text-sm font-bold leading-6 ${reacao?.tipo === "elogio" ? "text-emerald-800" : "text-red-900"}`}>{frase}</p>
        {aviso && <p className="mt-1 text-xs font-medium text-red-800">{aviso}</p>}
        <div className="mt-2.5 flex flex-wrap items-center gap-2">
          <button type="button" onClick={ler} className="flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
            {lendo ? <><Square size={14} /> Parar leitura</> : <><Megaphone size={14} /> Ler questão</>}
          </button>
          <button
            type="button" aria-pressed={prefs.voz}
            onClick={() => { if (prefs.voz) pararVoz(); mudar({ voz: !prefs.voz }); }}
            className="flex items-center gap-1.5 rounded-lg border border-red-300 bg-white px-3 py-2 text-xs font-bold text-red-900 hover:bg-red-100"
          >
            {prefs.voz ? <Volume2 size={14} /> : <VolumeX size={14} />} Voz {prefs.voz ? "ligada" : "desligada"}
          </button>
          <label className="flex items-center gap-1.5 text-xs font-medium text-red-900">
            <input type="checkbox" checked={prefs.auto} onChange={(e) => mudar({ auto: e.target.checked })} />
            Ler automaticamente
          </label>
        </div>
        <div className="mt-2.5">
          <SeletorVozComandante />
        </div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------ resultado do simulado
export function ComandanteSimulado({ nota }: { nota: number }) {
  const [prefs] = useComandantePrefs();
  if (!prefs.ligado) return null;
  const frase = fraseSimulado(nota);
  return (
    <div className="comandante-entra flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4" aria-live="polite">
      <img src="/comandante.webp" alt="Você em forma de anime, como comandante, gritando" width={72} height={95}
        className={`${nota >= 70 ? "comandante-pulso" : "comandante-tremida"} h-20 w-14 shrink-0 rounded-xl object-cover object-top shadow-sm sm:h-24 sm:w-[72px]`} />
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-extrabold uppercase tracking-wider text-red-700">Comandante John</div>
        <p className={`mt-1 break-words text-sm font-bold leading-6 ${nota >= 70 ? "text-emerald-800" : "text-red-900"}`}>{frase}</p>
        {prefs.voz && (
          <button type="button" onClick={() => falar(frase, true)}
            className="mt-2.5 flex items-center gap-1.5 rounded-lg bg-red-600 px-3 py-2 text-xs font-bold text-white hover:bg-red-700">
            <Volume2 size={14} /> Ouvir o comandante
          </button>
        )}
      </div>
    </div>
  );
}
