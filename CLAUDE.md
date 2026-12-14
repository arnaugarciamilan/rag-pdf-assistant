# CLAUDE.md — DocChat (rag-pdf-assistant)

Contexto para Claude Code. Proyecto de portfolio: asistente RAG para chatear con PDFs y devolver citas exactas (archivo, página y fragmento literal).

## Idioma
- Responde y comenta en **español**. La UI y los mensajes de error de la API están en español.

## Stack
- **Backend** (`backend/`): Python 3.11+, FastAPI, Pydantic v2, pydantic-settings, PyMuPDF (`import pymupdf`), ChromaDB persistente (`./chroma_db`, espacio coseno), SDK `google-genai`.
- **Frontend** (`frontend/`): React 19, Vite 8, TypeScript estricto (`noUncheckedIndexedAccess`), Tailwind CSS v4 (plugin `@tailwindcss/vite`, sin `tailwind.config.js`; tema oscuro con `@custom-variant dark` y la clase `.dark` en `<html>`), `@tailwindcss/typography`, `react-markdown` + `remark-gfm`, `lucide-react`.

## Arranque local (Windows / PowerShell)
```powershell
# Backend
cd backend; .\.venv\Scripts\Activate.ps1; uvicorn main:app --reload --port 8000
# Frontend
cd frontend; npm run dev        # http://localhost:5173
```
- Para comprobar el frontend: `npm run build` (ejecuta `tsc -b` + `vite build`). Tiene que pasar sin errores.
- El backend se configura con `backend/.env`, que no se sube al repo (plantilla en `.env.example`).

## Arquitectura
- `config.py`: `Settings` cargado desde `.env` (modelos, chunking, top_k, CORS…).
- `schemas.py`: contratos de la API (`ChatTurn`, `ChatRequest.history`), `SearchPlan` y `LLMAnswer`/`LLMCitation` (esquema de salida estructurada de Gemini). `NOT_FOUND_MESSAGE` es la respuesta fija cuando no hay información.
- `rag_service.py`: `RAGService` se encarga de la extracción por página, `chunk_text` (800/150, sin cortar palabras y sin mezclar páginas), los embeddings en lotes de 100 con reintentos ante 429/5xx, la consulta a Chroma con filtro `doc_id` y la generación.
- `main.py`: rutas `/api/health`, `/api/upload`, `/api/documents`, `DELETE /api/documents/{doc_id}`, `/api/chat`. Son funciones `def` síncronas a propósito (las librerías son bloqueantes y se ejecutan en el threadpool). Los errores de dominio (`RAGError`) se traducen a HTTP en un único exception handler.
- Frontend: `App.tsx` concentra el estado, `api.ts` hace el fetch tipado con `ApiError`, y los componentes son `Sidebar`, `ChatWindow` y `SourceCard`.

## Decisiones clave (no revertir sin motivo)
- **Embeddings: `gemini-embedding-001` a 768 dimensiones.** `text-embedding-004` se retiró el 14 de enero de 2026. Si cambian las dimensiones o el modelo de embeddings, hay que borrar `chroma_db/`.
- **Modelo de chat: `gemini-3.5-flash-lite`** (configurable con `CHAT_MODEL`).
- **Las citas se verifican en el servidor.** El LLM solo devuelve `chunk_ref` y una cita literal. `find_verbatim` comprueba que la cita está en el chunk; si no está, se usa el texto real del chunk. `filename` y `page_number` salen siempre de los metadatos de Chroma, nunca del LLM. Hay que mantener esta garantía.
- Los marcadores `[n]` se eliminan de `answer`, porque las fuentes se muestran aparte.
- **Conversación**: el frontend envía `history` (los últimos 10 mensajes completados). En `answer()`, si hay historial, `_plan()` (salida `SearchPlan`) reescribe la pregunta como consulta autónoma y decide si hace falta buscar (`needs_documents=false` en la charla). El prompt final incluye los documentos disponibles, el historial, los fragmentos y el mensaje.
- **Tono y razonamiento**: `SYSTEM_PROMPT` permite conversar y razonar (comparar, calcular, deducir), pero todos los datos concretos deben salir de los fragmentos, y distingue lo que «dice el documento» de lo que «se deduce». `TEMPERATURE=0.4`. `THINKING_LEVEL` se envía como `ThinkingConfig(thinking_level=…)`; si el modelo lo rechaza, `_generate` lo desactiva y lo recuerda (`_thinking_supported`).

## Pendiente: despliegue gratuito
Plan acordado: frontend en **Vercel** (`*.vercel.app`) y backend en **Render free** (`*.onrender.com`). Antes de desplegar hay que hacer esto:
1. **Aislar a cada visitante**: un id de sesión por navegador (cabecera, por ejemplo `X-Session-Id`, generado en el frontend). Se guarda como metadato `session_id` y se filtra en `list`, `delete` y `query`. Ahora mismo todos comparten la misma colección.
2. **Proteger la cuota de Gemini**: límites por sesión (número de PDFs, páginas y preguntas por minuto).
3. **Archivos de despliegue**: `render.yaml` (fijar la versión de Python, `uvicorn main:app --host 0.0.0.0 --port $PORT`), `CORS_ORIGINS` con la URL de Vercel, y `VITE_API_URL` en Vercel.
4. Mostrar un aviso en la UI: el plan gratuito de Render se apaga tras 15 minutos sin tráfico (tarda unos 60 s en volver a arrancar) y su disco es efímero, así que los PDFs indexados se pierden al reiniciar.

## Convenciones
- Python: tipado completo y `try/except` con errores de dominio, sin `except Exception` sueltos que oculten fallos.
- TypeScript: sin `any`. Los tipos compartidos van en `src/types.ts`.
- No subas nunca `.env`, `chroma_db/` ni `node_modules/`.
