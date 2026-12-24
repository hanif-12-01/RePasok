"""Pembatas percobaan login di memori proses.

Hitungan hilang saat proses dimulai ulang dan tidak dibagi antarproses. Cukup untuk satu
proses `api`; bila `api` dijalankan lebih dari satu, pindahkan hitungannya ke database.
"""

from __future__ import annotations

import math
import time
from collections import deque
from threading import Lock
from typing import Callable

MAX_KEYS = 10_000


class AttemptLimiter:
    """Paling banyak `limit` percobaan per kunci dalam `window_seconds` terakhir."""

    def __init__(self, limit: int, window_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.limit = limit
        self.window = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = Lock()

    def attempt(self, key: str) -> int:
        """Catat percobaan. 0 = boleh; selain itu jumlah detik yang harus ditunggu."""
        now = self._clock()
        with self._lock:
            times = self._attempts.get(key, deque())
            while times and times[0] <= now - self.window:
                times.popleft()
            if len(times) >= self.limit:
                return max(1, math.ceil(times[0] + self.window - now))
            times.append(now)
            # Kunci terbaru di akhir, jadi yang dibuang saat penuh adalah yang paling lama diam.
            self._attempts.pop(key, None)
            self._attempts[key] = times
            if len(self._attempts) > MAX_KEYS:
                del self._attempts[next(iter(self._attempts))]
            return 0

    def reset(self, key: str) -> None:
        with self._lock:
            self._attempts.pop(key, None)


# Per nama pengguna, bukan per IP: di belakang rewrite web semua permintaan datang dari IP yang sama.
# Jendela sengaja pendek karena orang lain bisa memakai habis jatah sebuah nama akun.
login_limiter = AttemptLimiter(limit=10, window_seconds=60)
