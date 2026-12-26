// Ciclo 30: quem volta nao ve a landing do servidor piscando.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const layout = readFileSync(new URL("../app/layout.tsx", import.meta.url), "utf8");
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
assert.ok(layout.includes('h.dataset.entradaApp="1"'), "marca pre-pintura sumiu");
assert.ok(layout.includes('rota!=="inicio"'), "landing intencional (#/inicio) nao pode ser escondida");
assert.ok(css.includes('html[data-entrada-app="1"] .landing'), "regra que esconde a landing do servidor sumiu");
assert.ok(page.includes("delete document.documentElement.dataset.entradaApp"), "marca nao sai quando a landing e intencional");
// O script pre-pintura inteiro precisa compilar (regex com barra
// dentro do template ja quebrou tema/sidebar uma vez em emulacao).
const script = layout.match(/const temaScript = `([\s\S]*?)`;/)[1];
new Function(script);
console.log("ciclo30 ok");
