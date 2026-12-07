# AI Crop Doctor | एआई फसल डॉक्टर

**Intelligent Crop Disease Detection & Bilingual Farmer Advisory Platform — Built for Smallholder Farmers in Bihar, India.**

> **Important Medical/Agronomic Disclaimer:** AI Crop Doctor provides **preliminary screening and educational support only** — NOT a confirmed laboratory diagnosis. Chemical pesticide dosages are **never** fabricated or guessed. Always verify with your district **Krishi Vigyan Kendra (KVK)**, Block Agriculture Officer, or the toll-free **Kisan Call Centre (`1800-180-1551`)** before applying any crop protection chemical.

---

## Core Capabilities

1. **Crop Photo Screening (Computer Vision)**
   - Upload or capture a leaf photo (JPEG / PNG / WEBP, max 10 MB) with automatic **EXIF / GPS metadata stripping** for farmer privacy.
   - **Unknown / Non-leaf / Blurry image rejection** via confidence threshold, Shannon entropy, Laplacian texture checks, and OpenCV foreground leaf contour segmentation.
   - **Two inference modes:**
     - **Trained Mode:** Automatically loads a PyTorch `.pth` checkpoint (`ResNet50`, `MobileNetV3-Large`, `MobileNetV3-Small`, or 4-block `CustomCropCNN`).
     - **Demo Mode (`model_mode="demo"`):** Clearly labelled default when no trained `.pth` checkpoint exists. Runs real OpenCV morphological leaf segmentation measuring green area, chlorosis (yellowing), brown/dark necrosis, rust pustules, and gray-white patches — confidence honestly capped at 86%.
   - Includes **5 curated Bihar sample crop leaf photos** (`data/samples/`) for instant 1-click evaluation.

2. **Hindi & English Agricultural AI Assistant (RAG + FAISS)**
   - Curated verified bilingual knowledge base (`data/knowledge_base/bihar_icar_knowledge.json`) sourced from **ICAR** (CPRI, IIRR, IIWBR, IIVR, IIMR, NRC Litchi Muzaffarpur), **RPCAU Pusa (Samastipur)**, **BAU Sabour (Bhagalpur)**, and **DPPQS**.
   - Recursive sentence-boundary document chunking + **FAISS (`IndexFlatIP`)** cosine vector search with bilingual Devanagari/Hinglish/English concept expansion.
   - Supports optional multilingual HuggingFace embeddings (`paraphrase-multilingual-MiniLM-L12-v2` via `USE_HF_EMBEDDINGS=true`) and optional OpenAI-compatible LLM generation (`OPENAI_API_KEY`), with offline-safe verified local RAG fallback.
   - **Safety guardrails:** detects dosage questions (refuses to invent `ml/L` concentrations and points to CIBRC labels + KVK), detects vague queries and asks for missing crop/district/symptom details, and attaches verified source citations to every answer.

3. **5-Agent LangGraph Monitoring Workflow (`POST /api/v1/monitor-field`)**
   - **Agent 1 — Image Analysis:** Validates binary image, sharpness, brightness, and runs OpenCV leaf segmentation.
   - **Agent 2 — Disease Classification:** Runs screening model + unknown/uncertain rejection.
   - **Agent 3 — Weather Monitoring:** Fetches live weather (Open-Meteo / OpenWeatherMap) or falls back honestly to Bihar district agro-climatic baseline; scores outbreak risks for Late Blight, Yellow Rust, Rice Blast, and Early Blight.
   - **Agent 4 — Agricultural Advisory (Conditional Route):** Confident detections route to ICAR RAG guidance; uncertain/low-confidence cases route to a cautious verification branch that withholds treatment guesses.
   - **Agent 5 — Farmer Notification:** Generates bilingual SMS/WhatsApp-ready alert payloads (configurable Twilio / WhatsApp Business API adapters) and holds high-impact alerts for **human KVK agronomist verification**.

4. **Mobile-First, Hindi-First Next.js Frontend (8 Pages)**
   - `/` **Home** · `/dashboard` **Farmer Dashboard** · `/upload` **Upload Crop Image** · `/results` & `/results/[id]` **Disease Results** · `/chat` **AI Chat Assistant** · `/history` **Disease History** · `/weather` **Weather & Alerts** · `/admin` **KVK Admin Dashboard**
   - Defaults to **Devanagari Hindi (`हिन्दी`)** with instant **`हिन्दी | EN`** switch, fixed mobile bottom navigation bar, Web Speech API optional voice input, and print-ready diagnostic reports.
   - All browser requests use **relative `/api/v1/...` URLs** proxied via Next.js `rewrites()` to FastAPI.

5. **Database, Auth & Security**
   - 7 core tables (`farmers`, `crops`, `fields`, `disease_detections`, `advisories`, `alerts`, `knowledge_documents`) defined in both **`database/schema.sql`** (PostgreSQL) and **SQLAlchemy 2.0 ORM** + **Alembic migrations** (`database/migrations/`). Works with PostgreSQL in production/Docker and SQLite zero-setup locally.
   - Salted PBKDF2-SHA256 password hashing, JWT role-based access (`farmer`, `agronomist`, `admin`), phone number masking (`******1234`), coarse district-level coordinates (2 decimal places), sliding-window per-IP rate limiting (`429` + `X-RateLimit-*` headers), upload magic-byte verification, path traversal guards, and zero `dangerouslySetInnerHTML`.

---

## Project Structure

```text
ai-crop-doctor/
├── data_preprocessing.py            # PlantVillage ETL, dedup, augmentation, leak-free split
├── baseline_ml.py                   # Random Forest + XGBoost/HistGBM handcrafted baseline
├── dags/
│   └── data_pipeline.py             # Apache Airflow daily ETL DAG
├── models/
│   ├── disease_catalog.py           # Bilingual disease catalog & 10 Bihar districts
│   └── cnn_model.py                 # ResNet50, MobileNetV3, CustomCNN, Trainer & Predictor
├── training/
│   └── train.py                     # CLI training, Optuna, W&B, confusion matrix, F1 report
├── agents/
│   ├── weather_service.py           # Bihar district weather & agronomic disease risk scorer
│   ├── farmer_advisory_agent.py     # Bilingual FAISS RAG assistant + safety guardrails
│   └── crop_monitoring_system.py    # 5-agent LangGraph StateGraph workflow
├── backend/
│   ├── config.py                    # Pydantic Settings environment config
│   ├── db.py                        # SQLAlchemy 2.0 engine/session (PostgreSQL & SQLite)
│   ├── models_db.py                 # 7 ORM table definitions
│   ├── security.py                  # JWT auth, rate limiter, EXIF strip, PII masking
│   ├── schemas.py                   # Pydantic v2 API contracts
│   ├── seed.py                      # Idempotent Bihar crops, ICAR KB & optional demo data
│   └── main.py                      # FastAPI app & all REST endpoints
├── database/
│   ├── schema.sql                   # PostgreSQL DDL, constraints, indexes, triggers & seeds
│   └── migrations/                  # Alembic migration scripts (0001_initial_schema.py)
├── data/
│   ├── knowledge_base/bihar_icar_knowledge.json
│   ├── metadata/class_mapping.json  # 38 PlantVillage + 4 Bihar cereal disease classes
│   ├── samples/                     # 5 realistic Bihar sample crop leaf images
│   └── uploads/                     # Runtime sanitized uploads (git-ignored)
├── frontend/                        # Next.js 14 + React 18 + TypeScript + Tailwind CSS
├── tests/                           # Pytest suite (ML, RAG, LangGraph, API, DB, security)
├── docs/problem_and_research.md     # Phase 1 problem statement & Bihar validation
├── alembic.ini
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-ml.txt
└── .env.example
```

---

## Quick Local Setup

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm
- Optional: PostgreSQL 16 (uses SQLite `data/crop_doctor.db` automatically if `DATABASE_URL` is unset)

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env to set a strong SECRET_KEY and optional OPENAI_API_KEY / DATABASE_URL
```

### 2. Backend (FastAPI)
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# (Optional) Apply Alembic migrations explicitly
alembic upgrade head

# Start API server (Swagger docs at http://localhost:8000/docs)
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

### 3. Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
# Opens at http://localhost:3000 (proxies /api/v1/* -> http://127.0.0.1:8000/api/v1/*)
```

### Optional Demo Accounts (when `SEED_DEMO_DATA=true`)
Configured in `.env.example` for local MVP evaluation only — **disable `SEED_DEMO_DATA` and rotate passwords in production**:
- **Farmer:** `ramesh.bihar@cropdoctor.in` / `Kisan@2026`
- **KVK Admin / Agronomist:** `admin@cropdoctor.in` / `AdminCrop@2026`

---

## REST API Endpoints

Interactive OpenAPI documentation is served at `/docs` (and `/api/docs` through the frontend proxy).

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/detect-disease` | Quick crop leaf screening (`file` or `sample_id`, `crop_hint`, `district`, `language`) |
| `POST` | `/api/v1/monitor-field` | Full **5-agent LangGraph** pipeline with weather risk, RAG advisory, alert & trace |
| `POST` | `/api/v1/ask-advisory` | Bilingual Hindi/English RAG agricultural assistant Q&A |
| `GET` | `/api/v1/detection-history` | Filterable, paginated screening archive (`/{id}`, `PATCH /{id}/verify`, `DELETE /{id}`) |
| `GET` | `/api/v1/alerts` | Bihar weather & crop disease alerts (`PATCH /{id}/read`) |
| `GET` | `/api/v1/weather/{district}` | District weather, 5-day trajectory & 4-disease outbreak risk matrix |
| `GET` | `/api/v1/health` | Live status of DB, model mode, FAISS RAG & LangGraph nodes |
| `POST` | `/api/v1/auth/register` | Farmer registration (PBKDF2 hashed password, masked phone, coarse coords) |
| `POST` | `/api/v1/auth/login` | JWT login returning bearer access token |
| `GET` | `/api/v1/auth/me` | Authenticated user profile |
| `GET` | `/api/v1/dashboard/summary` | KPI counts, crop & severity charts, weather & recent records |
| `GET` | `/api/v1/samples` | Curated Bihar sample leaf photos |
| `GET/POST` | `/api/v1/fields` | Farmer field plots management |
| `GET` | `/api/v1/admin/overview` | Role-gated KVK admin stats & pending human-verification queue |
| `GET/POST/DELETE` | `/api/v1/admin/knowledge` | Role-gated RAG corpus manager with live FAISS re-indexing |

---

## Model Training Instructions (PlantVillage + Indian Crops)

> **Never report unverified accuracy or train on test splits.** Both `data_preprocessing.py` and `training/train.py` enforce zero filepath overlap between train, validation, and held-out test splits.

### 1. Download Dataset
Download the **PlantVillage Dataset** (54,305 images, 38 classes) from Kaggle (`emmarex/plantdisease`) and place class subdirectories under `data/raw/plantvillage/<Class_Name>/*.jpg`. You may add Bihar cereal folders (`Rice___Leaf_Blast`, `Rice___Bacterial_Leaf_Blight`, `Rice___Brown_Spot`, `Wheat___Yellow_Rust`) from properly licensed ICAR / state university datasets.

### 2. Install Deep Learning Extras
```bash
pip install -r requirements-ml.txt
```

### 3. Preprocess & Validate Splits
```bash
python data_preprocessing.py \
  --raw-dir data/raw/plantvillage \
  --out-dir data/processed \
  --meta-dir data/metadata \
  --val-size 0.15 \
  --test-size 0.15
```

### 4. Train Classical ML Baseline (CPU, no PyTorch required)
```bash
# Quick synthetic pipeline smoke test (verifies code paths only):
python training/train.py --mode baseline --smoke-test --output-dir /tmp/baseline_smoke

# On real dataset:
python training/train.py --mode baseline --data-dir data/raw/plantvillage --output-dir models/checkpoints/baseline
```

### 5. Train Deep Learning CNN (ResNet50 or MobileNetV3)
```bash
# High-accuracy server model (ResNet50 transfer learning):
python training/train.py \
  --mode cnn \
  --backbone resnet50 \
  --data-dir data/raw/plantvillage \
  --epochs 30 \
  --batch-size 32 \
  --lr 1e-4 \
  --output-dir models/checkpoints

# Lightweight edge/mobile alternative (MobileNetV3-Small):
python training/train.py \
  --mode cnn \
  --backbone mobilenet_v3_small \
  --data-dir data/raw/plantvillage \
  --epochs 25 \
  --output-dir models/checkpoints

# Optional Optuna tuning + W&B tracking:
python training/train.py --mode cnn --backbone resnet50 --optuna-trials 15 --wandb
```

Once `models/checkpoints/best_model.pth` exists (and `torch`/`torchvision` are installed), restart the backend — it automatically switches from **Demo Mode** to **Trained Mode** (`trained_resnet50` / `trained_mobilenetv3`). Training exports `evaluation_report.json`, `classification_report.txt`, and `confusion_matrix_<backbone>.png` evaluated strictly once on the held-out test set.

---

## Testing

```bash
# Backend, DB, ML, RAG, LangGraph & Security tests
.venv/bin/pytest -v

# Database migration up/down verification
DATABASE_URL="sqlite:////tmp/alembic_check.db" .venv/bin/alembic upgrade head
DATABASE_URL="sqlite:////tmp/alembic_check.db" .venv/bin/alembic downgrade base

# Frontend TypeScript, Vitest & Production Build
cd frontend
npm run typecheck
npm test
npm run build
```

---

## Deployment Instructions

### Option A: Full Stack with Docker Compose (PostgreSQL + Redis + FastAPI + Next.js)
```bash
cp .env.example .env
# Set strong SECRET_KEY, POSTGRES_PASSWORD, SEED_DEMO_DATA=false for production
docker compose up --build -d
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`
- PostgreSQL auto-initializes from `database/schema.sql`.

### Option B: Vercel (Frontend + Optional Serverless Backend) or Render / Railway
1. **Backend (Recommended — Render / Railway Docker):** Deploy the repository root using `Dockerfile` on Render or Railway. Attach a managed PostgreSQL database and set `DATABASE_URL`, `SECRET_KEY`, `ALLOWED_ORIGINS`, `SEED_DEMO_DATA`, and optional `OPENAI_API_KEY` / `OPENWEATHER_API_KEY`. Run `alembic upgrade head` on release.
2. **Backend (Vercel Python Serverless):** Root `main.py` + `pyproject.toml` (`[tool.vercel] entrypoint = "main:app"`) + `vercel.json` allow deploying the FastAPI API directly from the repo root (runtime deps stay under Vercel's 500 MB cap; SQLite/uploads auto-fallback to `/tmp` when `VERCEL=1`, though a managed **PostgreSQL** `DATABASE_URL` is strongly recommended for persistence).
3. **Frontend (Vercel Next.js):** Import this repo into Vercel and set **Root Directory** to **`frontend`**. Set `BACKEND_INTERNAL_URL` to your deployed FastAPI origin (`https://your-api.onrender.com` or your Vercel backend URL). Next.js rewrites keep all browser calls cleanly routed through `/api/v1/*`.

### Optional External Integrations
- **LLM API:** Set `OPENAI_API_KEY` (and optional `OPENAI_BASE_URL` for OpenAI-compatible providers like Groq/Together/vLLM) to upgrade RAG synthesis from local extractive mode to generative LLM responses.
- **Multilingual Embeddings:** Install `sentence-transformers` and set `USE_HF_EMBEDDINGS=true`.
- **Live Weather:** Uses Open-Meteo by default when internet egress allows, or set `OPENWEATHER_API_KEY` for OpenWeatherMap.
- **SMS / WhatsApp Alerts:** Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` or `WHATSAPP_API_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`.

---

## License
MIT License — see [LICENSE](LICENSE).
