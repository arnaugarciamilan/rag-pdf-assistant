import type {
  ChatResponse,
  ChatTurn,
  DeleteResponse,
  DocumentInfo,
  HealthResponse,
  StudyKind,
  StudyRequest,
  StudyResults,
  UploadResponse,
} from "./types";
import { getSessionId } from "./lib/session";

const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ??
  "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Extrae un mensaje legible de las respuestas de error de FastAPI. */
function extractDetail(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d) => (d && typeof d === "object" && "msg" in d ? String(d.msg) : JSON.stringify(d)))
        .join("; ");
    }
  }
  return fallback;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  const headers = new Headers(init?.headers);
  headers.set("X-Session-Id", getSessionId());
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(
      API_URL
        ? `No se puede conectar con el backend (${API_URL}). ¿Está uvicorn en marcha?`
        : "No se puede conectar con el servidor. Si acaba de arrancar, espera unos segundos y reintenta.",
      0,
    );
  }

  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }

  if (!res.ok) {
    throw new ApiError(extractDetail(body, `Error ${res.status}: ${res.statusText}`), res.status);
  }
  return body as T;
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/api/health");
}

export function listDocuments(): Promise<DocumentInfo[]> {
  return request<DocumentInfo[]>("/api/documents");
}

export function uploadDocuments(files: File[]): Promise<UploadResponse> {
  const form = new FormData();
  files.forEach((f) => form.append("files", f, f.name));
  return request<UploadResponse>("/api/upload", { method: "POST", body: form });
}

export function deleteDocument(docId: string): Promise<DeleteResponse> {
  return request<DeleteResponse>(`/api/documents/${encodeURIComponent(docId)}`, {
    method: "DELETE",
  });
}

export function sendChat(
  question: string,
  docIds?: string[],
  history: ChatTurn[] = [],
): Promise<ChatResponse> {
  return request<ChatResponse>("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      question,
      doc_ids: docIds && docIds.length > 0 ? docIds : null,
      history,
    }),
  });
}

/** URL del PDF original (para el visor y la descarga). */
export function documentFileUrl(docId: string): string {
  // El visor y la descarga no pueden enviar cabeceras: la sesión va en la URL.
  const sid = encodeURIComponent(getSessionId());
  return `${API_URL}/api/documents/${encodeURIComponent(docId)}/file?sid=${sid}`;
}

export function generateStudy<K extends StudyKind>(
  kind: K,
  req: StudyRequest,
): Promise<StudyResults[K]> {
  return request<StudyResults[K]>(`/api/study/${kind}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(req),
  });
}
