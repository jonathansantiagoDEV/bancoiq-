import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const lgpd = readFileSync(new URL("../app/components/Lgpd.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// botao encurtar/expandir menu lateral: alvo 44px (era 36 vencendo o h-11)
assert.match(css, /\.sidebar-app>div:first-child>button:last-child\{\s*width:44px;height:44px;min-width:44px;min-height:44px/);
// botao do cartao concurso no Perfil: 44px
assert.match(css, /\.perfil-concurso-botao\{[^}]*min-height:44px/);
// excluir conta: senha x e-mail so-Google claro, campo de senha visivel
assert.ok(lgpd.includes("Tem senha? Use ela"), "guia senha x e-mail");
assert.ok(lgpd.includes('type="password"'), "campo de senha visivel");
assert.ok(lgpd.includes("Só Google, sem senha?"), "rotulo e-mail curto");
assert.match(sw, /bancoiq-app-v(81|[8-9]\d|\d{3,})/);
console.log("ciclo34 ok");
