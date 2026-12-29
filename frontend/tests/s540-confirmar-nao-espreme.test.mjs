import { readFileSync } from "node:fs";
import assert from "node:assert";
const src = readFileSync(new URL("../app/components/Alternativas.tsx", import.meta.url), "utf8");
// funcoes preservadas
for (const t of ["Confirmar resposta", "Marque e confirme. Grifo não responde; tesoura elimina.",
  "Só vale ao confirmar.", "AlternativasQuestao", "BotaoConfirmar", "tesoura-alternativa"])
  assert(src.includes(t), `sumiu: ${t}`);
// S-540: botao confirmar sem flex-1 (basis 0 + min-width:0 global espremia)
const ini = src.indexOf("export function BotaoConfirmar");
const bloco = src.slice(ini);
assert(!bloco.includes("min-h-[48px] flex-1"), "BotaoConfirmar voltou a flex-1 (espreme no mobile)");
assert(bloco.includes("w-full shrink-0"), "botao sem w-full shrink-0 no mobile");
assert(bloco.includes("sm:w-auto sm:min-w-[240px]"), "desktop do botao mudou");
console.log("s540 ok");
