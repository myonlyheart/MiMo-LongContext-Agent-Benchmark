"""Metrics collection and statistical analysis for benchmark runs."""

import time
import statistics
from dataclasses import dataclass, field
from collections import defaultdict
from typing import Optional


@dataclass
class BenchmarkMetrics:
    suite_name: str
    started_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    total_requests: int = 0
    success_count: int = 0
    error_count: int = 0
    timeout_count: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    latencies: list[float] = field(default_factory=list)
    first_token_latencies: list[float] = field(default_factory=list)
    errors_by_type: dict = field(default_factory=lambda: defaultdict(int))


class MetricsCollector:
    """Collects and computes benchmark metrics."""

    def __init__(self, suite_name: str):
        self.metrics = BenchmarkMetrics(suite_name=suite_name)

    def record_success(self, prompt_tokens: int, completion_tokens: int,
                       latency_ms: float, ttft_ms: float = 0):
        self.metrics.total_requests += 1
        self.metrics.success_count += 1
        self.metrics.total_prompt_tokens += prompt_tokens
        self.metrics.total_completion_tokens += completion_tokens
        self.metrics.total_tokens += prompt_tokens + completion_tokens
        self.metrics.latencies.append(latency_ms)
        if ttft_ms > 0:
            self.metrics.first_token_latencies.append(ttft_ms)

    def record_error(self, error_type: str = "unknown"):
        self.metrics.total_requests += 1
        self.metrics.error_count += 1
        self.metrics.errors_by_type[error_type] += 1

    def record_timeout(self):
        self.metrics.timeout_count += 1

    def finish(self):
        self.metrics.completed_at = time.time()

    def compute(self) -> dict:
        m = self.metrics
        elapsed = (m.completed_at or time.time()) - m.started_at
        lat = m.latencies
        sorted_lat = sorted(lat) if lat else []

        def percentile(data: list[float], p: float) -> float:
            if not data:
                return 0.0
            k = (len(data) - 1) * p / 100
            f = int(k)
            c = min(f + 1, len(data) - 1)
            return data[f] + (k - f) * (data[c] - data[f]) if f < c else data[f]

        throughput = m.total_requests / elapsed if elapsed > 0 else 0
        tokens_per_second = m.total_tokens / elapsed if elapsed > 0 else 0
        success_rate = (m.success_count / m.total_requests * 100) if m.total_requests else 0

        return {
            "suite": m.suite_name,
            "duration_seconds": round(elapsed, 1),
            "total_requests": m.total_requests,
            "success_count": m.success_count,
            "error_count": m.error_count,
            "timeout_count": m.timeout_count,
            "success_rate_pct": round(success_rate, 2),
            "throughput_rps": round(throughput, 2),
            "tokens_per_second": round(tokens_per_second, 1),
            "total_tokens": m.total_tokens,
            "prompt_tokens": m.total_prompt_tokens,
            "completion_tokens": m.total_completion_tokens,
            "latency_ms": {
                "min": round(min(lat), 1) if lat else 0,
                "max": round(max(lat), 1) if lat else 0,
                "avg": round(statistics.mean(lat), 1) if lat else 0,
                "p50": round(percentile(sorted_lat, 50), 1),
                "p95": round(percentile(sorted_lat, 95), 1),
                "p99": round(percentile(sorted_lat, 99), 1),
            },
            "ttft_ms": {
                "avg": round(statistics.mean(m.first_token_latencies), 1)
                if m.first_token_latencies else 0,
            },
            "errors_by_type": dict(m.errors_by_type),
        }
