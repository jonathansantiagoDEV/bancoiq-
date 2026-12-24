import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const barra = d.slice(d.indexOf("export function BarraComentarios"), d.indexOf("Camada espacial"));
// organizacao: folha inferior largura inteira, abas, rotulo inteiro
for (const t of ["fixed inset-x-2 bottom-[84px]", 'role="tablist"', "grid-cols-4",
  "min-h-[56px]", "Ferramenta ativa", ">Trocar<", ">Sair<"])
  assert.ok(barra.includes(t), `sem ${t}`);
assert.ok(!barra.includes("truncate"), "rotulo/dica nao pode cortar");
assert.ok(!barra.includes("grid-cols-5"), "grade espremida de 5 fora");
assert.ok(!barra.includes("coresComentarios"), "cor sem toque extra escondido");
// escolher recolhe o painel (questao livre), lupa mantem aberto
assert.ok(barra.includes('if (id !== "pesquisar") setAberto(false)'), "escolher recolhe");
// 14 ferramentas + desfazer + cores, nada removido
for (const id of ["destaque","sublinhado","tachado","ondulado","marcador","area",
  "nota","caixa","balao","desenho","apagador","mao","selecionar","pesquisar"])
  assert.ok(barra.includes(`id: "${id}"`), `sumiu ${id}`);
for (const t of ["Desfazer última anotação", "Object.entries(CORES)", "DICAS[ferramenta]",
  "Fechar comentários", "Digite pelo menos 2 letras"])
  assert.ok(barra.includes(t), `sumiu ${t}`);
// cada ferramenta tem caminho de efeito no arquivo
for (const t of ["TIPOS_TEXTO.includes(ferramenta", "ferramenta === \"marcador\"",
  "ferramenta === \"area\"", "ferramenta === \"nota\"", "ferramenta === \"mao\"",
  "ferramenta === \"apagador\"", "pesquisarEDestacar", "a.pontos.length >= 1",
  "scrollIntoView"])
  assert.ok(d.includes(t), `sem efeito ${t}`);
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
assert.ok(css.includes("scroll-margin-top:76px"), "titulo sem corte sob cabecalho");
console.log("s175 ok");
