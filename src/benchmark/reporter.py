"""Report generation: JSON, Markdown, and console output."""

import json
import time
from pathlib import Path
from typing import Optional


class BenchmarkReporter:
    """Generates benchmark reports in multiple formats."""

    def __init__(self, output_dir: str = "reports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._results: list[dict] = []

    def add_result(self, result: dict):
        self._results.append(result)

    def generate_json(self, filename: Optional[str] = None) -> str:
        if filename is None:
            filename = f"benchmark_{time.strftime('%Y%m%d_%H%M%S')}.json"
        report = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_suites": len(self._results),
            "results": self._results,
            "aggregate": self._compute_aggregate(),
        }
        path = self.output_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        return str(path)

    def generate_markdown(self, filename: Optional[str] = None) -> str:
        if filename is None:
            filename = f"benchmark_{time.strftime('%Y%m%d_%H%M%S')}.md"
        lines = [
            "# MiMo Benchmark Report", "",
            f"**Generated:** {time.strftime('%Y-%m-%d %H:%M:%S')}", "",
            "---", "", "## Summary", "",
        ]
        agg = self._compute_aggregate()
        lines.append("| Metric | Value |")
        lines.append("|--------|-------|")
        lines.append(f"| Total Suites | {agg.get('total_suites', 0)} |")
        lines.append(f"| Total Requests | {agg.get('total_requests', 0):,} |")
        lines.append(f"| Total Tokens | {agg.get('total_tokens', 0):,} |")
        lines.append(f"| Success Rate | {agg.get('success_rate', 0)}% |")
        lines.append(f"| Avg P50 Latency | {agg.get('avg_p50_ms', 0)}ms |")
        lines.append("")

        for result in self._results:
            lines.append(f"## {result.get('suite', 'Unknown')}")
            lines.append("")
            for key, value in result.items():
                if isinstance(value, dict):
                    lines.append(f"### {key}")
                    for k, v in value.items():
                        lines.append(f"- **{k}**: {v}")
                else:
                    lines.append(f"- **{key}**: {value}")
            lines.append("")

        path = self.output_dir / filename
        path.write_text("\n".join(lines), encoding="utf-8")
        return str(path)

    def print_console_summary(self):
        agg = self._compute_aggregate()
        print("\n" + "=" * 60)
        print("  MiMo Benchmark Results")
        print("=" * 60)
        print(f"  Suites:        {agg.get('total_suites', 0)}")
        print(f"  Requests:      {agg.get('total_requests', 0):,}")
        print(f"  Tokens:        {agg.get('total_tokens', 0):,}")
        print(f"  Success Rate:  {agg.get('success_rate', 0)}%")
        print(f"  P50 Latency:   {agg.get('avg_p50_ms', 0)}ms")
        print(f"  P99 Latency:   {agg.get('avg_p99_ms', 0)}ms")
        print("=" * 60)

    def _compute_aggregate(self) -> dict:
        if not self._results:
            return {}
        total_requests = sum(r.get("total_requests", 0) for r in self._results)
        total_tokens = sum(r.get("total_tokens", 0) for r in self._results)
        success_count = sum(r.get("success_count", 0) for r in self._results)
        p50s = []
        p99s = []
        for r in self._results:
            lat = r.get("latency_ms", {})
            if isinstance(lat, dict):
                if lat.get("p50"):
                    p50s.append(lat["p50"])
                if lat.get("p99"):
                    p99s.append(lat["p99"])
        return {
            "total_suites": len(self._results),
            "total_requests": total_requests,
            "total_tokens": total_tokens,
            "success_rate": round(success_count / total_requests * 100, 1) if total_requests else 0,
            "avg_p50_ms": round(sum(p50s) / len(p50s), 1) if p50s else 0,
            "avg_p99_ms": round(sum(p99s) / len(p99s), 1) if p99s else 0,
        }
