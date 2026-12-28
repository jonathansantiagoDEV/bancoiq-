// S-293: login Google caia em localhost:3000 no celular do Jon.
// Causa: Supabase ignora redirect_to fora da allowlist e cai no Site URL
// padrao (localhost:3000) — painel, nao codigo. O codigo garante um
// redirect_to canonico unico de producao (uma entrada so na allowlist),
// mantendo dev local na propria origem.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// redirect canonico de producao, nunca origin+pathname fora de localhost
assert.match(page, /https:\/\/bancoiq\.vercel\.app\//, "volta canonica de producao");
assert.doesNotMatch(page, /const volta = window\.location\.origin \+ window\.location\.pathname;/, "sem volta dinamica fora de localhost");
assert.match(page, /localhost/, "dev local mantem a propria origem");
assert.match(page, /auth\/v1\/authorize\?provider=google&redirect_to=/, "authorize com redirect_to");
// sw sobe p/ o aparelho pegar o bundle novo
assert.match(sw, /bancoiq-app-v(80|[8-9]\d|\d{3,})/, "sw v79");
console.log("s293 ok");
