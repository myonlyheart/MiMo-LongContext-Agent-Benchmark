"""Token usage tracker with persistent storage and budget monitoring."""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from collections import deque
from typing import Optional


@dataclass
class TokenRecord:
    timestamp: float
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    request_id: str = ""
    test_suite: str = ""


class TokenTracker:
    """Tracks cumulative token usage with daily/weekly/total breakdown."""

    def __init__(
        self,
        total_budget: int = 16_000_000_000,  # 16 billion
        daily_budget: int = 220_000_000,      # 220 million
        storage_path: str = "data/token_usage.json",
    ):
        self.total_budget = total_budget
        self.daily_budget = daily_budget
        self.storage_path = Path(storage_path)

        self.records: deque[TokenRecord] = deque(maxlen=100_000)
        self._daily_tokens: dict[str, int] = {}
        self._total_prompt = 0
        self._total_completion = 0
        self._total = 0

        self._load()

    @property
    def total_tokens(self) -> int:
        return self._total

    @property
    def prompt_tokens(self) -> int:
        return self._total_prompt

    @property
    def completion_tokens(self) -> int:
        return self._total_completion

    @property
    def budget_remaining(self) -> int:
        return self.total_budget - self._total

    @property
    def budget_used_pct(self) -> float:
        return (self._total / self.total_budget) * 100 if self.total_budget else 0

    def record(self, prompt_tokens: int, completion_tokens: int,
               model: str = "", request_id: str = "", test_suite: str = ""):
        """Record a single completion's token usage."""
        total = prompt_tokens + completion_tokens
        today = time.strftime("%Y-%m-%d")

        record = TokenRecord(
            timestamp=time.time(),
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total,
            request_id=request_id,
            test_suite=test_suite,
        )

        self.records.append(record)
        self._total_prompt += prompt_tokens
        self._total_completion += completion_tokens
        self._total += total
        self._daily_tokens[today] = self._daily_tokens.get(today, 0) + total

    def get_daily_usage(self, date_str: Optional[str] = None) -> int:
        """Get token usage for a specific date (default today)."""
        if date_str is None:
            date_str = time.strftime("%Y-%m-%d")
        return self._daily_tokens.get(date_str, 0)

    def get_daily_avg(self, days: int = 7) -> float:
        """Average daily tokens over last N days."""
        if not self._daily_tokens:
            return 0
        recent = sorted(self._daily_tokens.items())[-days:]
        return sum(v for _, v in recent) / len(recent)

    def get_hourly_breakdown(self, hours: int = 24) -> dict[str, int]:
        """Token usage broken down by hour for the last N hours."""
        now = time.time()
        cutoff = now - hours * 3600
        breakdown: dict[str, int] = {}
        for r in self.records:
            if r.timestamp >= cutoff:
                hour_key = time.strftime("%Y-%m-%dT%H:00", time.localtime(r.timestamp))
                breakdown[hour_key] = breakdown.get(hour_key, 0) + r.total_tokens
        return dict(sorted(breakdown.items()))

    def get_stats(self) -> dict:
        return {
            "total_tokens": self._total,
            "prompt_tokens": self._total_prompt,
            "completion_tokens": self._total_completion,
            "total_budget": self.total_budget,
            "budget_remaining": self.budget_remaining,
            "budget_used_pct": round(self.budget_used_pct, 2),
            "daily_budget": self.daily_budget,
            "today_usage": self.get_daily_usage(),
            "daily_avg_7d": round(self.get_daily_avg(7)),
            "record_count": len(self.records),
        }

    def check_budget_alert(self) -> Optional[str]:
        """Return alert message if budget thresholds exceeded."""
        pct = self.budget_used_pct
        if pct >= 95:
            return f"CRITICAL: {pct:.1f}% budget used ({self._total:,}/{self.total_budget:,} tokens)"
        elif pct >= 80:
            return f"WARNING: {pct:.1f}% budget used ({self._total:,}/{self.total_budget:,} tokens)"
        elif pct >= 50:
            return f"INFO: {pct:.1f}% budget used ({self._total:,}/{self.total_budget:,} tokens)"
        return None

    def save(self):
        """Persist token records to disk."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "total_prompt": self._total_prompt,
            "total_completion": self._total_completion,
            "total": self._total,
            "daily_tokens": self._daily_tokens,
            "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load(self):
        """Load saved token records from disk."""
        if not self.storage_path.exists():
            return
        try:
            with open(self.storage_path, encoding="utf-8") as f:
                data = json.load(f)
            self._total_prompt = data.get("total_prompt", 0)
            self._total_completion = data.get("total_completion", 0)
            self._total = data.get("total", 0)
            self._daily_tokens = data.get("daily_tokens", {})
        except (json.JSONDecodeError, KeyError):
            pass

    def reset(self):
        """Reset all counters (irreversible)."""
        self.records.clear()
        self._daily_tokens.clear()
        self._total_prompt = 0
        self._total_completion = 0
        self._total = 0
