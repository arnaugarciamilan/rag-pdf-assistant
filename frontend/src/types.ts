// ---------------------------------------------------------------------------
// Documentos
// ---------------------------------------------------------------------------
export interface DocumentInfo {
  doc_id: string;
  filename: string;
  num_pages: number;
  num_chunks: number;
  uploaded_at: string;
  /** Si el PDF original está disponible para el visor. */
  has_file: boolean;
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
  doc_id: string;
  filename: string;
  page_number: number;
  excerpt: string;
}

export interface DemoLimits {
  max_docs: number;
  max_pages: number;
  max_upload_mb: number;
  requests_per_minute: number;
}

export interface HealthResponse {
  status: string;
  chat_model: string;
  embedding_model: string;
  indexed_chunks: number;
  demo_mode: boolean;
  limits: DemoLimits | null;
}

export type UploadStatus =
  | { state: "idle" }
  | { state: "uploading"; count: number }
  | { state: "success"; message: string }
  | { state: "error"; message: string };

// ---------------------------------------------------------------------------
// Chat
// ---------------------------------------------------------------------------
export interface ChatResponse {
  answer: string;
  sources: Source[];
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

// ---------------------------------------------------------------------------
// Modo estudio
// ---------------------------------------------------------------------------
export type StudyKind = "flashcards" | "quiz" | "summary" | "glossary";
export type Difficulty = "facil" | "media" | "dificil";

export interface StudyRequest {
  doc_ids: string[] | null;
  topic: string | null;
  count: number;
  difficulty: Difficulty;
}

export interface Flashcard {
  front: string;
  back: string;
  source: Source | null;
}

export interface FlashcardsResponse {
  cards: Flashcard[];
}

export interface QuizQuestion {
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  source: Source | null;
}

export interface QuizResponse {
  questions: QuizQuestion[];
}

export interface SummarySection {
  heading: string;
  points: string[];
  sources: Source[];
}

export interface SummaryResponse {
  title: string;
  overview: string;
  sections: SummarySection[];
  key_concepts: string[];
}

export interface GlossaryTerm {
  term: string;
  definition: string;
  source: Source | null;
}

export interface GlossaryResponse {
  terms: GlossaryTerm[];
}

export interface StudyResults {
  flashcards: FlashcardsResponse;
  quiz: QuizResponse;
  summary: SummaryResponse;
  glossary: GlossaryResponse;
}

/** Abre el visor de PDF en la fuente indicada. */
export type OpenSourceHandler = (source: Source) => void;
