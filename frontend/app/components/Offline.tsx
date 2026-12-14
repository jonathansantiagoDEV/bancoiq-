"use client";
import { useMemo, useState } from "react";
import { CloudOff, Download, RefreshCw, Trash2, Wifi, WifiOff } from "lucide-react";
import {
  formatarTamanho, tamanhoEstimado, MAX_BYTES_PACOTE, MAX_QUESTOES_PACOTE,
  type PacoteOffline, type QuestaoOffline,
} from "../lib/offline";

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

  const estimativa = useMemo(() => {
    const filtradas = p.questoesOnline.filter((q) =>
      q.correct_option &&
      (!disciplina || q.subject === disciplina) &&
      (!nivel || q.nivel === nivel));
    return { total: filtradas.length, bytes: tamanhoEstimado(filtradas) };
  }, [p.questoesOnline, disciplina, nivel]);
  const acimaDoLimite = estimativa.total > MAX_QUESTOES_PACOTE ||
    estimativa.bytes > MAX_BYTES_PACOTE;

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-bold">
          <CloudOff size={18} className="text-blue-600" /> Estudar offline
        </div>
        <span className={`flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${p.online ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"}`}>
          {p.online ? <Wifi size={13} /> : <WifiOff size={13} />}
          {p.online ? "Com internet" : "Sem internet"}
        </span>
      </div>

      {p.usandoOffline && (
        <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm font-semibold text-amber-900" role="status">
          Offline — você está resolvendo o pacote baixado. As respostas
          serão sincronizadas quando a internet voltar.
        </p>
      )}

      {p.pacote ? (
        <div className="mt-3 rounded-xl bg-slate-50 p-3 text-sm leading-6 text-slate-700">
          <b>Pacote neste aparelho:</b> {p.pacote.total} questões
          {" · "}{p.pacote.disciplina || "todas as disciplinas"}
          {" · "}{p.pacote.nivel === "medio" ? "nível médio" : p.pacote.nivel === "superior" ? "nível superior" : "todos os níveis"}
          {" · "}{formatarTamanho(p.pacote.tamanhoBytes)}
          <span className="block text-xs text-slate-500">
            Baixado em {new Date(p.pacote.baixadoEm).toLocaleString("pt-BR")}.
            Gabarito e comentário vão junto; a leitura do enunciado e a
            correção falada do Comandante precisam de internet.
          </span>
        </div>
      ) : (
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Baixe um pacote de questões com internet e resolva sem sinal
          (ônibus, fila, lugar sem cobertura). As respostas sincronizam
          sozinhas quando a internet voltar.
        </p>
      )}

      {(p.pendentes > 0 || p.recusadas > 0) && (
        <p className="mt-3 rounded-lg bg-blue-50 p-3 text-sm text-blue-900" role="status">
          {p.pendentes > 0 && <><b>{p.pendentes} resposta(s)</b> aguardando sincronização. </>}
          {p.recusadas > 0 && <><b>{p.recusadas} resposta(s)</b> não foram aceitas pelo servidor (ex.: questão saiu do acervo) e continuam guardadas neste aparelho. </>}
          {p.online ? "Toque em Sincronizar agora." : "Elas sobem sozinhas quando a internet voltar."}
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
            className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm">
            <option value="">Todas as disciplinas</option>
            {p.disciplinas.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
        </label>
        <label className="block text-sm font-medium text-slate-700">Nível
          <select value={nivel} onChange={(e) => setNivel(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm">
            <option value="medio">Médio</option>
            <option value="superior">Superior</option>
            <option value="">Todos</option>
          </select>
        </label>
      </div>
      <p className="mt-2 text-xs leading-5 text-slate-500">
        {estimativa.total > 0
          ? <>Estimativa: <b>{estimativa.total} questões</b>, cerca de <b>{formatarTamanho(estimativa.bytes)}</b> no aparelho, mais as frases gravadas do Comandante.</>
          : "Nenhuma questão com gabarito neste filtro no acervo carregado."}
        {acimaDoLimite && <span className="block font-semibold text-amber-800">Acima do limite seguro do aparelho: escolha uma disciplina para baixar por partes.</span>}
      </p>

      <div className="mt-4 flex flex-wrap gap-2">
        <button onClick={() => p.onBaixar(disciplina, nivel)}
          disabled={!p.online || p.baixando || estimativa.total === 0 || acimaDoLimite}
          className="flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-40">
          <Download size={16} />
          {p.baixando ? "Baixando pacote…" : p.pacote ? "Atualizar pacote" : "Baixar pacote offline"}
        </button>
        {p.pacote && !p.usandoOffline && (
          <button onClick={() => p.onUsarOffline(true)}
            className="flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            <CloudOff size={16} /> Usar pacote offline agora
          </button>
        )}
        {p.usandoOffline && p.online && (
          <button onClick={() => p.onUsarOffline(false)}
            className="flex items-center gap-2 rounded-xl border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50">
            <Wifi size={16} /> Voltar ao acervo online
          </button>
        )}
        {(p.pendentes > 0 || p.recusadas > 0) && (
          <button onClick={p.onSincronizar} disabled={!p.online || p.sincronizando}
            className="flex items-center gap-2 rounded-xl border border-blue-300 px-4 py-3 text-sm font-semibold text-blue-800 hover:bg-blue-50 disabled:opacity-40">
            <RefreshCw size={16} className={p.sincronizando ? "animate-spin" : ""} />
            {p.sincronizando ? "Sincronizando…" : "Sincronizar agora"}
          </button>
        )}
        {p.pacote && !confirmarApagar && (
          <button onClick={() => setConfirmarApagar(true)}
            className="flex items-center gap-2 rounded-xl border border-red-200 px-4 py-3 text-sm font-semibold text-red-700 hover:bg-red-50">
            <Trash2 size={16} /> Apagar pacote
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
      {!p.online && !p.pacote && (
        <p className="mt-3 text-xs font-semibold text-amber-800">
          Sem internet e sem pacote baixado: conecte uma vez, baixe o
          pacote e depois o estudo offline funciona.
        </p>
      )}
      {p.mensagem && (
        <p className="mt-3 whitespace-pre-line rounded-lg bg-blue-50 p-3 text-xs leading-5 text-blue-900" role="status">
          {p.mensagem}
        </p>
      )}
    </div>
  );
}
