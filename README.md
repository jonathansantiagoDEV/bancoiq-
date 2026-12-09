# DPE-PB Questões

MVP inicial de uma plataforma pessoal de preparação para DPE-PB, com arquitetura preparada para múltiplos usuários.

## Stack
- Front-end: Next.js App Router, React, TypeScript, Tailwind CSS
- API: FastAPI, SQLAlchemy 2, PostgreSQL
- Arquivos: armazenamento local no desenvolvimento; adaptável para Supabase Storage/S3
- Importação: PDF (PyMuPDF), DOCX (python-docx), imagens (Pillow + OCR opcional via Tesseract)
- Autenticação: camada preparada para JWT; implementar provedor antes de disponibilizar publicamente.

## Estrutura
- `frontend/`: interface web e fluxo de resolução com 3 minutos, feedback de 2 segundos, card comentado e avanço manual.
- `backend/`: API, modelos e serviço inicial de importação.
- `docker-compose.yml`: PostgreSQL local.

## Executar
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

API em `http://localhost:8000`; documentação em `/docs`.
Front-end em `http://localhost:3000`.

## Importante sobre a importação
O MVP cria o fluxo de ingestão e armazena o arquivo original. A extração de texto é automatizada para PDF e DOCX; OCR de imagens exige Tesseract instalado e configurado. A conversão de texto em questões e o vínculo de gabaritos são etapas assistidas: resultados ambíguos devem ficar pendentes de revisão, nunca receber gabarito inventado. A integração com modelo de IA deve ser feita no servidor, com chave em variável de ambiente, validação de saída e registro de origem.

## Regras de resolução
- Cada questão tem limite de 180 segundos.
- Ao responder, bloqueia novas escolhas.
- Exibe feedback verde/vermelho por 2 segundos.
- Em seguida, mostra card com alternativa correta e comentário.
- Só avança quando o usuário clicar em “Próxima questão”.
- O tempo esgotado registra questão como não respondida e mostra o gabarito, se conhecido.

## Próximos passos técnicos
1. Implementar autenticação e isolamento por usuário.
2. Finalizar parser robusto por layouts de prova e gabaritos separados.
3. Implementar OCR em worker assíncrono (Celery/RQ) para arquivos grandes.
4. Adicionar deduplicação por hash normalizado de enunciado.
5. Implementar testes automatizados, trilha de auditoria e backup.
6. Adicionar geração de questões inéditas em perfil FCC com validação humana.
