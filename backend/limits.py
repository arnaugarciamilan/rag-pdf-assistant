"""Límites de uso en memoria para la demo pública (una sola instancia, sin Redis)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import UTC, datetime

from errors import RateLimitError


class RateLimiter:
    """Ventana deslizante de 60 s por clave más un tope diario global.

    Protege la cuota de Gemini: cada llamada a chat o estudio cuenta como una petición.
    """

    def __init__(self, per_minute: int, daily_cap: int) -> None:
        self.per_minute = per_minute
        self.daily_cap = daily_cap
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._day = ""
        self._day_count = 0
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            if self.daily_cap:
                today = datetime.now(UTC).strftime("%Y-%m-%d")
                if today != self._day:
                    self._day, self._day_count = today, 0
                if self._day_count >= self.daily_cap:
                    raise RateLimitError(
                        "La demo ha alcanzado el límite de uso de hoy. Vuelve a intentarlo mañana."
                    )

            if self.per_minute:
                hits = self._hits[key]
                while hits and now - hits[0] >= 60:
                    hits.popleft()
                if len(hits) >= self.per_minute:
                    wait = int(60 - (now - hits[0])) + 1
                    raise RateLimitError(
                        f"Has hecho muchas peticiones seguidas. Espera {wait} s y vuelve a probar."
                    )
                hits.append(now)

            if self.daily_cap:
                self._day_count += 1
