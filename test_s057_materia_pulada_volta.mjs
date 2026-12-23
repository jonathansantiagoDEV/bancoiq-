// S-057: materia pulada por "Nao estudei" VOLTA em outro dia
// (Jon 2026-12-23 09:31), sem sumir, sem duplicar, sem dobrar
// a carga e sem entrar na evolucao. Avanca pro proximo bloco
// primeiro; o pulado volta depois dele, um por vez.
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
const { diaVigente, concluidosCronograma, naoEstudouCronograma,
  registrosNaoEstudouCronograma, voltaAposNaoEstudou } = mod.exports;
assert.equal(typeof registrosNaoEstudouCronograma, "function",
  "registrosNaoEstudouCronograma ausente: bloco pulado some da fila");
assert.equal(typeof voltaAposNaoEstudou, "function",
  "voltaAposNaoEstudou ausente: sem reagendamento do pulado");

const ate20 = ["2026-12-14","2026-12-15","2026-12-16","2026-12-17",
  "2026-12-18","2026-12-19","2026-12-20"];
const em = (d) => new Date(`${d}T12:00:00`).getTime();

// Volta depois do proximo bloco sem resposta:
assert.equal(voltaAposNaoEstudou("2026-12-21", ate20, []), "2026-12-22");
// Pulado de novo ja no retorno: volta depois do bloco seguinte livre:
assert.equal(voltaAposNaoEstudou("2026-12-21", [...ate20, "2026-12-22"], ["2026-12-21"]), "2026-12-23");

// Cenario Jon: Nao em 21/12 (Adm II), registrado em 21, volta apos 22.
store.set("bancoiq_cronograma_feitos_user:teste", JSON.stringify(ate20));
store.set("bancoiq_cronograma_parciais_user:teste", JSON.stringify(
  [{ data: "2026-12-21", naoEstudou: true, registradoEm: em("2026-12-21"), voltaApos: "2026-12-22" }]));
const concl = concluidosCronograma("user:teste");
const nao = naoEstudouCronograma("user:teste");
const regs = registrosNaoEstudouCronograma("user:teste");
assert.deepEqual(regs.map(r => [r.data, r.voltaApos]), [["2026-12-21", "2026-12-22"]]);
assert.ok(!concl.includes("2026-12-21"), "Nao nao entra na evolucao");
// 22/12: passa pro proximo bloco (Constitucional II):
assert.equal(diaVigente("2026-12-22", concl, nao, regs)?.data, "2026-12-22");
// 23/12 sem responder 22: pergunta 22 primeiro, nao dobra:
assert.equal(diaVigente("2026-12-23", concl, nao, regs)?.data, "2026-12-22");
// Sim em 22: o pulado de 21 VOLTA antes do bloco de 23:
const concl22 = [...concl, "2026-12-22"];
assert.equal(diaVigente("2026-12-23", concl22, nao, regs)?.data, "2026-12-21",
  "materia pulada tem que voltar em outro dia");
// Sim no retorno: entra na evolucao uma vez e avanca pro 23, sem repetir:
const conclRet = [...concl22, "2026-12-21"];
assert.equal(diaVigente("2026-12-23", conclRet, nao, regs)?.data, "2026-12-23");
assert.equal(conclRet.filter(d => d === "2026-12-21").length, 1);

// Dois pulados: voltam um por vez, na ordem, sem perder nenhum.
const nao2 = ["2026-12-21", "2026-12-22"];
const regs2 = [
  { data: "2026-12-21", registradoEm: em("2026-12-21"), voltaApos: "2026-12-22" },
  { data: "2026-12-22", registradoEm: em("2026-12-22"), voltaApos: "2026-12-23" }];
assert.equal(diaVigente("2026-12-23", ate20, nao2, regs2)?.data, "2026-12-21");
assert.equal(diaVigente("2026-12-23", [...ate20, "2026-12-21"], nao2, regs2)?.data, "2026-12-23");
assert.equal(diaVigente("2026-12-24", [...ate20, "2026-12-21", "2026-12-23"], nao2, regs2)?.data, "2026-12-22");
assert.equal(diaVigente("2026-12-24", [...ate20, "2026-12-21", "2026-12-23", "2026-12-22"], nao2, regs2)?.data, "2026-12-24");

// Nao de novo no retorno (21 volta em 23, pula outra vez):
const regs3 = [{ data: "2026-12-21", registradoEm: em("2026-12-23"), voltaApos: "2026-12-23" }];
assert.equal(diaVigente("2026-12-23", concl22, nao, regs3)?.data, "2026-12-23");
assert.equal(diaVigente("2026-12-24", concl22, nao, regs3)?.data, "2026-12-23");
assert.equal(diaVigente("2026-12-24", [...concl22, "2026-12-23"], nao, regs3)?.data, "2026-12-21");

// Desfazer (registro removido): bloco volta a ser o vigente, sem reagendamento.
assert.equal(diaVigente("2026-12-22", concl, [], [])?.data, "2026-12-21");

// Registro antigo sem voltaApos (antes do S-057): volta apos o dia seguinte.
const regsVelho = [{ data: "2026-12-21", registradoEm: em("2026-12-21"), voltaApos: null }];
assert.equal(diaVigente("2026-12-23", concl22, nao, regsVelho)?.data, "2026-12-21");

console.log("S-057 materia pulada volta OK");
