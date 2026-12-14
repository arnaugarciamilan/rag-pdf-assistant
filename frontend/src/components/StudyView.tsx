import { useState, type ReactNode } from "react";
import {
  AlertTriangle,
  BookOpenText,
  Download,
  GraduationCap,
  Layers,
  ListChecks,
  Loader2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { ApiError, generateStudy } from "../api";
import { exportAnki, exportMarkdown } from "../lib/exportStudy";
import type {
  Difficulty,
  OpenSourceHandler,
  StudyKind,
  StudyRequest,
  StudyResults,
} from "../types";
import FlashcardDeck from "./study/FlashcardDeck";
import GlossaryView from "./study/GlossaryView";
import QuizRunner from "./study/QuizRunner";
import SummaryView from "./study/SummaryView";

interface StudyViewProps {
  totalDocs: number;
  selectedIds: Set<string>;
  onOpenSource: OpenSourceHandler;
}

interface ToolConfig {
  kind: StudyKind;
  title: string;
  description: string;
  icon: ReactNode;
  counts: number[] | null;
  defaultCount: number;
  difficulty: boolean;
  countLabel: string;
}

const TOOLS: ToolConfig[] = [
  {
    kind: "flashcards",
    title: "Flashcards",
    description: "Tarjetas para memorizar con repaso de las que fallas",
    icon: <Layers className="h-5 w-5" />,
    counts: [5, 10, 15, 20, 30],
    defaultCount: 10,
    difficulty: true,
    countLabel: "tarjetas",
  },
  {
    kind: "quiz",
    title: "Test",
    description: "Preguntas tipo examen con corrección y explicación",
    icon: <ListChecks className="h-5 w-5" />,
    counts: [5, 10, 15, 20],
    defaultCount: 10,
    difficulty: true,
    countLabel: "preguntas",
  },
  {
    kind: "summary",
    title: "Resumen",
    description: "Resumen estructurado, esquema y conceptos clave",
    icon: <BookOpenText className="h-5 w-5" />,
    counts: null,
    defaultCount: 10,
    difficulty: false,
    countLabel: "",
  },
  {
    kind: "glossary",
    title: "Glosario",
    description: "Términos importantes con su definición",
    icon: <GraduationCap className="h-5 w-5" />,
    counts: [10, 20, 30, 40],
    defaultCount: 20,
    difficulty: false,
    countLabel: "términos",
  },
];

const DIFFICULTIES: { value: Difficulty; label: string }[] = [
  { value: "facil", label: "Fácil" },
  { value: "media", label: "Media" },
  { value: "dificil", label: "Difícil" },
];

type Results = { [K in StudyKind]?: StudyResults[K] };

const LOADING_TEXT: Record<StudyKind, string> = {
  flashcards: "Creando tus flashcards…",
  quiz: "Preparando el test…",
  summary: "Leyendo y resumiendo el material…",
  glossary: "Extrayendo los términos clave…",
};

export default function StudyView({ totalDocs, selectedIds, onOpenSource }: StudyViewProps) {
  const [kind, setKind] = useState<StudyKind>("flashcards");
  const [counts, setCounts] = useState<Record<StudyKind, number>>(() =>
    Object.fromEntries(TOOLS.map((t) => [t.kind, t.defaultCount])) as Record<StudyKind, number>,
  );
  const [difficulty, setDifficulty] = useState<Difficulty>("media");
  const [topic, setTopic] = useState("");
  const [results, setResults] = useState<Results>({});
  const [versions, setVersions] = useState<Record<StudyKind, number>>({
    flashcards: 0,
    quiz: 0,
    summary: 0,
    glossary: 0,
  });
  const [loading, setLoading] = useState<StudyKind | null>(null);
  const [error, setError] = useState<{ kind: StudyKind; message: string } | null>(null);

  const tool = TOOLS.find((t) => t.kind === kind) ?? TOOLS[0]!;
  const noDocs = totalDocs === 0;
  const noneSelected = !noDocs && selectedIds.size === 0;
  const current = results[kind];

  async function generate() {
    if (noDocs || noneSelected || loading) return;
    const req: StudyRequest = {
      doc_ids: selectedIds.size === totalDocs ? null : Array.from(selectedIds),
      topic: topic.trim() || null,
      count: counts[kind],
      difficulty,
    };
    const target = kind;
    setLoading(target);
    setError(null);
    try {
      const data = await generateStudy(target, req);
      setResults((prev) => ({ ...prev, [target]: data }));
      setVersions((prev) => ({ ...prev, [target]: prev[target] + 1 }));
    } catch (err) {
      const message =
        err instanceof ApiError || err instanceof Error ? err.message : "Error inesperado.";
      setError({ kind: target, message });
    } finally {
      setLoading(null);
    }
  }

  function exportCurrent() {
    if (!current) return;
    exportMarkdown(kind, current);
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto w-full max-w-5xl px-4 py-6">
        {/* Selector de herramienta */}
        <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
          {TOOLS.map((t) => {
            const active = t.kind === kind;
            const done = Boolean(results[t.kind]);
            return (
              <button
                key={t.kind}
                type="button"
                onClick={() => setKind(t.kind)}
                className={`relative rounded-xl border p-3 text-left transition ${
                  active
                    ? "border-indigo-400 bg-indigo-50 ring-4 ring-indigo-500/10 dark:border-indigo-500/60 dark:bg-indigo-500/10"
                    : "border-zinc-200 bg-white hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700"
                }`}
              >
                <span
                  className={`flex h-8 w-8 items-center justify-center rounded-lg ${
                    active
                      ? "bg-indigo-600 text-white"
                      : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"
                  }`}
                >
                  {t.icon}
                </span>
                <p className="mt-2 text-sm font-semibold">{t.title}</p>
                <p className="mt-0.5 hidden text-xs text-zinc-500 sm:block">{t.description}</p>
                {done && (
                  <span
                    className="absolute top-3 right-3 h-2 w-2 rounded-full bg-emerald-500"
                    title="Ya generado"
                  />
                )}
              </button>
            );
          })}
        </div>

        {/* Opciones */}
        <div className="mt-4 flex flex-wrap items-end gap-3 rounded-xl border border-zinc-200 bg-zinc-50/60 p-3 dark:border-zinc-800 dark:bg-zinc-900/40">
          <label className="min-w-[14rem] flex-1">
            <span className="mb-1 block text-[11px] font-medium text-zinc-500">
              Tema (opcional)
            </span>
            <input
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && void generate()}
              maxLength={200}
              placeholder="Todo el material, o p. ej. «Tema 3: la célula»"
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-400 focus:ring-4 focus:ring-indigo-500/10 dark:border-zinc-700 dark:bg-zinc-900"
            />
          </label>

          {tool.counts && (
            <label>
              <span className="mb-1 block text-[11px] font-medium text-zinc-500">Cantidad</span>
              <select
                value={counts[kind]}
                onChange={(e) => setCounts((prev) => ({ ...prev, [kind]: Number(e.target.value) }))}
                className="rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
              >
                {tool.counts.map((n) => (
                  <option key={n} value={n}>
                    {n} {tool.countLabel}
                  </option>
                ))}
              </select>
            </label>
          )}

          {tool.difficulty && (
            <div>
              <span className="mb-1 block text-[11px] font-medium text-zinc-500">Dificultad</span>
              <div className="flex rounded-lg border border-zinc-300 bg-white p-0.5 dark:border-zinc-700 dark:bg-zinc-900">
                {DIFFICULTIES.map((d) => (
                  <button
                    key={d.value}
                    type="button"
                    onClick={() => setDifficulty(d.value)}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                      difficulty === d.value
                        ? "bg-indigo-600 text-white"
                        : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800"
                    }`}
                  >
                    {d.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <button
            type="button"
            onClick={() => void generate()}
            disabled={noDocs || noneSelected || loading !== null}
            className="inline-flex h-[38px] items-center gap-2 rounded-lg bg-indigo-600 px-4 text-sm font-medium text-white shadow-sm transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:bg-zinc-300 dark:disabled:bg-zinc-700"
          >
            {loading === kind ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : current ? (
              <RefreshCw className="h-4 w-4" />
            ) : (
              <Sparkles className="h-4 w-4" />
            )}
            {current ? "Generar de nuevo" : "Generar"}
          </button>
        </div>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-500">
          <span>
            {noDocs
              ? "Sube un PDF para empezar."
              : noneSelected
                ? "Selecciona al menos un documento en el panel lateral."
                : `Usando ${selectedIds.size} de ${totalDocs} documento${totalDocs === 1 ? "" : "s"}.`}
          </span>
          {current && (
            <div className="flex gap-1">
              {kind === "flashcards" && (
                <button
                  type="button"
                  onClick={() => results.flashcards && exportAnki(results.flashcards)}
                  className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                  title="Archivo de texto separado por tabulaciones, importable en Anki"
                >
                  <Download className="h-3.5 w-3.5" /> Anki
                </button>
              )}
              <button
                type="button"
                onClick={exportCurrent}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
              >
                <Download className="h-3.5 w-3.5" /> Markdown
              </button>
            </div>
          )}
        </div>

        {/* Resultado */}
        <div className="mt-6">
          {loading === kind ? (
            <StudySkeleton text={LOADING_TEXT[kind]} />
          ) : error?.kind === kind ? (
            <div className="mx-auto max-w-lg rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
              <div className="flex gap-2">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <p className="flex-1">{error.message}</p>
              </div>
              <button
                type="button"
                onClick={() => void generate()}
                className="mt-2 inline-flex items-center gap-1 text-xs font-medium hover:underline"
              >
                <RefreshCw className="h-3 w-3" /> Reintentar
              </button>
            </div>
          ) : !current ? (
            <EmptyState tool={tool} />
          ) : kind === "flashcards" && results.flashcards ? (
            <FlashcardDeck
              key={versions.flashcards}
              cards={results.flashcards.cards}
              onOpenSource={onOpenSource}
            />
          ) : kind === "quiz" && results.quiz ? (
            <QuizRunner
              key={versions.quiz}
              questions={results.quiz.questions}
              onOpenSource={onOpenSource}
            />
          ) : kind === "summary" && results.summary ? (
            <SummaryView summary={results.summary} onOpenSource={onOpenSource} />
          ) : kind === "glossary" && results.glossary ? (
            <GlossaryView
              key={versions.glossary}
              terms={results.glossary.terms}
              onOpenSource={onOpenSource}
            />
          ) : null}
        </div>
      </div>
    </div>
  );
}

function EmptyState({ tool }: { tool: ToolConfig }) {
  return (
    <div className="flex flex-col items-center py-12 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-zinc-100 text-indigo-500 dark:bg-zinc-900">
        {tool.icon}
      </div>
      <h3 className="mt-4 text-base font-semibold">{tool.title}</h3>
      <p className="mt-1 max-w-sm text-sm text-zinc-500">
        {tool.description}. Se genera solo a partir de tus documentos y cada elemento enlaza a la
        página de la que sale.
      </p>
    </div>
  );
}

function StudySkeleton({ text }: { text: string }) {
  return (
    <div className="mx-auto max-w-xl" aria-live="polite">
      <div className="mb-4 flex items-center justify-center gap-2 text-sm text-zinc-500">
        <Loader2 className="h-4 w-4 animate-spin text-indigo-500" />
        {text}
      </div>
      <div className="h-64 animate-pulse rounded-2xl bg-zinc-200 dark:bg-zinc-800" />
      <div className="mt-4 flex justify-center gap-2">
        <div className="h-9 w-28 animate-pulse rounded-lg bg-zinc-200 dark:bg-zinc-800" />
        <div className="h-9 w-28 animate-pulse rounded-lg bg-zinc-200 dark:bg-zinc-800" />
      </div>
    </div>
  );
}
