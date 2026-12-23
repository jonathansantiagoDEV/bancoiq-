// Lote S-097/S-098/S-099 (auditoria F-G02/F-G04/F-G05): sync da conta
// com idade local + relogio do servidor, tombstone de exclusao e
// chaves por dono/cache fora do vazamento. Lib real transpilada,
// localStorage/fetch falsos. Rodar: node --test tests/
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const aqui = path.dirname(fileURLToPath(import.meta.url));
const require_ = createRequire(import.meta.url);
const ts = require_("typescript");
const fonte = fs.readFileSync(path.join(aqui, "..", "app/lib/estadoConta.ts"), "utf8");
const js = ts.transpileModule(fonte, {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const mod = { exports: {} };
new Function("module", "exports", "require", js)(mod, mod.exports, require_);
const estadoConta = mod.exports;

function storageFalso(inicial = {}) {
  const mapa = new Map(Object.entries(inicial));
  return {
    mapa,
    get length() { return mapa.size; },
    key: (i) => [...mapa.keys()][i] ?? null,
    getItem: (k) => (mapa.has(k) ? mapa.get(k) : null),
    setItem: (k, v) => mapa.set(k, String(v)),
    removeItem: (k) => mapa.delete(k),
  };
}
const hash = (s) => {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
  return `${s.length}:${h.toString(36)}`;
};
// Servidor falso: GET devolve itens + header Date (relogio do servidor);
// PUT aceita mais-recente-vence e devolve o estado final, como o real.
function servidorFalso(itensIniciais, agoraServidor) {
  const itens = JSON.parse(JSON.stringify(itensIniciais));
  const puts = [];
  const fetchFalso = async (url, init) => {
    const headers = { get: (n) => (n.toLowerCase() === "date" ? new Date(agoraServidor).toUTCString() : null) };
    if (init?.method === "PUT") {
      const corpo = JSON.parse(init.body);
      puts.push(corpo.itens);
      for (const [k, item] of Object.entries(corpo.itens)) {
        if (!itens[k] || item.atualizadoEm >= itens[k].atualizadoEm) itens[k] = item;
      }
      return { ok: true, headers, json: async () => ({ itens }) };
    }
    return { ok: true, headers, json: async () => ({ itens }) };
  };
  return { itens, puts, fetchFalso };
}
function preparar(local, servidor) {
  globalThis.localStorage = storageFalso(local);
  globalThis.sessionStorage = storageFalso();
  globalThis.window = { dispatchEvent() {} };
  globalThis.fetch = servidor.fetchFalso;
  return globalThis.localStorage;
}

test("S-097 F-G02: carimbo de subida usa relogio do servidor, nao o do aparelho", async () => {
  const agoraServidor = Date.UTC(2026, 11, 23, 22, 0, 0);
  const servidor = servidorFalso({}, agoraServidor);
  preparar({ "bancoiq_mural_user:1": JSON.stringify([{ texto: "oi" }]) }, servidor);
  const realNow = Date.now;
  Date.now = () => agoraServidor + 10 * 365 * 24 * 3600 * 1000; // aparelho 10 anos adiantado
  try {
    await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  } finally { Date.now = realNow; }
  const carimbo = servidor.puts[0]?.bancoiq_mural?.atualizadoEm;
  assert.ok(Math.abs(carimbo - agoraServidor) < 5000, `carimbo ${carimbo} ancorado no servidor`);
});

test("S-097 F-G02: mudanca local desde a meta nao e sobrescrita por item velho do servidor", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const velho = JSON.stringify([{ texto: "velho" }]);
  const novo = JSON.stringify([{ texto: "editado aqui" }]);
  const servidor = servidorFalso(
    { bancoiq_mural: { valor: JSON.parse(velho), atualizadoEm: agora - 3600_000 } }, agora);
  const local = preparar({
    "bancoiq_mural_user:1": novo,
    "bancoiq_estado_meta_v1_user:1": JSON.stringify({
      bancoiq_mural: { hash: hash(velho), atualizadoEm: agora - 7200_000, vistoEm: agora - 7200_000 },
    }),
  }, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.equal(local.getItem("bancoiq_mural_user:1"), novo, "local mais novo preservado");
  assert.deepEqual(servidor.itens.bancoiq_mural.valor, JSON.parse(novo), "local subiu");
});

test("S-097 F-G02: 1a sync com conflito preserva copia local divergente", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const localValor = JSON.stringify([{ texto: "deste aparelho" }]);
  const servidor = servidorFalso(
    { bancoiq_mural: { valor: [{ texto: "do servidor" }], atualizadoEm: agora - 1000 } }, agora);
  const local = preparar({ "bancoiq_mural_user:1": localValor }, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  const residuos = [...local.mapa.entries()].filter(([k]) => k.startsWith("bancoiq_residuo"));
  assert.ok(residuos.some(([, v]) => v.includes("deste aparelho")),
    "copia local nao some silenciosamente");
});

test("S-098 F-G04: exclusao local sobe tombstone e nao ressuscita", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const valor = JSON.stringify([{ texto: "apagar" }]);
  const servidor = servidorFalso(
    { bancoiq_mural: { valor: JSON.parse(valor), atualizadoEm: agora - 7200_000 } }, agora);
  preparar({
    "bancoiq_estado_meta_v1_user:1": JSON.stringify({
      bancoiq_mural: { hash: hash(valor), atualizadoEm: agora - 7200_000, vistoEm: agora - 3600_000 },
    }),
  }, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.equal(servidor.puts[0]?.bancoiq_mural?.valor, null, "tombstone subiu");
  assert.equal(servidor.itens.bancoiq_mural.valor, null);
});

test("S-098 F-G04: tombstone do servidor apaga a copia local intacta", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const valor = JSON.stringify([{ texto: "apagar" }]);
  const servidor = servidorFalso(
    { bancoiq_mural: { valor: null, atualizadoEm: agora - 1000 } }, agora);
  const local = preparar({
    "bancoiq_mural_user:1": valor,
    "bancoiq_estado_meta_v1_user:1": JSON.stringify({
      bancoiq_mural: { hash: hash(valor), atualizadoEm: agora - 7200_000, vistoEm: agora - 3600_000 },
    }),
  }, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.equal(local.getItem("bancoiq_mural_user:1"), null, "apagado aqui tambem");
  assert.equal(servidor.puts.length, 0, "nao ressuscita subindo de volta");
});

test("S-099 F-G05: por-dono fora de COM_DONO sincroniza certo; cache/global nao vaza", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const servidor = servidorFalso({
    bancoiq_provas_catalogo: { valor: { velho: true }, atualizadoEm: agora - 1000 },
  }, agora);
  const local = preparar({
    "bancoiq_flash_pendentes_user:1": JSON.stringify(["a"]),
    "bancoiq_flash_pendentes_user:2": JSON.stringify(["outra conta"]),
    "bancoiq_importar_etiqueta_rascunho_user:1": JSON.stringify({ banca: "FCC" }),
    "bancoiq_provas_catalogo": JSON.stringify({ cache: 1 }),
    "bancoiq_provas_facetas": JSON.stringify({ cache: 2 }),
    "bancoiq_cronometro_recolhida": "1",
    "bancoiq_estado_reload_user:1": "1",
    "bancoiq_desconhecida_user:1": JSON.stringify({ x: 1 }),
  }, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  const subiu = Object.assign({}, ...servidor.puts);
  assert.deepEqual(subiu.bancoiq_flash_pendentes?.valor, ["a"], "pendentes da conta sobem");
  assert.deepEqual(subiu.bancoiq_importar_etiqueta_rascunho?.valor, { banca: "FCC" });
  for (const proibida of ["bancoiq_provas_catalogo", "bancoiq_provas_facetas",
    "bancoiq_cronometro_recolhida", "bancoiq_estado_reload", "bancoiq_desconhecida"]) {
    assert.ok(!(proibida in subiu), `${proibida} nao sobe`);
  }
  assert.equal(local.getItem("bancoiq_provas_catalogo"), JSON.stringify({ cache: 1 }),
    "cache do servidor nao reaplica por cima");
});

test("S-099 F-G05: item por-dono do servidor volta com dono, nao global", async () => {
  const agora = Date.UTC(2026, 11, 23, 22, 0, 0);
  const servidor = servidorFalso({
    bancoiq_flash_pendentes: { valor: ["do pc"], atualizadoEm: agora - 1000 },
  }, agora);
  const local = preparar({}, servidor);
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.equal(local.getItem("bancoiq_flash_pendentes_user:1"), JSON.stringify(["do pc"]));
  assert.equal(local.getItem("bancoiq_flash_pendentes"), null, "sem copia global");
});
