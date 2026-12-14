import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Loader2, Trash2 } from "lucide-react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import StudyView from "./components/StudyView";
import TopBar, { type View } from "./components/TopBar";
import { ApiError, deleteDocument, getHealth, listDocuments, sendChat, uploadDocuments } from "./api";
import type {
  ChatMessage,
  ChatTurn,
  DocumentInfo,
  HealthResponse,
  Source,
  UploadStatus,
} from "./types";

// El visor (pdf.js) pesa bastante: se carga solo cuando se abre por primera vez.
const PdfViewer = lazy(() => import("./components/PdfViewer"));

const MAX_HISTORY_TURNS = 10;

/** Convierte los mensajes completados en historial para el backend. */
function toHistory(messages: ChatMessage[]): ChatTurn[] {
  return messages
    .filter((m) => !m.pending && !m.error && m.content.trim().length > 0)
    .slice(-MAX_HISTORY_TURNS)
    .map((m) => ({ role: m.role, content: m.content }));
}

type Theme = "light" | "dark";

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Ha ocurrido un error inesperado.";
}

function newId(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function initialTheme(): Theme {
  return document.documentElement.classList.contains("dark") ? "dark" : "light";
}

export default function App() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([]);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [docsError, setDocsError] = useState<string | null>(null);
  const [uploadStatus, setUploadStatus] = useState<UploadStatus>({ state: "idle" });
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [theme, setTheme] = useState<Theme>(initialTheme);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [view, setView] = useState<View>("chat");
  const [viewerSource, setViewerSource] = useState<Source | null>(null);
  const statusTimer = useRef<number | undefined>(undefined);

  // ---------- Tema ----------
  useEffect(() => {
    document.documentElement.classList.toggle("dark", theme === "dark");
    try {
      localStorage.setItem("theme", theme);
    } catch {
      /* almacenamiento no disponible */
    }
  }, [theme]);

  // ---------- Carga inicial ----------
  const loadDocuments = useCallback(async () => {
    setLoadingDocs(true);
    setDocsError(null);
    try {
      const docs = await listDocuments();
      setDocuments(docs);
      setSelectedIds(new Set(docs.map((d) => d.doc_id)));
    } catch (err) {
      setDocsError(errorMessage(err));
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  const refreshHealth = useCallback(async () => {
    try {
      setHealth(await getHealth());
    } catch {
      setHealth(null);
    }
  }, []);

  useEffect(() => {
    void loadDocuments();
    void refreshHealth();
  }, [loadDocuments, refreshHealth]);

  // ---------- Subida ----------
  function showStatus(status: UploadStatus, autoHideMs?: number) {
    window.clearTimeout(statusTimer.current);
    setUploadStatus(status);
    if (autoHideMs) {
      statusTimer.current = window.setTimeout(() => setUploadStatus({ state: "idle" }), autoHideMs);
    }
  }

  async function handleUpload(files: File[]) {
    const pdfs = files.filter(
      (f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf"),
    );
    const rejected = files.length - pdfs.length;
    if (pdfs.length === 0) {
      showStatus({ state: "error", message: "Solo se admiten archivos PDF." });
      return;
    }

    showStatus({ state: "uploading", count: pdfs.length });
    try {
      const res = await uploadDocuments(pdfs);
      setDocuments((prev) => [...res.documents, ...prev]);
      setSelectedIds((prev) => {
        const next = new Set(prev);
        res.documents.forEach((d) => next.add(d.doc_id));
        return next;
      });
      setDocsError(null);

      const chunks = res.documents.reduce((acc, d) => acc + d.num_chunks, 0);
      const problems = [
        ...res.errors.map((e) => `${e.filename}: ${e.error}`),
        ...(rejected > 0 ? [`${rejected} archivo(s) ignorado(s) por no ser PDF`] : []),
      ];
      const ok = `${res.documents.length} PDF indexado(s) · ${chunks} chunks.`;
      if (problems.length > 0) {
        showStatus({ state: "error", message: `${ok} Con errores → ${problems.join(" · ")}` });
      } else {
        showStatus({ state: "success", message: ok }, 4000);
      }
      void refreshHealth();
    } catch (err) {
      showStatus({ state: "error", message: errorMessage(err) });
    }
  }

  // ---------- Gestión ----------
  function toggleDoc(docId: string) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(docId)) next.delete(docId);
      else next.add(docId);
      return next;
    });
  }

  function toggleAll() {
    setSelectedIds((prev) =>
      prev.size === documents.length ? new Set() : new Set(documents.map((d) => d.doc_id)),
    );
  }

  async function handleDelete(docId: string) {
    try {
      await deleteDocument(docId);
      setDocuments((prev) => prev.filter((d) => d.doc_id !== docId));
      setSelectedIds((prev) => {
        const next = new Set(prev);
        next.delete(docId);
        return next;
      });
      void refreshHealth();
    } catch (err) {
      showStatus({ state: "error", message: `No se pudo eliminar: ${errorMessage(err)}` });
    }
  }

  // ---------- Chat ----------
  async function ask(question: string, assistantId: string, history: ChatTurn[]) {
    setIsSending(true);
    const allSelected = selectedIds.size === documents.length;
    const docIds = allSelected ? undefined : Array.from(selectedIds);
    try {
      const res = await sendChat(question, docIds, history);
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { id: m.id, role: "assistant", content: res.answer, sources: res.sources, question }
            : m,
        ),
      );
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId
            ? { id: m.id, role: "assistant", content: "", error: errorMessage(err), question }
            : m,
        ),
      );
    } finally {
      setIsSending(false);
    }
  }

  function handleSend(question: string) {
    if (isSending) return;
    const assistantId = newId();
    const history = toHistory(messages);
    setMessages((prev) => [
      ...prev,
      { id: newId(), role: "user", content: question },
      { id: assistantId, role: "assistant", content: "", pending: true, question },
    ]);
    void ask(question, assistantId, history);
  }

  function handleRetry(messageId: string) {
    const index = messages.findIndex((m) => m.id === messageId);
    const msg = messages[index];
    if (!msg?.question || isSending) return;
    // Historial previo a la pregunta que se reintenta (se excluye ese mismo mensaje de usuario).
    const history = toHistory(messages.slice(0, Math.max(0, index - 1)));
    setMessages((prev) =>
      prev.map((m) =>
        m.id === messageId ? { ...m, pending: true, error: undefined, content: "" } : m,
      ),
    );
    void ask(msg.question, messageId, history);
  }

  const sidebar = (
    <Sidebar
      documents={documents}
      selectedIds={selectedIds}
      loadingDocs={loadingDocs}
      docsError={docsError}
      uploadStatus={uploadStatus}
      health={health}
      theme={theme}
      onUpload={(files) => void handleUpload(files)}
      onToggle={toggleDoc}
      onToggleAll={toggleAll}
      onDelete={handleDelete}
      onToggleTheme={() => setTheme((t) => (t === "dark" ? "light" : "dark"))}
      onDismissStatus={() => showStatus({ state: "idle" })}
      onRetryDocs={() => void loadDocuments()}
      onClose={() => setSidebarOpen(false)}
    />
  );

  const subtitle =
    documents.length === 0
      ? "Sin documentos indexados"
      : `${selectedIds.size} de ${documents.length} documento${documents.length === 1 ? "" : "s"} seleccionado${selectedIds.size === 1 ? "" : "s"}`;

  const viewerDoc = viewerSource
    ? documents.find((d) => d.doc_id === viewerSource.doc_id)
    : undefined;

  return (
    <div className="flex h-full overflow-hidden">
      {/* Sidebar escritorio */}
      <div className="hidden w-80 shrink-0 md:block">{sidebar}</div>

      {/* Sidebar móvil (drawer) */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div
            className="absolute inset-0 bg-black/40 backdrop-blur-sm"
            onClick={() => setSidebarOpen(false)}
          />
          <div className="animate-fade-in-up absolute inset-y-0 left-0 w-80 max-w-[85vw] bg-white dark:bg-zinc-950">
            {sidebar}
          </div>
        </div>
      )}

      <main className="flex min-w-0 flex-1 flex-col">
        <TopBar
          view={view}
          onViewChange={setView}
          subtitle={subtitle}
          onOpenSidebar={() => setSidebarOpen(true)}
          actions={
            view === "chat" && messages.length > 0 ? (
              <button
                type="button"
                onClick={() => setMessages([])}
                disabled={isSending}
                className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 disabled:opacity-50 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
              >
                <Trash2 className="h-3.5 w-3.5" /> Limpiar chat
              </button>
            ) : null
          }
        />

        {/* Ambas vistas siguen montadas para conservar su estado al cambiar de pestaña. */}
        <div className={`min-h-0 flex-1 ${view === "chat" ? "flex" : "hidden"}`}>
          <ChatWindow
            messages={messages}
            isSending={isSending}
            totalDocs={documents.length}
            selectedCount={selectedIds.size}
            onSend={handleSend}
            onRetry={handleRetry}
            onOpenSource={setViewerSource}
          />
        </div>
        <div className={`min-h-0 flex-1 ${view === "study" ? "block" : "hidden"}`}>
          <StudyView
            totalDocs={documents.length}
            selectedIds={selectedIds}
            onOpenSource={setViewerSource}
          />
        </div>
      </main>

      {viewerSource && (
        <Suspense
          fallback={
            <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30">
              <Loader2 className="h-6 w-6 animate-spin text-white" />
            </div>
          }
        >
          <PdfViewer
            key={`${viewerSource.doc_id}-${viewerSource.page_number}-${viewerSource.excerpt}`}
            source={viewerSource}
            available={viewerDoc?.has_file ?? false}
            onClose={() => setViewerSource(null)}
          />
        </Suspense>
      )}
    </div>
  );
}
