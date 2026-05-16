"""Unit tests for core modules."""

import pytest
import asyncio
import tempfile
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.token_tracker import TokenTracker
from src.core.scheduler import TaskScheduler, TaskStatus
from src.benchmark.metrics import MetricsCollector


class TestTokenTracker:
    def test_record_and_stats(self):
        tracker = TokenTracker(total_budget=1000000, daily_budget=100000)
        tracker.record(prompt_tokens=100, completion_tokens=50, model="test", test_suite="unit")
        assert tracker.total_tokens == 150
        assert tracker.prompt_tokens == 100
        assert tracker.completion_tokens == 50
        assert tracker.budget_remaining == 1000000 - 150

    def test_budget_alert(self):
        tracker = TokenTracker(total_budget=1000, daily_budget=100)
        tracker.record(prompt_tokens=500, completion_tokens=100)
        alert = tracker.check_budget_alert()
        assert alert is not None
        assert "60.0%" in alert

    def test_daily_usage(self):
        tracker = TokenTracker(total_budget=1000000, daily_budget=100000)
        tracker.record(prompt_tokens=500, completion_tokens=500)
        assert tracker.get_daily_usage() == 1000

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "usage.json")
            tracker = TokenTracker(storage_path=path)
            tracker.record(prompt_tokens=300, completion_tokens=200)
            tracker.save()

            tracker2 = TokenTracker(storage_path=path)
            assert tracker2.total_tokens == 500
            assert tracker2._total_prompt == 300
            assert tracker2._total_completion == 200


class TestTaskScheduler:
    @pytest.mark.asyncio
    async def test_submit_and_wait(self):
        scheduler = TaskScheduler(max_concurrency=10)

        async def dummy_task():
            await asyncio.sleep(0.01)
            return "done"

        task = await scheduler.submit(dummy_task, name="test")
        await scheduler.wait_all()
        assert task.status == TaskStatus.COMPLETED
        assert task.result == "done"

    @pytest.mark.asyncio
    async def test_batch_submit(self):
        scheduler = TaskScheduler(max_concurrency=10)
        factories = []
        for i in range(5):
            async def make_task(val=i):
                await asyncio.sleep(0.01)
                return val
            factories.append((make_task, f"task-{i}"))
        tasks = await scheduler.submit_batch(factories)
        assert len(tasks) == 5
        assert all(t.status == TaskStatus.COMPLETED for t in tasks)

    @pytest.mark.asyncio
    async def test_retry_on_failure(self):
        scheduler = TaskScheduler(max_concurrency=10)
        call_count = 0

        async def flaky_task():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("temporary error")
            return "recovered"

        task = await scheduler.submit(flaky_task, name="flaky", max_retries=3)
        await scheduler.wait_all()
        assert task.status == TaskStatus.COMPLETED
        assert call_count == 3


class TestMetricsCollector:
    def test_record_and_compute(self):
        collector = MetricsCollector("test_suite")
        collector.record_success(prompt_tokens=100, completion_tokens=50, latency_ms=200)
        collector.record_success(prompt_tokens=200, completion_tokens=100, latency_ms=300)
        collector.record_error("timeout")
        collector.finish()

        result = collector.compute()
        assert result["total_requests"] == 3
        assert result["success_count"] == 2
        assert result["error_count"] == 1
        assert result["total_tokens"] == 450
        assert result["latency_ms"]["avg"] == 250.0

    def test_percentile(self):
        collector = MetricsCollector("test")
        for i in range(100):
            collector.record_success(prompt_tokens=10, completion_tokens=5, latency_ms=i)
        collector.finish()
        result = collector.compute()
        assert result["latency_ms"]["p50"] == pytest.approx(49.5, 0.1)
        assert result["latency_ms"]["p95"] == pytest.approx(94.0, 1)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
