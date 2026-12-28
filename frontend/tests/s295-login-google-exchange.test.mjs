// S-295: retorno Google com "Unable to exchange external code%3A 4%2F0A..."
// (print do Jon 13:46). Supabase nao trocou o codigo do Google (Client
// Secret/ID do provider divergente do Google Cloud, manual dele). Codigo:
// mensagem vinha duplamente codificada e expunha pedaco do codigo.
import { readFileSync } from "node:fs";
import assert from "node:assert";

const page = readFileSync(new URL("../app/page.tsx", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");
const doc = readFileSync(new URL("../../SUPABASE-GOOGLE.md", import.meta.url), "utf8");
const retorno = page.slice(page.indexOf("// Retorno do Google"), page.indexOf("const vincularGoogle"));

// 1) Decodifica com seguranca (sem quebrar em % invalido) antes de mostrar.
assert.ok(retorno.includes("decodeURIComponent"), "erro de retorno precisa decodificar %3A/%2F");
assert.ok(retorno.includes("catch"), "decode precisa ser seguro (try/catch)");

// 2) Erro conhecido vira texto pt-BR acionavel, sem pedaco do codigo.
assert.ok(retorno.includes("Unable to exchange external code"), "precisa reconhecer o erro de troca de codigo");
assert.ok(retorno.includes("Client ID") && retorno.includes("Client Secret"),
  "mensagem precisa apontar conferir Client ID/Secret");

// 3) Simulacao: hash duplamente codificado como no print.
function limpar(desc) {
  let d = desc.replace(/\+/g, " ").trim();
  for (let i = 0; i < 2; i++) { try { const n = decodeURIComponent(d); if (n === d) break; d = n; } catch { break; } }
  return d;
}
const params = new URLSearchParams("error=server_error&error_description=Unable+to+exchange+external+code%253A+4%252F0Axxx");
assert.equal(limpar(params.get("error_description")), "Unable to exchange external code: 4/0Axxx");
assert.equal(limpar("100% pronto"), "100% pronto", "% invalido nao quebra");

// 4) Sintoma documentado + cache sobe.
assert.ok(doc.includes("Unable to exchange external code"), "SUPABASE-GOOGLE.md precisa do sintoma");
assert.ok(/bancoiq-app-v(80|[8-9]\d|\d{3,})/.test(sw), "sw precisa subir para v80");

console.log("s295 ok");
