# DocChat · Asistente RAG sobre PDFs con citas exactas

Sube uno o varios PDF (apuntes, contratos, manuales) y chatea con ellos. Las respuestas se basan **únicamente** en tus documentos e incluyen **citas verificables**: archivo, número de página y fragmento literal.

![stack](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white) ![stack](https://img.shields.io/badge/React-20232A?logo=react) ![stack](https://img.shields.io/badge/ChromaDB-FF6B6B) ![stack](https://img.shields.io/badge/Gemini-4285F4?logo=google&logoColor=white)

![DocChat en modo claro](docs/screenshot-light.png)

## Características

- **Ingesta multi-PDF**: extracción página a página con PyMuPDF y chunking de unos 800 caracteres con 150 de solapamiento, sin cortar palabras y sin mezclar páginas, para que la cita siempre apunte a la página correcta.
- **Búsqueda semántica** con ChromaDB persistente (`./chroma_db`) y embeddings `gemini-embedding-001`, usando tareas asimétricas (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`).
- **Control de alucinaciones**:
  - El system prompt restringe al modelo al contexto recuperado y fija una respuesta exacta para los casos sin información.
  - La salida es estructurada (JSON validado con Pydantic).
  - **Las citas se comprueban en el servidor**: el LLM solo indica qué fragmento usó y una cita literal. El backend confirma que esa cita existe tal cual en el chunk (si no, muestra el texto real del chunk). El archivo y la página salen siempre de los metadatos, nunca del modelo.
- **Conversación natural con razonamiento**:
  - Recuerda el hilo de la conversación y entiende referencias como «¿y el segundo?».
  - Antes de buscar, un paso de planificación reescribe la pregunta con el contexto y detecta la charla (saludos, agradecimientos), que no necesita búsqueda.
  - Razona sobre el contenido: compara, resume, calcula plazos o importes y explica consecuencias, distinguiendo lo que dice el documento de lo que se deduce.
- **Filtrado por documento**: puedes elegir sobre qué PDFs preguntar.
- **UI estilo SaaS** con modo claro y oscuro, drag & drop, Markdown, tarjetas de fuentes desplegables, skeletons y errores con opción de reintentar.

## Arquitectura

```
┌──────────────┐  multipart   ┌────────────────────────────────────────────┐
│  React/Vite  │ ───────────▶ │ POST /api/upload                           │
│  (5173)      │              │  PyMuPDF → chunks → Gemini embeddings      │
│              │              │  → ChromaDB {doc_id, filename, page, idx}  │
│              │  JSON        │                                            │
│              │ ───────────▶ │ POST /api/chat                             │
│              │              │  embed(pregunta) → top-k=5 (filtro doc_ids)│
│              │ ◀─────────── │  → Gemini (JSON schema) → verificación     │
│              │ answer+sources│    de citas literales → respuesta          │
└──────────────┘              └────────────────────────────────────────────┘
```

```
rag-pdf-assistant/
├── backend/
│   ├── main.py            # Rutas FastAPI, CORS, mapeo de errores a HTTP
│   ├── rag_service.py     # Extracción, chunking, embeddings, ChromaDB, LLM
│   ├── schemas.py         # Modelos Pydantic v2 (API + salida del LLM)
│   ├── config.py          # Ajustes vía .env
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── App.tsx, api.ts, types.ts
        └── components/  Sidebar.tsx · ChatWindow.tsx · SourceCard.tsx
```

## Requisitos

- Python **3.11+**
- Node.js **20.19+** (o 22+) y npm
- Una API key gratuita de Gemini: <https://aistudio.google.com/apikey>

## Puesta en marcha en local

### 1. Backend

**Windows (PowerShell)**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edita .env y pon tu GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

**macOS / Linux**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edita .env y pon tu GEMINI_API_KEY
uvicorn main:app --reload --port 8000
```

Comprueba que responde en <http://localhost:8000/api/health>. La documentación interactiva está en <http://localhost:8000/docs>.

> Si PowerShell bloquea `Activate.ps1`, ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 2. Frontend (en otra terminal)

```bash
cd frontend
npm install
cp .env.example .env      # en Windows: copy .env.example .env
npm run dev
```

Abre <http://localhost:5173>, arrastra un PDF y empieza a preguntar.

## API

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/health` | Estado, modelos activos y nº de chunks indexados |
| `POST` | `/api/upload` | `multipart/form-data` con uno o varios `files`. Devuelve `{documents, errors}` |
| `GET` | `/api/documents` | Lista los PDFs indexados |
| `DELETE` | `/api/documents/{doc_id}` | Elimina un PDF y sus vectores |
| `POST` | `/api/chat` | `{question, doc_ids?, history?}` → `{answer, sources[{filename, page_number, excerpt}]}` |

Ejemplo:
```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuál es el plazo de preaviso?"}'
```

## Configuración (`backend/.env`)

| Variable | Por defecto | Notas |
|---|---|---|
| `GEMINI_API_KEY` | — | Obligatoria |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | `text-embedding-004` se retiró en enero de 2026 |
| `EMBEDDING_DIMENSIONS` | `768` | 768, 1536 o 3072. **Si lo cambias, borra `chroma_db/`** |
| `CHAT_MODEL` | `gemini-3.5-flash-lite` | Puedes usar cualquier modelo Gemini más reciente |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `800` / `150` | Caracteres |
| `TOP_K` | `5` | Fragmentos recuperados por pregunta |
| `HISTORY_TURNS` | `10` | Mensajes previos que recuerda el asistente |
| `TEMPERATURE` | `0.4` | Naturalidad del tono (los datos siguen saliendo solo de los PDFs) |
| `THINKING_LEVEL` | `medium` | Razonamiento de Gemini 3.x. Si el modelo no lo admite, se desactiva solo |
| `MAX_UPLOAD_MB` | `25` | Tamaño máximo por PDF |
| `CORS_ORIGINS` | `http://localhost:5173,...` | Separados por comas |

## Problemas frecuentes

- **`404 ... model not found`**: el modelo configurado se ha retirado. Cambia `CHAT_MODEL` o `EMBEDDING_MODEL` en `.env` por uno vigente (consulta la página de *deprecations* de la API de Gemini).
- **`429` / cuota agotada**: la capa gratuita limita las peticiones por minuto. El backend reintenta automáticamente con *backoff*. Con PDFs grandes, súbelos de uno en uno.
- **"No se encontró texto extraíble"**: el PDF es una imagen escaneada. Pásale OCR antes (por ejemplo con `ocrmypdf`).
- **Error de CORS**: comprueba que la URL del frontend está en `CORS_ORIGINS` y que `VITE_API_URL` apunta al backend.

## Ideas de mejora

- Streaming de la respuesta (SSE)
- Visor de PDF que resalte el fragmento citado
- Re-ranking de los fragmentos recuperados y búsqueda híbrida (BM25 + vectores)
- Historial de conversación con memoria multi-turno
- Docker Compose para desplegar backend y frontend juntos
