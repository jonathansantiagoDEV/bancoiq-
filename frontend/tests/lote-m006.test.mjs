// Lote M-006 (S-095/S-096): Planejamento nao pode contar o bloco
// de vulneraveis duas vezes (subtema da grade + bloco unico) nem
// contar subject cru divergindo de Disciplinas/Objetivos.
// Rodar: node --test tests/lote-m006.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const aqui = path.dirname(fileURLToPath(import.meta.url));
const tn = fs.readFileSync(path.join(aqui, "..", "app", "components", "TelasNovas.tsx"), "utf8");

test("S-095 ordemCiclo normaliza subtema vulneravel p/ bloco unico", () => {
  assert.match(tn, /const nomeBloco = \(d:string\)=> ehDpe \? disciplinaEditalDpe\(d\) : d;/);
  assert.match(tn, /const ordemCiclo = \[\.\.\.new Set\(\[\.\.\.grade\.slice\(hojeIdx\),\.\.\.grade\.slice\(0,hojeIdx\),\.\.\.blocos\]\.map\(nomeBloco\)\)\]/);
  assert.match(tn, /const feitosBlocos = new Set\(feitosNomes\.map\(nomeBloco\)\);/);
});

test("S-096 pesoDe usa disciplinasCockpit (mesma fonte de Disciplinas)", () => {
  assert.match(tn, /if\(p\.tela!=="objetivos" && p\.tela!=="planejamento"\) return;/);
  assert.match(tn, /disciplinasCockpit=\{topicosCockpit\?\.disciplinas \?\? null\}/);
  assert.match(tn, /const doCockpit = \(p\.disciplinasCockpit \?\? \[\]\)\.find/);
});
