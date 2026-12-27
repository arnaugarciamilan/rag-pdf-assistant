import { useRef, useState, type DragEvent } from "react";
import {
  AlertCircle,
  Info,
  CheckCircle2,
  FileText,
  Loader2,
  Moon,
  Sun,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import type { DocumentInfo, HealthResponse, UploadStatus } from "../types";

interface SidebarProps {
  documents: DocumentInfo[];
  selectedIds: Set<string>;
  loadingDocs: boolean;
  docsError: string | null;
  uploadStatus: UploadStatus;
  health: HealthResponse | null;
  theme: "light" | "dark";
  onUpload: (files: File[]) => void;
  onToggle: (docId: string) => void;
  onToggleAll: () => void;
  onDelete: (docId: string) => Promise<void>;
  onToggleTheme: () => void;
  onDismissStatus: () => void;
  onRetryDocs: () => void;
  onClose?: () => void;
}

export default function Sidebar({
  documents,
  selectedIds,
  loadingDocs,
  docsError,
  uploadStatus,
  health,
  theme,
  onUpload,
  onToggle,
  onToggleAll,
  onDelete,
  onToggleTheme,
  onDismissStatus,
  onRetryDocs,
  onClose,
}: SidebarProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [confirmId, setConfirmId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const uploading = uploadStatus.state === "uploading";
  const allSelected = documents.length > 0 && selectedIds.size === documents.length;

  function handleFiles(list: FileList | null) {
    if (!list || uploading) return;
    const files = Array.from(list);
    if (files.length > 0) onUpload(files);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    handleFiles(e.dataTransfer.files);
  }

  async function handleDelete(docId: string) {
    if (confirmId !== docId) {
      setConfirmId(docId);
      return;
    }
    setDeletingId(docId);
    try {
      await onDelete(docId);
    } finally {
      setDeletingId(null);
      setConfirmId(null);
    }
  }

  return (
    <aside className="flex h-full w-full flex-col border-r border-zinc-200 bg-zinc-50/80 dark:border-zinc-800 dark:bg-zinc-900/40">
      {/* Cabecera */}
      <div className="flex h-14 items-center gap-2 border-b border-zinc-200 px-4 dark:border-zinc-800">
        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-gradient-to-br from-indigo-500 to-violet-600 text-white shadow-sm">
          <FileText className="h-4 w-4" />
        </div>
        <div className="leading-tight">
          <p className="text-sm font-semibold tracking-tight">DocChat</p>
          <p className="text-[11px] text-zinc-500">RAG con citas exactas</p>
        </div>
        <div className="ml-auto flex items-center gap-1">
          <button
            type="button"
            onClick={onToggleTheme}
            className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-200/70 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
            aria-label="Cambiar tema"
            title={theme === "dark" ? "Modo claro" : "Modo oscuro"}
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-200/70 md:hidden dark:hover:bg-zinc-800"
              aria-label="Cerrar panel"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Zona de subida */}
      <div className="p-4">
        <div
          role="button"
          tabIndex={0}
          onClick={() => !uploading && inputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !uploading) inputRef.current?.click();
          }}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={`flex cursor-pointer flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors ${
            dragging
              ? "border-indigo-500 bg-indigo-50 dark:bg-indigo-500/10"
              : "border-zinc-300 hover:border-zinc-400 hover:bg-white dark:border-zinc-700 dark:hover:border-zinc-600 dark:hover:bg-zinc-900"
          } ${uploading ? "pointer-events-none opacity-70" : ""}`}
        >
          {uploading ? (
            <Loader2 className="h-6 w-6 animate-spin text-indigo-500" />
          ) : (
            <UploadCloud className="h-6 w-6 text-zinc-400" />
          )}
          <div>
            <p className="text-sm font-medium">
              {uploading ? "Subiendo e indexando…" : "Arrastra tus PDFs aquí"}
            </p>
            <p className="mt-0.5 text-xs text-zinc-500">
              {uploading
                ? `${uploadStatus.count} archivo(s) · generando embeddings`
                : "o haz clic para seleccionarlos"}
            </p>
          </div>
          <input
            ref={inputRef}
            type="file"
            accept="application/pdf,.pdf"
            multiple
            hidden
            onChange={(e) => {
              handleFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </div>

        {(uploadStatus.state === "success" || uploadStatus.state === "error") && (
          <div
            className={`animate-fade-in-up mt-3 flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
              uploadStatus.state === "success"
                ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300"
                : "bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300"
            }`}
          >
            {uploadStatus.state === "success" ? (
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            ) : (
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            )}
            <span className="flex-1 break-words">{uploadStatus.message}</span>
            <button type="button" onClick={onDismissStatus} aria-label="Cerrar aviso">
              <X className="h-3.5 w-3.5 opacity-60 hover:opacity-100" />
            </button>
          </div>
        )}
      </div>

      {health?.demo_mode && health.limits && (
        <div className="mx-4 mb-3 flex gap-2 rounded-lg border border-sky-200 bg-sky-50 px-3 py-2 text-[11px] leading-relaxed text-sky-800 dark:border-sky-500/20 dark:bg-sky-500/10 dark:text-sky-200">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <p>
            <strong className="font-semibold">Demo pública.</strong> Tus PDFs solo los ves tú y se
            borran cuando el servidor se reinicia. Hasta {health.limits.max_docs} PDFs de{" "}
            {health.limits.max_pages || "∞"} páginas y {health.limits.max_upload_mb} MB.
          </p>
        </div>
      )}

      {/* Lista de documentos */}
      <div className="flex items-center justify-between px-4 pb-2">
        <p className="text-[11px] font-semibold tracking-wider text-zinc-500 uppercase">
          Documentos {documents.length > 0 && `(${selectedIds.size}/${documents.length})`}
        </p>
        {documents.length > 1 && (
          <button
            type="button"
            onClick={onToggleAll}
            className="text-[11px] font-medium text-indigo-600 hover:underline dark:text-indigo-400"
          >
            {allSelected ? "Ninguno" : "Todos"}
          </button>
        )}
      </div>

      <div className="flex-1 space-y-1 overflow-y-auto px-2 pb-4">
        {loadingDocs &&
          Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="flex animate-pulse items-center gap-3 rounded-lg px-2 py-2.5">
              <div className="h-4 w-4 rounded bg-zinc-200 dark:bg-zinc-800" />
              <div className="flex-1 space-y-1.5">
                <div className="h-3 w-3/4 rounded bg-zinc-200 dark:bg-zinc-800" />
                <div className="h-2.5 w-1/3 rounded bg-zinc-200 dark:bg-zinc-800" />
              </div>
            </div>
          ))}

        {!loadingDocs && docsError && (
          <div className="mx-2 rounded-lg bg-red-50 px-3 py-2 text-xs text-red-700 dark:bg-red-500/10 dark:text-red-300">
            <p>{docsError}</p>
            <button type="button" onClick={onRetryDocs} className="mt-1 font-medium underline">
              Reintentar
            </button>
          </div>
        )}

        {!loadingDocs && !docsError && documents.length === 0 && (
          <p className="px-2 py-6 text-center text-xs text-zinc-500">
            Aún no hay documentos. Sube un PDF para empezar.
          </p>
        )}

        {documents.map((doc) => {
          const checked = selectedIds.has(doc.doc_id);
          const confirming = confirmId === doc.doc_id;
          const deleting = deletingId === doc.doc_id;
          return (
            <div
              key={doc.doc_id}
              className={`group flex items-center gap-3 rounded-lg px-2 py-2 transition-colors ${
                checked
                  ? "bg-white shadow-sm ring-1 ring-zinc-200 dark:bg-zinc-900 dark:ring-zinc-800"
                  : "hover:bg-zinc-100 dark:hover:bg-zinc-900/60"
              }`}
            >
              <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3">
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => onToggle(doc.doc_id)}
                  className="h-4 w-4 shrink-0 rounded border-zinc-300 accent-indigo-600"
                />
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium" title={doc.filename}>
                    {doc.filename}
                  </p>
                  <p className="text-[11px] text-zinc-500">
                    {doc.num_pages} págs · {doc.num_chunks} chunks
                  </p>
                </div>
              </label>
              <button
                type="button"
                onClick={() => void handleDelete(doc.doc_id)}
                onBlur={() => confirming && setConfirmId(null)}
                disabled={deleting}
                className={`shrink-0 rounded-md p-1.5 text-xs transition ${
                  confirming
                    ? "bg-red-600 px-2 font-medium text-white"
                    : "text-zinc-400 opacity-100 hover:bg-red-50 hover:text-red-600 md:opacity-0 md:group-hover:opacity-100 dark:hover:bg-red-500/10"
                }`}
                aria-label={`Eliminar ${doc.filename}`}
                title="Eliminar documento"
              >
                {deleting ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : confirming ? (
                  "¿Eliminar?"
                ) : (
                  <Trash2 className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          );
        })}
      </div>

      {/* Pie: estado del backend */}
      <div className="border-t border-zinc-200 px-4 py-3 text-[11px] text-zinc-500 dark:border-zinc-800">
        <div className="flex items-center gap-2">
          <span
            className={`h-1.5 w-1.5 rounded-full ${health ? "bg-emerald-500" : "bg-zinc-400"}`}
          />
          {health ? (
            <span className="truncate" title={`${health.chat_model} · ${health.embedding_model}`}>
              {health.chat_model} · {health.embedding_model}
            </span>
          ) : (
            <span>Backend no disponible</span>
          )}
        </div>
      </div>
    </aside>
  );
}
