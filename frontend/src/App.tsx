import { useCallback, useEffect, useRef, useState } from "react";
import Sidebar from "./components/Sidebar";
import ChatWindow from "./components/ChatWindow";
import { ApiError, deleteDocument, getHealth, listDocuments, sendChat, uploadDocuments } from "./api";
import type { ChatMessage, ChatTurn, DocumentInfo, HealthResponse, UploadStatus } from "./types";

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

      <ChatWindow
        messages={messages}
        isSending={isSending}
        totalDocs={documents.length}
        selectedCount={selectedIds.size}
        onSend={handleSend}
        onRetry={handleRetry}
        onClear={() => setMessages([])}
        onOpenSidebar={() => setSidebarOpen(true)}
      />
    </div>
  );
}
