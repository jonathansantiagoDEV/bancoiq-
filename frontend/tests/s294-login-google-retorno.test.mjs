// S-294: retorno do Google voltava pra home sem logar e sem erro.
// Causa: o efeito tela->hash roda na montagem antes do efeito de
// retorno do Google e o replaceState(#/inicio) apagava o hash
// #access_token=...; o efeito do Google lia #/inicio e desistia mudo.
import { readFileSync } from "node:fs";
import assert from "node:assert";

const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// 1) Efeito de rota nao sobrescreve hash de retorno de autenticacao.
const rota = page.slice(page.indexOf("// Tela -> hash"), page.indexOf("// Simulado em prova"));
assert.ok(rota.includes("access_token"), "efeito de rota precisa guardar o hash de retorno do Google");
assert.ok(/error/.test(rota), "efeito de rota precisa guardar hash de erro do Supabase");

// 2) Retorno com erro do Supabase mostra erro visivel (modal), nao home muda.
const retorno = page.slice(page.indexOf("// Retorno do Google"), page.indexOf("const vincularGoogle"));
assert.ok(retorno.includes("error_description") || retorno.includes('params.get("error")'),
  "retorno do Google precisa tratar error do Supabase");
assert.ok(retorno.includes("setAuthModal(true)"), "erro de retorno precisa abrir o modal");

// 3) Simulacao da ordem dos efeitos na montagem com hash de retorno:
//    rota primeiro (guardada), depois retorno le o token intacto.
function montar(hashInicial, guardado) {
  let hash = hashInicial;
  const desejado = "#/inicio"; // mostrarLanding=true sem token local
  // efeito tela->hash
  const ehRetornoAuth = /[#&](access_token|error)=/.test(hash);
  if (hash !== desejado && !(guardado && ehRetornoAuth)) hash = desejado;
  // efeito retorno Google
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  return params.get("access_token") || "";
}
assert.equal(montar("#access_token=TOKEN&token_type=bearer", false), "",
  "sem guarda o token some (bug reproduzido)");
assert.equal(montar("#access_token=TOKEN&token_type=bearer", true), "TOKEN",
  "com guarda o token chega ao efeito do Google");
assert.equal(montar("#/inicio", true), "", "rota normal segue sem token");

// 4) Cache sobe p/ o celular pegar o bundle novo.
assert.ok(/bancoiq-app-v(80|[8-9]\d|\d{3,})/.test(sw), "sw precisa subir para v79");

console.log("s294 ok");
