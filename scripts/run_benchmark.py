"""Entry point for running MiMo benchmarks."""

import asyncio
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.benchmark.runner import BenchmarkRunner


def main():
    parser = argparse.ArgumentParser(description="MiMo Benchmark Runner")
    parser.add_argument("--suite", choices=["full", "long-context", "codebase", "multi-agent", "concurrency"],
                        default="full", help="Benchmark suite to run")
    parser.add_argument("--config", default="config/config.yaml", help="Path to config file")
    parser.add_argument("--document", default="data/samples/sample_long_text.txt")
    parser.add_argument("--repo", default=None, help="Repository path for codebase analysis")
    parser.add_argument("--qps", type=int, default=50)
    parser.add_argument("--duration", type=int, default=60)

    args = parser.parse_args()
    runner = BenchmarkRunner(config_path=args.config)

    async def run():
        if args.suite == "full":
            return await runner.run_full_benchmark(
                document_path=args.document, repo_path=args.repo,
                concurrency_qps=args.qps, concurrency_duration=args.duration)
        elif args.suite == "long-context":
            return await runner.run_long_context_suite(args.document)
        elif args.suite == "codebase":
            if not args.repo:
                print("Error: --repo required for codebase suite")
                sys.exit(1)
            return await runner.run_codebase_suite(args.repo)
        elif args.suite == "multi-agent":
            return await runner.run_multi_agent_suite()
        elif args.suite == "concurrency":
            return await runner.run_concurrency_stress_test(args.qps, args.duration)

    result = asyncio.run(run())
    print(f"\nReports: {runner.reporter.output_dir}")


if __name__ == "__main__":
    main()
