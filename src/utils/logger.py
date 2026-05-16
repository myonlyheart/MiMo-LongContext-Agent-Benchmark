"""Structured JSON logging for benchmark runs."""

import logging
import json
import sys
import time
from pathlib import Path
from datetime import datetime


class JSONFormatter(logging.Formatter):
    """Format log records as JSON lines."""

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "timestamp": datetime.utcfromtimestamp(record.created).isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info and record.exc_info[0]:
            entry["exception"] = self.formatException(record.exc_info)
        for key in ("test_suite", "request_id", "model", "latency_ms"):
            if hasattr(record, key):
                entry[key] = getattr(record, key)
        return json.dumps(entry, ensure_ascii=False)


def setup_logger(
    name: str = "mimo_benchmark",
    level: str = "INFO",
    log_file: str = "logs/benchmark.log",
    console: bool = True,
) -> logging.Logger:
    """Create a structured JSON logger with file + console output."""
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.handlers.clear()

    if log_file:
        Path(log_file).parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(JSONFormatter())
        logger.addHandler(fh)

    if console:
        ch = logging.StreamHandler(sys.stdout)
        ch.setFormatter(
            logging.Formatter(
                "[%(asctime)s] %(levelname)-7s %(message)s",
                datefmt="%H:%M:%S",
            )
        )
        logger.addHandler(ch)

    return logger


class BenchmarkContext:
    """Context manager that logs benchmark run start/end with timing."""

    def __init__(self, logger: logging.Logger, suite_name: str):
        self.logger = logger
        self.suite_name = suite_name
        self.start_time: float = 0

    def __enter__(self):
        self.start_time = time.time()
        self.logger.info(
            "Benchmark suite started",
            extra={"test_suite": self.suite_name},
        )
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = time.time() - self.start_time
        status = "failed" if exc_type else "completed"
        self.logger.info(
            f"Benchmark suite {status}",
            extra={
                "test_suite": self.suite_name,
                "elapsed_seconds": round(elapsed, 2),
                "status": status,
            },
        )
        return False
