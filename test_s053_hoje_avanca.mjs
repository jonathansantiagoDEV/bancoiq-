// S-053: responder Sim ou Nao no Hoje PASSA pro proximo bloco.
// Sim registra na evolucao (concluidos); Nao NAO registra.
// Bug do Jon: "Nao estudei" em 21/12 (Adm II) deixava o mesmo
// dia vigente em 22 e 23/12 e escondia os botoes Sim/Nao.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const ts = require("/home/hatch/workspace/bancoiq/ciclo-23bd-s052/frontend/node_modules/typescript");
const src = readFileSync(new URL("./frontend/app/lib/cronograma.ts", import.meta.url), "utf8");
const js = ts.transpileModule(src, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
const store = new Map();
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
  key: (i) => [...store.keys()][i] ?? null,
  get length() { return store.size; },
};
const mod = { exports: {} };
new Function("module", "exports", js)(mod, mod.exports);
const { diaVigente, concluidosCronograma, naoEstudouCronograma, diasAnterioresPendentes } = mod.exports;
assert.equal(typeof naoEstudouCronograma, "function", "naoEstudouCronograma ausente: Nao nao avanca o bloco");

// Cenario do Jon: concluiu ate 20/12, respondeu NAO em 21/12.
store.set("bancoiq_cronograma_feitos_user:teste", JSON.stringify(
  ["2026-12-14","2026-12-15","2026-12-16","2026-12-17","2026-12-18","2026-12-19","2026-12-20"]));
store.set("bancoiq_cronograma_parciais_user:teste", JSON.stringify(
  [{ data: "2026-12-21", naoEstudou: true, registradoEm: 1 }]));
const concluidos = concluidosCronograma("user:teste");
const nao = naoEstudouCronograma("user:teste");
assert.deepEqual(nao, ["2026-12-21"]);
// Nao NAO entra na evolucao:
assert.ok(!concluidos.includes("2026-12-21"), "Nao nao pode contar na evolucao");
// Em 22/12 o bloco exibido e o seguinte (Constitucional II), nao Adm de novo:
assert.equal(diaVigente("2026-12-22", concluidos, nao)?.data, "2026-12-22");
// Em 23/12, sem responder 22, pergunta o dia 22 (atrasado) — nao o 21:
assert.equal(diaVigente("2026-12-23", concluidos, nao)?.data, "2026-12-22");
assert.deepEqual(diasAnterioresPendentes("2026-12-23", concluidos, nao).map(d => d.data), ["2026-12-22"]);
// Responder SIM em 22 (concluido = evolucao): o pulado de 21
// VOLTA em outro dia (S-057, Jon 09:31), antes do bloco de 23:
const concluidos2 = [...concluidos, "2026-12-22"];
assert.equal(diaVigente("2026-12-23", concluidos2, nao)?.data, "2026-12-21");
// Responder NAO no retorno de 21 avanca pro proximo bloco (23),
// sem evolucao, e o 21 volta depois dele (testado no S-057):
const nao2 = [...nao, "2026-12-23"];
assert.equal(diaVigente("2026-12-23", [...concluidos2, "2026-12-21"], nao2)?.data, "2026-12-24");
assert.ok(!concluidos2.includes("2026-12-23"));
// Sem resposta nenhuma, dia passado continua vigente (pergunta, nao pula sozinho):
assert.equal(diaVigente("2026-12-23", concluidos, [])?.data, "2026-12-21");
console.log("S-053 Hoje avanca Sim/Nao OK");
