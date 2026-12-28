"use client";
import { useState } from "react";
import { mensagemErro } from "../lib/erroApi";
import { chaveLocalDaConta } from "../lib/estadoConta";
import { apagarOfflineDoDono } from "../lib/offline";
import { Download, ShieldCheck, Trash2 } from "lucide-react";

/* LGPD (item 4): painel "Seus dados" da conta + textos legais.
   Termos/Privacidade também vivem em /termos e /privacidade,
   acessíveis sem cadastro (links no rodapé da landing e no login). */

export function LinksLegais({ className = "" }: { className?: string }) {
  return (
    <span className={className}>
      <a href="/termos" target="_blank" rel="noreferrer"
         className="inline-flex min-h-[44px] items-center font-semibold underline-offset-4 hover:underline">
        Termos de uso
      </a>
      {" · "}
      <a href="/privacidade" target="_blank" rel="noreferrer"
         className="inline-flex min-h-[44px] items-center font-semibold underline-offset-4 hover:underline">
        Privacidade
      </a>
    </span>
  );
}

export function TextoLegal({ tipo }: { tipo: "termos" | "privacidade" }) {
  if (tipo === "termos") {
    return (
      <div className="space-y-3.5 text-sm leading-6 text-slate-700">
        <p><b>Termos de uso do Editalize</b> (versão 1.0, resumo simples).</p>
        <p>O Editalize é uma ferramenta gratuita de estudo para concursos:
          questões, lei seca, revisões, simulados e planejamento para
          qualquer concurso que você configurar. Grátis no acesso atual,
          sem plano e sem cadeado.</p>
        <p>Não promete aprovação nem substitui o edital oficial do seu
          concurso. Confira sempre datas, matérias e regras na fonte
          oficial da banca/órgão.</p>
        <p>Questões oficiais pertencem às respectivas bancas e órgãos e
          são identificadas com selo de origem; gabarito que não consta
          na fonte não é inventado. Questões inéditas são material de
          treino, sem garantia de cair na prova.</p>
        <p>Você é responsável pelo material que importa (não envie
          documento pessoal ou sigiloso) e pela sua senha. Seu progresso,
          anotações e arquivos importados são seus e ficam vinculados à
          sua conta.</p>
        <p>O serviço é oferecido como está, sem garantia de
          disponibilidade. Podemos corrigir erros e melhorar o serviço;
          se algo sair do ar, seu estudo offline neste aparelho continua.</p>
        <p>Você pode exportar seus dados e excluir sua conta a qualquer
          momento em Minha conta → Acesso → Seus dados. Dúvidas:{" "}
          <a className="font-semibold underline-offset-4 hover:underline"
             href="mailto:jonathansantiagodev@gmail.com">
            jonathansantiagodev@gmail.com</a>.</p>
      </div>
    );
  }
  return (
    <div className="space-y-3.5 text-sm leading-6 text-slate-700">
      <p><b>Privacidade do Editalize</b> (resumo simples, LGPD —
        Lei nº 13.709/2018).</p>
      <p><b>O que guardamos:</b> seu e-mail, nome (se informar), foto de
        perfil (se enviar), concurso configurado, progresso (respostas,
        revisões, simulados, sessões), banco pessoal de questões,
        arquivos importados, mapas mentais, marcações/notas e
        preferências — só para o seu estudo funcionar em qualquer
        aparelho. Não vendemos seus dados nem usamos para publicidade.</p>
      <p><b>Visitante:</b> sem conta, o progresso fica vinculado a um
        identificador aleatório deste navegador. Ao criar conta, você
        escolhe se esse progresso entra na conta.</p>
      <p><b>Senha e sessão:</b> sua senha nunca fica guardada de um
        jeito que dê para ler de volta — guardamos só uma versão
        embaralhada dela. A chave que mantém você conectado fica no
        seu aparelho e, no servidor, também só embaralhada. Login com
        Google é confirmado pelo próprio Google; não recebemos sua
        senha do Google.</p>
      <p><b>Importação e IA:</b> trechos do arquivo que você importa podem
        ser lidos por IA só para extrair as questões e comentários.
        Não envie documento pessoal ou sigiloso.</p>
      <p><b>Seus direitos (art. 18 da LGPD):</b> em Minha conta → Acesso
        → Seus dados você baixa uma cópia completa dos dados da sua
        conta em um arquivo e pode excluir a conta com todos os dados
        pessoais dela. A exclusão não apaga o acervo base compartilhado
        nem dados de outras pessoas. Para corrigir nome/foto/concurso,
        use as telas da conta; para qualquer outro pedido, escreva
        para{" "}
        <a className="font-semibold underline-offset-4 hover:underline"
           href="mailto:jonathansantiagodev@gmail.com">
          jonathansantiagodev@gmail.com</a>.</p>
      <p><b>Retenção:</b> os dados ficam enquanto a conta existir.
        Excluída a conta, os dados pessoais dela são apagados do banco;
        cópias de segurança do provedor, se existirem, expiram no ciclo
        normal de backup.</p>
    </div>
  );
}

export default function PainelLgpd({
  api, token, email, usuarioId, onContaExcluida,
}: {
  api: string;
  token: string;
  email: string;
  usuarioId: number;
  onContaExcluida: () => void;
}) {
  const [baixando, setBaixando] = useState(false);
  const [abrirExcluir, setAbrirExcluir] = useState(false);
  const [confirmacao, setConfirmacao] = useState("");
  const [senha, setSenha] = useState("");
  const [emailDigitado, setEmailDigitado] = useState("");
  const [excluindo, setExcluindo] = useState(false);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");

  const exportar = async () => {
    if (baixando) return;
    setBaixando(true); setErro(""); setAviso("");
    try {
      const r = await fetch(`${api}/auth/meus-dados`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        throw new Error(mensagemErro(d.detail, "Não consegui gerar o arquivo agora."));
      }
      const blob = await r.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "editalize-meus-dados.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setAviso("Arquivo com seus dados baixado (JSON). Guarde em local seguro: ele tem seu e-mail, progresso e anotações.");
    } catch (e) {
      setErro(e instanceof Error ? e.message
        : "Sem conexão com o servidor agora. Tente de novo em instantes.");
    } finally {
      setBaixando(false);
    }
  };

  const podeExcluir = confirmacao.trim() === "EXCLUIR"
    && (!!senha || emailDigitado.trim().toLowerCase() === email.toLowerCase())
    && !excluindo;

  const excluir = async () => {
    if (!podeExcluir) return;
    setExcluindo(true); setErro(""); setAviso("");
    try {
      const r = await fetch(`${api}/auth/minha-conta/excluir`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          confirmacao: confirmacao.trim(),
          senha,
          email: emailDigitado.trim(),
        }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(mensagemErro(d.detail, "Não consegui excluir agora. Nada foi apagado."));
      // Conta apagada no servidor: limpa a sessão e as chaves locais
      // DESTA conta neste aparelho (outras contas/visitante ficam).
      try {
        /* Só chaves EXATAS desta conta: substring "user:1" apagava
           também "user:10" (outra conta neste aparelho) — F-G07. */
        const apagar: string[] = [];
        for (let i = 0; i < localStorage.length; i++) {
          const k = localStorage.key(i) || "";
          if (chaveLocalDaConta(k, usuarioId)) apagar.push(k);
        }
        apagar.forEach((k) => localStorage.removeItem(k));
        /* Destaques vivem numa chave única com a identidade dentro:
           só apaga se forem desta conta. */
        try {
          const dest = JSON.parse(localStorage.getItem("bancoiq_destaques_v2") || "null");
          if (dest?.identidade === `conta:${usuarioId}`)
            localStorage.removeItem("bancoiq_destaques_v2");
        } catch {}
        localStorage.removeItem("bancoiq_token");
        localStorage.removeItem("bancoiq_usuario");
        localStorage.removeItem("bancoiq_ultima_tela");
      } catch { /* aparelho sem armazenamento: nada a limpar */ }
      /* Pacote/fila offline (IndexedDB) desta conta também sai. */
      await apagarOfflineDoDono(`user:${usuarioId}`).catch(() => {});
      onContaExcluida();
    } catch (e) {
      setErro(e instanceof Error ? e.message
        : "Sem conexão com o servidor agora. Nada foi apagado; tente de novo.");
      setExcluindo(false);
    }
  };

  return (
    <section className="conta-secao rounded-2xl p-4 sm:p-5"
             aria-label="Seus dados (LGPD)">
      <h4 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
        <ShieldCheck size={16} strokeWidth={1.8} /> Seus dados
      </h4>
      <p className="mt-1 text-sm leading-6 text-slate-600">
        Baixe seus dados ou exclua a conta de vez. <LinksLegais />
      </p>
      <button type="button" onClick={exportar} disabled={baixando}
        className="mt-3 inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50">
        <Download size={16} strokeWidth={1.8} />
        {baixando ? "Gerando arquivo…" : "Baixar meus dados (JSON)"}
      </button>
      {aviso && <p role="status" className="mt-3 rounded-xl bg-emerald-50 px-3.5 py-2.5 text-sm font-medium text-emerald-800">{aviso}</p>}
      {erro && <p role="alert" className="mt-3 rounded-xl bg-red-50 px-3.5 py-2.5 text-sm font-medium text-red-800">{erro}</p>}

      <div className="mt-5 border-t border-slate-200 pt-4">
        {!abrirExcluir ? (
          <button type="button" onClick={() => setAbrirExcluir(true)}
            className="inline-flex min-h-[44px] items-center gap-1.5 text-sm font-semibold text-red-700 underline-offset-4 hover:underline">
            <Trash2 size={16} strokeWidth={1.8} /> Excluir minha conta
          </button>
        ) : (
          <div className="space-y-3">
            <p className="text-sm leading-6 text-slate-700">
              <b>Isso é irreversível.</b> Apaga sua conta e só os dados
              dela: progresso, banco pessoal, arquivos importados,
              mapas, marcações e preferências. O acervo base
              compartilhado e as outras contas não são tocados.
              Se quiser guardar uma cópia, baixe seus dados antes.
            </p>
            <label className="block text-sm font-medium text-slate-700">
              Digite EXCLUIR para confirmar
              <input type="text" value={confirmacao}
                onChange={(e) => setConfirmacao(e.target.value)}
                autoComplete="off" autoCapitalize="characters"
                placeholder="EXCLUIR"
                className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" />
            </label>
            <p className="text-sm leading-6 text-slate-600">
              Tem senha? Use ela — mesmo se também entra com o Google.
              Só usa o e-mail quem entra com o Google e nunca criou senha.
            </p>
            <label className="block text-sm font-medium text-slate-700">
              Sua senha atual
              <input type="password" value={senha}
                onChange={(e) => setSenha(e.target.value)}
                autoComplete="current-password"
                placeholder="Sua senha"
                className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" />
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Só Google, sem senha? Digite o e-mail da conta
              <input type="email" value={emailDigitado}
                onChange={(e) => setEmailDigitado(e.target.value)}
                autoComplete="email" inputMode="email"
                placeholder="voce@exemplo.com"
                className="mt-1.5 block min-h-[44px] w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm" />
            </label>
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={excluir} disabled={!podeExcluir}
                className="inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-red-700 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-800 disabled:opacity-40">
                <Trash2 size={16} strokeWidth={1.8} />
                {excluindo ? "Excluindo…" : "Excluir conta para sempre"}
              </button>
              <button type="button"
                onClick={() => { setAbrirExcluir(false); setConfirmacao(""); setSenha(""); setEmailDigitado(""); setErro(""); }}
                className="inline-flex min-h-[44px] items-center rounded-xl border border-slate-300 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50">
                Cancelar
              </button>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
