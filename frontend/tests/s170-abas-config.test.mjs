import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
assert.ok(page.includes('perfil-abas mt-3 grid grid-cols-5'), "grade 5 abas");
assert.ok(!page.includes('col-span-4 min-h-[44px]'), "Config nao gigante");
for (const t of ["Perfil","Acesso","Dados","Aparência","Config"]) assert.ok(page.includes(`"${t}"`), `sumiu ${t}`);
console.log("s170 ok");
