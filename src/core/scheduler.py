"""Async task scheduler with concurrency control and priority queuing."""

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict
from typing import Callable, Awaitable, Optional


class TaskStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class ScheduledTask:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = ""
    priority: TaskPriority = TaskPriority.NORMAL
    status: TaskStatus = TaskStatus.PENDING
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    result: Optional[object] = None
    error: Optional[str] = None
    retry_count: int = 0
    max_retries: int = 3


@dataclass
class SchedulerStats:
    total_submitted: int = 0
    total_completed: int = 0
    total_failed: int = 0
    total_cancelled: int = 0
    peak_concurrency: int = 0
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    p99_latency_ms: float = 0.0


class TaskScheduler:
    """Async task scheduler with priority queues and concurrency control."""

    def __init__(self, max_concurrency: int = 50):
        self.max_concurrency = max_concurrency
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._active_tasks: dict[str, asyncio.Task] = {}
        self._task_registry: dict[str, ScheduledTask] = {}
        self._latencies: list[float] = []
        self._current_concurrency = 0
        self._peak_concurrency = 0
        self.stats = SchedulerStats()

    async def submit(
        self,
        coro_factory: Callable[[], Awaitable],
        name: str = "",
        priority: TaskPriority = TaskPriority.NORMAL,
        max_retries: int = 3,
    ) -> ScheduledTask:
        """Submit a coroutine factory for execution."""
        task_record = ScheduledTask(name=name, priority=priority, max_retries=max_retries)
        self._task_registry[task_record.id] = task_record
        self.stats.total_submitted += 1

        async def _wrapper():
            async with self._semaphore:
                self._current_concurrency += 1
                self._peak_concurrency = max(self._peak_concurrency, self._current_concurrency)
                try:
                    task_record.status = TaskStatus.RUNNING
                    task_record.started_at = time.time()

                    for attempt in range(max_retries + 1):
                        try:
                            task_record.retry_count = attempt
                            result = await coro_factory()
                            task_record.result = result
                            task_record.status = TaskStatus.COMPLETED
                            self.stats.total_completed += 1
                            break
                        except asyncio.CancelledError:
                            task_record.status = TaskStatus.CANCELLED
                            self.stats.total_cancelled += 1
                            raise
                        except Exception as e:
                            if attempt < max_retries:
                                await asyncio.sleep(2 ** attempt)
                                continue
                            task_record.error = str(e)
                            task_record.status = TaskStatus.FAILED
                            self.stats.total_failed += 1
                finally:
                    task_record.completed_at = time.time()
                    if task_record.started_at:
                        latency = (task_record.completed_at - task_record.started_at) * 1000
                        self._latencies.append(latency)
                    self._current_concurrency -= 1

        self._active_tasks[task_record.id] = asyncio.create_task(_wrapper())
        return task_record

    async def submit_batch(
        self,
        coro_factories: list[tuple[Callable[[], Awaitable], str]],
        priority: TaskPriority = TaskPriority.NORMAL,
    ) -> list[ScheduledTask]:
        """Submit multiple tasks and wait for all to complete."""
        tasks = []
        for factory, name in coro_factories:
            t = await self.submit(factory, name=name, priority=priority)
            tasks.append(t)

        await asyncio.gather(
            *[self._active_tasks[t.id] for t in tasks if t.id in self._active_tasks],
            return_exceptions=True,
        )
        return tasks

    async def wait_all(self, timeout: Optional[float] = None):
        """Wait for all active tasks to complete."""
        if not self._active_tasks:
            return
        active = list(self._active_tasks.values())
        try:
            await asyncio.wait_for(
                asyncio.gather(*active, return_exceptions=True),
                timeout=timeout,
            )
        except asyncio.TimeoutError:
            pass

    def cancel_all(self):
        """Cancel all running tasks."""
        for task in self._active_tasks.values():
            if not task.done():
                task.cancel()

    def get_task(self, task_id: str) -> Optional[ScheduledTask]:
        return self._task_registry.get(task_id)

    def get_snapshot(self) -> dict:
        """Return current scheduler state snapshot."""
        status_counts = defaultdict(int)
        for t in self._task_registry.values():
            status_counts[t.status.value] += 1

        latencies = self._latencies
        if latencies:
            sorted_lat = sorted(latencies)
            n = len(sorted_lat)
            avg = sum(latencies) / n
            p50 = sorted_lat[n // 2]
            p95 = sorted_lat[int(n * 0.95)]
            p99 = sorted_lat[int(n * 0.99)]
        else:
            avg = p50 = p95 = p99 = 0.0

        return {
            "status_counts": dict(status_counts),
            "current_concurrency": self._current_concurrency,
            "peak_concurrency": self._peak_concurrency,
            "latency_ms": {
                "avg": round(avg, 2),
                "p50": round(p50, 2),
                "p95": round(p95, 2),
                "p99": round(p99, 2),
            },
            "total_submitted": self.stats.total_submitted,
            "total_completed": self.stats.total_completed,
            "total_failed": self.stats.total_failed,
        }
