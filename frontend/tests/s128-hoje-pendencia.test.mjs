import assert from "node:assert";
import { readFileSync } from "node:fs";
// Node >=22 remove tipos ao importar .ts: testa a lógica real.
const cron = await import("../app/lib/cronograma.ts");
const { CRONOGRAMA, diaVigente, pendenciaCronograma, voltaAposNaoEstudou } = cron;
const ate = (d) => CRONOGRAMA.filter(r => r.data <= d).map(r => r.data);

// Caso John 23/12: 21/12 Adm II sem resposta NÃO rouba o Hoje.
// Hoje = 23/12 Adm. Pública aplicada (LAI); Adm é só manutenção.
let conc = ate("2026-12-20");
assert.equal(diaVigente("2026-12-23", conc, [], []).data, "2026-12-23");
assert.match(diaVigente("2026-12-23", conc, [], []).principal, /Adm\. Pública aplicada/);
assert.match(diaVigente("2026-12-23", conc, [], []).manutencao, /Direito Administrativo/);
assert.equal(pendenciaCronograma("2026-12-23", conc, [], []).data, "2026-12-21");

// Responder Não à pendência: não entra na evolução, Hoje segue LAI,
// e ela volta outro dia (não some, uma por vez).
let regs = [{ data: "2026-12-21", registradoEm: Date.parse("2026-12-23T10:00:00-03:00"),
  voltaApos: voltaAposNaoEstudou("2026-12-21", conc, []) }];
assert.equal(diaVigente("2026-12-23", conc, ["2026-12-21"], regs).data, "2026-12-23");
// 22/12 também sem resposta vira a pendência da vez (um por vez);
// respondido ele, a pulada 21/12 volta no dia seguinte.
assert.equal(pendenciaCronograma("2026-12-23", conc, ["2026-12-21"], regs)?.data, "2026-12-22");
assert.equal(pendenciaCronograma("2026-12-24", [...conc, "2026-12-22", "2026-12-23"], ["2026-12-21"], regs)?.data, "2026-12-21");

// Responder Sim a hoje avança pro próximo bloco (24/12), sem dobrar.
assert.equal(diaVigente("2026-12-23", [...ate("2026-12-22"), "2026-12-23"], [], []).data, "2026-12-24");
// Responder Não a hoje avança também; hoje vira pendência de outro dia.
regs = [{ data: "2026-12-23", registradoEm: Date.parse("2026-12-23T20:00:00-03:00"),
  voltaApos: voltaAposNaoEstudou("2026-12-23", ate("2026-12-22"), []) }];
assert.equal(diaVigente("2026-12-23", ate("2026-12-22"), ["2026-12-23"], regs).data, "2026-12-24");
assert.equal(pendenciaCronograma("2026-12-23", ate("2026-12-22"), ["2026-12-23"], regs), null);

// Rótulos na tela: pendência nomeada com data/matéria, Hoje é do calendário.
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
assert.match(page, /Pendência do cronograma/);
assert.match(page, /não é o bloco de hoje/);
assert.doesNotMatch(page, /empurrado para hoje/);
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
assert.match(sw, /bancoiq-app-v(49|[5-9]\d|\d{3,})/); // >= v49 (S-222: pin exato defasava a cada bump)
console.log("S-128 OK");
