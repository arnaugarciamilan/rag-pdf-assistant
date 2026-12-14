import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Lightbulb } from "lucide-react";
import type { OpenSourceHandler, SummaryResponse } from "../../types";
import SourceChip from "../SourceChip";

interface SummaryViewProps {
  summary: SummaryResponse;
  onOpenSource: OpenSourceHandler;
}

export default function SummaryView({ summary, onOpenSource }: SummaryViewProps) {
  return (
    <article className="animate-fade-in-up mx-auto max-w-3xl space-y-6">
      <header>
        <h2 className="text-2xl font-semibold tracking-tight">{summary.title}</h2>
        <div className="prose prose-zinc dark:prose-invert prose-p:leading-relaxed mt-3 max-w-none">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{summary.overview}</ReactMarkdown>
        </div>
      </header>

      {summary.key_concepts.length > 0 && (
        <section className="rounded-2xl border border-amber-200 bg-amber-50/60 p-4 dark:border-amber-500/20 dark:bg-amber-500/5">
          <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wider text-amber-700 uppercase dark:text-amber-400">
            <Lightbulb className="h-3.5 w-3.5" /> Conceptos clave
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {summary.key_concepts.map((c) => (
              <span
                key={c}
                className="rounded-full bg-white px-2.5 py-1 text-xs font-medium text-amber-900 ring-1 ring-amber-200 dark:bg-zinc-900 dark:text-amber-200 dark:ring-amber-500/20"
              >
                {c}
              </span>
            ))}
          </div>
        </section>
      )}

      {/* Esquema */}
      <nav className="rounded-2xl border border-zinc-200 p-4 dark:border-zinc-800">
        <h3 className="mb-2 text-xs font-semibold tracking-wider text-zinc-500 uppercase">
          Esquema
        </h3>
        <ol className="space-y-1 text-sm">
          {summary.sections.map((s, i) => (
            <li key={s.heading}>
              <a
                href={`#seccion-${i + 1}`}
                className="text-zinc-700 hover:text-indigo-600 dark:text-zinc-300 dark:hover:text-indigo-400"
              >
                <span className="mr-2 font-mono text-xs text-zinc-400">{i + 1}.</span>
                {s.heading}
              </a>
            </li>
          ))}
        </ol>
      </nav>

      {summary.sections.map((s, i) => (
        <section
          key={s.heading}
          id={`seccion-${i + 1}`}
          className="scroll-mt-4 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900"
        >
          <h3 className="flex items-baseline gap-2 text-base font-semibold">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-indigo-100 text-xs text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-300">
              {i + 1}
            </span>
            {s.heading}
          </h3>
          <ul className="mt-3 space-y-2 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
            {s.points.map((p) => (
              <li key={p} className="flex gap-2">
                <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400" />
                <span>{p}</span>
              </li>
            ))}
          </ul>
          {s.sources.length > 0 && (
            <div className="mt-4 flex flex-wrap gap-1.5">
              {s.sources.map((src) => (
                <SourceChip
                  key={`${src.doc_id}-${src.page_number}-${src.excerpt.slice(0, 20)}`}
                  source={src}
                  onOpen={onOpenSource}
                />
              ))}
            </div>
          )}
        </section>
      ))}
    </article>
  );
}
