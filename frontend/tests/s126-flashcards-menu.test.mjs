import { readFileSync } from "node:fs";
import assert from "node:assert";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const lei = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
// Flashcards é o rótulo do menu (sidebar + Mais celular usam navItems/shortLabel)
assert.match(page, /flashcards:"Flashcards"/);
assert.match(page, /\["flashcards","Flashcards",NotebookTabs\]/);
assert.doesNotMatch(page, /"Cartões de revisão"/);
// Badge de vencidos da agenda real dos cards, por dono
assert.match(page, /flashcardsVencidos/);
assert.match(page, /bancoiq_flash_agenda_\$\{donoOffline\}/);
assert.match(page, /bancoiq_flash_manuais_\$\{donoOffline\}/);
assert.match(page, /id==="flashcards" && flashcardsVencidos>0/);
// Texto verdadeiro na Lei seca (decisão 21:28: salva no banco com selo)
assert.doesNotMatch(lei, /não entra no acervo nem no seu progresso oficial/);
assert.match(lei, /salva no seu banco marcada como gerada/);
assert.match(lei, /fora da estatística de oficiais/);
// Cache novo força atualização
assert.match(sw, /bancoiq-app-v(49|[5-9]\d|\d{3,})/); // >= v49 (S-222: pin exato defasava a cada bump)
console.log("S-126 OK");
