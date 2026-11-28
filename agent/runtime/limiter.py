import asyncio
from contextlib import asynccontextmanager


class AdaptiveLimiter:
    """Add one slot after a clean window, halve on overload."""
    def __init__(self, start=5, maximum=20):
        self.limit = start
        self.maximum = maximum
        self.active = self.successes = 0
        self.condition = asyncio.Condition()

    @asynccontextmanager
    async def slot(self):
        async with self.condition:
            await self.condition.wait_for(lambda: self.active < self.limit)
            self.active += 1
        try:
            yield
        finally:
            async with self.condition:
                self.active -= 1
                self.condition.notify_all()

    def observe(self, overloaded=False):
        if overloaded:
            self.successes = 0
            self.limit = max(1, self.limit // 2)
        else:
            self.successes += 1
            if self.successes >= self.limit:
                self.limit = min(self.maximum, self.limit + 1)
                self.successes = 0
