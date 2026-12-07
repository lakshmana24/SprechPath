"""Concurrency cap for active exam sessions using asyncio.Semaphore."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

logger = logging.getLogger("sprechpath.limits")

SEAT_FULL_MESSAGE = "all exam seats are taken, try again in a few minutes"


class SessionLimitError(Exception):
    """Raised when all concurrent exam seats are occupied."""


class SessionLimiter:
    """Async semaphore wrapper enforcing MAX_CONCURRENT_SESSIONS."""

    def __init__(self, max_sessions: int) -> None:
        if max_sessions < 1:
            raise ValueError("max_sessions must be at least 1")
        self._max_sessions = max_sessions
        self._semaphore = asyncio.Semaphore(max_sessions)
        self._active = 0

    @property
    def capacity(self) -> int:
        """Maximum concurrent sessions allowed."""
        return self._max_sessions

    @property
    def active_count(self) -> int:
        """Current number of acquired exam seats."""
        return self._active

    async def try_acquire(self) -> bool:
        """Acquire a seat immediately if available; return False when full."""
        if self._semaphore.locked():
            return False
        await self._semaphore.acquire()
        self._active += 1
        return True

    def release(self) -> None:
        """Release one previously acquired seat."""
        if self._active <= 0:
            logger.warning("Attempted to release session seat with active_count=0")
            return
        self._active -= 1
        self._semaphore.release()

    @asynccontextmanager
    async def hold(self) -> AsyncIterator[None]:
        """Acquire a seat for the context lifetime and always release on exit."""
        acquired = await self.try_acquire()
        if not acquired:
            raise SessionLimitError(SEAT_FULL_MESSAGE)
        try:
            yield
        finally:
            self.release()
