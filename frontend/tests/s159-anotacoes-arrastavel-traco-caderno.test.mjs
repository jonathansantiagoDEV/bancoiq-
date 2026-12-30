import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");

// Ciclo 47 (Jon 30/12): dock lateral discreto com badge substitui
// o botao arrastavel + card grande; drawer nao estoura a tela.
assert.match(d, /identidade\(\)/);
assert.match(d, /data-dock-anotacoes/);
assert.match(d, /data-dock-lista/);
assert.match(d, /data-drawer-anotacoes/);
assert.match(d, /w-\[min\(360px,92vw\)\]/);
assert.doesNotMatch(d, /data-botao-anotacoes-arrastavel/);

// Traco como no caderno: curva suavizada, eventos coalescidos do dedo,
// amostragem fina em px (sem serrilha de segmentos retos).
assert.match(b, /export function caminhoSuave/);
assert.match(b, /Q\$\{/); // quadraticas pelos pontos medios
assert.match(d, /caminhoSuave\(g\.pontos/);
assert.match(d, /getCoalescedEvents/);
assert.match(d, /1200/); // teto de pontos do traco
assert.doesNotMatch(d, /Math\.round\(y\)\]/); // y nao arredonda p/ inteiro

console.log("S-159 OK");
