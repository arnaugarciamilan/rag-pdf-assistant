/**
 * Identificador anónimo de este navegador. En la demo pública el backend lo usa para que
 * cada visitante vea solo sus propios PDFs. No contiene datos personales.
 */
const KEY = "docchat-session";
let memoryId: string | null = null;

function randomId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) return crypto.randomUUID();
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}-${Math.random()
    .toString(36)
    .slice(2)}`;
}

export function getSessionId(): string {
  try {
    const stored = localStorage.getItem(KEY);
    if (stored) return stored;
    const id = randomId();
    localStorage.setItem(KEY, id);
    return id;
  } catch {
    // Sin almacenamiento (modo privado estricto): se mantiene mientras dure la pestaña.
    memoryId ??= randomId();
    return memoryId;
  }
}
