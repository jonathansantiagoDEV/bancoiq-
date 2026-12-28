// S-273: Jon aprovou o 3D v17.27l, mas no celular tocar numa fatia
// ficava "bugando" (fatia ia e voltava, tooltip piscando). Causas:
// pointerleave apos soltar o dedo apagava a selecao; pointercancel
// (scroll vertical pan-y) contava como toque e alternava; mouse
// sintetico pos-toque re-disparava hover. Toque agora fixa a selecao
// igual ao hover do mouse, estavel, ate tocar fora ou na mesma fatia.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const rosca = readFileSync(new URL("../app/components/Rosca3D.tsx", import.meta.url), "utf8");
const pie = readFileSync(new URL("../app/components/Pie.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// pointercancel nunca seleciona (handler proprio, nao aoSubir)
assert.match(rosca, /addEventListener\("pointercancel", aoCancelar\)/);
assert.doesNotMatch(rosca, /addEventListener\("pointercancel", aoSubir\)/);
assert.match(rosca, /pointercancel.*NUNCA conta como toque/s);
// pointerleave so do mouse apaga; toque nao
assert.match(rosca, /const aoSair = \(e: PointerEvent\) => \{\s*\/\/ S-273[^\n]*\n(?:.*\n)*?\s*if \(e\.pointerType !== "mouse"\) return;/);
// selecao fixada pelo toque, compartilhada com a legenda
assert.match(rosca, /fixada: number \| null/);
assert.match(rosca, /setFixadaRef\.current\(f\.indice\)/);
assert.match(pie, /const \[fixada, setFixada\] = useState<number \| null>\(null\)/);
assert.match(pie, /fixada=\{fixada\} setFixada=\{setFixada\}/);
// mouse sintetico pos-toque ignorado (janela de 800ms + fixada manda)
assert.match(rosca, /if \(fixadaRef\.current !== null\) return;/);
assert.match(rosca, /Date\.now\(\) - ultimoToque < 800/);
// arrastar gira sem selecionar nem fechar; tooltip nao persegue o dedo
assert.match(rosca, /if \(eraArraste\) return; \/\/ arrastar gira, nao seleciona nem fecha/);
assert.match(rosca, /dicaEscondidaNoArraste/);
// tocar fora/mesma fatia fecha e volta ao isometrico
assert.match(rosca, /const fecharSelecao = \(\) => \{[^}]*alvoX = ISO_X; alvoY = ISO_Y;/s);
// legenda/fallback sem mouse sintetico (so pointerType mouse no hover)
assert.match(pie, /onPointerEnter=\{e => \{ if \(e\.pointerType === "mouse" && fixada === null\)/);
assert.doesNotMatch(pie, /onMouseEnter/);
// aprovado sem regredir: pan-y, tooltip glass, cores, fallback
assert.match(rosca, /touchAction = "pan-y"/);
assert.match(rosca, /backdrop-blur-md/);
assert.match(pie, /#10B981/); assert.match(pie, /#EF4444/);
assert.match(sw, /bancoiq-app-v(77|[8-9]\d|\d{3,})/);

// Simulacao da maquina de estados do gesto (espelho das regras acima):
// sequencia real do celular: down -> up (seleciona) -> leave touch ->
// mousemove sintetico -> cancel de scroll -> tap mesma -> tap outra ->
// arraste -> tap fora. Selecao nunca pisca/alterna sozinha.
function simular(eventos) {
  let fixada = null, hover = null, dica = null, ultimoToque = -1e9;
  const log = [];
  for (const [tipo, alvo, t] of eventos) {
    if (tipo === "tap") { // pointerup touch sem arraste
      ultimoToque = t;
      if (alvo !== null && fixada !== alvo) { fixada = alvo; hover = alvo; dica = alvo; }
      else { fixada = null; hover = null; dica = null; }
    } else if (tipo === "leave-touch") {
      // ignorado (S-273)
    } else if (tipo === "mousemove-sintetico") {
      if (fixada === null && t - ultimoToque >= 800) { hover = alvo; dica = alvo; }
    } else if (tipo === "cancel") {
      ultimoToque = t; // nao seleciona nem fecha
    } else if (tipo === "arraste") {
      dica = null; // gira, selecao mantida, sem selecao acidental
    }
    log.push([fixada, hover, dica]);
  }
  return log;
}
const seq = simular([
  ["tap", 1, 0],                    // toca fatia 1: fixa
  ["leave-touch", null, 10],        // solta o dedo: NAO apaga
  ["mousemove-sintetico", 0, 50],   // mouse sintetico: ignorado
  ["cancel", null, 2000],           // scroll vertical: nao alterna
  ["tap", 1, 3000],                 // mesma fatia: fecha
  ["tap", 0, 4000],                 // outra fatia: fixa nela
  ["arraste", null, 5000],          // arrasta: gira, mantem selecao
  ["tap", null, 6000],              // fora: fecha
]);
assert.deepEqual(seq, [
  [1, 1, 1], [1, 1, 1], [1, 1, 1], [1, 1, 1],
  [null, null, null], [0, 0, 0], [0, 0, null], [null, null, null],
]);
console.log("s273 ok");
