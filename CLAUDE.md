# CLAUDE.md — DocChat (rag-pdf-assistant)

Contexto para Claude Code. Proyecto de portfolio: asistente RAG para chatear y **estudiar** con PDFs, devolviendo citas exactas (archivo, página y fragmento literal) que se abren en un visor de PDF.

## Idioma
- Responde y comenta en **español**. La UI, los mensajes de error de la API y los prompts están en español.

## Stack
- **Backend** (`backend/`): Python 3.11+, FastAPI, Pydantic v2, pydantic-settings, PyMuPDF (`import pymupdf`), ChromaDB persistente (espacio coseno), SDK `google-genai`. Calidad: ruff (lint + formato) y pytest.
- **Frontend** (`frontend/`): React 19, Vite 8, TypeScript estricto (`noUncheckedIndexedAccess`), Tailwind CSS v4 (sin `tailwind.config.js`; tema oscuro con `@custom-variant dark` y la clase `.dark` en `<html>`), `@tailwindcss/typography`, `react-markdown`, `lucide-react`, `react-pdf` 11 (pdf.js). Calidad: ESLint 10 (flat config) + `tsc -b`.

## Comandos
```powershell
# Backend
cd backend; .\.venv\Scripts\Activate.ps1
uvicorn main:app --reload --port 8000
ruff check . ; ruff format . ; pytest
# Frontend
cd frontend
npm run dev ; npm run lint ; npm run build
# Todo junto
docker compose up --build        # front :8080, API :8000
```
- Antes de dar algo por terminado: `ruff check`, `ruff format --check`, `pytest`, `npm run lint` y `npm run build` sin errores (es lo mismo que ejecuta CI en `.github/workflows/ci.yml`).
- El backend se configura con `backend/.env`, que no se sube al repo (plantilla en `.env.example`).

## Arquitectura del backend
- `main.py`: `create_app(settings, llm)` (factoría; los tests inyectan un LLM falso). Los servicios viven en `app.state` y se inyectan con `Depends` (`RagDep`, `StudyDep`, `SettingsDep`). Las rutas son `def` síncronas a propósito (librerías bloqueantes → threadpool). Un único handler traduce `RAGError` a HTTP usando `exc.status_code`.
- `errors.py`: errores de dominio con su código HTTP (`DocumentProcessingError` 422, `DocumentNotFoundError` 404, `EmptyContextError` 400, `LLMServiceError` 502…).
- `llm_client.py`: `LLMClient` (Protocol) y `GeminiClient`. Embeddings en lotes de 100, `generate(contents, system, schema, what, temperature=, thinking=)` con salida JSON validada, reintentos ante 429/5xx y `thinking_level` que se desactiva solo (y se recuerda) si el modelo lo rechaza.
- `rag_service.py`: ingesta (página a página, `chunk_text`), Chroma, `retrieve`, `collect_chunks` (material del modo estudio: el documento completo en orden, o los fragmentos más relevantes si hay `topic`, y muestreo uniforme si supera `STUDY_MAX_CHARS`), y el chat (`_plan` → `retrieve` → `generate` → `_postprocess`).
- `study_service.py`: flashcards, test, resumen y glosario. Deduplica, valida (el test exige 4 opciones distintas e índice válido) y **baraja las opciones** en el servidor.
- `prompts.py`: todos los prompts de sistema. `text_utils.py`: utilidades puras. `storage.py`: PDF originales en `STORAGE_PATH/{doc_id}.pdf` (valida `doc_id` contra path traversal).
- `tests/`: `conftest.py` define `FakeLLM` (las respuestas se configuran por nombre de esquema, por ejemplo `fake_llm.responses["LLMQuiz"] = {...}`, y pueden ser un callable o una excepción) y embeddings deterministas por hashing. No usan red ni API key.

## Arquitectura del frontend
- `App.tsx`: estado global (documentos, selección, mensajes, vista, `viewerSource`). Las vistas Chat y Estudio **siguen montadas** (se ocultan con CSS) para no perder su estado.
- `components/`: `Sidebar`, `TopBar` (pestañas), `ChatWindow`, `SourceCard`/`SourceChip` (abren el visor), `StudyView` y `study/*`, y `PdfViewer` (cargado con `React.lazy`; configura el worker de pdf.js en el mismo módulo).
- `lib/highlight.ts`: resalta la cita en la capa de texto de pdf.js (coincidencias completas, dentro de una línea y en los bordes). `lib/exportStudy.ts`: exporta a Markdown y a TSV para Anki.
- `api.ts`: fetch tipado con `ApiError`. `types.ts`: todos los tipos compartidos.

## Decisiones clave (no revertir sin motivo)
- **Embeddings: `gemini-embedding-001` a 768 dimensiones.** `text-embedding-004` se retiró el 14 de enero de 2026. Si cambian las dimensiones o el modelo, hay que borrar `chroma_db/`.
- **Modelo: `gemini-3.5-flash-lite`** (`CHAT_MODEL`), tanto para el chat como para el estudio.
- **Las citas se verifican en el servidor** (`RetrievedChunk.to_source`). El LLM solo devuelve `chunk_ref` y una cita literal; si la cita no está tal cual en el chunk, se usa el texto real del chunk. `doc_id`, `filename` y `page_number` salen siempre de los metadatos. Esto aplica al chat y al modo estudio, y hay que mantenerlo.
- Los marcadores `[n]` se eliminan de los textos (`strip_ref_markers`).
- **Chat**: si hay historial, `_plan()` (`SearchPlan`) reescribe la consulta y detecta la charla. El prompt permite razonar, pero los datos concretos deben salir de los fragmentos, distinguiendo «dice» de «se deduce».

## Pendiente: despliegue gratuito
Plan: frontend en **Vercel** y backend en **Render free**. Antes de desplegar hay que hacer esto:
1. **Aislar a cada visitante**: cabecera `X-Session-Id` generada en el frontend y guardada como metadato `session_id`, filtrando en listar, borrar, consultar, estudiar y descargar el archivo.
2. **Límites por sesión** (PDFs, páginas, peticiones por minuto) para proteger la cuota de Gemini.
3. `render.yaml` (el `Dockerfile` del backend ya admite `$PORT`), `CORS_ORIGINS` con la URL de Vercel y `VITE_API_URL` en Vercel.
4. Aviso en la UI: Render free se apaga tras 15 minutos sin tráfico (unos 60 s para volver a arrancar) y su disco es efímero.

## Convenciones
- Python: tipado completo; errores de dominio (`errors.py`) en lugar de `HTTPException` dentro de los servicios; sin `except Exception` que oculte fallos. Línea máxima de 100 caracteres (ruff).
- Cada funcionalidad nueva del backend lleva sus tests con `FakeLLM`.
- TypeScript: sin `any`; `import type` para los tipos; los tipos compartidos van en `src/types.ts`.
- No subas nunca `.env`, `chroma_db/`, `storage/` ni `node_modules/`.
