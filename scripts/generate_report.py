"""Generate benchmark reports from existing result files."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.benchmark.reporter import BenchmarkReporter


def main():
    parser = argparse.ArgumentParser(description="Generate MiMo Benchmark Report")
    parser.add_argument("--input", "-i", required=True, help="Path to benchmark results JSON")
    parser.add_argument("--output", "-o", default="reports", help="Output directory")
    parser.add_argument("--format", choices=["json", "markdown", "both"], default="both")
    args = parser.parse_args()

    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)

    reporter = BenchmarkReporter(output_dir=args.output)
    for result in data.get("results", []):
        reporter.add_result(result)

    if args.format in ("json", "both"):
        print(f"JSON report: {reporter.generate_json()}")
    if args.format in ("markdown", "both"):
        print(f"Markdown report: {reporter.generate_markdown()}")
    reporter.print_console_summary()


if __name__ == "__main__":
    main()
