import { readFileSync } from "node:fs";
import assert from "node:assert";
const lei = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// icone amarelo flutuante retirado
assert.doesNotMatch(lei, /data-marca-amarela/);
assert.doesNotMatch(lei, /marcaAtiva|marcaPos|marcaArrasto/);
assert.doesNotMatch(lei, /bg-yellow-300|bg-yellow-200/);
// grifos e marca livre intactos: texto destacavel + camada de anotacoes
assert.match(lei, /<TextoDestaque scope=\{`lei:\$\{law\.key\}:\$\{i\}`\}/);
assert.match(lei, /<CamadaAnotacoes superficie=\{`lei:\$\{law\.key\}:superficie`\}/);
// expandir/recolher continua
assert.match(lei, /lei-expandir/);
assert.match(sw, /bancoiq-app-v101/);
console.log("ciclo43 sem icone amarelo ok");
