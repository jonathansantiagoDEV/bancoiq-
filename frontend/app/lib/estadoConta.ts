/* Sincronização do estado do app pela conta.
   Fez no PC, aparece no celular logado (e vice-versa): mural,
   planejamento, flashcards, objetivos, tópicos personalizados,
   log de sessões, config do cronômetro, tema/aparência, última
   tela/aba, lei aberta e sessão de questões em andamento.
   Visitante continua só neste aparelho.
   O que já tem tabela própria no servidor NÃO passa por aqui:
   questões/respostas, mapas, destaques/anotações, notas, revisão,
   simulado, sessões de estudo, cronograma (união) e o cronômetro
   (estado próprio). Cache e credencial nunca sobem. */

const META = "bancoiq_estado_meta_v1";
const NEGADAS = new Set(["bancoiq_token", "bancoiq_usuario", "bancoiq_aluno", "bancoiq_visitante"]);
const PREFIXOS_NEGADOS = ["bancoiq_lei_cache", "bancoiq_hoje_cache", "bancoiq_residuo",
  "bancoiq_estado_meta", "bancoiq_destaques", "bancoiq_cronometro_estudos", "bancoiq_cronometro_pos",
  /* S-099 (F-G05): cache de catalogo/facetas, marca de reload e a
     recolhida da bolinha sao deste aparelho: nunca sobem nem voltam
     do servidor por cima de outra conta/contexto. */
  "bancoiq_provas_catalogo", "bancoiq_provas_facetas", "bancoiq_estado_reload",
  "bancoiq_cronometro_recolhida"];
/* Bases cuja chave local leva o dono no fim (bancoiq_mural_user:1).
   No servidor a chave é a base; em cada aparelho volta com o dono. */
const COM_DONO = new Set([
  "bancoiq_objetivos", "bancoiq_plano_formato", "bancoiq_plano_feitos",
  "bancoiq_plano_metas", "bancoiq_plano_base", "bancoiq_plano_grade",
  "bancoiq_plano_feitos_nomes", "bancoiq_mural", "bancoiq_flash_manuais",
  "bancoiq_flash_ocultos", "bancoiq_flash_agenda", "bancoiq_vespera_semanas",
  "bancoiq_sessoes_log", "bancoiq_sessoes_resto", "bancoiq_sessoes_credito",
  "bancoiq_sessoes_registro", "bancoiq_timer_config", "bancoiq_timer_disciplina",
  "bancoiq_timer_onde_parei", "bancoiq_proximo_bloco", "bancoiq_concurso",
  "bancoiq_cronograma_feitos", "bancoiq_cronograma_parciais",
  "bancoiq_sessao_questoes", "bancoiq_lei_estado_v1",
  "bancoiq_ultima_tela", "bancoiq_acervo_aba",
  "bancoiq_ia_metricas", "bancoiq_tema", "bancoiq_aparencia",
  "bancoiq_sidebar_recolhida", "bancoiq_lei_zoom",
  "bancoiq_onboarding_depois", "bancoiq_concurso_rascunho",
  /* S-099 (F-G05): ja eram gravadas com dono, mas fora da lista a
     canonica tirava o dono e a copia de outra conta podia subir /
     voltar global sem aparecer para o dono certo. */
  "bancoiq_flash_pendentes", "bancoiq_importar_etiqueta_rascunho",
  "bancoiq_cronometro_alertas", "bancoiq_timer_notificacoes",
  /* Bussola (S-109/S-111): posicao do borrao de gabarito e capturas
     da questao com tracos, por dono — nunca vazam entre contas. */
  "bancoiq_borrao_gabarito", "bancoiq_capturas_questao",
]);
/* S-099 (F-G05): allowlist. So base conhecida sincroniza; chave nova/
   desconhecida com sufixo de dono nao vira global da conta nem
   cache/preferencia de aparelho vaza entre contas. */
const SINCRONIZAVEIS = new Set([...COM_DONO, "bancoiq_topicos_custom", "bancoiq_rolagem"]);
const APAGADO = "apagado";

type Item = { valor: unknown; atualizadoEm: number };
/* vistoEm: ultima rodada em que a chave existia aqui (janela da
   exclusao, S-098). localEm: quando a mudanca local foi detectada,
   no relogio do servidor (idade local, S-097). hash APAGADO =
   tombstone ja aplicado/subido. */
type Meta = Record<string, { hash: string; atualizadoEm: number; vistoEm?: number; localEm?: number }>;

const hash = (s: string) => {
  let h = 5381;
  for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) >>> 0;
  return `${s.length}:${h.toString(36)}`;
};
/* Meta de sincronização POR CONTA: meta global fazia a conta nova
   herdar carimbos da conta anterior neste aparelho. */
const lerMeta = (dono: string): Meta => {
  try { const m = JSON.parse(localStorage.getItem(`${META}_${dono}`) || "null"); return m && typeof m === "object" ? m : {}; }
  catch { return {}; }
};
const salvarMeta = (dono: string, m: Meta) => { try { localStorage.setItem(`${META}_${dono}`, JSON.stringify(m)); } catch {} };

/* Chave local -> chave canônica da conta (sem o dono do aparelho). */
export function canonica(chave: string): string | null {
  if (!chave.startsWith("bancoiq_") || NEGADAS.has(chave)) return null;
  if (PREFIXOS_NEGADOS.some((p) => chave.startsWith(p))) return null;
  let base = chave
    .replace(/_user:\d+$/, "")
    .replace(/_aluno:[A-Za-z0-9_-]+$/, "")
    .replace(/_visitante$/, "");
  if (/^bancoiq_topicos_custom_.+/.test(base)) base = "bancoiq_topicos_custom";
  if (!/^bancoiq_[a-z0-9_]{1,80}$/.test(base)) return null;
  if (!SINCRONIZAVEIS.has(base)) return null;
  return base;
}
/* Chave canônica -> chave local deste aparelho/conta. */
function local(base: string, dono: string): string {
  if (base === "bancoiq_topicos_custom") return `${base}_${dono.replace(/^user:/, "")}`;
  return COM_DONO.has(base) ? `${base}_${dono}` : base;
}
/* Chave local pertence EXATAMENTE a esta conta? (LGPD/exclusão:
   substring "user:1" alcançava "user:10" e apagava outra conta.)
   Formatos por dono: ..._user:<id>, tópicos ..._<id> puro. */
export function chaveLocalDaConta(chave: string, usuarioId: number): boolean {
  return chave.endsWith(`_user:${usuarioId}`)
    || chave === `bancoiq_topicos_custom_${usuarioId}`;
}
/* Dono das preferências neste aparelho (mesma regra do page). */
export function donoLocal(): string {
  try {
    const u = JSON.parse(localStorage.getItem("bancoiq_usuario") || "null");
    return localStorage.getItem("bancoiq_token") && u?.id
      ? `user:${u.id}` : `aluno:${localStorage.getItem("bancoiq_aluno") || "visitante"}`;
  } catch { return "aluno:visitante"; }
}
/* Tema/aparência (inclui módulos ocultos)/sidebar/zoom da Lei seca
   são POR DONO: conta nova neste aparelho não herda a aparência de
   quem usou antes nem sobe isso para a conta dela. A chave antiga
   sem dono só migra para conta que já sincronizou neste aparelho
   (meta existe = era ela quem usava) ou para o visitante do
   aparelho; nunca é apagada. */
export function lerPrefDono(base: string): string | null {
  try {
    const dono = donoLocal();
    const chave = `${base}_${dono}`;
    const v = localStorage.getItem(chave);
    if (v !== null) return v;
    const legado = localStorage.getItem(base);
    if (legado === null) return null;
    if (dono.startsWith("user:") && !localStorage.getItem(`${META}_${dono}`)) return null;
    localStorage.setItem(chave, legado);
    return legado;
  } catch { return null; }
}
export function gravarPrefDono(base: string, valor: string) {
  try { localStorage.setItem(`${base}_${donoLocal()}`, valor); } catch {}
}
const parse = (bruto: string): unknown => {
  try { return JSON.parse(bruto); } catch { return bruto; }
};
const serializar = (valor: unknown): string =>
  typeof valor === "string" ? valor : JSON.stringify(valor);

/* Coleta o estado local sincronizável (canônico -> bruto). */
function coletar(dono: string): Record<string, string> {
  const saida: Record<string, string> = {};
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i) || "";
      const base = canonica(k);
      if (!base) continue;
      /* Só o estado DESTA conta (ou sem dono): resíduo de visitante ou
         de outra conta neste aparelho não entra na conta logada. */
      if (k !== local(base, dono)) continue;
      const v = localStorage.getItem(k);
      if (v !== null && v.length <= 400000) saida[base] = v;
    }
    /* Rolagem por tela vive no sessionStorage: entra como um item só. */
    const rolagem: Record<string, string> = {};
    for (let i = 0; i < sessionStorage.length; i++) {
      const k = sessionStorage.key(i) || "";
      if (k.startsWith("bancoiq_scroll_")) rolagem[k] = sessionStorage.getItem(k) || "";
    }
    if (Object.keys(rolagem).length) saida["bancoiq_rolagem"] = JSON.stringify(rolagem);
  } catch {}
  return saida;
}

/* S-636: respostas do cronograma (Sim/Nao/Parcial) unem por dia
   entre aparelhos — a mais recente por data vence, removido
   (Desfazer) e registro como outro. Uniao nunca perde resposta:
   responder num aparelho nao some porque o outro sincronizou
   uma lista antiga por cima (pergunta voltando). */
export function mesclarRespostasCronograma(a: unknown, b: unknown): any[] {
  const porData = new Map<string, any>();
  for (const lista of [a, b]) {
    if (!Array.isArray(lista)) continue;
    for (const x of lista) {
      if (!x || typeof x.data !== "string") continue;
      const atual = porData.get(x.data);
      const em = typeof x.registradoEm === "number" ? x.registradoEm : 0;
      const emAtual = atual && typeof atual.registradoEm === "number" ? atual.registradoEm : 0;
      if (!atual || em >= emAtual) porData.set(x.data, x);
    }
  }
  return [...porData.values()].sort((x, y) =>
    String(x.data).localeCompare(String(y.data)));
}
function mesclarFeitosCronograma(a: unknown, b: unknown): string[] {
  const datas = new Set<string>();
  for (const lista of [a, b]) if (Array.isArray(lista))
    for (const d of lista) if (typeof d === "string") datas.add(d);
  return [...datas].sort();
}

let sincronizando = false;
/* Copia divergente que perdeu o conflito nao some: fica guardada
   neste aparelho (prefixo residuo nunca sincroniza). */
function guardarResiduo(base: string, dono: string, bruto: string) {
  try { localStorage.setItem(`bancoiq_residuo_sync_${base.replace(/^bancoiq_/, "")}_${dono}`, bruto); } catch {}
}
/* Uma rodada: puxa o servidor, aplica o mais recente de verdade e
   sobe o que mudou aqui. Idade local rastreada na meta e carimbo no
   relogio do servidor (header Date): relogio do aparelho adiantado/
   atrasado nao decide mais quem vence (S-097/F-G02). Exclusao vira
   tombstone (valor null) que sobe e apaga nos outros aparelhos sem
   ressuscitar (S-098/F-G04). Devolve as chaves aplicadas. */
export async function sincronizarEstadoConta(
  api: string, token: string, dono: string,
): Promise<string[]> {
  if (!token || !dono.startsWith("user:") || sincronizando) return [];
  sincronizando = true;
  const aplicadas: string[] = [];
  try {
    const cab = { Authorization: `Bearer ${token}` };
    const r = await fetch(`${api}/estado`, { headers: cab });
    if (!r.ok) return [];
    const servidor: Record<string, Item> = (await r.json().catch(() => null))?.itens || {};
    /* Ancora de relogio: Date do servidor; sem header, aparelho. */
    const dataServidor = Date.parse(r.headers?.get?.("date") || "");
    const agora = Number.isFinite(dataServidor) ? dataServidor : Date.now();
    const meta = lerMeta(dono);
    const falhouAplicar = new Set<string>();
    const locais = coletar(dono);
    /* S-636: cronograma une em vez de vencedor-leva-tudo. */
    const forcados = new Set<string>();
    for (const base of ["bancoiq_cronograma_parciais", "bancoiq_cronograma_feitos"]) {
      const item = servidor[base];
      if (!item || item.valor === null) continue;
      const mesclado = base.endsWith("parciais")
        ? mesclarRespostasCronograma(parse(locais[base] || "[]"), item.valor)
        : mesclarFeitosCronograma(parse(locais[base] || "[]"), item.valor);
      const brutoMesclado = JSON.stringify(mesclado);
      if (brutoMesclado !== locais[base]) {
        try { localStorage.setItem(local(base, dono), brutoMesclado); } catch {}
        locais[base] = brutoMesclado;
        if (!aplicadas.includes(base)) aplicadas.push(base);
      }
      if (brutoMesclado !== serializar(item.valor)) {
        forcados.add(base);
        if (meta[base]) meta[base] = { ...meta[base], hash: "mesclado-s636" };
      }
      (servidor as any)[base + "__carimbo"] = item.atualizadoEm || 0; delete servidor[base];
    }
    /* Idade local: mudanca detectada agora ganha localEm de agora
       (relogio do servidor); sem mudanca, mantem a idade guardada. */
    for (const [base, bruto] of Object.entries(locais)) {
      const m = meta[base];
      if (m && m.hash !== APAGADO && m.hash !== hash(bruto) && !m.localEm) m.localEm = agora;
      if (m) m.vistoEm = agora;
    }
    const subir: Record<string, Item> = {};
    const metaSubida: Meta = {};
    /* 1) Servidor: aplica se for o mais recente de verdade. */
    for (const [base, item] of Object.entries(servidor)) {
      if (!canonica(base) || base === "bancoiq_rolagem" && item.valor === null) continue;
      const m = meta[base];
      const localBruto = locais[base];
      const quandoServidor = item.atualizadoEm || 0;
      if (item.valor === null) {
        /* Tombstone vindo de outro aparelho. */
        if (localBruto === undefined) {
          meta[base] = { hash: APAGADO, atualizadoEm: Math.max(m?.atualizadoEm || 0, quandoServidor), vistoEm: m?.vistoEm };
          continue;
        }
        const mudouAqui = !m || m.hash !== hash(localBruto);
        if (mudouAqui && (m?.localEm || 0) > quandoServidor) continue; // edicao local mais nova vence (sobe na etapa 2)
        try {
          if (mudouAqui) guardarResiduo(base, dono, localBruto);
          localStorage.removeItem(local(base, dono));
          delete locais[base];
          meta[base] = { hash: APAGADO, atualizadoEm: quandoServidor };
          aplicadas.push(base);
        } catch { falhouAplicar.add(base); }
        continue;
      }
      const bruto = serializar(item.valor);
      if (localBruto === bruto) {
        meta[base] = { hash: hash(bruto), atualizadoEm: Math.max(m?.atualizadoEm || 0, quandoServidor), vistoEm: agora };
        continue;
      }
      const mudouAqui = !!m && m.hash !== APAGADO && m.hash !== hash(localBruto || "");
      if (mudouAqui && localBruto !== undefined && (m.localEm || agora) >= quandoServidor) {
        continue; // mudanca local mais nova que o item do servidor: sobe, nao e sobrescrita
      }
      if (!m || quandoServidor > m.atualizadoEm || m.hash === APAGADO) {
        try {
          if (base === "bancoiq_rolagem") {
            const mapa = parse(bruto) as Record<string, string>;
            Object.entries(mapa || {}).forEach(([k, v]) => sessionStorage.setItem(k, String(v)));
          } else {
            /* 1a sync/conflito: copia local divergente fica guardada,
               nunca some silenciosamente (S-097). */
            if (localBruto !== undefined) guardarResiduo(base, dono, localBruto);
            localStorage.setItem(local(base, dono), bruto);
          }
          /* So marca aplicada se gravou de verdade (F-G03). */
          meta[base] = { hash: hash(bruto), atualizadoEm: quandoServidor, vistoEm: agora };
          aplicadas.push(base);
        } catch { falhouAplicar.add(base); }
      }
    }
    /* 2) O que mudou neste aparelho sobe com a idade local real. */
    for (const [base, bruto] of Object.entries(locais)) {
      const m = meta[base];
      if (m && m.hash === hash(bruto)) continue;
      if ((aplicadas.includes(base) && !forcados.has(base)) || falhouAplicar.has(base)) continue;
      const quando = forcados.has(base) ? Math.max(agora, ((servidor as any)[base + "__carimbo"] || 0) + 1) : Math.max(m?.localEm || agora, (servidor[base]?.atualizadoEm || 0) + (m ? 0 : 1));
      subir[base] = { valor: parse(bruto), atualizadoEm: quando };
      metaSubida[base] = { hash: hash(bruto), atualizadoEm: quando, vistoEm: agora };
    }
    /* 3) Exclusao local vira tombstone, so se o servidor nao mudou
       desde a ultima vez que a chave existia aqui; se outro
       aparelho editou depois, a edicao vence e volta (sem perda). */
    for (const [base, m] of Object.entries(meta)) {
      if (base === "bancoiq_rolagem" || m.hash === APAGADO) continue;
      if (locais[base] !== undefined || aplicadas.includes(base) || falhouAplicar.has(base)) continue;
      const item = servidor[base];
      if (!item || item.valor === null) {
        meta[base] = { hash: APAGADO, atualizadoEm: Math.max(m.atualizadoEm, item?.atualizadoEm || 0) };
        continue;
      }
      if ((item.atualizadoEm || 0) > (m.vistoEm || m.atualizadoEm)) continue;
      subir[base] = { valor: null, atualizadoEm: agora };
      metaSubida[base] = { hash: APAGADO, atualizadoEm: agora };
    }
    if (Object.keys(subir).length) {
      /* Meta de subida so depois do PUT confirmado E aceito: PUT
         falho marcando meta fazia a alteracao nunca ser reenviada
         (F-G01); item recusado por ser mais velho tambem nao marca. */
      const rPut = await fetch(`${api}/estado`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...cab },
        body: JSON.stringify({ itens: subir }),
      }).catch(() => null);
      if (rPut?.ok) {
        const final: Record<string, Item> = (await rPut.json().catch(() => null))?.itens || {};
        for (const [base, item] of Object.entries(subir)) {
          const aceito = final[base];
          const confere = aceito && aceito.atualizadoEm >= item.atualizadoEm
            && (item.valor === null ? aceito.valor === null
              : serializar(aceito.valor) === serializar(item.valor));
          if (confere) meta[base] = metaSubida[base];
          else if (aceito && aceito.valor !== null) {
            /* Servidor tinha versao mais nova: adota o carimbo dela
               sem apagar o local; proxima rodada resolve pelo tempo. */
            if (meta[base]) meta[base].localEm = undefined;
          }
        }
      }
    }
    salvarMeta(dono, meta);
    if (aplicadas.length) {
      try {
        window.dispatchEvent(new CustomEvent("bancoiq:estado-sincronizado", { detail: { chaves: aplicadas } }));
        window.dispatchEvent(new Event("bancoiq:sessoes-log"));
      } catch {}
    }
    return aplicadas;
  } catch {
    return [];
  } finally {
    sincronizando = false;
  }
}
