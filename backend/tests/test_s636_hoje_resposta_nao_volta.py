# S-636 (John 2026-12-30): Estudei/Nao/Parcial conclui a pergunta
# daquele dia para sempre; Sim soma progresso, Nao/Parcial reagenda
# a materia para outro dia sem reapresentar a pergunta antiga.
# Estado sintetico, nunca login real.
import json, subprocess, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
JS = r"""
globalThis.localStorage = { _m:{}, getItem(k){return k in this._m?this._m[k]:null},
  setItem(k,v){this._m[k]=String(v)}, removeItem(k){delete this._m[k]} };
const cron = await import(process.argv[1] + '/frontend/app/lib/cronograma.ts');
const estado = await import(process.argv[1] + '/frontend/app/lib/estadoConta.ts');
const dono = 'user:teste';
const dias = cron.CRONOGRAMA.map(r=>r.data);
const passado = dias.filter(d=>d<'2026-12-30');
const out = {};
const setEstado = (feitos, parciais) => {
  localStorage._m = {};
  localStorage.setItem(`bancoiq_cronograma_feitos_${dono}`, JSON.stringify(feitos));
  localStorage.setItem(`bancoiq_cronograma_parciais_${dono}`, JSON.stringify(parciais));
};
// 1) Nao antigo respondido: nao volta como pendencia, reagenda futuro
setEstado(passado.filter(d=>d!=='2026-12-15'),
  [{data:'2026-12-15', naoEstudou:true, registradoEm:Date.parse('2026-12-15T12:00:00'), voltaApos:'2026-12-31'}]);
out.nao_pendencia = cron.pendenciaCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.respondidosCronograma(dono))?.data ?? null;
out.nao_reagendado = cron.reagendamentoCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.registrosRespostaCronograma(dono));
out.nao_progresso = cron.concluidosEfetivosCronograma(dono).includes('2026-12-15');
// 2) Parcial antigo (legado marcava feito): pergunta nao volta,
//    nao conta como estudado, reagenda
setEstado(passado,
  [{data:'2026-12-16', parcial:true, registradoEm:Date.parse('2026-12-16T12:00:00'), voltaApos:'2026-12-31', blocosFeitos:[], minutosRegistrados:40}]);
out.parcial_pendencia = cron.pendenciaCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.respondidosCronograma(dono))?.data ?? null;
out.parcial_progresso = cron.concluidosEfetivosCronograma(dono).includes('2026-12-16');
out.parcial_reagendado = cron.reagendamentoCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.registrosRespostaCronograma(dono));
// 3) Sim: soma progresso, pergunta nao volta
setEstado(passado, [{data:'2026-12-17', estudou:true, registradoEm:Date.parse('2026-12-17T12:00:00')}]);
out.sim_pendencia = cron.pendenciaCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.respondidosCronograma(dono))?.data ?? null;
out.sim_progresso = cron.concluidosEfetivosCronograma(dono).includes('2026-12-17');
// 4) Passado SEM resposta: pendencia uma por vez (a mais antiga)
setEstado(passado.filter(d=>d!=='2026-12-20'&&d!=='2026-12-21'), []);
out.sem_resposta = cron.pendenciaCronograma('2026-12-30',
  cron.concluidosEfetivosCronograma(dono), cron.respondidosCronograma(dono))?.data ?? null;
// 5) Nao hoje: vigente avanca, voltaApos e futuro
out.volta_apos = cron.voltaAposNaoEstudou('2026-12-30', passado, [...passado,'2026-12-30'], '2026-12-30');
out.vigente_apos_nao = cron.diaVigente('2026-12-30', passado, [...passado,'2026-12-30'])?.data ?? null;
// 6) Sync entre aparelhos: uniao nao perde resposta; desfazer
//    (removido mais novo) vence; sim mais novo vence nao antigo
out.merge = estado.mesclarRespostasCronograma(
  [{data:'2026-12-15', naoEstudou:true, registradoEm:100}],
  [{data:'2026-12-16', parcial:true, registradoEm:100}]).map(r=>r.data).sort();
out.merge_desfazer = estado.mesclarRespostasCronograma(
  [{data:'2026-12-15', naoEstudou:true, registradoEm:100}],
  [{data:'2026-12-15', removido:true, registradoEm:200}]);
out.merge_sim = estado.mesclarRespostasCronograma(
  [{data:'2026-12-15', naoEstudou:true, registradoEm:100}],
  [{data:'2026-12-15', estudou:true, registradoEm:200}]);
console.log(JSON.stringify(out));
"""
def run():
    r = subprocess.run(['node','--input-type=module','-e',JS,str(ROOT)],
                       capture_output=True,text=True)
    assert r.returncode==0, r.stderr
    return json.loads(r.stdout)
def test_s636():
    o = run()
    assert o['nao_pendencia'] is None, o
    assert o['nao_progresso'] is False
    assert o['nao_reagendado']['dataOrigem']=='2026-12-15'
    assert o['nao_reagendado']['para']>'2026-12-30'
    assert o['parcial_pendencia'] is None, o
    assert o['parcial_progresso'] is False
    assert o['parcial_reagendado']['dataOrigem']=='2026-12-16'
    assert o['sim_pendencia'] is None and o['sim_progresso'] is True
    assert o['sem_resposta']=='2026-12-20'
    assert o['volta_apos']>'2026-12-30'
    assert o['vigente_apos_nao']=='2026-12-31'
    assert o['merge']==['2026-12-15','2026-12-16']
    assert o['merge_desfazer'][0].get('removido') is True
    assert o['merge_sim'][0].get('estudou') is True
    page = (ROOT/'frontend/app/page.tsx').read_text()
    # Parcial nao marca concluido; Sim registra estudou
    assert 'registrarParcial(cron.data); zerarParaDiaNovo(); sincronizarCronograma(marcarDiaCronograma' not in page
    assert 'registrarSim(cron.data)' in page
if __name__=='__main__':
    test_s636(); print('s636 ok')
