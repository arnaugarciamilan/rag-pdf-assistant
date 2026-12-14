import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import type { GlossaryTerm, OpenSourceHandler } from "../../types";
import SourceChip from "../SourceChip";

interface GlossaryViewProps {
  terms: GlossaryTerm[];
  onOpenSource: OpenSourceHandler;
}

function fold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();
}

export default function GlossaryView({ terms, onOpenSource }: GlossaryViewProps) {
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = fold(query.trim());
    if (!q) return terms;
    return terms.filter((t) => fold(t.term).includes(q) || fold(t.definition).includes(q));
  }, [query, terms]);

  return (
    <div className="animate-fade-in-up mx-auto max-w-3xl">
      <div className="relative mb-4">
        <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-zinc-400" />
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={`Buscar entre ${terms.length} términos…`}
          className="w-full rounded-xl border border-zinc-300 bg-white py-2.5 pr-3 pl-9 text-sm outline-none focus:border-indigo-400 focus:ring-4 focus:ring-indigo-500/10 dark:border-zinc-700 dark:bg-zinc-900"
        />
      </div>

      {filtered.length === 0 ? (
        <p className="py-10 text-center text-sm text-zinc-500">
          Ningún término coincide con «{query}».
        </p>
      ) : (
        <dl className="divide-y divide-zinc-200 overflow-hidden rounded-2xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-zinc-900">
          {filtered.map((t) => (
            <div key={t.term} className="grid gap-1 p-4 sm:grid-cols-[minmax(0,12rem)_1fr] sm:gap-4">
              <dt className="text-sm font-semibold text-indigo-700 dark:text-indigo-300">
                {t.term}
              </dt>
              <dd className="text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
                {t.definition}
                {t.source && (
                  <div className="mt-2">
                    <SourceChip source={t.source} onOpen={onOpenSource} />
                  </div>
                )}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}
