import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");

// Botao flutuante de anotacoes livre/arrastavel (Jon 2026-12-24 10:30),
// igual a liberdade da bolinha do cronometro, sem mexer nela.
assert.match(d, /bancoiq_botao_anotacoes_pos_/); // posicao salva por conta/aparelho
assert.match(d, /identidade\(\)/);
assert.match(d, /data-botao-anotacoes-arrastavel/);
assert.match(d, /touch-none select-none/);
assert.match(d, /arrastouRef/); // arrastar nao abre o painel; toque abre
assert.match(d, /setPointerCapture/);
assert.match(d, /clampPosBotao/); // preso dentro da viewport
assert.match(d, /max-h-\[70dvh\] overflow-y-auto/); // painel nao estoura a tela

// Traco como no caderno: curva suavizada, eventos coalescidos do dedo,
// amostragem fina em px (sem serrilha de segmentos retos).
assert.match(b, /export function caminhoSuave/);
assert.match(b, /Q\$\{/); // quadraticas pelos pontos medios
assert.match(d, /caminhoSuave\(g\.pontos/);
assert.match(d, /getCoalescedEvents/);
assert.match(d, /1200/); // teto de pontos do traco
assert.doesNotMatch(d, /Math\.round\(y\)\]/); // y nao arredonda p/ inteiro

console.log("S-159 OK");
