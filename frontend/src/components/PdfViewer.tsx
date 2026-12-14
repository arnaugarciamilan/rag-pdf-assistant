import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/TextLayer.css";
import "react-pdf/dist/Page/AnnotationLayer.css";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Download,
  Loader2,
  Quote,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { documentFileUrl } from "../api";
import { escapeHtml, normalizeForMatch, renderHighlighted } from "../lib/highlight";
import type { Source } from "../types";

// El worker debe configurarse en el mismo módulo que usa <Document>/<Page>.
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

const MIN_ZOOM = 0.6;
const MAX_ZOOM = 2.4;

interface PdfViewerProps {
  source: Source;
  /** false si el backend no conserva el PDF original de este documento. */
  available: boolean;
  onClose: () => void;
}

export default function PdfViewer({ source, available, onClose }: PdfViewerProps) {
  const [numPages, setNumPages] = useState(0);
  const [page, setPage] = useState(source.page_number);
  const [zoom, setZoom] = useState(1);
  const [width, setWidth] = useState(600);
  const [loadError, setLoadError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const pageRef = useRef<HTMLDivElement>(null);

  const fileUrl = documentFileUrl(source.doc_id);

  // Ajusta el ancho de la página al panel.
  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.max(280, Math.floor(entry.contentRect.width) - 32));
    });
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  // Esc cierra; flechas cambian de página.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight") setPage((p) => Math.min(p + 1, numPages || p));
      if (e.key === "ArrowLeft") setPage((p) => Math.max(p - 1, 1));
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose, numPages]);

  // Resalta los trozos de texto de la página citada que forman parte del fragmento.
  const excerpt = useMemo(
    () => normalizeForMatch(source.excerpt.replace(/…$/, "")),
    [source.excerpt],
  );
  const renderText = useCallback(
    ({ str, pageNumber }: { str: string; pageNumber: number }) =>
      pageNumber === source.page_number ? renderHighlighted(str, excerpt) : escapeHtml(str),
    [excerpt, source.page_number],
  );

  const scrollToHighlight = useCallback(() => {
    pageRef.current
      ?.querySelector("mark.pdf-hl")
      ?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, []);

  const changeZoom = (delta: number) =>
    setZoom((z) => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Math.round((z + delta) * 10) / 10)));

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" onClick={onClose} />

      <div className="animate-slide-in-right relative flex h-full w-full max-w-3xl flex-col bg-white shadow-2xl dark:bg-zinc-950">
        {/* Barra de herramientas */}
        <header className="flex h-14 shrink-0 items-center gap-2 border-b border-zinc-200 px-3 dark:border-zinc-800">
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold" title={source.filename}>
              {source.filename}
            </p>
            <p className="text-[11px] text-zinc-500">Cita en la página {source.page_number}</p>
          </div>

          {available && !loadError && (
            <>
              <div className="flex items-center gap-0.5 rounded-lg border border-zinc-200 p-0.5 dark:border-zinc-800">
                <IconButton
                  label="Página anterior"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page <= 1}
                >
                  <ChevronLeft className="h-4 w-4" />
                </IconButton>
                <span className="min-w-[4.5rem] text-center text-xs tabular-nums">
                  {page} / {numPages || "…"}
                </span>
                <IconButton
                  label="Página siguiente"
                  onClick={() => setPage((p) => Math.min(numPages, p + 1))}
                  disabled={!numPages || page >= numPages}
                >
                  <ChevronRight className="h-4 w-4" />
                </IconButton>
              </div>
              <div className="hidden items-center gap-0.5 rounded-lg border border-zinc-200 p-0.5 sm:flex dark:border-zinc-800">
                <IconButton
                  label="Alejar"
                  onClick={() => changeZoom(-0.2)}
                  disabled={zoom <= MIN_ZOOM}
                >
                  <ZoomOut className="h-4 w-4" />
                </IconButton>
                <span className="w-10 text-center text-xs tabular-nums">
                  {Math.round(zoom * 100)}%
                </span>
                <IconButton label="Acercar" onClick={() => changeZoom(0.2)} disabled={zoom >= MAX_ZOOM}>
                  <ZoomIn className="h-4 w-4" />
                </IconButton>
              </div>
              <a
                href={fileUrl}
                download={source.filename}
                className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                title="Descargar PDF"
                aria-label="Descargar PDF"
              >
                <Download className="h-4 w-4" />
              </a>
            </>
          )}
          <IconButton label="Cerrar visor (Esc)" onClick={onClose}>
            <X className="h-4 w-4" />
          </IconButton>
        </header>

        {/* Página */}
        <div ref={containerRef} className="flex-1 overflow-auto bg-zinc-100 p-4 dark:bg-zinc-900">
          {!available || loadError ? (
            <div className="mx-auto mt-16 max-w-sm text-center">
              <AlertTriangle className="mx-auto h-8 w-8 text-amber-500" />
              <p className="mt-3 text-sm font-medium">No se puede mostrar el PDF</p>
              <p className="mt-1 text-xs text-zinc-500">
                {loadError ??
                  "El archivo original no está guardado (se subió antes de que existiera el visor). Vuelve a subirlo para poder verlo."}
              </p>
            </div>
          ) : (
            <div ref={pageRef} className="flex justify-center">
              <Document
                file={fileUrl}
                onLoadSuccess={(pdf) => {
                  setNumPages(pdf.numPages);
                  setPage((p) => Math.min(Math.max(1, p), pdf.numPages));
                }}
                onLoadError={(err) => setLoadError(`Error al cargar el PDF: ${err.message}`)}
                loading={<ViewerSpinner />}
                className="shadow-lg"
              >
                <Page
                  pageNumber={page}
                  width={width * zoom}
                  customTextRenderer={renderText}
                  onRenderTextLayerSuccess={scrollToHighlight}
                  loading={<ViewerSpinner />}
                />
              </Document>
            </div>
          )}
        </div>

        {/* Fragmento citado */}
        <footer className="shrink-0 border-t border-zinc-200 px-4 py-3 dark:border-zinc-800">
          <div className="flex gap-2">
            <Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-500" />
            <p className="line-clamp-3 text-xs leading-relaxed text-zinc-600 dark:text-zinc-300">
              {source.excerpt}
            </p>
          </div>
          {page !== source.page_number && available && !loadError && (
            <button
              type="button"
              onClick={() => setPage(source.page_number)}
              className="mt-2 text-[11px] font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Volver a la página citada ({source.page_number})
            </button>
          )}
        </footer>
      </div>
    </div>
  );
}

function ViewerSpinner() {
  return (
    <div className="flex h-96 w-80 items-center justify-center">
      <Loader2 className="h-6 w-6 animate-spin text-indigo-500" />
    </div>
  );
}

function IconButton({
  label,
  onClick,
  disabled,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      title={label}
      aria-label={label}
      className="rounded-md p-1.5 text-zinc-500 hover:bg-zinc-100 hover:text-zinc-800 disabled:opacity-30 disabled:hover:bg-transparent dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
    >
      {children}
    </button>
  );
}
