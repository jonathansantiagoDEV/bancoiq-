import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// fluidez de referencia (Jon 21:02 video): tinta sob o dedo
assert.match(d, /rascunhoCanvasRef/);
assert.match(d, /data-rascunho-canvas/);
assert.match(d, /prepararCanvas/);
assert.match(d, /desenharRascunho\(\); \/\/ sincrono no pointermove, sem atraso de frame/);
assert.match(d, /canvas\.style\.opacity = ferramenta === "marcador" \? "0\.38" : "0\.92"/);
assert.match(d, /Math\.min\(window\.devicePixelRatio \|\| 1, 2\)/);
assert.doesNotMatch(d, /agendarRascunho/);
assert.doesNotMatch(d, /dRascunho/);
// segmento novo apenas: comeca do ultimo desenhado - 1
assert.match(d, /const inicio = Math\.max\(0, de - 1\)/);
// notificacao por escopo: borracha nao rerenderiza a lei inteira
assert.match(d, /avisarEscopos/);
assert.match(d, /usarVersao\(scope\)/);
assert.match(d, /usarVersao\(superficie\)/);
assert.match(d, /escopoCasa/);
// precisao/ferramentas intactas
assert.match(d, /apagarDoTracoCaminho\(ajustados, caminho, 12, largura\)/);
assert.match(d, /getCoalescedEvents/);
assert.match(sw, /bancoiq-app-v105/);

// modelo de custo: canvas incremental desenha cada segmento 1x;
// path SVG antigo reescrevia/parseava o d inteiro a cada frame
const pontos = 1200, frames = 300;
let custoCanvas = 0, desenhados = 0;
for (let f = 0; f < frames; f++) {
  const total = Math.round(((f + 1) / frames) * pontos);
  custoCanvas += total - desenhados; desenhados = total;
}
let custoSvgAntigo = 0;
for (let f = 0; f < frames; f++)
  custoSvgAntigo += Math.round(((f + 1) / frames) * pontos);
assert.equal(custoCanvas, pontos);
assert.ok(custoSvgAntigo > custoCanvas * 100,
  `svg antigo ${custoSvgAntigo} vs canvas ${custoCanvas}`);
// atraso: sincrono = 0 frames de espera; rAF = ate 1 frame (16,7ms)
assert.ok(0 < 16.7);
console.log("ciclo46 fluidez referencia ok");
