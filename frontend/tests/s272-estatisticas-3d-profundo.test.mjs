// S-272: Jon reprovou o 3D da v17.27j no aparelho ("isso e 3D?"):
// pizzas chapadas com sombrinha. Agora inclinacao + extrusao profunda.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const g = readFileSync(new URL("../app/components/Grafico3D.tsx", import.meta.url), "utf8");
const pie = readFileSync(new URL("../app/components/Pie.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// pizza inclinada em perspectiva: elipse (RY < RX) e profundidade alta
assert.match(pie, /RX = 84, RY = 54, RI = 47, PROF = 36/);
assert.match(pie, /paredes laterais externas/);
assert.match(pie, /paredes internas/);
assert.match(pie, /faces de corte/);
assert.match(pie, /brilho no topo/);
assert.doesNotMatch(pie, /PROF = 13/);
// colunas com profundidade evidente
assert.match(g, /dx = 24, dy = 17/);
assert.match(g, /linearGradient/);
assert.match(g, /parede do fundo em perspectiva/);
// barra de assunto grossa com face de cima e ponta largas
assert.match(g, /h-\[34px\]/);
assert.match(g, /w-\[14px\]/);
assert.match(sw, /bancoiq-app-v(77|[8-9]\d|\d{3,})/);
console.log("s272 ok");

// spec Jon 10:27: Three.js puro lazy-load, orbit, hover, tooltip glass
const rosca = readFileSync(new URL("../app/components/Rosca3D.tsx", import.meta.url), "utf8");
const pkg = readFileSync(new URL("../package.json", import.meta.url), "utf8");
assert.match(rosca, /await import\("three"\)/); // lazy-load
assert.match(rosca, /ExtrudeGeometry/);
assert.match(rosca, /Raycaster/); // hover por raycast
assert.match(rosca, /backdrop-blur-md/); // tooltip glassmorphism
assert.match(rosca, /touchAction = "pan-y"/); // mobile: scroll vertical livre
assert.match(rosca, /IntersectionObserver/); // pausa fora da tela
assert.match(rosca, /Math\.min\(window\.devicePixelRatio \|\| 1, 1\.75\)/);
assert.match(rosca, /alvoX = ISO_X; alvoY = ISO_Y/); // volta ao isometrico
assert.match(pie, /#10B981/); assert.match(pie, /#EF4444/);
assert.match(pie, /onFalha=\{\(\) => setWebglFalhou\(true\)\}/); // fallback SVG
assert.match(pkg, /"three":/);
console.log("s272 rosca three ok");
