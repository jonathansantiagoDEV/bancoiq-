// Ciclo 32: painel do cronometro organizado, sem sobreposicao.
import { readFileSync } from "node:fs";
import assert from "node:assert";

const src = readFileSync(new URL("../app/components/CronometroEstudos.tsx", import.meta.url), "utf8");
const painel = src.slice(src.indexOf("Painel do cronômetro (ciclo 32)"),
  src.indexOf("cronômetro grande em tela cheia"));

assert.ok(painel.indexOf('role="tablist"') < painel.indexOf('role="tabpanel"'),
  "abas precisam ficar acima do conteudo");
assert.ok(!painel.includes("Role para ver mais"), "indicador sobreposto voltou");
assert.ok(!src.includes("temMaisAbaixo"), "estado do indicador sobreposto voltou");
assert.match(painel, /aria-controls=\{`cronometro-painel-\$\{v\}`\}/, "aba sem aria-controls");
assert.match(painel, /aria-labelledby=\{`cronometro-aba-\$\{vistaBola\}`\}/, "painel sem aria-labelledby");
assert.ok(!painel.includes("bola-calor"), "corpo do painel voltou a forcar texto branco");
assert.match(src, /grupoAjustes\("Sessão"/, "ajustes sem grupo Sessao");
assert.match(src, /grupoAjustes\("Aparência"/, "ajustes sem grupo Aparencia");
assert.match(src, /grupoAjustes\("Avisos e foco"/, "ajustes sem grupo Avisos e foco");
// Bolinha livre continua com gesto proprio e sem barra de rodape.
assert.match(src, /onPointerDown=\{aoPressionar\}/, "gesto da bolinha sumiu");
assert.match(src, /arraste para mover/, "bolinha livre nao esta anunciada");
console.log("ciclo32 ok");
