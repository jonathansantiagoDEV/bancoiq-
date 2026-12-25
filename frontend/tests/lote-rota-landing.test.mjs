// Lote S-113: rota da landing que se desenha na rolagem (pedido do Jon
// 2026-12-23 19:56). Linha pontilhada atrás, linha cheia proporcional
// ao scroll, marcador na ponta, passo acende ao ser alcançado,
// prefers-reduced-motion sem animação, listener passivo + rAF.
// Rodar: node --test tests/lote-rota-landing.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const aqui = path.dirname(fileURLToPath(import.meta.url));
const rota = fs.readFileSync(path.join(aqui, "..", "app", "components", "RotaScroll.tsx"), "utf8");
const landing = fs.readFileSync(path.join(aqui, "..", "app", "components", "Landing.tsx"), "utf8");

test("S-113 progresso proporcional ao scroll, limitado 0..1", () => {
  assert.match(rota, /alturaTela \* 0\.65 - topoSecao/);
  assert.match(rota, /Math\.min\(1, Math\.max\(0, percorrido \/ alturaSecao\)\)/);
});

test("S-113 passo acende quando a ponta alcança o centro dele", () => {
  assert.match(rota, /progresso >= \(indice \+ 0\.5\) \/ total/);
  assert.match(rota, /li\.style\.opacity = aceso \? "1" : "0\.78"/);
});

test("S-113 trilho pontilhado, linha cheia e marcador na ponta", () => {
  assert.match(rota, /border-dashed/);
  assert.match(rota, /bg-gradient-to-b from-violet-500 to-fuchsia-400/);
  assert.match(rota, /ChevronDown/);
});

test("S-113 performance: scroll passivo + rAF, sem listener ativo", () => {
  assert.match(rota, /addEventListener\("scroll", aoRolar, \{ passive: true \}\)/);
  assert.match(rota, /requestAnimationFrame\(medir\)/);
  assert.doesNotMatch(rota, /addEventListener\("scroll", aoRolar\)/);
});

test("S-113 prefers-reduced-motion: linha completa e passos acesos", () => {
  assert.match(rota, /prefers-reduced-motion: reduce/);
  assert.match(rota, /aplicar\(1\)/); // S-222: ciclo 21 aplica direto no DOM, sem setState
});

test("S-113 landing usa a rota na secao Como funciona, passos reais", () => {
  assert.match(landing, /import RotaScroll from "\.\/RotaScroll"/);
  assert.match(landing, /<RotaScroll passos=\{ROTA\} \/>/);
  for (const passo of ["Edital mapeado", "Hoje, sem pensar", "Questões com gabarito comentado",
    "Revisões que voltam", "Simulado com nota ponderada", "Reta final guiada"]) {
    assert.ok(landing.includes(passo), `passo ausente: ${passo}`);
  }
});
