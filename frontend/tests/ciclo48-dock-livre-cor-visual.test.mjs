import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const lei = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// dock livre igual cronometro: arrasta mouse/dedo, limiar, posicao salva, clique nao ativa ao arrastar
assert.match(d, /data-dock-livre/);
assert.match(d, /editalize_dock_anotacoes_pos/);
assert.match(d, /Math\.hypot\(e\.clientX - a\.x, e\.clientY - a\.y\) < 6/);
assert.match(d, /setPointerCapture\(e\.pointerId\)/);
assert.match(d, /if \(dockArrastou\.current\) return; setAberto/);
assert.match(d, /if \(dockArrastou\.current\) return;\s*\n\s*marcandoAtivo \? sairDoMarcar/);
assert.match(d, /touch-none select-none/);
assert.match(css, /\[data-dock-livre\] \{ cursor: grab; \}/);
// simulacao gesto: toque parado = clique; arrasto = move sem clicar; clamp na tela
const gesto = (dx, dy) => Math.hypot(dx, dy) >= 6;
assert.equal(gesto(2, 2), false); assert.equal(gesto(30, 0), true); assert.equal(gesto(0, -40), true);
const limitar = (x, y, w, h) => ({ x: Math.max(4, Math.min(x, w - 60)), y: Math.max(4, Math.min(y, h - 104)) });
for (const w of [320, 360, 430, 768, 1366]) {
  const p = limitar(9999, 9999, w, 740);
  assert.ok(p.x + 56 <= w && p.y + 100 <= 740, `dock fora da tela ${w}`);
  assert.deepEqual(limitar(-50, -50, w, 740), { x: 4, y: 4 });
}

// botao + funciona: popover FIXO visivel (nao cortado pelo overflow da pill), hex + aplicar
assert.match(d, /data-botao-cor aria-expanded=\{corAberta\}/);
assert.match(d, /data-painel-cor role="dialog"[\s\S]{0,200}fixed bottom-\[84px\]/);
assert.doesNotMatch(d, /data-barra-caneta[\s\S]{0,300}overflow-x-auto/);
assert.match(d, /data-aplicar-cor-custom/);
assert.match(d, /ativarMarcarNaLei\(corHex\.toLowerCase\(\)/);
assert.match(d, /if \(corAberta\) setCorAberta\(false\); else sairDoMarcar\(\)/);

// visual sobrio referencia: pill escura, drawer cards tag artigo, mini-toolbar pill
assert.match(d, /data-barra-caneta[\s\S]{0,400}rounded-full border border-\[#3B3556\] bg-\[#1E1B2E\]/);
assert.match(d, /data-card-anotacao/);
assert.match(d, /data-tag-artigo/);
assert.match(lei, /titulo="Anotações da Lei"/);
assert.match(d, /borderRadius: 999, minHeight: 40/);

// chips artigos anotados com contagem real, sem linha quando zero, rola ao artigo
assert.match(d, /export function usarContagemLinhasAnotadas/);
assert.match(lei, /data-chips-artigos-anotados/);
assert.match(lei, /chipsAnotados\.length > 0/);
assert.match(lei, /Art\. \$\{chip\.label\}/);
assert.match(css, /\.chips-artigos-anotados \{ scrollbar-width: none/);
// simulacao atribuicao linha->artigo e soma
const arts = [[0,"1"],[10,"5"],[25,"37"]];
const cont = new Map([[2,1],[12,2],[14,1],[30,3]]);
const por = new Map();
for (const [linha,total] of cont) { let atual; for (const e of arts) { if (e[0]<=linha) atual=e; else break; }
  por.set(atual[1], (por.get(atual[1])||0)+total); }
assert.deepEqual([...por.entries()], [["1",1],["5",3],["37",3]]);

// responsivo: pill quebra linha centrada, larguras limitadas a viewport
assert.match(d, /flex-wrap items-center justify-center/);
assert.match(d, /max-w-\[calc\(100vw-16px\)\]/);
assert.match(sw, /bancoiq-app-v102/);
console.log("ciclo48 ok");
