import { FileSearch } from "lucide-react";
import type { OpenSourceHandler, Source } from "../types";

interface SourceChipProps {
  source: Source;
  onOpen: OpenSourceHandler;
  className?: string;
}

/** Enlace compacto «archivo · Pág. N» que abre el visor en la página citada. */
export default function SourceChip({ source, onOpen, className = "" }: SourceChipProps) {
  return (
    <button
      type="button"
      onClick={() => onOpen(source)}
      title={`Ver «${source.excerpt}» en ${source.filename}, página ${source.page_number}`}
      className={`inline-flex max-w-full items-center gap-1.5 rounded-full border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-600 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:border-indigo-500/40 dark:hover:bg-indigo-500/10 dark:hover:text-indigo-300 ${className}`}
    >
      <FileSearch className="h-3 w-3 shrink-0" />
      <span className="truncate">{source.filename}</span>
      <span className="shrink-0 text-zinc-400">· Pág. {source.page_number}</span>
    </button>
  );
}
