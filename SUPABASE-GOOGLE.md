# Login com Google (Supabase Auth) — ativar em 4 blocos

O código já está pronto. O banco já é Supabase; falta ligar o provider
Google e preencher 4 variáveis. Conta atual preservada: entrar com o
Google usando o mesmo e-mail cai na mesma conta, com todo o progresso.

## Bloco 1 — Google Cloud
1. console.cloud.google.com → APIs e serviços → Credenciais.
2. Criar credenciais → ID do cliente OAuth → Aplicativo da Web.
3. Em "URIs de redirecionamento autorizados", colar:
   https://SEU-PROJETO.supabase.co/auth/v1/callback
   (trocar SEU-PROJETO pela referência do projeto Supabase)
4. Guardar o Client ID e o Client Secret.

## Bloco 2 — Supabase
1. supabase.com → projeto do BancoIQ → Authentication → Providers → Google.
2. Ativar, colar Client ID e Client Secret, salvar.
3. Authentication → URL Configuration: Site URL = https://bancoiq.vercel.app
   e adicionar https://bancoiq.vercel.app/** em Redirect URLs.

## Bloco 3 — Variáveis
- Render (backend): SUPABASE_URL=https://SEU-PROJETO.supabase.co
  e SUPABASE_ANON_KEY=(chave anon public, em Project Settings → API)
- Vercel (frontend): NEXT_PUBLIC_SUPABASE_URL (mesma URL) e
  NEXT_PUBLIC_SUPABASE_ANON_KEY (mesma chave anon). Redeploy depois.

## Bloco 4 — Testar
Abrir o site → Entrar → "Continuar com o Google" → escolher a conta.
Se o e-mail for o mesmo da conta atual, entra direto no progresso dele.

## Se cair em localhost:3000 depois de escolher a conta Google

Sintoma visto em 2026-12-26 no celular: `ERR_CONNECTION_REFUSED` em
`localhost:3000`. Isso é o Supabase ignorando o `redirect_to` por ele
não estar na allowlist e caindo no Site URL padrão (`localhost:3000`).
Não é o código: o site pede volta para `https://bancoiq.vercel.app/`.

Correção no painel Supabase (projeto do Editalize):
1. Authentication → URL Configuration.
2. **Site URL** = `https://bancoiq.vercel.app`
3. **Redirect URLs**: adicionar `https://bancoiq.vercel.app/**`
   (manter `http://localhost:3000/**` só se for desenvolver local).
4. Salvar e testar de novo: site → Entrar → Continuar com o Google.

## Se escolher a conta e voltar pra tela inicial sem logar

Sintoma visto em 2026-12-26: o Google aceita, volta pro site e cai
na home sem logar e sem erro. Causa era o frontend: o efeito de
rota apagava o hash `#access_token=...` do retorno antes de o
efeito do Google ler o token (corrigido no S-294). Backend e
variáveis estavam certos — token falso responde 401, ou seja, o
servidor alcança o Supabase e valida. Se voltar a acontecer, o
erro agora aparece no modal de entrada em vez de home muda.

## Se aparecer "Unable to exchange external code"

Sintoma visto em 2026-12-26 no celular, depois de escolher a conta:
`Unable to exchange external code: 4/0A...` no modal de entrada.
Isso é o Supabase não conseguindo trocar o código do Google por
sessão — causa típica: Client Secret do provedor Google no Supabase
errado/desatualizado, ou Client ID divergente do Google Cloud.
Não é o código do site (o `authorize` ao vivo responde 302 pro
Google com o client_id do projeto e retorno bancoiq.vercel.app).

Conferência manual (sem mandar segredo no chat):
1. Google Cloud → APIs e serviços → Credenciais → cliente OAuth
   da Web em uso: origens JavaScript autorizadas com
   `https://bancoiq.vercel.app` e URI de redirecionamento
   autorizado `https://imimbgzdlsfspcsmslez.supabase.co/auth/v1/callback`.
2. Copiar o Client ID e o Client Secret desse mesmo cliente.
3. Supabase → Authentication → Providers → Google: Client ID e
   Client Secret iguais aos do Google Cloud. Salvar.
4. Testar de novo: site → Entrar → Continuar com o Google.
