import { readFileSync } from "node:fs";
import assert from "node:assert";
const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
// preset legado sem escolha nao vale fora da principal/sem registro
assert.ok(page.includes('usuario.cronograma_pessoal===false && !temCronogramaProprio(`user:${usuario.id}`)'));
assert.ok(page.includes("usuario.cronograma_pessoal===true && Number.isFinite(criado)"));
// Hoje zerado: sem bloco, sem fila, sem distribuicao, com caminho escolher/importar
assert.ok(page.includes("const contaSemEdital = !!usuario && concursoResolvidoPara===usuario.id && !concursoValido(concurso)"));
assert.ok(page.includes("Sua conta está zerada"));
assert.ok(page.includes("Nenhuma matéria vem pronta"));
assert.ok(page.includes("{!contaSemEdital && proximoBloco"));
assert.ok(page.includes("{!contaSemEdital && <TelaHoje"));
assert.ok(page.includes("{!contaSemEdital && !bancoZerado"));
// simulacao da regra de resolucao (troca de conta)
const resolve=(u,registro)=> (u.concurso?.preset==="dpe-pb" && u.cronograma_pessoal===false && !registro) ? null : u.concurso;
assert.equal(resolve({concurso:{preset:"dpe-pb"},cronograma_pessoal:false},false),null); // John zerada
assert.ok(resolve({concurso:{preset:"dpe-pb"},cronograma_pessoal:true},false)); // principal intacta
assert.ok(resolve({concurso:{preset:"dpe-pb"},cronograma_pessoal:false},true)); // dono com registro
assert.ok(resolve({concurso:{materias:["Português"]},cronograma_pessoal:false},false)); // edital escolhido
console.log("ciclo38 ok");
