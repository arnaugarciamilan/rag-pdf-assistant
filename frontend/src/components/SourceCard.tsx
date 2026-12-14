import { useState } from "react";
import { Check, ChevronDown, Copy, FileSearch, FileText } from "lucide-react";
import type { OpenSourceHandler, Source } from "../types";

interface SourceCardProps {
  source: Source;
  index: number;
  onOpen: OpenSourceHandler;
}

export default function SourceCard({ source, index, onOpen }: SourceCardProps) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const label = `${source.filename} - Pág. ${source.page_number}`;

  async function copyExcerpt() {
    try {
      await navigator.clipboard.writeText(`"${source.excerpt}" — ${label}`);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* El portapapeles puede no estar disponible (http sin localhost). */
    }
  }

  return (
    <div
      className={`overflow-hidden rounded-lg border transition-colors ${
        open
          ? "border-indigo-300 bg-indigo-50/50 dark:border-indigo-500/40 dark:bg-indigo-500/5"
          : "border-zinc-200 bg-white hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700"
      }`}
    >
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-xs"
      >
        <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded bg-zinc-100 font-mono text-[10px] font-semibold text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
          {index}
        </span>
        <FileText className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
        <span
          className="truncate font-medium text-zinc-700 dark:text-zinc-200"
          title={source.filename}
        >
          {source.filename}
        </span>
        <span className="shrink-0 rounded-full bg-zinc-100 px-2 py-0.5 font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
          Pág. {source.page_number}
        </span>
        <ChevronDown
          className={`ml-auto h-3.5 w-3.5 shrink-0 text-zinc-400 transition-transform ${
            open ? "rotate-180" : ""
          }`}
        />
      </button>

      {open && (
        <div className="animate-fade-in-up border-t border-zinc-200 px-3 py-2.5 dark:border-zinc-800">
          <blockquote className="border-l-2 border-indigo-400 pl-3 text-[13px] leading-relaxed text-zinc-600 italic dark:text-zinc-300">
            “{source.excerpt}”
          </blockquote>
          <div className="mt-2 flex justify-end gap-1">
            <button
              type="button"
              onClick={copyExcerpt}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] text-zinc-500 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
            >
              {copied ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
              {copied ? "Copiado" : "Copiar cita"}
            </button>
            <button
              type="button"
              onClick={() => onOpen(source)}
              className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2 py-1 text-[11px] font-medium text-white hover:bg-indigo-500"
            >
              <FileSearch className="h-3 w-3" /> Ver en el PDF
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
