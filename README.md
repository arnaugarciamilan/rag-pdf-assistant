# DocChat · Chatea y estudia con tus PDFs

[![CI](https://github.com/arnaugarciamilan/rag-pdf-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/arnaugarciamilan/rag-pdf-assistant/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React_19-20232A?logo=react)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6B6B)
![Gemini](https://img.shields.io/badge/Gemini-4285F4?logo=google&logoColor=white)

**🚀 Demo en vivo: [docchat-fbbn.onrender.com](https://docchat-fbbn.onrender.com)**. Es el plan gratuito de Render: si lleva un rato sin visitas, la primera carga tarda alrededor de un minuto.

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/arnaugarciamilan/rag-pdf-assistant)

Asistente con RAG para conversar con tus apuntes, contratos o manuales y **estudiarlos**. Cada dato viene con su **cita verificable**: archivo, página y fragmento literal, que puedes abrir en el visor de PDF integrado con el texto resaltado.

![Chat con fuentes citadas](docs/screenshot-chat.png)

| Visor con la cita resaltada | Modo estudio: test |
|---|---|
| ![Visor de PDF](docs/screenshot-viewer.png) | ![Test](docs/screenshot-study.png) |

## Funcionalidades

### 💬 Chat con razonamiento
- Conversación natural con memoria del hilo («¿y el segundo punto?»).
- Un paso de **planificación** reescribe las preguntas de seguimiento como consultas autónomas y detecta la charla (saludos, agradecimientos), que no necesita búsqueda.
- Razona sobre el contenido (compara, resume, calcula plazos o importes) y distingue lo que **dice** el documento de lo que **se deduce**.
- Filtro por documentos y respuestas en Markdown.

### 🎓 Modo estudio
| Herramienta | Qué hace |
|---|---|
| **Flashcards** | Tarjetas con volteo 3D, «lo sabía / no lo sabía», repaso de las falladas, atajos de teclado y exportación a **Anki** |
| **Test** | Preguntas de opción múltiple con corrección al instante, explicación, nota final y revisión de fallos |
| **Resumen** | Resumen general, esquema navegable, secciones con ideas clave y conceptos destacados |
| **Glosario** | Términos con su definición según el documento y buscador sin acentos |

Puedes elegir cantidad, dificultad y un **tema concreto** (por ejemplo, «Tema 3»), y exportar cualquier resultado a Markdown.

### 📄 Visor de PDF con la cita
Al pulsar una fuente se abre el PDF en la página citada, con el fragmento **resaltado** (pdf.js). Tiene navegación, zoom y descarga, y se carga bajo demanda.

## Cómo se evitan las alucinaciones

1. **Recuperación semántica**: el texto se divide en chunks de unos 800 caracteres con 150 de solapamiento, sin cortar palabras ni mezclar páginas. Los embeddings `gemini-embedding-001` se guardan en ChromaDB con sus metadatos.
2. **Contexto acotado**: el modelo solo ve fragmentos numerados `[1]…[n]` y un prompt que le prohíbe aportar datos externos.
3. **Salida estructurada** (JSON validado con Pydantic). El modelo solo indica *qué fragmento* usa y una cita literal.
4. **Verificación en el servidor**: la cita debe aparecer **tal cual** en el fragmento; si no aparece, se muestra el texto real del fragmento. El archivo y la página salen siempre de los metadatos, **nunca** del modelo. El modo estudio aplica la misma garantía a cada tarjeta, pregunta y término.

## Arquitectura

```
┌──────────────────────┐        ┌──────────────────────────────────────────────┐
│ React + Vite + TS    │  HTTP  │ FastAPI                                      │
│  ├─ Chat             │ ─────▶ │  main.py          rutas + inyección de deps. │
│  ├─ Estudio          │        │  rag_service.py   ingesta, búsqueda, chat    │
│  └─ Visor (pdf.js)   │ ◀───── │  study_service.py flashcards/test/resumen/…  │
└──────────────────────┘        │  llm_client.py    Gemini: reintentos, JSON   │
                                │  text_utils.py    chunking, verificación     │
                                │  storage.py       PDF originales             │
                                └──────────┬───────────────────┬───────────────┘
                                           │                   │
                                    ChromaDB (vectores)    Gemini API
```

```
rag-pdf-assistant/
├── backend/
│   ├── main.py · rag_service.py · study_service.py · llm_client.py
│   ├── schemas.py · prompts.py · text_utils.py · storage.py · errors.py · config.py
│   ├── tests/                 # pytest con un doble de Gemini (sin gastar cuota)
│   ├── pyproject.toml         # configuración de ruff y pytest
│   ├── requirements.txt · requirements-dev.txt · Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/        # Sidebar, TopBar, ChatWindow, StudyView, PdfViewer…
│   │   │   └── study/         # FlashcardDeck, QuizRunner, SummaryView, GlossaryView
│   │   ├── lib/               # resaltado de citas, exportación
│   │   └── api.ts · types.ts · App.tsx
│   ├── eslint.config.js · Dockerfile · nginx.conf
├── Dockerfile                 # imagen única de producción (frontend + API)
├── render.yaml                # Blueprint de Render
├── docker-compose.yml
└── .github/workflows/ci.yml   # ruff + pytest, eslint + build, imágenes Docker
```

## Puesta en marcha

Necesitas una API key gratuita de Gemini: <https://aistudio.google.com/apikey>

### Opción A: Docker (lo más rápido)

```bash
cp backend/.env.example backend/.env    # y pon tu GEMINI_API_KEY
docker compose up --build
```

El frontend queda en <http://localhost:8080> y la API en <http://localhost:8000/docs>. Los datos persisten en el volumen `docchat-data`.

### Opción B: en local

Requisitos: Python **3.11+** y Node.js **20.19+**.

**Backend (Windows PowerShell)**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env          # edita .env y pon tu GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

**Backend (macOS / Linux)**
```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # edita .env y pon tu GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

**Frontend** (en otra terminal)
```bash
cd frontend
npm install
cp .env.example .env            # en Windows: copy .env.example .env
npm run dev                     # http://localhost:5173
```

### Opción C: desplegar en Render (gratis)

El repo incluye un **Blueprint** (`render.yaml`) que despliega todo como **un único servicio web gratuito**. Un `Dockerfile` en la raíz compila el frontend y FastAPI lo sirve junto a la API, en la misma URL y sin CORS.

1. Pulsa el botón **Deploy to Render** de arriba (o en Render: *New → Blueprint* y elige este repo).
2. Inicia sesión en Render con GitHub y pega tu `GEMINI_API_KEY` cuando te la pida.
3. Pulsa **Deploy Blueprint**. El primer build tarda unos minutos; la app queda en `https://docchat-XXXX.onrender.com`.

El Blueprint activa el **modo demo pública**:
- Cada navegador tiene un identificador anónimo (`X-Session-Id`) y **solo ve sus propios PDFs**: no puede listarlos, abrirlos, borrarlos ni consultarlos otro visitante.
- Hay límites para proteger tu cuota de Gemini: 3 PDFs por visitante, 40 páginas y 10 MB por PDF, 6 peticiones por minuto y un tope diario global. Todo se ajusta en `render.yaml`.

Ten en cuenta las limitaciones del plan gratuito de Render: el servicio se apaga tras 15 minutos sin visitas y tarda alrededor de un minuto en volver a arrancar; el disco es efímero, así que los PDFs subidos se borran en cada reinicio o redespliegue.

## Calidad

```bash
# Backend
cd backend
ruff check . && ruff format --check .
pytest                          # 49 tests: chunking, citas, API, chat, estudio, modo demo

# Frontend
cd frontend
npm run lint
npm run build                   # typecheck estricto + build
```

Los tests usan un **doble de Gemini** determinista (`tests/conftest.py`), así que no necesitan API key ni red. GitHub Actions ejecuta todo esto en cada push y construye las imágenes Docker.

## API

Documentación interactiva en `/docs` (Swagger).

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/health` | Estado, modelos y nº de chunks |
| `POST` | `/api/upload` | `multipart/form-data` con uno o varios `files` |
| `GET` | `/api/documents` | PDFs indexados (`has_file` indica si hay visor) |
| `GET` | `/api/documents/{id}/file` | PDF original |
| `DELETE` | `/api/documents/{id}` | Elimina vectores y archivo |
| `POST` | `/api/chat` | `{question, doc_ids?, history?}` → `{answer, sources[]}` |
| `POST` | `/api/study/flashcards` | `{doc_ids?, topic?, count, difficulty}` → `{cards[]}` |
| `POST` | `/api/study/quiz` | … → `{questions[]}` (opciones barajadas en el servidor) |
| `POST` | `/api/study/summary` | … → `{title, overview, sections[], key_concepts[]}` |
| `POST` | `/api/study/glossary` | … → `{terms[]}` (ordenado y sin duplicados) |

Cada fuente (`source`) tiene `{doc_id, filename, page_number, excerpt}`.

## Configuración (`backend/.env`)

| Variable | Por defecto | Notas |
|---|---|---|
| `GEMINI_API_KEY` | — | Obligatoria |
| `CHAT_MODEL` | `gemini-3.8-flash` | Modelo de chat y de estudio |
| `CHAT_FALLBACK_MODEL` | `gemini-3.5-flash-lite` | Modelo de reserva si el principal agota su cuota o está saturado (vacío = ninguno) |
| `EMBEDDING_MODEL` / `EMBEDDING_DIMENSIONS` | `gemini-embedding-001` / `768` | Si los cambias, borra `chroma_db/` |
| `TEMPERATURE` | `0.4` | Naturalidad del tono en el chat |
| `THINKING_LEVEL` | `medium` | Razonamiento de Gemini 3.x; se desactiva solo si el modelo no lo admite |
| `HISTORY_TURNS` | `10` | Mensajes previos que recuerda |
| `TOP_K` | `5` | Fragmentos por pregunta |
| `STUDY_MAX_CHARS` | `120000` | Texto máximo para el modo estudio (si se supera, se toma una muestra repartida por todo el documento) |
| `STUDY_TOPIC_CHUNKS` | `20` | Fragmentos usados cuando indicas un tema |
| `CHROMA_PATH` / `STORAGE_PATH` | `./chroma_db` / `./storage/pdfs` | Índice vectorial y PDF originales |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `150` | Caracteres |
| `MAX_UPLOAD_MB` | `25` | Tamaño máximo por PDF |
| `CORS_ORIGINS` | `http://localhost:5173,…` | Separados por comas |
| `DEMO_MODE` | `false` | Aísla a cada visitante por `X-Session-Id` y activa los límites |
| `MAX_DOCS_PER_SESSION` / `MAX_PAGES_PER_DOC` | `3` / `0` | Límites de la demo (`0` = sin límite) |
| `RATE_LIMIT_PER_MINUTE` / `DAILY_REQUEST_CAP` | `0` / `0` | Peticiones al modelo por visitante y minuto / tope diario global |
| `STATIC_DIR` | — | Carpeta con el frontend compilado para servirlo desde FastAPI (la usa el `Dockerfile` raíz) |

## Problemas frecuentes

- **`404 … model not found`**: el modelo se ha retirado. Cambia `CHAT_MODEL` o `EMBEDDING_MODEL` por uno vigente.
- **`429` / cuota agotada**: la capa gratuita limita las peticiones por minuto. El backend reintenta con *backoff*. El modo estudio con documentos largos consume más.
- **«El PDF original no está disponible»** en el visor: el documento se subió antes de la versión 2.0. Vuelve a subirlo.
- **«No se encontró texto extraíble»**: el PDF es una imagen escaneada. Pásale OCR antes (por ejemplo con `ocrmypdf`).
- **Error de CORS**: añade la URL del frontend a `CORS_ORIGINS`.

## Próximos pasos

- Respuestas en streaming (SSE).
- Historial de conversaciones persistente.
- Repetición espaciada real (SM-2) para las flashcards.
