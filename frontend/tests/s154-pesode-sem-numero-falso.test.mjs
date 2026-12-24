import { readFileSync } from "node:fs";
import assert from "node:assert";
const tn = readFileSync(new URL("../app/components/TelasNovas.tsx", import.meta.url), "utf8");
// Erro do /cockpit/topicos chega ao Planejamento (nao "conferindo" eterno)
assert.match(tn, /<Planejamento \{...p\} dias=\{dias\}\s*\n?\s*topicosErro=\{topicosErro\}/);
assert.match(tn, /function Planejamento\(p:Props & \{dias:number;disciplinasCockpit:any\[\]\|null;topicosErro:boolean\}\)/);
// Sem resposta do cockpit: minutos pelo peso desconhecido (null),
// principal 75 do cronograma mantido; sem fallback do acervo local
assert.match(tn, /minutos:number\|null/);
assert.match(tn, /p\.disciplinasCockpit===null\s*\n?\s*\? \(nomeBloco\(d\)===nomeBloco\(disciplinaHoje\) \? 75 : null\)/);
assert.doesNotMatch(tn, /subject cru do acervo local so como/);
assert.doesNotMatch(tn, /p\.questions\.filter\(q=>disciplinaEditalDpe\(q\.subject\)/);
// Com resposta, disciplina ausente da lista = 0 na mesma fonte
assert.match(tn, /questoes = doCockpit \? contagemOk\(doCockpit\.questoes\) : 0/);
// Erro dito como erro; total da volta so com minutos conhecidos
assert.match(tn, /Não consegui conferir as questões do banco agora/);
assert.match(tn, /tempo da volta conferindo/);
console.log("S-154 OK");
