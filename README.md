# Radar de Ofertas — Inteligência de Preços de Supermercados

Sistema full-stack + pipeline de IA que coleta tabloides/panfletos de supermercados locais (via Instagram/Facebook ou upload manual), extrai produtos e preços com **Gemini Vision (Structured Outputs)**, normaliza itens entre mercados diferentes (`pgvector` + matching híbrido), acompanha a **evolução histórica dos preços** e otimiza sua **lista de compras**.

---

## Arquitetura do Sistema

```mermaid
flowchart LR
    Cron["GitHub Actions (2x/semana)"] -->|POST /admin/pipeline/run| API["FastAPI Backend (Render)"]
    Apify["Apify Instagram/FB Adapter"] --> API
    Upload["Upload Manual /admin"] --> API
    API -->|Imagens| Storage["Flyer Storage"]
    API -->|Carrossel completo| Gemini["Gemini 2.5 Flash (Structured Output)"]
    Gemini -->|JSON| Norm["Unit Pricing + Product Matcher (pgvector + fuzzy)"]
    Norm -->|Confiança >= 85%| DB[("PostgreSQL + pgvector (Neon/Supabase)")]
    Norm -->|Casos ambíguos| Queue["Fila de Revisão /admin"]
    DB --> Web["Next.js App (Vercel)"]
```

### Principais desafios de domínio resolvidos
Analisando tabloides reais de supermercados regionais, o pipeline trata automaticamente:
1. **Carrosséis com contexto dividido:** Propaga nome do mercado e validade da página 1 para as páginas seguintes.
2. **Múltiplas validades na mesma página:** Suporta validades por seção/item (ex: *"Quinta e Sexta"* vs *"Fim de semana"*).
3. **Preços duplos distintos:** Separa **De/Por** (preço aberto a todos), **Clube/Cartão/App** (`conditional_price`) e ignora **parcelamentos de bazar** (`6x R$ 17,49`).
4. **Células agrupadas (Hortifruti):** Desdobra caixas com vários produtos em um único preço (ex: *"Alho Cada 100g, Laranja Pera Rio, Melancia kg"*).
5. **Packs e Combos:** Calcula o preço unitário real de fardos (`Pack c/ 12 = R$ 35,88 -> R$ 2,99/un`) e combos (`Na compra de 5: R$ 10,00 -> R$ 2,00/un`), além de normalizar **`R$/kg`** e **`R$/L`**.
6. **Lista de compras transparente:** Como tabloides mostram apenas itens em promoção, o otimizador ranqueia mercados por cobertura (*"4 de 6 itens em oferta"*) e calcula a divisão mais econômica entre 2 mercados.

---

## Rodando localmente (Docker Compose)

```bash
docker compose up --build
```
- **Frontend:** http://localhost:3000
- **API & Swagger:** http://localhost:8000/docs
- **Login `/admin` padrão:** `admin` / `admin123`

### Rodando sem Docker (Desenvolvimento rápido com SQLite)
```bash
# 1. Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python -m app.scripts.seed_demo
uvicorn app.main:app --reload

# 2. Frontend (outro terminal)
cd frontend
npm install
npm run dev
```

### Testando extração real com Gemini Vision nos tabloides de exemplo
```bash
cd backend
GEMINI_API_KEY=sua_chave .venv/bin/python -m app.scripts.test_flyer_extract ../samples/simoni_p1.png ../samples/simoni_p2.png
```

---

## Deploy gratuito na nuvem (Render + Vercel + Neon/Supabase)

1. **Banco PostgreSQL (`pgvector`):** Crie um projeto gratuito no **Neon** ou **Supabase** e copie a `DATABASE_URL` padrão (`postgresql://...` — o backend converte automaticamente para `postgresql+psycopg://`).
2. **Backend (Render):** Importe o repositório no Render via **New + → Blueprint** (lê [`render.yaml`](./render.yaml)). Configure `DATABASE_URL`, `ADMIN_PASSWORD` e, quando quiser coletar tabloides reais, `GEMINI_API_KEY` e `APIFY_TOKEN`. Na primeira inicialização ele roda `alembic upgrade head` + `seed_demo` automaticamente.
3. **Frontend (Vercel):** Importe o repositório na Vercel com **Root Directory** = `frontend` e defina `BACKEND_URL=https://sua-api.onrender.com`.
4. **Cron semanal (GitHub Actions):** Nos *Secrets* do repositório GitHub, adicione `BACKEND_URL` e `PIPELINE_API_KEY` para ativar [`.github/workflows/weekly-scrape.yml`](./.github/workflows/weekly-scrape.yml).
