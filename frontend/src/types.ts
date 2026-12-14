export interface DocumentInfo {
  doc_id: string;
  filename: string;
  num_pages: number;
  num_chunks: number;
  uploaded_at: string;
}

export interface UploadError {
  filename: string;
  error: string;
}

export interface UploadResponse {
  documents: DocumentInfo[];
  errors: UploadError[];
}

export interface DeleteResponse {
  doc_id: string;
  deleted_chunks: number;
}

export interface Source {
  filename: string;
  page_number: number;
  excerpt: string;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
}

export interface HealthResponse {
  status: string;
  chat_model: string;
  embedding_model: string;
  indexed_chunks: number;
}

export type ChatRole = "user" | "assistant";

/** Turno del historial que se envía al backend. */
export interface ChatTurn {
  role: ChatRole;
  content: string;
}

export interface ChatMessage {
  id: string;
  role: ChatRole;
  content: string;
  sources?: Source[];
  /** Mensaje de error si la petición falló. */
  error?: string;
  /** Pregunta original, para poder reintentar. */
  question?: string;
  pending?: boolean;
}

export type UploadStatus =
  | { state: "idle" }
  | { state: "uploading"; count: number }
  | { state: "success"; message: string }
  | { state: "error"; message: string };
