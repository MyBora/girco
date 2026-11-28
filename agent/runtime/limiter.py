import asyncio
from contextlib import asynccontextmanager
from time import monotonic


class AdaptiveLimiter:
    """Add one slot after a clean window, halve on overload."""
    def __init__(self, start=5, maximum=20):
        self.limit = start
        self.maximum = maximum
        self.active = self.successes = 0
        self.condition = asyncio.Condition()
        self.resume_at = 0.0

    @asynccontextmanager
    async def slot(self):
        async with self.condition:
            while True:
                await self.condition.wait_for(lambda: self.active < self.limit)
                remaining = self.resume_at - monotonic()
                if remaining <= 0:
                    break
                try:
                    await asyncio.wait_for(self.condition.wait(), timeout=remaining)
                except TimeoutError:
                    pass
            self.active += 1
        try:
            yield
        finally:
            async with self.condition:
                self.active -= 1
                self.condition.notify_all()

    def observe(self, overloaded=False, cooldown=0):
        if overloaded:
            self.resume_at = max(self.resume_at, monotonic() + cooldown)
            self.successes = 0
            self.limit = max(1, self.limit // 2)
        else:
            self.successes += 1
            if self.successes >= self.limit:
                self.limit = min(self.maximum, self.limit + 1)
                self.successes = 0
