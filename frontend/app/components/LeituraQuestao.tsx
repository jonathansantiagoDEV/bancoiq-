"use client";
// Leitura em áudio da questão, opcional e desligada por padrão: botão
// profissional "Ouvir questão" com narrador neutro gerado no servidor.
// Nada de autoplay. Se o servidor falhar, aviso honesto — nunca usa a
// voz do aparelho.
import { useEffect, useRef, useState } from "react";
import { Volume2, Pause, Play, Square, Loader2 } from "lucide-react";

type Alternativa = { letra: string; texto: string };
type Estado = "parado" | "carregando" | "tocando" | "pausado";

export default function LeituraQuestao({ api, questaoId, enunciado, alternativas }: {
  api: string;
  questaoId: number;
  enunciado: string;
  alternativas: Alternativa[];
}) {
  const [estado, setEstado] = useState<Estado>("parado");
  const [comAlternativas, setComAlternativas] = useState(false);
  const [velocidade, setVelocidade] = useState(1);
  const [erro, setErro] = useState("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const urlsRef = useRef<Map<string, string>>(new Map());
  const geracaoRef = useRef(0);

  const parar = () => {
    geracaoRef.current++;
    const a = audioRef.current;
    if (a) { a.pause(); a.removeAttribute("src"); a.load(); }
    setEstado("parado");
  };

  // Trocou de questão ou saiu da tela: para a leitura.
  useEffect(() => {
    parar();
    setErro("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [questaoId]);
  useEffect(() => () => {
    geracaoRef.current++;
    audioRef.current?.pause();
    urlsRef.current.forEach(u => URL.revokeObjectURL(u));
    urlsRef.current.clear();
  }, []);

  const textoLeitura = () => {
    const base = enunciado.trim();
    if (!comAlternativas) return base;
    const alts = alternativas
      .filter(a => a.texto?.trim())
      .map(a => `Alternativa ${a.letra}. ${a.texto.trim()}`)
      .join(" ");
    return alts ? `${base} ${alts}` : base;
  };

  const ouvir = async () => {
    if (estado === "tocando") { audioRef.current?.pause(); setEstado("pausado"); return; }
    if (estado === "pausado" && audioRef.current) {
      try { await audioRef.current.play(); setEstado("tocando"); } catch { setErro("O navegador bloqueou o áudio. Toque em Ouvir questão novamente."); }
      return;
    }
    const texto = textoLeitura();
    if (!texto) return;
    const chave = `${questaoId}:${comAlternativas ? "completa" : "enunciado"}`;
    const geracao = ++geracaoRef.current;
    setErro("");
    setEstado("carregando");
    try {
      let url = urlsRef.current.get(chave);
      if (!url) {
        // P0.2: áudio gerado no servidor só com login
        const token = (() => { try { return localStorage.getItem("bancoiq_token") || ""; } catch { return ""; } })();
        if (!token) { setErro("Entre para usar a leitura em áudio."); setEstado("parado"); return; }
        const r = await fetch(`${api}/leitura/ler`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
          body: JSON.stringify({ texto }),
        });
        if (r.status === 401) { setErro("Entre para usar a leitura em áudio."); setEstado("parado"); return; }
        if (r.status === 429) { setErro("Limite de leitura em áudio atingido por agora. Espere um pouco."); setEstado("parado"); return; }
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        const blob = await r.blob();
        if (!blob.size) throw new Error("áudio vazio");
        url = URL.createObjectURL(blob);
        urlsRef.current.set(chave, url);
      }
      if (geracao !== geracaoRef.current) return; // trocou de questão no caminho
      if (!audioRef.current) audioRef.current = new Audio();
      const a = audioRef.current;
      a.src = url;
      a.playbackRate = velocidade;
      a.onended = () => setEstado("parado");
      a.onerror = () => { setEstado("parado"); setErro("Não foi possível reproduzir o áudio agora."); };
      await a.play();
      if (geracao === geracaoRef.current) setEstado("tocando");
    } catch {
      if (geracao !== geracaoRef.current) return;
      setEstado("parado");
      setErro("Leitura em áudio indisponível agora. Verifique a conexão e tente novamente.");
    }
  };

  const mudarVelocidade = (v: number) => {
    setVelocidade(v);
    if (audioRef.current) audioRef.current.playbackRate = v;
  };

  const rotulo = estado === "carregando" ? "Preparando áudio…"
    : estado === "tocando" ? "Pausar leitura"
    : estado === "pausado" ? "Continuar leitura"
    : "Ouvir questão";

  return (
    <div className="flex w-full flex-wrap items-center gap-2" role="group" aria-label="Leitura em áudio da questão">
      <button type="button" onClick={ouvir} disabled={estado === "carregando"}
        aria-label={rotulo}
        className="flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-xl border border-violet-300 bg-violet-50 px-4 text-sm font-semibold sm:flex-none text-violet-900 transition hover:bg-violet-100 disabled:opacity-60 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-100 dark:hover:bg-violet-900">
        {estado === "carregando" ? <Loader2 size={16} strokeWidth={1.8} className="animate-spin"/>
          : estado === "tocando" ? <Pause size={16} strokeWidth={1.8}/>
          : estado === "pausado" ? <Play size={16} strokeWidth={1.8}/>
          : <Volume2 size={16} strokeWidth={1.8}/>}
        {rotulo}
      </button>
      {(estado === "tocando" || estado === "pausado") && (
        <button type="button" onClick={parar} aria-label="Parar leitura"
          className="flex min-h-[44px] items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 text-sm font-medium text-slate-700 transition hover:bg-slate-50">
          <Square size={16} strokeWidth={1.8}/> Parar
        </button>
      )}
      <label className="flex min-h-[44px] cursor-pointer items-center gap-2 rounded-xl border border-slate-200 px-3.5 text-sm text-slate-700">
        <input type="checkbox" checked={comAlternativas}
          onChange={e => { setComAlternativas(e.target.checked); parar(); }}
          className="h-5 w-5 flex-none accent-violet-600"/>
        Incluir alternativas
      </label>
      <label className="flex min-h-[44px] items-center gap-2 rounded-xl border border-slate-200 px-3.5 text-sm text-slate-700">
        Velocidade
        <select aria-label="Velocidade da leitura" value={velocidade}
          onChange={e => mudarVelocidade(Number(e.target.value))}
          className="min-h-[44px] bg-transparent font-semibold text-slate-800">
          <option value={0.75}>0,75×</option>
          <option value={1}>1×</option>
          <option value={1.25}>1,25×</option>
          <option value={1.5}>1,5×</option>
        </select>
      </label>
      {erro && <p role="alert" className="w-full text-sm font-medium text-red-700">{erro}</p>}
    </div>
  );
}
