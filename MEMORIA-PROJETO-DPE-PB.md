# Memória do projeto — DPE-PB Questões (bancoQ+)

> Documento de continuidade. Cole este arquivo inteiro em outra IA para ela retomar o projeto do ponto onde parou.
> **Não inclua senhas, chaves ou strings de conexão reais neste arquivo nem no chat.**

---

## 1. Objetivo

App web pessoal para estudar para o concurso da **Defensoria Pública do Estado da Paraíba (DPE-PB)**, cargo **Técnico da Defensoria – sem especialidade (A01)**, banca **FCC**.

Funcionalidades desejadas:
- Importar PDF/DOCX/imagem de simulados e transformá-los em **questões estruturadas** (enunciado, alternativas A–E, gabarito, comentário, base legal).
- Resolver questões com **cronômetro de 3 min por questão**, que **só começa depois de clicar em "Iniciar"**.
- Após responder: feedback visual, **2 segundos depois** aparece o **gabarito comentado**; **avanço manual** para a próxima.
- Poder **voltar à questão anterior**.
- Painel, acervo e desempenho por disciplina.

Usuário: fala português do Brasil, não é desenvolvedor experiente (precisa de passo a passo pelo navegador, sem terminal). Mora em João Pessoa/PB.

---

## 2. Arquitetura e hospedagem (estado atual)

| Camada | Tecnologia | Onde está |
|---|---|---|
| Front-end | Next.js 14.2.29 (App Router), React 18, Tailwind 3, lucide-react | **Vercel** — `https://bancoiq.vercel.app` |
| Back-end | FastAPI + SQLAlchemy 2 + psycopg 3 | **Render** (Web Service, Docker, plano grátis) — `https://bancoiq.onrender.com` |
| Banco | PostgreSQL | **Supabase** (projeto "Bancoq+", região us-east-1) via **Session pooler** (IPv4) |
| Código | Repositório GitHub (`jonathansantiagoDEV/bancoiq-…`), branch `main` | pastas `backend/` e `frontend/` na raiz |

### Variáveis de ambiente (apenas nomes)
**Render (backend):**
- `DATABASE_URL` = `postgresql+psycopg://postgres.<PROJECT_REF>:<SENHA>@aws-2-us-east-1.pooler.supabase.com:5432/postgres`
  - Prefixo **obrigatório** `postgresql+psycopg://`.
  - Senha só com **letras e números** (caracteres como `#`, `$`, `@`, `/`, `:`, `%` quebram a URL).
  - Usar **Session pooler** (porta 5432). A "Direct connection" do Supabase é IPv6 e não funciona no Render grátis.
- `CORS_ORIGINS` = `https://bancoiq.vercel.app` (sem barra no final; aceita lista separada por vírgula). Além disso, `cors_origin_regex` já libera `https://*.vercel.app`.
- Render define `PORT` sozinho (o Dockerfile usa `${PORT:-8000}`; nos logs apareceu 10000).

**Vercel (frontend):**
- `NEXT_PUBLIC_API_URL` = `https://bancoiq.onrender.com` (sem barra no final). Variáveis `NEXT_PUBLIC_*` só entram no **build**: depois de alterar, é preciso **Redeploy**.
- Root Directory do projeto na Vercel: `frontend`.

**Render – configuração do serviço:** Root Directory `backend`, Runtime `Docker`.

---

## 3. Estrutura de arquivos

```
README.md  docker-compose.yml  .env.example
backend/
  Dockerfile              # python:3.12-slim + tesseract-ocr + tesseract-ocr-por
  requirements.txt        # fastapi, uvicorn[standard], sqlalchemy, psycopg[binary], pydantic-settings,
                          # python-multipart, PyMuPDF, python-docx, Pillow, pytesseract
  app/
    main.py               # rotas da API
    config.py             # Settings (database_url, upload_dir, max_upload_mb=40, cors_origins, cors_origin_regex)
    database.py           # engine/sessão
    models.py             # SourceFile, Question, Attempt
    schemas.py            # QuestionOut, AttemptIn, ImportOut, SourceOut, StatsOut, SubjectStat
    services/ingestion.py # extração de texto (PDF via PyMuPDF, DOCX, imagem via OCR pytesseract lang="por")
    services/parsing.py   # texto -> questões (heurístico)
frontend/
  app/page.tsx            # app inteiro em um componente (5 telas)
  app/layout.tsx  app/globals.css  (classes custom: correct-pulse, wrong-pulse, flip-in)
  package.json  next.config.mjs  tailwind.config.ts  tsconfig.json  postcss.config.mjs
```

Tabelas (criadas automaticamente por `Base.metadata.create_all` ao iniciar; **não há migrations** — alterar colunas exige migração manual ou recriar tabelas):
- `source_files` (arquivo importado, `extracted_text`, `sha256`, `status`)
- `questions` (`subject`, `topic`, `statement`, `option_a..e`, `correct_option`, `explanation`, `legal_basis`, `answer_verified`, `source_file_id`, `source_question_number`)
- `attempts` (`question_id`, `selected_option`, `is_correct`, `elapsed_seconds`, `timed_out`)

`owner_id` está fixo em `"local-dev"` (não há login; app de uso pessoal).

---

## 4. API (backend)

| Método | Rota | O que faz |
|---|---|---|
| GET | `/health` | `{"status":"ok","service":"dpe-pb-questoes"}` |
| POST | `/imports` | Recebe arquivo (multipart `file`), salva, extrai texto, **cria as questões**. Se o arquivo já existe (SHA-256) e tem 0 questões, reprocessa. |
| GET | `/imports` | Lista arquivos com contagem de questões |
| POST | `/imports/{id}/parse` | Reprocessa o texto e **recria** as questões do arquivo (apaga as antigas e as tentativas delas) |
| GET | `/imports/{id}/preview?start=&chars=` | Devolve trecho do texto extraído (depuração do parser) |
| GET | `/questions` | Lista questões |
| POST | `/attempts` | Registra tentativa |
| GET | `/stats` | Totais, taxa de acerto, tempo médio e acerto por disciplina |

---

## 5. Front-end (`page.tsx`)

Cinco telas controladas por estado `view` (menu lateral clicável):
1. **Painel** — totais, taxa de acerto, tempo médio, questões por disciplina.
2. **Resolver questões** — tela inicial com filtro de disciplina e botão **Iniciar**; cronômetro só roda com `started && !finished && phase==="answering"`; fases `answering → feedback (2 s) → comment`; botões **Anterior** / **Próxima**; tela de sessão concluída; botão "Encerrar sessão".
3. **Meu acervo** — lista de arquivos (com **Reprocessar questões**) e lista das questões (clicar abre a questão).
4. **Importar materiais** — upload.
5. **Desempenho** — acerto por disciplina (vem de `/stats`).

Detalhes:
- Se a API não tem questões, usa 2 questões **demo** (ids negativos) com aviso amarelo; **tentativas de demo não são enviadas ao backend**.
- Voltar a uma questão já respondida mostra direto o gabarito comentado (`answersMap`).
- Alternativas vazias (ex.: alternativa E ausente) não são exibidas.
- Mensagem de erro de rede mostra a URL da API tentada e lembra de `NEXT_PUBLIC_API_URL`/CORS.

---

## 6. Parser (`services/parsing.py`)

Formato do PDF do usuário (`simulado-300-questoes-dpepb.pdf`, 93 páginas, gerado com ReportLab, texto extraível, 381 055 caracteres):

- **Parte I (001–100)** Legislação/Institucional e **Parte II (101–300)** Específicas, cada questão assim:
  ```
  QUESTÃO 001 | Constituição Federal - Art. 134 e Autonomia
  <enunciado em várias linhas>
  A) ...  B) ...  C) ...  D) ...  E) ...
  ```
- **Parte III**: "MATRIZ DE RESPOSTAS RÁPIDAS" (`Q001: B  Q002: B …`) e depois comentários:
  ```
  QUESTÃO 001 - TÓPICO: Constituição Federal - Art. 134 e Autonomia | GABARITO: B
  Gabarito: B. <texto do comentário, com base legal>
  ```
- Cabeçalho repetido em todas as páginas (`SIMULADO INTEGRAL 300 QUESTÕES FCC - DPE-PB TÉCNICO …`) e rodapé `… Página N`.

Como o parser trabalha:
1. Limpa o texto: remove rodapés `Página N`, cabeçalhos repetidos **em maiúsculas** (≥ 8 vezes), linhas `(QUESTÕES 001 A 100)`; linhas `PARTE I/II/III…` viram marcador de fim de seção.
2. Detecta inícios de questão em **sequência estrita** 1, 2, 3… (primeiro exigindo a palavra "QUESTÃO"; se falhar, só números).
3. Se o separador é `|`, o resto da linha é "Disciplina - Tópico" (divide no primeiro ` - `).
4. Alternativas A–E em ordem; linhas seguintes continuam a alternativa.
5. Detecta uma **segunda sequência** (comentários, recomeçando em QUESTÃO 1) e extrai gabarito + comentário.
6. Gabarito: prioridade **cabeçalho do comentário > matriz `Qnnn: X` > tabela final > inline "Gabarito: X"**.
7. `legal_basis` = primeira citação "Art. N, § …" do comentário.

**Resultado validado no PDF real:** 300/300 questões, 300 com gabarito, 300 com comentário, 5 alternativas em todas, nenhuma com rodapé/cabeçalho misturado, matriz e cabeçalhos de gabarito sem divergência. Testado com texto de `pdftotext` (com e sem `-layout`); **não** foi testado com PyMuPDF real nem com a API rodando (ver pendências).

Se outro formato de simulado for usado, o caminho para depuração é `GET /imports/{id}/preview` para ver o texto bruto e ajustar as regex.

---

## 7. Histórico do que foi feito (cronologia resumida)

1. Diagnóstico inicial: "Failed to fetch" porque o front na Vercel apontava para `http://localhost:8000` (sem `NEXT_PUBLIC_API_URL` e sem backend publicado).
2. Adicionado botão **Anterior**, CORS configurável por variável, mensagem de erro melhor, `Dockerfile`.
3. Criado banco no Supabase (Session pooler) e serviço no Render. Problemas resolvidos no caminho:
   - Senha com `#`/`$`/`*` e prefixo da URL → usar senha só alfanumérica.
   - `ModuleNotFoundError: pytesseract` → incluído em `requirements.txt` e instalado `tesseract-ocr` + `tesseract-ocr-por` no Dockerfile.
   - `Root directory "backend" does not exist` → o repositório precisa ter `backend/` na raiz (ou ajustar o Root Directory no Render).
4. Upload do PDF passou a funcionar (381 055 caracteres extraídos).
5. Corrigidos: menu lateral estático (agora 5 telas), timer iniciando sozinho (agora exige "Iniciar"), questões não criadas a partir do arquivo (parser + endpoints).
6. Parser ajustado ao formato real do PDF (`QUESTÃO 001 | …`, matriz `Qnnn: X`, comentários na Parte III).

---

## 8. Pendências / próximos passos sugeridos

- **Confirmar em produção** (último passo): após atualizar `parsing.py` no GitHub e o Render redeployar, clicar em **Meu acervo → Reprocessar questões** e verificar a mensagem "300 questões criadas (300 com gabarito, 300 com comentário)". O backend novo (`main.py`, `schemas.py`, `parsing.py`) e o `page.tsx` novo **nunca rodaram de verdade** no ambiente de desenvolvimento (sem FastAPI/Node instalados lá); só houve compilação Python e checagem de sintaxe TSX. Esperar possíveis erros de tipo no `next build` ou de SQL em `/stats` e corrigir pelos logs.
- **Segurança:** a senha do banco foi colada em chat/prints durante o processo → **redefinir a senha no Supabase** (Project Settings → Database) e atualizar `DATABASE_URL` no Render. Não commitar `.env`.
- **Armazenamento no Render grátis:** o disco é efêmero (PDFs em `storage/uploads` somem ao reiniciar). O texto extraído e as questões ficam no Postgres, então isso não afeta o uso; para guardar o PDF original, migrar para Supabase Storage/S3. O serviço grátis também "dorme" (primeira requisição leva ~50 s).
- **Projeto Supabase compartilhado:** o projeto se chama "Bancoq+"; conferir se já havia tabelas `questions`/`attempts` de outro uso (colisão de nomes). Se houver, criar projeto separado.
- **Qualidade do conteúdo do PDF (não é bug do app):** só ~30 enunciados-modelo/comentários distintos se repetem com "Item N" trocado; 267 das 300 respostas do gabarito são "A". O usuário deve revisar o conteúdo jurídico; o sistema só reproduz o que o arquivo traz (`answer_verified` é `true` quando há gabarito, mas não é validação jurídica).
- Ideias futuras: login/multiusuário (hoje `owner_id` fixo), migrations (Alembic), revisão de questões erradas / caderno de erros, filtro por tópico, modo simulado completo com tempo total, OCR para PDFs escaneados com pré-visualização antes de salvar, exportar desempenho.

---

## 9. Regras de comportamento acordadas com o usuário

- Responder em **português do Brasil**, passo a passo, indicando cliques/menus (ele usa Render, Vercel, Supabase e GitHub pelo navegador).
- Nunca pedir nem repetir senhas/chaves; lembrá-lo de ocultar valores em prints (ícone do olho nas variáveis do Render).
- Ser honesto sobre o que foi testado e o que não foi.
- Cronômetro: 3 min/questão; correção 2 s após responder; avanço manual; **nada de contagem automática antes de "Iniciar"**.


---

## 10. Importação universal (dez/2026)

Pedido do usuário: qualquer arquivo (PDF, Word, foto, TXT…) deve virar só **questões + gabarito**, padronizadas.

- `services/ingestion.py`: PDF com texto (ordem de leitura) e **PDF escaneado com OCR por página**; DOCX (parágrafos + tabelas, recupera numeração automática do Word); DOC antigo (antiword se houver, senão recuperação do binário); ODT; RTF; TXT/MD/CSV; HTML; fotos JPG/PNG/WEBP/TIFF/BMP/GIF/**HEIC** (endireita pela orientação do celular, cinza, amplia, OCR).
- `services/normalize.py`: padroniza o texto (ligaduras, hifenização, `(A)`/`a)`/`A -` → `A)`, alternativas na mesma linha separadas, `Questão nº 5`/`Q5` → `QUESTÃO 5`).
- `services/parsing.py` (reescrito, mantém o formato antigo): numeração que começa em qualquer número, questões anuladas (pulos), seções que recomeçam em 1, Certo/Errado (vira A) Certo / B) Errado), gabarito inline/matriz/tabela/colunas/comentários, gabarito "X/anulada" = sem gabarito.
- `services/ai_extract.py` + `services/pipeline.py`: se `ANTHROPIC_API_KEY` estiver no Render, quando o leitor automático não encontra questões ou acha gabarito para menos de 80% delas (e sempre para fotos), o texto/imagem vai para a IA, que devolve JSON. A IA é instruída a **não inventar gabarito**. `AI_MODE` = auto | always | never; `ANTHROPIC_MODEL` configurável.
- `main.py`: reenviar um arquivo que tinha gerado 0 questões relê o arquivo do zero; "Reprocessar" relê o texto se o arquivo ainda estiver no disco; reprocessar sem achar nada não apaga questões existentes.
- Testado localmente (FastAPI TestClient + SQLite) com 8 arquivos de exemplo: formato antigo, prova FCC começando na 21 com gabarito em colunas, DOCX com alternativas na mesma linha, DOCX com numeração automática, Certo/Errado em tabela e inline, foto e PDF escaneado. A parte de IA foi testada só com respostas simuladas (sem chave real).
