// Modo offline do BancoIQ: pacote de questões + fila de respostas no
// aparelho (IndexedDB), ligados ao dono (conta logada ou visitante
// deste aparelho) para nunca misturar filas de contas diferentes.
//
// - Pacote: questões baixadas com internet (enunciado, alternativas,
//   gabarito, comentário, selo de origem) para resolver sem sinal.
// - Fila: cada resposta offline nasce com client_id único e fica
//   guardada até o servidor confirmar; sincronizar é idempotente.

export type QuestaoOffline = {
  id: number; subject: string; topic: string; statement: string;
  option_a: string; option_b: string; option_c: string;
  option_d: string; option_e: string;
  correct_option: string | null; explanation: string;
  legal_basis: string; source_question_number?: string | null;
  source_file_id?: number | null; review_reasons?: string | null;
  exam_board?: string; year?: number | null; orgao?: string;
  cargo?: string; nivel?: string; fonte?: string;
};

export type PacoteOffline = {
  dono: string;
  disciplina: string; // "" = todas
  nivel: string; // medio | superior | ""
  total: number;
  tamanhoBytes: number;
  baixadoEm: string;
  questoes: QuestaoOffline[];
};

export type RespostaFila = {
  client_id: string;
  dono: string;
  question_id: number;
  selected_option: string | null;
  elapsed_seconds: number;
  timed_out: boolean;
  respondido_em: string; // ISO, instante da resposta no aparelho
  estado: "pendente" | "recusada";
  motivo?: string;
};

export const MAX_BYTES_PACOTE = 12 * 1024 * 1024;
export const MAX_QUESTOES_PACOTE = 2500;

export function novoClientId(): string {
  try {
    const c: any = globalThis.crypto;
    if (c?.randomUUID) return c.randomUUID().replace(/-/g, "");
  } catch {}
  return Math.random().toString(36).slice(2) + Date.now().toString(36);
}

export function tamanhoEstimado(questoes: unknown[]): number {
  try { return new Blob([JSON.stringify(questoes)]).size; }
  catch { return JSON.stringify(questoes).length; }
}

export function formatarTamanho(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
}

const DB_NOME = "bancoiq-offline";
const DB_VERSAO = 1;

function abrirDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("Este navegador não guarda dados offline."));
      return;
    }
    const req = indexedDB.open(DB_NOME, DB_VERSAO);
    req.onupgradeneeded = () => {
      const db = req.result;
      if (!db.objectStoreNames.contains("pacotes")) {
        db.createObjectStore("pacotes", { keyPath: "dono" });
      }
      if (!db.objectStoreNames.contains("fila")) {
        const fila = db.createObjectStore("fila", { keyPath: "client_id" });
        fila.createIndex("dono", "dono", { unique: false });
      }
    };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error || new Error("Falha ao abrir o armazenamento offline."));
  });
}

function transacao<T>(
  loja: string, modo: IDBTransactionMode,
  fn: (store: IDBObjectStore) => IDBRequest<T> | Promise<T>,
): Promise<T> {
  return abrirDb().then((db) => new Promise<T>((resolve, reject) => {
    const tx = db.transaction(loja, modo);
    let resultado: T;
    let pronto = false;
    const falhar = (e: unknown) => { db.close(); reject(e); };
    tx.oncomplete = () => { db.close(); if (pronto) resolve(resultado); };
    tx.onerror = () => falhar(tx.error || new Error("Falha no armazenamento offline."));
    tx.onabort = () => falhar(tx.error || new Error("Armazenamento offline interrompido."));
    try {
      const r = fn(tx.objectStore(loja));
      if (r instanceof Promise) {
        r.then((v) => { resultado = v; pronto = true; }, falhar);
      } else {
        r.onsuccess = () => { resultado = r.result; pronto = true; };
        r.onerror = () => falhar(r.error);
      }
    } catch (e) { falhar(e); }
  }));
}

export async function salvarPacote(pacote: PacoteOffline): Promise<void> {
  await transacao("pacotes", "readwrite", (s) => s.put(pacote));
}

export async function lerPacote(dono: string): Promise<PacoteOffline | null> {
  try {
    const p = await transacao<PacoteOffline | undefined>(
      "pacotes", "readonly", (s) => s.get(dono));
    return p && Array.isArray(p.questoes) ? p : null;
  } catch { return null; }
}

export async function apagarPacote(dono: string): Promise<void> {
  await transacao("pacotes", "readwrite", (s) => s.delete(dono));
}

export async function enfileirarResposta(item: RespostaFila): Promise<void> {
  await transacao("fila", "readwrite", (s) => s.put(item));
}

export async function listarFila(dono: string): Promise<RespostaFila[]> {
  try {
    const itens = await transacao<RespostaFila[]>("fila", "readonly", (s) =>
      s.index("dono").getAll(dono) as IDBRequest<RespostaFila[]>);
    return (itens || []).sort((a, b) =>
      a.respondido_em.localeCompare(b.respondido_em));
  } catch { return []; }
}

export async function removerDaFila(clientIds: string[]): Promise<void> {
  if (!clientIds.length) return;
  await transacao("fila", "readwrite", (s) => {
    clientIds.forEach((id) => s.delete(id));
    // request dummy para fechar a transação com resultado definido
    return s.count() as IDBRequest<number>;
  });
}

export async function marcarRecusadas(
  recusadas: { client_id: string; motivo?: string }[],
): Promise<void> {
  if (!recusadas.length) return;
  const porId = new Map(recusadas.map((r) => [r.client_id, r.motivo || ""]));
  await transacao("fila", "readwrite", (s) => new Promise<number>((resolve, reject) => {
    let restantes = porId.size;
    porId.forEach((motivo, id) => {
      const get = s.get(id);
      get.onsuccess = () => {
        const item = get.result as RespostaFila | undefined;
        if (item) s.put({ ...item, estado: "recusada" as const, motivo });
        if (--restantes === 0) resolve(porId.size);
      };
      get.onerror = () => reject(get.error);
    });
  }));
}

// Frases gravadas do Comandante: baixa os MP3 para o cache do aparelho
// (o service worker serve daí offline). Melhor esforço: falha de um
// áudio não impede o pacote de questões.
export async function cachearVozComandante(urls: string[]): Promise<number> {
  if (typeof caches === "undefined") return 0;
  try {
    const cache = await caches.open("bancoiq-voz-v1");
    let ok = 0;
    for (const url of urls) {
      try {
        if (await cache.match(url)) { ok++; continue; }
        const r = await fetch(url);
        if (r.ok) { await cache.put(url, r.clone()); ok++; }
      } catch {}
    }
    return ok;
  } catch { return 0; }
}
