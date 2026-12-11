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

---

# Importador inteligente de questões (2026-12-11, rodada 2)

Objetivo: jogar qualquer PDF/TXT/DOCX com questões e o site ler, converter e
absorver questões + gabaritos para o acervo, sem duplicar e **sem inventar
gabarito**.

## Como funciona agora
1. **Leitor automático (grátis, sem chave):** reconhece enunciado + alternativas
   com letras A–E ou **sem letras** (blocos indentados, uma alternativa por
   linha ou parágrafos em sequência — a ordem vira A, B, C, D, E), com ou sem
   numeração, 4 ou 5 alternativas e itens Certo/Errado.
2. **PDF impresso de site de questões** (letras/gabarito viram desenho):
   leitor de layout pela posição dos blocos, separando questão de resolução
   comentada. O gabarito de uma resolução só é vinculado se o texto dela
   realmente falar daquela questão (trava contra vínculo errado em PDF com
   páginas puladas); em produção o OCR (Tesseract, já no Dockerfile do
   backend) também lê "Questão N" / "Resolução da Questão N" e o selo
   "A alternativa correta é a X".
3. **Gabarito no arquivo** é vinculado sozinho: tabela no fim (com ou sem o
   título "Gabarito", ex.: `1-A 2-B 3-C`), `Gabarito: C` após a questão,
   alternativa destacada (`**C) ...**`, `C) ... (correta)`, `✓`) ou arquivo
   separado com o mesmo nome + `_gabarito`.
4. **Sem gabarito no arquivo:** a questão entra como **aguardando gabarito**
   na Curadoria (Meu acervo → "Aguardando gabarito"), fora do Resolver.
   Toque na alternativa correta (1 clique) e ela entra no acervo na hora.
   Gabarito nunca é chutado; a IA, quando ligada, só copia o que está no
   arquivo (instruída a nunca deduzir resposta).
5. **Deduplicação:** reimportar o mesmo arquivo, ou questões que já estão no
   acervo (inclusive as 332 do seed), gera 0 novas.
6. **Tela Importar:** mostra o resultado em contagens (questões lidas / novas
   no acervo / repetidas ignoradas / aguardando gabarito) e avisa se a
   leitura por IA está ligada ou desligada.

## Ativar a leitura por IA (opcional, gratuita)
A IA ajuda em layouts muito diferentes, fotos e PDF escaneado. Para ativar:
1. Crie uma chave gratuita no Google AI Studio (aistudio.google.com → Get API key).
2. No Render, abra o serviço do backend → **Environment** → adicione a
   variável `GEMINI_API_KEY` com a chave → salve (faz redeploy sozinho).
3. Nunca cole a chave no site nem no chat. Sem a chave, tudo acima continua
   funcionando com o leitor automático.

## Limites honestos
- "Qualquer arquivo, 100% automático" não existe: PDF escaneado/foto depende
  de OCR/IA e pode errar; arquivo sem gabarito exige marcar na Curadoria ou
  enviar o `_gabarito`; PDF impresso com páginas puladas pode trazer questão
  cortada (vai para a Curadoria como problema, não para o Resolver).
- Questões com 2–3 alternativas detectadas (provável corte de página) ficam
  na Curadoria, não entram no Resolver.

## Teste real (arquivo do John: questões de Direito Constitucional, 83 págs.)
Antes: parser de texto achava 0 questões; leitor de layout achava 53, com
18 "gabaritos" vinculados por ordem — conferência manual mostrou que só 1
desses vínculos estava certo (resoluções de outras questões, por páginas
puladas). Ou seja: gabarito errado silencioso.
Depois (sem OCR e sem chave de IA, SQLite local): **71 questões lidas**
(60 com 5 alternativas, 5 com 4, 6 incompletas), **1 com gabarito confiável**
(vínculo confirmado pelo texto da resolução), **64 aguardando gabarito** na
Curadoria, 6 com problema de alternativas. Reimportar o mesmo PDF: 0 novas.
Marcar gabarito na Curadoria libera a questão na hora (testado via API).
TXT sintético sem letras + tabela de gabarito: 3/3 lidas e vinculadas;
DOCX sintético idem: 2/2. Frontend: `npm run build` sem erro.
Não testado: OCR em produção (sem Tesseract no ambiente local de teste; o
Dockerfile do backend já instala) e deploy real.

---

# Reclassificação do acervo (seed v2, 2026-12-11)

O JSON do seed foi substituído pela versão reclassificada (mesmas 332
questões, mesmos enunciados/alternativas/gabaritos/comentários — conferido
por script; só o campo de disciplina mudou em 12 questões). Contagens v2:
total 332; Língua Portuguesa 100; Direito Administrativo 62; Administração
Pública Aplicada às Defensorias 49; Direito Constitucional 34; Legislação
da Defensoria 26; Direitos Humanos 23; Direito do Consumidor 17; Direito
da Mulher 8; Direito do Idoso 6; Direito da Pessoa em Situação de Rua 3;
Direito da Criança e do Adolescente 2 (antes 9 — 7 estavam classificadas
erradas); Direito da Pessoa com Deficiência 2. "A classificar" sumiu.

Correção importante no `seed.py`: reaplicar o seed por mudança de SHA
agora **atualiza as questões do seed no lugar** (mesmo id, respostas e
progresso preservados) e **não apaga questões importadas depois** (lotes
de 1.500 etc.). Antes, qualquer reaplicação apagava o acervo inteiro do
usuário — inclusive importações. Reiniciar com o mesmo SHA não faz nada,
mesmo com o total acima de 332 por causa de importações.

Teste local (SQLite, medido): seed v1 (332) → importação do
`lote-01-legislacao-defensoria.pdf` (100 lidas, 100 novas, 0 aguardando
gabarito, total 432) → respostas registradas numa questão do seed que
seria reclassificada (Q0085) e numa do lote → subida com seed v2: total
continuou **432** (332 reclassificadas + 100 do lote), Q0085 manteve o
mesmo id e mudou de Criança/Adolescente para Administração Pública, as 2
respostas continuaram registradas; reinício seguinte: nada mudou.
Instalação limpa com v2 + importação do lote 1: 332 → 432, lote 100/100.
Frontend: `npm run build` sem erro.

Deploy desta versão: backup do Supabase antes, subir ao GitHub, Render e
Vercel redeployam; nos logs do backend deve aparecer "Seed atualizado no
lugar". O total no Painel continua 332 + o que já tiver sido importado.

## Confirmação de envio e recusa de arquivo duplicado (2026-12-11)

Pedido do John a partir de print real: depois de enviar um lote, o arquivo
continuava selecionado com o botão "Enviar para o acervo" ativo, parecendo
que ainda não tinha sido enviado.

Backend (`POST /imports`): a deduplicação agora é por conteúdo do arquivo
(SHA-256 dos bytes, independente do nome). Se o mesmo conteúdo já foi
importado com sucesso (trouxe questões, ou gabarito já aplicado), o envio é
recusado sem reprocessar e a resposta traz `duplicado: true`,
`questoes_existentes` e a mensagem "Este PDF já consta na base de
questões. Ele foi enviado antes como “nome” e trouxe N questões; nada foi
duplicado." Mesmo nome com conteúdo diferente entra normalmente. Arquivo
que falhou antes (0 questões) pode ser reenviado e é lido de novo.
Registros antigos sem hash válido têm o SHA-256 calculado do arquivo
guardado, se ele ainda existir no disco (backfill na importação); o hash já
era gravado em toda importação pelo site, então os lotes já enviados estão
cobertos.

Frontend (tela Importar, mobile primeiro): durante o envio o botão mostra
"Enviando e lendo questões…" desabilitado e a seleção fica travada. Ao
terminar, a seleção é limpa e aparece cartão de confirmação com check:
"PDF enviado e incorporado ao acervo", nome do arquivo, contagens
(lidas/novas/repetidas/aguardando) e botão "Enviar outro arquivo". Se for
duplicado, o cartão é âmbar com "Este PDF já consta na base de questões."
e a explicação, sem parecer erro. Abaixo, lista "Arquivos já importados"
(nome, questões no acervo, aguardando gabarito, data de envio) reaproveitando
`GET /imports`.

Teste local (SQLite, backend real via TestClient, seed v2 ativo): total 332
→ lote-03: 100 lidas, 100 novas, total 432 → lote-03 de novo: recusado,
`duplicado: true`, frase acima, total continuou 432 → mesmo conteúdo com
nome trocado ("copia-renomeada.pdf"): recusado igual, total 432 → lote-01
(arquivo diferente): 100 novas, total 532 → lote-02 com o nome do lote-01
(mesmo nome, conteúdo diferente): entrou, 100 novas, total 632. Arquivo
sem questões enviado 2x: não é recusado, é lido de novo. Frontend:
`npm run build` sem erro (rota `/` 27,8 kB).

Deploy: backup do Supabase antes, subir o zip ao GitHub, Render (backend)
e Vercel (frontend) redeployam; nenhuma variável nova, nenhuma migração
(coluna `sha256` já existia).

---

# Contas, progresso em qualquer dispositivo e tema (2026-12-11, rodada 5)

## Conta com login (progresso sincronizado)
- Novas tabelas criadas sozinhas na subida (`create_all`, sem apagar nada):
  `users`, `auth_sessions`, `local_claims`. Nenhuma variável nova.
- Senha guardada só como hash scrypt com salt (biblioteca padrão, sem
  dependência nova). Sessão: token aleatório longo no aparelho, no banco só
  o SHA-256 dele; vale 90 dias; **Sair** revoga aquele aparelho.
- Endpoints: `POST /auth/registrar`, `POST /auth/entrar`, `POST /auth/sair`,
  `GET /auth/eu`, `POST /auth/reivindicar`, `PUT /auth/preferencias`.
  Erro de login é genérico ("E-mail ou senha incorretos"), e há limite de
  tentativas seguidas por e-mail+IP.
- Logado, o progresso é da conta (`attempts.owner_id = "user:<id>"`):
  Painel, Resolver (só-erros/só-não-respondidas), Quadro de erros,
  Evolução e Limpar progresso enxergam a conta em qualquer dispositivo.
  Sem login, continua como antes: progresso só neste aparelho (visitante).
- **Trazer o progresso do aparelho:** ao criar conta/entrar num aparelho que
  já tem respostas de visitante, o site oferece "Trazer para a conta".
  Repetir não duplica, e outra conta não consegue reivindicar o mesmo
  aparelho.
- **Como o John usa:** 1) no **celular onde o progresso está hoje**, toque em
  **Entrar → Criar conta** (e-mail + senha de 8+ caracteres) e aceite
  "Trazer para a conta"; 2) nos outros aparelhos, **Entrar** com o mesmo
  e-mail e senha — o progresso aparece. Guarde bem a senha: **nesta versão
  não há recuperação por e-mail**; esquecendo, só com reset manual no banco.

## Tema Claro / Escuro / Automático
- Botão no topo (sol/lua/automático, fácil no celular) e seletor na tela da
  conta. Automático segue o sistema e muda junto com ele.
- Preferência salva no aparelho e, logado, **na conta** — ao entrar em outro
  aparelho, o tema salvo é aplicado. Script no layout aplica o tema antes
  da primeira pintura (sem flash de tema errado).
- Contraste revisado em Painel, Resolver, Erros, Acervo, Importar, Evolução,
  login, modais, cartões verde/âmbar e feedback certo/errado: no escuro as
  superfícies viram azul-marinho, textos clareiam e os destaques
  (verde/âmbar/vermelho/azul) mantêm leitura.

## Testes desta rodada (SQLite local, backend real via TestClient)
33 verificações, todas passando: visitante responde 2 (1 certa) → cria conta
→ reivindica (move 2, repetir move 0) → segundo cliente só com login vê as
mesmas estatísticas, quadro de erros e resumo → responde no 2º dispositivo e
o 1º vê (3 respostas, 2 acertos) → tema escuro salvo na conta é lido pelo
2º cliente → conta B zerada, não rouba o progresso local (409) e limpar o
progresso dela não toca na conta A → senha errada e e-mail inexistente têm a
mesma mensagem → logout revoga só aquela sessão → senha e token guardados
como hash. Regressão: seed 332, lote-03 importa +100, reenvio recusado como
duplicado (total 432). Frontend: `npm run build` sem erro (rota `/` 30,9 kB);
script anti-flash presente no HTML gerado.

Deploy: backup do Supabase antes, subir o zip ao GitHub, Render (backend) e
Vercel (frontend) redeployam; nenhuma variável nova. As tabelas novas são
criadas na primeira subida sem tocar em questões/respostas/importações.

## Mapas mentais no Acervo (biblioteca pessoal, separada das questões)
- Nova aba **"Mapas mentais"** dentro de **Meu acervo**, com área própria de
  adicionar (upload, título editável pré-preenchido pelo nome do arquivo e
  disciplina opcional do edital) — visualmente separada do **Importar
  materiais**, que continua sendo só para questões. Mapa não entra no
  importador de questões e questão não entra na área de mapas.
- **Formatos aceitos:** PDF e imagens JPG, PNG, GIF, WEBP, BMP, SVG, AVIF,
  HEIC/HEIF, TIFF e ICO, até **15 MB por mapa**. O tipo é conferido pela
  assinatura do arquivo, não só pela extensão (PNG renomeado entra como PNG;
  texto disfarçado de imagem é recusado com mensagem clara).
- **Onde fica guardado:** os bytes vão para a tabela nova `mapas_mentais` no
  próprio banco (Supabase), porque o disco do Render é efêmero — assim o mapa
  sobrevive a redeploy. Atenção ao espaço: o plano gratuito do Supabase tem
  limite de banco (500 MB); mapas muito grandes comem esse espaço, por isso o
  teto de 15 MB por arquivo. Prefira imagem comprimida/JPG quando der.
- **Dono igual ao progresso:** logado, os mapas são da conta e aparecem em
  qualquer dispositivo; visitante, ficam só neste aparelho — e ao criar
  conta/entrar, o site oferece trazer respostas **e mapas** para a conta
  ("Trazer para a conta"), sem duplicar e sem outra conta conseguir roubar.
- **Duplicado recusado:** enviar o mesmo arquivo de novo (mesmo conteúdo,
  mesmo renomeado) mostra "Este mapa já consta no seu acervo." e não duplica.
  Outra conta não lista, não baixa e não exclui mapa que não é dela.
- **Visualização:** cartões com miniatura (imagens comuns), busca por título e
  filtro por disciplina; tocar abre em tela cheia com zoom (+/− e toque
  duplo) para imagem e PDF embutido com botão de abrir em tela cheia/baixar
  o original. Excluir pede confirmação. HEIC/HEIF fica guardado e baixável,
  mas alguns navegadores não mostram direto na tela — a tela avisa e oferece
  baixar; para ver no site, envie também em JPG/PNG. SVG é servido com
  Content-Security-Policy sandbox (script dentro do SVG não executa).
- **Na revisão:** o **Quadro de erros** ganhou a seção **"Mapas para
  revisar"**, com os mapas das disciplinas em que o aluno mais erra primeiro
  (selo "dos seus erros"; o caderno aberto puxa a disciplina dele para a
  frente), para abrir o mapa da matéria sem sair do fluxo de revisão. Sem
  mapa ainda, a seção convida a adicionar no Acervo.
- **Como o John usa:** Meu acervo → **Mapas mentais** → escolher imagem/PDF →
  ajustar título/disciplina → **Guardar mapa no acervo**. Para revisar:
  Quadro de erros → **Mapas para revisar** → tocar no mapa.
- Testes desta rodada (SQLite local, API real): 44 verificações — PNG/JPG/
  WEBP/GIF/BMP/SVG/AVIF/HEIC/PDF entram, bytes baixados idênticos (hash),
  duplicado recusado, inválido/vazio/grande demais recusados com mensagem,
  isolamento entre visitante/contas, reivindicação move os mapas para a
  conta, 2º dispositivo vê e baixa, excluir some; regressão seed 332 +
  lote-03 importa +100 e reenvio recusado (total 432). Frontend:
  `npm run build` sem erro (rota `/` 36,3 kB).
- Contraste no modo escuro: corrigido o parágrafo do banner de login (a variante `text-blue-900/80` escapava do remapeamento escuro e ficava azul escuro sobre azul-marinho; agora #c7ddff sobre #16283f, contraste ~10,8:1), `text-amber-600` remapeado e textos secundários/placeholder clareados — auditoria dos demais textos azuis/secundários e cartões verde/âmbar/vermelho já estava em WCAG AA; modo claro intacto e build do frontend sem erro.
