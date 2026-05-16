"""Main benchmark runner - orchestrates all test suites."""

import asyncio
import time
from pathlib import Path
from typing import Optional

from ..core.api_client import MiMoClient, CompletionRequest, ChatMessage
from ..core.scheduler import TaskScheduler
from ..core.token_tracker import TokenTracker
from ..modules.long_context import LongContextTester
from ..modules.codebase_analyzer import CodebaseAnalyzer
from ..modules.multi_agent import MultiAgentOrchestrator
from ..utils.logger import setup_logger, BenchmarkContext
from .metrics import MetricsCollector
from .reporter import BenchmarkReporter


class BenchmarkRunner:
    """Orchestrates all benchmark suites and collects results."""

    def __init__(self, config_path: str = "config/config.yaml"):
        self.client = MiMoClient(config_path)
        self.scheduler = TaskScheduler(max_concurrency=50)
        self.token_tracker = TokenTracker()
        self.reporter = BenchmarkReporter()
        self.logger = setup_logger()

    async def run_long_context_suite(self, document_path: str = "data/samples/sample_long_text.txt") -> dict:
        with BenchmarkContext(self.logger, "long_context"):
            tester = LongContextTester(self.client)
            metrics = MetricsCollector("long_context")
            await tester.run_full_suite(document_path)
            for r in tester.results:
                if r.success:
                    metrics.record_success(
                        prompt_tokens=r.input_tokens_est,
                        completion_tokens=r.output_tokens,
                        latency_ms=r.latency_ms,
                    )
                    self.token_tracker.record(
                        prompt_tokens=r.input_tokens_est,
                        completion_tokens=r.output_tokens,
                        test_suite="long_context",
                    )
                else:
                    metrics.record_error(r.error or "unknown")
            metrics.finish()
            result = {**metrics.compute(), **tester.get_summary()}
            self.reporter.add_result(result)
            return result

    async def run_codebase_suite(self, repo_path: str) -> dict:
        with BenchmarkContext(self.logger, "codebase"):
            analyzer = CodebaseAnalyzer(self.client)
            metrics = MetricsCollector("codebase")
            try:
                report = await analyzer.run_full_analysis(repo_path)
                metrics.record_success(prompt_tokens=10000, completion_tokens=report.token_usage.get("total", 0), latency_ms=1000)
                self.token_tracker.record(prompt_tokens=10000, completion_tokens=report.token_usage.get("total", 0), test_suite="codebase")
                metrics.finish()
                result = {**metrics.compute(), "total_files": report.total_files, "total_lines": report.total_lines, "languages": report.languages}
                self.reporter.add_result(result)
                return result
            except Exception as e:
                metrics.record_error(str(e))
                metrics.finish()
                return metrics.compute()

    async def run_multi_agent_suite(self, requirements: Optional[list[str]] = None) -> dict:
        with BenchmarkContext(self.logger, "multi_agent"):
            if requirements is None:
                requirements = [
                    "Build a REST API endpoint for user authentication with JWT",
                    "Create a data processing pipeline for CSV file analysis",
                    "Design a rate-limiting middleware for API gateway",
                ]
            orchestrator = MultiAgentOrchestrator(self.client)
            metrics = MetricsCollector("multi_agent")
            try:
                results = await orchestrator.run_concurrent(requirements, max_parallel=3)
                success_count = sum(1 for r in results if isinstance(r, dict) and r.get("all_success"))
                for _ in range(success_count):
                    metrics.record_success(prompt_tokens=5000, completion_tokens=10000, latency_ms=5000)
                for _ in range(len(results) - success_count):
                    metrics.record_error("agent_failure")
                total_tokens = sum(r.get("total_tokens", 0) for r in results if isinstance(r, dict))
                self.token_tracker.record(prompt_tokens=len(requirements) * 5000, completion_tokens=total_tokens, test_suite="multi_agent")
                metrics.finish()
                result = {**metrics.compute(), **orchestrator.get_stats()}
                self.reporter.add_result(result)
                return result
            except Exception as e:
                metrics.record_error(str(e))
                metrics.finish()
                return metrics.compute()

    async def run_concurrency_stress_test(self, qps: int = 50, duration_seconds: int = 60) -> dict:
        with BenchmarkContext(self.logger, "concurrency_stress"):
            metrics = MetricsCollector("concurrency_stress")

            async def make_request():
                req = CompletionRequest(
                    messages=[ChatMessage(role="user", content="Respond with OK")],
                    model=self.client.model, max_tokens=5,
                )
                start = time.time()
                try:
                    resp = await self.client.complete(req)
                    latency = (time.time() - start) * 1000
                    metrics.record_success(prompt_tokens=10, completion_tokens=resp.usage.completion_tokens, latency_ms=latency)
                    self.token_tracker.record(prompt_tokens=10, completion_tokens=resp.usage.completion_tokens, test_suite="concurrency_stress")
                except Exception as e:
                    metrics.record_error(str(e))

            interval = 1.0 / qps if qps > 0 else 0.01
            deadline = time.time() + duration_seconds
            tasks = []
            while time.time() < deadline:
                tasks.append(asyncio.create_task(make_request()))
                await asyncio.sleep(interval)
            await asyncio.gather(*tasks, return_exceptions=True)
            metrics.finish()
            result = metrics.compute()
            self.reporter.add_result(result)
            return result

    async def run_full_benchmark(self, document_path: str = "data/samples/sample_long_text.txt", repo_path: Optional[str] = None, concurrency_qps: int = 50, concurrency_duration: int = 60) -> dict:
        self.logger.info("Starting full benchmark suite")
        start = time.time()
        results = {}
        self.logger.info("Phase 1/4: Long Context")
        if Path(document_path).exists():
            results["long_context"] = await self.run_long_context_suite(document_path)
        self.logger.info("Phase 2/4: Codebase Analysis")
        if repo_path and Path(repo_path).exists():
            results["codebase"] = await self.run_codebase_suite(repo_path)
        else:
            self_path = Path(__file__).parent.parent.parent
            results["codebase"] = await self.run_codebase_suite(str(self_path))
        self.logger.info("Phase 3/4: Multi-Agent")
        results["multi_agent"] = await self.run_multi_agent_suite()
        self.logger.info(f"Phase 4/4: Concurrency Stress ({concurrency_qps} QPS)")
        results["concurrency"] = await self.run_concurrency_stress_test(qps=concurrency_qps, duration_seconds=concurrency_duration)
        elapsed = time.time() - start
        self.logger.info(f"Completed in {elapsed:.0f}s")
        json_path = self.reporter.generate_json()
        md_path = self.reporter.generate_markdown()
        self.reporter.print_console_summary()
        self.token_tracker.save()
        return {"results": results, "total_elapsed_seconds": round(elapsed, 1), "token_stats": self.token_tracker.get_stats(), "reports": {"json": json_path, "markdown": md_path}}
