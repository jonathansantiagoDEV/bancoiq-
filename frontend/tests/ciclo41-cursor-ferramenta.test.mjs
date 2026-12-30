import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// cursor customizado por ferramenta, hotspot na ponta exata
assert.match(d, /function cursorFerramenta\(\)/);
assert.match(d, /data:image\/svg\+xml,\$\{encodeURIComponent\(svg\)\}/);
assert.match(d, /let svg = "", hx = 4, hy = 28;/); // ponta da caneta
assert.match(d, /hx = 16; hy = 16;/); // centro da borracha
assert.match(d, /hx = 5; hy = 27;/); // ponta do marca-texto
// cor e espessura ativas no cursor
assert.match(d, /const cor = infoCor\(corAtiva\)\.solido;/);
assert.match(d, /const raio = Math\.max\(1, espessura \/ 2\);/);
// borracha com circulo do raio real de apagar (12px)
assert.match(d, /<circle cx='16' cy='16' r='12'/);
assert.match(d, /apagarDoTracoCaminho\(ajustados, caminho, 12, largura\)/);
// sublinhar livre tem linha no cursor; modo registrado ao ativar
assert.match(d, /modoEscrita === "sublinhar"/);
assert.match(d, /modoEscrita = inst === "sublinhar" \? "sublinhar" : "desenho";/);
// superficie usa cursor da ferramenta, nao crosshair generico na escrita
assert.match(d, /\["desenho", "marcador", "apagador"\]\.includes\(ferramenta\) \? cursorFerramenta\(\) : "crosshair"/);
assert.doesNotMatch(d, /ferramenta === "apagador" \? "pointer"/);
// toque: indicador acompanha o dedo e some ao soltar/sair
assert.match(d, /data-indicador-ferramenta/);
assert.match(d, /e\.pointerType !== "mouse"/);
assert.match(d, /onPointerLeave=\{\(\) => \{ esconderIndicador\(\);/);
assert.match(sw, /bancoiq-app-v104/);
console.log("ciclo41 cursor ferramenta ok");
