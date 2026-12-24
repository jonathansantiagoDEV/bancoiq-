import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const barra = d.slice(d.indexOf("export function BarraComentarios"), d.indexOf("Camada espacial"));
// agrupado e compreensivel
for (const t of ['titulo: "Marcar"','titulo: "Escrever"','titulo: "Apagar e buscar"',"curto:"])
  assert.ok(barra.includes(t), `sem ${t}`);
assert.ok(barra.includes("grid-cols-5"), "grade compacta 5");
assert.ok(barra.includes("{curto}"), "rotulo curto visivel");
assert.ok(barra.includes("max-h-[70dvh]"), "painel nao ocupa meia tela sem rolagem");
// nenhuma funcao removida
for (const id of ["mao","selecionar","destaque","sublinhado","tachado","ondulado","nota","caixa","balao","desenho","marcador","area","apagador","pesquisar"])
  assert.ok(barra.includes(`id: "${id}"`), `sumiu ${id}`);
for (const t of ["Desfazer última anotação","Palette","DICAS[ferramenta]","Fechar comentários"])
  assert.ok(barra.includes(t), `sumiu ${t}`);
console.log("s169 ok");
