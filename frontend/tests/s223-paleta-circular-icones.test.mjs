// S-223 (Jon 09:41): paleta circular principal + painel so icones.
import { readFileSync } from "node:fs";
import assert from "node:assert";
const s = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
// roda circular reaproveitada: componente unico, usado na barra e no painel
assert.equal((s.match(/function RodaCor\(/g) || []).length, 1);
assert.ok((s.match(/<RodaCor /g) || []).length >= 2, "roda na barra e no painel");
assert.ok(s.includes("data-roda-cor") && s.includes("conic-gradient"));
assert.ok(s.includes("onSoltar={c => { setCorAberta(false); ativarMarcarNaLei(c); }}"));
// hexa secundario: sem abas Preset/Personalizado nem campo grande na frente
assert.ok(!s.includes(">Preset</button>") && !s.includes(">Personalizado</button>"));
assert.ok(!s.includes("Cor da caneta"));
// so icones: sem letras nas ferramentas/acoes do painel
for (const t of ["> Marca-texto</button>", "> Caneta</button>", "> Borracha</button>",
  ">Ir ao trecho</button>", ">Remover</button>", "FILTRAR MARCAÇÕES",
  "Marcar na lei, como no papel", ">Usar</button>", ">Todas</button>"])
  assert.ok(!s.includes(t), `letra sobrou: ${t}`);
for (const t of ['title="Marca-texto"', 'title="Caneta"', 'title="Borracha"',
  'title="Ir ao trecho"', 'aria-label="Paleta circular de cores"'])
  assert.ok(s.includes(t), `icone sem tooltip/aria: ${t}`);
// nada removido / sem regressao
for (const t of ["data-borracha-na-lei", "data-desfazer-cabecalho",
  "data-icone-marcacoes", "data-botao-anotacoes-arrastavel", "palhetaFiltro"])
  assert.ok(s.includes(t), `sumiu: ${t}`);
console.log("s223 ok");
// borracha digital precisa + dica/legenda
assert.ok(s.includes("faixaApagadaNoMark") && s.includes("apagarDestaqueNoPonto(e.clientX, e.clientY)"));
assert.ok(!s.includes("aplicarMudanca([], cobrindo.map"));
assert.ok(s.includes("data-icone-legenda") && s.includes("LEGENDA_MARCACAO") && s.includes("ComDica"));
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");
assert.ok(b.includes("interpola o") && b.includes("passos"));
console.log("s223 borracha+dica ok");
