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
