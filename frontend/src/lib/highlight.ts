/** Utilidades para resaltar en la capa de texto de pdf.js el fragmento citado. */

const MIN_PARTIAL = 8;

export function normalizeForMatch(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ").trim();
}

/**
 * Devuelve el rango [inicio, fin) del texto de un ítem de pdf.js que forma parte de la cita,
 * o null. Cubre los casos habituales: el ítem está dentro de la cita, la cita está dentro
 * del ítem (líneas largas) o la cita empieza o termina a mitad de una línea.
 */
export function highlightRange(itemText: string, excerpt: string): [number, number] | null {
  const s = itemText.toLowerCase();
  const piece = s.trim();
  if (!piece || !excerpt) return null;
  if (piece.length < 3 && !/^\d+$/.test(piece)) return null;

  if (excerpt.includes(normalizeForMatch(piece))) return [0, s.length];

  const inside = s.indexOf(excerpt);
  if (inside !== -1) return [inside, inside + excerpt.length];

  const max = Math.min(s.length, excerpt.length);
  // La cita empieza al final de esta línea.
  for (let k = max; k >= MIN_PARTIAL; k--) {
    if (s.endsWith(excerpt.slice(0, k))) return [s.length - k, s.length];
  }
  // La cita termina al principio de esta línea.
  for (let k = max; k >= MIN_PARTIAL; k--) {
    if (s.startsWith(excerpt.slice(excerpt.length - k))) return [0, k];
  }
  return null;
}

export function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/** HTML del ítem con la parte citada envuelta en <mark class="pdf-hl">. */
export function renderHighlighted(itemText: string, excerpt: string): string {
  const range = highlightRange(itemText, excerpt);
  if (!range) return escapeHtml(itemText);
  const [start, end] = range;
  return (
    escapeHtml(itemText.slice(0, start)) +
    `<mark class="pdf-hl">${escapeHtml(itemText.slice(start, end))}</mark>` +
    escapeHtml(itemText.slice(end))
  );
}
