"""MiMo API client — OpenAI-compatible protocol adapter.

Supports: MiMo-V2.5-Pro, GPT-4, Claude, DeepSeek (comparative testing).
Features: auto-retry, timeout control, concurrency limiting.
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Optional, AsyncIterator

import aiohttp
import yaml
from pathlib import Path


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class CompletionRequest:
    messages: list
    model: str
    temperature: float = 0.7
    max_tokens: int = 4096
    stream: bool = False
    top_p: float = 1.0


@dataclass
class TokenUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class CompletionResponse:
    content: str
    model: str
    usage: TokenUsage
    latency_ms: float
    finish_reason: str = "stop"


class MiMoClient:
    """Xiaomi MiMo API client (OpenAI-compatible protocol)."""

    def __init__(self, config_path: str = "config/config.yaml"):
        self.config = self._load_config(config_path)
        api = self.config["api"]
        self.base_url = api["base_url"].rstrip("/")
        self.api_key = api["api_key"]
        self.model = api["model"]
        self.timeout = api.get("timeout", 300)
        self.max_retries = api.get("max_retries", 3)
        self._semaphore = asyncio.Semaphore(50)

        self.total_usage = TokenUsage()
        self.request_count = 0
        self.error_count = 0

    @staticmethod
    def _load_config(path: str) -> dict:
        with open(Path(path), encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _build_headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _build_payload(self, request: CompletionRequest) -> dict:
        return {
            "model": request.model or self.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": request.stream,
            "top_p": request.top_p,
        }

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        async with self._semaphore:
            return await self._do_complete(request)

    async def _do_complete(self, request: CompletionRequest) -> CompletionResponse:
        payload = self._build_payload(request)
        url = f"{self.base_url}/chat/completions"

        for attempt in range(self.max_retries):
            try:
                start = time.perf_counter()
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url,
                        headers=self._build_headers(),
                        json=payload,
                        timeout=aiohttp.ClientTimeout(total=self.timeout),
                    ) as resp:
                        if resp.status == 429:
                            retry_after = int(resp.headers.get("Retry-After", 5))
                            await asyncio.sleep(retry_after)
                            continue

                        data = await resp.json()
                        latency = (time.perf_counter() - start) * 1000

                        if resp.status != 200:
                            self.error_count += 1
                            if attempt < self.max_retries - 1:
                                await asyncio.sleep(2 ** attempt)
                                continue
                            raise RuntimeError(f"API error {resp.status}: {data}")

                        choice = data["choices"][0]
                        usage_raw = data.get("usage", {})

                        usage = TokenUsage(
                            prompt_tokens=usage_raw.get("prompt_tokens", 0),
                            completion_tokens=usage_raw.get("completion_tokens", 0),
                            total_tokens=usage_raw.get("total_tokens", 0),
                        )

                        self.total_usage.prompt_tokens += usage.prompt_tokens
                        self.total_usage.completion_tokens += usage.completion_tokens
                        self.total_usage.total_tokens += usage.total_tokens
                        self.request_count += 1

                        return CompletionResponse(
                            content=choice["message"]["content"],
                            model=data.get("model", self.model),
                            usage=usage,
                            latency_ms=latency,
                            finish_reason=choice.get("finish_reason", "stop"),
                        )
            except asyncio.TimeoutError:
                self.error_count += 1
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise
            except aiohttp.ClientError as e:
                self.error_count += 1
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
                    continue
                raise RuntimeError(f"Connection error: {e}") from e

        raise RuntimeError("Max retries exceeded")

    async def complete_stream(self, request: CompletionRequest) -> AsyncIterator[str]:
        request.stream = True
        payload = self._build_payload(request)
        url = f"{self.base_url}/chat/completions"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._build_headers(),
                json=payload,
                timeout=aiohttp.ClientTimeout(total=self.timeout),
            ) as resp:
                async for line in resp.content:
                    line_text = line.decode("utf-8").strip()
                    if line_text.startswith("data: ") and line_text != "data: [DONE]":
                        import json
                        chunk = json.loads(line_text[6:])
                        delta = chunk["choices"][0].get("delta", {})
                        if "content" in delta:
                            yield delta["content"]

    async def batch_complete(
        self, requests: list
    ) -> list:
        tasks = [self.complete(req) for req in requests]
        return await asyncio.gather(*tasks, return_exceptions=True)

    def get_stats(self) -> dict:
        return {
            "total_requests": self.request_count,
            "total_errors": self.error_count,
            "error_rate": self.error_count / max(self.request_count, 1),
            "total_tokens": self.total_usage.total_tokens,
            "prompt_tokens": self.total_usage.prompt_tokens,
            "completion_tokens": self.total_usage.completion_tokens,
        }
