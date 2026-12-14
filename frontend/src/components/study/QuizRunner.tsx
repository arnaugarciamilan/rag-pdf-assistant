import { useState } from "react";
import { ArrowRight, CheckCircle2, RotateCcw, Trophy, XCircle } from "lucide-react";
import type { OpenSourceHandler, QuizQuestion } from "../../types";
import SourceChip from "../SourceChip";

interface QuizRunnerProps {
  questions: QuizQuestion[];
  onOpenSource: OpenSourceHandler;
}

const LETTERS = ["A", "B", "C", "D"];

function grade(pct: number): { label: string; color: string } {
  if (pct >= 90) return { label: "¡Excelente!", color: "text-emerald-600 dark:text-emerald-400" };
  if (pct >= 70) return { label: "¡Muy bien!", color: "text-emerald-600 dark:text-emerald-400" };
  if (pct >= 50) return { label: "Aprobado", color: "text-amber-600 dark:text-amber-400" };
  return { label: "Toca repasar", color: "text-red-600 dark:text-red-400" };
}

export default function QuizRunner({ questions, onOpenSource }: QuizRunnerProps) {
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<(number | null)[]>(() => questions.map(() => null));

  const finished = index >= questions.length;
  const q = questions[index];
  const selected = answers[index] ?? null;
  const correctCount = answers.filter((a, i) => a === questions[i]?.correct_index).length;

  function choose(option: number) {
    if (selected !== null) return;
    setAnswers((prev) => prev.map((a, i) => (i === index ? option : a)));
  }

  function restart() {
    setAnswers(questions.map(() => null));
    setIndex(0);
  }

  if (finished || !q) {
    const pct = Math.round((correctCount / questions.length) * 100);
    const { label, color } = grade(pct);
    const mistakes = questions
      .map((question, i) => ({ question, answer: answers[i] }))
      .filter(({ question, answer }) => answer !== question.correct_index);

    return (
      <div className="animate-fade-in-up mx-auto max-w-2xl space-y-4">
        <div className="rounded-2xl border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900">
          <Trophy className="mx-auto h-8 w-8 text-amber-500" />
          <p className={`mt-3 text-lg font-semibold ${color}`}>{label}</p>
          <p className="mt-1 text-4xl font-bold tabular-nums">
            {correctCount}
            <span className="text-xl text-zinc-400">/{questions.length}</span>
          </p>
          <p className="text-sm text-zinc-500">{pct}% de aciertos</p>
          <button
            type="button"
            onClick={restart}
            className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-500"
          >
            <RotateCcw className="h-4 w-4" /> Repetir test
          </button>
        </div>

        {mistakes.length > 0 && (
          <div className="rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-900">
            <h4 className="mb-3 text-sm font-semibold">Revisa tus fallos</h4>
            <ul className="space-y-4">
              {mistakes.map(({ question, answer }) => (
                <li key={question.question} className="text-sm">
                  <p className="font-medium">{question.question}</p>
                  {answer !== null && answer !== undefined && (
                    <p className="mt-1 text-red-600 dark:text-red-400">
                      Tu respuesta: {question.options[answer]}
                    </p>
                  )}
                  <p className="text-emerald-700 dark:text-emerald-400">
                    Correcta: {question.options[question.correct_index]}
                  </p>
                  <p className="mt-1 text-zinc-500">{question.explanation}</p>
                  {question.source && (
                    <SourceChip source={question.source} onOpen={onOpenSource} className="mt-2" />
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-3 flex items-center gap-3 text-xs text-zinc-500">
        <span className="tabular-nums">
          Pregunta {index + 1} de {questions.length}
        </span>
        <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
          <div
            className="h-full rounded-full bg-indigo-500 transition-all"
            style={{ width: `${(index / questions.length) * 100}%` }}
          />
        </div>
        <span className="tabular-nums">{correctCount} aciertos</span>
      </div>

      <div className="animate-fade-in-up rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
        <p className="text-base leading-snug font-medium">{q.question}</p>

        <div className="mt-5 grid gap-2">
          {q.options.map((option, i) => {
            const isCorrect = i === q.correct_index;
            const isChosen = i === selected;
            const revealed = selected !== null;
            const style = !revealed
              ? "border-zinc-200 hover:border-indigo-300 hover:bg-indigo-50/60 dark:border-zinc-700 dark:hover:border-indigo-500/40 dark:hover:bg-indigo-500/5"
              : isCorrect
                ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-500/40 dark:bg-emerald-500/10 dark:text-emerald-200"
                : isChosen
                  ? "border-red-300 bg-red-50 text-red-800 dark:border-red-500/40 dark:bg-red-500/10 dark:text-red-200"
                  : "border-zinc-200 opacity-60 dark:border-zinc-800";
            return (
              <button
                key={option}
                type="button"
                onClick={() => choose(i)}
                disabled={revealed}
                className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-left text-sm transition ${style}`}
              >
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-zinc-100 text-xs font-semibold text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                  {LETTERS[i]}
                </span>
                <span className="flex-1">{option}</span>
                {revealed && isCorrect && <CheckCircle2 className="h-4 w-4 shrink-0" />}
                {revealed && isChosen && !isCorrect && <XCircle className="h-4 w-4 shrink-0" />}
              </button>
            );
          })}
        </div>

        {selected !== null && (
          <div className="animate-fade-in-up mt-5 rounded-xl bg-zinc-50 p-4 dark:bg-zinc-800/50">
            <p
              className={`text-sm font-semibold ${
                selected === q.correct_index
                  ? "text-emerald-700 dark:text-emerald-400"
                  : "text-red-700 dark:text-red-400"
              }`}
            >
              {selected === q.correct_index ? "¡Correcto!" : "Incorrecto"}
            </p>
            <p className="mt-1 text-sm leading-relaxed text-zinc-600 dark:text-zinc-300">
              {q.explanation}
            </p>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              {q.source ? <SourceChip source={q.source} onOpen={onOpenSource} /> : <span />}
              <button
                type="button"
                onClick={() => setIndex((i) => i + 1)}
                autoFocus
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-500"
              >
                {index + 1 === questions.length ? "Ver resultado" : "Siguiente"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
