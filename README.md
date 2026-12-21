# Editalize

Plataforma gratuita de estudo para **qualquer concurso**: você monta o edital
do seu concurso (matérias e tópicos) e estuda com questões comentadas, lei
seca com marcador, revisões espaçadas, simulados e modo offline. Conta nova
começa zerada, sem presumir concurso, horas, data ou cargo; presets prontos
(ex.: DPE-PB) são só exemplos de edital já mapeado.

No ar em https://bancoiq.vercel.app/ (a URL e as chaves internas `bancoiq_*`
são herdadas do nome antigo, BancoIQ, e são mantidas de propósito para não
apagar progresso, login nem o pacote offline de quem já usa).

## Stack

- Front-end: Next.js (App Router), React, TypeScript, Tailwind CSS — Vercel
- API: FastAPI, SQLAlchemy 2, PostgreSQL — Render (`backend/`)
- Importação: PDF (PyMuPDF), DOCX (python-docx), imagens (Pillow + OCR
  opcional via Tesseract), com revisão assistida
- Autenticação: conta própria e login Google via Supabase (opcional)

## Estrutura

- `frontend/`: interface web (landing, Hoje, questões, lei seca, revisões,
  simulados, planejamento, offline/PWA).
- `backend/`: API, modelos, serviços e dados embutidos (acervo, catálogo de
  provas oficiais, lei seca). **É este o backend em produção.**
- `app/` e o `Dockerfile`/`requirements.txt` da raiz: esqueleto inicial do
  MVP, sem uso desde o primeiro commit — não usar como referência nem deploy.
- `docker-compose.yml`: PostgreSQL local para desenvolvimento.

## Executar localmente

1. Copie `.env.example` para `.env` na raiz e configure os valores.
2. Banco: `docker compose up -d db`
3. API:

   ```bash
   cd backend
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload
   ```

4. Front-end:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

API em `http://localhost:8000` (documentação em `/docs`);
front-end em `http://localhost:3000`.

## Regras que não mudam

- Gabarito nunca é inventado: sem gabarito oficial/confiável, a questão vai
  para curadoria/revisão, nunca entra como certa.
- Grifar palavra numa alternativa nunca responde a questão; confirmar é
  sempre um ato separado.
- Progresso, grifos e revisões de cada conta são preservados entre aparelhos
  e deploys; chaves internas de armazenamento (`bancoiq_*`) e o nome do cache
  offline não são renomeados sem migração.
- Provas anteriores embutidas em `backend/app/data/provas/` são versões
  filtradas de cadernos oficiais da FCC, com a URL oficial registrada em
  `backend/app/data/catalogo-provas-fcc.json`; os direitos sobre os cadernos
  são da banca organizadora.
