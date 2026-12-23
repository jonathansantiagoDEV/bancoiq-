// Lote frontend/logica 1 (S-078..S-086): comportamento real das libs
// sem import (estadoConta/cronograma) transpiladas na hora, com
// localStorage/fetch falsos. Rodar: node --test tests/ (apos npm i).
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const aqui = path.dirname(fileURLToPath(import.meta.url));
const require_ = createRequire(import.meta.url);
const ts = require_("typescript");

function carregarLib(rel) {
  const fonte = fs.readFileSync(path.join(aqui, "..", rel), "utf8");
  const js = ts.transpileModule(fonte, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const mod = { exports: {} };
  new Function("module", "exports", "require", js)(mod, mod.exports, require_);
  return mod.exports;
}

function storageFalso(inicial = {}, falharEm = null) {
  const mapa = new Map(Object.entries(inicial));
  return {
    mapa,
    get length() { return mapa.size; },
    key: (i) => [...mapa.keys()][i] ?? null,
    getItem: (k) => (mapa.has(k) ? mapa.get(k) : null),
    setItem: (k, v) => {
      if (falharEm && k === falharEm) throw new Error("quota");
      mapa.set(k, String(v));
    },
    removeItem: (k) => mapa.delete(k),
  };
}

const estadoConta = carregarLib("app/lib/estadoConta.ts");
const cronograma = carregarLib("app/lib/cronograma.ts");

test("S-078 F-G01: PUT falho nao marca upload feito e tenta de novo", async () => {
  globalThis.localStorage = storageFalso({
    "bancoiq_mural_user:1": JSON.stringify([{ texto: "oi" }]),
  });
  globalThis.sessionStorage = storageFalso();
  globalThis.window = { dispatchEvent() {} };
  let puts = 0;
  globalThis.fetch = async (url, init) => {
    if (init?.method === "PUT") { puts++; return { ok: false, status: 500, json: async () => ({}) }; }
    return { ok: true, json: async () => ({ itens: {} }) };
  };
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.equal(puts, 2, "segunda rodada reenvia o que falhou");
});

test("S-078 F-G03: falha ao aplicar servidor nao marca meta nem sobe o velho", async () => {
  globalThis.localStorage = storageFalso(
    { "bancoiq_mural_user:1": JSON.stringify([{ texto: "velho" }]) },
    "bancoiq_mural_user:1",
  );
  globalThis.sessionStorage = storageFalso();
  globalThis.window = { dispatchEvent() {} };
  let corpoPut = null;
  globalThis.fetch = async (url, init) => {
    if (init?.method === "PUT") { corpoPut = JSON.parse(init.body); return { ok: true, json: async () => ({}) }; }
    return { ok: true, json: async () => ({ itens: {
      bancoiq_mural: { valor: [{ texto: "novo" }], atualizadoEm: 9999999999999 },
    } }) };
  };
  const aplicadas = await estadoConta.sincronizarEstadoConta("http://x", "tok", "user:1");
  assert.deepEqual(aplicadas, [], "nao finge que aplicou");
  assert.equal(corpoPut, null, "valor local velho nao sobrescreve o servidor");
  const meta = JSON.parse(globalThis.localStorage.getItem("bancoiq_estado_meta_v1_user:1") || "{}");
  assert.equal(meta.bancoiq_mural, undefined, "meta nao marcada como aplicada");
});

test("S-079 F-G07: chave da conta e exata (user:1 nao alcanca user:10)", () => {
  assert.equal(typeof estadoConta.chaveLocalDaConta, "function");
  const f = estadoConta.chaveLocalDaConta;
  assert.equal(f("bancoiq_mural_user:1", 1), true);
  assert.equal(f("bancoiq_mural_user:10", 1), false);
  assert.equal(f("bancoiq_mural_user:11", 1), false);
  assert.equal(f("bancoiq_estado_meta_v1_user:1", 1), true);
  assert.equal(f("bancoiq_cronometro_estudos_user:10", 1), false);
  assert.equal(f("bancoiq_topicos_custom_1", 1), true);
  assert.equal(f("bancoiq_topicos_custom_10", 1), false);
  assert.equal(f("bancoiq_mural_aluno:abc", 1), false);
});

test("S-082 F-G15: cronograma so une visitante deste aparelho", () => {
  globalThis.localStorage = storageFalso({
    "bancoiq_aluno": "visitanteAtual",
    "bancoiq_cronograma_feitos_user:1": JSON.stringify(["2026-12-14"]),
    "bancoiq_cronograma_feitos_aluno:visitanteAtual": JSON.stringify(["2026-12-15"]),
    "bancoiq_cronograma_feitos_aluno:outroVisitante": JSON.stringify(["2026-12-16"]),
    "bancoiq_cronograma_parciais_aluno:outroVisitante": JSON.stringify([{ data: "2026-12-17", naoEstudou: true }]),
  });
  assert.deepEqual(cronograma.concluidosCronograma("user:1"), ["2026-12-14", "2026-12-15"]);
  assert.deepEqual(cronograma.naoEstudouCronograma("user:1"), []);
});
