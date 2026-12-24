import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");

// Jon 2026-12-24 10:59: "Cade a opcao da borracha" no modo marcar na lei.
// A borracha (apagador) existia so na BarraComentarios; no painel da lei
// precisa estar visivel ao lado de Marca-texto/Caneta e no chip do modo.
assert.match(d, /data-borracha-na-lei/); // botao Borracha no painel
assert.match(d, /ativarBorrachaNaLei/); // tocar ativa sem precisar de cor
assert.match(d, /definirFerramenta\("apagador"\)/); // ferramenta que apaga ao arrastar
assert.match(d, /Borracha — arraste sobre o traço para apagar/); // chip diz o que apaga
assert.match(d, /data-chip-borracha/); // trocar para borracha sem sair do modo
assert.match(d, /apagarNoPonto/); // arrasto apaga o traco tocado (existente)
console.log("S-163 OK");
