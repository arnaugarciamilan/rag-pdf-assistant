import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  Check,
  PartyPopper,
  RotateCcw,
  Shuffle,
  X as XIcon,
} from "lucide-react";
import type { Flashcard, OpenSourceHandler } from "../../types";
import SourceChip from "../SourceChip";

interface FlashcardDeckProps {
  cards: Flashcard[];
  onOpenSource: OpenSourceHandler;
}

type Mark = "known" | "review";

function shuffled<T>(items: T[]): T[] {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j] as T, copy[i] as T];
  }
  return copy;
}

export default function FlashcardDeck({ cards, onOpenSource }: FlashcardDeckProps) {
  const [deck, setDeck] = useState<Flashcard[]>(cards);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [marks, setMarks] = useState<Map<number, Mark>>(new Map());

  const finished = index >= deck.length;
  const card = deck[index];
  const known = useMemo(() => [...marks.values()].filter((m) => m === "known").length, [marks]);
  const toReview = deck.filter((_, i) => marks.get(i) === "review");

  const restart = useCallback((next: Flashcard[]) => {
    setDeck(next);
    setIndex(0);
    setFlipped(false);
    setMarks(new Map());
  }, []);

  const go = useCallback(
    (delta: number) => {
      setFlipped(false);
      setIndex((i) => Math.min(Math.max(0, i + delta), deck.length));
    },
    [deck.length],
  );

  const mark = useCallback(
    (value: Mark) => {
      setMarks((prev) => new Map(prev).set(index, value));
      go(1);
    },
    [go, index],
  );

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (finished || target?.closest("input, textarea, select")) return;
      if (e.key === " " || e.key === "Enter") {
        e.preventDefault();
        setFlipped((f) => !f);
      } else if (e.key === "ArrowRight") go(1);
      else if (e.key === "ArrowLeft") go(-1);
      else if (flipped && e.key === "1") mark("review");
      else if (flipped && e.key === "2") mark("known");
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [finished, flipped, go, mark]);

  if (finished || !card) {
    const pct = deck.length ? Math.round((known / deck.length) * 100) : 0;
    return (
      <div className="animate-fade-in-up mx-auto max-w-md rounded-2xl border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900">
        <PartyPopper className="mx-auto h-8 w-8 text-indigo-500" />
        <h3 className="mt-3 text-lg font-semibold">¡Mazo completado!</h3>
        <p className="mt-1 text-sm text-zinc-500">
          Te sabías {known} de {deck.length} tarjetas ({pct}%).
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {toReview.length > 0 && (
            <button
              type="button"
              onClick={() => restart(toReview)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-500"
            >
              <RotateCcw className="h-4 w-4" /> Repasar las {toReview.length} falladas
            </button>
          )}
          <button
            type="button"
            onClick={() => restart(cards)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 px-3 py-2 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
          >
            Empezar de nuevo
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-xl">
      {/* Progreso */}
      <div className="mb-3 flex items-center gap-3 text-xs text-zinc-500">
        <span className="tabular-nums">
          {index + 1} / {deck.length}
        </span>
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
          <div
            className="h-full rounded-full bg-indigo-500 transition-all"
            style={{ width: `${(index / deck.length) * 100}%` }}
          />
        </div>
        <span className="text-emerald-600 dark:text-emerald-400">{known} ✓</span>
        <button
          type="button"
          onClick={() => restart(shuffled(deck))}
          className="rounded-md p-1 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
          title="Barajar"
          aria-label="Barajar tarjetas"
        >
          <Shuffle className="h-3.5 w-3.5" />
        </button>
      </div>

      {/* Tarjeta con volteo 3D */}
      <button
        type="button"
        onClick={() => setFlipped((f) => !f)}
        className="flip-card block h-72 w-full text-left focus:outline-none"
        aria-label={flipped ? "Mostrar pregunta" : "Mostrar respuesta"}
      >
        <div className={`flip-card-inner ${flipped ? "is-flipped" : ""}`}>
          <div className="flip-card-face flex flex-col rounded-2xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
            <span className="text-[11px] font-semibold tracking-wider text-indigo-500 uppercase">
              Pregunta
            </span>
            <p className="m-auto text-center text-lg leading-snug font-medium">{card.front}</p>
            <span className="text-center text-[11px] text-zinc-400">
              Pulsa o usa la barra espaciadora para ver la respuesta
            </span>
          </div>
          <div className="flip-card-face flip-card-back flex flex-col rounded-2xl border border-indigo-200 bg-indigo-50 p-6 shadow-sm dark:border-indigo-500/30 dark:bg-indigo-950/40">
            <span className="text-[11px] font-semibold tracking-wider text-indigo-500 uppercase">
              Respuesta
            </span>
            <p className="m-auto text-center text-base leading-relaxed">{card.back}</p>
          </div>
        </div>
      </button>

      {card.source && (
        <div className="mt-3 flex justify-center">
          <SourceChip source={card.source} onOpen={onOpenSource} />
        </div>
      )}

      {/* Controles */}
      <div className="mt-4 flex items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => go(-1)}
          disabled={index === 0}
          className="rounded-lg p-2 text-zinc-500 hover:bg-zinc-100 disabled:opacity-30 dark:hover:bg-zinc-800"
          aria-label="Anterior"
        >
          <ArrowLeft className="h-4 w-4" />
        </button>
        {flipped ? (
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => mark("review")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm font-medium text-red-700 hover:bg-red-100 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300"
            >
              <XIcon className="h-4 w-4" /> No lo sabía <kbd className="ml-1 text-[10px] opacity-60">1</kbd>
            </button>
            <button
              type="button"
              onClick={() => mark("known")}
              className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-sm font-medium text-emerald-700 hover:bg-emerald-100 dark:border-emerald-500/30 dark:bg-emerald-500/10 dark:text-emerald-300"
            >
              <Check className="h-4 w-4" /> Lo sabía <kbd className="ml-1 text-[10px] opacity-60">2</kbd>
            </button>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setFlipped(true)}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
          >
            Ver respuesta
          </button>
        )}
        <button
          type="button"
          onClick={() => go(1)}
          className="rounded-lg p-2 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
          aria-label="Siguiente"
        >
          <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
