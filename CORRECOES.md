# Correções — BancoIQ (2026-12-11)

## O que mudou

### Acervo: 332 questões auditadas (seed)
- Novo arquivo `backend/app/data/banco-questoes-deduplicado.json`: 332 questões únicas
  auditadas a partir dos arquivos-fonte (os 600 nominais tinham só 332 reais:
  o PDF tinha 32 questões repetidas e o TXT, comentários truncados de origem).
- Novo `backend/app/services/seed.py`: na inicialização do backend, se o seed
  ainda não foi aplicado (marcador = SHA-256 do JSON), ele **substitui o acervo
  antigo** pelas 332 questões. É idempotente: reiniciar não duplica nem apaga
  importações feitas depois. Respostas de questões com o mesmo enunciado são
  preservadas. Questões com comentário truncado continuam resolvíveis, com o
  selo "comentário a revisar".
- Contagens resultantes: total 332; Língua Portuguesa 100; Direito
  Administrativo 62; Administração Pública Aplicada às Defensorias 46; Direito
  Constitucional 34; Legislação da Defensoria 24; Direitos Humanos 20; Direito
  do Consumidor 15; Direito da Criança e do Adolescente 9; Direito da Mulher 7;
  Direito do Idoso 6; Direito da Pessoa com Deficiência 2; Direito da Pessoa em
  Situação de Rua 2; A classificar 5.
- Desativar o seed: variável `SEED_ACERVO=false` no backend.
- **Reverter:** o seed apaga as questões antigas do banco. Antes do deploy,
  faça backup do banco (Supabase → Database → Backups, ou exporte as tabelas
  `questions`/`attempts`). Para voltar atrás, restaure o backup e faça deploy
  da versão anterior (ou defina `SEED_ACERVO=false` antes de subir esta).

### Sessão de estudo (frontend)
- Tamanho da sessão: 10 / 20 / 50 / todas.
- Embaralhar questões e embaralhar alternativas (toggles independentes).
- Modos: todas / só meus erros / só não respondidas (novo endpoint
  `GET /attempts/resumo?aluno=...` no backend).
- Encerrar no meio pede confirmação mostrando o parcial e leva à tela de
  resultado parcial.
- Tela de resultado: acertos, tempo da sessão, quebra por disciplina, lista
  das questões erradas (sua resposta × gabarito) e botão "Revisar erros".
- Gabarito escondido na listagem do Meu acervo atrás de botão "ver gabarito".
- "Limpar meu progresso" com modal de confirmação próprio (antes o clique
  podia não mostrar nada).
- Painel sem valores provisórios falsos durante o carregamento (skeleton em
  todas as seções, gráficos mostram "Carregando…").
- Fim da contradição "Nenhum arquivo ainda" quando há acervo carregado.

### Progresso pessoal
Já era por aparelho (id aleatório em `localStorage` enviado como `?aluno=`,
tentativas gravadas por aluno no backend) e foi mantido. Verificado: aluno
novo começa zerado e não enxerga respostas de outro.

## Como rodar local
Backend (SQLite por padrão, sem credenciais):
```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload   # seed roda sozinho na subida
```
Frontend:
```bash
cd frontend
npm install
npm run dev   # NEXT_PUBLIC_API_URL=http://localhost:8000 por padrão
```

## Deploy (produção atual: Vercel + Render + Supabase)
1. **Antes:** backup do banco no Supabase.
2. Suba este código para o GitHub (mesmo repositório de sempre).
3. **Render (backend):** Root Directory `backend`, Runtime Docker — o deploy
   automático rebuilda; na primeira subida o seed substitui o acervo pelas
   332 questões. Confira nos logs "Seed aplicado: 332 questões".
   Variáveis existentes continuam valendo (`DATABASE_URL` do Supabase via
   Session pooler, `CORS_ORIGINS`). Nenhuma variável nova é obrigatória.
4. **Vercel (frontend):** Root Directory `frontend`,
   `NEXT_PUBLIC_API_URL` apontando para o backend do Render (sem barra final).
   Depois de mudar variável, faça Redeploy (variável `NEXT_PUBLIC_*` só entra
   no build).
5. Abra o site e confira: Painel mostra **332** questões e as contagens por
   disciplina da lista acima.

## Testes feitos nesta correção
- Backend local com SQLite: subida aplicou o seed; `GET /questions` retornou
  332 questões com as contagens exatas por disciplina; segunda subida não
  duplicou (idempotente); registrar tentativa, estatísticas por aluno,
  isolamento entre alunos e `DELETE /attempts` (limpar progresso) conferidos.
- Frontend: `npm install` + `npm run build` concluídos sem erro (Next 14.2.29).
- Não testado: deploy real no Render/Vercel e o banco de produção (sem acesso
  às contas) — por isso o backup antes do deploy é importante.
