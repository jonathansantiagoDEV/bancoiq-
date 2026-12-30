import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");

// Jon 2026-12-24 10:51: selecionar a cor no painel da lei tem que
// ativar marcar sobre a lei como numa folha de papel (antes so filtrava).
assert.match(d, /data-barra-caneta/); // ciclo 47: barra fina do modo caneta
assert.match(d, /ativarMarcarNaLei/); // escolher cor ativa o modo
assert.match(d, /superficieAtiva = `\$\{prefixo\}superficie`/); // superficie da lei
assert.match(d, /definirFerramenta\(inst === "marcador" \? "marcador" : "desenho"\)/);
assert.match(d, /data-barra-concluir/); // saida clara visivel
assert.match(d, /sairDoMarcar/);
assert.match(d, /Escape/); // ESC tambem sai
// fora do modo a camada nao captura (rolagem normal): captura so com ferramenta ativa
assert.match(d, /pointerEvents: captura \? "auto" : "none"/);
assert.match(d, /touchAction: captura \? "none" : undefined/);

console.log("S-161 OK");
