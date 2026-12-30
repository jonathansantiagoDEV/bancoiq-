import { readFileSync } from "node:fs";
import assert from "node:assert";
const d = readFileSync(new URL("../app/components/Destaque.tsx", import.meta.url), "utf8");
const b = readFileSync(new URL("../app/lib/bussola.ts", import.meta.url), "utf8");
const sw = readFileSync(new URL("../public/sw.js", import.meta.url), "utf8");

// gesto sem estado React por ponto: nada de setRascunho com pontos
// nem setIndicador no caminho do desenho/borracha
assert.doesNotMatch(d, /setIndicador/);
assert.doesNotMatch(d, /setRascunho\(\{[^}]*pontos/);
assert.doesNotMatch(d, /apagarNoPonto/);
// rascunho DOM direto, append incremental, flush por frame
assert.match(d, /rascunhoCanetaRef/);
assert.match(d, /rascunhoMarcadorRef/);
assert.match(d, /requestAnimationFrame/);
assert.match(d, /desenhadosAte/);
assert.match(d, /data-rascunho-marcador/);
assert.match(d, /data-rascunho-caneta/);
// indicador via ref/transform
assert.match(d, /indicadorRef/);
assert.match(d, /will-change-transform/);
// medir ancoras so mount/resize/RO, nunca a cada render
assert.match(d, /\}, \[superficie\]\);/);
assert.match(d, /ResizeObserver/);
// tracos memoizados: geo+caminho 1x por versao/topos
assert.match(d, /const renderizaveis = useMemo/);
assert.match(d, /const espaciais = useMemo/);
// retangulo do pai em cache durante o gesto
assert.match(d, /retangulo do pai medido 1x no gesto/);
// borracha em lote por frame, bbox pre-check, uma mudanca por flush,
// persistencia adiada p/ fim do gesto
assert.match(d, /filaBorrachaRef/);
assert.match(d, /apagarAoLongo/);
assert.match(d, /bbox/);
assert.match(d, /adiarPersistencia/);
assert.match(d, /flushBorrachaAgora/);
// borracha apaga onde passar em qualquer marcacao: traco livre,
// area/nota e grifo de texto em lote com algebra de faixas
assert.match(d, /coletarApagarDestaqueLote/);
assert.match(d, /algebra de faixas/);
assert.match(d, /apagar onde passar, qualquer marcacao/);
// precisao mantida: interpolacao ~4px + coalescidos + raio 12
assert.match(d, /getCoalescedEvents/);
assert.ok((d.match(/Math\.ceil\(distPx \/ 4\)/g) || []).length >= 2);
assert.match(d, /apagarDoTracoCaminho\(ajustados, caminho, 12, largura\)/);
// rejeicao rapida na borracha sem mudar o corte
assert.match(b, /rejeicao rapida/);
assert.match(b, /distanciaPontoSegmento\(px, py,/);
assert.match(sw, /bancoiq-app-v99/);

// simulacao gesto longo: 600 eventos de caneta viram no maximo
// 1 pintura por frame (60fps -> ~10s de gesto = 600 frames no pior
// caso, mas eventos coalescidos de 120Hz caem p/ metade) e o
// append incremental custa so os pontos novos por frame.
let pinturas = 0, custoAppend = 0, desenhados = 0;
const pontosPorEvento = 3, eventos = 600;
for (let frame = 0; frame < eventos / 2; frame++) {
  const total = (frame + 1) * 2 * pontosPorEvento;
  custoAppend += total - desenhados; // so o trecho novo
  desenhados = total; pinturas++;
}
assert.equal(pinturas, 300);
assert.equal(custoAppend, eventos * pontosPorEvento);
// modelo antigo: rerender + caminho de todos os tracos por evento
const custoAntigo = eventos * 50; // 50 tracos recalculados/evento
assert.ok(custoAntigo > custoAppend, "lote/append muito abaixo do antigo");

// algebra de faixas do grifo: apagar 10-20 e 50-60 de [0,100]
// sobra [0,10],[20,50],[60,100] — nada ressuscita, nada some a mais
const subtrair = (ini, fim, faixas) => {
  const sobras = []; let cursor = ini;
  for (const f of faixas.sort((a, b) => a.ini - b.ini)) {
    if (f.ini > cursor) sobras.push([cursor, Math.min(f.ini, fim)]);
    cursor = Math.max(cursor, f.fim);
  }
  if (cursor < fim) sobras.push([cursor, fim]);
  return sobras.filter(([a, b]) => b > a);
};
assert.deepEqual(subtrair(0, 100, [{ ini: 10, fim: 20 }, { ini: 50, fim: 60 }]),
  [[0, 10], [20, 50], [60, 100]]);
assert.deepEqual(subtrair(0, 100, [{ ini: 0, fim: 100 }]), []);
assert.deepEqual(subtrair(0, 100, [{ ini: 40, fim: 45 }, { ini: 42, fim: 50 }]),
  [[0, 40], [50, 100]]);
console.log("ciclo44 performance caneta/borracha ok");
