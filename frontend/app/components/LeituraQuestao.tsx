"use client";
// Leitura em áudio da questão, opcional e desligada por padrão: botão
// profissional "Ouvir questão" com narrador neutro gerado no servidor.
// Nada de autoplay. Se o servidor falhar, aviso honesto — nunca usa a
// voz do aparelho.
import { useEffect, useRef, useState } from "react";
import { Volume2, Pause, Play, Square, Loader2, ListChecks, Gauge } from "lucide-react";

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
    <div className="leitura-questao flex flex-wrap items-center gap-1.5" role="group" aria-label="Leitura em áudio da questão">
      <button type="button" onClick={ouvir} disabled={estado === "carregando"}
        aria-label={rotulo}
        className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-violet-300 bg-violet-50 text-violet-900 transition hover:bg-violet-100 disabled:opacity-60 dark:border-violet-700 dark:bg-violet-950 dark:text-violet-100 dark:hover:bg-violet-900" title={rotulo}>
        {estado === "carregando" ? <Loader2 size={17} strokeWidth={1.8} className="animate-spin"/>
          : estado === "tocando" ? <Pause size={17} strokeWidth={1.8}/>
          : estado === "pausado" ? <Play size={17} strokeWidth={1.8}/>
          : <Volume2 size={17} strokeWidth={1.8}/>}
      </button>
      {(estado === "tocando" || estado === "pausado") && (
        <button type="button" onClick={parar} aria-label="Parar leitura"
          className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-slate-200 text-slate-700 transition hover:bg-slate-50" title="Parar leitura">
          <Square size={15} strokeWidth={1.8}/>
        </button>
      )}
      <button type="button" aria-pressed={comAlternativas}
        aria-label="Incluir alternativas na leitura"
        title={comAlternativas ? "Lendo com as alternativas — toque para ler só o enunciado" : "Incluir alternativas na leitura"}
        onClick={() => { setComAlternativas(!comAlternativas); parar(); }}
        className={`grid h-11 w-11 shrink-0 place-items-center rounded-full border transition ${comAlternativas
          ? "border-violet-600 bg-violet-600 text-white hover:bg-violet-700 dark:border-violet-500 dark:bg-violet-600"
          : "border-slate-200 text-slate-600 hover:bg-violet-50 hover:text-violet-800 dark:border-slate-600 dark:text-slate-300 dark:hover:bg-violet-950 dark:hover:text-violet-100"}`}>
        <ListChecks size={17} strokeWidth={1.8}/>
      </button>
      {/* v17.22t: velocidade compacta, so icone + valor, largura pelo
          conteudo (print do John: pilula larga com sobra). O select
          nativo reservava a largura da maior opcao + seta; botao que
          cicla 1 -> 1,25 -> 1,5 -> 0,75 -> 1 mantem as mesmas
          velocidades sem sobra, claro e escuro. */}
      <button type="button"
        aria-label={`Velocidade da leitura: ${String(velocidade).replace(".", ",")}×. Toque para mudar`}
        title={`Velocidade da leitura: ${String(velocidade).replace(".", ",")}× — toque para mudar`}
        onClick={() => {
          const opcoes = [1, 1.25, 1.5, 0.75];
          mudarVelocidade(opcoes[(opcoes.indexOf(velocidade) + 1) % opcoes.length]);
        }}
        className="flex h-11 min-w-[44px] w-fit shrink-0 items-center gap-1 rounded-full border border-slate-200 px-2 text-xs font-semibold tabular-nums text-slate-700 transition hover:bg-violet-50 hover:text-violet-800 dark:border-slate-600 dark:text-slate-200 dark:hover:bg-violet-950 dark:hover:text-violet-100">
        <Gauge size={16} strokeWidth={1.8} aria-hidden className="shrink-0"/>
        {String(velocidade).replace(".", ",")}×
      </button>
      {erro && <p role="alert" className="w-full text-sm font-medium text-red-700">{erro}</p>}
    </div>
  );
}
