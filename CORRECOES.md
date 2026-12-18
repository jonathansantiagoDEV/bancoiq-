# Correções — BancoIQ

## v17.14 — lote 1 backend/dados (2026-12-17)

- **P0.2 (regressão corrigida):** `/leitura/ler`, `/lei-seca/{key}/questoes`
  e `/questoes/stream` voltam a exigir login com teto por usuário
  (leitura 120/h, gerar 30/h); `/lei-seca/{key}/refresh` só o dono do
  acervo. Visitante importa sem IA; logado, com IA. O frontend agora
  manda o token nessas chamadas. `backend/tests/test_p02_...` passa.
- **P1.7 fuso:** `/hoje` aceita `tz_offset_minutos` (padrão -180,
  America/Fortaleza, igual às sessões): data, disciplina do dia e
  questões de hoje no dia do aluno, sem zerar às 21h.
- **SSRF lei seca:** redirect só para host oficial da allowlist, gzip
  com teto de saída (30 MB), `host_ok` estrito (https, sem usuário/senha
  embutidos, sem porta estranha) e PUT valida a URL mesmo com texto colado.
- **Sync:** `atualizadoEm` com teto agora+5min (cronômetro/estado, sem
  500 por valor absurdo); destaques convertem o fuso para UTC de verdade.
- **CORS:** só `bancoiq.vercel.app` + previews do projeto
  (`bancoiq-*.vercel.app`); nunca qualquer `*.vercel.app` com credenciais.
- **Parser do catálogo:** cabeçalho `Questão N - Disciplina - Assunto`
  separa disciplina/assunto sem vazar no enunciado; continuação de
  comentário (`questão 30, Tipo 001): alternativa A`) não vira questão
  falsa; `resposta a situações críticas` não vira gabarito A (era o que
  truncava a TRT18 superior Q45 e trocava o gabarito). Nas 23 provas
  preparadas: 594/594 questões com gabarito e 5 alternativas, tópico
  "A classificar" de 522 para 214 (restante é assunto genérico igual à
  disciplina, gravado como veio da fonte). Aplicar comentários grava
  assunto/disciplina e tira o cabeçalho vazado do enunciado já importado.
- Testes: `test_p01`, `test_p02` e `test_lote1_backend_dados` (novo)
  passando; `py_compile`, `tsc --noEmit` e `npm run build` limpos.
  Não testado em produção/dado real.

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

---

# Provas anteriores FCC — Fase 1: metadados e filtros (2026-12-11)

Objetivo: separar o acervo por **nível (médio × superior)** e **fonte
(oficial FCC × inédita × material do John)**, além de banca/ano/órgão/cargo,
para treinar com prova que já caiu sem se medir pela régua do nível superior
(o cargo do John, Técnico da DPE-PB, é nível médio).

## Modelo de metadados
- Novas colunas em `questions`: `orgao`, `cargo`, `nivel`
  (`medio`|`superior`|vazio), `fonte`
  (`oficial_fcc`|`inedita`|`material_john`|vazio). Banca/ano já existiam
  (`exam_board`/`year`). Vazio = não informado, nunca inventado.
- Mesmos metadados em `source_files` (`banca`, `ano`, `orgao`, `cargo`,
  `nivel`, `fonte`, `prova_oficial`): é a etiqueta da importação, e
  reprocessar o arquivo não perde a etiqueta das questões.
- Migração idempotente na subida (`services/metadados.py: garantir_colunas`,
  mesmo padrão do saneamento): `ALTER TABLE ADD COLUMN` só do que falta,
  Postgres e SQLite, sem apagar dados. Nenhuma variável nova.
- **Backfill conservador** na subida (só preenche campo vazio, nunca
  sobrescreve etiqueta gravada): seed auditado (332) → `medio` +
  `material_john`; arquivos `lote-NN...` (lotes de inéditas) → `medio` +
  `inedita`; todo o resto fica vazio. Importar um `lote-NN` novo sem
  metadados recebe a mesma etiqueta na hora; metadado explícito manda.
  Limite honesto: arquivo antigo com outro nome (ex.: PDF de prova já
  importado sem etiqueta) continua sem nível/fonte até ser reenviado com as
  informações (ver abaixo) — o sistema não chuta.

## API
- `GET /questions` aceita `disciplina`, `assunto`, `banca`, `ano`, `orgao`,
  `cargo`, `nivel`, `fonte` (aliases `subject`/`topic`/`exam_board`/`year`
  também). Assunto/órgão/cargo casam por trecho; os demais são exatos.
  `nivel`/`fonte` inválidos → 400. Sem filtro, idêntico a antes. A resposta
  traz os metadados para o selo.
- `GET /questions/facetas` (mesmos filtros): valores distintos + contagem
  por dimensão (a contagem de cada dimensão reflete os OUTROS filtros),
  total e ids do filtro atual — a tela mostra a contagem antes de começar,
  inclusive médio×superior e oficial×inédita.
- `GET /questions/sessao` (mesmos filtros + `tamanho`, `embaralhar`,
  `modo=all|erros|nao`): sessão já filtrada no servidor.
- `POST /imports` aceita campos opcionais `banca`, `ano`, `orgao`, `cargo`,
  `nivel`, `fonte`, `prova_oficial` e etiqueta todas as questões do arquivo.
  Fonte explícita manda; senão, prova oficial marcada com banca FCC (ou sem
  banca) → `oficial_fcc` (prova oficial de outra banca não vira
  `oficial_fcc`). Sem metadados, importação idêntica à de antes; gabarito
  `_gabarito` continua funcionando e ignora metadados; dedup de arquivo e
  de questão intactos. **Reenviar arquivo já importado com metadados**
  continua recusado como duplicado, mas aplica a etiqueta às questões
  existentes onde o campo ainda estava vazio (sem duplicar nem sobrescrever).

## Frontend (mobile, claro/escuro)
- Nova aba **Provas anteriores** (menu inferior e lateral): nível em
  destaque (Todos/Médio/Superior com contagens), fonte (Todas/Só oficiais
  FCC/Só inéditas/Meu material), disciplina, assunto, banca, ano e órgão,
  contagem ao vivo do filtro (+ quantas são só-erros/não respondidas) e
  **Montar sessão com este filtro**, que leva ao Resolver respeitando
  tamanho (10/20/50/todas), embaralhar questões/alternativas e modo
  (todas/só-erros/só-não-respondidas) já existentes.
- Tela **Importar**: bloco opcional "É prova anterior?" com tipo (Prova
  oficial/Inéditas/Meu material), nível (Médio/Superior) e banca/ano/órgão/
  cargo; a confirmação de envio mostra a etiqueta aplicada.
- **Selo** na questão e na listagem do acervo quando oficial:
  "FCC · ano · órgão · nível médio/superior"; inédita/material mostram
  selo discreto equivalente.

## Como o John usa
1. **Treinar prova oficial de nível médio:** Provas anteriores → Nível
   **Médio** → Fonte **Só oficiais FCC** → (opcional) órgão/ano/disciplina
   → confira a contagem → Montar sessão → tamanho/modo → Iniciar.
2. **Importar uma prova que já caiu:** Importar materiais → selecione o PDF
   (+ `_gabarito`, se separado) → marque **Prova oficial**, o **nível**
   (médio/superior), banca, ano, órgão e cargo → Enviar. Se o PDF já
   estiver no acervo, reenvie do mesmo jeito: nada duplica e a etiqueta é
   aplicada.
3. Questões antigas sem etiqueta aparecem só em nível/fonte "Todos(as)".

## Testes desta rodada (SQLite local, API real via TestClient)
37 verificações em 3 fases, todas passando: seed 332 etiquetado
(medio/material_john) e facetas batendo; lote importado auto-etiquetado
medio/inedita; prova oficial superior (TRT-13/2023) e média (DPE-PB/2024)
importadas com etiqueta e selo nos campos; importação sem metadados igual
a antes e sem etiqueta; prova sem gabarito + `_gabarito` separado aplicado
(2/2); filtros medio=339/superior=2/oficial=6/inedita=3 e cruzados
(oficial+médio+órgão, ano+banca, disciplina, assunto); nível/fonte
inválidos → 400; facetas com contagem cruzada (oficial: médio 4 × superior
2; fontes 6/3/332) e ids batendo com o total; sessão filtrada só traz do
filtro, tamanho respeitado, só-erros=1 e só-não-respondidas=5 dentro do
filtro após responder; duplicado recusado sem alterar total (343) e
duplicado com metadados etiquetando as existentes; reprocessar mantém
etiqueta; restart preserva total/contagens/progresso (backfill idempotente);
migração a partir de schema sem as colunas novas preserva as 343 questões
e reetiqueta seed/lote. Regressão rápida: login/tema/mapas/disciplinas/
erros/resumo respondendo. Frontend: `npm run build` sem erro (rota `/`
39,6 kB). Não testado: deploy real e Postgres de produção (sem acesso às
contas) — backup do Supabase antes do deploy, como sempre.

Deploy: backup do Supabase, subir o zip ao GitHub, Render e Vercel
redeployam; na primeira subida as colunas são criadas e o backfill etiqueta
seed (332) e lotes já importados. Nenhuma variável nova.

## Busca e importação automática de provas oficiais (catálogo)

Ajuste de rumo: o John imaginou captura em tempo real dentro do site, não
um pacote de arquivos para importar na mão. Agora a aba **Provas
anteriores** abre com **"Buscar prova oficial FCC"**: pesquisa por
órgão/cargo/disciplina/ano + filtros de nível (médio/superior) e ano,
lista do catálogo com selo "Já no acervo" e botão **Importar prova** por
item (estados: buscando PDF oficial → lendo questões → pronto, com
contagens). Depois de importar, a prova entra nos filtros/sessões
existentes e o botão vira "No acervo". O pacote
`provas-fcc-oficiais.zip` continua como reserva, mas o fluxo principal é
buscar e importar dentro do site.

- **Catálogo curado** em `backend/app/data/catalogo-provas-fcc.json`:
  15 provas oficiais FCC (9 médio, 6 superior; 523 questões
  aproveitáveis do edital), URLs oficiais verificadas em
  concursosfcc.com.br. Não é busca infinita na internet e não raspa
  PCI/QConcursos/TecConcursos; prova nova entra quando o índice for
  atualizado.
- **Download oficial ao vivo** (`services/catalogo.py`): ao importar, o
  servidor baixa prova + página de gabarito das URLs oficiais do índice
  com allowlist de domínios oficiais (concursosfcc.com.br, .gov.br,
  .jus.br, .def.br, .mp.br, .leg.br), timeout de 45s, teto de 25 MB,
  user-agent honesto e conferência de que o PDF é PDF mesmo. Se a fonte
  oficial falhar, nada é importado e o erro é amigável — sem fonte
  alternativa não-oficial.
- **Incorporação**: entra a versão preparada da mesma prova oficial,
  embutida em `backend/app/data/provas/` (só questões das disciplinas do
  edital, sem anuladas, gabarito oficial vinculado questão a questão),
  pelo mesmo pipeline do upload manual (dedup por arquivo e por questão,
  recusa de duplicado, metadados banca/ano/órgão/cargo/nível/fonte
  oficial_fcc). Importar o PDF cru traria disciplinas fora do edital e
  dependeria de casar a tabela de gabaritos por ordem.
- Endpoints: `GET /provas/catalogo?q=&nivel=&ano=` e
  `POST /provas/catalogo/{id}/importar` (404 prova inexistente, 409 já
  consta na base, 502 fonte oficial indisponível).

Testes (SQLite local, API real): 23/23 verificações — allowlist aceita
FCC/.jus.br e recusa PCI/QConcursos/http; catálogo lista 15 (9 médio,
6 superior), filtros de nível/ano e busca por órgão/disciplina batendo;
importar DPE-AM 2019 médio baixou a prova oficial ao vivo da FCC
(658 KB) e incorporou 58 questões novas, 0 aguardando gabarito, faceta
médio+oficial = 58 e superior+oficial = 0; selo "já no acervo" com 58;
reimportar recusado (409) sem duplicar; prova inexistente 404;
regressão login/mapas respondendo. Frontend: `npm run build` sem erro
(rota `/` 40,9 kB). Não testado: deploy real/Postgres de produção —
backup do Supabase antes, como sempre. Nenhuma variável nova.

## Estatísticas por assunto + revisão espaçada

A "outra opção" incorporada junto ao banco de provas anteriores: o site
agora mostra onde o aluno perde ponto e faz a questão errada voltar até
fixar, enxergando oficiais FCC e inéditas juntas ou separadas por filtro.

- **Regra da revisão** (`services/revisao.py`, tabela nova
  `revisao_espacada`, criada sozinha na subida): errou (ou estourou o
  tempo) entra/volta para a fila vencendo em **1 dia**; acertou com a
  revisão vencida avança o intervalo (**3 → 7 → 15 dias**); acertou
  vencida no intervalo de 15 dias **conclui e sai da fila**; errou na
  revisão **reinicia para 1 dia**. Acertar antes de vencer (refazer na
  mesma sessão) não avança nem sai da fila — a revisão programada continua
  valendo. Uma linha por questão e dono, nunca duplica. Questões erradas
  antes desta versão entram na fila pela última tentativa (vencendo 1 dia
  após o erro, ou hoje se já passou), sem apagar progresso. A fila acompanha
  a conta ao reivindicar o aparelho, some ao limpar o progresso e respeita
  conta/visitante como o resto. O gabarito comentado mostra o que aconteceu
  ("volta amanhã", "próxima revisão em 7 dias", "saiu da fila").
- **Onde aparece**: cartão **"Revisão de hoje"** no Painel (compacto), na
  Evolução e no Quadro de erros (acima dos mapas para revisar, que continuam
  sugeridos pelas disciplinas dos erros), com contagem de vencidas, selo
  oficial FCC nas questões da fila e botão **Revisar agora** que monta a
  sessão normal (embaralhada, feedback e comentário como sempre, todas as
  vencidas de uma vez).
- **Estatísticas por assunto** na Evolução (`GET /stats/assuntos`):
  tentativas, acertos, % e última vez por disciplina e assunto, **mais
  fracos primeiro**; assunto com menos de 5 tentativas é marcado "poucos
  dados" e vai para o fim. Filtros por fonte (oficiais FCC / inéditas / meu
  material) e nível (médio / superior). Tocar num assunto monta sessão só
  dele.
- Endpoints: `GET /revisao/hoje` e `GET /stats/assuntos?fonte=&nivel=`;
  `POST /attempts` devolve também o resumo da revisão.

Testes (SQLite local, API real): 35/35 verificações — erro agenda +1d,
acerto antecipado não avança, vencida avança 3/7/15 e sai da fila, erro na
revisão reinicia sem duplicar, backfill de erro antigo vencido hoje,
estatísticas plantadas batendo (fraco 1/6 antes do forte 6/6, poucos dados
no fim, filtro oficial+superior 6/6), sessão do assunto fraco só com ele,
conta A não vaza para B, reivindicar move fila+progresso e outra conta não
rouba, regressão catálogo (15 provas)/mapas/importação de lote com recusa
de duplicado, limpar progresso limpa a fila. Frontend: `npm run build` sem
erro (rota `/` 43,1 kB). Não testado: deploy real/Postgres de produção —
backup do Supabase antes, como sempre. Nenhuma variável nova; a tabela
`revisao_espacada` é criada na primeira subida.

Rotina sugerida dentro das 3h: começar o bloco de questões pela
**Revisão de hoje** (costuma ser curta), depois a matéria do dia, e fechar
olhando o assunto mais fraco da Evolução uma vez por semana.

## Fase 4 — Simulado estilo prova (DPE-PB Técnico, FCC)

Aba **Simulado** no menu (celular e computador): prova no formato do
edital, para ser o termômetro semanal até fevereiro.

- **Formato**: 60 questões, **3 horas**, sem redação. **20 de
  Conhecimentos Gerais, peso 1** (Português 10, Legislação da Defensoria
  6, Conhecimentos Jurídicos e Institucionais 4) + **40 de
  Conhecimentos Específicos, peso 2** (Administração Pública 6,
  Consumidor 4, Constitucional 7, Administrativo 7, Direitos Humanos 4,
  Criança/Adolescente 3, Idoso 2, PcD 3, Mulher 2, Situação de Rua 2).
  **Nota máxima ponderada: 100.** A distribuição por disciplina é uma
  aproximação razoável do edital, não réplica garantida da FCC.
- **Montagem** (`services/simulado.py`, tabelas novas `simulados` e
  `simulado_questoes`, criadas sozinhas na subida): questão ainda não
  respondida vem antes da já respondida (questão decorada infla a nota);
  dentro do grupo, **oficial FCC primeiro**, depois inédita, depois
  material/sem etiqueta. Sem repetida no mesmo simulado; questão sem
  gabarito ou em curadoria nunca entra. Se uma disciplina não tiver
  questões suficientes, completa com outras do **mesmo bloco** e a
  composição real (fontes, não respondidas, completados) aparece no
  resultado — nunca trava nem inventa questão. Com as 15 provas oficiais
  importadas e nada respondido, a prova sai com ~54 oficiais + 6
  inéditas (Legislação da Defensoria só tem 4 oficiais e Consumidor não
  tem nenhuma no catálogo); sem importar as oficiais, sai com inéditas
  dos lotes + Português do material original.
- **Durante**: cronômetro regressivo de 3h visível (vermelho nos últimos
  15 min), mapa de questões (respondida/em branco/marcada para revisar),
  anterior/próxima e toque direto no mapa, marcar para revisar, trocar
  ou desmarcar resposta, **sem feedback de acerto e sem gabarito na
  tela** (o servidor nem envia). Respostas salvas no servidor a cada
  marcação: sair e voltar **retoma onde parou, com o relógio correndo**
  (prova de verdade não pausa). Entrega com confirmação mostrando
  quantas em branco; ao zerar o tempo, **entrega automática**.
  Abandonar exige confirmação e não registra tentativa nenhuma.
- **Resultado**: nota ponderada /100, acertos por bloco (Gerais x/20,
  Específicos x/40, com os pontos de cada bloco), tempo usado, brancos,
  quebra por disciplina e assuntos mais fracos, erros com gabarito
  comentado e botão **Revisar erros**. **Histórico** de simulados com
  data, nota, blocos e tempo, respeitando conta/visitante; tocar num
  simulado antigo reabre o resultado dele.
- **Integração**: entregar grava **uma tentativa por questão** (branco
  conta como erro) — entra em progresso, estatísticas por assunto e os
  erros alimentam a revisão espaçada 1/3/7/15, sem duplicar (entregar
  de novo devolve o mesmo resultado). Histórico e simulado em andamento
  acompanham a conta ao reivindicar o aparelho e somem ao limpar o
  progresso.
- Endpoints: `POST /simulados` (inicia ou retoma), `GET
  /simulados/atual`, `GET /simulados/historico`, `GET /simulados/{id}`,
  `PUT /simulados/{id}/questoes/{ordem}` (resposta/marca, sem feedback),
  `POST /simulados/{id}/entregar`, `POST /simulados/{id}/abandonar`.
  Duração menor que 3h só via parâmetro interno de teste, nunca na tela.

Testes (SQLite local, API real): **50/50 verificações** — montagem
20/40 com cotas, pesos e nota máxima 100; sem gabarito/comentário
durante; oficiais priorizadas e 2º simulado priorizando não respondidas;
retomar pelo atual e pelo iniciar; outro aluno não vê nem acessa;
respostas salvas no servidor; **nota 75 com 15/20 + 30/40 (15 + 60)**,
2 brancos contados como erro; 60 tentativas gravadas uma única vez,
15 erros na fila de revisão, estatísticas enxergando as 60; reentregar
idempotente; histórico separado por dono; abandonar sem registrar;
tempo esgotado com duração interna de 5s (responder após o prazo = 409
+ entrega automática, GET atual também entrega sozinho); sem
Consumidor/CJI no acervo ainda monta 20/40 completando do mesmo bloco
com registro na composição; reivindicar move histórico para a conta e
limpar progresso apaga os simulados; regressão catálogo (15
provas)/login/mapas/estatísticas/revisão/sessão. Frontend: `npm run
build` sem erro (rota `/` 49 kB). Não testado: deploy real/Postgres de
produção — backup do Supabase antes, como sempre. Nenhuma variável
nova; as tabelas `simulados`/`simulado_questoes` são criadas na
primeira subida.

## Modo Comandante (John anime gritando com ele mesmo)

Pedido do John: ele mesmo em forma de anime durante as questões — lê a
questão, elogia forte quando acerta e dá esculacho engraçado quando
erra. Só frontend; backend intocado, fases 1–4 sem regressão.

- **Interruptor "Modo Comandante"** na tela Resolver questões (montagem
  da sessão e, quando desligado, também durante a sessão). Preferência
  salva neste aparelho (`bancoiq_comandante` no localStorage: ligado,
  voz, leitura automática). Desligado = site exatamente como antes.
- **Painel na questão**: avatar (`frontend/public/comandante.webp`,
  480×636, 31 KB, otimizado do original de 312 KB) + balão de fala,
  dentro do cartão da questão, sem cobrir enunciado/alternativas,
  responsivo e com cores remapeadas no tema escuro. Animações leves
  (entrada, tremida no esculacho, pulso no elogio) desligadas com
  `prefers-reduced-motion`.
- **Ler questão**: botão usa `speechSynthesis` pt-BR (enunciado +
  alternativas na ordem exibida), com parar; trocar de questão ou
  responder interrompe. Navegador sem suporte recebe aviso amigável.
  Opção "Ler automaticamente" existe, **desligada por padrão**.
- **Reações no treino**: 14 elogios e 14 esculachos
  (`frontend/app/lib/comandanteFrases.ts`), sem repetir a frase anterior,
  alguns usando disciplina/assunto e sequência de acertos/erros.
  Esculacho nunca humilhante: sempre manda ler o gabarito comentado e
  aponta a revisão espaçada ("volta amanhã na revisão").
- **Voz das reações**: botão separado "Voz ligada/desligada" (desligada
  por padrão), pt-BR com rate/pitch levemente enérgicos; nenhum som sem
  interação prévia do usuário.
- **Simulado**: o comandante NÃO aparece durante a prova; só no
  resultado final, com elogio/esculacho conforme a nota (faixas
  85+/70+/55+/40+/abaixo) e botão "Ouvir" se a voz estiver ligada.

Testes: lógica de frases **15/15** (≥12 de cada tipo, 1.000 sorteios
sem repetição imediata, contexto disciplina/assunto/sequência, faixas
do simulado); `npm run build` sem erro (rota `/` 52,8 kB); servidor
local respondendo página 200 e `/comandante.webp` 200. Sem navegador
headless neste ambiente: regressão visual foi por build + classes
remapeadas no escuro, não por screenshot. Limite honesto: a voz depende
do navegador/aparelho (qualidade e vozes pt-BR variam; alguns navegadores
não têm speechSynthesis). Deploy pelo caminho de sempre: backup do
Supabase → subir o zip ao GitHub → Render/Vercel redeployam; nenhuma
variável nova, nenhuma migração.

### Correção da voz do comandante (saiu feminina e feia)

O John testou e a voz saiu feminina: o código pegava a **primeira voz
pt** do navegador, que em muitos aparelhos é a feminina padrão
(Maria/Francisca no Windows, Luciana no iPhone), ainda com pitch 1.1
na reação — o contrário de comandante. Correção só no frontend:

- **Seleção por pontuação** (`frontend/app/lib/comandanteVoz.ts`):
  pt-BR primeiro, vozes masculinas conhecidas por nome no topo
  (Daniel, Ricardo, Felipe, Antônio, Joaquim, Duarte...), femininas
  conhecidas por último (Maria, Francisca, Luciana, Camila, Vitória,
  Thalita...). Voz genérica ("Google português do Brasil") fica no
  meio: vence feminina conhecida, perde para masculina conhecida.
- **Parâmetros de comandante**: pitch grave (masculina 0.7 na reação /
  0.8 na leitura; desconhecida 0.6/0.7) e rate 1.1 na reação, 0.97 na
  leitura da questão. Se o aparelho **só tiver voz feminina**, pitch
  cai para 0.5/0.55 para compensar e soar grave. Sem nenhuma voz pt,
  fala com a padrão do navegador com pitch grave e avisa na tela.
- **Seletor de voz** no interruptor do Modo Comandante (ligado) e no
  painel da questão: lista as vozes pt do aparelho ordenadas da
  melhor para a pior, marcando masculina/feminina, com botão
  **Testar voz** ("É ASSIM, SOLDADO!..."). Padrão "Automática" =
  melhor masculina encontrada; escolha manual salva neste aparelho
  (`vozURI` dentro de `bancoiq_comandante`). A lista ouve
  `voiceschanged`, porque as vozes costumam chegar depois da tela.
- Mantido: voz das reações desligada por padrão, leitura só ao tocar
  (ou automática se ele ligou), simulado sem voz durante a prova,
  frases e animações iguais. Backend intocado.

Testes: lógica de seleção **19/19** com listas simuladas (Daniel vence
Maria, Felipe vence Luciana, só feminina, masculina pt-PT vence
feminina pt-BR, Google genérica no meio, sem pt = null, preferida
respeitada/sumida, pitch de compensação, ordenação do seletor);
`npm run build` sem erro (rota `/` 53,8 kB). Limite honesto: as vozes
disponíveis dependem do aparelho/navegador — se o aparelho do John só
tiver voz feminina em pt, ela soa grave pelo pitch, mas não vira voz
masculina de verdade; o seletor mostra o que existe para ele escolher.
Deploy pelo caminho de sempre; nenhuma variável nova.

## Modo Comandante — voz gravada de verdade (2026-12-12)

O John rejeitou a voz do navegador (feminina/feia no aparelho dele) e
insistiu na voz. Agora as reações do comandante são **áudios
pré-gravados** em `frontend/public/comandante-voz/`, com voz sintética
masculina, grave e firme em pt-BR, **sem efeitos de pitch/eco** (ele
achou os efeitos feios nos testes). São **34 MP3** (1,56 MiB no total,
mono 80 kbps): `elogio-01..14`, `esculacho-01..14`, 5 de resultado de
simulado por faixa de nota (`simulado-85/70/55/40/00`) e `teste.mp3`.

- Um áudio por molde de frase, na mesma ordem de `ELOGIOS`/`ESCULACHOS`
  em `frontend/app/lib/comandanteFrases.ts`. Moldes com variável
  (disciplina/assunto/sequência) e faixas de simulado (nota) têm áudio
  em **versão genérica equivalente, sem a variável**: a tela mostra a
  frase completa com contexto, o áudio toca a versão genérica.
- Padrão novo: **"Voz do comandante (gravada)"** no seletor. A voz do
  navegador continua disponível como reserva/avançado
  (`fonteVoz: "navegador"` nas preferências do aparelho) e é a reserva
  automática se um MP3 falhar ao carregar/tocar.
- Reação no treino toca o MP3 do molde sorteado quando a voz está
  ligada (continua desligada por padrão). "Testar voz" toca
  `teste.mp3`. Um áudio por vez: trocar de questão, responder de novo,
  desligar a voz/modo ou ler a questão para o áudio anterior.
- Simulado: silêncio durante a prova; no resultado, toca a frase da
  faixa de nota uma vez (só aparece após entregar) se a voz estiver
  ligada, com botão "Ouvir o comandante" para repetir.
- **Leitura da questão continua na voz do navegador** (não dá para
  pré-gravar questão), com a seleção de voz masculina já corrigida.
  Frases gravadas são fixas: frase nova exige gerar o MP3 dela.
- Backend intocado. Testes: mapa frase→arquivo 45/45 (34 referências
  únicas, todos existem, sem órfãos, 1.000 sorteios sem repetição
  imediata, áudio sempre do molde sorteado, faixas do simulado);
  ffprobe em todos (duração > 0, 2,8–8,5 s); `npm run build` sem erro
  (rota `/` 54,4 kB); servidor local servindo página e MP3s com 200.
- Deploy pelo caminho de sempre; nenhuma variável nova. Atenção ao
  subir: a pasta `frontend/public/comandante-voz/` com os 34 MP3 faz
  parte do pacote e precisa ir junto.

## Modo Comandante — Comandante Zero, a voz real do John (2026-12-12)

O John gravou a própria voz se apresentando como **"Comandante Zero"**
e iniciando a **"Operação DPE-PB"**. O áudio tratado (corte de
silêncio, normalização, compressão leve; ~29,5 s) entrou em
`frontend/public/comandante-voz/comandante-zero.mp3`
(`AUDIO_COMANDANTE_ZERO` em `frontend/app/lib/comandanteFrases.ts`).

- Botão **"Ouvir o Comandante Zero"** (`BotaoComandanteZero` em
  `frontend/app/components/Comandante.tsx`), com o aviso "Operação
  DPE-PB — com a tua voz, John": aparece no interruptor do Modo
  Comandante (quando ligado, na montagem da sessão) e no painel da
  questão. **Nunca toca sozinho** — só quando o John toca no botão.
- Tocar de novo para ("Parar o Comandante Zero"); iniciar/trocar de
  questão, responder, ler a questão ou desligar o modo também
  interrompe (tudo passa pelo `pararVoz` global, um áudio por vez, sem
  sobrepor elogio/esculacho). O estado do botão acompanha paradas
  externas pelo evento `bancoiq-comandante-audio-parou`.
- Se o MP3 falhar ao carregar/tocar, aviso amigável na tela, sem
  quebrar a sessão e sem cair para a voz do navegador (é a voz dele,
  não se substitui). Os 34 áudios de elogio/esculacho/simulado, a voz
  do navegador como reserva e a leitura de questão seguem iguais.
- Backend intocado. Deploy pelo caminho de sempre; nenhuma variável
  nova. A pasta `frontend/public/comandante-voz/` inteira (agora 35
  MP3) precisa ir junto no upload.

## Modo Comandante — biblioteca oficial Comandante Zero (2026-12-12)

O John enviou a biblioteca oficial de falas do **Comandante Zero —
Operação DPE-PB** e o código de lógica (contadores de acertos/erros
seguidos, frase especial a partir de 5 seguidos, não repetir a última
fala). Ela substituiu as frases antigas de elogio/esculacho.

- Biblioteca em `frontend/app/lib/comandanteZeroFalas.ts`, textos do
  John preservados, sem as indicações entre colchetes: abertura (5),
  erros comuns (10), broncas pesadas (10), sequência de erros (10),
  acertos (10), sequências de acertos (6), recuperação (5), retorno
  após ausência (4), encerramento (6), frases curtas (19) e a
  assinatura oficial — **86 falas**.
- **85 MP3 novos** em `frontend/public/comandante-voz/zero/` (mono
  80 kbps, ~3,7 MB), um por fala, nomeados por categoria
  (`erro-01.mp3`, `acerto-01.mp3`, ...), na voz masculina grave
  aprovada, sem efeitos. A assinatura continua sendo a **voz real do
  John** (`comandante-zero.mp3`, botão "Ouvir o Comandante Zero",
  nunca toca sozinha). Os 28 áudios antigos `elogio-*`/`esculacho-*`
  saíram; `teste.mp3` e os 5 de simulado ficaram.
- Intensidade pela sequência: 1º erro = erro comum, 2º = bronca
  pesada, 3+ = sequência de erros (frase própria nos 3 e nos 5
  seguidos); acerto comum, sequência em 3/5/10, e acertar depois de
  3+ erros = recuperação. Frase curta ocasional (~15%) nas reações
  comuns, respeitando a polaridade. **Nunca repete frase das últimas
  5 interações** quando há alternativa (frase de número fechado já
  usada cai para genérica da categoria).
- Abertura ao iniciar sessão com o modo ligado; se ficou 2+ dias sem
  treinar, fala de retorno (data guardada neste aparelho).
  Encerramento na tela de resultado conforme o desempenho (sem elogiar
  resultado ruim), com botão para ouvir. Simulado segue silencioso
  durante a prova, com a frase de resultado no fim. Voz continua
  desligada por padrão; um áudio por vez; MP3 que falhar cai para a
  voz do navegador; leitura da questão segue no navegador.
- Backend intocado. Testes da lógica **43/43** (contagens por
  categoria, mapa fala→áudio 85/85 sem órfãos, escalada de
  erros/acertos, recuperação, curta por polaridade, anti-repetição em
  200 + 1.000 sorteios, encerramento por desempenho, assinatura);
  ffprobe nos 85 (1,4–7,6 s); `npm run build` sem erro (rota `/`
  57,5 kB); servidor local servindo página e MP3s com 200.
- Deploy pelo caminho de sempre; nenhuma variável nova. Atenção ao
  subir: `frontend/public/comandante-voz/` inteira (agora com a
  subpasta `zero/`, 92 MP3 no total) precisa ir junto.
