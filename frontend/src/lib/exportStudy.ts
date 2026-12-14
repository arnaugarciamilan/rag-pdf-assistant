import type { StudyKind, StudyResults, Source } from "../types";

function cite(source: Source | null): string {
  return source ? ` _(${source.filename}, pág. ${source.page_number})_` : "";
}

function slug(text: string): string {
  return (
    text
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 40) || "docchat"
  );
}

function download(content: string, filename: string, mime: string): void {
  const blob = new Blob([content], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Flashcards en TSV: se importa directamente en Anki (Archivo → Importar). */
export function flashcardsToTsv(data: StudyResults["flashcards"]): string {
  const clean = (t: string) => t.replace(/[\t\r\n]+/g, " ").trim();
  return data.cards.map((c) => `${clean(c.front)}\t${clean(c.back)}`).join("\n");
}

export function toMarkdown<K extends StudyKind>(kind: K, data: StudyResults[K]): string {
  switch (kind) {
    case "flashcards": {
      const d = data as StudyResults["flashcards"];
      return [
        "# Flashcards",
        "",
        ...d.cards.flatMap((c, i) => [`**${i + 1}. ${c.front}**`, "", `${c.back}${cite(c.source)}`, ""]),
      ].join("\n");
    }
    case "quiz": {
      const d = data as StudyResults["quiz"];
      const letters = "ABCD";
      return [
        "# Test",
        "",
        ...d.questions.flatMap((q, i) => [
          `### ${i + 1}. ${q.question}`,
          "",
          ...q.options.map((o, j) => `- ${letters[j]}) ${o}`),
          "",
          `**Respuesta:** ${letters[q.correct_index]}) ${q.options[q.correct_index] ?? ""}`,
          "",
          `${q.explanation}${cite(q.source)}`,
          "",
        ]),
      ].join("\n");
    }
    case "summary": {
      const d = data as StudyResults["summary"];
      return [
        `# ${d.title}`,
        "",
        d.overview,
        "",
        "**Conceptos clave:** " + d.key_concepts.join(" · "),
        "",
        ...d.sections.flatMap((s, i) => [
          `## ${i + 1}. ${s.heading}`,
          "",
          ...s.points.map((p) => `- ${p}`),
          "",
          ...(s.sources.length
            ? [`_Fuentes: ${s.sources.map((x) => `${x.filename} p. ${x.page_number}`).join(", ")}_`, ""]
            : []),
        ]),
      ].join("\n");
    }
    case "glossary": {
      const d = data as StudyResults["glossary"];
      return [
        "# Glosario",
        "",
        ...d.terms.flatMap((t) => [`**${t.term}**: ${t.definition}${cite(t.source)}`, ""]),
      ].join("\n");
    }
    default:
      return "";
  }
}

export function exportMarkdown<K extends StudyKind>(kind: K, data: StudyResults[K]): void {
  const base = kind === "summary" ? slug((data as StudyResults["summary"]).title) : kind;
  download(toMarkdown(kind, data), `${base}.md`, "text/markdown");
}

export function exportAnki(data: StudyResults["flashcards"]): void {
  download(flashcardsToTsv(data), "flashcards-anki.txt", "text/tab-separated-values");
}
