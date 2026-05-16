"""Long-context text parsing and stress testing module.

Handles documents from 50k to 200k+ characters.
Tests: summarization, knowledge extraction, QA, structural parsing.
"""

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path

from ..core.api_client import MiMoClient, CompletionRequest, ChatMessage


@dataclass
class LongContextResult:
    test_name: str
    input_length_chars: int
    input_tokens_est: int
    output_tokens: int
    latency_ms: float
    success: bool
    accuracy_score: float = 0.0
    content_preserved: bool = True
    error: str = ""


class LongContextTester:
    """Long-context document parsing and stress test suite."""

    TEST_TYPES = ["summarization", "extraction", "qa", "structure_parsing"]

    def __init__(self, client: MiMoClient):
        self.client = client
        self.results: list[LongContextResult] = []

    def estimate_tokens(self, text: str) -> int:
        chinese_chars = sum(1 for c in text if '一' <= c <= '鿿')
        other_chars = len(text) - chinese_chars
        return int(chinese_chars / 1.5 + other_chars / 4)

    def load_document(self, path: str) -> str:
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {path}")
        return file_path.read_text(encoding="utf-8", errors="replace")

    def chunk_document(self, text: str, chunk_size: int = 8000) -> list[str]:
        chunks = []
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                for sep in ["\n\n", "\n", ". ", " "]:
                    last_sep = text.rfind(sep, start, end)
                    if last_sep > start + chunk_size // 2:
                        end = last_sep + len(sep)
                        break
            chunks.append(text[start:end])
            start = end - 200
        return chunks

    async def test_summarization(self, text: str, target_length: int = 200) -> LongContextResult:
        prompt = (
            f"Summarize the following document in about {target_length} words. "
            f"Ensure key information is preserved:\n\n{text[:150000]}"
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model,
            max_tokens=target_length * 3,
            temperature=0.3,
        )
        try:
            resp = await self.client.complete(req)
            return LongContextResult(
                test_name="summarization",
                input_length_chars=len(text),
                input_tokens_est=self.estimate_tokens(text),
                output_tokens=resp.usage.completion_tokens,
                latency_ms=resp.latency_ms,
                success=True,
                accuracy_score=self._score_summary(resp.content, text),
            )
        except Exception as e:
            return LongContextResult(
                test_name="summarization",
                input_length_chars=len(text),
                input_tokens_est=self.estimate_tokens(text),
                output_tokens=0, latency_ms=0,
                success=False, error=str(e),
            )

    async def test_extraction(self, text: str) -> LongContextResult:
        prompt = (
            "Extract the following information from the document and return as JSON:\n"
            "1. Document title\n2. Main topics (up to 5)\n"
            "3. Key entities (people, organizations, dates)\n"
            "4. Core conclusions or findings\n\n"
            f"Document:\n{text[:120000]}"
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model,
            max_tokens=2000, temperature=0.2,
        )
        try:
            resp = await self.client.complete(req)
            return LongContextResult(
                test_name="extraction",
                input_length_chars=len(text),
                input_tokens_est=self.estimate_tokens(text),
                output_tokens=resp.usage.completion_tokens,
                latency_ms=resp.latency_ms,
                success=True,
                accuracy_score=self._score_extraction(resp.content),
            )
        except Exception as e:
            return LongContextResult(
                test_name="extraction",
                input_length_chars=len(text),
                input_tokens_est=self.estimate_tokens(text),
                output_tokens=0, latency_ms=0,
                success=False, error=str(e),
            )

    async def test_qa(self, text: str, questions: list[str]) -> list[LongContextResult]:
        results = []
        for q in questions:
            prompt = (
                f"Based on the following document, answer the question. "
                f"If the document doesn't contain the answer, say so clearly.\n\n"
                f"Document:\n{text[:120000]}\n\nQuestion: {q}"
            )
            req = CompletionRequest(
                messages=[ChatMessage(role="user", content=prompt)],
                model=self.client.model,
                max_tokens=500, temperature=0.2,
            )
            try:
                resp = await self.client.complete(req)
                results.append(LongContextResult(
                    test_name=f"qa: {q[:50]}",
                    input_length_chars=len(text),
                    input_tokens_est=self.estimate_tokens(text),
                    output_tokens=resp.usage.completion_tokens,
                    latency_ms=resp.latency_ms,
                    success=True,
                ))
            except Exception as e:
                results.append(LongContextResult(
                    test_name=f"qa: {q[:50]}",
                    input_length_chars=len(text),
                    input_tokens_est=0,
                    output_tokens=0, latency_ms=0,
                    success=False, error=str(e),
                ))
        return results

    async def test_structure_parsing(self, text: str) -> LongContextResult:
        prompt = (
            "Analyze the document structure and generate:\n"
            "1. Document outline (hierarchical, use Markdown list)\n"
            "2. Logical relationships between sections\n"
            "3. Key concept dependency graph (text description)\n\n"
            f"Document:\n{text[:120000]}"
        )
        req = CompletionRequest(
            messages=[ChatMessage(role="user", content=prompt)],
            model=self.client.model,
            max_tokens=3000, temperature=0.3,
        )
        try:
            resp = await self.client.complete(req)
            return LongContextResult(
                test_name="structure_parsing",
                input_length_chars=len(text),
                input_tokens_est=self.estimate_tokens(text),
                output_tokens=resp.usage.completion_tokens,
                latency_ms=resp.latency_ms,
                success=True,
                accuracy_score=self._score_structure(resp.content, text),
            )
        except Exception as e:
            return LongContextResult(
                test_name="structure_parsing",
                input_length_chars=len(text),
                input_tokens_est=0,
                output_tokens=0, latency_ms=0,
                success=False, error=str(e),
            )

    async def run_full_suite(self, document_path: str) -> list[LongContextResult]:
        text = self.load_document(document_path)
        print(f"Loaded: {len(text):,} chars, ~{self.estimate_tokens(text):,} tokens")

        default_questions = [
            "What is the main purpose of this document?",
            "What key methods or technologies are mentioned?",
            "What are the core conclusions?",
        ]

        tasks = [
            self.test_summarization(text),
            self.test_extraction(text),
            self.test_structure_parsing(text),
        ]
        results = await asyncio.gather(*tasks)

        all_results = []
        for r in results:
            if isinstance(r, list):
                all_results.extend(r)
            else:
                all_results.append(r)

        qa_results = await self.test_qa(text, default_questions)
        all_results.extend(qa_results)

        self.results.extend(all_results)
        return all_results

    async def stress_test(self, document_path: str, rounds: int = 10) -> list[LongContextResult]:
        all_results = []
        for _ in range(rounds):
            results = await self.run_full_suite(document_path)
            all_results.extend(results)
        return all_results

    def get_summary(self) -> dict:
        if not self.results:
            return {"error": "No results"}
        succeeded = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]
        success_rate = len(succeeded) / len(self.results) * 100
        avg_latency = sum(r.latency_ms for r in succeeded) / len(succeeded) if succeeded else 0
        total_tokens = sum(r.output_tokens for r in self.results)

        return {
            "test_type": "long_context",
            "total_tests": len(self.results),
            "success_rate": round(success_rate, 1),
            "passed": len(succeeded),
            "failed": len(failed),
            "avg_latency_ms": round(avg_latency, 1),
            "total_output_tokens": total_tokens,
            "avg_accuracy": round(
                sum(r.accuracy_score for r in succeeded) / len(succeeded), 3
            ) if succeeded else 0,
            "errors": [r.error for r in failed if r.error],
        }

    def _score_summary(self, summary: str, original: str) -> float:
        if not summary:
            return 0
        words_orig = set(re.findall(r'[\w]+', original.lower()))
        words_summary = set(re.findall(r'[\w]+', summary.lower()))
        if not words_orig:
            return 0.5
        overlap = len(words_summary & words_orig) / min(len(words_orig), 200)
        length_score = min(len(summary) / 100, 1.0)
        return round(overlap * 0.7 + length_score * 0.3, 3)

    def _score_extraction(self, extracted: str) -> float:
        score = 0.5
        if "{" in extracted and "}" in extracted:
            score += 0.2
        for field in ["title", "topics", "entities", "conclusions"]:
            if field in extracted.lower():
                score += 0.05
        return min(score, 1.0)

    def _score_structure(self, structure: str, original: str) -> float:
        score = 0.5
        for m in ["#", "- ", "1.", "Chapter", "section", "depends"]:
            if m.lower() in structure.lower():
                score += 0.05
        return min(score, 1.0)
