import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const alt = readFileSync(new URL("../app/components/Alternativas.tsx", import.meta.url), "utf8");
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
// organização referência mobile
for (const c of ["questao-topo-ref","questao-cartao-ref","questao-selos-ref","questao-feedback-ref","questao-nav-ref","questao-proxima-ref"])
  assert.ok(page.includes(c), `page sem ${c}`);
assert.ok(alt.includes("alternativas-ref") && alt.includes("confirmar-ref"), "alternativas/confirmar sem ref");
assert.ok(alt.includes("rounded-full"), "letra em circulo");
// nada removido
for (const t of ["Voltar","Anterior","Refazer questão","Ver comentário","Ocultar comentário","Pular questão","Próxima questão","Finalizar sessão","PainelDestaques","CapturaQuestao","DicaAtalhos","BarraComentarios","LeituraQuestao","BotaoConfirmar","Registrado no histórico"])
  assert.ok(page.includes(t), `sumiu ${t}`);
for (const t of ["tesoura-alternativa","Confirmar resposta","Grifo não responde"])
  assert.ok(alt.includes(t), `sumiu ${t}`);
// css mobile escopado
assert.ok(css.includes("@media(max-width:640px)") && css.includes(".questao-proxima-ref"), "css mobile");
assert.ok(css.includes("position:sticky"), "botao principal fixo embaixo");
assert.ok(!/assinatura-pro|assinatura PRO/i.test(page+css), "sem paywall copiado");
console.log("s166 ok");
