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
  "bancoiq_estado_meta", "bancoiq_destaques", "bancoiq_cronometro_estudos", "bancoiq_cronometro_pos"];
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
]);

type Item = { valor: unknown; atualizadoEm: number };
type Meta = Record<string, { hash: string; atualizadoEm: number }>;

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
      if (COM_DONO.has(base) || base === "bancoiq_topicos_custom") {
        if (k !== local(base, dono)) continue;
      }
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

let sincronizando = false;
/* Uma rodada: puxa o servidor (mais recente vence), aplica no
   aparelho e sobe o que mudou aqui. Devolve as chaves aplicadas. */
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
    const meta = lerMeta(dono);
    const falhouAplicar = new Set<string>();
    const locais = coletar(dono);
    /* 1) Servidor mais recente (ou primeira vez neste aparelho, com
       dado no servidor) vence e é aplicado aqui. */
    for (const [base, item] of Object.entries(servidor)) {
      if (!canonica(base)) continue;
      const bruto = serializar(item.valor);
      const m = meta[base];
      const localBruto = locais[base];
      if (localBruto === bruto) {
        meta[base] = { hash: hash(bruto), atualizadoEm: Math.max(m?.atualizadoEm || 0, item.atualizadoEm || 0) };
        continue;
      }
      if (!m || (item.atualizadoEm || 0) > m.atualizadoEm) {
        try {
          if (base === "bancoiq_rolagem") {
            const mapa = parse(bruto) as Record<string, string>;
            Object.entries(mapa || {}).forEach(([k, v]) => sessionStorage.setItem(k, String(v)));
          } else {
            localStorage.setItem(local(base, dono), bruto);
          }
          /* Só marca aplicada se gravou de verdade: falha de quota
             marcando meta fazia o valor local velho subir depois e
             sobrescrever o servidor (F-G03). */
          meta[base] = { hash: hash(bruto), atualizadoEm: item.atualizadoEm || 0 };
          aplicadas.push(base);
        } catch { falhouAplicar.add(base); }
      }
    }
    /* 2) O que mudou neste aparelho desde a última rodada sobe com
       carimbo novo. Primeira vez sem servidor: sobe como está
       (é o dado do PC do John entrando na conta). */
    const subir: Record<string, Item> = {};
    const metaSubida: Meta = {};
    const agora = Date.now();
    for (const [base, bruto] of Object.entries(locais)) {
      const m = meta[base];
      if (m && m.hash === hash(bruto)) continue;
      if (aplicadas.includes(base) || falhouAplicar.has(base)) continue;
      const quando = m ? agora : Math.max(agora, (servidor[base]?.atualizadoEm || 0) + 1);
      subir[base] = { valor: parse(bruto), atualizadoEm: quando };
      metaSubida[base] = { hash: hash(bruto), atualizadoEm: quando };
    }
    if (Object.keys(subir).length) {
      /* Meta de subida só depois do PUT confirmado: marcar antes
         fazia a alteração nunca ser reenviada se o PUT falhasse
         (hash já coincidia com a meta) — perda silenciosa (F-G01). */
      const rPut = await fetch(`${api}/estado`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...cab },
        body: JSON.stringify({ itens: subir }),
      }).catch(() => null);
      if (rPut?.ok) Object.assign(meta, metaSubida);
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
