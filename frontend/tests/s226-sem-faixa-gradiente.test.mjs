// S-226 (Jon 10:13): faixa gradiente fixa fora de todo o site.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
assert.ok(!css.includes("main.app-shell::after"), "overlay gradiente voltou");
assert.ok(!css.includes("Corte suave no fim da rolagem"));
assert.ok(css.includes(".app-shell"), "layout app-shell sumiu");
console.log("s226 ok");
