import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  AlertTriangle,
  ArrowUp,
  BookOpen,
  ChevronDown,
  Menu,
  MessageSquareText,
  RotateCcw,
  Sparkles,
  Trash2,
  User,
} from "lucide-react";
import type { ChatMessage } from "../types";
import SourceCard from "./SourceCard";

interface ChatWindowProps {
  messages: ChatMessage[];
  isSending: boolean;
  totalDocs: number;
  selectedCount: number;
  onSend: (question: string) => void;
  onRetry: (messageId: string) => void;
  onClear: () => void;
  onOpenSidebar: () => void;
}

const SUGGESTIONS = [
  "¿De qué trata el documento?",
  "Resume los puntos clave en 5 líneas",
  "¿Qué plazos o fechas se mencionan y qué implican?",
];

function SourcesSection({ message }: { message: ChatMessage }) {
  const [open, setOpen] = useState(true);
  const sources = message.sources ?? [];
  if (sources.length === 0) return null;

  return (
    <div className="mt-3">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="mb-2 inline-flex items-center gap-1.5 text-xs font-medium text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
      >
        <BookOpen className="h-3.5 w-3.5" />
        Fuentes citadas ({sources.length})
        <ChevronDown className={`h-3 w-3 transition-transform ${open ? "" : "-rotate-90"}`} />
      </button>
      {open && (
        <div className="grid gap-1.5">
          {sources.map((s, i) => (
            <SourceCard key={`${s.filename}-${s.page_number}-${i}`} source={s} index={i + 1} />
          ))}
        </div>
      )}
    </div>
  );
}

function AssistantSkeleton() {
  return (
    <div className="space-y-2.5 pt-1" aria-label="Generando respuesta">
      <div className="flex items-center gap-2 text-xs text-zinc-500">
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-indigo-400 opacity-75" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-indigo-500" />
        </span>
        Buscando en los documentos…
      </div>
      <div className="h-3 w-11/12 animate-pulse rounded bg-zinc-200 dark:bg-zinc-800" />
      <div className="h-3 w-4/5 animate-pulse rounded bg-zinc-200 dark:bg-zinc-800" />
      <div className="h-3 w-3/5 animate-pulse rounded bg-zinc-200 dark:bg-zinc-800" />
      <div className="flex gap-2 pt-1">
        <div className="h-7 w-36 animate-pulse rounded-lg bg-zinc-200 dark:bg-zinc-800" />
        <div className="h-7 w-28 animate-pulse rounded-lg bg-zinc-200 dark:bg-zinc-800" />
      </div>
    </div>
  );
}

function MessageRow({ message, onRetry }: { message: ChatMessage; onRetry: (id: string) => void }) {
  const isUser = message.role === "user";

  return (
    <div className="animate-fade-in-up flex gap-3">
      <div
        className={`mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md ${
          isUser
            ? "bg-zinc-200 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"
            : "bg-gradient-to-br from-indigo-500 to-violet-600 text-white"
        }`}
      >
        {isUser ? <User className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
      </div>

      <div className="min-w-0 flex-1">
        <p className="mb-1 text-xs font-semibold text-zinc-500">{isUser ? "Tú" : "Asistente"}</p>

        {message.pending ? (
          <AssistantSkeleton />
        ) : message.error ? (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
            <div className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <p className="flex-1 break-words">{message.error}</p>
            </div>
            <button
              type="button"
              onClick={() => onRetry(message.id)}
              className="mt-2 inline-flex items-center gap-1 text-xs font-medium hover:underline"
            >
              <RotateCcw className="h-3 w-3" /> Reintentar
            </button>
          </div>
        ) : isUser ? (
          <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{message.content}</p>
        ) : (
          <>
            <div className="prose prose-sm prose-zinc max-w-none dark:prose-invert prose-p:leading-relaxed prose-pre:bg-zinc-900 prose-a:text-indigo-600">
              <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
            </div>
            <SourcesSection message={message} />
          </>
        )}
      </div>
    </div>
  );
}

export default function ChatWindow({
  messages,
  isSending,
  totalDocs,
  selectedCount,
  onSend,
  onRetry,
  onClear,
  onOpenSidebar,
}: ChatWindowProps) {
  const [input, setInput] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const noDocs = totalDocs === 0;
  const noneSelected = !noDocs && selectedCount === 0;
  const disabled = isSending || noDocs || noneSelected;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [input]);

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const q = input.trim();
    if (!q || disabled) return;
    onSend(q);
    setInput("");
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submit();
    }
  }

  const placeholder = noDocs
    ? "Sube un PDF para empezar a preguntar…"
    : noneSelected
      ? "Selecciona al menos un documento en el panel lateral…"
      : "Escribe un mensaje… (p. ej. «compara los plazos de ambos contratos»)";

  return (
    <section className="flex h-full min-w-0 flex-1 flex-col">
      {/* Barra superior */}
      <header className="flex h-14 items-center gap-3 border-b border-zinc-200 px-4 dark:border-zinc-800">
        <button
          type="button"
          onClick={onOpenSidebar}
          className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 md:hidden dark:hover:bg-zinc-800"
          aria-label="Abrir panel de documentos"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="min-w-0">
          <h1 className="text-sm font-semibold">Chat con tus documentos</h1>
          <p className="truncate text-xs text-zinc-500">
            {noDocs
              ? "Sin documentos indexados"
              : `Buscando en ${selectedCount} de ${totalDocs} documento${totalDocs === 1 ? "" : "s"}`}
          </p>
        </div>
        {messages.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            disabled={isSending}
            className="ml-auto inline-flex items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 disabled:opacity-50 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
          >
            <Trash2 className="h-3.5 w-3.5" /> Limpiar
          </button>
        )}
      </header>

      {/* Mensajes */}
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl px-4 py-8">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center pt-16 text-center">
              <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-100 dark:bg-zinc-900">
                <MessageSquareText className="h-6 w-6 text-indigo-500" />
              </div>
              <h2 className="text-lg font-semibold tracking-tight">Pregunta a tus PDFs</h2>
              <p className="mt-1 max-w-sm text-sm text-zinc-500">
                Conversa con tus documentos como con alguien que se los ha leído: pide resúmenes,
                comparaciones o conclusiones. Cada dato viene con su archivo, página y fragmento
                exacto.
              </p>
              {!disabled && (
                <div className="mt-6 flex flex-wrap justify-center gap-2">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      type="button"
                      onClick={() => onSend(s)}
                      className="rounded-full border border-zinc-200 px-3 py-1.5 text-xs text-zinc-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-zinc-800 dark:text-zinc-300 dark:hover:border-indigo-500/40 dark:hover:bg-indigo-500/10 dark:hover:text-indigo-300"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-8">
              {messages.map((m) => (
                <MessageRow key={m.id} message={m} onRetry={onRetry} />
              ))}
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>

      {/* Entrada */}
      <div className="border-t border-zinc-200 bg-white/80 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/80">
        <form onSubmit={submit} className="mx-auto w-full max-w-3xl px-4 py-3">
          <div className="flex items-end gap-2 rounded-xl border border-zinc-300 bg-white p-2 shadow-sm transition focus-within:border-indigo-400 focus-within:ring-4 focus-within:ring-indigo-500/10 dark:border-zinc-700 dark:bg-zinc-900">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              rows={1}
              placeholder={placeholder}
              disabled={noDocs || noneSelected}
              className="max-h-[200px] flex-1 resize-none bg-transparent px-2 py-1.5 text-[15px] outline-none placeholder:text-zinc-400 disabled:cursor-not-allowed"
            />
            <button
              type="submit"
              disabled={disabled || !input.trim()}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-200 disabled:text-zinc-400 dark:disabled:bg-zinc-800 dark:disabled:text-zinc-600"
              aria-label="Enviar pregunta"
            >
              <ArrowUp className="h-4 w-4" />
            </button>
          </div>
          <p className="mt-1.5 text-center text-[11px] text-zinc-400">
            Enter para enviar · Shift + Enter para nueva línea
          </p>
        </form>
      </div>
    </section>
  );
}
