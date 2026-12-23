// Lote M-010 (S-093/S-094): seletor Modo desabilitado em selecao
// personalizada precisa de motivo visivel, e o aviso de 0 disponiveis
// nao pode mandar trocar um modo que esta desabilitado.
// Rodar: node --test tests/lote-m010.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const aqui = path.dirname(fileURLToPath(import.meta.url));
const page = fs.readFileSync(path.join(aqui, "..", "app", "page.tsx"), "utf8");

test("S-093 Modo desabilitado tem motivo visivel ligado por aria-describedby", () => {
  assert.match(page, /disabled=\{!!poolIds && !poolAplicaModo\}[^>]*aria-describedby=\{poolIds && !poolAplicaModo \? "modo-bloqueado-motivo" : undefined\}/);
  assert.match(page, /id="modo-bloqueado-motivo"[^>]*>Nesta seleção o modo não se aplica/);
});

test("S-094 aviso de 0 disponiveis nao manda trocar modo desabilitado", () => {
  assert.match(page, /availableCount===0 && <p[^>]*>\{poolIds && !poolAplicaModo \? "Nenhuma questão desta seleção neste filtro\. Troque o nível ou a origem, ou limpe a seleção\." : sessionMode==="erros"/);
});
