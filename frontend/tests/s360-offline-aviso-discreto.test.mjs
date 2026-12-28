import assert from "node:assert";
import fs from "node:fs";
const page = fs.readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
assert.match(page, /Você está sem internet/, "aviso offline discreto unico");
assert.doesNotMatch(page, /outras cargas com problema|outra carga com problema/, "sem contador de cargas");
assert.match(page, /lerCacheDados<any>\(chaveDados\("stats"\)\)/, "stats hidratam do cache");
assert.doesNotMatch(page, /empty=\{apiStats\?[^}]*"Carregando…"\}/, "sem carregando eterno nas estatisticas");
console.log("s360 ok");
