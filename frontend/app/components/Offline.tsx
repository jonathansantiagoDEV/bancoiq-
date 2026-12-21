"use client";
import { useEffect, useMemo, useState } from "react";
import { CloudOff, Download, RefreshCw, Trash2, Wifi, WifiOff } from "lucide-react";
import {
  formatarTamanho, tamanhoEstimado, MAX_BYTES_PACOTE, MAX_QUESTOES_PACOTE,
  type PacoteOffline, type QuestaoOffline,
} from "../lib/offline";

const fmtMilhar = (n: number) => n.toLocaleString("pt-BR");
// Nome cru do banco (snake_case, inglês) não vai para a tela.
const nomeExibicao = (v: string) => {
  const limpo = (v || "").replace(/_+/g, " ").replace(/\s+/g, " ").trim()
    .replace(/\bstate court\b/gi, "Tribunal de Justiça")
    .replace(/\bpublic defender('s office)?\b/gi, "Defensoria Pública")
    .replace(/\bstate\b/gi, "Estado")
    .replace(/\bportuguese\b/gi, "Português")
    .replace(/\bmathematics\b/gi, "Matemática")
    .replace(/\benglish\b/gi, "Inglês")
    .replace(/\badministrative law\b/gi, "Direito Administrativo")
    .replace(/\bconstitutional law\b/gi, "Direito Constitucional")
    .replace(/\bcriminal law\b/gi, "Direito Penal")
    .replace(/\bcivil law\b/gi, "Direito Civil");
  return limpo ? limpo.charAt(0).toUpperCase() + limpo.slice(1) : "";
};
// Mensagem vinda do servidor: sem "questão(ões)", sem bastidor de IA.
const limpaCopy = (v: string) => (v || "")
  .replace(/questão\(ões\)/gi, "questões")
  .replace(/oficial\(is\)/gi, "oficiais")
  .replace(/\b(gemini|chatgpt)\b/gi, "")
  .replace(/\s{2,}/g, " ").trim();
const plural = (n: number, sing: string, plur: string) => n === 1 ? sing : plur;

type Props = {
  online: boolean;
  usandoOffline: boolean;
  pacote: PacoteOffline | null;
  pendentes: number;
  recusadas: number;
  sincronizando: boolean;
  baixando: boolean;
  mensagem: string;
  disciplinas: string[];
  questoesOnline: QuestaoOffline[]; // acervo já carregado, p/ estimar tamanho
  onBaixar: (disciplina: string, nivel: string) => void;
  onApagar: () => void;
  onSincronizar: () => void;
  onUsarOffline: (usar: boolean) => void;
};

// Cartão "Estudar offline": baixar pacote por disciplina/nível, ver o
// que está no aparelho, apagar/atualizar e acompanhar a sincronização.
export default function OfflineCard(p: Props) {
  const [disciplina, setDisciplina] = useState("");
  const [nivel, setNivel] = useState("medio"); // padrão: nível do cargo
  const [confirmarApagar, setConfirmarApagar] = useState(false);
  // O prop pode ficar preso em "offline" (falso negativo): o navegador
  // também opina, e basta um dos dois dizer que há rede para tentar.
  const [navegadorOnline, setNavegadorOnline] = useState(
    () => typeof navigator === "undefined" ? true : navigator.onLine);
  useEffect(() => {
    const atualizar = () => setNavegadorOnline(navigator.onLine);
    atualizar();
    window.addEventListener("online", atualizar);
    window.addEventListener("offline", atualizar);
    return () => {
      window.removeEventListener("online", atualizar);
      window.removeEventListener("offline", atualizar);
    };
  }, []);
  const online = p.online || navegadorOnline;

  const estimativa = useMemo(() => {
    const filtradas = p.questoesOnline.filter((q) =>
      q.correct_option &&
      (!disciplina || q.subject === disciplina) &&
      (!nivel || q.nivel === nivel));
    return { total: filtradas.length, bytes: tamanhoEstimado(filtradas) };
  }, [p.questoesOnline, disciplina, nivel]);
  // Acervo ainda não carregado nesta tela não é "zero questões": a
  // estimativa fica desconhecida e o download busca direto no servidor.
  const acervoCarregado = p.questoesOnline.length > 0;
  const semQuestoesConfirmado = acervoCarregado && estimativa.total === 0;
  const acimaDoLimite = acervoCarregado && (estimativa.total > MAX_QUESTOES_PACOTE ||
    estimativa.bytes > MAX_BYTES_PACOTE);
  const baixarDesabilitado = !online || p.baixando || semQuestoesConfirmado || acimaDoLimite;

  return (
    <div className="min-w-0 rounded-2xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-xl font-extrabold tracking-tight text-slate-900">
          <CloudOff size={18} strokeWidth={1.8} className="shrink-0 text-violet-700" /> Estudar offline
        </h2>
        <span className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${online ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}>
          {online ? <Wifi size={16} strokeWidth={1.8} /> : <WifiOff size={16} strokeWidth={1.8} />}
          {online ? "Com internet" : "Sem internet"}
        </span>
      </div>

      {p.usandoOffline && (
        <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm font-semibold text-amber-900" role="status">
          Offline. Sincroniza quando voltar.
        </p>
      )}

      {p.pacote ? (
        <div className="mt-3 border-y border-slate-200 py-3 text-sm leading-6 text-slate-700">
          <b>Pacote neste aparelho:</b> {fmtMilhar(p.pacote.total)} {plural(p.pacote.total,"questão","questões")}
          {" · "}{nomeExibicao(p.pacote.disciplina) || "todas as disciplinas"}
          {" · "}{p.pacote.nivel === "medio" ? "nível médio" : p.pacote.nivel === "superior" ? "nível superior" : "todos os níveis"}
          {" · "}{formatarTamanho(p.pacote.tamanhoBytes)}
          <span className="block text-xs text-slate-500">
            Baixado em {new Date(p.pacote.baixadoEm).toLocaleString("pt-BR")}.
            Gabarito e comentário vão junto. A leitura em áudio das
            questões precisa de internet.
          </span>
        </div>
      ) : (
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Baixe questões e resolva sem sinal.
        </p>
      )}

      {(p.pendentes > 0 || p.recusadas > 0) && (
        <p className="mt-3 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm leading-6 text-blue-900" role="status">
          {p.pendentes > 0 && <><b>{fmtMilhar(p.pendentes)} {plural(p.pendentes,"resposta","respostas")}</b> aguardando sincronização. </>}
          {p.recusadas > 0 && <><b>{fmtMilhar(p.recusadas)} {plural(p.recusadas,"resposta","respostas")}</b> não {plural(p.recusadas,"foi aceita","foram aceitas")} pelo servidor (ex.: questão saiu do acervo) e {plural(p.recusadas,"continua guardada","continuam guardadas")} neste aparelho. </>}
          {online ? "Toque em Sincronizar agora." : "Elas sobem sozinhas quando a internet voltar."}
        </p>
      )}
      {p.pendentes === 0 && p.recusadas === 0 && p.pacote && (
        <p className="mt-3 text-xs font-semibold text-emerald-700">
          Tudo sincronizado: nenhuma resposta pendente neste aparelho.
        </p>
      )}

      <div className="mt-4 grid gap-3 sm:grid-cols-2">
        <label className="block text-sm font-medium text-slate-700">Disciplina do pacote
          <select value={disciplina} onChange={(e) => setDisciplina(e.target.value)}
            className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-800">
            <option value="">Todas as disciplinas</option>
            {p.disciplinas.map((d) => <option key={d} value={d}>{nomeExibicao(d)}</option>)}
          </select>
        </label>
        <label className="block text-sm font-medium text-slate-700">Nível
          <select value={nivel} onChange={(e) => setNivel(e.target.value)}
            className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-800">
            <option value="medio">Médio</option>
            <option value="superior">Superior</option>
            <option value="">Todos</option>
          </select>
        </label>
      </div>
      <p className="mt-2.5 text-[13px] leading-5 text-slate-600">
        {!acervoCarregado
          ? "Estimativa indisponível até o acervo carregar nesta tela — o download busca as questões direto no servidor."
          : estimativa.total > 0
            ? <>Questões com gabarito neste filtro ({disciplina ? nomeExibicao(disciplina) : "todas as disciplinas"} · {nivel === "medio" ? "nível médio" : nivel === "superior" ? "nível superior" : "todos os níveis"}): <b>{fmtMilhar(estimativa.total)} {plural(estimativa.total,"questão","questões")}</b>, cerca de <b>{formatarTamanho(estimativa.bytes)}</b> no pacote offline.</>
            : "Nenhuma questão com gabarito neste filtro no acervo carregado."}
        {acimaDoLimite && <span className="block font-semibold text-amber-800">Acima do limite seguro do aparelho: escolha uma disciplina para baixar por partes.</span>}
      </p>

      <div className="mt-4 flex flex-wrap gap-2 [&>button]:min-h-[44px] [&>button]:flex-1 sm:[&>button]:flex-none">
        <button onClick={() => p.onBaixar(disciplina, nivel)}
          disabled={baixarDesabilitado}
          className={`flex min-h-[48px] items-center justify-center gap-2 rounded-xl px-4 text-sm font-bold ${baixarDesabilitado ? "cursor-not-allowed bg-slate-200 text-slate-500" : "bg-violet-700 text-white hover:bg-violet-800"}`}>
          <Download size={16} strokeWidth={1.8} />
          {p.baixando ? "Baixando pacote…" : p.pacote ? "Atualizar pacote" : "Baixar pacote offline"}
        </button>
        {p.pacote && !p.usandoOffline && (
          <button onClick={() => p.onUsarOffline(true)}
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            <CloudOff size={16} strokeWidth={1.8} /> Usar pacote offline agora
          </button>
        )}
        {p.usandoOffline && online && (
          <button onClick={() => p.onUsarOffline(false)}
            className="flex items-center justify-center gap-2 rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            <Wifi size={16} strokeWidth={1.8} /> Voltar ao acervo online
          </button>
        )}
        {(p.pendentes > 0 || p.recusadas > 0) && (
          <button onClick={p.onSincronizar} disabled={!online || p.sincronizando}
            className="flex items-center justify-center gap-2 rounded-xl border border-blue-300 px-4 py-3 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:cursor-not-allowed disabled:border-slate-200 disabled:text-slate-400">
            <RefreshCw size={16} strokeWidth={1.8} className={p.sincronizando ? "animate-spin" : ""} />
            {p.sincronizando ? "Sincronizando…" : "Sincronizar agora"}
          </button>
        )}
        {p.pacote && !confirmarApagar && (
          <button onClick={() => setConfirmarApagar(true)}
            className="flex items-center justify-center gap-2 rounded-xl border border-red-200 px-4 py-3 text-sm font-semibold text-red-700 hover:bg-red-50">
            <Trash2 size={16} strokeWidth={1.8} /> Apagar pacote
          </button>
        )}
        {p.pacote && confirmarApagar && (
          <>
            <span className="flex items-center text-sm font-semibold text-red-800">
              Apagar as questões baixadas? Respostas pendentes ficam guardadas.
            </span>
            <button onClick={() => { setConfirmarApagar(false); p.onApagar(); }}
              className="rounded-xl bg-red-600 px-4 py-3 text-sm font-semibold text-white hover:bg-red-700">
              Sim, apagar
            </button>
            <button onClick={() => setConfirmarApagar(false)}
              className="rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700">
              Cancelar
            </button>
          </>
        )}
      </div>
      {!online && !p.pacote && (
        <p className="mt-3 text-xs font-semibold text-amber-800">
          Conecte uma vez e baixe o pacote.
        </p>
      )}
      {p.mensagem && (
        <p className="mt-3 whitespace-pre-line rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm leading-6 text-blue-900" role="status">
          {limpaCopy(p.mensagem)}
        </p>
      )}
    </div>
  );
}
