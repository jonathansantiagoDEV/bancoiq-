import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// causa ciclo48: captura no pointerdown desviava o click p/ o contenedor
const down = d.slice(d.indexOf("data-dock-anotacoes"), d.indexOf("onPointerMove", d.indexOf("data-dock-anotacoes")));
assert.doesNotMatch(down, /setPointerCapture/, "captura no pointerdown mata o clique do botao");
assert.match(d, /if \(!a\.moveu\) \{ try \{ e\.currentTarget\.setPointerCapture\(e\.pointerId\)/);
assert.match(d, /closest\?\.\("\[data-dock-lista\],\[data-dock-caneta\]"\)/);
assert.match(d, /else if \(a\.acao\) \{ dockSuprimirClique\.current = Date\.now\(\); acaoDock\(a\.acao\); \}/);
assert.match(d, /e\.detail > 0 && Date\.now\(\) - dockSuprimirClique\.current < 700/);
assert.match(d, /onClick=\{cliqueDock\("caneta"\)\}/);
assert.match(d, /onClick=\{cliqueDock\("lista"\)\}/);
assert.match(d, /!e\.isPrimary \|\| \(e\.pointerType === "mouse" && e\.button !== 0\)/);
// simulacao do gesto real: mouse e toque, clique parado x arrasto x teclado
function gesto({ dx=0, dy=0, acao="caneta", detail=1, suprimidoAte=0, agora=1000 }) {
  const moveu = Math.hypot(dx, dy) >= 6; const feitos = [];
  if (moveu) feitos.push("arrastou");                       // pointerup: so salva posicao
  else if (acao) { feitos.push(acao); suprimidoAte = agora; } // pointerup executa
  // click seguinte (mouse/toque detail>=1 suprimido; teclado detail=0 passa)
  if (!(detail > 0 && agora - suprimidoAte < 700) && !moveu) feitos.push(acao);
  return feitos;
}
assert.deepEqual(gesto({}), ["caneta"]);                    // clique mouse parado abre 1x
assert.deepEqual(gesto({ dx: 2, dy: 1 }), ["caneta"]);      // toque com tremida leve abre 1x
assert.deepEqual(gesto({ acao: "lista" }), ["lista"]);       // lista idem
assert.deepEqual(gesto({ dx: 40 }), ["arrastou"]);          // arrasto move, nao ativa
assert.deepEqual(gesto({ dy: -60 }), ["arrastou"]);
assert.deepEqual(gesto({ detail: 0, suprimidoAte: 1000 }), ["caneta", "caneta"]); // teclado nao e suprimido (sem pointerup previo na pratica)
assert.match(sw, /bancoiq-app-v104/);
console.log("ciclo49 ok");
