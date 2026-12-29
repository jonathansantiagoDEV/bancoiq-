import { readFileSync } from "node:fs";
import assert from "node:assert";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
assert.ok(page.includes("grid h-5 w-5")); // badge visual pequeno
assert.ok(page.includes("<Camera size={11}/>"));
assert.ok(page.includes("-bottom-3 -right-3 grid h-11 w-11")); // toque 44 no canto
assert.ok(page.includes('aria-label={usuario.foto?"Trocar foto de perfil"'));
console.log("ciclo37 ok");
