// Lote Bussola S-109..S-112: logica pura + fiacao nas telas.
import assert from "node:assert";
import { readFileSync, existsSync } from "node:fs";
const raiz = new URL("../", import.meta.url).pathname;
const ler = (p) => readFileSync(raiz + p, "utf8");
let n = 0; const ok = (c, m) => { assert.ok(c, m); n++; };

// compila a lib pura com o tsc do projeto p/ testar de verdade
import { execSync } from "node:child_process";
execSync("npx tsc app/lib/bussola.ts --module nodenext --target es2022 --outDir /tmp/bussola-test --skipLibCheck", { cwd: raiz, stdio: "pipe" });
const B = await import("/tmp/bussola-test/bussola.js");

// S-109 atalhos A-E / certo-errado / proxima (marcar nunca confirma)
ok(B.teclaParaAlternativa("b", ["A","B","C","D","E"], {}) === "B", "B marca B");
ok(B.teclaParaAlternativa("E", ["A","B"], {A:"Certo",B:"Errado"}) === "B", "E = Errado");
ok(B.teclaParaAlternativa("c", ["A","B"], {A:"Certo",B:"Errado"}) === "A", "C = Certo");
ok(B.teclaParaAlternativa("v", ["C","E"], {C:"Certo",E:"Errado"}) === "C", "V = Certo (letra C)");
ok(B.teclaParaAlternativa("f", ["C","E"], {C:"Certo",E:"Errado"}) === "E", "F = Errado (letra E)");
ok(B.teclaParaAlternativa("z", ["A","B"], {}) === null, "tecla fora nao marca");
ok(B.acaoTecla("Enter", {podeConfirmar:true, podeProxima:false}) === "confirmar", "Enter confirma marcada");
ok(B.acaoTecla("Enter", {podeConfirmar:false, podeProxima:true}) === "proxima", "Enter avanca no gabarito");
ok(B.acaoTecla("ArrowRight", {podeConfirmar:true, podeProxima:true}) === "proxima", "seta direita proxima");
ok(B.acaoTecla("ArrowLeft", {podeConfirmar:false, podeProxima:true}) === "anterior", "seta esquerda anterior");
ok(B.acaoTecla("a", {podeConfirmar:true, podeProxima:true}) === null, "letra nao e acao");

// S-110 marca-texto segue a linha + borracha rabiscando
ok(B.snapLinha(103, [{top:90,bottom:114},{top:120,bottom:144}], 20) === 102, "snap p/ centro da linha");
ok(B.snapLinha(200, [{top:90,bottom:114}], 20) === 200, "longe da linha nao gruda");
ok(B.tracoAtingido([[0,100],[50,100],[100,100]], {x:50,y:108}, 14, 800) === true, "borracha sobre o traco apaga");
ok(B.tracoAtingido([[0,100],[50,100]], {x:50,y:160}, 14, 800) === false, "borracha longe nao apaga");

// S-109 borrao arrastavel preso na caixa
const c = B.clampBorrao({x:999,y:-50}, {w:300,h:200}, {w:180,h:90});
ok(c.x === 120 && c.y === 0, "borrao nao sai da caixa do gabarito");

// S-111 captura com tracos -> svg/flashcard/caderno sem inventar gabarito
const svg = B.montarCapturaSvg({ titulo:"Adm <b>", enunciado:"Enunciado & teste", alternativas:[{letra:"A",texto:"um"}], tracos:[{pontos:[[0,10],[50,20]],cor:"#a855f7",espessura:3}], notas:["minha nota"], altura:400 });
ok(svg.includes("&lt;b&gt;") && svg.includes("&amp;") && svg.includes("<path"), "svg escapa texto e leva o traco");
const card = B.montarCardCaptura({ questaoId:42, disciplina:"Adm", enunciado:"E?", alternativas:[{letra:"A",texto:"um"}], gabarito:"A", gabaritoTexto:"um", comentario:"porque sim", notas:["raciocinio"], nTracos:2 });
ok(card.id === "captura-q42" && card.frente.includes("E?") && card.verso.includes("Gabarito: A") && card.verso.includes("raciocinio"), "flashcard da captura");
const semGab = B.montarCardCaptura({ questaoId:7, disciplina:"Adm", enunciado:"E?", alternativas:[], gabarito:null, gabaritoTexto:"", comentario:"", notas:[], nTracos:0 });
ok(semGab.verso.includes("sem gabarito"), "sem gabarito nao inventa letra");

// S-112 chave do PDF importado estavel por arquivo
ok(B.chavePdf("prova.pdf", 1234, 99) === B.chavePdf("prova.pdf", 1234, 99), "mesmo PDF mesma superficie");
ok(B.chavePdf("prova.pdf", 1234, 99) !== B.chavePdf("outra.pdf", 1234, 99), "PDF diferente superficie diferente");

// fiacao: estadoConta allowlist por dono, telas ligadas, sem video
const ec = ler("app/lib/estadoConta.ts");
ok(ec.includes('"bancoiq_borrao_gabarito"') && ec.includes('"bancoiq_capturas_questao"'), "borrao/capturas na allowlist COM_DONO");
const dest = ler("app/components/Destaque.tsx");
ok(dest.includes('"marcador"') && dest.includes("snapLinha") && dest.includes("tracoAtingido"), "marca-texto linha + borracha arrasto no Destaque");
ok(dest.includes("export function capturarSuperficie"), "captura exporta tracos/notas da superficie");
const page = ler("app/page.tsx");
ok(page.includes("useAtalhosQuestao") && page.includes("BorraoGabarito") && page.includes("CapturaQuestao"), "resolver ligado");
ok(ler("app/components/Simulado.tsx").includes("AtalhosQuestao"), "simulado com atalhos");
ok(ler("app/components/LeiSeca.tsx").includes("RiscarPdf"), "lei seca com riscar PDF");
ok(ler("app/components/ErrorBoard.tsx").includes("bancoiq_capturas_questao"), "caderno mostra capturas");
ok(existsSync(raiz + "app/components/BussolaQuestao.tsx"), "componente bussola existe");
console.log(`lote-bussola: ${n} verificacoes OK`);
