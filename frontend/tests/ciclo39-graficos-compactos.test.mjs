import assert from 'node:assert'; import fs from 'node:fs';
const pie=fs.readFileSync(new URL('../app/components/Pie.tsx',import.meta.url),'utf8');
const rosca=fs.readFileSync(new URL('../app/components/Rosca3D.tsx',import.meta.url),'utf8');
const col=fs.readFileSync(new URL('../app/components/Grafico3D.tsx',import.meta.url),'utf8');
assert.match(rosca,/height: 168, maxWidth: 240/); assert.doesNotMatch(rosca,/height: 236/);
assert.match(pie,/height: 156/); assert.match(pie,/Arraste para girar</); assert.match(pie,/text-\[12px\] font-bold/);
assert.match(col,/alturaGrafico = 128/); assert.match(col,/fillOpacity="0\.9"/);
console.log('ciclo39 ok');
