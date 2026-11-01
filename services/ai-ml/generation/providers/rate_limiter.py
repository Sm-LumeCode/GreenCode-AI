"""
Local Token-Per-Minute (TPM) rate limiter.

Implements a sliding-window token bucket to throttle LLM API requests according
to configured provider limits (e.g. GROQ_TPM, default 8000 tokens/min).
"""
from __future__ import annotations

import asyncio
import collections
import time
from typing import Deque, Optional, Tuple


class TokenBucketLimiter:
    """
    Sliding-window token-per-minute (TPM) limiter.

    Tracks token consumption across a moving 60-second window.
    """

    def __init__(self, tpm: int = 8000, window_seconds: float = 60.0) -> None:
        self.tpm = max(1, tpm)
        self.window_seconds = window_seconds
        self._history: Deque[Tuple[float, int]] = collections.deque()
        self._lock: Optional[asyncio.Lock] = None

    def _get_lock(self) -> asyncio.Lock:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if self._lock is None or (loop is not None and getattr(self._lock, "_loop", None) not in (loop, None)):
            self._lock = asyncio.Lock()
        return self._lock

    def _purge(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._history and self._history[0][0] <= cutoff:
            self._history.popleft()

    def current_tokens_used(self, now: float | None = None) -> int:
        current_time = time.time() if now is None else now
        self._purge(current_time)
        return sum(count for _, count in self._history)

    async def acquire(self, tokens: int, max_wait: float = 60.0) -> float:
        """
        Wait if necessary until the requested token count can be accommodated
        within the sliding TPM window.

        Returns the total seconds waited.
        Raises TimeoutError if wait exceeds *max_wait*.
        """
        total_waited = 0.0
        async with self._get_lock():
            while True:
                now = time.time()
                self._purge(now)
                current_used = sum(count for _, count in self._history)

                if current_used + tokens <= self.tpm or not self._history:
                    # Within limit, or bucket empty (allow single large request)
                    self._history.append((now, tokens))
                    return total_waited

                # Calculate wait time until the oldest record expires
                oldest_time, oldest_tokens = self._history[0]
                wait_time = (oldest_time + self.window_seconds) - now + 0.05
                if wait_time <= 0:
                    wait_time = 0.05

                if total_waited + wait_time > max_wait:
                    raise TimeoutError(
                        f"TPM limiter exceeded max wait of {max_wait}s "
                        f"(requested {tokens} tokens, used {current_used}/{self.tpm})"
                    )

                await asyncio.sleep(wait_time)
                total_waited += wait_time

    def reset(self) -> None:
        """Clear all historical token usage."""
        self._history.clear()

