import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const lei = readFileSync(new URL("../app/components/LeiSeca.tsx", import.meta.url), "utf8");
const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// modos estritos: leitura/selecao mini-toolbar 40px semantica nota/copiar/remover-existente
assert.match(d, /data-mini-toolbar/);
assert.match(d, /minHeight: 40/);
assert.match(d, /PALETA_SEMANTICA = \["amarelo", "verde", "azul", "vermelho", "roxo", "laranja"\]/);
for (const nome of ["Amarelo · geral", "Verde · prazo/requisito", "Azul · conceito",
  "Vermelho · exceção/atenção", "Roxo · jurisprudência"])
  assert.ok(d.includes(nome), `cor semantica sumiu: ${nome}`);
assert.match(d, /title="Copiar trecho"/);
assert.match(d, /navigator\.clipboard\?\.writeText/);
assert.match(d, /\{b\.grupoExistente && <button type="button" title="Remover marcação"/);
// ancora DOM linha+offset+contexto preservada (nao desalinha resize/fonte)
assert.match(lei, /<TextoDestaque scope=\{`lei:\$\{law\.key\}:\$\{i\}`\}/);
assert.match(d, /posicaoEfetiva/);
assert.match(d, /antes: info\.text\.slice/);

// caneta explicita: dock ativa, barra fina P/M/G undo/redo Concluir, user-select none
assert.match(d, /data-dock-anotacoes/);
assert.match(d, /data-dock-caneta/);
assert.match(d, /data-barra-caneta role="toolbar"/);
assert.match(d, /\[\["P", 2\], \["M", 3\.5\], \["G", 6\]\]/);
assert.match(d, /data-chip-refazer/);
assert.match(d, /function refazer\(\)/);
assert.match(d, /e\.key\.toLowerCase\(\) === "y"/);
assert.match(d, /data-barra-concluir/);
assert.match(d, />\s*Concluir<\/button>/);
assert.match(d, /modo-caneta-lei/);
assert.match(css, /html\.modo-caneta-lei \.lei-leitura \{ user-select: none/);
assert.match(d, /userSelect: captura \? "none"/);

// limpeza: sem card grande, sem banner texto longo, sem roda na principal
assert.doesNotMatch(d, /data-marcar-na-lei/);
assert.doesNotMatch(d, /data-chip-marcando/);
assert.doesNotMatch(d, /arraste sobre o traço para apagar/);
assert.doesNotMatch(d, /escreva sobre a lei/);
assert.doesNotMatch(d, /Paleta completa: tocar numa cor/);
assert.doesNotMatch(lei, /BarraComentarios emFaixa/);
// roda so atras do + discreto (mini-toolbar e barra caneta)
assert.equal((d.match(/function RodaCor\(/g) || []).length, 1);
assert.match(d, /title="Cor personalizada"/);

// drawer lateral: lista, ir ao trecho suave, editar nota, excluir
assert.match(d, /data-drawer-anotacoes/);
assert.match(d, /w-\[min\(360px,92vw\)\]/);
assert.match(d, /data-lista-marcacoes/);
assert.match(d, /title="Ir ao trecho"/);
assert.match(d, /salvarNotaGrupo\(x\.grupo/);
assert.match(d, /removerGrupo\(x\.grupo\)/);
assert.match(lei, /scrollTo\(\{ top: 0, behavior: "smooth" \}\)|rolarAteLinha/);

// borracha previsivel: raio no cursor + preview tracejado hover
assert.match(d, /data-preview-borracha/);
assert.match(d, /outline = "2px dashed #db2777"/);
assert.match(d, /r='12' fill='rgba\(236,72,153,\.14\)'/);

// fluidez/persistencia intactas
assert.match(d, /data-rascunho-canvas/);
assert.match(d, /desenharRascunho\(\); \/\/ sincrono/);
assert.match(d, /data-grupo-marcador opacity=\{0\.38\}/);
assert.match(d, /apagarDoTracoCaminho/);
assert.match(d, /identidadeAtual/);
assert.match(sw, /bancoiq-app-v104/);
console.log("ciclo47 anotacoes minimalista ok");
